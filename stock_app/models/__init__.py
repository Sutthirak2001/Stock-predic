from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin






from werkzeug.security import generate_password_hash, check_password_hash


db = SQLAlchemy()


# โมเดลผู้ใช้
class User(UserMixin, db.Model):
    __tablename__ = 'users'
   
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default='user')  # 'user' หรือ 'admin'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
   
    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method='sha256')
       
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
   
    def is_admin(self):
        return self.role == 'admin'
   
    def __repr__(self):
        return f'<User {self.username}>'


# โมเดลข้อมูลหุ้น
class StockData(db.Model):
    __tablename__ = 'stock_data'
   
    id = db.Column(db.Integer, primary_key=True)
    bank_code = db.Column(db.String(10), nullable=False)  # 'KBANK', 'BBL', 'KTB'
    date = db.Column(db.Date, nullable=False)
    close_price = db.Column(db.Float, nullable=False)
    open_price = db.Column(db.Float, nullable=False)
    high_price = db.Column(db.Float, nullable=False)
    low_price = db.Column(db.Float, nullable=False)
    volume = db.Column(db.BigInteger, nullable=False)
    percent_change = db.Column(db.Float)
   
    # ข้อมูลเศรษฐกิจ
    gdp = db.Column(db.Float)
    interest_rate = db.Column(db.Float)
   
    # ข้อมูลบัญชี
    total_assets = db.Column(db.Float)
    total_equity = db.Column(db.Float)
    total_liabilities = db.Column(db.Float)
    net_profit = db.Column(db.Float)
    eps = db.Column(db.Float)
    pe_ratio = db.Column(db.Float)
    pb_ratio = db.Column(db.Float)
    market_cap = db.Column(db.Float)
    book_value_per_share = db.Column(db.Float)
    roe_percentage = db.Column(db.Float)
    roa_percentage = db.Column(db.Float)
    de_percentage = db.Column(db.Float)
    quarter = db.Column(db.Integer)
   
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
   
    # Constraint เพื่อป้องกันการซ้ำซ้อนของข้อมูล
    __table_args__ = (
        db.UniqueConstraint('bank_code', 'date', name='uix_bank_date'),
    )
   
    def __repr__(self):
        return f'<StockData {self.bank_code} - {self.date}>'


# โมเดลการพยากรณ์
class Prediction(db.Model):
    __tablename__ = 'predictions'
    
    id = db.Column(db.Integer, primary_key=True)
    bank_code = db.Column(db.String(10), nullable=False)
    prediction_date = db.Column(db.Date, nullable=False)  # วันที่ทำการพยากรณ์
    target_date = db.Column(db.Date, nullable=False)      # วันที่จะเกิดจริง
    days_ahead = db.Column(db.Integer, nullable=False)    # จำนวนวันล่วงหน้า
    predicted_price = db.Column(db.Float, nullable=False) # ราคาที่พยากรณ์
    actual_price = db.Column(db.Float, nullable=True)     # ราคาจริง (เมื่อถึงวันที่พยากรณ์)
    day_change_percentage = db.Column(db.Float, nullable=True)  # เปอร์เซ็นต์การเปลี่ยนแปลงจากวันก่อนหน้า
    model_version = db.Column(db.String(10), nullable=True)  # เวอร์ชันของโมเดลที่ใช้ในการพยากรณ์
    
    def __repr__(self):
        return f"<Prediction: {self.bank_code}, {self.target_date}, {self.predicted_price}>"
   
    def __repr__(self):
        return f'<Prediction {self.bank_code} - {self.target_date}>'
   
class ActivityLog(db.Model):
    """
    โมเดลสำหรับเก็บบันทึกกิจกรรมในระบบ
    """
    __tablename__ = 'activity_logs'
   
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(50), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
   
    user = db.relationship('User', backref=db.backref('activities', lazy=True))
   
    def __repr__(self):
        return f'<ActivityLog {self.action} by {self.user_id} at {self.timestamp}>'
