#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import time
import logging
from datetime import datetime
from typing import Dict, List

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import TimeSeriesSplit, RandomizedSearchCV
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
import joblib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# -----------------------------
# Global config
# -----------------------------
RANDOM_SEED = int(os.getenv("SEED", "42"))
DEFAULT_BANKS = os.getenv("BANKS", "KBANK,BBL,KTB").split(",")
DATA_DIR = os.getenv("DATA_DIR", "../data")
MODELS_DIR = os.getenv("MODELS_DIR", "../models")
N_FOLDS = int(os.getenv("CV_FOLDS", "5"))
N_ITER = int(os.getenv("SEARCH_ITER", "20"))  # randomized search iterations
N_JOBS = int(os.getenv("N_JOBS", "-1"))

os.makedirs(MODELS_DIR, exist_ok=True)

# -----------------------------
# Logging
# -----------------------------
logging.basicConfig(
    filename=os.path.join(MODELS_DIR, "training_log.txt"),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(logging.Formatter("%(message)s"))
logging.getLogger("").addHandler(console)


def _load_bank_frame(bank_code: str) -> pd.DataFrame:
    for ext in ("xlsx", "csv"):
        fp = os.path.join(DATA_DIR, f"{bank_code}_data.{ext}")
        if os.path.exists(fp):
            df = pd.read_excel(fp) if ext == "xlsx" else pd.read_csv(fp)
            break
    else:
        raise FileNotFoundError(f"ไม่พบไฟล์ข้อมูลของ {bank_code} ใต้ {DATA_DIR} (*.xlsx หรือ *.csv)")

    df.columns = [str(c).strip() for c in df.columns]
    if "Date" not in df.columns:
        raise ValueError("จำเป็นต้องมีคอลัมน์ Date")

    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)
    return df


def _get_feature_columns(df: pd.DataFrame) -> List[str]:
    return [c for c in df.columns if c != "Date" and not str(c).startswith("closePrice_+")]


def _train_single_target(bank_code: str, day: int, df: pd.DataFrame, feature_columns: List[str]) -> Dict:
    np.random.seed(RANDOM_SEED)

    target_col = f"closePrice_+{day}"
    if target_col not in df.columns:
        logging.warning(f"[{bank_code}] ข้าม T+{day}: ไม่พบคอลัมน์ {target_col}")
        return {}

    tmp = df[["Date", target_col] + feature_columns].dropna(subset=[target_col]).copy()
    if tmp.empty or len(tmp) < (N_FOLDS + 5):
        logging.warning(f"[{bank_code}] ข้าม T+{day}: ข้อมูลไม่พอ (rows={len(tmp)})")
        return {}

    X = tmp[feature_columns].fillna(0.0).values
    y = tmp[target_col].values

    tscv = TimeSeriesSplit(n_splits=N_FOLDS)

    base = RandomForestRegressor(random_state=RANDOM_SEED, n_jobs=N_JOBS)

    param_dist = {
        "n_estimators": np.unique(np.linspace(100, 600, 10, dtype=int)),
        "max_depth": [None, 8, 12, 16, 20, 24],
        "min_samples_split": [2, 5, 10],
        "min_samples_leaf": [1, 2, 4],
        "max_features": ["sqrt", "log2", None],
        "bootstrap": [True, False],
    }

    search = RandomizedSearchCV(
        estimator=base,
        param_distributions=param_dist,
        n_iter=N_ITER,
        cv=tscv,
        scoring="neg_mean_squared_error",
        random_state=RANDOM_SEED,
        n_jobs=N_JOBS,
        verbose=0,
    )

    start = time.time()
    search.fit(X, y)
    elapsed = time.time() - start

    best_model: RandomForestRegressor = search.best_estimator_
    best_params = search.best_params_

    last_split = list(tscv.split(X, y))[-1]
    tr_idx, te_idx = last_split
    X_tr, X_te, y_tr, y_te = X[tr_idx], X[te_idx], y[tr_idx], y[te_idx]

    best_model.fit(X_tr, y_tr)
    y_pred = best_model.predict(X_te)

    r2 = float(r2_score(y_te, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_te, y_pred)))
    mae = float(mean_absolute_error(y_te, y_pred))
    mape = float(np.mean(np.abs((y_te - y_pred) / np.where(y_te == 0, 1, y_te))) * 100.0)

    out_dir = os.path.join(MODELS_DIR, bank_code)
    os.makedirs(out_dir, exist_ok=True)

    model_path = os.path.join(out_dir, f"model_T+{day}.pkl")
    joblib.dump(best_model, model_path)

    with open(os.path.join(out_dir, "feature_columns.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(feature_columns))

    plt.figure(figsize=(10, 5))
    plt.plot(range(len(y_te)), y_te, marker="o", label="Actual")
    plt.plot(range(len(y_te)), y_pred, marker="x", linestyle="--", label="Predicted")
    plt.title(f"{bank_code} T+{day} - Actual vs Predicted (Last CV Split)")
    plt.xlabel("Time (index within last split)")
    plt.ylabel("Closing Price")
    plt.grid(True, alpha=0.3)
    plt.legend()
    fig_path = os.path.join(out_dir, f"performance_T+{day}.png")
    plt.tight_layout()
    plt.savefig(fig_path, dpi=120)
    plt.close()

    meta = {
        "bank": bank_code,
        "target": target_col,
        "horizon_days": day,
        "best_params": best_params,
        "cv_folds": N_FOLDS,
        "random_seed": RANDOM_SEED,
        "train_rows": int(len(X_tr)),
        "test_rows": int(len(X_te)),
        "metrics": {"r2": r2, "rmse": rmse, "mae": mae, "mape": mape},
        "runtime_seconds": elapsed,
        "trained_at": datetime.utcnow().isoformat() + "Z",
        "feature_columns": feature_columns,
        "model_path": model_path,
        "plot_path": fig_path,
        "model_version": "rf-v2",
    }

    with open(os.path.join(out_dir, f"metrics_T+{day}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    logging.info(f"[{bank_code}] T+{day} ▶ r2={r2:.3f} rmse={rmse:.3f} mae={mae:.3f} mape={mape:.2f}% | {best_params}")
    return meta


def train_bank(bank_code: str) -> List[Dict]:
    logging.info("=" * 80)
    logging.info(f"เริ่มฝึกโมเดลสำหรับ {bank_code}")
    df = _load_bank_frame(bank_code)
    features = _get_feature_columns(df)

    summaries: List[Dict] = []
    t0 = time.time()
    for d in range(1, 8):
        res = _train_single_target(bank_code, d, df, features)
        if res:
            summaries.append(res)

    out_dir = os.path.join(MODELS_DIR, bank_code)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summaries, f, ensure_ascii=False, indent=2)

    logging.info(f"เสร็จสิ้น {bank_code} ใช้เวลา {time.time() - t0:.2f} วินาที")
    return summaries


def main():
    np.random.seed(RANDOM_SEED)
    start = time.time()
    logging.info(f"เริ่มกระบวนการทั้งหมด: {datetime.now()}")
    for bank in [b.strip() for b in DEFAULT_BANKS if b.strip()]:
        try:
            train_bank(bank)
        except Exception as e:
            logging.exception(f"ล้มเหลวสำหรับ {bank}: {e}")

    logging.info(f"เสร็จสิ้นทั้งหมด ใช้เวลา {time.time() - start:.2f} วินาที")


if __name__ == "__main__":
    main()
