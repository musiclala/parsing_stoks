"""
Модуль для управления сообщениями бота - удаление при возврате в меню.
"""

from typing import Dict, List, Set
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

class MessageManager:
    """Менеджер для отслеживания и удаления сообщений бота"""
    
    def __init__(self):
        # Структура: {user_id: [message_ids]}
        self._user_messages: Dict[int, List[int]] = defaultdict(list)
    
    def add_message(self, user_id: int, message_id: int):
        """Добавляет message_id в список сообщений пользователя"""
        if message_id not in self._user_messages[user_id]:
            self._user_messages[user_id].append(message_id)
            logger.debug(f"📝 Добавлено сообщение user_id={user_id}, message_id={message_id}")
    
    def get_messages(self, user_id: int) -> List[int]:
        """Получает список message_id сообщений пользователя"""
        return self._user_messages.get(user_id, [])
    
    def clear_messages(self, user_id: int):
        """Очищает список сообщений пользователя"""
        self._user_messages[user_id] = []
    
    async def delete_user_messages(self, bot, user_id: int, chat_id: int = None):
        """
        Удаляет все сообщения бота для пользователя.
        
        Args:
            bot: Экземпляр бота
            user_id: ID пользователя
            chat_id: ID чата (если не указан, используется user_id)
        """
        if chat_id is None:
            chat_id = user_id
        
        message_ids = self.get_messages(user_id)
        if not message_ids:
            logger.debug(f"📭 Нет сообщений для удаления (user_id={user_id}, chat_id={chat_id})")
            return 0
        
        logger.info(f"🗑️ Начинаю удаление {len(message_ids)} сообщений для user_id={user_id}, chat_id={chat_id}")
        deleted_count = 0
        
        for message_id in message_ids:
            try:
                await bot.delete_message(chat_id, message_id)
                deleted_count += 1
                logger.debug(f"   ✅ Удалено message_id={message_id}")
            except Exception as e:
                # Сообщение уже удалено или недоступно - это нормально
                logger.debug(f"   ⚠️ Не удалось удалить message_id={message_id}: {e}")
        
        # Очищаем список после удаления
        self.clear_messages(user_id)
        logger.info(f"✅ Удалено {deleted_count} из {len(message_ids)} сообщений")
        return deleted_count


# Глобальный экземпляр менеджера сообщений
message_manager = MessageManager()
