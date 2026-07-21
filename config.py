import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Telegram
    BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
    ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "123456789").split(",")))
    
    # Platega.io
    MERCHANT_ID = os.getenv("MERCHANT_ID", "your_merchant_id")
    SECRET_KEY = os.getenv("SECRET_KEY", "your_secret_key")
    PLATEGA_WEBHOOK_URL = os.getenv("PLATEGA_WEBHOOK_URL", "https://your-domain.com/webhook")
    
    # VPS (где стоит WireGuard/AmneziaWG)
    VPS_HOST = os.getenv("VPS_HOST", "185.157.163.3")
    VPS_USER = os.getenv("VPS_USER", "root")
    VPS_PASSWORD = os.getenv("VPS_PASSWORD", "your_vps_password")
    VPS_SSH_PORT = int(os.getenv("VPS_SSH_PORT", 22))
    
    # База данных
    DATABASE_PATH = os.getenv("DATABASE_PATH", "maue_pulse.db")
    
    # Тарифы
    TARIFFS = {
        1: {"name": "Сутки", "price": 6, "days": 1},
        2: {"name": "Месяц", "price": 87, "days": 30, "bonus_days": 2},
        3: {"name": "3 месяца", "price": 220, "days": 90},
        4: {"name": "6 месяцев", "price": 480, "days": 180},
        5: {"name": "Год", "price": 996, "days": 365},
    }
    
    # Реферальная система
    REFERRAL_BONUS_DAYS = 1
    REFERRAL_PERCENT = 42  # %
    MIN_WITHDRAW = 2500