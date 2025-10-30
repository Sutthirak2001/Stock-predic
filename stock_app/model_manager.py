import os
import pandas as pd
import numpy as np
import joblib
from datetime import datetime, timedelta
from flask import current_app
from stock_app.models import db, StockData, Prediction


class ModelManager:
    """
    คลาสสำหรับจัดการโมเดลและการพยากรณ์
    """

    @staticmethod
    def check_models_exist(bank_code):
        """
        ตรวจสอบว่ามีโมเดลสำหรับธนาคารนี้หรือไม่

        Args:
            bank_code (str): รหัสธนาคาร

        Returns:
            bool: True ถ้ามีโมเดลครบ 7 วัน, False ถ้าไม่มี
        """
        models_dir = os.path.join(current_app.root_path, f'../models/{bank_code}')
        if not os.path.exists(models_dir):
            return False

        for day in range(1, 8):
            model_path = os.path.join(models_dir, f'model_day{day}.pkl')
            if not os.path.exists(model_path):
                return False

        return True

    @staticmethod
    def get_latest_prediction_date(bank_code):
        """
        หาวันที่ล่าสุดที่มีการพยากรณ์

        Args:
            bank_code (str): รหัสธนาคาร

        Returns:
            datetime.date: วันที่ล่าสุดที่มีการพยากรณ์ หรือ None ถ้าไม่มี
        """
        latest_prediction = Prediction.query.filter_by(
            bank_code=bank_code
        ).order_by(Prediction.prediction_date.desc()).first()

        return latest_prediction.prediction_date if latest_prediction else None

    @staticmethod
    def prediction_is_up_to_date(bank_code):
        """
        ตรวจสอบว่าการพยากรณ์เป็นปัจจุบันหรือไม่ (ไม่เกิน 1 วัน)

        Args:
            bank_code (str): รหัสธนาคาร

        Returns:
            bool: True ถ้าเป็นปัจจุบัน, False ถ้าไม่ใช่
        """
        latest_date = ModelManager.get_latest_prediction_date(bank_code)
        if not latest_date:
            return False

        today = datetime.now().date()
        return (today - latest_date).days <= 1

    @staticmethod
    def update_prediction_results(bank_code):
        """
        อัปเดตผลการพยากรณ์โดยเปรียบเทียบกับราคาจริง

        Args:
            bank_code (str): รหัสธนาคาร
        """
        predictions = Prediction.query.filter(
            Prediction.bank_code == bank_code,
            Prediction.actual_price.is_(None),
            Prediction.target_date <= datetime.now().date()
        ).all()

        for prediction in predictions:
            actual_data = StockData.query.filter_by(
                bank_code=bank_code,
                date=prediction.target_date
            ).first()

            if actual_data:
                prediction.actual_price = actual_data.close_price
                if prediction.predicted_price and actual_data.close_price:
                    prediction.error_percentage = abs(
                        (prediction.predicted_price - actual_data.close_price) / actual_data.close_price
                    ) * 100
                db.session.add(prediction)

        db.session.commit()
