"""
Модуль для расчета времени доставки на основе приоритета склада.
"""

from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional


# Расписание работы складов
WORK_SCHEDULE: Dict[int, Optional[Tuple[int, int]]] = {
    0: (10, 19),  # Понедельник
    1: (10, 19),  # Вторник
    2: (10, 19),  # Среда
    3: (10, 19),  # Четверг
    4: (10, 19),  # Пятница
    5: (11, 17),  # Суббота
    6: None       # Воскресенье
}


def get_next_working_day(start_date: datetime = None, days_ahead: int = 1) -> datetime:
    """
    Получает следующий рабочий день.
    
    Args:
        start_date: Начальная дата (по умолчанию текущая)
        days_ahead: Количество рабочих дней вперед
    
    Returns:
        Дата следующего рабочего дня
    """
    if start_date is None:
        start_date = datetime.now()
    
    date = start_date
    added = 0
    while added < days_ahead:
        date += timedelta(days=1)
        if WORK_SCHEDULE.get(date.weekday()) is not None:
            added += 1
    return date


def calculate_delivery_time(priority: int, base_time: datetime = None) -> datetime:
    """
    Рассчитывает время доставки на основе приоритета склада.
    
    Args:
        priority: Приоритет склада (0 - Архангельск, 1 - 1-й Верхний пер, 2 - другие)
        base_time: Базовое время для расчета (по умолчанию текущее)
    
    Returns:
        Дата и время доставки
    """
    if base_time is None:
        base_time = datetime.now()
    
    now = base_time
    weekday = now.weekday()
    hour = now.hour

    if priority == 0:
        # Архангельск (склад) - 3 часа
        schedule = WORK_SCHEDULE.get(weekday)
        if schedule is None:
            # Воскресенье — перенос на следующий рабочий день
            next_day = get_next_working_day(now)
            return next_day.replace(
                hour=WORK_SCHEDULE[next_day.weekday()][0] + 3,
                minute=0,
                second=0,
                microsecond=0
            )
        
        start_hour, end_hour = schedule
        eta_time = now + timedelta(hours=3)
        
        if eta_time.hour >= end_hour:
            next_day = get_next_working_day(now)
            return next_day.replace(
                hour=WORK_SCHEDULE[next_day.weekday()][0] + 3,
                minute=0,
                second=0,
                microsecond=0
            )
        elif eta_time.hour < start_hour:
            return now.replace(
                hour=start_hour + 3,
                minute=0,
                second=0,
                microsecond=0
            )
        return eta_time.replace(second=0, microsecond=0)

    elif priority == 1:
        # 1-й Верхний пер. - следующий день до 18:00
        if WORK_SCHEDULE.get(weekday) and hour < 18:
            delivery_day = get_next_working_day(now)
        else:
            delivery_day = get_next_working_day(now, days_ahead=2)
        return delivery_day.replace(hour=18, minute=0, second=0, microsecond=0)

    else:  # priority == 2
        # Другие склады - через 2+ дня
        delivery_day = get_next_working_day(now, days_ahead=2)
        return delivery_day.replace(hour=10, minute=0, second=0, microsecond=0)
