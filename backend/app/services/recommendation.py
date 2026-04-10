"""
推荐服务 - 提供个性化推荐接口
"""
import json
import redis
import os
from app.models.mysql.service import Service
from app.models.mysql.order import Order
from sqlalchemy import func

redis_client = redis.Redis(
    host=os.getenv('REDIS_HOST', 'localhost'),
    port=int(os.getenv('REDIS_PORT', 6379)),
    password=os.getenv('REDIS_PASSWORD', ''),
    decode_responses=True
)

def get_personalized_recommendations(user_id, limit=10):
    """获取个性化推荐"""
    # 尝试从Redis获取缓存的推荐结果
    cache_key = f"recommendations:user:{user_id}"
    cached = redis_client.get(cache_key)
    
    if cached:
        rec_data = json.loads(cached)
        service_ids = [item['service_id'] for item in rec_data[:limit]]
        services = Service.query.filter(Service.id.in_(service_ids)).all()
        
        # 按推荐分数排序
        score_map = {item['service_id']: item['final_score'] for item in rec_data}
        services.sort(key=lambda s: score_map.get(s.id, 0), reverse=True)
        return services
    
    # 没有缓存时使用简单规则推荐
    return get_rule_based_recommendations(user_id, limit)


def get_rule_based_recommendations(user_id, limit=10):
    """基于规则的推荐（兜底方案）"""
    # 获取用户历史购买的服务类别
    user_orders = Order.query.filter_by(user_id=user_id).all()
    
    if user_orders:
        # 统计用户偏好的类别
        category_counts = {}
        for order in user_orders:
            if order.service and order.service.category_id:
                cat_id = order.service.category_id
                category_counts[cat_id] = category_counts.get(cat_id, 0) + 1
        
        # 找出最喜欢的类别
        if category_counts:
            fav_category = max(category_counts, key=category_counts.get)
            # 推荐该类别下的热门服务
            services = Service.query.filter_by(
                category_id=fav_category, 
                status=1
            ).order_by(func.random()).limit(limit).all()
            return services
    
    # 新用户推荐热门服务
    return Service.query.filter_by(status=1).order_by(func.random()).limit(limit).all()


def get_hot_services(limit=10):
    """获取热门服务"""
    cache_key = "recommendations:hot"
    cached = redis_client.get(cache_key)
    
    if cached:
        service_ids = json.loads(cached)
        services = Service.query.filter(Service.id.in_(service_ids)).all()
        # 保持顺序
        id_order = {sid: i for i, sid in enumerate(service_ids)}
        services.sort(key=lambda s: id_order.get(s.id, 999))
        return services
    
    # 从数据库查询热门服务
    services = Service.query.filter_by(status=1).order_by(
        Service.sort_order
    ).limit(limit).all()
    
    # 缓存1小时
    service_ids = [s.id for s in services]
    redis_client.setex(cache_key, 3600, json.dumps(service_ids))
    
    return services


def get_similar_services(service_id, limit=5):
    """获取相似服务"""
    service = Service.query.get(service_id)
    if not service:
        return []
    
    # 同类别下的其他服务
    similar = Service.query.filter(
        Service.category_id == service.category_id,
        Service.id != service_id,
        Service.status == 1
    ).limit(limit).all()
    
    return similar