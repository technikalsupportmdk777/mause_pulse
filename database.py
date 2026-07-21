import sqlite3
import random
import string
from datetime import datetime
from typing import Optional, List, Dict

DATABASE_PATH = "maue_pulse.db"

def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    
    # Пользователи
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            balance INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0,
            devices INTEGER DEFAULT 1,
            days_left INTEGER DEFAULT 0,
            subscription TEXT DEFAULT 'Нет',
            ref_code TEXT UNIQUE,
            referrer_id INTEGER DEFAULT NULL,
            blocked BOOLEAN DEFAULT FALSE,
            vpn_config TEXT DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Платежи
    cur.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount INTEGER,
            type TEXT,
            description TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

class Database:
    @staticmethod
    def get_user(user_id: int) -> Optional[Dict]:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None
    
    @staticmethod
    def create_user(user_id: int, username: str = None, full_name: str = None, referrer_id: int = None):
        ref_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        conn = get_db()
        cur = conn.cursor()
        
        while True:
            cur.execute("SELECT 1 FROM users WHERE ref_code = ?", (ref_code,))
            if not cur.fetchone():
                break
            ref_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        cur.execute('''
            INSERT INTO users (user_id, username, full_name, ref_code, referrer_id)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, username, full_name, ref_code, referrer_id))
        
        conn.commit()
        conn.close()
        
        if referrer_id:
            referrer = Database.get_user(referrer_id)
            if referrer:
                Database.update_user(referrer_id, days_left=referrer['days_left'] + 1)
    
    @staticmethod
    def update_user(user_id: int, **kwargs):
        conn = get_db()
        cur = conn.cursor()
        kwargs['updated_at'] = datetime.now().isoformat()
        set_clause = ", ".join([f"{k} = ?" for k in kwargs.keys()])
        values = list(kwargs.values()) + [user_id]
        cur.execute(f"UPDATE users SET {set_clause} WHERE user_id = ?", values)
        conn.commit()
        conn.close()
    
    @staticmethod
    def add_balance(user_id: int, amount: int):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        conn.commit()
        conn.close()
        
        if amount != 0:
            conn = get_db()
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO transactions (user_id, amount, type, description, status)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, amount, 'balance', f"Изменение баланса на {amount}₽", 'completed'))
            conn.commit()
            conn.close()
    
    @staticmethod
    def add_transaction(user_id: int, amount: int, type: str, description: str, status: str = 'pending'):
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO transactions (user_id, amount, type, description, status)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, amount, type, description, status))
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_transactions(user_id: int, limit: int = 10) -> List[Dict]:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            SELECT * FROM transactions 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (user_id, limit))
        rows = cur.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    @staticmethod
    def get_referrals(user_id: int) -> List[Dict]:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            SELECT user_id, username, full_name, created_at 
            FROM users 
            WHERE referrer_id = ?
        ''', (user_id,))
        rows = cur.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    @staticmethod
    def block_user(user_id: int):
        Database.update_user(user_id, blocked=True)
    
    @staticmethod
    def unblock_user(user_id: int):
        Database.update_user(user_id, blocked=False)
    
    @staticmethod
    def save_vpn_config(user_id: int, config: str):
        Database.update_user(user_id, vpn_config=config)
    
    @staticmethod
    def get_all_users() -> List[Dict]:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users")
        rows = cur.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    @staticmethod
    def get_active_users() -> List[Dict]:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE days_left > 0 AND blocked = FALSE")
        rows = cur.fetchall()
        conn.close()
        return [dict(row) for row in rows]