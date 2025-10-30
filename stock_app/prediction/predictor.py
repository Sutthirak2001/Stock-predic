import os
import pandas as pd
import numpy as np
import joblib
from datetime import datetime, timedelta, date
from flask import current_app
from stock_app.models import db, StockData, Prediction
from sqlalchemy.orm import Session
from sqlalchemy import text

# เพิ่มรายการวันหยุดตลาดหลักทรัพย์ไทย (SET) สำหรับปี 2025
SET_HOLIDAYS_2025 = [
    date(2025, 1, 1),    # วันขึ้นปีใหม่
    date(2025, 2, 12),   # วันมาฆบูชา
    date(2025, 4, 7),    # ชดเชยวันจักรี (วันอาทิตย์ที่ 6 เมษายน 2025)
    date(2025, 4, 14),   # วันสงกรานต์
    date(2025, 4, 15),   # วันสงกรานต์
    date(2025, 5, 1),    # วันแรงงานแห่งชาติ
    date(2025, 5, 5),    # ชดเชยวันฉัตรมงคล (วันอาทิตย์ที่ 4 พฤษภาคม 2025)
    date(2025, 5, 12),   # ชดเชยวันวิสาขบูชา (วันอาทิตย์ที่ 11 พฤษภาคม 2025)
    date(2025, 6, 3),    # วันเฉลิมพระชนมพรรษาสมเด็จพระนางเจ้าฯ พระบรมราชินี
    date(2025, 7, 10),   # วันอาสาฬหบูชา
    date(2025, 7, 28),   # วันเฉลิมพระชนมพรรษาพระบาทสมเด็จพระเจ้าอยู่หัว
    date(2025, 8, 12),   # วันเฉลิมพระชนมพรรษาสมเด็จพระนางเจ้าสิริกิติ์ พระบรมราชินีนาถ พระบรมราชชนนีพันปีหลวง/วันแม่แห่งชาติ
    date(2025, 10, 13),  # วันคล้ายวันสวรรคตพระบาทสมเด็จพระบรมชนกาธิเบศร มหาภูมิพลอดุลยเดชมหาราช บรมนาถบพิตร
    date(2025, 10, 23),  # วันปิยมหาราช
    date(2025, 12, 5),   # วันเฉลิมพระชนมพรรษาพระบาทสมเด็จพระบรมชนกาธิเบศรฯ/วันชาติ/วันพ่อแห่งชาติ
    date(2025, 12, 10),  # วันรัฐธรรมนูญ
    date(2025, 12, 31),  # วันสิ้นปี
]

# วันหยุดพิเศษสำหรับสถาบันการเงิน (BOT) ที่อาจมีผลต่อตลาดหลักทรัพย์
ADDITIONAL_FINANCIAL_HOLIDAYS_2025 = [
    date(2025, 6, 2),    # วันหยุดพิเศษสำหรับสถาบันการเงิน
    date(2025, 8, 11),   # วันหยุดพิเศษสำหรับสถาบันการเงิน
]

# รวมวันหยุดทั้งหมด
ALL_HOLIDAYS_2025 = SET_HOLIDAYS_2025 + ADDITIONAL_FINANCIAL_HOLIDAYS_2025

def load_model(bank_code, day):
    model_path = os.path.join(current_app.root_path, f'../models/{bank_code}/model_T+{day}.pkl')
    
    if not os.path.exists(model_path):
        alt_model_path = os.path.join(os.path.dirname(current_app.root_path), f'models/{bank_code}/model_T+{day}.pkl')
        if not os.path.exists(alt_model_path):
            raise FileNotFoundError(f"ไม่พบโมเดลสำหรับ {bank_code} วันที่ {day} - กรุณาสร้างโมเดลก่อนใช้งาน")
        model_path = alt_model_path
    
    try:
        return joblib.load(model_path)
    except Exception as e:
        current_app.logger.error(f"เกิดข้อผิดพลาดในการโหลดโมเดล {bank_code} วันที่ {day}: {str(e)}")
        raise


