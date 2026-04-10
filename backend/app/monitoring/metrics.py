"""
性能监控模块 - 收集和暴露应用指标
"""
import time
import threading
from functools import wraps
from flask import request, g
from app import redis_client
import json
from datetime import datetime, timedelta
import psutil

class MetricsCollector:
    """指标收集器"""
    
    def __init__(self):
        self.metrics_prefix = "metrics:"
        self.lock = threading.Lock()
    
    def record_request(self, endpoint, method, status_code, duration):
        """记录请求指标"""
        now = datetime.now()
        minute_key = now.strftime("%Y%m%d%H%M")
        hour_key = now.strftime("%Y%m%d%H")
        
        pipeline = redis_client.pipeline()
        
        # 请求计数
        pipeline.hincrby(f"{self.metrics_prefix}requests:total", endpoint, 1)
        pipeline.hincrby(f"{self.metrics_prefix}requests:{minute_key}", endpoint, 1)
        
        # 响应时间
        pipeline.lpush(f"{self.metrics_prefix}latency:{endpoint}", duration)
        pipeline.ltrim(f"{self.metrics_prefix}latency:{endpoint}", 0, 999)
        
        # 状态码统计
        pipeline.hincrby(f"{self.metrics_prefix}status:{endpoint}", str(status_code), 1)
        
        pipeline.execute()
    
    def record_db_query(self, query_type, duration):
        """记录数据库查询指标"""
        pipeline = redis_client.pipeline()
        pipeline.lpush(f"{self.metrics_prefix}db:latency:{query_type}", duration)
        pipeline.ltrim(f"{self.metrics_prefix}db:latency:{query_type}", 0, 999)
        pipeline.hincrby(f"{self.metrics_prefix}db:queries", query_type, 1)
        pipeline.execute()
    
    def record_cache_hit(self, cache_name, hit):
        """记录缓存命中率"""
        key = f"{self.metrics_prefix}cache:{cache_name}"
        redis_client.hincrby(key, "total", 1)
        if hit:
            redis_client.hincrby(key, "hits", 1)
    
    def record_error(self, error_type, endpoint):
        """记录错误"""
        now = datetime.now()
        hour_key = now.strftime("%Y%m%d%H")
        
        pipeline = redis_client.pipeline()
        pipeline.hincrby(f"{self.metrics_prefix}errors:total", error_type, 1)
        pipeline.hincrby(f"{self.metrics_prefix}errors:{hour_key}", f"{endpoint}:{error_type}", 1)
        pipeline.execute()
    
    def get_system_metrics(self):
        """获取系统指标"""
        return {
            "cpu_percent": psutil.cpu_percent(interval=1),
            "memory_percent": psutil.virtual_memory().percent,
            "disk_usage": psutil.disk_usage('/').percent,
            "timestamp": datetime.now().isoformat()
        }
    
    def get_application_metrics(self):
        """获取应用指标"""
        metrics = {}
        
        # 获取请求总数
        total_requests = redis_client.hgetall(f"{self.metrics_prefix}requests:total")
        metrics["total_requests"] = {
            k: int(v) for k, v in total_requests.items()
        }
        
        # 计算平均响应时间
        avg_latency = {}
        for key in redis_client.keys(f"{self.metrics_prefix}latency:*"):
            endpoint = key.decode().split(":")[-1]
            latencies = redis_client.lrange(key, 0, -1)
            if latencies:
                avg = sum(float(l) for l in latencies) / len(latencies)
                avg_latency[endpoint] = round(avg, 3)
        metrics["avg_latency_ms"] = avg_latency
        
        # 获取错误统计
        errors = redis_client.hgetall(f"{self.metrics_prefix}errors:total")
        metrics["errors"] = {k: int(v) for k, v in errors.items()}
        
        # 获取缓存命中率
        cache_stats = {}
        for key in redis_client.keys(f"{self.metrics_prefix}cache:*"):
            cache_name = key.decode().split(":")[-1]
            stats = redis_client.hgetall(key)
            total = int(stats.get(b"total", 0))
            hits = int(stats.get(b"hits", 0))
            hit_rate = (hits / total * 100) if total > 0 else 0
            cache_stats[cache_name] = {
                "total": total,
                "hits": hits,
                "hit_rate": round(hit_rate, 2)
            }
        metrics["cache_stats"] = cache_stats
        
        return metrics


# 全局指标收集器
metrics_collector = MetricsCollector()


def track_request():
    """请求追踪装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            start_time = time.time()
            
            try:
                response = f(*args, **kwargs)
                status_code = response[1] if isinstance(response, tuple) else 200
                return response
            except Exception as e:
                status_code = 500
                metrics_collector.record_error(
                    type(e).__name__,
                    request.endpoint
                )
                raise
            finally:
                duration = (time.time() - start_time) * 1000
                metrics_collector.record_request(
                    request.endpoint,
                    request.method,
                    status_code,
                    duration
                )
        
        return decorated
    return decorator


def track_db_query(query_type):
    """数据库查询追踪装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            start_time = time.time()
            try:
                return f(*args, **kwargs)
            finally:
                duration = (time.time() - start_time) * 1000
                metrics_collector.record_db_query(query_type, duration)
        return decorated
    return decorator


class HealthChecker:
    """健康检查器"""
    
    @staticmethod
    def check_mysql():
        """检查MySQL连接"""
        try:
            from app import db
            db.session.execute("SELECT 1")
            return {"status": "healthy", "message": "MySQL connected"}
        except Exception as e:
            return {"status": "unhealthy", "message": str(e)}
    
    @staticmethod
    def check_redis():
        """检查Redis连接"""
        try:
            redis_client.ping()
            return {"status": "healthy", "message": "Redis connected"}
        except Exception as e:
            return {"status": "unhealthy", "message": str(e)}
    
    @staticmethod
    def check_all():
        """全面健康检查"""
        return {
            "mysql": HealthChecker.check_mysql(),
            "redis": HealthChecker.check_redis(),
            "timestamp": datetime.now().isoformat()
        }