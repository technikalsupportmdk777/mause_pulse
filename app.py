import asyncio
import logging
import base64
import sqlite3
import random
import string
from datetime import datetime
from typing import Optional, List, Dict

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile

# ===== КОНФИГ С ТВОИМИ ДАННЫМИ =====
BOT_TOKEN = "8686984202:AAHP5nFli6F3LVTx_TpoSmBYqUZRzwGtd9c"
ADMIN_IDS = [8199994198]

# ===== ТАРИФЫ =====
TARIFFS = {
    1: {"name": "Сутки", "price": 6, "days": 1},
    2: {"name": "Месяц", "price": 87, "days": 30, "bonus_days": 2},
    3: {"name": "3 месяца", "price": 220, "days": 90},
    4: {"name": "6 месяцев", "price": 480, "days": 180},
    5: {"name": "Год", "price": 996, "days": 365},
}

REFERRAL_PERCENT = 42
MIN_WITHDRAW = 2500

# ===== БАЗА ДАННЫХ =====
DATABASE_PATH = "maue_pulse.db"

def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    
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

# ===== БОТ =====
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ===== КЛАВИАТУРЫ =====
def main_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главная", callback_data="home")],
            [InlineKeyboardButton(text="💎 Тарифы", callback_data="tariffs")],
            [InlineKeyboardButton(text="🤝 Рефералы", callback_data="referral")],
            [InlineKeyboardButton(text="👤 Профиль", callback_data="profile")],
            [InlineKeyboardButton(text="🛟 Поддержка", callback_data="support")],
            [InlineKeyboardButton(text="📜 Документы", callback_data="legal")],
        ]
    )

def tariffs_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="6₽ — Сутки", callback_data="buy_1")],
            [InlineKeyboardButton(text="87₽ — Месяц +2 дня 🔥", callback_data="buy_2")],
            [InlineKeyboardButton(text="220₽ — 3 месяца", callback_data="buy_3")],
            [InlineKeyboardButton(text="480₽ — 6 месяцев", callback_data="buy_4")],
            [InlineKeyboardButton(text="996₽ — Год", callback_data="buy_5")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="home")],
        ]
    )

def confirm_keyboard(plan_id: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Оплатить", callback_data=f"confirm_{plan_id}")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="tariffs")],
        ]
    )

def profile_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Транзакции", callback_data="transactions")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="home")],
        ]
    )

def referral_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📋 Моя ссылка", callback_data="copy_ref")],
            [InlineKeyboardButton(text="💸 Вывести средства", callback_data="withdraw")],
            [InlineKeyboardButton(text="📊 Мои рефералы", callback_data="referrals_list")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="home")],
        ]
    )

# ===== ОБРАБОТЧИКИ =====
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username
    full_name = message.from_user.full_name
    
    referrer_id = None
    if message.text and len(message.text.split()) > 1:
        ref_code = message.text.split()[1]
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users WHERE ref_code = ?", (ref_code,))
        row = cur.fetchone()
        conn.close()
        if row:
            referrer_id = row[0]
    
    user = Database.get_user(user_id)
    if not user:
        Database.create_user(user_id, username, full_name, referrer_id)
        await message.answer(
            f"🚀 Добро пожаловать в <b>MAUE Pulse</b>!\n\n"
            f"Анонимный VPN с обходом блокировок.\n"
            f"🔥 2 дня бесплатно при активации любого тарифа!\n\n"
            f"Выберите действие:",
            reply_markup=main_keyboard(),
            parse_mode="HTML"
        )
    else:
        if user['days_left'] == 0:
            Database.update_user(user_id, subscription="Нет", devices=1)
        
        await message.answer(
            f"👋 С возвращением, {full_name}!\n"
            f"💰 Баланс: {user['balance']} ₽\n"
            f"📅 Дней осталось: {user['days_left']}\n\n"
            f"Выберите действие:",
            reply_markup=main_keyboard()
        )

