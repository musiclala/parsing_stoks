"""
Скрипт для получения chat_id группы или канала.
"""

import asyncio
from aiogram import Bot
from core.config import TELEGRAM_BOT_TOKEN

async def get_chat_id():
    """Получает chat_id последних обновлений"""
    if not TELEGRAM_BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN не установлен")
        return
    
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    
    print("🤖 Получаю обновления от бота...")
    print("📝 Отправьте любое сообщение в группу, где находится бот")
    print("   Или добавьте бота в группу и отправьте /start\n")
    
    try:
        updates = await bot.get_updates(limit=10)
        
        if not updates:
            print("⚠️  Нет обновлений. Убедитесь, что:")
            print("   1. Бот добавлен в группу")
            print("   2. В группе отправлено сообщение")
            print("   3. Бот имеет права на чтение сообщений")
            return
        
        print("📋 Найденные чаты:\n")
        
        seen_chats = set()
        for update in updates:
            if update.message:
                chat = update.message.chat
                chat_id = chat.id
                chat_type = chat.type
                
                if chat_id not in seen_chats:
                    seen_chats.add(chat_id)
                    
                    if chat_type == "group" or chat_type == "supergroup":
                        print(f"👥 Группа: {chat.title or 'Без названия'}")
                        print(f"   Chat ID: {chat_id}")
                        print(f"   Тип: {chat_type}")
                        print()
                    elif chat_type == "channel":
                        print(f"📢 Канал: {chat.title or 'Без названия'}")
                        print(f"   Chat ID: {chat_id}")
                        print(f"   Тип: {chat_type}")
                        print()
                    elif chat_type == "private":
                        print(f"👤 Личный чат: {chat.first_name or 'Пользователь'}")
                        print(f"   Chat ID: {chat_id}")
                        print(f"   Тип: {chat_type}")
                        print()
        
        if seen_chats:
            print("=" * 50)
            print("💡 Для группы используйте отрицательный ID (например: -1001234567890)")
            print("💡 Добавьте в .env файл:")
            for chat_id in seen_chats:
                if chat_id < 0:
                    print(f"   MANAGER_CHAT_ID={chat_id}")
        else:
            print("⚠️  Чаты не найдены")
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(get_chat_id())
