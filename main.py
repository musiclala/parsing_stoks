"""Точка входа: консольный поиск и запуск Telegram-бота."""

from collections import defaultdict
from typing import List, Dict, Any, Tuple

from ea.main_ea import main as main_ea, prepare, data_for_rossko
from rossko.main_rossko import main as main_rossko


def deduplicate_offers(offers: List[dict]) -> List[dict]:
    """Удаляет дубликаты по артикулу, бренду, цене и сроку доставки."""
    seen: set[Tuple] = set()
    unique_offers = []
    for offer in offers:
        key = (
            offer.get("article"),
            offer.get("brand"),
            offer.get("price"),
            offer.get("delivery"),
        )
        if key not in seen:
            seen.add(key)
            unique_offers.append(offer)
    return unique_offers


def merge_and_group_offers(sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Объединяет ответы поставщиков и группирует предложения по бренду."""
    if not sources:
        return {
            "query": "",
            "requested_article": {},
            "in_stock": {},
            "awaiting": {},
        }

    blocks = {
        "requested_article": defaultdict(list),
        "in_stock": defaultdict(list),
        "awaiting": defaultdict(list),
    }

    query = sources[0].get("query", "") if sources else ""

    for source in sources:
        for block_name in blocks:
            for offer in source.get(block_name, []):
                brand = offer.get("brand", "UNKNOWN").strip()
                blocks[block_name][brand].append(offer)

    for block_name in blocks:
        for brand in blocks[block_name]:
            blocks[block_name][brand] = deduplicate_offers(blocks[block_name][brand])

    return {
        "query": query,
        "requested_article": dict(blocks["requested_article"]),
        "in_stock": dict(blocks["in_stock"]),
        "awaiting": dict(blocks["awaiting"]),
    }


def get_data():
    """Запрашивает артикул в консоли и возвращает объединенные предложения."""
    try:
        input_code = input("Введите артикул: ").strip()
        if not input_code:
            raise ValueError("Артикул не может быть пустым")

        ea_prepare = prepare(input_code)
        for_rossko = data_for_rossko(input_code, ea_prepare)
        ea = main_ea(input_code, ea_prepare)
        rossko = main_rossko(for_rossko)

        return merge_and_group_offers([ea, rossko])
    except KeyboardInterrupt:
        print("\nОперация отменена")
        raise
    except Exception as e:
        print(f"Ошибка при получении данных: {e}")
        raise


def run_bot():
    """Запускает Flask WebView и Telegram-бота."""
    import asyncio
    import socket
    import threading
    import time

    import requests

    from bot.bot import main as bot_main
    from bot.webview_server import app
    from core.config import WEBVIEW_PORT, WEBVIEW_DOMAIN
    from core.database import init_database

    if not WEBVIEW_DOMAIN or not WEBVIEW_DOMAIN.startswith("https://"):
        print("Telegram открывает WebView только по HTTPS.")
        print("Для локальной разработки поднимите туннель:")
        print(f"  ./scripts/start_serveo.sh {WEBVIEW_PORT}")
        print(f"  cloudflared tunnel --url http://127.0.0.1:{WEBVIEW_PORT}")
        print("Затем укажите полученный URL в WEBVIEW_DOMAIN и перезапустите бота.")

    actual_port = WEBVIEW_PORT

    def find_free_port(start_port):
        for port in range(start_port, start_port + 10):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                if sock.connect_ex(("localhost", port)) != 0:
                    return port
        return None

    def run_webview():
        nonlocal actual_port
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                if sock.connect_ex(("localhost", WEBVIEW_PORT)) == 0:
                    free_port = find_free_port(WEBVIEW_PORT)
                    if free_port:
                        actual_port = free_port
                        print(f"Порт {WEBVIEW_PORT} занят, используется порт {actual_port}")
                    else:
                        print(
                            f"Не удалось найти свободный порт в диапазоне "
                            f"{WEBVIEW_PORT}-{WEBVIEW_PORT + 10}"
                        )
                        return

            print(f"Запуск веб-сервера на порту {actual_port}")
            app.run(
                host="0.0.0.0",
                port=actual_port,
                debug=False,
                use_reloader=False,
                threaded=True,
            )
        except OSError as e:
            if "Address already in use" in str(e):
                print(f"Порт {actual_port} уже занят")
            else:
                raise

    webview_thread = threading.Thread(target=run_webview, daemon=True)
    webview_thread.start()

    max_attempts = 20
    server_started = False

    print(f"Ожидание запуска сервера на порту {actual_port}...")
    for attempt in range(max_attempts):
        time.sleep(0.5)
        try:
            response = requests.get(f"http://localhost:{actual_port}/", timeout=2)
            if response.status_code == 200:
                print(f"Веб-сервер отвечает на порту {actual_port}")
                if actual_port != WEBVIEW_PORT:
                    print(f"Используется порт {actual_port} вместо {WEBVIEW_PORT}")
                    print(
                        f"Обновите туннель: cloudflared tunnel --url "
                        f"http://localhost:{actual_port}"
                    )
                server_started = True
                break
        except (requests.exceptions.RequestException, ConnectionError):
            if attempt == max_attempts - 1:
                print(f"Веб-сервер не отвечает после {max_attempts} попыток")
            continue

    if not server_started:
        print("Сервер не запустился. Проверьте, что порт свободен.")
        return

    print(f"Бот запущен. Веб-сервер: http://localhost:{actual_port}")
    if WEBVIEW_DOMAIN and WEBVIEW_DOMAIN.startswith("https://"):
        print(f"WebView URL: {WEBVIEW_DOMAIN}")
    else:
        print("WEBVIEW_DOMAIN не задан. WebView будет недоступен, пока не появится HTTPS URL.")

    init_database()
    asyncio.run(bot_main())


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--bot":
        run_bot()
    else:
        try:
            result = get_data()
            print(result)
        except Exception as e:
            print(f"Критическая ошибка: {e}")
            exit(1)
