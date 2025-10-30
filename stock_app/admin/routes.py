from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from stock_app.models import db, User, StockData
from stock_app.admin.forms import UserForm, StockDataForm
from stock_app.models import Prediction  # เพิ่มบรรทัดนี้
from stock_app.models import db  # ถ้ายังไม่มีให้เพิ่มด้วย
from werkzeug.security import generate_password_hash
from datetime import datetime
from functools import wraps

admin_bp = Blueprint('admin', __name__)

# Decorator เพื่อตรวจสอบสิทธิ์ admin
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin():
            flash('คุณไม่มีสิทธิ์เข้าถึงหน้านี้', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    return render_template('admin/dashboard.html', title='หน้าควบคุมสำหรับผู้ดูแลระบบ')

# ----- จัดการผู้ใช้ -----

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    users = User.query.all()
    return render_template('admin/users.html', title='จัดการผู้ใช้', users=users)

@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_user():
    form = UserForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            role=form.role.data
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        flash('เพิ่มผู้ใช้สำเร็จ', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/user_form.html', title='เพิ่มผู้ใช้', form=form, action='add')

@admin_bp.route('/users/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(id):
    user = User.query.get_or_404(id)
    form = UserForm(obj=user)
    
    # ป้องกันการแก้ไข admin คนสุดท้าย
    if user.is_admin() and User.query.filter_by(role='admin').count() == 1 and form.role.data != 'admin':
        flash('ไม่สามารถเปลี่ยนสิทธิ์ admin คนสุดท้ายได้', 'danger')
        return redirect(url_for('admin.users'))
    
    if form.validate_on_submit():
        user.username = form.username.data
        user.email = form.email.data
        user.role = form.role.data
        
        if form.password.data:
            user.set_password(form.password.data)
        
        db.session.commit()
        flash('แก้ไขผู้ใช้สำเร็จ', 'success')
        return redirect(url_for('admin.users'))
    
    # ไม่แสดงรหัสผ่านในฟอร์มแก้ไข
    form.password.data = ''
    
    return render_template('admin/user_form.html', title='แก้ไขผู้ใช้', form=form, action='edit')

@admin_bp.route('/users/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def delete_user(id):
    try:
        # ตรวจสอบว่าไม่สามารถลบตัวเองได้
        if current_user.id == id:
            flash('ไม่สามารถลบบัญชีที่กำลังใช้งานอยู่ได้', 'warning')
            return redirect(url_for('admin.users'))
        
        # ค้นหาผู้ใช้ที่ต้องการลบ
        user = User.query.get_or_404(id)
        
        # เก็บชื่อผู้ใช้ไว้สำหรับแสดงข้อความ
        username = user.username
        
        # ลบข้อมูล
        db.session.delete(user)
        db.session.commit()
        
        # แสดงข้อความว่าลบสำเร็จ
        flash(f'ลบผู้ใช้ {username} สำเร็จ', 'success')
        
    except Exception as e:
        # ถ้าเกิดข้อผิดพลาด ให้ rollback การทำงาน
        db.session.rollback()
        
        # บันทึกข้อผิดพลาดลงใน log
        current_app.logger.error(f"เกิดข้อผิดพลาดในการลบผู้ใช้ ID: {id}: {str(e)}")
        
        # แสดงข้อความแจ้งข้อผิดพลาด
        flash(f'เกิดข้อผิดพลาดในการลบผู้ใช้: {str(e)}', 'danger')
    
    # redirect กลับไปยังหน้าจัดการผู้ใช้
    return redirect(url_for('admin.users'))

@admin_bp.route('/stocks')
@login_required
@admin_required
def stocks():
    bank = request.args.get('bank', current_app.config['BANKS'][0])
    page = request.args.get('page', 1, type=int)
    
    # ตรวจสอบว่าธนาคารอยู่ในรายการที่เรารองรับหรือไม่
    if bank not in current_app.config['BANKS']:
        bank = current_app.config['BANKS'][0]
    
    # ดึงข้อมูลหุ้นตามธนาคารและเรียงตามวันที่ล่าสุด
    stocks = StockData.query.filter_by(bank_code=bank).order_by(StockData.date.desc()).paginate(
        page=page, per_page=10, error_out=False)
    
    return render_template('admin/stocks.html', 
                          title=f'จัดการข้อมูลหุ้น {bank}',
                          stocks=stocks,
                          bank=bank,
                          banks=current_app.config['BANKS'])

@admin_bp.route('/stocks/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_stock():
    form = StockDataForm()
    form.bank_code.choices = [(bank, bank) for bank in current_app.config['BANKS']]
    
    # ดึงข้อมูล GET parameter สำหรับธนาคาร (ถ้ามี)
    bank_code = request.args.get('bank', current_app.config['BANKS'][0])
    
    # ตรวจสอบว่าธนาคารอยู่ในรายการที่เรารองรับหรือไม่
    if bank_code not in current_app.config['BANKS']:
        bank_code = current_app.config['BANKS'][0]
    
    # เมื่อโหลดฟอร์มครั้งแรก (GET request)
    if request.method == 'GET':
        # ดึงข้อมูลล่าสุดของธนาคารที่เลือก
        latest_stock = StockData.query.filter_by(bank_code=bank_code).order_by(StockData.date.desc()).first()
        
        if latest_stock:
            # กำหนดค่าเริ่มต้นจากข้อมูลล่าสุด (ยกเว้นวันที่และราคาปิด)
            form.bank_code.data = latest_stock.bank_code
            # ไม่ต้องกำหนดวันที่และราคาปิด เพราะต้องกรอกใหม่ทุกครั้ง
            # form.date.data = None  # วันที่ต้องกรอกใหม่
            # form.close_price.data = None  # ราคาปิดต้องกรอกใหม่
            
            # กำหนดค่าอื่นๆ จากข้อมูลล่าสุด
            form.open_price.data = latest_stock.open_price
            form.high_price.data = latest_stock.high_price
            form.low_price.data = latest_stock.low_price
            form.volume.data = latest_stock.volume
            form.percent_change.data = latest_stock.percent_change
            form.gdp.data = latest_stock.gdp
            form.interest_rate.data = latest_stock.interest_rate
            form.total_assets.data = latest_stock.total_assets
            form.total_equity.data = latest_stock.total_equity
            form.total_liabilities.data = latest_stock.total_liabilities
            form.net_profit.data = latest_stock.net_profit
            form.eps.data = latest_stock.eps
            form.pe_ratio.data = latest_stock.pe_ratio
            form.pb_ratio.data = latest_stock.pb_ratio
            form.market_cap.data = latest_stock.market_cap
            form.book_value_per_share.data = latest_stock.book_value_per_share
            form.roe_percentage.data = latest_stock.roe_percentage
            form.roa_percentage.data = latest_stock.roa_percentage
            form.de_percentage.data = latest_stock.de_percentage
            form.quarter.data = latest_stock.quarter
    
    if form.validate_on_submit():
        # ตรวจสอบว่ามีข้อมูลของธนาคารและวันที่นี้ในระบบแล้วหรือไม่
        existing_stock = StockData.query.filter_by(
            bank_code=form.bank_code.data,
            date=form.date.data
        ).first()
        
        if existing_stock:
            flash(f'มีข้อมูลของธนาคาร {form.bank_code.data} ในวันที่ {form.date.data} อยู่แล้ว', 'danger')
            return redirect(url_for('admin.add_stock', bank=form.bank_code.data))
        
        stock = StockData(
            bank_code=form.bank_code.data,
            date=form.date.data,
            close_price=form.close_price.data,
            open_price=form.open_price.data,
            high_price=form.high_price.data,
            low_price=form.low_price.data,
            volume=form.volume.data,
            percent_change=form.percent_change.data,
            gdp=form.gdp.data,
            interest_rate=form.interest_rate.data,
            total_assets=form.total_assets.data,
            total_equity=form.total_equity.data,
            total_liabilities=form.total_liabilities.data,
            net_profit=form.net_profit.data,
            eps=form.eps.data,
            pe_ratio=form.pe_ratio.data,
            pb_ratio=form.pb_ratio.data,
            market_cap=form.market_cap.data,
            book_value_per_share=form.book_value_per_share.data,
            roe_percentage=form.roe_percentage.data,
            roa_percentage=form.roa_percentage.data,
            de_percentage=form.de_percentage.data,
            quarter=form.quarter.data
        )
        
        db.session.add(stock)
        db.session.commit()
        
        flash('เพิ่มข้อมูลหุ้นสำเร็จ', 'success')
        return redirect(url_for('admin.stocks', bank=form.bank_code.data))
    
    return render_template('admin/stock_form.html', title='เพิ่มข้อมูลหุ้น', form=form, action='add')

@admin_bp.route('/stocks/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_stock(id):
    stock = StockData.query.get_or_404(id)
    form = StockDataForm(obj=stock)
    form.bank_code.choices = [(bank, bank) for bank in current_app.config['BANKS']]
    
    if form.validate_on_submit():
        # ตรวจสอบว่าถ้ามีการเปลี่ยนธนาคารหรือวันที่ จะไม่ซ้ำกับข้อมูลที่มีอยู่
        if form.bank_code.data != stock.bank_code or form.date.data != stock.date:
            existing_stock = StockData.query.filter_by(
                bank_code=form.bank_code.data,
                date=form.date.data
            ).first()
            
            if existing_stock and existing_stock.id != stock.id:
                flash(f'มีข้อมูลของธนาคาร {form.bank_code.data} ในวันที่ {form.date.data} อยู่แล้ว', 'danger')
                return redirect(url_for('admin.edit_stock', id=id))
        
        stock.bank_code = form.bank_code.data
        stock.date = form.date.data
        stock.close_price = form.close_price.data
        stock.open_price = form.open_price.data
        stock.high_price = form.high_price.data
        stock.low_price = form.low_price.data
        stock.volume = form.volume.data
        stock.percent_change = form.percent_change.data
        stock.gdp = form.gdp.data
        stock.interest_rate = form.interest_rate.data
        stock.total_assets = form.total_assets.data
        stock.total_equity = form.total_equity.data
        stock.total_liabilities = form.total_liabilities.data
        stock.net_profit = form.net_profit.data
        stock.eps = form.eps.data
        stock.pe_ratio = form.pe_ratio.data
        stock.pb_ratio = form.pb_ratio.data
        stock.market_cap = form.market_cap.data
        stock.book_value_per_share = form.book_value_per_share.data
        stock.roe_percentage = form.roe_percentage.data
        stock.roa_percentage = form.roa_percentage.data
        stock.de_percentage = form.de_percentage.data
        stock.quarter = form.quarter.data
        stock.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('แก้ไขข้อมูลหุ้นสำเร็จ', 'success')
        return redirect(url_for('admin.stocks', bank=stock.bank_code))
    
    return render_template('admin/stock_form.html', title='แก้ไขข้อมูลหุ้น', form=form, action='edit')

@admin_bp.route('/stocks/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def delete_stock(id):
    stock = StockData.query.get_or_404(id)
    bank_code = stock.bank_code
    
    db.session.delete(stock)
    db.session.commit()
    
    flash('ลบข้อมูลหุ้นสำเร็จ', 'success')
    return redirect(url_for('admin.stocks', bank=bank_code))

@admin_bp.route('/import-excel', methods=['POST'])
@login_required
@admin_required
def import_excel():
    if 'file' not in request.files:
        flash('ไม่พบไฟล์', 'danger')
        return redirect(url_for('admin.stocks'))
    
    file = request.files['file']
    if file.filename == '':
        flash('ไม่ได้เลือกไฟล์', 'danger')
        return redirect(url_for('admin.stocks'))
    
    if not file.filename.endswith(('.xlsx', '.xls', '.csv')):
        flash('ไฟล์ต้องเป็นไฟล์ Excel (.xlsx, .xls) หรือ CSV', 'danger')
        return redirect(url_for('admin.stocks'))
    
    bank_code = request.form.get('bank_code', '')
    if not bank_code or bank_code not in current_app.config['BANKS']:
        flash('กรุณาเลือกธนาคารที่ถูกต้อง', 'danger')
        return redirect(url_for('admin.stocks'))
    
    try:
        # อ่านข้อมูลจากไฟล์
        if file.filename.endswith('.csv'):
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)
        
        # ตรวจสอบว่ามีคอลัมน์ Date หรือไม่
        date_column = next((col for col in df.columns if col.lower() == 'date'), None)
        if not date_column:
            flash('ไฟล์ต้องมีคอลัมน์ Date', 'danger')
            return redirect(url_for('admin.stocks'))
        
        # แปลงชื่อคอลัมน์ให้อยู่ในรูปแบบที่ถูกต้อง
        column_mapping = {
            'date': 'Date',
            'closeprice': 'closePrice',
            'openprice': 'OpenPrice',
            'high': 'High',
            'low': 'Low',
            'volume': 'Volume',
            '% change': '% Change',
            'gdp': 'GDP',
            'interestrate': 'InterestRate',
            'total_assets': 'Total_Assets',
            'total_equity': 'Total_Equity',
            'total_liabilities': 'Total_Liabilities',
            'netprofit': 'NetProfit',
            'eps': 'EPS',
            'p/e': 'P/E',
            'p/bv': 'P/BV',
            'market_cap': 'Market_Cap',
            'book_value_per_share': 'Book_Value_per_Share',
            'roe%': 'ROE%',
            'roa%': 'ROA%',
            'd/e%': 'D/E%',
            'quarter': 'Quarter'
        }
        
        df.columns = [column_mapping.get(col.lower(), col) for col in df.columns]
        
        # แปลงวันที่ให้เป็นรูปแบบที่ถูกต้อง
        df['Date'] = pd.to_datetime(df['Date']).dt.date
        
        # นำเข้าข้อมูลลงฐานข้อมูล
        counter = 0
        for _, row in df.iterrows():
            date = row['Date']
            
            # ตรวจสอบว่ามีข้อมูลนี้อยู่แล้วหรือไม่
            existing_data = StockData.query.filter_by(
                bank_code=bank_code,
                date=date
            ).first()
            
            if existing_data:
                # อัปเดตข้อมูลที่มีอยู่
                if 'closePrice' in df.columns: existing_data.close_price = row['closePrice']
                if 'OpenPrice' in df.columns: existing_data.open_price = row['OpenPrice']
                if 'High' in df.columns: existing_data.high_price = row['High']
                if 'Low' in df.columns: existing_data.low_price = row['Low']
                if 'Volume' in df.columns: existing_data.volume = row['Volume']
                if '% Change' in df.columns: existing_data.percent_change = row['% Change']
                if 'GDP' in df.columns: existing_data.gdp = row['GDP']
                if 'InterestRate' in df.columns: existing_data.interest_rate = row['InterestRate']
                if 'Total_Assets' in df.columns: existing_data.total_assets = row['Total_Assets']
                if 'Total_Equity' in df.columns: existing_data.total_equity = row['Total_Equity']
                if 'Total_Liabilities' in df.columns: existing_data.total_liabilities = row['Total_Liabilities']
                if 'NetProfit' in df.columns: existing_data.net_profit = row['NetProfit']
                if 'EPS' in df.columns: existing_data.eps = row['EPS']
                if 'P/E' in df.columns: existing_data.pe_ratio = row['P/E']
                if 'P/BV' in df.columns: existing_data.pb_ratio = row['P/BV']
                if 'Market_Cap' in df.columns: existing_data.market_cap = row['Market_Cap']
                if 'Book_Value_per_Share' in df.columns: existing_data.book_value_per_share = row['Book_Value_per_Share']
                if 'ROE%' in df.columns: existing_data.roe_percentage = row['ROE%']
                if 'ROA%' in df.columns: existing_data.roa_percentage = row['ROA%']
                if 'D/E%' in df.columns: existing_data.de_percentage = row['D/E%']
                if 'Quarter' in df.columns: existing_data.quarter = row['Quarter']
                
                existing_data.updated_at = datetime.utcnow()
            else:
                # สร้างข้อมูลใหม่
                stock_data = StockData(
                    bank_code=bank_code,
                    date=date,
                    close_price=row.get('closePrice', 0),
                    open_price=row.get('OpenPrice', 0),
                    high_price=row.get('High', 0),
                    low_price=row.get('Low', 0),
                    volume=row.get('Volume', 0),
                    percent_change=row.get('% Change', 0),
                    gdp=row.get('GDP', None),
                    interest_rate=row.get('InterestRate', None),
                    total_assets=row.get('Total_Assets', None),
                    total_equity=row.get('Total_Equity', None),
                    total_liabilities=row.get('Total_Liabilities', None),
                    net_profit=row.get('NetProfit', None),
                    eps=row.get('EPS', None),
                    pe_ratio=row.get('P/E', None),
                    pb_ratio=row.get('P/BV', None),
                    market_cap=row.get('Market_Cap', None),
                    book_value_per_share=row.get('Book_Value_per_Share', None),
                    roe_percentage=row.get('ROE%', None),
                    roa_percentage=row.get('ROA%', None),
                    de_percentage=row.get('D/E%', None),
                    quarter=row.get('Quarter', None)
                )
                
                db.session.add(stock_data)
                counter += 1
        
        db.session.commit()
        flash(f'นำเข้าข้อมูลสำเร็จ {counter} รายการ', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'เกิดข้อผิดพลาดในการนำเข้าข้อมูล: {str(e)}', 'danger')
        current_app.logger.error(f'ข้อผิดพลาดในการนำเข้าข้อมูล: {str(e)}')
    
    return redirect(url_for('admin.stocks', bank=bank_code))

@admin_bp.route('/run-prediction/<bank>')
@login_required
@admin_required
def run_prediction(bank):
    # ตรวจสอบว่าธนาคารอยู่ในรายการที่รองรับหรือไม่
    if bank not in current_app.config['BANKS']:
        flash('ธนาคารที่เลือกไม่อยู่ในรายการที่รองรับ', 'danger')
        return redirect(url_for('admin.stocks'))
    
    try:
        # เรียกใช้ฟังก์ชันพยากรณ์จาก predictor.py
        from stock_app.prediction.predictor import predict_stock_prices
        
        # ลบข้อมูลการพยากรณ์เก่าก่อน (เฉพาะของวันนี้)
        today = datetime.now().date()
        old_predictions = Prediction.query.filter_by(
            bank_code=bank,
            prediction_date=today
        ).all()
        
        for pred in old_predictions:
            db.session.delete(pred)
        db.session.commit()
        
        # ทำการพยากรณ์ใหม่
        predictions = predict_stock_prices(bank)
        
        if predictions:
            flash(f'พยากรณ์ราคาหุ้น {bank} ล่วงหน้า 7 วันสำเร็จ', 'success')
        else:
            flash(f'เกิดข้อผิดพลาดในการพยากรณ์ราคาหุ้น {bank}', 'danger')
    
    except FileNotFoundError as e:
        flash(f'ไม่พบโมเดลสำหรับการพยากรณ์: {str(e)}', 'danger')
        return redirect(url_for('admin.stocks', bank=bank))
    
    except Exception as e:
        flash(f'เกิดข้อผิดพลาดในการพยากรณ์: {str(e)}', 'danger')
        current_app.logger.error(f'ข้อผิดพลาดในการพยากรณ์: {str(e)}')
    
    return redirect(url_for('dashboard.prediction', bank_code=bank))