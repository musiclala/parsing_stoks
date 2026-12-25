#!/bin/bash
# Запускает Serveo-туннель для локального WebView-сервера.

PORT=${1:-5005}

if ! command -v ssh &> /dev/null; then
    echo "SSH не найден. Установите OpenSSH и повторите запуск."
    exit 1
fi

echo "Запуск Serveo-туннеля для порта $PORT"
echo "Веб-сервер должен быть уже запущен на этом порту."
echo "После старта скопируйте HTTPS URL и укажите его в WEBVIEW_DOMAIN."
echo

ssh -o StrictHostKeyChecking=no -R 80:localhost:$PORT serveo.net