def load_feature_columns(bank_code):
    """
    โหลดรายชื่อคอลัมน์ที่ใช้ในการฝึกโมเดล
    
    Args:
        bank_code (str): รหัสธนาคาร เช่น 'KBANK'
    
    Returns:
        list: รายชื่อคอลัมน์ทั้งหมดที่ใช้ในการฝึกโมเดล
    """
    import os
    from flask import current_app
    
    # ตรวจสอบไฟล์คอลัมน์
    feature_columns_path = os.path.join(current_app.root_path, f'../models/{bank_code}/feature_columns.txt')
    
    if not os.path.exists(feature_columns_path):
        # ลองค้นหาที่ตำแหน่งอื่น
        alt_path = os.path.join(os.path.dirname(current_app.root_path), f'models/{bank_code}/feature_columns.txt')
        if os.path.exists(alt_path):
            feature_columns_path = alt_path
        else:
            # ถ้าไม่มีไฟล์คอลัมน์ ลองดึงจากโมเดลโดยตรง
            current_app.logger.warning(f"ไม่พบไฟล์คอลัมน์สำหรับ {bank_code} ลองดึงจากโมเดล")
            model_features = load_trained_feature_columns(bank_code)
            if model_features:
                return model_features
            
            # ถ้ายังไม่มี ใช้คอลัมน์พื้นฐานจาก config
            default_features = current_app.config.get('STOCK_FEATURES', [
                'closePrice', 'OpenPrice', 'High', 'Low', 'Volume', '% Change',
                'GDP', 'InterestRate', 'Total_Assets', 'Total_Equity', 'Total_Liabilities',
                'NetProfit', 'EPS', 'P/E', 'P/BV', 'Market_Cap', 'Book_Value_per_Share',
                'ROE%', 'ROA%', 'D/E%', 'Quarter'
            ])
            return default_features
    
    # อ่านไฟล์คอลัมน์
    try:
        with open(feature_columns_path, 'r') as f:
            feature_columns = [line.strip() for line in f.readlines()]
        
        return feature_columns
    except Exception as e:
        current_app.logger.error(f"Error reading feature columns file: {str(e)}")
        # ใช้คอลัมน์พื้นฐานจาก config
        default_features = current_app.config.get('STOCK_FEATURES', [
            'closePrice', 'OpenPrice', 'High', 'Low', 'Volume', '% Change',
            'GDP', 'InterestRate', 'Total_Assets', 'Total_Equity', 'Total_Liabilities',
            'NetProfit', 'EPS', 'P/E', 'P/BV', 'Market_Cap', 'Book_Value_per_Share',
            'ROE%', 'ROA%', 'D/E%', 'Quarter'
        ])
        return default_features

