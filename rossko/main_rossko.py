import json
import logging
from zeep import Client
from zeep.transports import Transport
from zeep.helpers import serialize_object
from core.config import (
    ROSSKO_KEY1, ROSSKO_KEY2, ROSSKO_DELIVERY_ID, 
    ROSSKO_ADDRESS_ID, ROSSKO_WSDL_URL
)

logger = logging.getLogger(__name__)
client = Client(wsdl=ROSSKO_WSDL_URL, transport=Transport(timeout=10))

def search_by_guid(guid: str):
    params = {
        'KEY1': ROSSKO_KEY1,
        'KEY2': ROSSKO_KEY2,
        'text': guid,
        'delivery_id': ROSSKO_DELIVERY_ID,
        'address_id': ROSSKO_ADDRESS_ID,
    }

    try:
        response = client.service.GetSearch(**params)
        return serialize_object(response)
    except Exception as e:
        print(f'❌ Ошибка по guid "{guid}": {e}')
        return None

def search_parts(query_text: str):
    params = {
        'KEY1': ROSSKO_KEY1,
        'KEY2': ROSSKO_KEY2,
        'text': query_text,
        'delivery_id': ROSSKO_DELIVERY_ID,
        'address_id': ROSSKO_ADDRESS_ID,
    }

    try:
        response = client.service.GetSearch(**params)
        return serialize_object(response)
    except Exception as e:
        print(f'❌ Ошибка по "{query_text}": {e}')
        return None

def normalize_to_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]

def parse_partslist(data, input_partnumber):
    """Парсит список деталей из ответа API Rossko."""
    if not data:
        return []
    
    raw_parts = normalize_to_list(data.get("Part") if data else [])
    if not raw_parts:
        return []
    
    result = []

    for part in raw_parts:
        if not part or not isinstance(part, dict):
            continue
        
        # Безопасно получаем поля
        brand = part.get("brand", "")
        partnumber = part.get("partnumber", "")
        name = part.get("name", "")
        guid = part.get("guid", "")
        
        if not partnumber or not guid:
            continue
            
        main = {
            "brand": brand,
            "partnumber": partnumber,
            "name": name,
            "guid": guid,
            "is_original": partnumber.lower() == input_partnumber.lower(),
            "stocks": [],
        }

        # безопасно обрабатываем stocks
        part_stocks = part.get("stocks", {})
        if part_stocks:
            for stock in normalize_to_list(part_stocks.get("stock", [])):
                if not stock or not isinstance(stock, dict):
                    continue
                try:
                    main["stocks"].append({
                        "id": stock.get("id", ""),
                        "price": float(stock.get("price", 0)),
                        "count": int(stock.get("count", 0)),
                        "delivery": int(stock.get("delivery", 0)),
                        "description": stock.get("description", ""),
                        "deliveryStart": stock.get("deliveryStart"),
                        "stock_id": stock.get("id", ""),
                    })
                except (ValueError, TypeError):
                    continue

        result.append(main)

        crosses_data = part.get("crosses", {})
        if crosses_data:
            for cross in normalize_to_list(crosses_data.get("Part", [])):
                if not cross or not isinstance(cross, dict):
                    continue
                
                cross_brand = cross.get("brand", "")
                cross_partnumber = cross.get("partnumber", "")
                cross_name = cross.get("name", "")
                cross_guid = cross.get("guid", "")
                
                if not cross_partnumber or not cross_guid:
                    continue
                
                cross_item = {
                    "brand": cross_brand,
                    "partnumber": cross_partnumber,
                    "name": cross_name,
                    "guid": cross_guid,
                    "is_original": False,
                    "stocks": [],
                }

                cross_stocks = cross.get("stocks", {})
                if cross_stocks:
                    for stock in normalize_to_list(cross_stocks.get("stock", [])):
                        if not stock or not isinstance(stock, dict):
                            continue
                        try:
                            cross_item["stocks"].append({
                                "id": stock.get("id", ""),
                                "price": float(stock.get("price", 0)),
                                "count": int(stock.get("count", 0)),
                                "delivery": int(stock.get("delivery", 0)),
                                "description": stock.get("description", ""),
                                "deliveryStart": stock.get("deliveryStart"),
                                "stock_id": stock.get("id", ""),
                            })
                        except (ValueError, TypeError):
                            continue

                result.append(cross_item)

    return result


from utils.delivery_calculator import calculate_delivery_time
from utils.delivery_formatter import format_delivery_date

def normalize_article_only(text: str) -> str:
    """Нормализует артикул для сравнения: убирает дефисы, пробелы, приводит к lowercase"""
    if not text:
        return ""
    # Убираем все пробелы и дефисы, приводим к lowercase
    # Это нужно для сравнения "310 950" с "310950"
    article = text.replace("-", "").replace(" ", "").lower()
    return article

