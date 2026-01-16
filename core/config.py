"""
Конфигурация проекта.
Секретные данные должны быть в переменных окружения или в .env файле.
"""
import os
from typing import Optional
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# EuroAuto credentials
EA_LOGIN: Optional[str] = os.getenv("EA_LOGIN", "rakitinmv")
EA_PASSWORD: Optional[str] = os.getenv("EA_PASSWORD", "Pfdnhfcnfytnkexit321")

# Rossko API keys
ROSSKO_KEY1: Optional[str] = os.getenv("ROSSKO_KEY1", "c72c577e3223de433cc8fe0efd82ea5b")
ROSSKO_KEY2: Optional[str] = os.getenv("ROSSKO_KEY2", "bbb1d8e26a988901467f2ddb56decfb2")
ROSSKO_DELIVERY_ID: str = os.getenv("ROSSKO_DELIVERY_ID", "000000002")
ROSSKO_ADDRESS_ID: int = int(os.getenv("ROSSKO_ADDRESS_ID", "290678"))

# EuroAuto API settings
EA_BASE_URL: str = "https://whls.euroauto.ru/api"

# Rossko API settings
ROSSKO_WSDL_URL: str = "http://api.rossko.ru/service/v2.1/GetSearch"

# Telegram Bot settings
TELEGRAM_BOT_TOKEN: Optional[str] = os.getenv("TELEGRAM_BOT_TOKEN", "8355121375:AAE0BoxBWbs4p1ag3eBtJNUofOPF9hgY-cU")
WEBVIEW_DOMAIN: str = os.getenv("WEBVIEW_DOMAIN", "https://483dfbe1b854f477-66-151-40-22.serveousercontent.com")
WEBVIEW_PORT: int = int(os.getenv("WEBVIEW_PORT", "5005"))
MANAGER_CHAT_ID: Optional[int] = int(os.getenv("MANAGER_CHAT_ID", "-5204987399"))