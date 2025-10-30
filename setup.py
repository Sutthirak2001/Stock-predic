import os
import sys
from datetime import datetime
import shutil
import json

def create_directory_structure():
    """
    สร้างโครงสร้างโฟลเดอร์ที่จำเป็น
    """
    print("กำลังสร้างโครงสร้างโฟลเดอร์...")
    
    directories = [
        'data',
        'models',
        'models/BBL',
        'models/KBANK',
        'models/KTB'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"  - สร้างโฟลเดอร์ {directory}")
    
    print("สร้างโครงสร้างโฟลเดอร์เสร็จสมบูรณ์\n")

def setup_database():
    """
    ตั้งค่าฐานข้อมูลเริ่มต้น
    """
    print("กำลังตั้งค่าฐานข้อมูล...")
    
    # ทำการ import หลังจากที่เพิ่ม path แล้ว
    sys.path.append(os.path.abspath('.'))
    
    from stock_app import create_app
    from stock_app.models import db, User
    
    app = create_app()
    
    with app.app_context():
        # สร้างฐานข้อมูลและตาราง
        db.create_all()
        print("  - สร้างตารางในฐานข้อมูลเสร็จสมบูรณ์")
        
        # ตรวจสอบว่ามีผู้ใช้ admin หรือไม่
        if User.query.filter_by(role='admin').first() is None:
            # สร้างผู้ใช้ admin
            admin = User(
                username='admin',
                email='admin@example.com',
                role='admin'
            )
            admin.set_password('admin123')  # รหัสผ่านเริ่มต้น
            
            db.session.add(admin)
            db.session.commit()
            print("  - สร้างผู้ใช้ admin เริ่มต้น (username: admin, password: admin123)")
        else:
            print("  - มีผู้ใช้ admin อยู่แล้ว")
    
    print("ตั้งค่าฐานข้อมูลเสร็จสมบูรณ์\n")

def create_sample_data():
    """
    สร้างข้อมูลตัวอย่างสำหรับการทดสอบ
    """
    print("กำลังสร้างข้อมูลตัวอย่าง...")
    
    from stock_app import create_app
    from stock_app.models import db, StockData
    
    app = create_app()
    
    # สร้างข้อมูลตัวอย่าง
    with app.app_context():
        # ตรวจสอบว่ามีข้อมูลอยู่แล้วหรือไม่
        if StockData.query.count() > 0:
            print("  - มีข้อมูลในฐานข้อมูลอยู่แล้ว ข้ามการสร้างข้อมูลตัวอย่าง")
            return
        
        # สร้างข้อมูลย้อนหลัง 30 วัน
        today = datetime.now().date()
        data_count = 0
        
        for bank_code in ['KBANK', 'BBL', 'KTB']:
            # ค่าเริ่มต้น
            base_price = 100.0 if bank_code == 'KBANK' else (150.0 if bank_code == 'BBL' else 80.0)
            
            for i in range(30):
                days_ago = 29 - i  # เริ่มจาก 29 วันที่แล้ว ไปถึงวันนี้
                date = today - timedelta(days=days_ago)
                
                # สร้างข้อมูลราคาแบบสุ่ม
                change = (np.random.random() - 0.5) * 2  # -1 ถึง 1
                price_change = base_price * 0.01 * change  # เปลี่ยนแปลงไม่เกิน 1%
                
                close_price = base_price + price_change
                open_price = close_price - (np.random.random() * 0.5)
                high_price = max(close_price, open_price) + (np.random.random() * 0.5)
                low_price = min(close_price, open_price) - (np.random.random() * 0.5)
                
                # ปรับค่าเริ่มต้นสำหรับวันถัดไป
                base_price = close_price
                
                # สร้างข้อมูลตัวแปรอื่น ๆ
                stock_data = StockData(
                    bank_code=bank_code,
                    date=date,
                    close_price=close_price,
                    open_price=open_price,
                    high_price=high_price,
                    low_price=low_price,
                    volume=int(np.random.random() * 1000000),
                    percent_change=change * 100,
                    gdp=2.5 + (np.random.random() - 0.5) * 0.1,
                    interest_rate=1.5 + (np.random.random() - 0.5) * 0.1,
                    total_assets=1000000000 + np.random.random() * 10000000,
                    total_equity=500000000 + np.random.random() * 5000000,
                    total_liabilities=500000000 + np.random.random() * 5000000,
                    net_profit=10000000 + np.random.random() * 1000000,
                    eps=5.0 + np.random.random(),
                    pe_ratio=15.0 + np.random.random() * 2,
                    pb_ratio=1.2 + np.random.random() * 0.2,
                    market_cap=200000000 + np.random.random() * 20000000,
                    book_value_per_share=80.0 + np.random.random() * 5,
                    roe_percentage=12.0 + np.random.random(),
                    roa_percentage=8.0 + np.random.random(),
                    de_percentage=50.0 + np.random.random() * 5,
                    quarter=((date.month - 1) // 3) + 1
                )
                
                db.session.add(stock_data)
                data_count += 1
        
        db.session.commit()
        print(f"  - สร้างข้อมูลตัวอย่างเสร็จสมบูรณ์ ({data_count} รายการ)")
    
    print("สร้างข้อมูลตัวอย่างเสร็จสมบูรณ์\n")

def main():
    """
    ฟังก์ชันหลักสำหรับการตั้งค่าระบบ
    """
    print("=" * 60)
    print("การตั้งค่าระบบพยากรณ์ราคาหุ้นธนาคารไทย")
    print("=" * 60)
    
    create_directory_structure()
    setup_database()
    
    choice = input("ต้องการสร้างข้อมูลตัวอย่างสำหรับการทดสอบหรือไม่? (y/n): ").strip().lower()
    if choice == 'y':
        create_sample_data()
    
    print("=" * 60)
    print("การตั้งค่าระบบเสร็จสมบูรณ์")
    print("กรุณารันคำสั่ง `flask run` เพื่อเริ่มใช้งานระบบ")
    print("=" * 60)

if __name__ == "__main__":
    main()