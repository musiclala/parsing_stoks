#!/bin/bash
# Скрипт для запуска Serveo туннеля (рекомендуется - не требует пароля)

PORT=${1:-5005}

echo "🚀 Запуск Serveo туннеля для порта $PORT"
echo ""

# Проверяем, что SSH доступен
if ! command -v ssh &> /dev/null; then
    echo "❌ SSH не найден"
    echo "   SSH должен быть установлен (обычно уже есть на macOS)"
    exit 1
fi

echo "✅ SSH найден"
echo "🔗 Запускаю туннель..."
echo ""
echo "⚠️  ВАЖНО: Убедитесь, что веб-сервер запущен на порту $PORT!"
echo ""
echo "📝 После запуска вы увидите URL вида:"
echo "   Forwarding HTTPS traffic from https://xxxx.serveo.net -> http://localhost:$PORT"
echo ""
echo "💡 Скопируйте HTTPS URL и обновите WEBVIEW_DOMAIN в config.py"
echo ""

# Запускаем Serveo
# Используем -o StrictHostKeyChecking=no для автоматического принятия ключа
ssh -o StrictHostKeyChecking=no -R 80:localhost:$PORT serveo.net
