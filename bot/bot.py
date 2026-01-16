"""
Telegram бот для подбора автозапчастей.
"""

import asyncio
import logging
from typing import Dict, Any
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from ea.main_ea import main as main_ea, data_for_rossko
from ea.bot_helpers import find_variants, get_variant_by_index
from rossko.main_rossko import main as main_rossko
from main import merge_and_group_offers
from core.cart import cart_manager
from core.orders import order_manager
from core.message_manager import message_manager
from core.config import TELEGRAM_BOT_TOKEN, WEBVIEW_DOMAIN, WEBVIEW_PORT, MANAGER_CHAT_ID

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Токен бота
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не установлен в переменных окружения или config.py")

# Инициализация бота и диспетчера
# cart_manager импортирован из cart.py как глобальный экземпляр
bot = Bot(token=TELEGRAM_BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Менеджер корзины импортирован из cart.py

# Состояния FSM
class SearchStates(StatesGroup):
    waiting_for_article = State()
    waiting_for_variant = State()
    showing_results = State()


@dp.message(Command("chat_id"))
async def cmd_chat_id(message: Message):
    """Команда для получения chat_id (для настройки менеджерского чата)"""
    chat_id = message.chat.id
    chat_type = message.chat.type
    chat_title = message.chat.title or message.chat.first_name or "Неизвестно"
    
    text = f"📋 Информация о чате:\n\n"
    text += f"Название: {chat_title}\n"
    text += f"Тип: {chat_type}\n"
    text += f"Chat ID: `{chat_id}`\n\n"
    
    if chat_type in ["group", "supergroup"]:
        text += f"✅ Это группа!\n"
        text += f"Добавьте в .env:\n"
        text += f"`MANAGER_CHAT_ID={chat_id}`\n\n"
        text += f"⚠️  Для групп ID обычно отрицательный (например: -1001234567890)"
    elif chat_type == "channel":
        text += f"✅ Это канал!\n"
        text += f"Добавьте в .env:\n"
        text += f"`MANAGER_CHAT_ID={chat_id}`"
    else:
        text += f"ℹ️  Это личный чат. Для менеджерского чата используйте группу."
    
    await message.answer(text, parse_mode="Markdown")


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру главного меню"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🔍 Подобрать запчасти",
            callback_data="search_parts"
        )],
        [
            InlineKeyboardButton(
                text="🛒 Корзина",
                callback_data="view_cart"
            ),
            InlineKeyboardButton(
                text="📦 Мои заказы",
                callback_data="my_orders"
            )
        ]
    ])


def add_main_menu_button(keyboard: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    """Добавляет кнопку 'Главное меню' к существующей клавиатуре"""
    if keyboard and keyboard.inline_keyboard:
        keyboard.inline_keyboard.append([
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="main_menu"
            )
        ])
    else:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="main_menu"
            )]
        ])
    return keyboard


async def show_main_menu(message_or_callback, user_id: int, state: FSMContext = None, chat_id: int = None):
    """
    Показывает главное меню и удаляет предыдущие сообщения.
    
    Args:
        message_or_callback: Message или CallbackQuery объект
        user_id: ID пользователя
        state: FSMContext (опционально)
        chat_id: ID чата (если не указан, используется user_id)
    """
    # Определяем chat_id из объекта
    if chat_id is None:
        if isinstance(message_or_callback, Message):
            chat_id = message_or_callback.chat.id
        elif isinstance(message_or_callback, CallbackQuery):
            chat_id = message_or_callback.message.chat.id
        else:
            chat_id = user_id
    
    # Получаем список сообщений перед удалением для отладки
    messages_before = message_manager.get_messages(user_id)
    logger.info(f"🔍 Сообщений для удаления (user_id {user_id}, chat_id {chat_id}): {len(messages_before)}")
    if messages_before:
        logger.info(f"   Message IDs: {messages_before}")
    
    # Удаляем предыдущие сообщения
    deleted = await message_manager.delete_user_messages(bot, user_id, chat_id)
    logger.info(f"🗑️ Удалено сообщений для user_id {user_id}, chat_id {chat_id}: {deleted}")
    
    # Очищаем состояние FSM
    if state:
        await state.clear()
    
    keyboard = get_main_menu_keyboard()
    text = "👋 Добро пожаловать в бот для подбора автозапчастей!\n\nВыберите действие:"
    
    if isinstance(message_or_callback, Message):
        sent_message = await message_or_callback.answer(text, reply_markup=keyboard)
        message_manager.add_message(user_id, sent_message.message_id)
        logger.info(f"✅ Добавлено сообщение меню (user_id {user_id}, message_id {sent_message.message_id})")
    elif isinstance(message_or_callback, CallbackQuery):
        sent_message = await message_or_callback.message.answer(text, reply_markup=keyboard)
        message_manager.add_message(user_id, sent_message.message_id)
        logger.info(f"✅ Добавлено сообщение меню (user_id {user_id}, message_id {sent_message.message_id})")
        await message_or_callback.answer()


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    await show_main_menu(message, message.from_user.id, state)


