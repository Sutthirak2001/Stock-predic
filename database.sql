-- ===================================================================
-- Schema สำหรับฐานข้อมูลระบบพยากรณ์ราคาหุ้นธนาคารไทย
-- ===================================================================

-- สร้างฐานข้อมูล
CREATE DATABASE IF NOT EXISTS stock_prediction CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE stock_prediction;

-- ลบตารางเก่าถ้ามี (เรียงลำดับจากการอ้างอิง)
DROP TABLE IF EXISTS predictions;
DROP TABLE IF EXISTS stock_data;
DROP TABLE IF EXISTS banks;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS alembic_version; -- สำหรับ Flask-Migrate

-- ===================================================================
-- ตาราง users - เก็บข้อมูลผู้ใช้งานระบบ
-- ===================================================================
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user', -- 'user' หรือ 'admin'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_login TIMESTAMP NULL,
    is_active BOOLEAN DEFAULT TRUE,
    INDEX idx_username (username),
    INDEX idx_email (email),
    INDEX idx_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ตาราง banks - เก็บข้อมูลของธนาคาร
-- ===================================================================
CREATE TABLE banks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(10) NOT NULL UNIQUE,  -- KBANK, BBL, KTB
    name VARCHAR(100) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    description TEXT,
    logo_path VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_bank_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ตาราง stock_data - เก็บข้อมูลราคาหุ้นและตัวแปรที่เกี่ยวข้อง
