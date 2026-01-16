"""
Модуль для управления заказами.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import json
from core.database import get_db_connection, generate_order_number


class OrderManager:
    """Менеджер заказов"""
    
    def create_order(self, user_id: int, items: List[Dict[str, Any]], total_price: float) -> Optional[Dict[str, Any]]:
        """
        Создает новый заказ.
        
        Args:
            user_id: ID пользователя
            items: Список товаров
            total_price: Общая стоимость
        
        Returns:
            Данные заказа или None
        """
        order_number = generate_order_number()
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO orders (user_id, order_number, items, total_price, status)
                VALUES (?, ?, ?, ?, 'pending')
            ''', (user_id, order_number, json.dumps(items, ensure_ascii=False), total_price))
            
            # Получаем созданный заказ
            cursor.execute('SELECT * FROM orders WHERE order_number = ?', (order_number,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_dict(row)
        
        return None
    
    def get_order(self, order_number: str) -> Optional[Dict[str, Any]]:
        """Получает заказ по номеру"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM orders WHERE order_number = ?', (order_number,))
            row = cursor.fetchone()
            if row:
                return self._row_to_dict(row)
        return None
    
    def get_user_orders(self, user_id: int, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Получает заказы пользователя"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            if status:
                cursor.execute(
                    'SELECT * FROM orders WHERE user_id = ? AND status = ? ORDER BY created_at DESC',
                    (user_id, status)
                )
            else:
                cursor.execute(
                    'SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC',
                    (user_id,)
                )
            
            rows = cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    def update_order_status(
        self,
        order_number: str,
        status: str,
        cancelled_by: Optional[str] = None,
        cancelled_reason: Optional[str] = None
    ) -> bool:
        """Обновляет статус заказа"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            update_fields = ['status = ?', 'updated_at = CURRENT_TIMESTAMP']
            params = [status]
            
            if status == 'cancelled':
                update_fields.append('cancelled_at = CURRENT_TIMESTAMP')
                if cancelled_by:
                    update_fields.append('cancelled_by = ?')
                    params.append(cancelled_by)
                if cancelled_reason:
                    update_fields.append('cancelled_reason = ?')
                    params.append(cancelled_reason)
            elif status == 'paid':
                # Можно добавить payment_info
                pass
            elif status == 'delivered':
                # Можно добавить delivery_date
                pass
            
            params.append(order_number)
            cursor.execute(
                f'UPDATE orders SET {", ".join(update_fields)} WHERE order_number = ?',
                params
            )
            
            return cursor.rowcount > 0
    
    def set_payment_info(self, order_number: str, payment_info: str) -> bool:
        """Устанавливает информацию об оплате"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'UPDATE orders SET payment_info = ?, updated_at = CURRENT_TIMESTAMP WHERE order_number = ?',
                (payment_info, order_number)
            )
            return cursor.rowcount > 0
    
    def set_delivery_info(self, order_number: str, delivery_date: str, delivery_address: str) -> bool:
        """Устанавливает информацию о доставке"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'UPDATE orders SET delivery_date = ?, delivery_address = ?, updated_at = CURRENT_TIMESTAMP WHERE order_number = ?',
                (delivery_date, delivery_address, order_number)
            )
            return cursor.rowcount > 0
    
    def get_pending_orders(self, not_sent_to_manager: bool = True) -> List[Dict[str, Any]]:
        """Получает все заказы со статусом pending"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            if not_sent_to_manager:
                # Получаем только те заказы, которые еще не отправлены менеджерам
                cursor.execute(
                    'SELECT * FROM orders WHERE status = ? AND (manager_message_sent = 0 OR manager_message_sent IS NULL) ORDER BY created_at DESC',
                    ('pending',)
                )
            else:
                cursor.execute('SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC', ('pending',))
            rows = cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    def mark_order_sent_to_manager(self, order_number: str, message_id: Optional[int] = None) -> bool:
        """Отмечает, что заказ был отправлен менеджерам"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            if message_id:
                cursor.execute(
                    'UPDATE orders SET manager_message_sent = 1, manager_message_id = ?, updated_at = CURRENT_TIMESTAMP WHERE order_number = ?',
                    (message_id, order_number)
                )
            else:
                cursor.execute(
                    'UPDATE orders SET manager_message_sent = 1, updated_at = CURRENT_TIMESTAMP WHERE order_number = ?',
                    (order_number,)
                )
            return cursor.rowcount > 0
    
    def _row_to_dict(self, row) -> Dict[str, Any]:
        """Преобразует строку БД в словарь"""
        order = dict(row)
        order['items'] = json.loads(order['items'])
        return order


# Глобальный экземпляр OrderManager
order_manager = OrderManager()
