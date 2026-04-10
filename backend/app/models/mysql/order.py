from datetime import datetime
from app import db

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_no = db.Column(db.String(32), unique=True, nullable=False, index=True)
    
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('services.id'), nullable=False)
    address_id = db.Column(db.Integer, db.ForeignKey('addresses.id'), nullable=False)
    
    # 护理人员ID
    nurse_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # 预约时间
    appointment_date = db.Column(db.Date, nullable=False)
    appointment_time = db.Column(db.String(20), nullable=False)
    
    # 服务数量
    quantity = db.Column(db.Integer, default=1)
    
    # 金额
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    
    # 订单状态：0-已取消 1-待支付 2-已支付 3-服务中 4-已完成 5-已评价
    status = db.Column(db.SmallInteger, default=1)
    
    # 支付信息
    pay_method = db.Column(db.String(20))
    pay_time = db.Column(db.DateTime)
    
    # 备注
    remark = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    # 关联评价
    review = db.relationship('Review', backref='order', uselist=False, lazy='joined')
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_no': self.order_no,
            'user_id': self.user_id,
            'service_id': self.service_id,
            'address_id': self.address_id,
            'nurse_id': self.nurse_id,
            'appointment_date': self.appointment_date.isoformat() if self.appointment_date else None,
            'appointment_time': self.appointment_time,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price),
            'total_amount': float(self.total_amount),
            'status': self.status,
            'pay_method': self.pay_method,
            'pay_time': self.pay_time.isoformat() if self.pay_time else None,
            'remark': self.remark,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'service': self.service.to_dict() if self.service else None
        }