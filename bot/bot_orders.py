"""Обработчики заказов для бота."""

import logging
from typing import Dict, Any, Tuple, Optional

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from core.orders import order_manager
from core.message_manager import message_manager
from core.config import MANAGER_CHAT_ID, PAYMENT_DETAILS

logger = logging.getLogger(__name__)


def format_order_message(
    order: Dict[str, Any],
    user_info: Optional[Dict[str, Any]] = None,
    status_info: Optional[str] = None,
) -> Tuple[str, Optional[InlineKeyboardMarkup]]:
    """Формирует текст сообщения о заказе и клавиатуру по статусу."""
    header = status_info or "Новый заказ"

    if user_info:
        user_name = user_info.get("first_name", "")
        if user_info.get("last_name"):
            user_name += f" {user_info['last_name']}"
        if user_info.get("username"):
            user_name += f" (@{user_info['username']})"
        client_info = f"Клиент: {user_name} (ID: {order['user_id']})\n"
    else:
        client_info = f"Клиент ID: {order['user_id']}\n"

    message_text = f"{header}\n\n"
    message_text += f"Номер заказа: {order['order_number']}\n"
    message_text += client_info
    message_text += f"Сумма: {order['total_price']:.2f} руб.\n"
    message_text += f"Дата: {order['created_at']}\n\n"
    message_text += "Товары:\n"

    for idx, item in enumerate(order["items"], 1):
        message_text += f"\n{idx}. {item.get('name', 'N/A')}\n"
        message_text += f"   Артикул: {item.get('code') or item.get('article', 'N/A')}\n"
        message_text += f"   Бренд: {item.get('brand', 'N/A')}\n"
        message_text += f"   Поставщик: {item.get('supplier', 'N/A').upper()}\n"
        message_text += f"   Склад: {item.get('store_name', 'N/A')}\n"
        message_text += f"   Цена: {item.get('price', 0)} руб.\n"
        message_text += f"   Количество: {item.get('quantity', 1)} шт.\n"
        message_text += f"   Итого: {item.get('price', 0) * item.get('quantity', 1)} руб.\n"

    order_number = order["order_number"]
    status = order.get("status", "pending")

    if status == "pending":
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Подтвердить заказ", callback_data=f"order_confirm_{order_number}"),
            InlineKeyboardButton(text="Отменить заказ", callback_data=f"order_cancel_{order_number}"),
        ]])
    elif status == "confirmed":
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Отменить заказ", callback_data=f"order_cancel_{order_number}"),
        ]])
    elif status == "paid":
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Товар пришел", callback_data=f"order_delivered_{order_number}"),
            InlineKeyboardButton(text="Отменить заказ", callback_data=f"order_cancel_{order_number}"),
        ]])
    else:
        keyboard = None

    return message_text, keyboard


async def send_order_to_managers(bot: Bot, order: Dict[str, Any], user_info: Dict[str, Any]):
    """Отправляет заказ в менеджерский чат."""
    if not MANAGER_CHAT_ID:
        logger.warning("MANAGER_CHAT_ID не установлен, заказ не отправлен менеджерам")
        return None

    message_text, keyboard = format_order_message(order, user_info)

    try:
        message = await bot.send_message(
            MANAGER_CHAT_ID,
            message_text,
            reply_markup=keyboard,
        )
        return message.message_id
    except Exception as e:
        logger.error("Ошибка при отправке заказа менеджерам: %s", e, exc_info=True)
        return None


async def _get_user_info(bot: Bot, user_id: int) -> Optional[Dict[str, Any]]:
    try:
        user = await bot.get_chat(user_id)
        return {
            "first_name": user.first_name or "",
            "last_name": user.last_name,
            "username": user.username,
        }
    except Exception:
        return None


async def update_order_message_in_manager_chat(
    bot: Bot,
    order: Dict[str, Any],
    status_info: str,
    user_info: Dict[str, Any] = None,
):
    """Обновляет сообщение о заказе в менеджерском чате."""
    if not MANAGER_CHAT_ID:
        return

    manager_message_id = order.get("manager_message_id")
    if not manager_message_id:
        message_id = await send_order_to_managers(bot, order, user_info)
        if message_id:
            order_manager.mark_order_sent_to_manager(order["order_number"], message_id)
        return

    try:
        message_text, keyboard = format_order_message(order, user_info, status_info)
        await bot.edit_message_text(
            chat_id=MANAGER_CHAT_ID,
            message_id=manager_message_id,
            text=message_text,
            reply_markup=keyboard,
        )
    except Exception as e:
        logger.error("Ошибка при обновлении сообщения о заказе: %s", e)
        message_id = await send_order_to_managers(bot, order, user_info)
        if message_id:
            order_manager.mark_order_sent_to_manager(order["order_number"], message_id)


