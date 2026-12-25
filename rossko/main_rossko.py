import logging

from zeep import Client
from zeep.helpers import serialize_object
from zeep.transports import Transport

from core.config import (
    ROSSKO_KEY1,
    ROSSKO_KEY2,
    ROSSKO_DELIVERY_ID,
    ROSSKO_ADDRESS_ID,
    ROSSKO_WSDL_URL,
)
from utils.delivery_calculator import calculate_delivery_time
from utils.delivery_formatter import format_delivery_date

logger = logging.getLogger(__name__)
client = Client(wsdl=ROSSKO_WSDL_URL, transport=Transport(timeout=10))


def search_by_guid(guid: str):
    params = {
        "KEY1": ROSSKO_KEY1,
        "KEY2": ROSSKO_KEY2,
        "text": guid,
        "delivery_id": ROSSKO_DELIVERY_ID,
        "address_id": ROSSKO_ADDRESS_ID,
    }

    try:
        response = client.service.GetSearch(**params)
        return serialize_object(response)
    except Exception as e:
        print(f'Ошибка поиска Rossko по guid "{guid}": {e}')
        return None


def search_parts(query_text: str):
    params = {
        "KEY1": ROSSKO_KEY1,
        "KEY2": ROSSKO_KEY2,
        "text": query_text,
        "delivery_id": ROSSKO_DELIVERY_ID,
        "address_id": ROSSKO_ADDRESS_ID,
    }

    try:
        response = client.service.GetSearch(**params)
        return serialize_object(response)
    except Exception as e:
        print(f'Ошибка поиска Rossko по запросу "{query_text}": {e}')
        return None


def normalize_to_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def parse_partslist(data, input_partnumber):
    """Разбирает список деталей из ответа API Rossko."""
    if not data:
        return []

    raw_parts = normalize_to_list(data.get("Part") if data else [])
    if not raw_parts:
        return []

    result = []

    for part in raw_parts:
        if not part or not isinstance(part, dict):
            continue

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


def normalize_article_only(text: str) -> str:
    """Убирает пробелы и дефисы, чтобы сравнивать артикулы вида '310 950' и '310950'."""
    if not text:
        return ""
    return text.replace("-", "").replace(" ", "").lower()


def _empty_result(query):
    return {
        "query": query,
        "requested_article": [],
        "in_stock": [],
        "awaiting": [],
    }


def process_query(query):
    """Запрашивает Rossko и возвращает структурированные предложения."""
    logger.debug("Rossko: поиск по запросу %s", query)
    raw_initial = search_parts(query)
    if not raw_initial or "PartsList" not in raw_initial:
        logger.warning("Rossko: пустой ответ или нет PartsList для запроса %s", query)
        return _empty_result(query)

    try:
        parts_list_data = raw_initial.get("PartsList")
        if not parts_list_data:
            return _empty_result(query)
        parts = normalize_to_list(parts_list_data.get("Part"))
        if not parts:
            return _empty_result(query)
    except (AttributeError, KeyError, TypeError):
        return _empty_result(query)

    try:
        main_part = next(
            (part for part in parts if part.get("partnumber", "").lower() == query.lower()),
            parts[0] if parts else None,
        )
        if not main_part or "guid" not in main_part:
            return _empty_result(query)
        guid = main_part["guid"]
    except (KeyError, TypeError, StopIteration):
        return _empty_result(query)

    raw = search_by_guid(guid)
    if not raw or "PartsList" not in raw:
        return _empty_result(query)

    try:
        parts_list_data = raw.get("PartsList")
        if not parts_list_data:
            logger.warning("Rossko: нет PartsList в ответе по guid %s", guid)
            return _empty_result(query)

        # query может содержать бренд, для сравнения нужен только артикул.
        article_only = query.split()[0] if query.split() else query
        structured = parse_partslist(parts_list_data, article_only)
        groups = format_for_output(structured, article_only)
        logger.info(
            "Rossko: requested=%s, in_stock=%s, awaiting=%s",
            len(groups["requested_article"]),
            len(groups["in_stock"]),
            len(groups["awaiting"]),
        )
        return {
            "query": query,
            "guid": guid,
            **groups,
        }
    except (AttributeError, KeyError, TypeError) as e:
        logger.error("Rossko: ошибка при разборе данных: %s", e, exc_info=True)
        return _empty_result(query)


def format_for_output(structured_parts, original_code: str):
    """Готовит предложения Rossko к общему формату выдачи."""
    normalized_original = normalize_article_only(original_code)
    in_stock = []
    awaiting = []
    requested_article = []

    for part in structured_parts:
        if not part.get("stocks"):
            continue

        for stock in part["stocks"]:
            # В API Rossko delivery == 0 означает наличие на складе.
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
                "stock_id": stock["stock_id"],
                "priority": priority,
            }

            if normalize_article_only(part["partnumber"]) == normalized_original:
                requested_article.append(item)

            if is_in_stock:
                in_stock.append(item)
            else:
                awaiting.append(item)

    in_stock.sort(key=lambda item: (not item["is_original"], item["price"]))
    awaiting.sort(key=lambda item: (not item["is_original"], item["priority"], item["price"]))
    requested_article.sort(key=lambda item: (item["priority"], item["price"]))

    return {
        "requested_article": requested_article,
        "in_stock": in_stock,
        "awaiting": awaiting,
    }


def main(query):
    """Возвращает предложения Rossko по запросу."""
    return process_query(query)
