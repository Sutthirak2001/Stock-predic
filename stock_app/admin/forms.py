from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, FloatField, IntegerField, DateField, SubmitField
from wtforms.validators import DataRequired, Email, Length, Optional
from stock_app.models import User

class UserForm(FlaskForm):
    username = StringField('ชื่อผู้ใช้', validators=[
        DataRequired(),
        Length(min=3, max=64)
    ])
    email = StringField('อีเมล', validators=[
        DataRequired(),
        Email(),
        Length(max=120)
    ])
    password = PasswordField('รหัสผ่าน', validators=[
        Optional(),
        Length(min=8, message='รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร')
    ], description='ปล่อยว่างไว้หากไม่ต้องการเปลี่ยนรหัสผ่าน')
    role = SelectField('สิทธิ์การใช้งาน', choices=[
        ('user', 'ผู้ใช้ทั่วไป'),
        ('admin', 'ผู้ดูแลระบบ')
    ])
    submit = SubmitField('บันทึก')
    
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user and (not hasattr(self, 'id') or user.id != self.id.data):
            raise ValidationError('ชื่อผู้ใช้นี้ถูกใช้ไปแล้ว กรุณาเลือกชื่ออื่น')
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user and (not hasattr(self, 'id') or user.id != self.id.data):
            raise ValidationError('อีเมลนี้ถูกใช้ไปแล้ว กรุณาใช้อีเมลอื่น')
# ปรับในไฟล์ stock_app/admin/forms.py - ส่วนของ StockDataForm

# เพิ่มคอลัมน์สำหรับ Quarter เพื่อให้ตรงกับ dataset ของคุณ
class StockDataForm(FlaskForm):
    bank_code = SelectField('รหัสธนาคาร', validators=[DataRequired()])
    date = DateField('วันที่', validators=[DataRequired()], format='%Y-%m-%d')
    quarter = SelectField('ไตรมาส', choices=[(1, '1'), (2, '2'), (3, '3'), (4, '4')], coerce=int)
    
    # ข้อมูลราคาหุ้น
    close_price = FloatField('ราคาปิด', validators=[DataRequired()])
    open_price = FloatField('ราคาเปิด', validators=[DataRequired()])
    high_price = FloatField('ราคาสูงสุด', validators=[DataRequired()])
    low_price = FloatField('ราคาต่ำสุด', validators=[DataRequired()])
    volume = IntegerField('ปริมาณการซื้อขาย', validators=[DataRequired()])
    percent_change = FloatField('เปอร์เซ็นต์การเปลี่ยนแปลง', validators=[Optional()])
    
    # ข้อมูลเศรษฐกิจ
    gdp = FloatField('GDP', validators=[Optional()])
    interest_rate = FloatField('อัตราดอกเบี้ย', validators=[Optional()])
    
    # ข้อมูลบัญชี
    total_assets = FloatField('สินทรัพย์รวม', validators=[Optional()])
    total_equity = FloatField('ส่วนของผู้ถือหุ้น', validators=[Optional()])
    total_liabilities = FloatField('หนี้สินรวม', validators=[Optional()])
    net_profit = FloatField('กำไรสุทธิ', validators=[Optional()])
    eps = FloatField('กำไรต่อหุ้น (EPS)', validators=[Optional()])
    pe_ratio = FloatField('P/E Ratio', validators=[Optional()])
    pb_ratio = FloatField('P/BV Ratio', validators=[Optional()])
    market_cap = FloatField('มูลค่าตลาด', validators=[Optional()])
    book_value_per_share = FloatField('มูลค่าทางบัญชีต่อหุ้น', validators=[Optional()])
    roe_percentage = FloatField('อัตราผลตอบแทนผู้ถือหุ้น (ROE%)', validators=[Optional()])
    roa_percentage = FloatField('อัตราผลตอบแทนจากสินทรัพย์ (ROA%)', validators=[Optional()])
    de_percentage = FloatField('อัตราส่วนหนี้สินต่อทุน (D/E%)', validators=[Optional()])
    
    submit = SubmitField('บันทึก')