@dp.callback_query(F.data == "home")
async def home_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    await callback.message.edit_text(
        f"🏠 <b>Главная</b>\n\n"
        f"👤 {user['full_name']}\n"
        f"💰 Баланс: {user['balance']} ₽\n"
        f"📅 Дней: {user['days_left']}\n"
        f"📱 Устройств: {user['devices']}/2\n"
        f"🔒 Статус: {'🔴 Заблокирован' if user['blocked'] else '🟢 Активен'}\n\n"
        f"Выберите раздел:",
        parse_mode="HTML",
        reply_markup=main_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data == "tariffs")
async def tariffs_callback(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "💎 <b>Выберите тариф</b>\n\n"
        "• 6₽ — Сутки\n"
        "• 87₽ — Месяц <b>🔥 +2 дня бесплатно</b>\n"
        "• 220₽ — 3 месяца\n"
        "• 480₽ — 6 месяцев\n"
        "• 996₽ — Год\n\n"
        "⚠️ <i>Максимум 2 устройства на аккаунт</i>",
        parse_mode="HTML",
        reply_markup=tariffs_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("buy_"))
async def buy_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    if user['blocked']:
        await callback.answer("❌ Аккаунт заблокирован", show_alert=True)
        return
    
    if user['devices'] >= 2 and user['days_left'] > 0:
        await callback.answer("⚠️ Максимум 2 устройства", show_alert=True)
        return
    
    plan_id = int(callback.data.split('_')[1])
    plan = TARIFFS[plan_id]
    
    await callback.message.edit_text(
        f"📝 <b>Подтверждение покупки</b>\n\n"
        f"Тариф: {plan['name']}\n"
        f"Стоимость: {plan['price']} ₽\n"
        f"Дней: {plan['days']}\n"
        f"{'🔥 +2 дня бесплатно!' if plan.get('bonus_days') else ''}\n\n"
        f"💰 Ваш баланс: {user['balance']} ₽\n"
        f"💳 После оплаты: {user['balance'] - plan['price']} ₽\n\n"
        f"Нажимая «Оплатить», вы соглашаетесь с <a href='https://telegra.ph/Politika-konfidencialnosti-06-21-31'>Политикой конфиденциальности</a> и <a href='https://telegra.ph/Polzovatelskoe-soglashenie-04-01-19'>Пользовательским соглашением</a>",
        parse_mode="HTML",
        reply_markup=confirm_keyboard(plan_id),
        disable_web_page_preview=True
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("confirm_"))
async def confirm_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    plan_id = int(callback.data.split('_')[1])
    plan = TARIFFS[plan_id]
    
    if user['balance'] < plan['price']:
        await callback.message.edit_text(
            f"💳 <b>Недостаточно средств!</b>\n\n"
            f"Вам не хватает {plan['price'] - user['balance']} ₽\n\n"
            f"Пополните баланс через администратора.\n"
            f"Свяжитесь с поддержкой: @MAUEPulseSupport",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="❌ Отмена", callback_data="tariffs")]
                ]
            )
        )
        await callback.answer()
        return
    
    Database.add_balance(user['user_id'], -plan['price'])
    
    days_to_add = plan['days']
    if plan.get('bonus_days'):
        days_to_add += plan['bonus_days']
    
    new_days = user['days_left'] + days_to_add
    Database.update_user(
        user['user_id'],
        days_left=new_days,
        subscription=plan['name'],
        devices=min(user['devices'] + 1, 2)
    )
    
    Database.add_transaction(
        user['user_id'],
        -plan['price'],
        'payment',
        f"Оплата {plan['name']}",
        'completed'
    )
    
    if user['referrer_id']:
        referrer = Database.get_user(user['referrer_id'])
        if referrer and not referrer['blocked']:
            bonus = int(plan['price'] * REFERRAL_PERCENT / 100)
            Database.add_balance(user['referrer_id'], bonus)
            Database.add_transaction(
                user['referrer_id'],
                bonus,
                'referral_bonus',
                f"42% от оплаты реферала ({plan['price']}₽)",
                'completed'
            )
    
    await callback.message.edit_text(
        f"✅ <b>Оплата прошла успешно!</b>\n\n"
        f"Тариф: {plan['name']}\n"
        f"Дней добавлено: {days_to_add}\n"
        f"Всего дней: {new_days}\n"
        f"Остаток на балансе: {user['balance'] - plan['price']} ₽\n\n"
        f"🔒 <b>Ваш VPN-ключ будет выдан после настройки сервера!</b>\n"
        f"Скоро мы добавим автоматическую выдачу ключей.",
        parse_mode="HTML",
        reply_markup=main_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data == "profile")
