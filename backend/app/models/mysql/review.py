from datetime import datetime
from app import db

class Review(db.Model):
    __tablename__ = 'reviews'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('services.id'), nullable=False)
    
    # 评分 1-5星
    rating = db.Column(db.SmallInteger, nullable=False)
    content = db.Column(db.Text)
    images = db.Column(db.JSON)
    
    # 是否匿名
    is_anonymous = db.Column(db.Boolean, default=False)
    
    # 商家回复
    reply_content = db.Column(db.Text)
    reply_time = db.Column(db.DateTime)
    
    # 有用数
    helpful_count = db.Column(db.Integer, default=0)
    
    status = db.Column(db.SmallInteger, default=1)  # 1-正常 0-隐藏
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'user_id': self.user_id if not self.is_anonymous else None,
            'service_id': self.service_id,
            'rating': self.rating,
            'content': self.content,
            'images': self.images,
            'is_anonymous': self.is_anonymous,
            'reply_content': self.reply_content,
            'reply_time': self.reply_time.isoformat() if self.reply_time else None,
            'helpful_count': self.helpful_count,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }