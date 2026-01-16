#!/bin/bash
set -e

# Инициализируем базу данных при первом запуске
if [ ! -f /app/data/orders.db ]; then
    echo "📦 Инициализация базы данных..."
    python -c "from core.database import init_database; init_database()"
fi

# Запускаем приложение
exec "$@"
