"""Форматирование даты доставки для отображения пользователю."""

from datetime import datetime


def format_delivery_date(delivery_date_str) -> str:
    """
    Возвращает дату доставки в виде:
    - "сегодня в HH:MM" или "сегодня через X часов", если доставка сегодня;
    - "DD.MM.YYYY" в остальных случаях.
    """
    try:
        if isinstance(delivery_date_str, datetime):
            delivery_date = delivery_date_str
        elif isinstance(delivery_date_str, str):
            try:
                delivery_date = datetime.fromisoformat(delivery_date_str.replace("Z", "+00:00"))
            except ValueError:
                try:
                    delivery_date = datetime.strptime(delivery_date_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    return delivery_date_str
        else:
            return str(delivery_date_str)

        now = datetime.now()
        today = now.date()
        delivery_day = delivery_date.date()

        if delivery_day == today:
            delivery_time = delivery_date.time()
            delivery_datetime = datetime.combine(today, delivery_time)
            now_datetime = datetime.combine(today, now.time())

            if delivery_datetime < now_datetime:
                return f"сегодня в {delivery_time.strftime('%H:%M')}"

            time_diff = delivery_datetime - now_datetime
            hours = time_diff.total_seconds() / 3600

            if hours < 1:
                minutes = int(time_diff.total_seconds() / 60)
                return f"сегодня через {minutes} мин"
            if hours < 2:
                return f"сегодня через {int(hours)} час"
            return f"сегодня в {delivery_time.strftime('%H:%M')}"

        return delivery_day.strftime("%d.%m.%Y")

    except Exception:
        return str(delivery_date_str)
