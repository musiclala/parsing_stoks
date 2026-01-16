import time
import requests
from datetime import datetime, timedelta
from get_store_ids import get_store_ids

class EuroAutoAPI:
    def __init__(self, login: str, password: str):
        self.base_url = "https://whls.euroauto.ru/api"
        self.login = login
        self.password = password
        self.token = None
        self.expires = 0

    def _auth(self):
        url = f"{self.base_url}/auth"
        payload = {"login": self.login, "password": self.password}
        headers = {"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"}
        response = requests.post(url, data=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        self.token = data["data"]["token"]
        self.expires = data["data"]["expires"]

    def _check_token(self):
        if not self.token or time.time() > self.expires - 60:
            print("🔄 Токен отсутствует или просрочен. Авторизуемся...")
            self._auth()

    def _headers(self):
        self._check_token()
        return {"Authorization": f"Bearer {self.token}"}

    def find_manufacturers_by_article(self, code: str):
        url = f"{self.base_url}/products/manufacturers/codes"
        response = requests.get(url, headers=self._headers(), params={"code": code})
        response.raise_for_status()
        return response.json().get("data", [])

    def get_offers(self, manufacturer_id: str, article: str, input_article: str = None, brand_name: str = "") -> dict:
        url = f"{self.base_url}/offers/products/manufacturers/{manufacturer_id}/new"

        try:
            store_ids = get_store_ids()
        except Exception as e:
            print(f"⚠️ Ошибка получения store_ids: {e}")
            store_ids = [1393, 1467, 1560, 2170, 12575]

        def parse(raw_data):
            products = raw_data["data"].get("products", {})
            manufacturer_codes = raw_data["data"].get("manufacturer_codes", {})
            offers = raw_data["data"].get("offers", [])
            stores = raw_data["data"].get("stores", {})

            grouped = {}
            for offer in offers:
                grouped.setdefault(offer["product_id"], []).append(offer)

            results = []
            for pid, offer_list in grouped.items():
                product = products.get(pid)
                if not product:
                    continue
                mfr_code = product.get("manufacturer_code")
                mfr_data = manufacturer_codes.get(mfr_code, {})
                manufacturer = mfr_data.get("manufacturer", {})
                code = mfr_data.get("code")
                media = mfr_data.get("media", {})
                image = media.get("images", [{}])[0].get("url")

                for offer in offer_list:
                    store = stores.get(str(offer["store_id"]), {})
                    address = store.get("address", "").lower()
                    name = store.get("name", "").lower()

                    if "арх" in address or "арх" in name:
                        priority = 0
                    elif "1-й верхний пер" in address:
                        priority = 1
                    else:
                        priority = 2

                    eta = self._get_eta(priority)

                    results.append({
                        "supplier": "ea",
                        "is_original": mfr_code == input_article,
                        "article": mfr_code,
                        "code": code,
                        "brand": manufacturer.get("name"),
                        "name": product["name"]["name"],
                        "quantity": offer["quantity"],
                        "price": offer["price"],
                        "store_name": store.get("name"),
                        "store_address": store.get("address"),
                        "comment": product.get("comment"),
                        "image": image,
                        "delivery": str(eta),
                        "offer_id": offer["id"],
                        "priority": priority
                    })
            return results

        # 🔹 В наличии
        response_1 = requests.get(url, headers=self._headers(), params={
            "code": article,
            "store_id[]": store_ids,
            "replacements": 'true',
            "limit": 101
        })
        response_1.raise_for_status()
        offers_in_stock = parse(response_1.json())

        # 🔹 Под заказ
        response_2 = requests.get(url, headers=self._headers(), params={
            "code": article,
            "delivery_id[]": ['1-100-0'],
            "replacements": 'true',
            "limit": 101
        })
        response_2.raise_for_status()
        print(response_2.json())
        offers_awaiting_all = parse(response_2.json())



        # 🔹 Функция сравнения артикулов
        def is_requested_article(o):
            return o["code"].strip().lower() == str(input_article).strip().lower()

        # 🔹 Выделяем оригинальные офферы
        requested_article_offers = [
            o for o in offers_in_stock + offers_awaiting_all if is_requested_article(o)
        ]

        # 🔹 Удаляем оригиналы из обоих списков
        offers_in_stock = [o for o in offers_in_stock if not is_requested_article(o)]
        offers_awaiting_all = [o for o in offers_awaiting_all if not is_requested_article(o)]

        # Исключаем дубликаты
        in_stock_keys = {(o["article"], o["store_name"], o["price"]) for o in offers_in_stock}
        offers_awaiting = [
            o for o in offers_awaiting_all
            if (o["article"], o["store_name"], o["price"]) not in in_stock_keys
        ]

        # Дедупликация и сортировка
        # deduped_in_stock = self._sort_offers(self._deduplicate(offers_in_stock), input_article)
        # deduped_awaiting = self._sort_offers(self._deduplicate(offers_awaiting), input_article)
        deduped_in_stock = self._sort_offers(offers_in_stock, input_article)
        deduped_awaiting = self._sort_offers(offers_awaiting, input_article)
        print(len(deduped_in_stock), len(deduped_awaiting))

        return {
            "query": f"{input_article} {brand_name}".strip(),
            "requested_article": self._sort_offers(requested_article_offers, input_article),
            "in_stock": deduped_in_stock,
            "awaiting": deduped_awaiting
        }

    def _deduplicate(self, offers: list) -> list:
        best = {}
        for offer in offers:
            key = (offer["article"], offer["brand"])
            current = best.get(key)

            # если нет в best — добавляем
            if current is None:
                best[key] = offer
            else:
                # выбираем:
                # 1. сначала по цене
                # 2. если цена равна — по приоритету
                if (
                        offer["price"] < current["price"]
                        or (offer["price"] == current["price"] and offer["priority"] < current["priority"])
                ):
                    best[key] = offer

        return list(best.values())

    def _sort_offers(self, offers: list, input_article: str) -> list:
        def sort_key(o):
            # 0 — если точно совпадает артикул, 1 — всё остальное
            is_requested_article = 0 if o["article"] == input_article else 1
            return (is_requested_article, o["priority"], o["price"])

        return sorted(offers, key=sort_key)

    def _get_eta(self, priority: int) -> datetime:
        now = datetime.now()
        weekday = now.weekday()
        hour = now.hour
        work_hours = {0: (10, 19), 1: (10, 19), 2: (10, 19), 3: (10, 19), 4: (10, 19), 5: (11, 17), 6: None}

        def next_work_day(start=now, days=1):
            date = start
            added = 0
            while added < days:
                date += timedelta(days=1)
                if work_hours.get(date.weekday()):
                    added += 1
            return date

        if priority == 0:
            schedule = work_hours.get(weekday)
            if not schedule:
                day = next_work_day()
                return day.replace(hour=work_hours[day.weekday()][0] + 3, minute=0)
            eta = now + timedelta(hours=3)
            if eta.hour >= schedule[1]:
                day = next_work_day()
                return day.replace(hour=work_hours[day.weekday()][0] + 3, minute=0)
            elif eta.hour < schedule[0]:
                return now.replace(hour=schedule[0] + 3, minute=0)
            return eta.replace(second=0, microsecond=0)

        elif priority == 1:
            if work_hours.get(weekday) and hour < work_hours[weekday][1]:
                day = next_work_day()
            else:
                day = next_work_day(days=2)
            return day.replace(hour=18, minute=0)

        return next_work_day(days=2).replace(hour=10, minute=0)