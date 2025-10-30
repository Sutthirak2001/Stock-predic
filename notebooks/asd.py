import os
import pandas as pd
import numpy as np
import time
import json
from datetime import datetime

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
import joblib

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates


def train_models_for_bank(bank_code):
    """
    ฝึกโมเดล Random Forest สำหรับข้อมูล Time Series (ราคาหุ้น)
    ⚡ เวอร์ชันทดสอบเร็ว:
       - ปิด GridSearchCV
       - ปิด Cross Validation
       - ใช้พารามิเตอร์ค่าคงที่
    """
    overall_start_time = time.time()
    print(f"\n{'='*60}")
    print(f"เริ่มสร้างโมเดล (FAST TEST MODE) สำหรับธนาคาร {bank_code}")
    print(f"{'='*60}")
    
    os.makedirs(f'../models/{bank_code}', exist_ok=True)
    summary_list = []

    # --- โหลดข้อมูล ---
    file_path = f'../data/{bank_code}_data.xlsx'
    if not os.path.exists(file_path):
        file_path = f'../data/{bank_code}_data.csv'
        if not os.path.exists(file_path):
            print(f"ไม่พบไฟล์ข้อมูลสำหรับธนาคาร {bank_code}")
            return
            
    df = pd.read_excel(file_path) if file_path.endswith('.xlsx') else pd.read_csv(file_path)
    df['Date'] = pd.to_datetime(df['Date'])
    df.columns = [col.strip() for col in df.columns]

    feature_columns = [col for col in df.columns if not col.startswith('closePrice_+') and col != 'Date']
    
    # --- บันทึกชื่อฟีเจอร์ ---
    with open(f'../models/{bank_code}/feature_columns.txt', 'w') as f:
        f.write('\n'.join(feature_columns))

    # --- Loop แต่ละ T+day ---
    for day in range(1, 8):
        loop_start_time = time.time()
        target_column = f'closePrice_+{day}'
        if target_column not in df.columns:
            continue
            
        print(f"\n{'='*40}")
        print(f"กำลังประมวลผล (FAST TEST) สำหรับ T+{day} ({target_column})")
        print(f"{'='*40}")
        
        # --- เตรียมข้อมูล ---
        temp_df = df[['Date', target_column] + feature_columns].dropna(subset=[target_column]).copy()
        X = temp_df[feature_columns].fillna(0)
        y = temp_df[target_column]
        dates = temp_df['Date']
        
        # --- แบ่ง train/test 70:30 ---
        X_train, X_test, y_train, y_test, dates_train, dates_test = train_test_split(
            X, y, dates, test_size=0.3, shuffle=True
        )

        # ============================================================
        # ⚡ ปิด GridSearchCV เพื่อไม่ให้ใช้เวลานาน
        # ============================================================
        # param_grid = {
        #     'n_estimators': [100],
        #     'max_depth': [10, None],
        #     'min_samples_split': [2, 5],
        #     'min_samples_leaf': [1]
        # }
        # print("กำลังค้นหาพารามิเตอร์ที่ดีที่สุดด้วย GridSearchCV...")
        # grid_search = GridSearchCV(...)
        # grid_search.fit(X_train, y_train)
        # best_params = grid_search.best_params_

        # ใช้พารามิเตอร์คงที่แทน (เพื่อให้รันเร็ว)
        best_params = {
            "n_estimators": 50,
            "max_depth": 10,
            "min_samples_split": 2,
            "min_samples_leaf": 1
        }
        print(f"ใช้ค่าพารามิเตอร์แบบกำหนดเอง : {best_params}")

        # ============================================================
        # ⚡ ปิด Cross Validation 10-Fold
        # ============================================================
        # print("\nกำลังประเมินโมเดลด้วย 10-fold TimeSeriesSplit...")
        # predictions_cv = cross_val_predict(...)
        # r2_cv = ...
        # rmse_cv = ...
        # mae_cv = ...
        # mape_cv = ...
        # ============================================================

        # --- ฝึกโมเดล Production แบบเร็ว ---
        final_model = RandomForestRegressor(random_state=42, **best_params)
        final_model.fit(X_train, y_train)

        # --- ประเมินบน Test set ---
        y_pred_test = final_model.predict(X_test)
        r2_test = r2_score(y_test, y_pred_test)
        rmse_test = np.sqrt(mean_squared_error(y_test, y_pred_test))
        mae_test = mean_absolute_error(y_test, y_pred_test)
        mape_test = np.mean(np.abs((y_test - y_pred_test) / np.where(y_test == 0, 1, y_test))) * 100

        print("\n--- ผลการทดสอบบน Test Set ---")
        print(f"  R² (Test): {r2_test:.4f}")
        print(f"  RMSE (Test): {rmse_test:.4f}")
        print(f"  MAE (Test): {mae_test:.4f}")
        print(f"  MAPE (Test): {mape_test:.2f}%")

