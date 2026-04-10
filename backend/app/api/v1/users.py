from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db, redis_client
from app.models.mysql.user import User
from app.models.mysql.address import Address
from app.models.mysql.order import Order
from app.models.mysql.complaint import Complaint
from datetime import datetime

users_bp = Blueprint('users', __name__)

# ==================== 用户信息接口 ====================

@users_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """获取用户信息"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404
        
        return jsonify({
            'code': 200,
            'data': user.to_dict()
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500


@users_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def get_dashboard():
    """按角色返回首页数据，作为前端权限分流依据"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)

        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404

        role_map = {1: 'elder', 2: 'caregiver', 3: 'admin'}
        role_key = role_map.get(user.user_type, 'elder')

        data = {
            'role': role_key,
            'user': user.to_dict(),
        }

        if role_key == 'elder':
            data['modules'] = ['服务浏览', '下单预约', '我的订单', '地址管理']
        elif role_key == 'caregiver':
            data['modules'] = ['待服务订单', '服务中订单', '服务记录']
        else:
            data['modules'] = ['用户管理', '订单总览', '投诉处理', '系统监控']

        return jsonify({'code': 200, 'data': data})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500


@users_bp.route('/role-overview', methods=['GET'])
@jwt_required()
def get_role_overview():
    """角色概览数据：老人/护工/管理员分别返回不同聚合信息"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404

        if user.user_type == 1:  # 老人
            pending = Order.query.filter_by(user_id=user_id, status=1).count()
            in_service = Order.query.filter(Order.user_id == user_id, Order.status.in_([2, 3])).count()
            completed = Order.query.filter(Order.user_id == user_id, Order.status.in_([4, 5])).count()
            return jsonify({
                'code': 200,
                'data': {
                    'role': 'elder',
                    'cards': [
                        {'label': '待支付', 'value': pending},
                        {'label': '服务中', 'value': in_service},
                        {'label': '已完成', 'value': completed},
                    ]
                }
            })

        if user.user_type == 2:  # 护工
            assigned = Order.query.filter_by(nurse_id=user_id).count()
            serving = Order.query.filter_by(nurse_id=user_id, status=3).count()
            # 演示阶段：若未分配，展示全局可接单数
            available = Order.query.filter_by(status=2).count()
            return jsonify({
                'code': 200,
                'data': {
                    'role': 'caregiver',
                    'cards': [
                        {'label': '我的订单', 'value': assigned},
                        {'label': '服务中', 'value': serving},
                        {'label': '可接单', 'value': available},
                    ]
                }
            })

        # 管理员
        elder_users = User.query.filter_by(user_type=1).count()
        caregivers = User.query.filter_by(user_type=2).count()
        total_orders = Order.query.count()
        pending_complaints = Complaint.query.filter(Complaint.status.in_([0, 1])).count()
        return jsonify({
            'code': 200,
            'data': {
                'role': 'admin',
                'cards': [
                    {'label': '老人用户', 'value': elder_users},
                    {'label': '护工人数', 'value': caregivers},
                    {'label': '订单总量', 'value': total_orders},
                    {'label': '待处理投诉', 'value': pending_complaints},
                ]
            }
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500


@users_bp.route('/caregivers', methods=['GET'])
@jwt_required()
def get_caregivers():
    """获取护工列表（管理员分配订单使用）"""
    try:
        current_user = User.query.get(get_jwt_identity())
        if not current_user or current_user.user_type != 3:
            return jsonify({'code': 403, 'message': '仅管理员可访问'}), 403

        caregivers = User.query.filter_by(user_type=2, status=1).all()
        data = [{
            'id': u.id,
            'username': u.username,
            'real_name': u.real_name,
            'phone': u.phone,
        } for u in caregivers]
        return jsonify({'code': 200, 'data': data})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@users_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """更新用户信息"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'code': 404, 'message': '用户不存在'}), 404
        
        data = request.get_json()
        
        # 可更新字段
        updatable_fields = ['real_name', 'gender', 'age', 'emergency_contact', 
                           'emergency_phone', 'medical_history', 'allergies']
        
        for field in updatable_fields:
            if field in data:
                setattr(user, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': '更新成功',
            'data': user.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

# ==================== 地址管理接口 ====================

@users_bp.route('/addresses', methods=['GET'])
@jwt_required()
def get_addresses():
    """获取地址列表"""
    try:
        user_id = get_jwt_identity()
        
        addresses = Address.query.filter_by(user_id=user_id).order_by(
            Address.is_default.desc(),
            Address.created_at.desc()
        ).all()
        
        return jsonify({
            'code': 200,
            'data': [addr.to_dict() for addr in addresses]
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@users_bp.route('/addresses', methods=['POST'])
@jwt_required()
def add_address():
    """添加地址"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        required_fields = ['contact_name', 'contact_phone', 'province', 'city', 
                          'district', 'detail_address']
        
        for field in required_fields:
            if not data.get(field):
                return jsonify({'code': 400, 'message': f'{field}不能为空'}), 400
        
        # 验证手机号
        import re
        if not re.match(r'^1[3-9]\d{9}$', data['contact_phone']):
            return jsonify({'code': 400, 'message': '手机号格式错误'}), 400
        
        # 如果设为默认，取消其他默认
        if data.get('is_default'):
            Address.query.filter_by(user_id=user_id, is_default=True).update(
                {'is_default': False}
            )
        
        address = Address(
            user_id=user_id,
            contact_name=data['contact_name'],
            contact_phone=data['contact_phone'],
            province=data['province'],
            city=data['city'],
            district=data['district'],
            detail_address=data['detail_address'],
            is_default=data.get('is_default', False),
            label=data.get('label', '家')
        )
        
        db.session.add(address)
        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': '地址添加成功',
            'data': address.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

@users_bp.route('/addresses/<int:address_id>', methods=['PUT'])
@jwt_required()
def update_address(address_id):
    """更新地址"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        address = Address.query.filter_by(id=address_id, user_id=user_id).first()
        
        if not address:
            return jsonify({'code': 404, 'message': '地址不存在'}), 404
        
        # 如果设为默认，取消其他默认
        if data.get('is_default'):
            Address.query.filter_by(user_id=user_id, is_default=True).update(
                {'is_default': False}
            )
        
        updatable_fields = ['contact_name', 'contact_phone', 'province', 'city',
                           'district', 'detail_address', 'is_default', 'label']
        
        for field in updatable_fields:
            if field in data:
                setattr(address, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': '地址更新成功',
            'data': address.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

@users_bp.route('/addresses/<int:address_id>', methods=['DELETE'])
@jwt_required()
def delete_address(address_id):
    """删除地址"""
    try:
        user_id = get_jwt_identity()
        
        address = Address.query.filter_by(id=address_id, user_id=user_id).first()
        
        if not address:
            return jsonify({'code': 404, 'message': '地址不存在'}), 404
        
        # 检查是否有进行中的订单使用该地址
        active_order = Order.query.filter(
            Order.address_id == address_id,
            Order.status.in_([1, 2, 3])
        ).first()
        
        if active_order:
            return jsonify({'code': 400, 'message': '该地址有进行中的订单，无法删除'}), 400
        
        db.session.delete(address)
        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': '地址删除成功'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

@users_bp.route('/addresses/<int:address_id>/default', methods=['PUT'])
@jwt_required()
def set_default_address(address_id):
    """设置默认地址"""
    try:
        user_id = get_jwt_identity()
        
        # 取消其他默认
        Address.query.filter_by(user_id=user_id, is_default=True).update(
            {'is_default': False}
        )
        
        # 设置新默认
        address = Address.query.filter_by(id=address_id, user_id=user_id).first()
        
        if not address:
            return jsonify({'code': 404, 'message': '地址不存在'}), 404
        
        address.is_default = True
        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': '默认地址设置成功'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

# ==================== 订单统计接口 ====================

@users_bp.route('/order-stats', methods=['GET'])
@jwt_required()
def get_order_stats():
    """获取用户订单统计"""
    try:
        user_id = get_jwt_identity()
        
        # 各状态订单数量
        stats = {}
        status_map = {
            0: 'cancelled',
            1: 'pending_payment',
            2: 'paid',
            3: 'in_service',
            4: 'completed',
            5: 'reviewed'
        }
        
        for status, key in status_map.items():
            count = Order.query.filter_by(user_id=user_id, status=status).count()
            stats[key] = count
        
        # 总消费金额
        total_spent = db.session.query(db.func.sum(Order.total_amount)).filter(
            Order.user_id == user_id,
            Order.status.in_([4, 5])
        ).scalar() or 0
        
        stats['total_spent'] = float(total_spent)
        
        # 服务次数
        service_count = Order.query.filter(
            Order.user_id == user_id,
            Order.status.in_([4, 5])
        ).count()
        
        stats['service_count'] = service_count
        
        return jsonify({
            'code': 200,
            'data': stats
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500