-- ===================================================================
CREATE TABLE stock_data (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bank_id INT NOT NULL,
    date DATE NOT NULL,
    close_price DECIMAL(10, 2) NOT NULL,
    open_price DECIMAL(10, 2) NOT NULL,
    high_price DECIMAL(10, 2) NOT NULL,
    low_price DECIMAL(10, 2) NOT NULL,
    volume BIGINT NOT NULL,
    percent_change DECIMAL(6, 2),
    
    -- ข้อมูลเศรษฐกิจ
    gdp DECIMAL(10, 2),
    interest_rate DECIMAL(5, 2),
    
    -- ข้อมูลบัญชี
    total_assets DECIMAL(20, 2),
    total_equity DECIMAL(20, 2),
    total_liabilities DECIMAL(20, 2),
    net_profit DECIMAL(20, 2),
    eps DECIMAL(10, 2),
    pe_ratio DECIMAL(10, 2),
    pb_ratio DECIMAL(10, 2),
    market_cap DECIMAL(20, 2),
    book_value_per_share DECIMAL(10, 2),
    roe_percentage DECIMAL(6, 2),
    roa_percentage DECIMAL(6, 2),
    de_percentage DECIMAL(6, 2),
    
    -- ข้อมูลเพิ่มเติม
    quarter TINYINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_by INT, -- อ้างอิงไปยัง users.id
    
    FOREIGN KEY (bank_id) REFERENCES banks(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    UNIQUE KEY uix_bank_date (bank_id, date),
    INDEX idx_bank_date (bank_id, date),
    INDEX idx_date (date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ตาราง predictions - เก็บผลการพยากรณ์
-- ===================================================================
CREATE TABLE predictions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bank_id INT NOT NULL,
    prediction_date DATE NOT NULL,      -- วันที่ทำการพยากรณ์
    target_date DATE NOT NULL,          -- วันที่พยากรณ์ถึง
    days_ahead INT NOT NULL,            -- จำนวนวันล่วงหน้า (1-7)
    predicted_price DECIMAL(10, 2) NOT NULL, -- ราคาที่พยากรณ์
    actual_price DECIMAL(10, 2),        -- ราคาจริง (อัปเดตหลังจากถึงวันที่พยากรณ์)
    error_percentage DECIMAL(6, 2),     -- เปอร์เซนต์ความคลาดเคลื่อน
    model_version VARCHAR(50),          -- เวอร์ชันของโมเดลที่ใช้
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (bank_id) REFERENCES banks(id) ON DELETE CASCADE,
    UNIQUE KEY uix_prediction (bank_id, prediction_date, days_ahead),
    INDEX idx_bank_pred_date (bank_id, prediction_date),
    INDEX idx_bank_target_date (bank_id, target_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ตาราง model_metrics - เก็บข้อมูลประสิทธิภาพของโมเดล
-- ===================================================================
CREATE TABLE model_metrics (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bank_id INT NOT NULL,
    days_ahead INT NOT NULL,            -- จำนวนวันล่วงหน้า (1-7)
    model_name VARCHAR(50) NOT NULL,    -- ชื่อโมเดล เช่น "RandomForest"
    model_version VARCHAR(50) NOT NULL, -- เวอร์ชันของโมเดล
    train_rmse DECIMAL(10, 6),          -- Root Mean Squared Error บนชุดข้อมูลฝึกฝน
    test_rmse DECIMAL(10, 6),           -- Root Mean Squared Error บนชุดข้อมูลทดสอบ
    train_mae DECIMAL(10, 6),           -- Mean Absolute Error บนชุดข้อมูลฝึกฝน
    test_mae DECIMAL(10, 6),            -- Mean Absolute Error บนชุดข้อมูลทดสอบ
    train_r2 DECIMAL(6, 4),             -- R-squared บนชุดข้อมูลฝึกฝน
    test_r2 DECIMAL(6, 4),              -- R-squared บนชุดข้อมูลทดสอบ
    training_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (bank_id) REFERENCES banks(id) ON DELETE CASCADE,
    INDEX idx_bank_model (bank_id, model_name, days_ahead)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ตาราง system_logs - เก็บ log การทำงานของระบบ
-- ===================================================================
CREATE TABLE system_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    log_type VARCHAR(20) NOT NULL,      -- 'INFO', 'WARNING', 'ERROR'
    module VARCHAR(50) NOT NULL,        -- โมดูลที่เกิด log
    message TEXT NOT NULL,
    user_id INT,                        -- ผู้ใช้ที่เกี่ยวข้อง (ถ้ามี)
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_log_type (log_type),
    INDEX idx_module (module),
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ตาราง user_activities - เก็บประวัติการใช้งานของผู้ใช้
-- ===================================================================
CREATE TABLE user_activities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    activity_type VARCHAR(50) NOT NULL, -- 'LOGIN', 'LOGOUT', 'VIEW_PREDICTION', 'EDIT_DATA'
    description TEXT,
    ip_address VARCHAR(45),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_timestamp (user_id, timestamp),
    INDEX idx_activity_type (activity_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- ข้อมูลเริ่มต้น (Seed Data)
-- ===================================================================

-- เพิ่มข้อมูลธนาคาร
INSERT INTO banks (code, name, full_name, description, logo_path) VALUES
('KBANK', 'กสิกรไทย', 'ธนาคารกสิกรไทย จำกัด (มหาชน)', 'ธนาคารกสิกรไทยเป็นหนึ่งในธนาคารพาณิชย์ชั้นนำของไทย', '/static/images/kbank-logo.png'),
('BBL', 'กรุงเทพ', 'ธนาคารกรุงเทพ จำกัด (มหาชน)', 'ธนาคารกรุงเทพเป็นธนาคารพาณิชย์ที่ใหญ่ที่สุดในประเทศไทย', '/static/images/bbl-logo.png'),
('KTB', 'กรุงไทย', 'ธนาคารกรุงไทย จำกัด (มหาชน)', 'ธนาคารกรุงไทยเป็นธนาคารพาณิชย์ของรัฐที่ใหญ่ที่สุดในประเทศไทย', '/static/images/ktb-logo.png');

-- เพิ่มผู้ใช้ Admin เริ่มต้น (รหัสผ่าน: admin123)
-- หมายเหตุ: รหัสผ่านในระบบจริงจะถูกเข้ารหัสด้วย password_hash ของ Werkzeug
INSERT INTO users (username, email, password_hash, role) VALUES
('admin', 'admin@example.com', '$2b$12$pLBhWBhDSY.Vv4e8IrjJreI9cACJH9l5dO6VQUGq1hoE09s9fOx8y', 'admin');