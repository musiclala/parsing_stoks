"""
Модуль для управления корзиной покупок с использованием БД SQLite.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import json
from core.database import get_db_connection, init_database


class CartManager:
    """Менеджер корзины с хранением в БД SQLite"""
    
    def __init__(self):
        # Инициализируем БД при создании
        init_database()
        # Сохраненные результаты поиска для WebView (in-memory, т.к. временные)
        self._search_results: Dict[int, Dict[str, Any]] = {}
    
    def add_to_cart(self, user_id: int, offer: Dict[str, Any], quantity: int = 1) -> bool:
        """
        Добавляет товар в корзину.
        
        Args:
            user_id: ID пользователя
            offer: Данные о предложении
            quantity: Количество
        
        Returns:
            True если успешно добавлено
        """
        offer_id = self._generate_offer_id(offer)
        item_data = json.dumps(offer, ensure_ascii=False)
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # Проверяем, есть ли уже такой товар
            cursor.execute(
                'SELECT quantity FROM carts WHERE user_id = ? AND item_data = ?',
                (user_id, item_data)
            )
            existing = cursor.fetchone()
            
            if existing:
                # Увеличиваем количество
                new_quantity = existing['quantity'] + quantity
                cursor.execute(
                    'UPDATE carts SET quantity = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ? AND item_data = ?',
                    (new_quantity, user_id, item_data)
                )
            else:
                # Добавляем новый товар
                cursor.execute(
                    'INSERT INTO carts (user_id, item_data, quantity) VALUES (?, ?, ?)',
                    (user_id, item_data, quantity)
                )
        
        return True
    
    def update_quantity(self, user_id: int, offer_id: str, quantity: int) -> bool:
        """
        Обновляет количество товара в корзине.
        
        Args:
            user_id: ID пользователя
            offer_id: ID товара (используется для поиска по item_data)
            quantity: Новое количество
        
        Returns:
            True если успешно обновлено
        """
        if quantity <= 0:
            # Удаляем товар если количество 0
            return self.remove_from_cart(user_id, offer_id)
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # Находим товар по offer_id (ищем в JSON данных)
            cursor.execute('SELECT id, item_data FROM carts WHERE user_id = ?', (user_id,))
            items = cursor.fetchall()
            
            for item in items:
                offer = json.loads(item['item_data'])
                if self._generate_offer_id(offer) == offer_id:
                    cursor.execute(
                        'UPDATE carts SET quantity = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                        (quantity, item['id'])
                    )
                    return True
        
        return False
    
    def remove_from_cart(self, user_id: int, offer_id: str) -> bool:
        """
        Удаляет товар из корзины.
        
        Args:
            user_id: ID пользователя
            offer_id: ID товара
        
        Returns:
            True если успешно удалено
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # Находим товар по offer_id
            cursor.execute('SELECT id, item_data FROM carts WHERE user_id = ?', (user_id,))
            items = cursor.fetchall()
            
            for item in items:
                offer = json.loads(item['item_data'])
                if self._generate_offer_id(offer) == offer_id:
                    cursor.execute('DELETE FROM carts WHERE id = ?', (item['id'],))
                    return True
        
        return False
    
    def get_cart(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Получает корзину пользователя.
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Словарь с данными корзины или None
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT item_data, quantity, created_at FROM carts WHERE user_id = ?',
                (user_id,)
            )
            rows = cursor.fetchall()
            
            if not rows:
                return None
            
            items = []
            total_price = 0
            total_items = 0
            
            for row in rows:
                offer = json.loads(row['item_data'])
                quantity = row['quantity']
                item = {
                    **offer,
                    'quantity': quantity,
                    'added_at': row['created_at']
                }
                items.append(item)
                total_price += offer.get('price', 0) * quantity
                total_items += quantity
            
            return {
                'items': items,
                'total_price': total_price,
                'total_items': total_items,
                'created_at': rows[0]['created_at'] if rows else None
            }
    
    def clear_cart(self, user_id: int) -> bool:
        """
        Очищает корзину пользователя.
        
        Args:
            user_id: ID пользователя
        
        Returns:
            True если успешно очищено
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM carts WHERE user_id = ?', (user_id,))
            return cursor.rowcount > 0
    
    def save_search_results(self, user_id: int, results: Dict[str, Any]):
        """
        Сохраняет результаты поиска для WebView.
        
        Args:
            user_id: ID пользователя
            results: Результаты поиска
        """
        self._search_results[user_id] = results
    
    def get_search_results(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Получает сохраненные результаты поиска.
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Результаты поиска или None
        """
        return self._search_results.get(user_id)
    
    def _generate_offer_id(self, offer: Dict[str, Any]) -> str:
        """
        Генерирует уникальный ID для предложения.
        
        Args:
            offer: Данные о предложении
        
        Returns:
            Уникальный ID
        """
        # Используем комбинацию ключевых полей для уникальности
        supplier = offer.get('supplier', '')
        article = offer.get('article') or offer.get('code', '')
        brand = offer.get('brand', '')
        price = offer.get('price', 0)
        store_name = offer.get('store_name', '')
        offer_id = offer.get('offer_id') or offer.get('stock_id', '')
        
        return f"{supplier}_{article}_{brand}_{price}_{store_name}_{offer_id}"


# Глобальный экземпляр CartManager для использования во всем приложении
cart_manager = CartManager()