@dp.callback_query(F.data == "main_menu")
async def back_to_main_menu(callback: CallbackQuery, state: FSMContext):
    """Обработчик возврата в главное меню"""
    await show_main_menu(callback, callback.from_user.id, state)


@dp.callback_query(F.data == "search_parts")
async def start_search(callback: CallbackQuery, state: FSMContext):
    """Начало поиска запчастей"""
    await callback.answer()
    await state.set_state(SearchStates.waiting_for_article)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])
    sent_message = await callback.message.answer(
        "🔧 Введите артикул запчасти:",
        reply_markup=keyboard
    )
    message_manager.add_message(callback.from_user.id, sent_message.message_id)


@dp.message(SearchStates.waiting_for_article)
async def process_article(message: Message, state: FSMContext):
    """Обработка введенного артикула"""
    article = message.text.strip()
    
    if not article:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await message.answer("❌ Артикул не может быть пустым. Попробуйте еще раз:", reply_markup=keyboard)
        message_manager.add_message(message.from_user.id, sent_msg.message_id)
        return
    
    try:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await message.answer("🔍 Ищу варианты производителей...", reply_markup=keyboard)
        message_manager.add_message(message.from_user.id, sent_msg.message_id)
        
        # Поиск вариантов в отдельном потоке
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        executor = ThreadPoolExecutor()
        loop = asyncio.get_event_loop()
        variants = await loop.run_in_executor(executor, find_variants, article)
        
        if not variants:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
            ])
            sent_msg = await message.answer("❌ Варианты не найдены. Попробуйте другой артикул.", reply_markup=keyboard)
            message_manager.add_message(message.from_user.id, sent_msg.message_id)
            await state.clear()
            return
        
        # Если только один вариант - используем его сразу
        if len(variants) == 1:
            await state.update_data(article=article, variant=variants[0])
            await get_and_show_results(message, state, article, variants[0])
            return
        
        # Если несколько вариантов - показываем кнопки для выбора
        await state.update_data(article=article, variants=variants)
        await state.set_state(SearchStates.waiting_for_variant)
        
        # Создаем кнопки для выбора варианта
        buttons = []
        for idx, variant in enumerate(variants[:10]):  # Ограничиваем 10 вариантами
            code = variant.get('code', 'N/A')
            manufacturer = variant.get('manufacturer', {}).get('name', 'N/A')
            name = variant.get('name', {}).get('name', 'N/A')
            buttons.append([InlineKeyboardButton(
                text=f"{idx + 1}. {code} | {manufacturer} | {name[:30]}",
                callback_data=f"select_variant_{idx}"
            )])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        sent_msg = await message.answer(
            f"✅ Найдено {len(variants)} вариантов. Выберите нужный:",
            reply_markup=keyboard
        )
        message_manager.add_message(message.from_user.id, sent_msg.message_id)
        
    except Exception as e:
        logger.error(f"Ошибка при поиске: {e}", exc_info=True)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await message.answer(f"❌ Произошла ошибка при поиске. Попробуйте позже.", reply_markup=keyboard)
        message_manager.add_message(message.from_user.id, sent_msg.message_id)
        await state.clear()


@dp.callback_query(F.data.startswith("select_variant_"))
async def select_variant(callback: CallbackQuery, state: FSMContext):
    """Обработка выбора варианта производителя"""
    await callback.answer()
    
    try:
        variant_index = int(callback.data.split("_")[-1])
        data = await state.get_data()
        variants = data.get('variants')
        article = data.get('article')
        
        if not variants or variant_index >= len(variants):
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
            ])
            sent_msg = await callback.message.answer("❌ Ошибка: вариант не найден", reply_markup=keyboard)
            message_manager.add_message(callback.from_user.id, sent_msg.message_id)
            await state.clear()
            return
        
        selected_variant = variants[variant_index]
        await state.update_data(variant=selected_variant)
        await state.set_state(SearchStates.showing_results)
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await callback.message.answer("🔍 Ищу предложения от поставщиков...", reply_markup=keyboard)
        message_manager.add_message(callback.from_user.id, sent_msg.message_id)
        await get_and_show_results(callback.message, state, article, selected_variant)
        
    except Exception as e:
        logger.error(f"Ошибка при выборе варианта: {e}", exc_info=True)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await callback.message.answer("❌ Произошла ошибка. Попробуйте еще раз.", reply_markup=keyboard)
        message_manager.add_message(callback.from_user.id, sent_msg.message_id)
        await state.clear()


