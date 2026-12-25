# Telegram-бот для подбора автозапчастей

Бот ищет предложения EuroAuto и Rossko по артикулу, показывает результаты в Telegram WebView и принимает заказы через корзину.

## Возможности

- Поиск по артикулу у двух поставщиков
- Выбор производителя, если артикул неоднозначный
- Корзина и оформление заказа
- Уведомления менеджерам и смена статусов заказа
- WebView-каталог внутри Telegram

## Структура

```
parsing_stocks/
├── bot/                 # Telegram-бот и WebView-сервер
├── core/                # Конфигурация, БД, корзина, заказы
├── ea/                  # Клиент EuroAuto
├── rossko/              # Клиент Rossko
├── utils/               # Расчет и форматирование сроков доставки
├── scripts/             # Вспомогательные скрипты
├── data/                # Каталог для SQLite
├── main.py              # Точка входа
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Требования

- Python 3.11+
- Учетные данные EuroAuto и Rossko
- Токен Telegram-бота
- HTTPS-адрес для WebView

## Настройка

1. Склонируйте репозиторий и перейдите в каталог проекта.

2. Создайте виртуальное окружение и установите зависимости:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. Создайте файл `.env` на основе примера:

```bash
cp .env.example .env
```

Заполните переменные:

| Переменная | Назначение |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Токен бота |
| `MANAGER_CHAT_ID` | ID чата менеджеров |
| `WEBVIEW_DOMAIN` | HTTPS URL WebView |
| `WEBVIEW_PORT` | Порт Flask-сервера, по умолчанию `5005` |
| `EA_LOGIN` | Логин EuroAuto |
| `EA_PASSWORD` | Пароль EuroAuto |
| `ROSSKO_KEY1` | Ключ Rossko |
| `ROSSKO_KEY2` | Ключ Rossko |
| `ROSSKO_DELIVERY_ID` | Идентификатор доставки Rossko |
| `ROSSKO_ADDRESS_ID` | Идентификатор адреса доставки Rossko |
| `PAYMENT_DETAILS` | Текст с реквизитами оплаты |

`MANAGER_CHAT_ID` можно получить командой `/chat_id` в нужной группе или скриптом:

```bash
python scripts/get_chat_id.py
```

## Запуск

Консольный поиск без бота:

```bash
python main.py
```

Telegram-бот:

```bash
python main.py --bot
```

База данных создается автоматически в `data/orders.db`.

## HTTPS для WebView

Telegram открывает WebView только по HTTPS. После запуска бота поднимите туннель и запишите полученный URL в `WEBVIEW_DOMAIN`, затем перезапустите бота.

Serveo:

```bash
./scripts/start_serveo.sh 5005
```

Cloudflare Tunnel:

```bash
cloudflared tunnel --url http://127.0.0.1:5005
```

## Docker

```bash
cp .env.example .env
docker-compose up -d
```

Подробности в [DOCKER.md](DOCKER.md).