def preprocess_data(bank_code, reference_date=None):
    """
    เตรียมข้อมูลสำหรับการพยากรณ์จากฐานข้อมูล
    
    Args:
        bank_code (str): รหัสธนาคาร เช่น 'KBANK'
        reference_date (datetime.date, optional): วันที่อ้างอิง (วันล่าสุด)
        
    Returns:
        pandas.DataFrame: ข้อมูลที่พร้อมสำหรับการพยากรณ์
    """
    try:
        # ถ้าไม่ระบุวันที่ ใช้วันล่าสุดในฐานข้อมูล
        if reference_date is None:
            latest_stock = db.session.query(StockData).filter_by(
                bank_code=bank_code
            ).order_by(StockData.date.desc()).first()
            
            if not latest_stock:
                raise ValueError(f"ไม่มีข้อมูลของธนาคาร {bank_code} ในระบบ")
            
            reference_date = latest_stock.date
        
        # ดึงข้อมูลล่าสุด
        latest_stock = db.session.query(StockData).filter_by(
            bank_code=bank_code,
            date=reference_date
        ).first()
        
        if not latest_stock:
            raise ValueError(f"ไม่พบข้อมูลของธนาคาร {bank_code} สำหรับวันที่ {reference_date}")
        
        # แปลงข้อมูลเป็นรูปแบบที่เหมาะสมกับโมเดล
        current_data = {
            'closePrice': latest_stock.close_price,
            'OpenPrice': latest_stock.open_price,
            'High': latest_stock.high_price,
            'Low': latest_stock.low_price,
            'Volume': latest_stock.volume
        }
        
        # เพิ่มข้อมูลเปอร์เซ็นต์การเปลี่ยนแปลง
        if hasattr(latest_stock, 'pct_change'):
            current_data['% Change'] = latest_stock.pct_change
        
        # เพิ่มข้อมูลเศรษฐกิจและตัวเลขพื้นฐานอื่นๆ
        for attr_name, feature_name in [
            ('gdp', 'GDP'),
            ('interest_rate', 'InterestRate'),
            ('total_assets', 'Total_Assets'),
            ('total_equity', 'Total_Equity'),
            ('total_liabilities', 'Total_Liabilities'),
            ('net_profit', 'NetProfit'),
            ('eps', 'EPS'),
            ('pe_ratio', 'P/E'),
            ('pbv_ratio', 'P/BV'),
            ('market_cap', 'Market_Cap'),
            ('book_value_per_share', 'Book_Value_per_Share'),
            ('roe', 'ROE%'),
            ('roa', 'ROA%'),
            ('debt_to_equity', 'D/E%'),
            ('quarter', 'Quarter')
        ]:
            if hasattr(latest_stock, attr_name):
                value = getattr(latest_stock, attr_name)
                if value is not None:
                    current_data[feature_name] = value
        
        # โหลดรายชื่อคอลัมน์ที่โมเดลต้องการ
        model_features = load_feature_columns(bank_code)
        
        # เตรียมข้อมูลสำหรับโมเดล
        return prepare_prediction_input(current_data, model_features)
        
    except Exception as e:
        current_app.logger.error(f"Error in preprocess_data: {str(e)}")
        raise

def prepare_prediction_input(current_data, model_features):
    """
    เตรียมข้อมูลสำหรับการพยากรณ์โดยจัดการ lag features อัตโนมัติ
    
    Args:
        current_data (dict): ข้อมูลปัจจุบันที่ผู้ใช้กรอก
        model_features (list): รายการคอลัมน์ที่โมเดลต้องการ
    
    Returns:
        pandas.DataFrame: ข้อมูลที่พร้อมสำหรับการพยากรณ์
    """
    import pandas as pd
    from flask import current_app
    
    # แสดงข้อมูลสำหรับการดีบัก
    current_app.logger.info(f"Current data: {current_data}")
    current_app.logger.info(f"Model features: {model_features}")
    
    # แยกชนิดของ features
    base_features = {}  # เก็บค่าปัจจุบันของแต่ละคอลัมน์
    
    # วิเคราะห์รายชื่อคอลัมน์และค้นหาคอลัมน์พื้นฐาน
    for feature in model_features:
        if '_-' in feature:
            # เป็น lag feature (เช่น closePrice_-1)
            parts = feature.split('_-')
            if len(parts) == 2 and parts[1].isdigit():
                base_name = parts[0]
                if base_name not in base_features and base_name in current_data:
                    base_features[base_name] = current_data[base_name]
        else:
            # เป็นคอลัมน์ปกติ (เช่น closePrice)
            if feature in current_data:
                base_features[feature] = current_data[feature]
    
    # แสดงข้อมูลที่วิเคราะห์ได้
    current_app.logger.info(f"Base features: {base_features}")
    
    # สร้างข้อมูลสำหรับทุกคอลัมน์
    data_dict = {}
    
    for feature in model_features:
        if '_-' in feature:
            # เป็น lag feature
            parts = feature.split('_-')
            if len(parts) == 2 and parts[1].isdigit():
                base_name = parts[0]
                
                # ถ้ามีข้อมูลพื้นฐานของคอลัมน์นี้ ให้ใช้ค่านั้น
                if base_name in base_features:
                    data_dict[feature] = base_features[base_name]
                else:
                    # ถ้าไม่มี ใช้ค่า 0 และบันทึกข้อความเตือน
                    data_dict[feature] = 0
                    current_app.logger.warning(f"Missing base data for {feature}, using 0")
        else:
            # เป็นคอลัมน์ปกติ
            if feature in current_data:
                data_dict[feature] = current_data[feature]
            else:
                # ถ้าไม่มีข้อมูลก็ใช้ค่า 0
                data_dict[feature] = 0
                current_app.logger.warning(f"Missing data for {feature}, using 0")
    
    # สร้าง DataFrame จากข้อมูลทั้งหมดในครั้งเดียว
    X = pd.DataFrame([data_dict])
    
    # ตรวจสอบว่าคอลัมน์ใน X ตรงกับลำดับของ model_features
    # และจัดเรียงลำดับคอลัมน์ให้ตรงกับที่โมเดลต้องการ
    X = X[model_features]
    
    current_app.logger.info(f"Final input data columns: {X.columns.tolist()}")
    return X

