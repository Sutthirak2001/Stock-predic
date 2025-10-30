import os
import sys
import unittest
from datetime import datetime, timedelta

# เพิ่ม path เพื่อให้ import แพ็คเกจได้
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from stock_app import create_app
from stock_app.models import db, User, StockData

class StockPredictionTestCase(unittest.TestCase):
    """ทดสอบการทำงานของแอปพลิเคชัน Stock Prediction"""

    def setUp(self):
        """เตรียมสภาพแวดล้อมสำหรับการทดสอบ"""
        self.app = create_app('testing')
        self.app.config['TESTING'] = True
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()
        
        with self.app.app_context():
            db.create_all()
            
            # สร้างผู้ใช้ทดสอบ
            admin = User(username='admin_test', email='admin@test.com', role='admin')
            admin.set_password('password123')
            
            user = User(username='user_test', email='user@test.com', role='user')
            user.set_password('password123')
            
            db.session.add_all([admin, user])
            
            # สร้างข้อมูลหุ้นทดสอบ
            today = datetime.now().date()
            
            for i in range(15):
                date = today - timedelta(days=i)
                for bank in ['KBANK', 'BBL', 'KTB']:
                    stock = StockData(
                        bank_code=bank,
                        date=date,
                        close_price=100.0 - i,
                        open_price=99.0 - i,
                        high_price=101.0 - i,
                        low_price=98.0 - i,
                        volume=1000000 + i * 10000,
                        percent_change=0.5 - (i * 0.1),
                        gdp=2.5,
                        interest_rate=0.5,
                        total_assets=1000000000.0,
                        total_equity=500000000.0,
                        total_liabilities=500000000.0,
                        net_profit=10000000.0,
                        eps=5.0,
                        pe_ratio=15.0,
                        pb_ratio=1.2,
                        market_cap=200000000.0,
                        book_value_per_share=80.0,
                        roe_percentage=12.0,
                        roa_percentage=8.0,
                        de_percentage=50.0,
                        quarter=((date.month - 1) // 3) + 1
                    )
                    db.session.add(stock)
            
            db.session.commit()
    
    def tearDown(self):
        """ล้างสภาพแวดล้อมหลังจากการทดสอบ"""
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
    
    def login(self, username, password):
        """ล็อกอินเข้าสู่ระบบ"""
        return self.client.post('/auth/login', data={
            'username': username,
            'password': password
        }, follow_redirects=True)
    
    def logout(self):
        """ออกจากระบบ"""
        return self.client.get('/auth/logout', follow_redirects=True)
    
    def test_home_page(self):
        """ทดสอบหน้าแรก"""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)  # Redirect to login
    
    def test_login_logout(self):
        """ทดสอบการล็อกอินและออกจากระบบ"""
        # ล็อกอินด้วยข้อมูลถูกต้อง
        response = self.login('admin_test', 'password123')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Dashboard', response.data)
        
        # ออกจากระบบ
        response = self.logout()
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Login', response.data)
        
        # ล็อกอินด้วยข้อมูลไม่ถูกต้อง
        response = self.login('admin_test', 'wrongpassword')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid username or password', response.data)
    
    def test_admin_access(self):
        """ทดสอบการเข้าถึงหน้า admin"""
        # ล็อกอินด้วยผู้ใช้ admin
        self.login('admin_test', 'password123')
        
        # เข้าถึงหน้า admin dashboard
        response = self.client.get('/admin/dashboard', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Admin Dashboard', response.data)
        
        # ออกจากระบบ
        self.logout()
        
        # ล็อกอินด้วยผู้ใช้ทั่วไป
        self.login('user_test', 'password123')
        
        # พยายามเข้าถึงหน้า admin
        response = self.client.get('/admin/dashboard', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Access Denied', response.data)
    
    def test_prediction_page(self):
        """ทดสอบหน้าพยากรณ์"""
        # ล็อกอินด้วยผู้ใช้ทั่วไป
        self.login('user_test', 'password123')
        
        # เข้าถึงหน้าพยากรณ์
        for bank in ['KBANK', 'BBL', 'KTB']:
            response = self.client.get(f'/prediction/{bank}', follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertIn(f'{bank}'.encode(), response.data)

if __name__ == '__main__':
    unittest.main()