def _client_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Главное меню", callback_data="main_menu")]
    ])


async def handle_order_confirmed(bot: Bot, order_number: str, user_id: int):
    """Подтверждает заказ и отправляет клиенту реквизиты оплаты."""
    order = order_manager.get_order(order_number)
    if not order:
        return

    order_manager.update_order_status(order_number, "confirmed")
    order = order_manager.get_order(order_number)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Оплачено", callback_data=f"order_paid_{order_number}"),
        InlineKeyboardButton(text="Отменить заказ", callback_data=f"cancel_order_{order_number}"),
    ]])

    sent_message = await bot.send_message(
        user_id,
        f"Ваш заказ подтвержден.\n\n"
        f"Номер заказа: {order_number}\n"
        f"Сумма: {order['total_price']:.2f} руб.\n\n"
        f"{PAYMENT_DETAILS}\n\n"
        f"После оплаты нажмите кнопку ниже.",
        reply_markup=keyboard,
    )
    message_manager.add_message(user_id, sent_message.message_id)

    user_info = await _get_user_info(bot, user_id)
    await update_order_message_in_manager_chat(
        bot,
        order,
        "Заказ подтвержден менеджером",
        user_info,
    )


async def handle_order_cancelled_by_manager(bot: Bot, order_number: str, user_id: int):
    """Отменяет заказ по решению менеджера."""
    order = order_manager.get_order(order_number)
    if not order:
        return

    order_manager.update_order_status(
        order_number,
        "cancelled",
        cancelled_by="manager",
        cancelled_reason="Отменен менеджером",
    )
    order = order_manager.get_order(order_number)

    sent_message = await bot.send_message(
        user_id,
        f"Ваш заказ отменен.\n\n"
        f"Номер заказа: {order_number}\n"
        f"Сумма: {order['total_price']:.2f} руб.\n\n"
        f"Заказ был отменен менеджером.",
        reply_markup=_client_menu_keyboard(),
    )
    message_manager.add_message(user_id, sent_message.message_id)

    user_info = await _get_user_info(bot, user_id)
    await update_order_message_in_manager_chat(
        bot,
        order,
        "Заказ отменен менеджером",
        user_info,
    )


async def handle_order_paid(bot: Bot, order_number: str, user_id: int):
    """Отмечает заказ как оплаченный."""
    order = order_manager.get_order(order_number)
    if not order:
        return

    order_manager.update_order_status(order_number, "paid")
    order = order_manager.get_order(order_number)

    user_info = await _get_user_info(bot, user_id)
    await update_order_message_in_manager_chat(
        bot,
        order,
        "Заказ оплачен",
        user_info,
    )


async def handle_order_delivered(
    bot: Bot,
    order_number: str,
    user_id: int,
    delivery_address: str = None,
):
    """Отмечает заказ как доставленный и уведомляет клиента."""
    order = order_manager.get_order(order_number)
    if not order:
        return

    order_manager.update_order_status(order_number, "delivered")

    if delivery_address:
        order_manager.set_delivery_info(order_number, "", delivery_address)

    order = order_manager.get_order(order_number)
    address = delivery_address or "Уточните адрес у менеджера"

    sent_message = await bot.send_message(
        user_id,
        f"Товар поступил.\n\n"
        f"Номер заказа: {order_number}\n"
        f"Сумма: {order['total_price']:.2f} руб.\n\n"
        f"Адрес получения: {address}\n\n"
        f"Можете забирать товар.",
        reply_markup=_client_menu_keyboard(),
    )
    message_manager.add_message(user_id, sent_message.message_id)

    user_info = await _get_user_info(bot, user_id)
    await update_order_message_in_manager_chat(
        bot,
        order,
        "Заказ доставлен клиенту",
        user_info,
    )


async def handle_order_cancelled_by_client(bot: Bot, order_number: str, user_id: int):
    """Отменяет заказ по запросу клиента."""
    order = order_manager.get_order(order_number)
    if not order:
        return

    order_manager.update_order_status(
        order_number,
        "cancelled",
        cancelled_by="client",
        cancelled_reason="Отменен клиентом",
    )
    order = order_manager.get_order(order_number)

    user_info = await _get_user_info(bot, user_id)
    await update_order_message_in_manager_chat(
        bot,
        order,
        "Заказ отменен клиентом",
        user_info,
    )
