from flask import jsonify
from sqlalchemy import text, inspect
from sqlalchemy.exc import OperationalError
import time
from datetime import date, timedelta
from app import create_app, db
from app.models.mysql.service import ServiceCategory, Service
from app.models.mysql.user import User
from app.models.mysql.address import Address
from app.models.mysql.order import Order

app = create_app()


@app.route('/health')
def health():
    return jsonify({"status": "ok", "message": "Elderly Care Platform Running"})


def seed_basic_data():
    if ServiceCategory.query.count() > 0:
        return

    categories = [
        ServiceCategory(name='上门护理', description='专业护理人员上门服务', sort_order=1),
        ServiceCategory(name='康复理疗', description='康复训练与理疗服务', sort_order=2),
        ServiceCategory(name='陪诊服务', description='陪同就医、取药服务', sort_order=3),
        ServiceCategory(name='健康咨询', description='在线健康咨询指导', sort_order=4),
    ]
    db.session.add_all(categories)
    db.session.flush()

    services = [
        Service(category_id=categories[0].id, name='基础护理', description='血压测量、血糖监测等', price=199, duration=60),
        Service(category_id=categories[0].id, name='专业护理', description='伤口护理、管道护理等', price=299, duration=90),
        Service(category_id=categories[1].id, name='康复按摩', description='专业康复按摩服务', price=159, duration=45),
        Service(category_id=categories[2].id, name='全程陪诊', description='陪同就医全程服务', price=99, duration=120),
    ]
    db.session.add_all(services)
    db.session.commit()


def seed_default_users():
    default_users = [
        {
            "username": "elder_demo",
            "phone": "13800000001",
            "password": "123456",
            "real_name": "示例老人用户",
            "user_type": 1,
        },
        {
            "username": "caregiver_demo",
            "phone": "13800000002",
            "password": "123456",
            "real_name": "示例护工用户",
            "user_type": 2,
        },
        {
            "username": "admin_demo",
            "phone": "13800000003",
            "password": "123456",
            "real_name": "示例管理员用户",
            "user_type": 3,
        },
        {
            "username": "elder_demo_2",
            "phone": "13800000011",
            "password": "123456",
            "real_name": "演示老人用户2",
            "user_type": 1,
        },
        {
            "username": "caregiver_demo_2",
            "phone": "13800000012",
            "password": "123456",
            "real_name": "演示护工用户2",
            "user_type": 2,
        },
        {
            "username": "admin_demo_2",
            "phone": "13800000013",
            "password": "123456",
            "real_name": "演示管理员用户2",
            "user_type": 3,
        },
    ]

    for item in default_users:
        exists_user = User.query.filter(
            (User.username == item["username"]) | (User.phone == item["phone"])
        ).first()
        if exists_user:
            continue

        user = User(
            username=item["username"],
            phone=item["phone"],
            real_name=item["real_name"],
            user_type=item["user_type"],
            status=1,
        )
        user.set_password(item["password"])
        db.session.add(user)

    db.session.commit()


def seed_demo_orders():
    elder = User.query.filter_by(username='elder_demo').first()
    caregiver = User.query.filter_by(username='caregiver_demo').first()
    if not elder:
        return

    address = Address.query.filter_by(user_id=elder.id).first()
    if not address:
        address = Address(
            user_id=elder.id,
            contact_name=elder.real_name or elder.username,
            contact_phone=elder.phone,
            province='北京市',
            city='北京市',
            district='朝阳区',
            detail_address='建国路 88 号',
            is_default=True,
            label='家'
        )
        db.session.add(address)
        db.session.flush()

    services = Service.query.order_by(Service.id.asc()).limit(4).all()
    if not services:
        return

    if Order.query.filter_by(user_id=elder.id).count() > 0:
        return

    today = date.today()
    demo_statuses = [1, 2, 3, 4, 5]
    for i, status in enumerate(demo_statuses):
        svc = services[i % len(services)]
        order = Order(
            order_no=f'ECDEMO{today.strftime("%Y%m%d")}{i+1:04d}',
            user_id=elder.id,
            service_id=svc.id,
            address_id=address.id,
            nurse_id=caregiver.id if caregiver else None,
            appointment_date=today + timedelta(days=i + 1),
            appointment_time='10:00',
            quantity=1,
            unit_price=svc.price,
            total_amount=svc.price,
            status=status,
            remark='系统演示订单'
        )
        db.session.add(order)

    db.session.commit()


def ensure_schema_compat():
    # 兼容历史数据库：为旧表补齐新版本字段，避免容器启动失败
    required_columns = {
        "service_categories": {
            "icon": "VARCHAR(200) NULL",
        },
        "services": {
            "sort_order": "INT DEFAULT 0",
            "cover_image": "VARCHAR(200) NULL",
            "detail_images": "JSON NULL",
            "tags": "JSON NULL",
            "suitable_for": "VARCHAR(200) NULL",
            "precautions": "TEXT NULL",
            "created_at": "DATETIME NULL",
            "updated_at": "DATETIME NULL",
        },
        "users": {
            "real_name": "VARCHAR(50) NULL",
            "user_type": "SMALLINT DEFAULT 1",
            "status": "SMALLINT DEFAULT 1",
            "created_at": "DATETIME NULL",
            "updated_at": "DATETIME NULL",
        },
    }

    inspector = inspect(db.engine)
    with db.engine.begin() as conn:
        for table_name, columns in required_columns.items():
            if table_name not in inspector.get_table_names():
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
            for col_name, col_def in columns.items():
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))


def init_db():
    max_retries = 10
    retry_delay_seconds = 3

    with app.app_context():
        last_error = None
        for i in range(max_retries):
            try:
                db.create_all()
                ensure_schema_compat()
                seed_basic_data()
                seed_default_users()
                seed_demo_orders()
                return
            except OperationalError as e:
                last_error = e
                if i < max_retries - 1:
                    time.sleep(retry_delay_seconds)
                    continue
                raise last_error


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)