async def profile_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    await callback.message.edit_text(
        f"👤 <b>Профиль</b>\n\n"
        f"Имя: {user['full_name']}\n"
        f"ID: {user['user_id']}\n"
        f"💰 Баланс: {user['balance']} ₽\n"
        f"📅 Дней: {user['days_left']}\n"
        f"📱 Устройств: {user['devices']}/2\n"
        f"💎 Подписка: {user['subscription']}\n"
        f"🤝 Рефералов: {user['referrals']}\n"
        f"🔒 Статус: {'🔴 Заблокирован' if user['blocked'] else '🟢 Активен'}\n\n"
        f"🔗 Реферальный код: <code>{user['ref_code']}</code>",
        parse_mode="HTML",
        reply_markup=profile_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data == "referral")
async def referral_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    await callback.message.edit_text(
        f"🤝 <b>Реферальная программа</b>\n\n"
        f"Пригласи друга → <b>+1 день</b> бесплатно\n"
        f"Получай <b>42%</b> с каждой оплаты реферала навсегда!\n\n"
        f"📊 Ваша статистика:\n"
        f"Приглашено: {user['referrals']}\n"
        f"Заработано: {user['balance']} ₽\n\n"
        f"🔗 Ваша ссылка:\n"
        f"<code>https://t.me/MAUEPulseBot?start={user['ref_code']}</code>",
        parse_mode="HTML",
        reply_markup=referral_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data == "copy_ref")
async def copy_ref_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    ref_link = f"https://t.me/MAUEPulseBot?start={user['ref_code']}"
    await callback.message.answer(
        f"🔗 <b>Ваша реферальная ссылка:</b>\n\n"
        f"<code>{ref_link}</code>",
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "withdraw")
async def withdraw_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    if user['balance'] < MIN_WITHDRAW:
        await callback.answer(
            f"❌ Минимальная сумма вывода: {MIN_WITHDRAW} ₽",
            show_alert=True
        )
        return
    
    Database.add_transaction(
        user['user_id'],
        -user['balance'],
        'withdraw',
        f"Вывод средств {user['balance']} ₽",
        'pending'
    )
    
    await callback.message.answer(
        f"💸 <b>Заявка на вывод отправлена!</b>\n\n"
        f"Сумма: {user['balance']} ₽\n"
        f"Статус: Обрабатывается\n\n"
        f"⏳ Обычно вывод занимает до 24 часов.",
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "transactions")
async def transactions_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    transactions = Database.get_transactions(user['user_id'])
    if not transactions:
        await callback.message.answer("📭 История транзакций пуста")
        await callback.answer()
        return
    
    text = "📊 <b>Последние транзакции:</b>\n\n"
    for tx in transactions[:10]:
        sign = "+" if tx['amount'] > 0 else ""
        emoji = "📈" if tx['amount'] > 0 else "📉"
        text += f"{emoji} {tx['description']}: {sign}{tx['amount']}₽ ({tx['created_at'][:16]})\n"
    
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data == "support")
async def support_callback(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "🛟 <b>Служба поддержки</b>\n\n"
        "По всем вопросам пишите:\n"
        "📱 <b>@MAUEPulseSupport</b>\n\n"
        "Вопросы по:\n"
        "• Оплате и тарифам\n"
        "• Разблокировке аккаунта\n"
        "• Техническим проблемам\n"
        "• Выводу средств\n\n"
        "⏰ Ответ в течение 15 минут!",
        parse_mode="HTML",
        reply_markup=main_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data == "legal")
