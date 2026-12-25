"""Конфигурация приложения. Секреты читаются только из переменных окружения."""

import os
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.getenv(name, default)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_int(name: str, default: Optional[int] = None) -> Optional[int]:
    value = _env(name)
    if value is None:
        return default
    return int(value)


# EuroAuto
EA_LOGIN: Optional[str] = _env("EA_LOGIN")
EA_PASSWORD: Optional[str] = _env("EA_PASSWORD")
EA_BASE_URL: str = "https://whls.euroauto.ru/api"

# Rossko
ROSSKO_KEY1: Optional[str] = _env("ROSSKO_KEY1")
ROSSKO_KEY2: Optional[str] = _env("ROSSKO_KEY2")
ROSSKO_DELIVERY_ID: str = _env("ROSSKO_DELIVERY_ID") or "000000002"
ROSSKO_ADDRESS_ID: Optional[int] = _env_int("ROSSKO_ADDRESS_ID")
ROSSKO_WSDL_URL: str = "http://api.rossko.ru/service/v2.1/GetSearch"

# Telegram
TELEGRAM_BOT_TOKEN: Optional[str] = _env("TELEGRAM_BOT_TOKEN")
WEBVIEW_DOMAIN: str = _env("WEBVIEW_DOMAIN") or ""
WEBVIEW_PORT: int = _env_int("WEBVIEW_PORT", 5005) or 5005
MANAGER_CHAT_ID: Optional[int] = _env_int("MANAGER_CHAT_ID")

# Реквизиты, которые бот отправляет клиенту после подтверждения заказа
PAYMENT_DETAILS: str = _env("PAYMENT_DETAILS") or (
    "Реквизиты для оплаты уточните у менеджера."
)