def load_trained_feature_columns(bank_code):
    """
    โหลดรายชื่อคอลัมน์ที่ใช้ในการฝึกโมเดล
    
    Args:
        bank_code (str): รหัสธนาคาร เช่น 'KBANK'
    
    Returns:
        list: รายชื่อคอลัมน์ทั้งหมดที่ใช้ในการฝึกโมเดล
    """
    try:
        # พยายามโหลดโมเดล day1 เพื่อตรวจสอบรายชื่อ features ที่ใช้
        model_path = os.path.join(current_app.root_path, f'../models/{bank_code}/model_day1.pkl')
        if not os.path.exists(model_path):
            alt_model_path = os.path.join(os.path.dirname(current_app.root_path), f'models/{bank_code}/model_day1.pkl')
            if os.path.exists(alt_model_path):
                model_path = alt_model_path
            else:
                raise FileNotFoundError(f"ไม่พบโมเดลสำหรับ {bank_code}")
        
        model = joblib.load(model_path)
        
        # ตรวจสอบว่าโมเดลมี feature_names_ หรือไม่
        if hasattr(model, 'feature_names_in_'):
            return list(model.feature_names_in_)
        
        return None
    except Exception as e:
        current_app.logger.warning(f"ไม่สามารถโหลดรายชื่อ feature จากโมเดล: {str(e)}")
        return None

def is_trading_day(date_to_check):
    """
    ตรวจสอบว่าวันที่ระบุเป็นวันทำการตลาดหุ้นหรือไม่
    ใช้ข้อมูลวันหยุดของตลาดหลักทรัพย์แห่งประเทศไทย (SET)
    
    Args:
        date_to_check (datetime.date): วันที่ต้องการตรวจสอบ
    
    Returns:
        bool: True ถ้าเป็นวันทำการ, False ถ้าเป็นวันหยุด
    """
    from flask import current_app
    
    # แปลงวันที่ให้เป็น date object ถ้าเป็น datetime
    if isinstance(date_to_check, datetime):
        date_to_check = date_to_check.date()
    
    # 1. ตรวจสอบว่าเป็นวันเสาร์ (5) หรือวันอาทิตย์ (6) หรือไม่
    if date_to_check.weekday() >= 5:
        current_app.logger.info(f"วันที่ {date_to_check} เป็นวันหยุดสุดสัปดาห์ ({date_to_check.strftime('%A')})")
        return False
    
    # 2. ตรวจสอบว่าเป็นวันหยุด SET หรือไม่
    current_year = date_to_check.year
    
    if current_year == 2025:
        # ใช้ข้อมูลวันหยุด SET ปี 2025
        if date_to_check in ALL_HOLIDAYS_2025:
            holiday_name = next((h[2] for h in SET_HOLIDAYS_2025_INFO if h[0] == date_to_check.day and h[1] == date_to_check.month), "วันหยุดตลาดหลักทรัพย์")
            current_app.logger.info(f"วันที่ {date_to_check} เป็นวันหยุด ({holiday_name})")
            return False
    else:
        # สำหรับปีอื่นๆ
        current_app.logger.warning(f"ไม่มีข้อมูลวันหยุด SET สำหรับปี {current_year} กรุณาเพิ่มข้อมูลวันหยุดสำหรับปีนี้")
        # ตรวจสอบเฉพาะวันหยุดสุดสัปดาห์
        if date_to_check.weekday() >= 5:
            return False
        return True
    
    # ถ้าไม่ใช่วันหยุด ให้ถือว่าเป็นวันทำการ
    current_app.logger.info(f"วันที่ {date_to_check} เป็นวันทำการ {date_to_check.strftime('%A')}")
    return True

