import requests
import time

LOGIN = "rakitinmv"
PASSWORD = "Pfdnhfcnfytnkexit321"
BASE_URL = "https://whls.euroauto.ru/api"

class EuroAutoAPI:
    def __init__(self, login, password):
        self.login = login
        self.password = password
        self.token = None
        self.expires = 0

    def _auth(self):
        url = f"{BASE_URL}/auth"
        payload = {"login": self.login, "password": self.password}
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        response = requests.post(url, data=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        self.token = data["data"]["token"]
        self.expires = data["data"]["expires"]

    def _headers(self):
        if not self.token or time.time() > self.expires - 60:
            print("🔐 Авторизация...")
            self._auth()
        return {"Authorization": f"Bearer {self.token}"}

    def get_all_stores(self):
        url = f"{BASE_URL}/stores"
        response = requests.get(url, headers=self._headers())
        response.raise_for_status()
        return response.json().get('data', {}).get("stores", [])

# 🆔 1-100-0 | 📛 Доставка с ЦС
# ------------------------------------------------------------
# 🆔 1-101-0 | 📛 Доставка с подразделений
# ------------------------------------------------------------
# 🆔 0-101-0 | 📛 Самовывоз с подразделений
# ------------------------------------------------------------
# 🆔 1-102-0 | 📛 Доставка с ЦС подзаказного товара
# ------------------------------------------------------------

def get_store_ids():
    api = EuroAutoAPI(LOGIN, PASSWORD)
    stores = api.get_all_stores()

    store_ids = []
    for store in stores:
        address = store.get("address", "").lower()
        name = store.get("name", "").lower()
        #('архангельск (склад)' in address)("архангельск" in address and "склад" in address)
        if ("верхний пер" in address and "12" in address) or ('архангельск (склад)' in name):
            store_ids.append(int(store.get("id", "❓")))

    return store_ids
