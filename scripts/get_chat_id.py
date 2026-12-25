"""Печатает chat_id последних диалогов бота."""

import asyncio

from aiogram import Bot

from core.config import TELEGRAM_BOT_TOKEN


async def get_chat_id():
    if not TELEGRAM_BOT_TOKEN:
        print("TELEGRAM_BOT_TOKEN не установлен")
        return

    bot = Bot(token=TELEGRAM_BOT_TOKEN)

    print("Получаю обновления от бота.")
    print("Отправьте любое сообщение в группу, где находится бот.")
    print()

    try:
        updates = await bot.get_updates(limit=10)

        if not updates:
            print("Нет обновлений. Проверьте, что:")
            print("  1. Бот добавлен в группу")
            print("  2. В группе отправлено сообщение")
            print("  3. Бот может читать сообщения")
            return

        print("Найденные чаты:")
        print()

        seen_chats = set()
        for update in updates:
            if not update.message:
                continue

            chat = update.message.chat
            chat_id = chat.id
            chat_type = chat.type

            if chat_id in seen_chats:
                continue
            seen_chats.add(chat_id)

            if chat_type in ("group", "supergroup"):
                print(f"Группа: {chat.title or 'Без названия'}")
            elif chat_type == "channel":
                print(f"Канал: {chat.title or 'Без названия'}")
            elif chat_type == "private":
                print(f"Личный чат: {chat.first_name or 'Пользователь'}")
            else:
                print(f"Чат: {chat.title or chat.first_name or 'Без названия'}")

            print(f"  Chat ID: {chat_id}")
            print(f"  Тип: {chat_type}")
            print()

        if seen_chats:
            print("Для группы используйте отрицательный ID.")
            print("Добавьте в .env:")
            for chat_id in seen_chats:
                if chat_id < 0:
                    print(f"  MANAGER_CHAT_ID={chat_id}")
        else:
            print("Чаты не найдены")

    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(get_chat_id())
