from datetime import datetime
from app import db
import bcrypt

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(11), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    real_name = db.Column(db.String(50))
    id_card = db.Column(db.String(18), unique=True)
    gender = db.Column(db.Enum('M', 'F'), default='M')
    age = db.Column(db.Integer)
    
    # 用户类型：1-普通用户 2-护理人员 3-管理员
    user_type = db.Column(db.SmallInteger, default=1)
    
    # 紧急联系人
    emergency_contact = db.Column(db.String(50))
    emergency_phone = db.Column(db.String(11))
    
    # 健康信息
    medical_history = db.Column(db.Text)
    allergies = db.Column(db.Text)
    
    # 状态：0-禁用 1-正常
    status = db.Column(db.SmallInteger, default=1)
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    # 关联地址
    addresses = db.relationship('Address', backref='user', lazy='dynamic')
    # 关联订单（显式指定 user_id，避免与 nurse_id 外键冲突）
    orders = db.relationship('Order', foreign_keys='Order.user_id', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        salt = bcrypt.gensalt()
        self.password_hash = bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
    
    def check_password(self, password):
        return bcrypt.checkpw(password.encode('utf-8'), self.password_hash.encode('utf-8'))
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'phone': self.phone,
            'real_name': self.real_name,
            'gender': self.gender,
            'age': self.age,
            'user_type': self.user_type,
            'emergency_contact': self.emergency_contact,
            'emergency_phone': self.emergency_phone,
            'medical_history': self.medical_history,
            'allergies': self.allergies,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }