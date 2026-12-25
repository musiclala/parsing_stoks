# Запуск в Docker

## Подготовка

```bash
cp .env.example .env
```

Заполните `.env` значениями из README.

## Запуск

```bash
docker-compose up -d
```

Логи:

```bash
docker-compose logs -f
```

## HTTPS для WebView

После старта контейнера поднимите туннель на порт `5005` и обновите `WEBVIEW_DOMAIN` в `.env`.

Serveo:

```bash
ssh -R 80:localhost:5005 serveo.net
```

Cloudflare Tunnel:

```bash
cloudflared tunnel --url http://localhost:5005
```

Затем перезапустите сервис:

```bash
docker-compose restart
```

## Данные

База хранится в `./data/` на хосте и сохраняется между перезапусками контейнера.

## Остановка и обновление

```bash
docker-compose down
docker-compose up -d --build
```

## Типичные проблемы

Если порт `5005` занят, измените `WEBVIEW_PORT` в `.env` и перезапустите контейнер.

Если база повреждена, остановите контейнер, удалите `./data/orders.db` и запустите сервис снова.
