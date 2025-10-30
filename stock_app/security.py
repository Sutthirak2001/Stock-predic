from functools import wraps
from flask import abort, redirect, url_for, flash, request, current_app
from flask_login import current_user
import re
import bleach

def admin_required(f):
    """
    Decorator เพื่อตรวจสอบสิทธิ์ admin
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('คุณไม่มีสิทธิ์เข้าถึงหน้านี้', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

def sanitize_input(text):
    """
    ทำความสะอาดข้อมูลนำเข้าเพื่อป้องกัน XSS
    """
    if text is None:
        return None
    return bleach.clean(str(text).strip())

def validate_date_format(date_str):
    """
    ตรวจสอบรูปแบบวันที่ (YYYY-MM-DD)
    """
    if not date_str:
        return False
    pattern = r'^\d{4}-\d{2}-\d{2}$'
    return bool(re.match(pattern, date_str))

def validate_numeric(value):
    """
    ตรวจสอบว่าค่าเป็นตัวเลขหรือไม่
    """
    if value is None:
        return True  # อนุญาตให้เป็น None
    try:
        float(value)
        return True
    except (ValueError, TypeError):
        return False

def log_activity(action, details=None):
    """
    บันทึกกิจกรรมผู้ใช้
    """
    from stock_app.models import db, ActivityLog
    
    user_id = current_user.id if current_user.is_authenticated else None
    ip_address = request.remote_addr
    user_agent = request.user_agent.string
    
    log = ActivityLog(
        user_id=user_id,
        action=action,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    db.session.add(log)
    try:
        db.session.commit()
    except:
        db.session.rollback()
        current_app.logger.error(f"ไม่สามารถบันทึกกิจกรรม: {action}")