# ข้อมูลวันหยุด SET ปี 2025 พร้อมชื่อวันหยุด
SET_HOLIDAYS_2025_INFO = [
    (1, 1, "วันขึ้นปีใหม่"),
    (12, 2, "วันมาฆบูชา"),
    (7, 4, "ชดเชยวันจักรี"),
    (14, 4, "วันสงกรานต์"),
    (15, 4, "วันสงกรานต์"),
    (1, 5, "วันแรงงานแห่งชาติ"),
    (5, 5, "ชดเชยวันฉัตรมงคล"),
    (12, 5, "ชดเชยวันวิสาขบูชา"),
    (3, 6, "วันเฉลิมพระชนมพรรษาสมเด็จพระนางเจ้าฯ พระบรมราชินี"),
    (10, 7, "วันอาสาฬหบูชา"),
    (28, 7, "วันเฉลิมพระชนมพรรษาพระบาทสมเด็จพระเจ้าอยู่หัว"),
    (12, 8, "วันแม่แห่งชาติ"),
    (13, 10, "วันคล้ายวันสวรรคตพระบาทสมเด็จพระบรมชนกาธิเบศรฯ"),
    (23, 10, "วันปิยมหาราช"),
    (5, 12, "วันพ่อแห่งชาติ"),
    (10, 12, "วันรัฐธรรมนูญ"),
    (31, 12, "วันสิ้นปี"),
    (2, 6, "วันหยุดพิเศษสำหรับสถาบันการเงิน"),
    (11, 8, "วันหยุดพิเศษสำหรับสถาบันการเงิน")
]

def get_next_trading_day(date):
    """
    คำนวณวันทำการถัดไปจากวันที่กำหนด โดยข้ามวันหยุด SET
    
    Args:
        date (datetime.date): วันที่เริ่มต้น
    
    Returns:
        datetime.date: วันทำการถัดไป
    """
    from datetime import timedelta
    from flask import current_app
    
    current_app.logger.info(f"หาวันทำการถัดจาก {date}")
    next_day = date + timedelta(days=1)
    
    # ตรวจสอบไปเรื่อยๆ จนกว่าจะพบวันทำการ
    attempts = 0
    while not is_trading_day(next_day):
        current_app.logger.info(f"ข้ามวัน {next_day} เนื่องจากเป็นวันหยุด")
        next_day += timedelta(days=1)
        attempts += 1
        
        # ป้องกันการวนลูปไม่สิ้นสุด
        if attempts > 30:  # ไม่ควรมีวันหยุดต่อเนื่องเกิน 30 วัน
            current_app.logger.warning(f"พบการวนลูปผิดปกติในการหาวันทำการถัดไป หลังจากพยายาม {attempts} ครั้ง")
            break
    
    current_app.logger.info(f"วันทำการถัดไปคือ {next_day}")
    return next_day

