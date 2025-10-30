
def update_actual_prices():
    """
    อัปเดตราคาจริงในตาราง predictions จากข้อมูลในตาราง stock_data
    ฟังก์ชันนี้ควรถูกเรียกทุกวันเพื่ออัปเดตราคาจริงล่าสุด
    """
    from datetime import datetime
    from sqlalchemy import text
    from flask import current_app
    from stock_app.models import db, StockData, Prediction
    
    today = datetime.now().date()
    current_app.logger.info(f"เริ่มอัปเดตราคาจริงสำหรับการพยากรณ์เก่า ณ วันที่ {today}")
    
    try:
        # ดึงข้อมูลการพยากรณ์ที่ยังไม่มีราคาจริง และวันที่เป้าหมายน้อยกว่าหรือเท่ากับวันนี้
        predictions_to_update = Prediction.query.filter(
            Prediction.actual_price.is_(None),
            Prediction.target_date <= today
        ).all()
        
        updated_count = 0
        
        for prediction in predictions_to_update:
            # ดึงข้อมูลราคาจริงจากตาราง stock_data
            actual_data = StockData.query.filter_by(
                bank_code=prediction.bank_code,
                date=prediction.target_date
            ).first()
            
            if actual_data:
                prediction.actual_price = actual_data.close_price
                updated_count += 1
                current_app.logger.info(
                    f"อัปเดตราคาจริงสำหรับ {prediction.bank_code} วันที่ {prediction.target_date}: "
                    f"พยากรณ์ {prediction.predicted_price:.2f}, จริง {actual_data.close_price:.2f}"
                )
        
        # บันทึกการเปลี่ยนแปลง
        if updated_count > 0:
            db.session.commit()
            current_app.logger.info(f"อัปเดตราคาจริงสำเร็จจำนวน {updated_count} รายการ")
        else:
            current_app.logger.info("ไม่มีข้อมูลที่ต้องอัปเดต")
        
        return updated_count
        
    except Exception as e:
        current_app.logger.error(f"เกิดข้อผิดพลาดในการอัปเดตราคาจริง: {str(e)}")
        db.session.rollback()
        import traceback
        current_app.logger.error(traceback.format_exc())
        return 0


from flask import Blueprint, render_template, current_app, jsonify, request
from flask_login import login_required
from flask_login import current_user
from stock_app.models import StockData, Prediction, db
from stock_app.prediction.predictor import predict_stock_prices
from datetime import datetime, timedelta
import json

dashboard_bp = Blueprint('dashboard', __name__)

def update_actual_prices():
    """
    อัปเดตราคาจริงในตาราง predictions จากข้อมูลในตาราง stock_data
    ฟังก์ชันนี้ควรถูกเรียกทุกวันเพื่ออัปเดตราคาจริงล่าสุด
    """
    from datetime import datetime
    from sqlalchemy import text
    from flask import current_app
    from stock_app.models import db, StockData, Prediction
    
    today = datetime.now().date()
    current_app.logger.info(f"เริ่มอัปเดตราคาจริงสำหรับการพยากรณ์เก่า ณ วันที่ {today}")
    
    try:
        # ดึงข้อมูลการพยากรณ์ที่ยังไม่มีราคาจริง และวันที่เป้าหมายน้อยกว่าหรือเท่ากับวันนี้
        predictions_to_update = Prediction.query.filter(
            Prediction.actual_price.is_(None),
            Prediction.target_date <= today
        ).all()
        
        updated_count = 0
        
        for prediction in predictions_to_update:
            # ดึงข้อมูลราคาจริงจากตาราง stock_data
            actual_data = StockData.query.filter_by(
                bank_code=prediction.bank_code,
                date=prediction.target_date
            ).first()
            
            if actual_data:
                prediction.actual_price = actual_data.close_price
                updated_count += 1
                current_app.logger.info(
                    f"อัปเดตราคาจริงสำหรับ {prediction.bank_code} วันที่ {prediction.target_date}: "
                    f"พยากรณ์ {prediction.predicted_price:.2f}, จริง {actual_data.close_price:.2f}"
                )
        
        # บันทึกการเปลี่ยนแปลง
        if updated_count > 0:
            db.session.commit()
            current_app.logger.info(f"อัปเดตราคาจริงสำเร็จจำนวน {updated_count} รายการ")
        else:
            current_app.logger.info("ไม่มีข้อมูลที่ต้องอัปเดต")
        
        return updated_count
        
    except Exception as e:
        current_app.logger.error(f"เกิดข้อผิดพลาดในการอัปเดตราคาจริง: {str(e)}")
        db.session.rollback()
        import traceback
        current_app.logger.error(traceback.format_exc())
        return 0

