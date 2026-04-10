from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db, redis_client
from app.models.mysql.order import Order
from app.models.mysql.service import Service
from app.models.mysql.address import Address
from app.models.mysql.review import Review
from app.models.mysql.complaint import Complaint
from app.models.mysql.user import User
from datetime import datetime, timedelta
import random
import string
import json

orders_bp = Blueprint('orders', __name__)

def generate_order_no():
    """生成订单号"""
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = ''.join(random.choices(string.digits, k=8))
    return f'EC{date_str}{random_str}'


def get_current_user():
    user_id = get_jwt_identity()
    return User.query.get(user_id)

@orders_bp.route('/create', methods=['POST'])
@jwt_required()
def create_order():
    """创建订单"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        service_id = data.get('service_id')
        address_id = data.get('address_id')
        appointment_date = data.get('appointment_date')
        appointment_time = data.get('appointment_time')
        quantity = data.get('quantity', 1)
        remark = data.get('remark', '')
        
        # 参数验证
        if not all([service_id, address_id, appointment_date, appointment_time]):
            return jsonify({'code': 400, 'message': '参数不完整'}), 400
        
        # 验证服务是否存在
        service = Service.query.filter_by(id=service_id, status=1).first()
        if not service:
            return jsonify({'code': 404, 'message': '服务不存在'}), 404
        
        # 验证地址是否存在且属于当前用户
        address = Address.query.filter_by(id=address_id, user_id=user_id).first()
        if not address:
            return jsonify({'code': 404, 'message': '地址不存在'}), 404
        
        # 验证预约时间
        appointment_datetime = datetime.strptime(
            f"{appointment_date} {appointment_time}", 
            "%Y-%m-%d %H:%M"
        )
        
        if appointment_datetime < datetime.now() + timedelta(hours=2):
            return jsonify({'code': 400, 'message': '预约时间必须至少提前2小时'}), 400
        
        # 检查该时间段是否已有订单
        existing_order = Order.query.filter(
            Order.user_id == user_id,
            Order.appointment_date == appointment_date,
            Order.appointment_time == appointment_time,
            Order.status.in_([1, 2, 3])  # 待支付、已支付、服务中
        ).first()
        
        if existing_order:
            return jsonify({'code': 400, 'message': '该时间段已有预约'}), 400
        
        # 计算金额
        total_amount = float(service.price) * quantity
        
        # 创建订单
        order = Order(
            order_no=generate_order_no(),
            user_id=user_id,
            service_id=service_id,
            address_id=address_id,
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            quantity=quantity,
            unit_price=service.price,
            total_amount=total_amount,
            remark=remark,
            status=1  # 待支付
        )
        
        db.session.add(order)
        db.session.commit()
        
        # 设置订单超时自动取消（30分钟）
        redis_client.setex(
            f'order:timeout:{order.id}',
            1800,
            order.order_no
        )
        
        return jsonify({
            'code': 200,
            'message': '订单创建成功',
            'data': {
                'order_id': order.id,
                'order_no': order.order_no,
                'total_amount': total_amount,
                'expire_time': (datetime.now() + timedelta(minutes=30)).isoformat()
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'创建失败: {str(e)}'}), 500

@orders_bp.route('/list', methods=['GET'])
@jwt_required()
def get_orders():
    """获取订单列表"""
    try:
        user_id = get_jwt_identity()
        page = request.args.get('page', 1, type=int)
        page_size = request.args.get('page_size', 10, type=int)
        status = request.args.get('status', type=int)
        
        query = Order.query.filter_by(user_id=user_id)
        
        if status is not None:
            query = query.filter(Order.status == status)
        
        query = query.order_by(Order.created_at.desc())
        
        pagination = query.paginate(page=page, per_page=page_size, error_out=False)
        
        orders = []
        for order in pagination.items:
            order_dict = order.to_dict()
            # 添加地址信息
            if order.address_id:
                address = Address.query.get(order.address_id)
                if address:
                    order_dict['address'] = address.to_dict()
            orders.append(order_dict)
        
        return jsonify({
            'code': 200,
            'data': {
                'items': orders,
                'total': pagination.total,
                'page': page,
                'page_size': page_size,
                'pages': pagination.pages
            }
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500


@orders_bp.route('/nurse/my-orders', methods=['GET'])
@jwt_required()
def get_nurse_orders():
    """护工查看自己的派单"""
    try:
        user = get_current_user()
        if not user or user.user_type != 2:
            return jsonify({'code': 403, 'message': '仅护工可访问'}), 403

        page = request.args.get('page', 1, type=int)
        page_size = request.args.get('page_size', 10, type=int)
        status = request.args.get('status', type=int)

        query = Order.query.filter_by(nurse_id=user.id)
        if status is not None:
            query = query.filter(Order.status == status)
        query = query.order_by(Order.created_at.desc())
        pagination = query.paginate(page=page, per_page=page_size, error_out=False)

        items = []
        for order in pagination.items:
            item = order.to_dict()
            elder = User.query.get(order.user_id)
            addr = Address.query.get(order.address_id) if order.address_id else None
            item['elder'] = {
                'id': elder.id if elder else None,
                'name': (elder.real_name or elder.username) if elder else '',
                'phone': elder.phone if elder else '',
            }
            item['address'] = addr.to_dict() if addr else None
            items.append(item)

        return jsonify({
            'code': 200,
            'data': {
                'items': items,
                'total': pagination.total,
                'page': page,
                'page_size': page_size,
                'pages': pagination.pages
            }
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500


@orders_bp.route('/admin/list', methods=['GET'])
@jwt_required()
def admin_list_orders():
    """管理员订单列表（全量）"""
    try:
        user = get_current_user()
        if not user or user.user_type != 3:
            return jsonify({'code': 403, 'message': '仅管理员可访问'}), 403

        page = request.args.get('page', 1, type=int)
        page_size = request.args.get('page_size', 20, type=int)
        status = request.args.get('status', type=int)
        nurse_id = request.args.get('nurse_id', type=int)
        elder_id = request.args.get('user_id', type=int)

        query = Order.query
        if status is not None:
            query = query.filter(Order.status == status)
        if nurse_id is not None:
            query = query.filter(Order.nurse_id == nurse_id)
        if elder_id is not None:
            query = query.filter(Order.user_id == elder_id)

        query = query.order_by(Order.created_at.desc())
        pagination = query.paginate(page=page, per_page=page_size, error_out=False)

        items = []
        for order in pagination.items:
            item = order.to_dict()
            elder = User.query.get(order.user_id)
            nurse = User.query.get(order.nurse_id) if order.nurse_id else None
            item['elder'] = {
                'id': elder.id if elder else None,
                'name': (elder.real_name or elder.username) if elder else '',
                'phone': elder.phone if elder else '',
            }
            item['nurse'] = {
                'id': nurse.id if nurse else None,
                'name': (nurse.real_name or nurse.username) if nurse else '',
                'phone': nurse.phone if nurse else '',
            }
            items.append(item)

        return jsonify({
            'code': 200,
            'data': {
                'items': items,
                'total': pagination.total,
                'page': page,
                'page_size': page_size,
                'pages': pagination.pages
            }
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500


@orders_bp.route('/admin/<int:order_id>', methods=['PUT'])
@jwt_required()
def admin_update_order(order_id):
    """管理员更新订单（状态、分配护工、备注等）"""
    try:
        user = get_current_user()
        if not user or user.user_type != 3:
            return jsonify({'code': 403, 'message': '仅管理员可访问'}), 403

        order = Order.query.get(order_id)
        if not order:
            return jsonify({'code': 404, 'message': '订单不存在'}), 404

        data = request.get_json() or {}
        if 'status' in data:
            order.status = int(data['status'])
        if 'nurse_id' in data:
            nurse_id = int(data['nurse_id']) if data['nurse_id'] else None
            if nurse_id:
                nurse = User.query.filter_by(id=nurse_id, user_type=2).first()
                if not nurse:
                    return jsonify({'code': 400, 'message': '护工不存在'}), 400
            order.nurse_id = nurse_id
        if 'remark' in data:
            order.remark = data['remark']
        if data.get('appointment_date'):
            order.appointment_date = datetime.strptime(data['appointment_date'], '%Y-%m-%d').date()
        if data.get('appointment_time'):
            order.appointment_time = data['appointment_time']

        db.session.commit()
        return jsonify({'code': 200, 'message': '订单更新成功', 'data': order.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@orders_bp.route('/admin/<int:order_id>', methods=['DELETE'])
@jwt_required()
def admin_delete_order(order_id):
    """管理员删除订单"""
    try:
        user = get_current_user()
        if not user or user.user_type != 3:
            return jsonify({'code': 403, 'message': '仅管理员可访问'}), 403

        order = Order.query.get(order_id)
        if not order:
            return jsonify({'code': 404, 'message': '订单不存在'}), 404

        db.session.delete(order)
        db.session.commit()
        return jsonify({'code': 200, 'message': '订单删除成功'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

@orders_bp.route('/detail/<int:order_id>', methods=['GET'])
@jwt_required()
def get_order_detail(order_id):
    """获取订单详情"""
    try:
        user_id = get_jwt_identity()
        
        order = Order.query.filter_by(id=order_id, user_id=user_id).first()
        
        if not order:
            return jsonify({'code': 404, 'message': '订单不存在'}), 404
        
        result = order.to_dict()
        
        # 添加地址信息
        if order.address_id:
            address = Address.query.get(order.address_id)
            if address:
                result['address'] = address.to_dict()
        
        # 添加评价信息
        if order.review:
            result['review'] = order.review.to_dict()
        
        return jsonify({
            'code': 200,
            'data': result
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@orders_bp.route('/cancel/<int:order_id>', methods=['POST'])
@jwt_required()
def cancel_order(order_id):
    """取消订单"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        cancel_reason = data.get('reason', '')
        
        order = Order.query.filter_by(id=order_id, user_id=user_id).first()
        
        if not order:
            return jsonify({'code': 404, 'message': '订单不存在'}), 404
        
        if order.status not in [1, 2]:  # 只有待支付和已支付可以取消
            return jsonify({'code': 400, 'message': '当前订单状态无法取消'}), 400
        
        # 如果已支付，检查是否可以取消（预约前2小时）
        if order.status == 2:
            appointment_datetime = datetime.strptime(
                f"{order.appointment_date} {order.appointment_time}",
                "%Y-%m-%d %H:%M"
            )
            if appointment_datetime < datetime.now() + timedelta(hours=2):
                return jsonify({'code': 400, 'message': '距离服务开始不足2小时，无法取消'}), 400
        
        order.status = 0  # 已取消
        order.cancel_reason = cancel_reason
        order.cancel_time = datetime.now()
        
        db.session.commit()
        
        # 删除超时检查
        redis_client.delete(f'order:timeout:{order.id}')
        
        # TODO: 如果已支付，发起退款流程
        
        return jsonify({
            'code': 200,
            'message': '订单已取消'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

@orders_bp.route('/review/<int:order_id>', methods=['POST'])
@jwt_required()
def submit_review(order_id):
    """提交评价"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        rating = data.get('rating')  # 1-5星
        content = data.get('content')
        images = data.get('images', [])
        is_anonymous = data.get('is_anonymous', False)
        
        if not rating or rating not in range(1, 6):
            return jsonify({'code': 400, 'message': '请选择1-5星评分'}), 400
        
        order = Order.query.filter_by(id=order_id, user_id=user_id).first()
        
        if not order:
            return jsonify({'code': 404, 'message': '订单不存在'}), 404
        
        if order.status != 4:  # 只有已完成可以评价
            return jsonify({'code': 400, 'message': '只有已完成的订单可以评价'}), 400
        
        # 检查是否已评价
        existing_review = Review.query.filter_by(order_id=order_id).first()
        if existing_review:
            return jsonify({'code': 400, 'message': '该订单已评价'}), 400
        
        # 创建评价
        review = Review(
            order_id=order_id,
            user_id=user_id,
            service_id=order.service_id,
            rating=rating,
            content=content,
            images=images,
            is_anonymous=is_anonymous
        )
        
        db.session.add(review)
        
        # 更新订单状态
        order.status = 5  # 已评价
        
        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': '评价成功',
            'data': review.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

@orders_bp.route('/complaint', methods=['POST'])
@jwt_required()
def submit_complaint():
    """提交投诉"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        order_id = data.get('order_id')
        complaint_type = data.get('complaint_type')  # 服务质量、态度问题、收费问题等
        content = data.get('content')
        images = data.get('images', [])
        contact_phone = data.get('contact_phone')
        
        if not all([order_id, complaint_type, content]):
            return jsonify({'code': 400, 'message': '参数不完整'}), 400
        
        # 验证订单
        order = Order.query.filter_by(id=order_id, user_id=user_id).first()
        if not order:
            return jsonify({'code': 404, 'message': '订单不存在'}), 404
        
        # 检查是否已投诉
        existing_complaint = Complaint.query.filter_by(order_id=order_id).first()
        if existing_complaint:
            return jsonify({'code': 400, 'message': '该订单已投诉，正在处理中'}), 400
        
        # 创建投诉
        complaint = Complaint(
            order_id=order_id,
            user_id=user_id,
            complaint_type=complaint_type,
            content=content,
            images=images,
            contact_phone=contact_phone or order.user.phone,
            status=0  # 待处理
        )
        
        db.session.add(complaint)
        db.session.commit()
        
        # 发送通知
        # TODO: 通知客服处理
        
        return jsonify({
            'code': 200,
            'message': '投诉提交成功，我们会尽快处理',
            'data': {
                'complaint_id': complaint.id,
                'complaint_no': complaint.complaint_no
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500