def predict_stock_prices(bank_code, current_data=None):
    """
    พยากรณ์ราคาหุ้นของธนาคารที่ระบุล่วงหน้า 7 วัน
    - ปรับปรุง: ใช้ predict_stock_prices_skip_holidays แทนเพื่อข้ามวันหยุด
    
    Args:
        bank_code (str): รหัสธนาคาร เช่น 'KBANK'
        current_data (dict, optional): ข้อมูลปัจจุบันที่ผู้ใช้กรอก ถ้าไม่มีจะดึงจากฐานข้อมูล
    
    Returns:
        list: รายการของผลการพยากรณ์
    """
    # เรียกใช้ฟังก์ชันที่ปรับปรุงแล้ว
    return predict_stock_prices_skip_holidays(bank_code, current_data)

def predict_stock_prices_skip_holidays(bank_code, current_data=None, prediction_days=7):
    """
    พยากรณ์ราคาหุ้นของธนาคารที่ระบุล่วงหน้า โดยข้ามวันหยุดตลาดหุ้น SET
    
    Args:
        bank_code (str): รหัสธนาคาร เช่น 'KBANK'
        current_data (dict, optional): ข้อมูลปัจจุบันที่ผู้ใช้กรอก ถ้าไม่มีจะดึงจากฐานข้อมูล
        prediction_days (int, optional): จำนวนวันทำการที่ต้องการพยากรณ์ (ค่าเริ่มต้น: 7)
    
    Returns:
        list: รายการของผลการพยากรณ์
    """
    from datetime import datetime, timedelta
    from flask import current_app
    from stock_app.models import db, StockData, Prediction
    
    today = datetime.now().date()
    current_app.logger.info(f"เริ่มการพยากรณ์โดยข้ามวันหยุด SET วันที่ {today}")
    
    try:
        # ถ้าไม่มีข้อมูลปัจจุบัน เตรียมข้อมูลจากฐานข้อมูล
        if current_data is None:
            # ใช้ฟังก์ชัน preprocess_data เพื่อดึงข้อมูลและเตรียมข้อมูล
            X = preprocess_data(bank_code)
            latest_stock = db.session.query(StockData).filter_by(
                bank_code=bank_code
            ).order_by(StockData.date.desc()).first()
            latest_date = latest_stock.date
        else:
            # เตรียมข้อมูลจาก current_data ที่ส่งมา
            model_features = load_feature_columns(bank_code)
            X = prepare_prediction_input(current_data, model_features)
            latest_date = today
        
        current_app.logger.info(f"วันล่าสุดที่มีข้อมูล: {latest_date}")
        
        # คำนวณวันทำการถัดไป prediction_days วัน
        trading_days = []
        next_day = latest_date
        
        for i in range(prediction_days):
            next_day = get_next_trading_day(next_day)
            trading_days.append((i+1, next_day))  # เก็บ (ลำดับวัน, วันที่) เพื่อใช้ในการโหลดโมเดล
            current_app.logger.info(f"วันทำการที่ {i+1}: {next_day}")
        
        # ทำการพยากรณ์เฉพาะวันทำการ
        predictions = []
        
        for day, target_date in trading_days:
            try:
                # โหลดโมเดลตามลำดับวัน
                model = load_model(bank_code, day)
                
                # บันทึกข้อมูล input เพื่อตรวจสอบ
                current_app.logger.info(f"ข้อมูลสำหรับการพยากรณ์วันที่ {day}: {target_date}")
                
                # ทำนายราคา
                predicted_price = float(model.predict(X)[0])
                current_app.logger.info(f"ราคาที่ทำนายได้: {predicted_price}")
                
                # ตรวจสอบว่ามูลค่าราคาที่ทำนายไม่ติดลบ
                if predicted_price < 0:
                    if current_data and 'closePrice' in current_data:
                        base_price = float(current_data['closePrice'])
                    else:
                        latest_stock = db.session.query(StockData).filter_by(
                            bank_code=bank_code
                        ).order_by(StockData.date.desc()).first()
                        base_price = float(latest_stock.close_price)
                    
                    predicted_price = base_price * 0.9  # ใช้ 90% ของราคาปิดล่าสุด
                    current_app.logger.info(f"ราคาติดลบ ปรับเป็น: {predicted_price}")
                
                # คำนวณเปอร์เซ็นต์การเปลี่ยนแปลงจากวันก่อนหน้า
                day_change = 0.0
                if len(predictions) > 0:
                    prev_prediction = predictions[-1]  # ใช้ค่าล่าสุดในรายการ predictions
                    if prev_prediction:
                        day_change = ((predicted_price - prev_prediction.predicted_price) / 
                                     prev_prediction.predicted_price * 100)
                
                # สร้างหรืออัปเดตข้อมูลการพยากรณ์
                with db.session.begin_nested():
                    existing_prediction = db.session.query(Prediction).filter_by(
                        bank_code=bank_code,
                        prediction_date=today,
                        days_ahead=day
                    ).first()
                    
                    if existing_prediction:
                        existing_prediction.predicted_price = predicted_price
                        existing_prediction.target_date = target_date
                        existing_prediction.day_change_percentage = day_change
                        predictions.append(existing_prediction)
                        current_app.logger.info(f"อัปเดตการพยากรณ์วันที่ {day}: {target_date}")
                    else:
                        prediction = Prediction(
                            bank_code=bank_code,
                            prediction_date=today,
                            target_date=target_date,
                            days_ahead=day,
                            predicted_price=predicted_price,
                            day_change_percentage=day_change,
                            model_version="1.0"  # ควรดึงจากโมเดลจริง
                        )
                        db.session.add(prediction)
                        predictions.append(prediction)
                        current_app.logger.info(f"สร้างการพยากรณ์วันที่ {day}: {target_date}")
                
            except Exception as e:
                current_app.logger.error(f"การพยากรณ์วันที่ {day} ล้มเหลว: {str(e)}")
                import traceback
                current_app.logger.error(traceback.format_exc())
                continue
        
        # บันทึกลงฐานข้อมูล
        try:
            db.session.commit()
            current_app.logger.info(f"พยากรณ์ราคาหุ้น {bank_code} สำเร็จ {len(predictions)} วัน (เฉพาะวันทำการ SET)")
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"ไม่สามารถบันทึกการพยากรณ์: {str(e)}")
            raise
        
        return predictions
    
    except Exception as e:
        current_app.logger.error(f"Error in predict_stock_prices_skip_holidays: {str(e)}")
        db.session.rollback()
        raise

