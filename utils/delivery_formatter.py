"""
Модуль для форматирования дат доставки в удобочитаемый вид.
"""

from datetime import datetime, date, timedelta


def format_delivery_date(delivery_date_str: str) -> str:
    """
    Форматирует дату доставки в удобочитаемый вид.
    
    Args:
        delivery_date_str: Строка с датой доставки (ISO format или datetime string)
    
    Returns:
        Отформатированная строка:
        - Если сегодня: "сегодня в HH:MM" или "сегодня через X часов"
        - Если не сегодня: "DD.MM.YYYY"
    """
    try:
        # Парсим дату
        if isinstance(delivery_date_str, datetime):
            delivery_date = delivery_date_str
        elif isinstance(delivery_date_str, str):
            # Пробуем разные форматы
            try:
                delivery_date = datetime.fromisoformat(delivery_date_str.replace('Z', '+00:00'))
            except:
                try:
                    delivery_date = datetime.strptime(delivery_date_str, '%Y-%m-%d %H:%M:%S')
                except:
                    return delivery_date_str  # Если не удалось распарсить, возвращаем как есть
        else:
            return str(delivery_date_str)
        
        now = datetime.now()
        today = now.date()
        delivery_day = delivery_date.date()
        
        # Если доставка сегодня
        if delivery_day == today:
            delivery_time = delivery_date.time()
            now_time = now.time()
            
            # Вычисляем разницу во времени
            delivery_datetime = datetime.combine(today, delivery_time)
            now_datetime = datetime.combine(today, now_time)
            
            if delivery_datetime < now_datetime:
                # Если время уже прошло, показываем просто время
                return f"сегодня в {delivery_time.strftime('%H:%M')}"
            
            time_diff = delivery_datetime - now_datetime
            hours = time_diff.total_seconds() / 3600
            
            if hours < 1:
                minutes = int(time_diff.total_seconds() / 60)
                return f"сегодня через {minutes} мин"
            elif hours < 2:
                return f"сегодня через {int(hours)} час"
            else:
                return f"сегодня в {delivery_time.strftime('%H:%M')}"
        
        # Если доставка не сегодня - показываем дату
        return delivery_day.strftime('%d.%m.%Y')
    
    except Exception as e:
        # В случае ошибки возвращаем исходную строку
        return str(delivery_date_str)