@dashboard_bp.route('/')
@login_required
def index():
    banks = ['KBANK', 'BBL', 'KTB']
    now = datetime.now()  
    
    # ข้อมูลสำหรับกราฟ
    market_dates = []
    market_data = {bank: [] for bank in banks}
    mini_dates = {bank: [] for bank in banks}
    mini_data = {bank: [] for bank in banks}
    
    # ช่วงเวลาย้อนหลัง 30 วัน
    thirty_days_ago = now.date() - timedelta(days=30)
    
    try:
        # ดึงข้อมูลจริงและข้อมูลพยากรณ์สำหรับแต่ละธนาคาร
        for bank in banks:
            # ดึงข้อมูลราคาจริงย้อนหลัง
            historical_data = StockData.query.filter(
                StockData.bank_code == bank,
                StockData.date >= thirty_days_ago,
                StockData.date <= now.date()
            ).order_by(StockData.date).all()
            
            # ดึงข้อมูลการพยากรณ์ล่าสุด
            predictions = Prediction.query.filter_by(
                bank_code=bank,
                prediction_date=now.date()
            ).order_by(Prediction.days_ahead).all()
            
            # ถ้าไม่มีข้อมูลการพยากรณ์สำหรับวันนี้ ใช้ข้อมูลล่าสุด
            if not predictions:
                latest_prediction = Prediction.query.filter_by(
                    bank_code=bank
                ).order_by(Prediction.prediction_date.desc()).first()
                
                if latest_prediction:
                    predictions = Prediction.query.filter_by(
                        bank_code=bank,
                        prediction_date=latest_prediction.prediction_date
                    ).order_by(Prediction.days_ahead).all()
            
            # เตรียมข้อมูลสำหรับกราฟหลัก
            if not market_dates and historical_data:  # เก็บวันที่เพียงครั้งเดียวสำหรับแกน X
                market_dates = [data.date.strftime('%Y-%m-%d') for data in historical_data]
                # เพิ่มวันที่พยากรณ์
                if predictions:
                    for pred in predictions:
                        market_dates.append(pred.target_date.strftime('%Y-%m-%d'))
            
            # เตรียมข้อมูลราคาสำหรับกราฟหลัก
            if historical_data:
                prices = [float(data.close_price) for data in historical_data]
                market_data[bank].extend(prices)
                
                if predictions:
                    prediction_prices = [float(pred.predicted_price) for pred in predictions]
                    market_data[bank].extend(prediction_prices)
            
            # เตรียมข้อมูลสำหรับกราฟเล็ก (mini chart)
            if historical_data:
                recent_data = historical_data[-5:] if len(historical_data) >= 5 else historical_data
                mini_dates[bank] = [data.date.strftime('%d/%m') for data in recent_data]
                mini_data[bank] = [float(data.close_price) for data in recent_data]
                
                # เพิ่มข้อมูลพยากรณ์วันแรกเข้าไปในกราฟเล็ก
                if predictions and len(predictions) > 0:
                    mini_dates[bank].append(predictions[0].target_date.strftime('%d/%m'))
                    mini_data[bank].append(float(predictions[0].predicted_price))
        
        # ถ้าไม่มีข้อมูลจริง ใช้ข้อมูลตัวอย่าง
        if not market_dates:
            # ข้อมูลตัวอย่างสำหรับกรณีที่ยังไม่มีข้อมูลจริงในฐานข้อมูล
            market_dates = ["2025-04-24", "2025-04-25", "2025-04-26"]
            
            for bank in banks:
                if bank == 'KBANK':
                    market_data[bank] = [130, 132, 135]
                    mini_dates[bank] = ["24/04", "25/04", "26/04"]
                    mini_data[bank] = [130, 132, 135]
                elif bank == 'BBL':
                    market_data[bank] = [120, 121, 125]
                    mini_dates[bank] = ["24/04", "25/04", "26/04"]
                    mini_data[bank] = [120, 121, 125]
                elif bank == 'KTB':
                    market_data[bank] = [15, 16, 17]
                    mini_dates[bank] = ["24/04", "25/04", "26/04"]
                    mini_data[bank] = [15, 16, 17]
    
    except Exception as e:
        # ถ้าเกิดข้อผิดพลาดในการดึงข้อมูล ใช้ข้อมูลตัวอย่าง
        current_app.logger.error(f"เกิดข้อผิดพลาดในการดึงข้อมูลสำหรับแดชบอร์ด: {str(e)}")
        market_dates = ["2025-04-24", "2025-04-25", "2025-04-26"]
        market_data = {
            'KBANK': [130, 132, 135],
            'BBL': [120, 121, 125],
            'KTB': [15, 16, 17]
        }
        mini_dates = {
            'KBANK': ["24/04", "25/04", "26/04"],
            'BBL': ["24/04", "25/04", "26/04"],
            'KTB': ["24/04", "25/04", "26/04"],
        }
        mini_data = {
            'KBANK': [130, 132, 135],
            'BBL': [120, 121, 125],
            'KTB': [15, 16, 17]
        }

    colors = ['#0d6efd', '#6610f2', '#198754']  # น้ำเงิน ม่วง เขียว

    return render_template('dashboard/index.html',
                         banks=banks,
                         now=now,
                         market_dates=market_dates,
                         market_data=market_data,
                         mini_dates=mini_dates,
                         mini_data=mini_data,
                         colors=colors)