def update_set_holidays(year, holiday_data):
    """
    อัปเดตข้อมูลวันหยุด SET สำหรับปีที่กำหนด
    
    Args:
        year (int): ปี (เช่น 2026)
        holiday_data (list): รายการวันหยุด [(วัน, เดือน, ชื่อวันหยุด), ...]
    
    Returns:
        list: รายการวันหยุดที่อัปเดต
    """
    from datetime import date
    
    global SET_HOLIDAYS_2025_INFO
    global ALL_HOLIDAYS_2025
    
    if year == 2025:
        SET_HOLIDAYS_2025_INFO = holiday_data
        # อัปเดตรายการวันหยุด date objects
        ALL_HOLIDAYS_2025 = [date(year, month, day) for day, month, _ in holiday_data]
        return ALL_HOLIDAYS_2025
    else:
        # สำหรับปีอื่นๆ ให้สร้างตัวแปรใหม่
        new_holidays = [date(year, month, day) for day, month, _ in holiday_data]
        
        # สร้างตัวแปรแบบไดนามิก (ไม่แนะนำในโค้ดจริง ควรใช้ dictionary)
        globals()[f"SET_HOLIDAYS_{year}_INFO"] = holiday_data
        globals()[f"ALL_HOLIDAYS_{year}"] = new_holidays
        
        return new_holidays