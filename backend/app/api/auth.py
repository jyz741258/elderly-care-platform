from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
from app import db, redis_client
from app.models.mysql.user import User
import re
import random
from datetime import datetime, timedelta

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    """用户注册"""
    try:
        data = request.get_json()
        
        # 参数验证
        username = data.get('username')
        phone = data.get('phone')
        password = data.get('password')
        sms_code = data.get('sms_code')
        
        if not all([username, phone, password, sms_code]):
            return jsonify({'code': 400, 'message': '参数不完整'}), 400
        
        # 验证手机号格式
        if not re.match(r'^1[3-9]\d{9}$', phone):
            return jsonify({'code': 400, 'message': '手机号格式错误'}), 400
        
        # 验证短信验证码
        cached_code = redis_client.get(f'sms:register:{phone}')
        if not cached_code or cached_code != sms_code:
            return jsonify({'code': 400, 'message': '验证码错误或已过期'}), 400
        
        # 检查用户是否存在
        if User.query.filter((User.username == username) | (User.phone == phone)).first():
            return jsonify({'code': 400, 'message': '用户名或手机号已存在'}), 400
        
        # 创建用户
        user = User(
            username=username,
            phone=phone,
            real_name=data.get('real_name', ''),
            id_card=data.get('id_card'),
            gender=data.get('gender', 'M'),
            age=data.get('age'),
            user_type=data.get('user_type', 1)
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        # 删除验证码
        redis_client.delete(f'sms:register:{phone}')
        
        return jsonify({
            'code': 200,
            'message': '注册成功',
            'data': {'user_id': user.id}
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'注册失败: {str(e)}'}), 500

@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录"""
    try:
        data = request.get_json()
        account = data.get('account')  # 可以是用户名或手机号
        password = data.get('password')
        
        if not account or not password:
            return jsonify({'code': 400, 'message': '账号和密码不能为空'}), 400
        
        # 查找用户
        user = User.query.filter(
            (User.username == account) | (User.phone == account)
        ).first()
        
        if not user or not user.check_password(password):
            return jsonify({'code': 401, 'message': '账号或密码错误'}), 401
        
        if user.status != 1:
            return jsonify({'code': 403, 'message': '账号已被禁用'}), 403
        
        # 生成Token
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        # 存储登录信息到Redis
        redis_client.setex(
            f'user:login:{user.id}',
            7200,  # 2小时
            datetime.now().isoformat()
        )
        
        return jsonify({
            'code': 200,
            'message': '登录成功',
            'data': {
                'access_token': access_token,
                'refresh_token': refresh_token,
                'user_info': user.to_dict()
            }
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': f'登录失败: {str(e)}'}), 500

@auth_bp.route('/send_sms', methods=['POST'])
def send_sms():
    """发送短信验证码"""
    try:
        data = request.get_json()
        phone = data.get('phone')
        scene = data.get('scene', 'register')  # register, login, reset_password
        
        if not phone or not re.match(r'^1[3-9]\d{9}$', phone):
            return jsonify({'code': 400, 'message': '手机号格式错误'}), 400
        
        # 检查发送频率
        last_send = redis_client.get(f'sms:limit:{scene}:{phone}')
        if last_send:
            return jsonify({'code': 429, 'message': '发送过于频繁，请稍后再试'}), 429
        
        # 生成6位验证码
        code = str(random.randint(100000, 999999))
        
        # 存储验证码（5分钟有效）
        redis_client.setex(f'sms:{scene}:{phone}', 300, code)
        
        # 设置发送限制（60秒）
        redis_client.setex(f'sms:limit:{scene}:{phone}', 60, '1')
        
        # TODO: 调用短信服务商发送验证码
        print(f"发送验证码到{phone}: {code}")
        
        return jsonify({
            'code': 200,
            'message': '验证码发送成功',
            # 开发联调：返回验证码，便于前端测试注册流程
            'data': {'expire_in': 300, 'sms_code': code}
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': f'发送失败: {str(e)}'}), 500

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """用户登出"""
    try:
        user_id = get_jwt_identity()
        
        # 清除登录状态
        redis_client.delete(f'user:login:{user_id}')
        
        # 可以将token加入黑名单
        # redis_client.sadd('token:blacklist', get_raw_jwt()['jti'])
        
        return jsonify({'code': 200, 'message': '登出成功'})
        
    except Exception as e:
        return jsonify({'code': 500, 'message': f'登出失败: {str(e)}'}), 500

@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh_token():
    """刷新Token"""
    try:
        user_id = get_jwt_identity()
        new_access_token = create_access_token(identity=user_id)
        
        return jsonify({
            'code': 200,
            'message': '刷新成功',
            'data': {'access_token': new_access_token}
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': f'刷新失败: {str(e)}'}), 500