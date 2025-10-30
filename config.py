import os
from datetime import timedelta

class Config:
    # Flask configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'ควรเปลี่ยนรหัสลับที่ปลอดภัยในการใช้งานจริง'
    
    # Database configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'mysql+pymysql://root:12345678@localhost/stock_prediction'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # แบงก์ที่เราจะพยากรณ์
    BANKS = ['KBANK', 'BBL', 'KTB']
    
    # จำนวนวันที่ต้องการพยากรณ์ล่วงหน้า
    FORECAST_DAYS = 7
    
    # Session
    PERMANENT_SESSION_LIFETIME = timedelta(days=1)
    
    # Features สำหรับการพยากรณ์
    STOCK_FEATURES = [
        'closePrice', 'OpenPrice', 'High', 'Low', 'Volume', '% Change', 
        'GDP', 'InterestRate', 'Total_Assets', 'Total_Equity', 'Total_Liabilities', 
        'NetProfit', 'EPS', 'P/E', 'P/BV', 'Market_Cap', 'Book_Value_per_Share', 
        'ROE%', 'ROA%', 'D/E%', 'Quarter', 'Date'
    ]

class DevelopmentConfig(Config):
    DEBUG = True
    
class ProductionConfig(Config):
    DEBUG = False

# เลือกการตั้งค่าตามสภาพแวดล้อม
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}