def process_query(query):
    """Обрабатывает запрос к API Rossko и возвращает структурированные данные."""
    logger.debug(f"🔍 Rossko: Начинаю поиск по запросу: {query}")
    raw_initial = search_parts(query)
    if not raw_initial or "PartsList" not in raw_initial:
        logger.warning(f"⚠️ Rossko: Пустой ответ или нет PartsList для запроса: {query}")
        return {
            "query": query,
            "requested_article": [],
            "in_stock": [],
            "awaiting": []
        }

    # Находим первый оригинальный Part
    try:
        parts_list_data = raw_initial.get("PartsList")
        if not parts_list_data:
            return {
                "query": query,
                "requested_article": [],
                "in_stock": [],
                "awaiting": []
            }
        parts = normalize_to_list(parts_list_data.get("Part"))
        if not parts:
            return {
                "query": query,
                "requested_article": [],
                "in_stock": [],
                "awaiting": []
            }
    except (AttributeError, KeyError, TypeError) as e:
        return {
            "query": query,
            "requested_article": [],
            "in_stock": [],
            "awaiting": []
        }

    # Безопасно получаем main_part
    try:
        main_part = next((p for p in parts if p.get("partnumber", "").lower() == query.lower()), parts[0] if parts else None)
        if not main_part or "guid" not in main_part:
            return {
                "query": query,
                "requested_article": [],
                "in_stock": [],
                "awaiting": []
            }
        guid = main_part["guid"]
    except (KeyError, TypeError, StopIteration):
        return {
            "query": query,
            "requested_article": [],
            "in_stock": [],
            "awaiting": []
        }

    # Второй запрос по guid
    raw = search_by_guid(guid)
    if not raw or "PartsList" not in raw:
        return {
            "query": query,
            "requested_article": [],
            "in_stock": [],
            "awaiting": []
        }

    # Безопасно парсим данные
    try:
        parts_list_data = raw.get("PartsList")
        if not parts_list_data:
            logger.warning(f"⚠️ Rossko: Нет PartsList в ответе по guid: {guid}")
            return {
                "query": query,
                "requested_article": [],
                "in_stock": [],
                "awaiting": []
            }
        # Передаем только артикул без бренда для правильного сравнения
        # query может быть "12345 MANN", нужно взять только "12345"
        article_only = query.split()[0] if query.split() else query
        logger.debug(f"🔍 Rossko: Ищу артикул: {article_only} (из запроса: {query})")
        
        # В parse_partslist передаем article_only для правильного определения is_original
        structured = parse_partslist(parts_list_data, article_only)
        logger.debug(f"📦 Rossko: Найдено {len(structured)} деталей")
        
        groups = format_for_output(structured, article_only)
        logger.info(f"✅ Rossko: Обработано - requested: {len(groups['requested_article'])}, in_stock: {len(groups['in_stock'])}, awaiting: {len(groups['awaiting'])}")
        return {
            "query": query,
            "guid": guid,
            **groups
        }
    except (AttributeError, KeyError, TypeError) as e:
        logger.error(f"❌ Rossko: Ошибка при парсинге данных: {e}", exc_info=True)
        return {
            "query": query,
            "requested_article": [],
            "in_stock": [],
            "awaiting": []
        }


def format_for_output(structured_parts, original_code: str):
    """Форматирует структурированные данные для вывода"""
    from datetime import datetime, date
    
    # Нормализуем оригинальный код для сравнения (берем только артикул, без бренда)
    # original_code может быть "12345 MANN", нужно взять только "12345"
    normalized_original = normalize_article_only(original_code)
    in_stock = []
    awaiting = []
    requested_article = []
    
    today = date.today()

    for part in structured_parts:
        if not part.get("stocks"):
            continue
            
        for stock in part["stocks"]:
            # Определяем priority и "в наличии"
            # В Rossko API: delivery == 0 означает "в наличии" (0 дней доставки)
            is_in_stock = stock["delivery"] == 0
            
            if stock["delivery"] == 0:
                priority = 0
            elif stock["delivery"] <= 1:
                priority = 1
            else:
                priority = 2

            delivery_date = calculate_delivery_time(priority)

            item = {
                "supplier": "rossko",
                "is_original": part["is_original"],
                "article": None,
                "code": part["partnumber"],
                "brand": part["brand"],
                "name": part["name"],
                "quantity": stock["count"],
                "price": int(stock["price"]),
                "store_name": None,
                "store_address": None,
                "comment": None,
                "image": None,
                "delivery": format_delivery_date(delivery_date),
                "stock_id": stock['stock_id'],
                "priority": priority,
            }

            # Сравниваем нормализованные артикулы для определения запрошенного артикула
            normalized_partnumber = normalize_article_only(part["partnumber"])
            logger.debug(f"🔍 Сравнение: partnumber='{part['partnumber']}' (нормализован: '{normalized_partnumber}') == original='{original_code}' (нормализован: '{normalized_original}')")
            if normalized_partnumber == normalized_original:
                requested_article.append(item)
                logger.debug(f"✅ Найден запрошенный артикул: {part['partnumber']}")

            # В "в наличии" только если delivery == 0 (в наличии на складе)
            if is_in_stock:
                in_stock.append(item)
            else:
                awaiting.append(item)

    # Сортировки
    in_stock.sort(key=lambda x: (not x["is_original"], x["price"]))
    awaiting.sort(key=lambda x: (not x["is_original"], x["priority"], x["price"]))
    requested_article.sort(key=lambda x: (x["priority"], x["price"]))

    return {
        "requested_article": requested_article,
        "in_stock": in_stock,
        "awaiting": awaiting
    }


def main(query):
    """Основная функция для получения данных от Rossko."""
    result = process_query(query)
    return result