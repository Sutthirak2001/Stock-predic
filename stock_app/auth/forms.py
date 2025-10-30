from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError
from stock_app.models import User

class LoginForm(FlaskForm):
    username = StringField('ชื่อผู้ใช้', validators=[DataRequired()])
    password = PasswordField('รหัสผ่าน', validators=[DataRequired()])
    remember_me = BooleanField('จำการเข้าสู่ระบบ')
    submit = SubmitField('เข้าสู่ระบบ')

class RegistrationForm(FlaskForm):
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
        DataRequired(),
        Length(min=8, message='รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร')
    ])
    password2 = PasswordField('ยืนยันรหัสผ่าน', validators=[
        DataRequired(),
        EqualTo('password', message='รหัสผ่านไม่ตรงกัน')
    ])
    submit = SubmitField('ลงทะเบียน')

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('ชื่อผู้ใช้นี้ถูกใช้ไปแล้ว กรุณาเลือกชื่ออื่น')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('อีเมลนี้ถูกใช้ไปแล้ว กรุณาใช้อีเมลอื่น')