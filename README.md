# Telegram Bot для подбора автозапчастей

Telegram бот для поиска и заказа автозапчастей от различных поставщиков (EuroAuto, Rossko).

## Быстрый старт с Docker

### 1. Клонируйте репозиторий
```bash
git clone <repository_url>
cd parsing_stocks
```

### 2. Создайте файл `.env`
```bash
cp .env.example .env
```

Отредактируйте `.env` и заполните все необходимые переменные:
- `TELEGRAM_BOT_TOKEN` - токен вашего Telegram бота
- `MANAGER_CHAT_ID` - ID чата менеджеров
- `WEBVIEW_DOMAIN` - HTTPS URL для WebView (получите через туннель)
- Данные для EuroAuto и Rossko

### 3. Запустите через Docker Compose
```bash
docker-compose up -d
```

### 4. Настройте HTTPS туннель для WebView

Telegram требует HTTPS для WebView. После запуска контейнера настройте туннель:

#### Вариант 1: Serveo (рекомендуется)
```bash
ssh -R 80:localhost:5005 serveo.net
```

Скопируйте HTTPS URL и обновите `WEBVIEW_DOMAIN` в `.env`, затем перезапустите:
```bash
docker-compose restart
```

#### Вариант 2: Cloudflare Tunnel
```bash
cloudflared tunnel --url http://localhost:5005
```

### 5. Просмотр логов
```bash
docker-compose logs -f
```

### Остановка
```bash
docker-compose down
```

### Обновление
```bash
docker-compose pull
docker-compose up -d --build
```

## Локальный запуск (без Docker)

### Структура проекта

```
parsing_stocks/
├── bot/                    # Модули Telegram бота
│   ├── bot.py             # Основной файл бота
│   ├── bot_orders.py      # Обработчики заказов
│   ├── webview_server.py  # Flask сервер для WebView
│   └── __init__.py
├── core/                   # Основные модули
│   ├── cart.py            # Управление корзиной
│   ├── orders.py          # Управление заказами
│   ├── database.py        # Работа с БД SQLite
│   ├── config.py          # Конфигурация
│   ├── message_manager.py # Управление сообщениями
│   └── __init__.py
├── ea/                     # Модули для EuroAuto
├── rossko/                 # Модули для Rossko
├── utils/                  # Утилиты
├── scripts/                # Скрипты запуска
│   ├── start_serveo.sh    # Скрипт для запуска Serveo туннеля
│   └── get_chat_id.py     # Скрипт для получения chat_id
├── data/                   # Данные (БД)
│   └── orders.db          # База данных SQLite (создается автоматически)
├── main.py                 # Точка входа
└── requirements.txt        # Зависимости
```

### Шаг 1: Установка зависимостей

Убедитесь, что у вас установлен Python 3.11 или выше:

```bash
python3 --version
```

Установите зависимости:

```bash
pip install -r requirements.txt
```

Или используйте виртуальное окружение (рекомендуется):

```bash
python3 -m venv venv
source venv/bin/activate  # На macOS/Linux
# или
venv\Scripts\activate  # На Windows

pip install -r requirements.txt
```

### Шаг 2: Настройка переменных окружения

Создайте файл `.env` в корне проекта:

```bash
cp .env.example .env
```

Отредактируйте `.env` и заполните все необходимые переменные:

```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
WEBVIEW_DOMAIN=https://your-tunnel-url.com  # Пока можно оставить пустым, заполните после запуска туннеля
WEBVIEW_PORT=5005
MANAGER_CHAT_ID=your_manager_chat_id_here
EA_LOGIN=your_euroauto_login
EA_PASSWORD=your_euroauto_password
ROSSKO_KEY1=your_rossko_key1
ROSSKO_KEY2=your_rossko_key2
```

**Как получить MANAGER_CHAT_ID:**
1. Добавьте бота в группу менеджеров
2. Отправьте команду `/chat_id` в группе
3. Бот ответит с ID группы

Или используйте скрипт:
```bash
python scripts/get_chat_id.py
```

### Шаг 3: Инициализация базы данных

База данных создается автоматически при первом запуске бота. Если нужно создать вручную:

```bash
python -c "from core.database import init_database; init_database()"
```

### Шаг 4: Запуск бота

Запустите бота командой:

```bash
python main.py --bot
```

Вы увидите сообщения о запуске веб-сервера. Бот будет работать на порту `5005` (или другом, если `5005` занят).

**Важно:** Оставьте этот процесс запущенным в одном терминале.

### Шаг 5: Настройка HTTPS туннеля для WebView

Telegram требует HTTPS для WebView. Откройте **новый терминал** и запустите один из вариантов:

#### Вариант 1: Serveo (рекомендуется - не требует пароля)

```bash
# Сделайте скрипт исполняемым (только первый раз)
chmod +x scripts/start_serveo.sh

# Запустите туннель
./scripts/start_serveo.sh 5005
```

Или напрямую через SSH:

```bash
ssh -R 80:localhost:5005 serveo.net
```

После запуска вы увидите сообщение вида:
```
Forwarding HTTPS traffic from https://xxxx.serveo.net -> http://localhost:5005
```

**Скопируйте HTTPS URL** (например, `https://xxxx.serveo.net`) и обновите `.env`:
```env
WEBVIEW_DOMAIN=https://xxxx.serveo.net
```

Затем **перезапустите бота** (остановите `Ctrl+C` и запустите снова `python main.py --bot`).

#### Вариант 2: Cloudflare Tunnel

```bash
# Установите cloudflared (macOS)
brew install cloudflare/cloudflare/cloudflared

# Запустите туннель
cloudflared tunnel --url http://127.0.0.1:5005
```

Скопируйте HTTPS URL и обновите `.env`, затем перезапустите бота.

### Шаг 6: Проверка работы

1. Найдите вашего бота в Telegram
2. Отправьте команду `/start`
3. Попробуйте выполнить поиск по артикулу

Если все настроено правильно, бот должен отвечать и открывать WebView с результатами поиска.

### Остановка

- Остановите бота: `Ctrl+C` в терминале с ботом
- Остановите туннель: `Ctrl+C` в терминале с туннелем

### Режим консоли (для тестирования без бота)

Для тестирования парсинга без Telegram бота:

```bash
python main.py
```

Введите артикул в консоль, и вы получите JSON с результатами поиска.

## Функционал

- Поиск автозапчастей по артикулу
- Корзина покупок с сохранением в БД
- Оформление заказов
- Управление заказами (для менеджеров)
- WebView интерфейс для просмотра результатов и корзины

## Получение chat_id

Для получения chat_id группы менеджеров используйте:

```bash
python scripts/get_chat_id.py
```

Или отправьте команду `/chat_id` боту в нужном чате.
