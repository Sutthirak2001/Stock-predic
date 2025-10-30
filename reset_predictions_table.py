# สร้างไฟล์ reset_predictions_table.py
from stock_app import create_app
from stock_app.models import db, Prediction

app = create_app()

with app.app_context():
    # ลบและสร้างตาราง predictions ใหม่
    Prediction.__table__.drop(db.engine, checkfirst=True)
    Prediction.__table__.create(db.engine)
    print("ตาราง predictions ถูกรีเซ็ตแล้ว")