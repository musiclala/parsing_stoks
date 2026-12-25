"""Учет сообщений бота, чтобы удалять их при возврате в меню."""

from typing import Dict, List
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


class MessageManager:
    """Хранит message_id сообщений пользователя и удаляет их по запросу."""

    def __init__(self):
        self._user_messages: Dict[int, List[int]] = defaultdict(list)

    def add_message(self, user_id: int, message_id: int):
        if message_id not in self._user_messages[user_id]:
            self._user_messages[user_id].append(message_id)
            logger.debug("Добавлено сообщение user_id=%s, message_id=%s", user_id, message_id)

    def get_messages(self, user_id: int) -> List[int]:
        return self._user_messages.get(user_id, [])

    def clear_messages(self, user_id: int):
        self._user_messages[user_id] = []

    async def delete_user_messages(self, bot, user_id: int, chat_id: int = None):
        if chat_id is None:
            chat_id = user_id

        message_ids = self.get_messages(user_id)
        if not message_ids:
            logger.debug("Нет сообщений для удаления user_id=%s, chat_id=%s", user_id, chat_id)
            return 0

        deleted_count = 0
        for message_id in message_ids:
            try:
                await bot.delete_message(chat_id, message_id)
                deleted_count += 1
            except Exception as e:
                logger.debug("Не удалось удалить message_id=%s: %s", message_id, e)

        self.clear_messages(user_id)
        logger.info("Удалено %s из %s сообщений", deleted_count, len(message_ids))
        return deleted_count


message_manager = MessageManager()
