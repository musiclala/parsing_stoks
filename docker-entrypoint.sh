#!/bin/bash
set -e

if [ ! -f /app/data/orders.db ]; then
    echo "Инициализация базы данных..."
    python -c "from core.database import init_database; init_database()"
fi

exec "$@"
