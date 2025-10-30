import os
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score, mean_absolute_percentage_error
from scipy.stats import pearsonr
import joblib
import matplotlib
matplotlib.use('Agg')  # 🔧 ใช้ non-GUI backend
import matplotlib.pyplot as plt
import seaborn as sns

from datetime import datetime
import time 

def train_models_for_bank(bank_code):
    """
    ฝึกโมเดล Random Forest สำหรับแต่ละธนาคารและสร้างโมเดลสำหรับพยากรณ์ 7 วันล่วงหน้า
    
    Args:
        bank_code (str): รหัสธนาคาร ('KBANK', 'BBL', 'KTB')
    """
    # บันทึกเวลาเริ่มต้น
    start_time = time.time()
    print(f"\n{'='*60}")
    print(f"เริ่มสร้างโมเดลสำหรับธนาคาร {bank_code}")
    print(f"{'='*60}")
    
    # สร้างโฟลเดอร์สำหรับเก็บโมเดล
    os.makedirs(f'../models/{bank_code}', exist_ok=True)
    
    # โหลดข้อมูล
    file_path = f'../data/{bank_code}_data.xlsx'
    if not os.path.exists(file_path):
        file_path = f'../data/{bank_code}_data.csv'
        if not os.path.exists(file_path):
            print(f"ไม่พบไฟล์ข้อมูลสำหรับธนาคาร {bank_code}")
            return
    
    # อ่านข้อมูล
    df = pd.read_excel(file_path) if file_path.endswith('.xlsx') else pd.read_csv(file_path)
    
    print(f"โหลดข้อมูลสำเร็จ: {file_path}")
    print(f"รูปร่างข้อมูล: {df.shape}")
    
    df.columns = [col.strip().replace('_-', '_') for col in df.columns]
    # ตรวจสอบคอลัมน์
    print(f"คอลัมน์ทั้งหมด: {len(df.columns)}")
    
    # ตรวจสอบคอลัมน์เป้าหมาย (target columns)
    target_columns = [col.strip() for col in df.columns 
                     if not col.startswith('closePrice_+') and col not in ['Date']]
    print(f"คอลัมน์เป้าหมาย: {target_columns}")
    
    if not target_columns:
        print("ไม่พบคอลัมน์เป้าหมาย (closePrice_+N) ในข้อมูล")
        return
    
    # เลือกคอลัมน์สำหรับใช้เป็น features
    feature_columns = [col for col in df.columns if not col.startswith('closePrice_+') and col != 'Date']
    feature_columns = [col.strip().replace('_-', '_') for col in feature_columns] 
    
    # แก้ไขในส่วนที่บันทึก feature_columns
    feature_columns = [col for col in df.columns if not col.startswith('closePrice_+') and col != 'Date']
    standardized_features = []
    for col in feature_columns:
        # แยกส่วนหลักและส่วน lag (ถ้ามี)
        if '_' in col:
            base, lag = col.split('_', 1)
            # มาตรฐานรูปแบบ lag เป็น "_n" (เช่น "_1" แทนที่จะเป็น "_-1")
            lag = lag.replace('-', '') 
            standardized_features.append(f"{base}_{lag}")
        else:
            standardized_features.append(col)

    # บันทึก feature_columns ที่ได้มาตรฐาน
    os.makedirs(f'../models/{bank_code}', exist_ok=True)  # Ensure directory exists
    with open(f'../models/{bank_code}/feature_columns.txt', 'w') as f:
        f.write('\n'.join(standardized_features))
        
    # สร้างโมเดลสำหรับแต่ละวันล่วงหน้า
    all_results = []
    
    for day in range(1, 8):
        target_column = f'closePrice_+{day}'
        if target_column not in df.columns:
            print(f"ไม่พบคอลัมน์ {target_column} ในข้อมูล")
            continue
        
        print(f"\n{'='*40}")
        print(f"สร้างโมเดลสำหรับวันล่วงหน้าที่ {day}")
        print(f"{'='*40}")
        
        # แบ่งข้อมูลสำหรับสร้างโมเดล
        X = df[feature_columns]
        y = df[target_column]
        
        # ตรวจสอบและจัดการค่า NaN
        if X.isna().any().any():
            print(f"พบค่า NaN ในคอลัมน์ feature จำนวน {X.isna().sum().sum()} ค่า")
            X = X.fillna(0)  # แทนค่า NaN ด้วย 0 (หรือใช้วิธีอื่นๆ ตามความเหมาะสม)
        
        if y.isna().any():
            print(f"พบค่า NaN ในคอลัมน์เป้าหมาย {target_column} จำนวน {y.isna().sum()} ค่า")
            # ลบแถวที่มีค่า NaN ในคอลัมน์เป้าหมาย
            valid_indices = ~y.isna()
            X = X[valid_indices]
            y = y[valid_indices]
        
        # แบ่งข้อมูลสำหรับฝึกและทดสอบ
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, shuffle=True, random_state=42)
        
        print(f"จำนวนข้อมูลสำหรับฝึก: {X_train.shape[0]}")
        print(f"จำนวนข้อมูลสำหรับทดสอบ: {X_test.shape[0]}")
        
        # # สร้างโมเดล Random Forest
        # if day <= 3:  # สำหรับการพยากรณ์ระยะสั้น (1-3 วัน) ใช้ Parameter Grid Search แบบละเอียด
        #     param_grid = {
        #         'n_estimators': [50, 100, 200],
        #         'max_depth': [5, 10, 15, 20, None],
        #         'min_samples_split': [2, 5, 10],
        #         'min_samples_leaf': [1, 2, 4]
        #     }
        # else:  # สำหรับการพยากรณ์ระยะยาว (4-7 วัน) ใช้ Parameter Grid Search แบบพื้นฐาน
        #     param_grid = {
        #         'n_estimators': [100, 200],
        #         'max_depth': [10, 15, None],
        #         'min_samples_split': [2, 5],
        #         'min_samples_leaf': [1, 2]
        #     }
        
        # print("เริ่มค้นหาพารามิเตอร์ที่ดีที่สุดด้วย Grid Search...")
        # grid_search = GridSearchCV(
        #     RandomForestRegressor(random_state=42),
        #     param_grid,
        #     cv=5,
        #     scoring='neg_mean_squared_error',
        #     n_jobs=-1,
        #     verbose=1
        # )
        
        # grid_search.fit(X_train, y_train)
        
        # best_params = grid_search.best_params_
        # best_score = grid_search.best_score_
        # print(f"พารามิเตอร์ที่ดีที่สุด: {best_params}")
        # print(f"คะแนนที่ดีที่สุด (negative MSE): {best_score:.4f}")
        
        # # สร้างโมเดลด้วยพารามิเตอร์ที่ดีที่สุด
        # best_model = grid_search.best_estimator_

        # แทนที่ param_grid แบบละเอียดและใช้ค่าที่กำหนดตายตัว
        model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            min_samples_split=2,
            min_samples_leaf=1,
            random_state=42,
            n_jobs=-1
        )
        model.fit(X_train, y_train)        
        # ประเมินโมเดลบนชุดข้อมูลฝึกและทดสอบ
        y_train_pred = model.predict(X_train)
        y_test_pred = model.predict(X_test)
        
        # คำนวณเมทริกซ์
        train_rmse = np.sqrt(mean_squared_error(y_train, y_train_pred))
        test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))
        
        train_mae = mean_absolute_error(y_train, y_train_pred)
        test_mae = mean_absolute_error(y_test, y_test_pred)
        
        train_r2 = r2_score(y_train, y_train_pred)
        test_r2 = r2_score(y_test, y_test_pred)
        
        train_corr, _ = pearsonr(y_train, y_train_pred)
        test_corr, _ = pearsonr(y_test, y_test_pred)
        
        # คำนวณ MAPE (เฉพาะค่าที่ไม่เป็น 0)
        train_mape = np.mean(np.abs((y_train - y_train_pred) / y_train)) * 100 if np.all(y_train != 0) else np.nan
        test_mape = np.mean(np.abs((y_test - y_test_pred) / y_test)) * 100 if np.all(y_test != 0) else np.nan
        
        # แสดงผลเมทริกซ์
        print(f"\nผลการประเมินโมเดลสำหรับวันล่วงหน้าที่ {day}:")
        print(f"RMSE (Train): {train_rmse:.4f}, (Test): {test_rmse:.4f}")
        print(f"MAE (Train): {train_mae:.4f}, (Test): {test_mae:.4f}")
        print(f"R² (Train): {train_r2:.4f}, (Test): {test_r2:.4f}")
        print(f"Correlation (Train): {train_corr:.4f}, (Test): {test_corr:.4f}")
        if not np.isnan(train_mape) and not np.isnan(test_mape):
            print(f"MAPE (Train): {train_mape:.2f}%, (Test): {test_mape:.2f}%")
        
        # บันทึกผลการประเมิน
        result = {
            'bank': bank_code,
            'day': day,
            'target_column': target_column,
            'train_rmse': train_rmse,
            'test_rmse': test_rmse,
            'train_mae': train_mae,
            'test_mae': test_mae,
            'train_r2': train_r2,
            'test_r2': test_r2,
            'train_corr': train_corr,
            'test_corr': test_corr,
            'best_params': model
        }
        
        if not np.isnan(train_mape) and not np.isnan(test_mape):
            result['train_mape'] = train_mape
            result['test_mape'] = test_mape
        
        all_results.append(result)
        
        # บันทึกโมเดล
        model_path = f'../models/{bank_code}/model_day{day}.pkl'
        joblib.dump(model, model_path)
        print(f"บันทึกโมเดลไปที่ {model_path}")
        
        # สร้างกราฟเปรียบเทียบค่าจริงและค่าทำนาย
        plt.figure(figsize=(12, 6))
        
        plt.subplot(1, 2, 1)
        plt.scatter(y_train, y_train_pred, alpha=0.5)
        plt.plot([y_train.min(), y_train.max()], [y_train.min(), y_train.max()], 'r--')
        plt.xlabel('ค่าจริง')
        plt.ylabel('ค่าทำนาย')
        plt.title(f'ชุดข้อมูลฝึก (R² = {train_r2:.4f})')
        
        plt.subplot(1, 2, 2)
        plt.scatter(y_test, y_test_pred, alpha=0.5)
        plt.plot([y_test.min(), y_test.max()], [y_test.min(), y_test.max()], 'r--')
        plt.xlabel('ค่าจริง')
        plt.ylabel('ค่าทำนาย')
        plt.title(f'ชุดข้อมูลทดสอบ (R² = {test_r2:.4f})')
        
        plt.tight_layout()
        plt.savefig(f'../models/{bank_code}/model_day{day}_performance.png')
        plt.close()
        
        # วิเคราะห์ความสำคัญของ features
        feature_importances = model.feature_importances_
        features_df = pd.DataFrame({
            'Feature': feature_columns,
            'Importance': feature_importances
        }).sort_values('Importance', ascending=False)
        
        # บันทึกความสำคัญของ features
        features_df.to_csv(f'../models/{bank_code}/feature_importance_day{day}.csv', index=False)
        
        # แสดงกราฟความสำคัญของ features (แสดงเฉพาะ 20 อันดับแรก)
        plt.figure(figsize=(12, 8))
        top_features = features_df.head(20)
        sns.barplot(x='Importance', y='Feature', data=top_features)
        plt.title(f'20 Features ที่สำคัญที่สุดสำหรับการพยากรณ์วันล่วงหน้าที่ {day}')
        plt.tight_layout()
        plt.savefig(f'../models/{bank_code}/top_features_day{day}.png')
        plt.close()
    
    # บันทึกผลการประเมินทั้งหมด
    if all_results:
        results_df = pd.DataFrame(all_results)
        results_df.to_csv(f'../models/{bank_code}/model_evaluation.csv', index=False)
        
        # สร้างกราฟสรุปผลการประเมิน
        plt.figure(figsize=(15, 10))
        
        plt.subplot(2, 2, 1)
        plt.plot(results_df['day'], results_df['train_rmse'], 'o-', label='Train')
        plt.plot(results_df['day'], results_df['test_rmse'], 's-', label='Test')
        plt.xlabel('วันล่วงหน้า')
        plt.ylabel('RMSE')
        plt.title('RMSE vs วันล่วงหน้า')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        plt.subplot(2, 2, 2)
        plt.plot(results_df['day'], results_df['train_mae'], 'o-', label='Train')
        plt.plot(results_df['day'], results_df['test_mae'], 's-', label='Test')
        plt.xlabel('วันล่วงหน้า')
        plt.ylabel('MAE')
        plt.title('MAE vs วันล่วงหน้า')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        plt.subplot(2, 2, 3)
        plt.plot(results_df['day'], results_df['train_r2'], 'o-', label='Train')
        plt.plot(results_df['day'], results_df['test_r2'], 's-', label='Test')
        plt.xlabel('วันล่วงหน้า')
        plt.ylabel('R²')
        plt.title('R² vs วันล่วงหน้า')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        plt.subplot(2, 2, 4)
        if 'train_mape' in results_df.columns and 'test_mape' in results_df.columns:
            plt.plot(results_df['day'], results_df['train_mape'], 'o-', label='Train')
            plt.plot(results_df['day'], results_df['test_mape'], 's-', label='Test')
            plt.xlabel('วันล่วงหน้า')
            plt.ylabel('MAPE (%)')
            plt.title('MAPE vs วันล่วงหน้า')
            plt.legend()
            plt.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(f'../models/{bank_code}/performance_summary.png')
        plt.close()
    
    # คำนวณเวลาที่ใช้
    end_time = time.time()
    elapsed_time = end_time - start_time
    print(f"\nสร้างโมเดลสำหรับธนาคาร {bank_code} เสร็จสิ้น")
    print(f"เวลาที่ใช้: {elapsed_time:.2f} วินาที")
    print(f"{'='*60}\n")

def main():
    """
    ฟังก์ชันหลักสำหรับเริ่มต้นสร้างโมเดลสำหรับทุกธนาคาร
    """
    start_time = time.time()
    print(f"เริ่มต้นสร้างโมเดลสำหรับทุกธนาคาร: {datetime.now()}")
    
    # สร้างโฟลเดอร์สำหรับเก็บโมเดล
    os.makedirs('../models', exist_ok=True)
    
    # สร้างโมเดลสำหรับแต่ละธนาคาร
    for bank_code in ['KBANK', 'BBL', 'KTB']:
        train_models_for_bank(bank_code)
    
    # คำนวณเวลาที่ใช้ทั้งหมด
    end_time = time.time()
    total_time = end_time - start_time
    print(f"สร้างโมเดลสำหรับทุกธนาคารเสร็จสิ้น: {datetime.now()}")
    print(f"เวลาที่ใช้ทั้งหมด: {total_time:.2f} วินาที ({total_time/60:.2f} นาที)")

if __name__ == "__main__":
    main()