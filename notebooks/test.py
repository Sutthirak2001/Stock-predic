import os
import time
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib
matplotlib.use('Agg')  # 🔧 ใช้ non-GUI backend
import matplotlib.pyplot as plt

from scipy.stats import pearsonr
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import (
    mean_squared_error,
    mean_absolute_error,
    r2_score,
    mean_absolute_percentage_error
)


# ============================================================
# 🔹 ฟังก์ชันหลัก: ฝึกโมเดล Random Forest สำหรับแต่ละธนาคาร
# ============================================================
def train_models_for_bank(bank_code):
    """
    ฝึกโมเดล Random Forest สำหรับแต่ละธนาคารและสร้างโมเดลสำหรับพยากรณ์ 7 วันล่วงหน้า
    Args:
        bank_code (str): รหัสธนาคาร ('KBANK', 'BBL', 'KTB')
    """

    # เริ่มจับเวลา
    start_time = time.time()
    print(f"\n{'='*60}")
    print(f"เริ่มสร้างโมเดลสำหรับธนาคาร {bank_code}")
    print(f"{'='*60}")

    # --- เตรียมโฟลเดอร์สำหรับเก็บโมเดล ---
    os.makedirs(f'../models/{bank_code}', exist_ok=True)

    # --- โหลดข้อมูล ---
    file_path = f'../data/{bank_code}_data.xlsx'
    if not os.path.exists(file_path):
        file_path = f'../data/{bank_code}_data.csv'
        if not os.path.exists(file_path):
            print(f"ไม่พบไฟล์ข้อมูลสำหรับธนาคาร {bank_code}")
            return

    df = pd.read_excel(file_path) if file_path.endswith('.xlsx') else pd.read_csv(file_path)
    print(f"โหลดข้อมูลสำเร็จ: {file_path}")
    print(f"รูปร่างข้อมูล: {df.shape}")

    df.columns = [col.strip().replace('_-', '_') for col in df.columns]
    print(f"คอลัมน์ทั้งหมด: {len(df.columns)}")

    # --- คอลัมน์เป้าหมาย ---
    target_columns = [col.strip() for col in df.columns if col.startswith('closePrice_+') and col != 'Date']
    if not target_columns:
        print("ไม่พบคอลัมน์เป้าหมาย (closePrice_+N) ในข้อมูล")
        return
    print(f"คอลัมน์เป้าหมาย: {target_columns}")

    # --- เลือกคอลัมน์ feature ---
    feature_columns = [col for col in df.columns if not col.startswith('closePrice_+') and col != 'Date']
    standardized_features = []

    for col in feature_columns:
        if '_' in col:
            base, lag = col.split('_', 1)
            lag = lag.replace('-', '')
            standardized_features.append(f"{base}_{lag}")
        else:
            standardized_features.append(col)

    # บันทึก feature columns
    with open(f'../models/{bank_code}/feature_columns.txt', 'w') as f:
        f.write('\n'.join(standardized_features))

    # ============================================================
    # 🔹 วนลูปฝึกโมเดลสำหรับแต่ละวันล่วงหน้า (1–7 วัน)
    # ============================================================
    all_results = []

    for day in range(1, 8):
        target_column = f'closePrice_+{day}'
        if target_column not in df.columns:
            print(f"ไม่พบคอลัมน์ {target_column} ในข้อมูล")
            continue

        print(f"\n{'='*40}")
        print(f"สร้างโมเดลสำหรับวันล่วงหน้าที่ {day}")
        print(f"{'='*40}")

        # เตรียมข้อมูล
        X = df[feature_columns]
        y = df[target_column]

        # จัดการค่า NaN
        if X.isna().any().any():
            print(f"พบค่า NaN ใน feature {X.isna().sum().sum()} ค่า — แทนด้วย 0")
            X = X.fillna(0)
        if y.isna().any():
            print(f"พบค่า NaN ใน target {y.isna().sum()} ค่า — ลบออก")
            valid_idx = ~y.isna()
            X, y = X[valid_idx], y[valid_idx]

        # แบ่ง train/test
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.3, shuffle=True, random_state=42
        )
        print(f"จำนวนข้อมูลฝึก: {X_train.shape[0]}")
        print(f"จำนวนข้อมูลทดสอบ: {X_test.shape[0]}")

        # ========================================================
        # 🔹 Grid Search หาพารามิเตอร์ที่ดีที่สุด
        # ========================================================
        if day <= 3:
            param_grid = {
                'n_estimators': [50, 100, 200],
                'max_depth': [5, 10, 15, 20, None],
                'min_samples_split': [2, 5, 10],
                'min_samples_leaf': [1, 2, 4]
            }
        else:
            param_grid = {
                'n_estimators': [100, 200],
                'max_depth': [10, 15, None],
                'min_samples_split': [2, 5],
                'min_samples_leaf': [1, 2]
            }

        print("เริ่มค้นหาพารามิเตอร์ที่ดีที่สุดด้วย Grid Search...")
        grid_search = GridSearchCV(
            RandomForestRegressor(random_state=42),
            param_grid,
            cv=5,
            scoring='neg_mean_squared_error',
            n_jobs=-1,
            verbose=1
        )
        grid_search.fit(X_train, y_train)

        best_params = grid_search.best_params_
        print(f"พารามิเตอร์ที่ดีที่สุด: {best_params}")

        # ========================================================
        # 🔹 ประเมินโมเดล
        # ========================================================
        best_model = grid_search.best_estimator_
        y_train_pred = best_model.predict(X_train)
        y_test_pred = best_model.predict(X_test)

        # Metrics
        train_rmse = np.sqrt(mean_squared_error(y_train, y_train_pred))
        test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))

        train_mae = mean_absolute_error(y_train, y_train_pred)
        test_mae = mean_absolute_error(y_test, y_test_pred)

        train_r2 = r2_score(y_train, y_train_pred)
        test_r2 = r2_score(y_test, y_test_pred)

        train_corr, _ = pearsonr(y_train, y_train_pred)
        test_corr, _ = pearsonr(y_test, y_test_pred)

        train_mape = (
            np.mean(np.abs((y_train - y_train_pred) / y_train)) * 100
            if np.all(y_train != 0) else np.nan
        )
        test_mape = (
            np.mean(np.abs((y_test - y_test_pred) / y_test)) * 100
            if np.all(y_test != 0) else np.nan
        )

        print(f"\nผลการประเมินโมเดลวัน {day}:")
        print(f"RMSE (Train): {train_rmse:.4f}, (Test): {test_rmse:.4f}")
        print(f"MAE (Train): {train_mae:.4f}, (Test): {test_mae:.4f}")
        print(f"R² (Train): {train_r2:.4f}, (Test): {test_r2:.4f}")
        print(f"Corr (Train): {train_corr:.4f}, (Test): {test_corr:.4f}")
        if not np.isnan(train_mape):
            print(f"MAPE (Train): {train_mape:.2f}%, (Test): {test_mape:.2f}%")

        # ========================================================
        # 🔹 บันทึกผล
        # ========================================================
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
            'best_params': str(best_params)
        }

        if not np.isnan(train_mape):
            result['train_mape'] = train_mape
            result['test_mape'] = test_mape

        all_results.append(result)

        # --- บันทึกโมเดล ---
        model_path = f'../models/{bank_code}/model_day{day}.pkl'
        joblib.dump(best_model, model_path)
        print(f"บันทึกโมเดลไปที่ {model_path}")

        # # ========================================================
        # # 🔹 สร้างกราฟผลการพยากรณ์
        # # ========================================================
        # plt.figure(figsize=(12, 6))
        # plt.subplot(1, 2, 1)
        # plt.scatter(y_train, y_train_pred, alpha=0.5)
        # plt.plot([y_train.min(), y_train.max()], [y_train.min(), y_train.max()], 'r--')
        # plt.xlabel('ค่าจริง')
        # plt.ylabel('ค่าทำนาย')
        # plt.title(f'Train (R² = {train_r2:.4f})')

        # plt.subplot(1, 2, 2)
        # plt.scatter(y_test, y_test_pred, alpha=0.5)
        # plt.plot([y_test.min(), y_test.max()], [y_test.min(), y_test.max()], 'r--')
        # plt.xlabel('ค่าจริง')
        # plt.ylabel('ค่าทำนาย')
        # plt.title(f'Test (R² = {test_r2:.4f})')

        plt.tight_layout()
        plt.savefig(f'../models/{bank_code}/model_day{day}_performance.png')
        plt.close()
    
         # --- สร้างกราฟ Actual vs Predicted (เฉพาะช่วงพยากรณ์ 7 วัน) ---
        plt.style.use('seaborn-v0_8-whitegrid')
        fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)

        # === เตรียมข้อมูลสำหรับ Train ===
        y_pred_train = best_model.predict(X_train)
        actual_train_7 = y_train.values[-7:]
        predicted_train_7 = y_pred_train[-7:]
        x_days = np.arange(1, 8)

        axes[0].plot(x_days, actual_train_7, color='blue', marker='o', label='Actual (Train)')
        axes[0].plot(x_days, predicted_train_7, color='magenta', linestyle='--', marker='x', label='Predicted (Train)')
        axes[0].set_title(f'T+{day}: Actual vs Predicted (Averaged by Forecast Day) - Train', fontsize=12)
        axes[0].set_ylabel('Closing Price (Baht)')
        axes[0].legend()
        axes[0].grid(True)

        # === เตรียมข้อมูลสำหรับ Test ===
        actual_test_7 = y_test.values[-7:]
        predicted_test_7 = y_test_pred[-7:]

        axes[1].plot(x_days, actual_test_7, color='green', marker='o', label='Actual (Test)')
        axes[1].plot(x_days, predicted_test_7, color='orange', linestyle='--', marker='x', label='Predicted (Test)')
        axes[1].set_title(f'T+{day}: Actual vs Predicted (Averaged by Forecast Day) - Test', fontsize=12)
        axes[1].set_xlabel('Forecast Day (1–7)')
        axes[1].set_ylabel('Closing Price (Baht)')
        axes[1].legend()
        axes[1].grid(True)

        # ปรับแต่ง layout และบันทึกไฟล์
        plt.tight_layout()
        graph_path = f'../models/{bank_code}/performance_T+{day}.png'
        plt.savefig(graph_path, bbox_inches='tight')
        plt.close()
        print(f"📈 บันทึกกราฟไปที่: {graph_path}")



        # # ========================================================
        # # 🔹 วิเคราะห์ Feature Importance
        # # ========================================================
        # features_df = pd.DataFrame({
        #     'Feature': feature_columns,
        #     'Importance': best_model.feature_importances_
        # }).sort_values('Importance', ascending=False)

        # features_df.to_csv(f'../models/{bank_code}/feature_importance_day{day}.csv', index=False)

        # plt.figure(figsize=(12, 8))
        # sns.barplot(x='Importance', y='Feature', data=features_df.head(20))
        # plt.title(f'20 Features ที่สำคัญที่สุด (Day {day})')
        # plt.tight_layout()
        # plt.savefig(f'../models/{bank_code}/top_features_day{day}.png')
        # plt.close()

    # ============================================================
    # 🔹 สรุปผลรวมทั้งหมด
    # ============================================================
    if all_results:
        results_df = pd.DataFrame(all_results)
        results_df.to_csv(f'../models/{bank_code}/model_evaluation.csv', index=False)

        plt.figure(figsize=(15, 10))
        metrics = [
            ('train_rmse', 'test_rmse', 'RMSE'),
            ('train_mae', 'test_mae', 'MAE'),
            ('train_r2', 'test_r2', 'R²'),
            ('train_mape', 'test_mape', 'MAPE (%)')
        ]

        for i, (train_m, test_m, title) in enumerate(metrics, 1):
            if train_m not in results_df.columns:
                continue
            plt.subplot(2, 2, i)
            plt.plot(results_df['day'], results_df[train_m], 'o-', label='Train')
            plt.plot(results_df['day'], results_df[test_m], 's-', label='Test')
            plt.xlabel('วันล่วงหน้า')
            plt.ylabel(title)
            plt.title(f'{title} vs วันล่วงหน้า')
            plt.legend()
            plt.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(f'../models/{bank_code}/performance_summary.png')
        plt.close()

    # --- เวลาในการประมวลผล ---
    elapsed_time = time.time() - start_time
    print(f"\nสร้างโมเดลสำหรับ {bank_code} เสร็จสิ้นใน {elapsed_time:.2f} วินาที")
    print(f"{'='*60}\n")


# ============================================================
# 🔹 ฟังก์ชันหลักของโปรแกรม
# ============================================================
def main():
    start_time = time.time()
    print(f"เริ่มต้นสร้างโมเดลทั้งหมด: {datetime.now()}")

    os.makedirs('../models', exist_ok=True)

    for bank_code in ['KBANK', 'BBL', 'KTB']:
        train_models_for_bank(bank_code)

    total_time = time.time() - start_time
    print(f"\nสร้างโมเดลทั้งหมดเสร็จสิ้น: {datetime.now()}")
    print(f"ใช้เวลา: {total_time:.2f} วินาที ({total_time/60:.2f} นาที)")


# ============================================================
# 🔹 Entry Point
# ============================================================
if __name__ == "__main__":
    main()