async def legal_callback(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "📜 <b>Документы MAUE Pulse</b>\n\n"
        "Пожалуйста, ознакомьтесь с основными документами сервиса:\n\n"
        "🔹 <a href='https://telegra.ph/Politika-konfidencialnosti-06-21-31'>Политика конфиденциальности</a>\n"
        "🔹 <a href='https://telegra.ph/Polzovatelskoe-soglashenie-04-01-19'>Пользовательское соглашение</a>\n\n"
        "Используя сервис, вы автоматически соглашаетесь с условиями этих документов.",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
        disable_web_page_preview=True
    )
    await callback.answer()

@dp.callback_query(F.data == "referrals_list")
async def referrals_list_callback(callback: types.CallbackQuery):
    user = Database.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка")
        return
    
    referrals = Database.get_referrals(user['user_id'])
    if not referrals:
        await callback.answer("📭 У вас пока нет рефералов", show_alert=True)
        return
    
    text = "📊 <b>Ваши рефералы:</b>\n\n"
    for i, ref in enumerate(referrals[:10], 1):
        name = ref['full_name'] or ref['username'] or f"User_{ref['user_id']}"
        text += f"{i}. {name} (с {ref['created_at'][:10]})\n"
    
    if len(referrals) > 10:
        text += f"\n... и ещё {len(referrals) - 10} рефералов"
    
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

# ===== АДМИН-КОМАНДЫ =====
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Доступ запрещён")
        return
    
    users = Database.get_all_users()
    active = Database.get_active_users()
    total_balance = sum(u['balance'] for u in users)
    
    await message.answer(
        f"🛡️ <b>Админ-панель</b>\n\n"
        f"👥 Всего пользователей: {len(users)}\n"
        f"🟢 Активных: {len(active)}\n"
        f"💰 Общий баланс: {total_balance} ₽\n\n"
        f"/stats — детальная статистика\n"
        f"/block USER_ID — заблокировать\n"
        f"/unblock USER_ID — разблокировать\n"
        f"/broadcast — рассылка",
        parse_mode="HTML"
    )

@dp.message(Command("stats"))
async def stats_command(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    users = Database.get_all_users()
    active = Database.get_active_users()
    blocked = [u for u in users if u['blocked']]
    
    await message.answer(
        f"📊 <b>Статистика MAUE Pulse</b>\n\n"
        f"👥 Всего: {len(users)}\n"
        f"🟢 Активных: {len(active)}\n"
        f"🔴 Заблокированных: {len(blocked)}\n"
        f"💰 Общий баланс: {sum(u['balance'] for u in users)} ₽\n"
        f"🤝 Всего рефералов: {sum(u['referrals'] for u in users)}",
        parse_mode="HTML"
    )

@dp.message(Command("block"))
async def block_command(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    try:
        user_id = int(message.text.split()[1])
        Database.block_user(user_id)
        await message.answer(f"✅ Пользователь {user_id} заблокирован")
    except:
        await message.answer("❌ Использование: /block USER_ID")

@dp.message(Command("unblock"))
async def unblock_command(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    try:
        user_id = int(message.text.split()[1])
        Database.unblock_user(user_id)
        await message.answer(f"✅ Пользователь {user_id} разблокирован")
    except:
        await message.answer("❌ Использование: /unblock USER_ID")

@dp.message(Command("broadcast"))
async def broadcast_command(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    
    text = message.text.replace("/broadcast", "").strip()
    if not text:
        await message.answer("❌ Введите текст рассылки после /broadcast")
        return
    
    users = Database.get_all_users()
    sent = 0
    for user in users:
        try:
            await bot.send_message(user['user_id'], text)
            sent += 1
            await asyncio.sleep(0.1)
        except:
            pass
    
    await message.answer(f"✅ Рассылка отправлена {sent} пользователям")

# ===== ЗАПУСК =====
async def main():
    init_db()
    logger.info("🚀 MAUE Pulse бот запущен!")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())