@dashboard_bp.route('/prediction/<bank_code>')
@login_required
def prediction(bank_code):
    # ตรวจสอบว่าธนาคารอยู่ในรายการที่เรารองรับหรือไม่
    if bank_code not in current_app.config['BANKS']:
        return render_template('dashboard/error.html',
                              message='ธนาคารที่เลือกไม่อยู่ในรายการที่รองรับ')
    
    # ดึงข้อมูลการพยากรณ์ล่าสุด (วันนี้)
    today = datetime.now().date()
    
    # ข้อมูลการพยากรณ์สำหรับแสดงผล
    predictions = Prediction.query.filter_by(
        bank_code=bank_code,
        prediction_date=today
    ).order_by(Prediction.days_ahead).all()
    
    # ถ้าไม่มีข้อมูลการพยากรณ์สำหรับวันนี้ ลองดึงข้อมูลล่าสุด
    if not predictions:
        latest_date = Prediction.query.filter_by(
            bank_code=bank_code
        ).order_by(Prediction.prediction_date.desc()).first()
        
        if latest_date:
            predictions = Prediction.query.filter_by(
                bank_code=bank_code,
                prediction_date=latest_date.prediction_date
            ).order_by(Prediction.days_ahead).all()
    
    # ถ้ายังไม่มีข้อมูลการพยากรณ์ ให้ทำการพยากรณ์ใหม่อัตโนมัติ
    if not predictions:
        try:
            predictions = predict_stock_prices(bank_code)
            if predictions:
                current_app.logger.info(f"ทำการพยากรณ์ราคาหุ้น {bank_code} ล่วงหน้า 7 วันอัตโนมัติแล้ว")
                flash(f'ระบบได้ทำการพยากรณ์ราคาหุ้น {bank_code} ล่วงหน้า 7 วันอัตโนมัติแล้ว', 'info')
            else:
                current_app.logger.warning(f"ไม่สามารถพยากรณ์ราคาหุ้น {bank_code} ได้")
                flash(f'ไม่สามารถพยากรณ์ราคาหุ้นอัตโนมัติได้', 'warning')
        except Exception as e:
            current_app.logger.error(f"เกิดข้อผิดพลาดในการพยากรณ์อัตโนมัติ: {str(e)}")
            flash(f'ไม่สามารถพยากรณ์ราคาหุ้นอัตโนมัติได้: {str(e)}', 'warning')
            # สร้างข้อความแจ้งเตือนคำแนะนำให้ admin
            if current_user.is_admin():
                flash('กรุณาตรวจสอบว่ามีข้อมูลหุ้นในฐานข้อมูลอย่างน้อย 7 วันและมีโมเดล .pkl ในโฟลเดอร์ models', 'info')
    
    # ดึงข้อมูลราคาปิดย้อนหลัง 30 วัน
    thirty_days_ago = today - timedelta(days=30)
    
    try:
        historical_data = StockData.query.filter(
            StockData.bank_code == bank_code,
            StockData.date >= thirty_days_ago,
            StockData.date <= today
        ).order_by(StockData.date).all()
        
        # เตรียมข้อมูลสำหรับกราฟ
        dates = [data.date.strftime('%Y-%m-%d') for data in historical_data]
        prices = [float(data.close_price) for data in historical_data]
        
        # เพิ่มข้อมูลการพยากรณ์เพื่อแสดงในกราฟ
        prediction_dates = []
        prediction_prices = []
        
        if predictions:
            for pred in predictions:
                prediction_dates.append(pred.target_date.strftime('%Y-%m-%d'))
                prediction_prices.append(float(pred.predicted_price))
        
        last_updated = today.strftime('%d/%m/%Y') if predictions else None
    except Exception as e:
        current_app.logger.error(f"เกิดข้อผิดพลาดในการดึงข้อมูลประวัติราคา: {str(e)}")
        # ในกรณีที่ไม่มีข้อมูลหรือเกิดข้อผิดพลาด ใช้ข้อมูลว่าง
        dates = []
        prices = []
        prediction_dates = []
        prediction_prices = []
        last_updated = None
        flash('ไม่สามารถดึงข้อมูลประวัติราคาได้', 'warning')
    
    return render_template('dashboard/prediction.html',
        title=f'การพยากรณ์ราคาหุ้น {bank_code}',
        bank_code=bank_code,
        dates=json.dumps(dates),
        prices=json.dumps(prices),
        prediction_dates=json.dumps(prediction_dates),
        prediction_prices=json.dumps(prediction_prices),
        predictions=predictions,
        last_updated=last_updated
    )
