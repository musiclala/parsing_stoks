"""
Модуль для объединения предложений от разных поставщиков автозапчастей.
"""

from collections import defaultdict
from typing import List, Dict, Any, Tuple

from ea.main_ea import main as main_ea, prepare, data_for_rossko
from rossko.main_rossko import main as main_rossko


def deduplicate_offers(offers: List[dict]) -> List[dict]:
    """
    Удаляет дубликаты предложений на основе артикула, бренда, цены и доставки.
    """
    seen: set[Tuple] = set()
    unique_offers = []
    for offer in offers:
        key = (
            offer.get("article"),
            offer.get("brand"),
            offer.get("price"),
            offer.get("delivery")
        )
        if key not in seen:
            seen.add(key)
            unique_offers.append(offer)
    return unique_offers


def merge_and_group_offers(sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Принимает список JSON-ответов от разных поставщиков.
    Возвращает результат с группировкой по бренду внутри requested_article, in_stock, awaiting.
    """
    if not sources:
        return {
            "query": "",
            "requested_article": {},
            "in_stock": {},
            "awaiting": {}
        }

    blocks = {
        "requested_article": defaultdict(list),
        "in_stock": defaultdict(list),
        "awaiting": defaultdict(list)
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
    """Основная функция для получения и объединения данных от всех поставщиков."""
    try:
        input_code = input("🔧 Введите артикул: ").strip()
        if not input_code:
            raise ValueError("Артикул не может быть пустым")
        
        ea_prepare = prepare(input_code)
        for_rossko = data_for_rossko(input_code, ea_prepare)
        ea = main_ea(input_code, ea_prepare)
        rossko = main_rossko(for_rossko)
        
        return merge_and_group_offers([ea, rossko])
    except KeyboardInterrupt:
        print("\n❌ Операция отменена пользователем")
        raise
    except Exception as e:
        print(f"❌ Ошибка при получении данных: {e}")
        raise


def run_bot():
    """Запуск Telegram бота"""
    import asyncio
    from bot.bot import main as bot_main
    from bot.webview_server import app
    from core.config import WEBVIEW_PORT, WEBVIEW_DOMAIN
    from core.database import init_database
    import threading
    import sys
    
    # Проверяем наличие HTTPS домена
    if not WEBVIEW_DOMAIN or not WEBVIEW_DOMAIN.startswith('https://'):
        print("⚠️  ВНИМАНИЕ: Telegram требует HTTPS для WebView!")
        print("📝 Для локальной разработки используйте один из вариантов:")
        print("")
        print("Вариант 1: Serveo (рекомендуется - не требует пароля)")
        print(f"   1. Запустите: ./scripts/start_serveo.sh {WEBVIEW_PORT}")
        print(f"      или: ssh -R 80:localhost:{WEBVIEW_PORT} serveo.net")
        print(f"   2. Скопируйте HTTPS URL и установите в .env: WEBVIEW_DOMAIN=<url>")
        print("")
        print("Вариант 2: Cloudflare Tunnel")
        print(f"   1. Установите: brew install cloudflare/cloudflare/cloudflared")
        print(f"   2. Запустите: cloudflared tunnel --url http://127.0.0.1:{WEBVIEW_PORT}")
        print(f"   3. Скопируйте HTTPS URL и установите в .env: WEBVIEW_DOMAIN=<url>")
        print("")
        print(f"🚀 Запускаю бота на порту {WEBVIEW_PORT}...")
        print("   После запуска туннеля обновите WEBVIEW_DOMAIN и перезапустите бота\n")
    
    # Запускаем веб-сервер в отдельном потоке
    server_ready = threading.Event()
    actual_port = WEBVIEW_PORT
    
    def find_free_port(start_port):
        """Находит свободный порт, начиная с start_port"""
        import socket
        for port in range(start_port, start_port + 10):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(('localhost', port)) != 0:
                    return port
        return None
    
    def run_webview():
        nonlocal actual_port
        try:
            # Проверяем, свободен ли порт
            import socket
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(('localhost', WEBVIEW_PORT)) == 0:
                    # Порт занят, ищем свободный
                    free_port = find_free_port(WEBVIEW_PORT)
                    if free_port:
                        actual_port = free_port
                        print(f"⚠️  Порт {WEBVIEW_PORT} занят, использую порт {actual_port}")
                    else:
                        print(f"❌ Не удалось найти свободный порт в диапазоне {WEBVIEW_PORT}-{WEBVIEW_PORT+10}")
                        print(f"   Остановите процессы на этих портах или измените WEBVIEW_PORT в config.py")
                        return
            
            print(f"🌐 Запуск веб-сервера на порту {actual_port}...")
            print(f"   Сервер будет доступен по адресу: http://localhost:{actual_port}")
            print(f"   Также доступен по: http://127.0.0.1:{actual_port}")
            # Используем use_reloader=False для избежания проблем в потоке
            # Используем threaded=True для обработки нескольких запросов
            # host='0.0.0.0' позволяет принимать подключения со всех интерфейсов
            app.run(host='0.0.0.0', port=actual_port, debug=False, use_reloader=False, threaded=True)
        except OSError as e:
            if "Address already in use" in str(e):
                print(f"❌ Порт {actual_port} уже занят. Попробуйте другой порт или остановите процесс.")
                print(f"   На macOS: отключите AirPlay Receiver в System Settings")
                print(f"   Или убейте процесс: kill -9 $(lsof -ti :{actual_port})")
            else:
                raise
        finally:
            server_ready.set()
    
    webview_thread = threading.Thread(target=run_webview, daemon=True)
    webview_thread.start()
    
    # Ждем запуска сервера с проверкой
    import time
    import requests
    max_attempts = 20  # Увеличиваем количество попыток
    server_started = False
    
    print(f"⏳ Ожидание запуска сервера на порту {actual_port}...")
    for attempt in range(max_attempts):
        time.sleep(0.5)
        try:
            response = requests.get(f'http://localhost:{actual_port}/', timeout=2)
            if response.status_code == 200:
                print(f"✅ Веб-сервер запущен и отвечает на порту {actual_port}")
                if actual_port != WEBVIEW_PORT:
                    print(f"⚠️  ВНИМАНИЕ: Используется порт {actual_port} вместо {WEBVIEW_PORT}")
                    print(f"   Обновите cloudflared: cloudflared tunnel --url http://localhost:{actual_port}")
                server_started = True
                break
        except (requests.exceptions.RequestException, ConnectionError) as e:
            if attempt < max_attempts - 1:
                print(f"   Попытка {attempt + 1}/{max_attempts}...", end='\r')
            else:
                print(f"\n⚠️  Веб-сервер не отвечает после {max_attempts} попыток")
                print(f"   Убедитесь, что порт {actual_port} свободен")
                print(f"   Проверьте логи выше на наличие ошибок")
            continue
    
    if not server_started:
        print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: Сервер не запустился!")
        print(f"   Проверьте, что порт {actual_port} свободен")
        print(f"   Попробуйте другой порт в config.py")
        return
    
    # Показываем информацию о запуске
    print(f"\n{'='*60}")
    print(f"🤖 Бот запущен!")
    print(f"🌐 Веб-сервер работает на: http://localhost:{actual_port}")
    print(f"📋 Проверьте локально: curl http://localhost:{actual_port}/")
    print(f"\n🔧 Для запуска туннеля используйте один из вариантов:")
    print(f"\n   Вариант 1: Serveo (рекомендуется - не требует пароля)")
    print(f"   ./scripts/start_serveo.sh {actual_port}")
    print(f"   или: ssh -R 80:localhost:{actual_port} serveo.net")
    print(f"\n   Вариант 2: Cloudflare Tunnel")
    print(f"   cloudflared tunnel --url http://127.0.0.1:{actual_port}")
    print(f"\n⚠️  ВАЖНО: Запускайте туннель ПОСЛЕ того, как увидите это сообщение!")
    print(f"⚠️  ВАЖНО: Оба процесса (бот и туннель) должны работать одновременно!")
    if WEBVIEW_DOMAIN and WEBVIEW_DOMAIN.startswith('https://'):
        print(f"🔗 Текущий WebView URL: {WEBVIEW_DOMAIN}")
        print(f"   (Обновите, если cloudflared выдаст новый URL)")
    else:
        print(f"⚠️  WebView URL не настроен")
    print(f"{'='*60}\n")
    
    # Инициализируем базу данных
    init_database()
    
    # Запускаем бота
    asyncio.run(bot_main())


if __name__ == "__main__":
    import sys
    
    # Если передан аргумент --bot, запускаем бота
    if len(sys.argv) > 1 and sys.argv[1] == "--bot":
        run_bot()
    else:
        # Иначе запускаем обычный режим
        try:
            result = get_data()
            print(result)
        except Exception as e:
            print(f"❌ Критическая ошибка: {e}")
            exit(1)
