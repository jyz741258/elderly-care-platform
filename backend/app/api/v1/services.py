from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db, redis_client
from app.models.mysql.service import Service, ServiceCategory
from sqlalchemy import and_, or_
import json

services_bp = Blueprint('services', __name__)

@services_bp.route('/categories', methods=['GET'])
def get_categories():
    """获取服务分类列表"""
    try:
        # 尝试从Redis获取缓存
        cache_key = 'service:categories'
        cached_data = redis_client.get(cache_key)
        
        if cached_data:
            return jsonify({
                'code': 200,
                'data': json.loads(cached_data)
            })
        
        # 查询分类
        categories = ServiceCategory.query.filter_by(status=1).order_by(
            ServiceCategory.sort_order
        ).all()
        
        result = [cat.to_dict() for cat in categories]
        
        # 缓存1小时
        redis_client.setex(cache_key, 3600, json.dumps(result))
        
        return jsonify({
            'code': 200,
            'data': result
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@services_bp.route('/list', methods=['GET'])
def get_services():
    """获取服务列表（支持分页、分类筛选、搜索）"""
    try:
        page = request.args.get('page', 1, type=int)
        page_size = request.args.get('page_size', 20, type=int)
        category_id = request.args.get('category_id', type=int)
        keyword = request.args.get('keyword', '')
        sort_by = request.args.get('sort_by', 'default')  # default, price_asc, price_desc
        
        # 限制分页大小
        page_size = min(page_size, 100)
        
        # 构建查询
        query = Service.query.filter_by(status=1)
        
        if category_id:
            query = query.filter(Service.category_id == category_id)
        
        if keyword:
            query = query.filter(
                or_(
                    Service.name.like(f'%{keyword}%'),
                    Service.description.like(f'%{keyword}%'),
                    Service.tags.contains([keyword])
                )
            )
        
        # 排序
        if sort_by == 'price_asc':
            query = query.order_by(Service.price.asc())
        elif sort_by == 'price_desc':
            query = query.order_by(Service.price.desc())
        else:
            query = query.order_by(Service.sort_order, Service.id.desc())
        
        # 分页
        pagination = query.paginate(page=page, per_page=page_size, error_out=False)
        
        services = [s.to_dict() for s in pagination.items]
        
        return jsonify({
            'code': 200,
            'data': {
                'items': services,
                'total': pagination.total,
                'page': page,
                'page_size': page_size,
                'pages': pagination.pages
            }
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@services_bp.route('/detail/<int:service_id>', methods=['GET'])
def get_service_detail(service_id):
    """获取服务详情"""
    try:
        # 尝试从Redis获取缓存
        cache_key = f'service:detail:{service_id}'
        cached_data = redis_client.get(cache_key)
        
        if cached_data:
            # 增加浏览量
            redis_client.zincrby('service:hot', 1, service_id)
            return jsonify({
                'code': 200,
                'data': json.loads(cached_data)
            })
        
        service = Service.query.filter_by(id=service_id, status=1).first()
        
        if not service:
            return jsonify({'code': 404, 'message': '服务不存在'}), 404
        
        result = service.to_dict()
        
        # 添加分类信息
        if service.category:
            result['category_name'] = service.category.name
        
        # 缓存30分钟
        redis_client.setex(cache_key, 1800, json.dumps(result))
        
        # 增加浏览量
        redis_client.zincrby('service:hot', 1, service_id)
        
        return jsonify({
            'code': 200,
            'data': result
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@services_bp.route('/hot', methods=['GET'])
def get_hot_services():
    """获取热门服务"""
    try:
        limit = request.args.get('limit', 10, type=int)
        
        # 从Redis获取热门服务ID
        hot_service_ids = redis_client.zrevrange('service:hot', 0, limit-1, withscores=True)
        
        if not hot_service_ids:
            # 如果没有数据，返回默认推荐
            services = Service.query.filter_by(status=1).limit(limit).all()
        else:
            service_ids = [int(sid) for sid, _ in hot_service_ids]
            services = Service.query.filter(
                Service.id.in_(service_ids),
                Service.status == 1
            ).all()
            
            # 按热度排序
            id_score_map = {int(sid): score for sid, score in hot_service_ids}
            services.sort(key=lambda s: id_score_map.get(s.id, 0), reverse=True)
        
        result = [s.to_dict() for s in services]
        
        return jsonify({
            'code': 200,
            'data': result
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@services_bp.route('/recommend', methods=['GET'])
@jwt_required(optional=True)
def get_recommend_services():
    """获取推荐服务（基于用户画像）"""
    try:
        user_id = get_jwt_identity()
        limit = request.args.get('limit', 10, type=int)
        
        if user_id:
            # 基于用户历史订单推荐
            # 这里可以接入推荐算法
            from app.services.recommendation import get_personalized_recommendations
            services = get_personalized_recommendations(user_id, limit)
        else:
            # 未登录用户返回热门服务
            services = Service.query.filter_by(status=1).limit(limit).all()
        
        result = [s.to_dict() for s in services]
        
        return jsonify({
            'code': 200,
            'data': result
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500