from stock_app import create_app
# ในไฟล์ app.py
from stock_app import create_app
import os


def check_model_structure():
    """
    ตรวจสอบโครงสร้างโฟลเดอร์สำหรับโมเดล
    """
    base_dirs = ['models', 'models/KBANK', 'models/BBL', 'models/KTB']
    for dir_path in base_dirs:
        if not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)
            print(f"สร้างโฟลเดอร์ {dir_path}")


# เรียกใช้ฟังก์ชันก่อนสร้าง app
check_model_structure()


app = create_app()


if __name__ == '__main__':
    app.run(debug=True)
app = create_app()


