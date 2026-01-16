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

## Ручная установка (без Docker)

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
│   └── orders.db          # База данных SQLite
├── main.py                 # Точка входа
└── requirements.txt        # Зависимости
```

## Установка

1. Установите зависимости:
```bash
pip install -r requirements.txt
```

2. Создайте файл `.env` в корне проекта:
```env
TELEGRAM_BOT_TOKEN=your_bot_token
WEBVIEW_DOMAIN=https://your-tunnel-url.com
WEBVIEW_PORT=5005
MANAGER_CHAT_ID=your_manager_chat_id
EA_LOGIN=your_euroauto_login
EA_PASSWORD=your_euroauto_password
ROSSKO_KEY1=your_rossko_key1
ROSSKO_KEY2=your_rossko_key2
```

## Запуск

### Запуск бота

```bash
python main.py --bot
```

### Настройка HTTPS туннеля для WebView

Telegram требует HTTPS для WebView. Для локальной разработки используйте один из вариантов:

#### Вариант 1: Serveo (рекомендуется)

```bash
./scripts/start_serveo.sh 5005
# или
ssh -R 80:localhost:5005 serveo.net
```

Скопируйте HTTPS URL и установите в `.env`: `WEBVIEW_DOMAIN=<url>`

#### Вариант 2: Cloudflare Tunnel

```bash
brew install cloudflare/cloudflare/cloudflared
cloudflared tunnel --url http://127.0.0.1:5005
```

Скопируйте HTTPS URL и установите в `.env`: `WEBVIEW_DOMAIN=<url>`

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