async def get_and_show_results(message: Message, state: FSMContext, article: str, chosen_variant: Dict[str, Any]):
    """Получает результаты и показывает их в WebView"""
    try:
        # Получаем данные от поставщиков в отдельном потоке
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        executor = ThreadPoolExecutor()
        loop = asyncio.get_event_loop()
        
        # Выполняем запросы параллельно
        for_rossko = data_for_rossko(article, chosen_variant)
        ea_task = loop.run_in_executor(executor, main_ea, article, chosen_variant)
        rossko_task = loop.run_in_executor(executor, main_rossko, for_rossko)
        
        ea, rossko = await asyncio.gather(ea_task, rossko_task)
        
        # Объединяем результаты
        merged_results = merge_and_group_offers([ea, rossko])
        
        # Сохраняем результаты в состояние
        user_id = message.from_user.id
        await state.update_data(results=merged_results)
        await state.set_state(SearchStates.showing_results)
        
        # Проверяем наличие HTTPS домена
        if not WEBVIEW_DOMAIN or not WEBVIEW_DOMAIN.startswith('https://'):
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
            ])
            sent_msg = await message.answer(
                f"✅ Найдено предложений по артикулу: {article}\n\n"
                f"• Запрошенный артикул: {len(merged_results.get('requested_article', {}))} брендов\n"
                f"• В наличии: {len(merged_results.get('in_stock', {}))} брендов\n"
                f"• Под заказ: {len(merged_results.get('awaiting', {}))} брендов\n\n"
                f"⚠️ WebView недоступен: требуется HTTPS домен.\n"
                f"Для локальной разработки используйте:\n"
                f"• serveo (рекомендуется): ssh -R 80:localhost:{WEBVIEW_PORT} serveo.net\n"
                f"• cloudflared: cloudflared tunnel --url http://127.0.0.1:{WEBVIEW_PORT}\n"
                f"• localtunnel: lt --port {WEBVIEW_PORT} (требует пароль)\n"
                f"Затем установите WEBVIEW_DOMAIN в .env",
                reply_markup=keyboard
            )
            message_manager.add_message(user_id, sent_msg.message_id)
            return
        
        # Создаем WebView кнопку
        webapp_url = f"{WEBVIEW_DOMAIN}/webview?user_id={user_id}&session_id={id(state)}"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="📱 Открыть каталог запчастей",
                web_app=WebAppInfo(url=webapp_url)
            )],
            [InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="main_menu"
            )]
        ])
        
        sent_msg = await message.answer(
            f"✅ Найдено предложений по артикулу: {article}\n\n"
            f"• Запрошенный артикул: {len(merged_results.get('requested_article', {}))} брендов\n"
            f"• В наличии: {len(merged_results.get('in_stock', {}))} брендов\n"
            f"• Под заказ: {len(merged_results.get('awaiting', {}))} брендов\n\n"
            f"Нажмите кнопку ниже, чтобы открыть каталог:",
            reply_markup=keyboard
        )
        message_manager.add_message(user_id, sent_msg.message_id)
        
        # Сохраняем результаты для WebView
        logger.info(f"💾 Сохранение результатов для user_id: {user_id}")
        cart_manager.save_search_results(user_id, merged_results)
        logger.info(f"✅ Результаты сохранены для user_id: {user_id}")
        
    except Exception as e:
        logger.error(f"Ошибка при получении результатов: {e}", exc_info=True)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await message.answer("❌ Произошла ошибка при получении результатов.", reply_markup=keyboard)
        message_manager.add_message(message.from_user.id, sent_msg.message_id)


