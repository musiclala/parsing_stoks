"""Расчет срока доставки по приоритету склада."""

from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional


# Часы работы: ключ — день недели, значение — (час открытия, час закрытия).
WORK_SCHEDULE: Dict[int, Optional[Tuple[int, int]]] = {
    0: (10, 19),
    1: (10, 19),
    2: (10, 19),
    3: (10, 19),
    4: (10, 19),
    5: (11, 17),
    6: None,
}


def get_next_working_day(start_date: datetime = None, days_ahead: int = 1) -> datetime:
    """Возвращает дату через указанное число рабочих дней."""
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
    Считает ожидаемое время доставки.

    priority:
        0 — локальный склад, около 3 часов;
        1 — ближайший склад, следующий рабочий день;
        2 — остальные склады, через два рабочих дня.
    """
    if base_time is None:
        base_time = datetime.now()

    now = base_time
    weekday = now.weekday()
    hour = now.hour

    if priority == 0:
        schedule = WORK_SCHEDULE.get(weekday)
        if schedule is None:
            next_day = get_next_working_day(now)
            return next_day.replace(
                hour=WORK_SCHEDULE[next_day.weekday()][0] + 3,
                minute=0,
                second=0,
                microsecond=0,
            )

        start_hour, end_hour = schedule
        eta_time = now + timedelta(hours=3)

        if eta_time.hour >= end_hour:
            next_day = get_next_working_day(now)
            return next_day.replace(
                hour=WORK_SCHEDULE[next_day.weekday()][0] + 3,
                minute=0,
                second=0,
                microsecond=0,
            )
        if eta_time.hour < start_hour:
            return now.replace(
                hour=start_hour + 3,
                minute=0,
                second=0,
                microsecond=0,
            )
        return eta_time.replace(second=0, microsecond=0)

    if priority == 1:
        if WORK_SCHEDULE.get(weekday) and hour < 18:
            delivery_day = get_next_working_day(now)
        else:
            delivery_day = get_next_working_day(now, days_ahead=2)
        return delivery_day.replace(hour=18, minute=0, second=0, microsecond=0)

    delivery_day = get_next_working_day(now, days_ahead=2)
    return delivery_day.replace(hour=10, minute=0, second=0, microsecond=0)
