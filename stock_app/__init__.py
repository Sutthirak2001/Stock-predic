import os
from flask import Flask
from flask_login import LoginManager
from flask_migrate import Migrate
from datetime import datetime

login_manager = LoginManager()
migrate = Migrate()

def create_app(config_name=None):
    from stock_app.models import db, User  # ย้ายการ import มาอยู่ในฟังก์ชัน
    
    app = Flask(__name__)
    
    # กำหนดค่าการตั้งค่า
    from config import config
    env = config_name or os.environ.get('FLASK_ENV', 'development')
    app.config.from_object(config.get(env, config['default']))
    
    # ตรวจสอบโครงสร้างโฟลเดอร์ที่จำเป็น
    _check_required_directories(app)
    
    # ตั้งค่าฐานข้อมูล
    db.init_app(app)
    migrate.init_app(app, db)    
    # ตั้งค่า login manager
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'กรุณาเข้าสู่ระบบเพื่อเข้าถึงหน้านี้'
    login_manager.login_message_category = 'info'
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    # ลงทะเบียน blueprints
    from stock_app.auth.routes import auth_bp
    from stock_app.dashboard.routes import dashboard_bp
    from stock_app.admin.routes import admin_bp
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # สร้าง context processor สำหรับใช้ในทุก template
    @app.context_processor
    def inject_now():
        return {'now': datetime.utcnow()}

    # สร้างโครงสร้างฐานข้อมูลและ admin user
    with app.app_context():
        # สร้างโครงสร้างฐานข้อมูลถ้ายังไม่มี
        db.create_all()
        
        # สร้าง admin user เริ่มต้นถ้ายังไม่มีผู้ใช้ในระบบ
        if User.query.count() == 0:
            admin = User(
                username='admin',
                email='admin@example.com',
                role='admin'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
    
    return app

def _check_required_directories(app):
    """
    ตรวจสอบและสร้างโครงสร้างโฟลเดอร์ที่จำเป็น
    """
    model_dirs = [
        os.path.join(app.root_path, '../models'),
        os.path.join(app.root_path, '../models/KBANK'),
        os.path.join(app.root_path, '../models/BBL'),
        os.path.join(app.root_path, '../models/KTB')
    ]
    
    data_dir = os.path.join(app.root_path, '../data')
    
    # สร้างโฟลเดอร์ถ้ายังไม่มี
    for directory in [*model_dirs, data_dir]:
        if not os.path.exists(directory):
            os.makedirs(directory)
            app.logger.info(f"สร้างโฟลเดอร์ {directory}")