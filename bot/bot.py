"""Telegram-бот для подбора автозапчастей."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from ea.main_ea import main as main_ea, data_for_rossko
from ea.bot_helpers import find_variants
from rossko.main_rossko import main as main_rossko
from main import merge_and_group_offers
from core.cart import cart_manager
from core.orders import order_manager
from core.message_manager import message_manager
from core.config import TELEGRAM_BOT_TOKEN, WEBVIEW_DOMAIN, WEBVIEW_PORT, MANAGER_CHAT_ID
from bot.bot_orders import (
    send_order_to_managers,
    handle_order_confirmed,
    handle_order_cancelled_by_manager,
    handle_order_paid,
    handle_order_delivered,
    handle_order_cancelled_by_client,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не установлен в переменных окружения")

bot = Bot(token=TELEGRAM_BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

MAIN_MENU_BUTTON = "Главное меню"


class SearchStates(StatesGroup):
    waiting_for_article = State()
    waiting_for_variant = State()
    showing_results = State()


def main_menu_row():
    return [InlineKeyboardButton(text=MAIN_MENU_BUTTON, callback_data="main_menu")]


def menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[main_menu_row()])


@dp.message(Command("chat_id"))
async def cmd_chat_id(message: Message):
    """Возвращает chat_id текущего чата для настройки MANAGER_CHAT_ID."""
    chat_id = message.chat.id
    chat_type = message.chat.type
    chat_title = message.chat.title or message.chat.first_name or "Неизвестно"

    text = "Информация о чате:\n\n"
    text += f"Название: {chat_title}\n"
    text += f"Тип: {chat_type}\n"
    text += f"Chat ID: `{chat_id}`\n\n"

    if chat_type in ["group", "supergroup"]:
        text += "Это группа.\n"
        text += "Добавьте в .env:\n"
        text += f"`MANAGER_CHAT_ID={chat_id}`\n\n"
        text += "Для групп ID обычно отрицательный."
    elif chat_type == "channel":
        text += "Это канал.\n"
        text += "Добавьте в .env:\n"
        text += f"`MANAGER_CHAT_ID={chat_id}`"
    else:
        text += "Это личный чат. Для менеджеров используйте группу."

    await message.answer(text, parse_mode="Markdown")


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Подобрать запчасти", callback_data="search_parts")],
        [
            InlineKeyboardButton(text="Корзина", callback_data="view_cart"),
            InlineKeyboardButton(text="Мои заказы", callback_data="my_orders"),
        ],
    ])


async def show_main_menu(message_or_callback, user_id: int, state: FSMContext = None, chat_id: int = None):
    """Показывает главное меню и удаляет предыдущие сообщения бота."""
    if chat_id is None:
        if isinstance(message_or_callback, Message):
            chat_id = message_or_callback.chat.id
        elif isinstance(message_or_callback, CallbackQuery):
            chat_id = message_or_callback.message.chat.id
        else:
            chat_id = user_id

    await message_manager.delete_user_messages(bot, user_id, chat_id)

    if state:
        await state.clear()

    keyboard = get_main_menu_keyboard()
    text = "Добро пожаловать в бот для подбора автозапчастей.\n\nВыберите действие:"

    if isinstance(message_or_callback, Message):
        sent_message = await message_or_callback.answer(text, reply_markup=keyboard)
        message_manager.add_message(user_id, sent_message.message_id)
    elif isinstance(message_or_callback, CallbackQuery):
        sent_message = await message_or_callback.message.answer(text, reply_markup=keyboard)
        message_manager.add_message(user_id, sent_message.message_id)
        await message_or_callback.answer()


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await show_main_menu(message, message.from_user.id, state)


@dp.callback_query(F.data == "main_menu")
async def back_to_main_menu(callback: CallbackQuery, state: FSMContext):
    await show_main_menu(callback, callback.from_user.id, state)


@dp.callback_query(F.data == "search_parts")
async def start_search(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(SearchStates.waiting_for_article)
    sent_message = await callback.message.answer(
        "Введите артикул запчасти:",
        reply_markup=menu_keyboard(),
    )
    message_manager.add_message(callback.from_user.id, sent_message.message_id)


@dp.message(SearchStates.waiting_for_article)
async def process_article(message: Message, state: FSMContext):
    article = message.text.strip()

    if not article:
        sent_msg = await message.answer(
            "Артикул не может быть пустым. Попробуйте еще раз:",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(message.from_user.id, sent_msg.message_id)
        return

    try:
        sent_msg = await message.answer(
            "Ищу варианты производителей...",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(message.from_user.id, sent_msg.message_id)

        loop = asyncio.get_event_loop()
        variants = await loop.run_in_executor(ThreadPoolExecutor(), find_variants, article)

        if not variants:
            sent_msg = await message.answer(
                "Варианты не найдены. Попробуйте другой артикул.",
                reply_markup=menu_keyboard(),
            )
            message_manager.add_message(message.from_user.id, sent_msg.message_id)
            await state.clear()
            return

        if len(variants) == 1:
            await state.update_data(article=article, variant=variants[0])
            await get_and_show_results(message, state, article, variants[0])
            return

        await state.update_data(article=article, variants=variants)
        await state.set_state(SearchStates.waiting_for_variant)

        buttons = []
        for idx, variant in enumerate(variants[:10]):
            code = variant.get("code", "N/A")
            manufacturer = variant.get("manufacturer", {}).get("name", "N/A")
            name = variant.get("name", {}).get("name", "N/A")
            buttons.append([InlineKeyboardButton(
                text=f"{idx + 1}. {code} | {manufacturer} | {name[:30]}",
                callback_data=f"select_variant_{idx}",
            )])

        sent_msg = await message.answer(
            f"Найдено {len(variants)} вариантов. Выберите нужный:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        )
        message_manager.add_message(message.from_user.id, sent_msg.message_id)

    except Exception as e:
        logger.error("Ошибка при поиске: %s", e, exc_info=True)
        sent_msg = await message.answer(
            "Произошла ошибка при поиске. Попробуйте позже.",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(message.from_user.id, sent_msg.message_id)
        await state.clear()


@dp.callback_query(F.data.startswith("select_variant_"))
async def select_variant(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    try:
        variant_index = int(callback.data.split("_")[-1])
        data = await state.get_data()
        variants = data.get("variants")
        article = data.get("article")

        if not variants or variant_index >= len(variants):
            sent_msg = await callback.message.answer(
                "Вариант не найден",
                reply_markup=menu_keyboard(),
            )
            message_manager.add_message(callback.from_user.id, sent_msg.message_id)
            await state.clear()
            return

        selected_variant = variants[variant_index]
        await state.update_data(variant=selected_variant)
        await state.set_state(SearchStates.showing_results)

        sent_msg = await callback.message.answer(
            "Ищу предложения от поставщиков...",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(callback.from_user.id, sent_msg.message_id)
        await get_and_show_results(callback.message, state, article, selected_variant)

    except Exception as e:
        logger.error("Ошибка при выборе варианта: %s", e, exc_info=True)
        sent_msg = await callback.message.answer(
            "Произошла ошибка. Попробуйте еще раз.",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(callback.from_user.id, sent_msg.message_id)
        await state.clear()


async def get_and_show_results(message: Message, state: FSMContext, article: str, chosen_variant: Dict[str, Any]):
    """Запрашивает поставщиков и открывает результаты в WebView."""
    try:
        loop = asyncio.get_event_loop()
        executor = ThreadPoolExecutor()

        for_rossko = data_for_rossko(article, chosen_variant)
        ea_task = loop.run_in_executor(executor, main_ea, article, chosen_variant)
        rossko_task = loop.run_in_executor(executor, main_rossko, for_rossko)
        ea, rossko = await asyncio.gather(ea_task, rossko_task)

        merged_results = merge_and_group_offers([ea, rossko])
        user_id = message.from_user.id
        await state.update_data(results=merged_results)
        await state.set_state(SearchStates.showing_results)

        summary = (
            f"Найдены предложения по артикулу: {article}\n\n"
            f"Запрошенный артикул: {len(merged_results.get('requested_article', {}))} брендов\n"
            f"В наличии: {len(merged_results.get('in_stock', {}))} брендов\n"
            f"Под заказ: {len(merged_results.get('awaiting', {}))} брендов\n\n"
        )

        if not WEBVIEW_DOMAIN or not WEBVIEW_DOMAIN.startswith("https://"):
            sent_msg = await message.answer(
                summary
                + "WebView недоступен: требуется HTTPS-домен.\n"
                + f"Serveo: ssh -R 80:localhost:{WEBVIEW_PORT} serveo.net\n"
                + f"Cloudflare: cloudflared tunnel --url http://127.0.0.1:{WEBVIEW_PORT}\n"
                + "Затем укажите WEBVIEW_DOMAIN в .env",
                reply_markup=menu_keyboard(),
            )
            message_manager.add_message(user_id, sent_msg.message_id)
            return

        webapp_url = f"{WEBVIEW_DOMAIN}/webview?user_id={user_id}&session_id={id(state)}"
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="Открыть каталог запчастей",
                web_app=WebAppInfo(url=webapp_url),
            )],
            main_menu_row(),
        ])

        sent_msg = await message.answer(
            summary + "Нажмите кнопку ниже, чтобы открыть каталог:",
            reply_markup=keyboard,
        )
        message_manager.add_message(user_id, sent_msg.message_id)
        cart_manager.save_search_results(user_id, merged_results)

    except Exception as e:
        logger.error("Ошибка при получении результатов: %s", e, exc_info=True)
        sent_msg = await message.answer(
            "Произошла ошибка при получении результатов.",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(message.from_user.id, sent_msg.message_id)


@dp.callback_query(F.data == "view_cart")
async def view_cart(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    cart = cart_manager.get_cart(user_id)

    if not cart or not cart.get("items"):
        sent_msg = await callback.message.answer("Корзина пуста", reply_markup=menu_keyboard())
        message_manager.add_message(user_id, sent_msg.message_id)
        return

    total_items = sum(item.get("quantity", 0) for item in cart["items"])

    if not WEBVIEW_DOMAIN or not WEBVIEW_DOMAIN.startswith("https://"):
        sent_msg = await callback.message.answer(
            f"В корзине: {total_items} товаров\n\n"
            "WebView недоступен: требуется HTTPS-домен.",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(user_id, sent_msg.message_id)
        return

    webapp_url = f"{WEBVIEW_DOMAIN}/cart?user_id={user_id}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Открыть корзину", web_app=WebAppInfo(url=webapp_url))],
        main_menu_row(),
    ])
    sent_msg = await callback.message.answer(
        f"В корзине: {total_items} товаров\n\nНажмите кнопку, чтобы открыть корзину:",
        reply_markup=keyboard,
    )
    message_manager.add_message(user_id, sent_msg.message_id)


async def check_and_send_new_orders():
    """Отправляет менеджерам заказы, которые еще не были доставлены в чат."""
    pending_orders = order_manager.get_pending_orders(not_sent_to_manager=True)
    if not pending_orders:
        return

    for order in pending_orders:
        try:
            user = await bot.get_chat(order["user_id"])
            user_info = {
                "first_name": user.first_name or "",
                "last_name": user.last_name,
                "username": user.username,
            }
            message_id = await send_order_to_managers(bot, order, user_info)
            if message_id:
                order_manager.mark_order_sent_to_manager(order["order_number"], message_id)
            else:
                order_manager.mark_order_sent_to_manager(order["order_number"])
        except Exception as e:
            logger.error("Ошибка при отправке заказа %s менеджерам: %s", order["order_number"], e)


@dp.callback_query(F.data == "my_orders")
async def show_my_orders(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    orders = order_manager.get_user_orders(user_id)

    if not orders:
        sent_msg = await callback.message.answer(
            "У вас пока нет заказов.\n\nВыполните поиск и оформите заказ через корзину.",
            reply_markup=menu_keyboard(),
        )
        message_manager.add_message(user_id, sent_msg.message_id)
        return

    status_text = {
        "pending": "Ожидает подтверждения",
        "confirmed": "Подтвержден",
        "paid": "Оплачен",
        "delivered": "Доставлен",
        "cancelled": "Отменен",
    }

    for order in orders[:10]:
        status = status_text.get(order["status"], order["status"])
        text = (
            f"Заказ {order['order_number']}\n"
            f"Статус: {status}\n"
            f"Сумма: {order['total_price']:.2f} руб.\n"
            f"Товаров: {len(order['items'])}\n"
            f"Дата: {order['created_at'][:10]}"
        )

        if order["status"] in ["pending", "confirmed"]:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="Отменить заказ",
                    callback_data=f"cancel_order_{order['order_number']}",
                )],
                main_menu_row(),
            ])
        else:
            keyboard = menu_keyboard()

        sent_msg = await callback.message.answer(text, reply_markup=keyboard)
        message_manager.add_message(user_id, sent_msg.message_id)


@dp.callback_query(F.data.startswith("cancel_order_"))
async def cancel_order_by_client(callback: CallbackQuery, state: FSMContext):
    order_number = callback.data.replace("cancel_order_", "")
    user_id = callback.from_user.id

    order = order_manager.get_order(order_number)
    if not order or order["user_id"] != user_id:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    if order["status"] not in ["pending", "confirmed"]:
        await callback.answer("Этот заказ нельзя отменить", show_alert=True)
        return

    await handle_order_cancelled_by_client(bot, order_number, user_id)
    await callback.answer("Заказ отменен")
    await show_main_menu(callback, user_id, state)


@dp.callback_query(F.data.startswith("order_confirm_"))
async def confirm_order_by_manager(callback: CallbackQuery):
    if not MANAGER_CHAT_ID or callback.message.chat.id != MANAGER_CHAT_ID:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return

    order_number = callback.data.replace("order_confirm_", "")
    order = order_manager.get_order(order_number)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    await handle_order_confirmed(bot, order_number, order["user_id"])
    await callback.answer("Заказ подтвержден")


@dp.callback_query(F.data.startswith("order_cancel_"))
async def cancel_order_by_manager(callback: CallbackQuery):
    if not MANAGER_CHAT_ID or callback.message.chat.id != MANAGER_CHAT_ID:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return

    order_number = callback.data.replace("order_cancel_", "")
    order = order_manager.get_order(order_number)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    await handle_order_cancelled_by_manager(bot, order_number, order["user_id"])
    await callback.answer("Заказ отменен")


@dp.callback_query(F.data.startswith("order_paid_"))
async def mark_order_as_paid(callback: CallbackQuery, state: FSMContext):
    order_number = callback.data.replace("order_paid_", "")
    user_id = callback.from_user.id

    order = order_manager.get_order(order_number)
    if not order or order["user_id"] != user_id:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    await handle_order_paid(bot, order_number, user_id)
    await callback.answer("Оплата подтверждена")

    sent_message = await callback.message.answer(
        "Спасибо. Оплата подтверждена. Ожидайте поступления товара.",
        reply_markup=menu_keyboard(),
    )
    message_manager.add_message(user_id, sent_message.message_id)


@dp.callback_query(F.data.startswith("order_delivered_"))
async def mark_order_as_delivered(callback: CallbackQuery):
    if not MANAGER_CHAT_ID or callback.message.chat.id != MANAGER_CHAT_ID:
        await callback.answer("У вас нет прав для этого действия", show_alert=True)
        return

    order_number = callback.data.replace("order_delivered_", "")
    order = order_manager.get_order(order_number)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    delivery_address = "Уточните адрес у менеджера"
    await handle_order_delivered(bot, order_number, order["user_id"], delivery_address)
    await callback.answer("Заказ отмечен как доставленный")


async def main():
    logger.info("Запуск бота")

    try:
        await check_and_send_new_orders()
    except Exception as e:
        logger.error("Ошибка при проверке новых заказов: %s", e)

    async def periodic_check():
        while True:
            await asyncio.sleep(60)
            try:
                await check_and_send_new_orders()
            except Exception as e:
                logger.error("Ошибка при периодической проверке заказов: %s", e)

    asyncio.create_task(periodic_check())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
