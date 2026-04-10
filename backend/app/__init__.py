from flask import Flask
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
import redis
import logging
from config.settings import config

db = SQLAlchemy()
jwt = JWTManager()
migrate = Migrate()
redis_client = None

def create_app(config_name='default'):
    app = Flask(__name__)
    
    # 加载配置
    app.config.from_object(config[config_name])
    
    # 初始化扩展
    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    CORS(app, origins=['http://localhost', 'http://localhost:80', 'http://localhost:8080', 'http://localhost:3000'])
    
    # 初始化Redis
    global redis_client
    redis_client = redis.Redis(
        host=app.config['REDIS_HOST'],
        port=app.config['REDIS_PORT'],
        password=app.config['REDIS_PASSWORD'],
        db=app.config['REDIS_DB'],
        decode_responses=True
    )
    
    # 配置日志
    setup_logging(app)

    # 显式导入模型，确保 db.create_all() 可创建完整表结构
    from app.models.mysql.user import User  # noqa: F401
    from app.models.mysql.address import Address  # noqa: F401
    from app.models.mysql.service import ServiceCategory, Service  # noqa: F401
    from app.models.mysql.order import Order  # noqa: F401
    from app.models.mysql.review import Review  # noqa: F401
    from app.models.mysql.complaint import Complaint  # noqa: F401
    
    # 注册蓝图
    from app.api.auth import auth_bp
    from app.api.v1.services import services_bp
    from app.api.v1.orders import orders_bp
    from app.api.v1.users import users_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(services_bp, url_prefix='/api/v1/services')
    app.register_blueprint(orders_bp, url_prefix='/api/v1/orders')
    app.register_blueprint(users_bp, url_prefix='/api/v1/users')
    
    return app

def setup_logging(app):
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('logs/app.log'),
            logging.StreamHandler()
        ]
    )