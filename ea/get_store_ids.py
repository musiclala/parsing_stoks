from core.config import EA_LOGIN, EA_PASSWORD

# 🆔 1-100-0 | 📛 Доставка с ЦС
# ------------------------------------------------------------
# 🆔 1-101-0 | 📛 Доставка с подразделений
# ------------------------------------------------------------
# 🆔 0-101-0 | 📛 Самовывоз с подразделений
# ------------------------------------------------------------
# 🆔 1-102-0 | 📛 Доставка с ЦС подзаказного товара
# ------------------------------------------------------------

def get_store_ids():
    """Получает список ID складов для приоритетных локаций."""
    # Ленивый импорт для избежания циклической зависимости
    from ea.euroauto import EuroAutoAPI
    
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)
    stores = api.get_all_stores()

    store_ids = []
    for store in stores:
        address = store.get("address", "").lower()
        name = store.get("name", "").lower()
        #('архангельск (склад)' in address)("архангельск" in address and "склад" in address)
        if ("верхний пер" in address and "12" in address) or ('архангельск (склад)' in name):
            store_ids.append(int(store.get("id", "❓")))

    return store_ids