@dp.callback_query(F.data == "view_cart")
async def view_cart(callback: CallbackQuery, state: FSMContext):
    """Просмотр корзины"""
    await callback.answer()
    user_id = callback.from_user.id
    cart = cart_manager.get_cart(user_id)
    
    keyboard_with_menu = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])
    
    if not cart or not cart.get('items'):
        sent_msg = await callback.message.answer("🛒 Корзина пуста", reply_markup=keyboard_with_menu)
        message_manager.add_message(user_id, sent_msg.message_id)
        return
    
    # Проверяем наличие HTTPS домена
    if not WEBVIEW_DOMAIN or not WEBVIEW_DOMAIN.startswith('https://'):
        total_items = sum(item.get('quantity', 0) for item in cart['items'])
        keyboard_with_menu = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await callback.message.answer(
            f"🛒 В корзине: {total_items} товаров\n\n"
            f"⚠️ WebView недоступен: требуется HTTPS домен.\n"
            f"Для локальной разработки используйте ngrok.",
            reply_markup=keyboard_with_menu
        )
        message_manager.add_message(user_id, sent_msg.message_id)
        return
    
    # Создаем WebView для корзины
    webapp_url = f"{WEBVIEW_DOMAIN}/cart?user_id={user_id}"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🛒 Открыть корзину",
            web_app=WebAppInfo(url=webapp_url)
        )],
        [InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="main_menu"
        )]
    ])
    
    total_items = sum(item.get('quantity', 0) for item in cart['items'])
    sent_msg = await callback.message.answer(
        f"🛒 В корзине: {total_items} товаров\n\n"
        f"Нажмите кнопку, чтобы открыть корзину:",
        reply_markup=keyboard
    )
    message_manager.add_message(user_id, sent_msg.message_id)


# Импортируем обработчики заказов
from bot.bot_orders import (
    send_order_to_managers,
    handle_order_confirmed,
    handle_order_cancelled_by_manager,
    handle_order_paid,
    handle_order_delivered,
    handle_order_cancelled_by_client
)

# Функция для проверки и отправки новых заказов менеджерам
async def check_and_send_new_orders():
    """Проверяет новые заказы и отправляет их менеджерам"""
    # Получаем только те заказы, которые еще не отправлены менеджерам
    pending_orders = order_manager.get_pending_orders(not_sent_to_manager=True)
    
    if not pending_orders:
        return  # Нет новых заказов для отправки
    
    for order in pending_orders:
        try:
            # Получаем информацию о пользователе
            user = await bot.get_chat(order['user_id'])
            user_info = {
                'first_name': user.first_name or '',
                'last_name': user.last_name,
                'username': user.username
            }
            
            # Отправляем заказ менеджерам
            message_id = await send_order_to_managers(bot, order, user_info)
            
            # Отмечаем, что заказ отправлен менеджерам
            if message_id:
                order_manager.mark_order_sent_to_manager(order['order_number'], message_id)
            else:
                order_manager.mark_order_sent_to_manager(order['order_number'])
                
        except Exception as e:
            logger.error(f"Ошибка при отправке заказа {order['order_number']} менеджерам: {e}")


@dp.callback_query(F.data == "my_orders")
async def show_my_orders(callback: CallbackQuery, state: FSMContext):
    """Показывает заказы пользователя"""
    await callback.answer()
    user_id = callback.from_user.id
    orders = order_manager.get_user_orders(user_id)
    
    keyboard_with_menu = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])
    
    if not orders:
        sent_msg = await callback.message.answer(
            "📦 У вас пока нет заказов.\n\nВыполните поиск и оформите заказ через корзину.",
            reply_markup=keyboard_with_menu
        )
        message_manager.add_message(user_id, sent_msg.message_id)
        return
    
    # Группируем заказы по статусу
    status_emoji = {
        'pending': '⏳',
        'confirmed': '✅',
        'paid': '💳',
        'delivered': '📦',
        'cancelled': '❌'
    }
    
    status_text = {
        'pending': 'Ожидает подтверждения',
        'confirmed': 'Подтвержден',
        'paid': 'Оплачен',
        'delivered': 'Доставлен',
        'cancelled': 'Отменен'
    }
    
    text = "📦 Ваши заказы:\n\n"
    
    for order in orders[:10]:  # Показываем последние 10 заказов
        emoji = status_emoji.get(order['status'], '📋')
        status = status_text.get(order['status'], order['status'])
        
        text += f"{emoji} Заказ {order['order_number']}\n"
        text += f"   Статус: {status}\n"
        text += f"   Сумма: {order['total_price']:.2f} ₽\n"
        text += f"   Товаров: {len(order['items'])}\n"
        text += f"   Дата: {order['created_at'][:10]}\n"
        
        # Кнопка отмены для заказов в статусе pending или confirmed
        if order['status'] in ['pending', 'confirmed']:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="❌ Отменить заказ",
                    callback_data=f"cancel_order_{order['order_number']}"
                )],
                [InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="main_menu"
                )]
            ])
            sent_msg = await callback.message.answer(text, reply_markup=keyboard)
            message_manager.add_message(user_id, sent_msg.message_id)
            text = ""  # Сбрасываем для следующего заказа
        else:
            text += "\n"
    
    if text.strip() and text.strip() != "📦 Ваши заказы:\n\n":
        keyboard_with_menu = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
        ])
        sent_msg = await callback.message.answer(text, reply_markup=keyboard_with_menu)
        message_manager.add_message(user_id, sent_msg.message_id)


