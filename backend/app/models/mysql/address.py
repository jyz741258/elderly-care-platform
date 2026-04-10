from datetime import datetime
from app import db

class Address(db.Model):
    __tablename__ = 'addresses'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    contact_name = db.Column(db.String(50), nullable=False)
    contact_phone = db.Column(db.String(11), nullable=False)
    province = db.Column(db.String(20))
    city = db.Column(db.String(20))
    district = db.Column(db.String(20))
    detail_address = db.Column(db.String(200), nullable=False)
    
    # 是否默认地址
    is_default = db.Column(db.Boolean, default=False)
    
    # 地址标签：家、公司、其他
    label = db.Column(db.String(20), default='家')
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'contact_name': self.contact_name,
            'contact_phone': self.contact_phone,
            'province': self.province,
            'city': self.city,
            'district': self.district,
            'detail_address': self.detail_address,
            'full_address': f"{self.province}{self.city}{self.district}{self.detail_address}",
            'is_default': self.is_default,
            'label': self.label
        }