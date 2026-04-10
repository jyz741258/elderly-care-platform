from datetime import datetime
from app import db

class ServiceCategory(db.Model):
    __tablename__ = 'service_categories'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200))
    icon = db.Column(db.String(200))
    sort_order = db.Column(db.Integer, default=0)
    status = db.Column(db.SmallInteger, default=1)
    
    services = db.relationship('Service', backref='category', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'icon': self.icon,
            'sort_order': self.sort_order
        }

class Service(db.Model):
    __tablename__ = 'services'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    category_id = db.Column(db.Integer, db.ForeignKey('service_categories.id'))
    
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(db.String(20), default='次')
    duration = db.Column(db.Integer, comment='服务时长(分钟)')
    
    # 服务图片
    cover_image = db.Column(db.String(200))
    detail_images = db.Column(db.JSON)
    
    # 服务标签
    tags = db.Column(db.JSON)
    
    # 适用人群
    suitable_for = db.Column(db.String(200))
    
    # 注意事项
    precautions = db.Column(db.Text)
    
    status = db.Column(db.SmallInteger, default=1)
    sort_order = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    # 关联订单
    orders = db.relationship('Order', backref='service', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'category_id': self.category_id,
            'name': self.name,
            'description': self.description,
            'price': float(self.price),
            'unit': self.unit,
            'duration': self.duration,
            'cover_image': self.cover_image,
            'detail_images': self.detail_images,
            'tags': self.tags,
            'suitable_for': self.suitable_for,
            'precautions': self.precautions
        }