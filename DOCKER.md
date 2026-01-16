# Docker Deployment Guide

## Быстрый старт

### 1. Подготовка

Создайте файл `.env` на основе `.env.example`:
```bash
cp .env.example .env
```

Заполните все необходимые переменные в `.env`.

### 2. Запуск

```bash
docker-compose up -d
```

### 3. Просмотр логов

```bash
docker-compose logs -f
```

### 4. Настройка HTTPS туннеля

После запуска контейнера настройте HTTPS туннель для WebView:

#### Serveo (рекомендуется)
```bash
ssh -R 80:localhost:5005 serveo.net
```

Скопируйте HTTPS URL и обновите `WEBVIEW_DOMAIN` в `.env`, затем:
```bash
docker-compose restart
```

#### Cloudflare Tunnel
```bash
cloudflared tunnel --url http://localhost:5005
```

### 5. Остановка

```bash
docker-compose down
```

### 6. Обновление

```bash
docker-compose pull
docker-compose up -d --build
```

## Структура данных

База данных сохраняется в директории `./data/` на хосте, что позволяет сохранять данные между перезапусками контейнера.

## Переменные окружения

Все переменные окружения читаются из файла `.env`. См. `.env.example` для списка всех необходимых переменных.

## Troubleshooting

### Проблемы с портом

Если порт 5005 занят, измените `WEBVIEW_PORT` в `.env` и перезапустите контейнер.

### Проблемы с базой данных

База данных автоматически инициализируется при первом запуске. Если возникают проблемы, удалите `./data/orders.db` и перезапустите контейнер.

### Просмотр логов

```bash
# Все логи
docker-compose logs -f

# Только последние 100 строк
docker-compose logs --tail=100 -f

# Логи конкретного сервиса
docker-compose logs -f bot
```
