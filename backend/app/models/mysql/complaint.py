from datetime import datetime
from app import db
import random
import string

class Complaint(db.Model):
    __tablename__ = 'complaints'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    complaint_no = db.Column(db.String(32), unique=True, nullable=False)
    
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    complaint_type = db.Column(db.String(50), nullable=False)  # 服务质量、态度问题、收费问题、其他
    content = db.Column(db.Text, nullable=False)
    images = db.Column(db.JSON)
    contact_phone = db.Column(db.String(11), nullable=False)
    
    # 状态：0-待处理 1-处理中 2-已解决 3-已关闭
    status = db.Column(db.SmallInteger, default=0)
    
    # 处理信息
    handler_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    handle_result = db.Column(db.Text)
    handle_time = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.complaint_no:
            self.complaint_no = self.generate_complaint_no()
    
    @staticmethod
    def generate_complaint_no():
        date_str = datetime.now().strftime('%Y%m%d')
        random_str = ''.join(random.choices(string.digits, k=6))
        return f'CP{date_str}{random_str}'
    
    def to_dict(self):
        return {
            'id': self.id,
            'complaint_no': self.complaint_no,
            'order_id': self.order_id,
            'complaint_type': self.complaint_type,
            'content': self.content,
            'images': self.images,
            'status': self.status,
            'status_text': ['待处理', '处理中', '已解决', '已关闭'][self.status],
            'handle_result': self.handle_result,
            'handle_time': self.handle_time.isoformat() if self.handle_time else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }