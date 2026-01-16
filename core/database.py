"""
Модуль для работы с базой данных SQLite.
"""

import sqlite3
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from contextlib import contextmanager
import os

# Путь к базе данных в папке data
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'data', 'orders.db')


@contextmanager
def get_db_connection():
    """Контекстный менеджер для работы с БД"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database():
    """Инициализация базы данных - создание таблиц"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Таблица корзин
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS carts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                item_data TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, item_data)
            )
        ''')
        
        # Таблица заказов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                order_number TEXT UNIQUE NOT NULL,
                items TEXT NOT NULL,
                total_price REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                delivery_date TEXT,
                delivery_address TEXT,
                payment_info TEXT,
                cancelled_at TIMESTAMP,
                cancelled_by TEXT,
                cancelled_reason TEXT,
                manager_message_sent INTEGER DEFAULT 0,
                manager_message_id INTEGER
            )
        ''')
        
        # Добавляем новые поля к существующей таблице (миграция)
        try:
            cursor.execute('ALTER TABLE orders ADD COLUMN manager_message_sent INTEGER DEFAULT 0')
        except sqlite3.OperationalError:
            pass  # Поле уже существует
        
        try:
            cursor.execute('ALTER TABLE orders ADD COLUMN manager_message_id INTEGER')
        except sqlite3.OperationalError:
            pass  # Поле уже существует
        
        # Индексы для быстрого поиска
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_carts_user_id ON carts(user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_orders_order_number ON orders(order_number)')
        
        conn.commit()


def generate_order_number() -> str:
    """Генерирует уникальный номер заказа"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    import random
    random_part = random.randint(1000, 9999)
    return f"ORD-{timestamp}-{random_part}"