# --- สร้างกราฟ Actual vs Predicted (เฉพาะช่วงพยากรณ์ 7 วัน) ---
plt.style.use('seaborn-v0_8-whitegrid')
fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)   

# === เตรียมข้อมูลสำหรับ Train ===
y_pred_train = final_model.predict(X_train)
actual_train_7 = y_train.values[-7:]
predicted_train_7 = y_pred_train[-7:]
x_days = np.arange(1, 8)

axes[0].plot(x_days, actual_train_7, color='blue', marker='o', label='Actual (Train)', markersize=6)
axes[0].plot(x_days, predicted_train_7, color='magenta', linestyle='--', marker='x', label='Predicted (Train)', markersize=6)
axes[0].set_title(f'T+{day}: Actual vs Predicted (Averaged by Forecast Day) - Train', fontsize=12)
axes[0].set_ylabel('Closing Price (Baht)')

# ปรับ y-axis limits ให้มีพื้นที่สำหรับ legend
y_min_train = min(actual_train_7.min(), predicted_train_7.min())
y_max_train = max(actual_train_7.max(), predicted_train_7.max())
y_range_train = y_max_train - y_min_train
axes[0].set_ylim(y_min_train - y_range_train * 0.1, y_max_train + y_range_train * 0.15)

axes[0].legend(
    loc='upper right',
    frameon=True,
    framealpha=0.9,
    facecolor='white',
    edgecolor='gray',
    handlelength=2.5,
    handletextpad=0.8
)
axes[0].grid(True)

# === เตรียมข้อมูลสำหรับ Test ===
actual_test_7 = y_test.values[-7:]
predicted_test_7 = y_pred_test[-7:]

axes[1].plot(x_days, actual_test_7, color='green', marker='o', label='Actual (Test)', markersize=6)
axes[1].plot(x_days, predicted_test_7, color='orange', linestyle='--', marker='x', label='Predicted (Test)', markersize=6)
axes[1].set_title(f'T+{day}: Actual vs Predicted (Averaged by Forecast Day) - Test', fontsize=12)
axes[1].set_xlabel('Forecast Day (1–7)')
axes[1].set_ylabel('Closing Price (Baht)')

# ปรับ y-axis limits ให้มีพื้นที่สำหรับ legend
y_min_test = min(actual_test_7.min(), predicted_test_7.min())
y_max_test = max(actual_test_7.max(), predicted_test_7.max())
y_range_test = y_max_test - y_min_test
axes[1].set_ylim(y_min_test - y_range_test * 0.1, y_max_test + y_range_test * 0.15)

axes[1].legend(
    loc='upper right',
    frameon=True,
    framealpha=0.9,
    facecolor='white',
    edgecolor='gray',
    handlelength=2.5,
    handletextpad=0.8
)
    axes[1].grid(True)

        # Layout
        plt.tight_layout()

        # ปรับแต่ง layout และบันทึกไฟล์
        plt.tight_layout()
        graph_path = f'../models/{bank_code}/performance_T+{day}.png'
        plt.savefig(graph_path, bbox_inches='tight')
        plt.close()
        print(f"📈 บันทึกกราฟไปที่: {graph_path}")



        # --- บันทึกโมเดล ---
        model_path = f'../models/{bank_code}/model_T+{day}.pkl'
        joblib.dump(final_model, model_path)
        print(f"✅ บันทึกโมเดลไปที่: {model_path}")

        # --- บันทึก Metrics ---
        loop_end_time = time.time()
        results_data = {
            "bank": bank_code,
            "forecast_day": day,
            "target_column": target_column,
            "best_params": best_params,
            "metrics": {
                "test_set": {
                    "r2": r2_test, "rmse": rmse_test, "mae": mae_test, "mape": mape_test
                }
            },
            "runtime_seconds": loop_end_time - loop_start_time
        }

        json_path = f'../models/{bank_code}/metrics_T+{day}.json'
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(results_data, f, indent=4)
        summary_list.append(results_data)

    # --- บันทึกผลรวมทุกวัน ---
    summary_path = f'../models/{bank_code}/summary.json'
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary_list, f, indent=4)

    overall_end_time = time.time()
    print(f"\n✅ สร้างโมเดล (FAST TEST MODE) สำหรับธนาคาร {bank_code} เสร็จสิ้นใน {overall_end_time - overall_start_time:.2f} วินาที")
    print(f"{'='*60}\n")


def main():
    start_time = time.time()
    print(f"เริ่มกระบวนการทั้งหมด (FAST TEST MODE): {datetime.now()}")
    os.makedirs('../models', exist_ok=True)
    
    for bank_code in ['KBANK', 'BBL', 'KTB']:
        train_models_for_bank(bank_code)
    
    end_time = time.time()
    print(f"\nสร้างโมเดลทั้งหมดเสร็จสิ้น: {datetime.now()}")
    print(f"เวลารวมทั้งหมด: {end_time - start_time:.2f} วินาที ({(end_time - start_time)/60:.2f} นาที)")


if __name__ == "__main__":
    main()