@dp.callback_query(F.data.startswith("cancel_order_"))
async def cancel_order_by_client(callback: CallbackQuery, state: FSMContext):
    """Обработчик отмены заказа клиентом"""
    order_number = callback.data.replace("cancel_order_", "")
    user_id = callback.from_user.id
    
    order = order_manager.get_order(order_number)
    if not order or order['user_id'] != user_id:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    
    if order['status'] not in ['pending', 'confirmed']:
        await callback.answer("Этот заказ нельзя отменить", show_alert=True)
        return
    
    await handle_order_cancelled_by_client(bot, order_number, user_id)
    await callback.answer("Заказ отменен")
    
    # Показываем главное меню после отмены заказа
    await show_main_menu(callback, user_id, state)


@dp.callback_query(F.data.startswith("order_confirm_"))
async def confirm_order_by_manager(callback: CallbackQuery):
    """Обработчик подтверждения заказа менеджером"""
    # Проверяем, что callback пришел из менеджерского чата
    if not MANAGER_CHAT_ID or callback.message.chat.id != MANAGER_CHAT_ID:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return
    
    order_number = callback.data.replace("order_confirm_", "")
    order = order_manager.get_order(order_number)
    
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    
    await handle_order_confirmed(bot, order_number, order['user_id'])
    await callback.answer("Заказ подтвержден")
    # Сообщение будет отредактировано в handle_order_confirmed через update_order_message_in_manager_chat


@dp.callback_query(F.data.startswith("order_cancel_"))
async def cancel_order_by_manager(callback: CallbackQuery):
    """Обработчик отмены заказа менеджером"""
    # Проверяем, что callback пришел из менеджерского чата
    if not MANAGER_CHAT_ID or callback.message.chat.id != MANAGER_CHAT_ID:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return
    
    order_number = callback.data.replace("order_cancel_", "")
    order = order_manager.get_order(order_number)
    
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    
    await handle_order_cancelled_by_manager(bot, order_number, order['user_id'])
    await callback.answer("Заказ отменен")
    # Сообщение будет отредактировано в handle_order_cancelled_by_manager через update_order_message_in_manager_chat


@dp.callback_query(F.data.startswith("order_paid_"))
async def mark_order_as_paid(callback: CallbackQuery, state: FSMContext):
    """Обработчик оплаты заказа клиентом"""
    order_number = callback.data.replace("order_paid_", "")
    user_id = callback.from_user.id
    
    order = order_manager.get_order(order_number)
    if not order or order['user_id'] != user_id:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    
    await handle_order_paid(bot, order_number, user_id)
    await callback.answer("Оплата подтверждена")
    
    # Отправляем сообщение с кнопкой меню
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])
    sent_message = await callback.message.answer(
        "✅ Спасибо! Ваша оплата подтверждена. Ожидайте доставки товара.",
        reply_markup=keyboard
    )
    message_manager.add_message(user_id, sent_message.message_id)


@dp.callback_query(F.data.startswith("order_delivered_"))
async def mark_order_as_delivered(callback: CallbackQuery):
    """Обработчик доставки заказа менеджером"""
    # Проверяем, что callback пришел из менеджерского чата
    if not MANAGER_CHAT_ID or callback.message.chat.id != MANAGER_CHAT_ID:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return
    
    order_number = callback.data.replace("order_delivered_", "")
    order = order_manager.get_order(order_number)
    
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    
    # Можно добавить запрос адреса доставки, пока используем заглушку
    delivery_address = "Уточните адрес у менеджера"
    await handle_order_delivered(bot, order_number, order['user_id'], delivery_address)
    await callback.answer("Заказ отмечен как доставленный")
    # Сообщение будет отредактировано в handle_order_delivered через update_order_message_in_manager_chat


async def main():
    """Запуск бота"""
    logger.info("Запуск бота...")
    
    # Проверяем новые заказы при запуске
    try:
        await check_and_send_new_orders()
    except Exception as e:
        logger.error(f"Ошибка при проверке новых заказов: {e}")
    
    # Запускаем периодическую проверку новых заказов
    import asyncio
    async def periodic_check():
        while True:
            await asyncio.sleep(60)  # Проверяем каждые 60 секунд
            try:
                await check_and_send_new_orders()
            except Exception as e:
                logger.error(f"Ошибка при периодической проверке заказов: {e}")
    
    # Запускаем периодическую проверку в фоне
    asyncio.create_task(periodic_check())
    
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
