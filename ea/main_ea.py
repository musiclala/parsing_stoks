import json
from ea.euroauto import EuroAutoAPI
from core.config import EA_LOGIN, EA_PASSWORD

def prepare(input_code):
    """Подготавливает данные для поиска: находит варианты производителей и позволяет выбрать нужный."""
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)

    print(f"\n🔍 Обработка артикула: {input_code}")
    variants = api.find_manufacturers_by_article(input_code)
    if not variants:
        raise ValueError("❌ Варианты не найдены.")

    for idx, v in enumerate(variants, 1):
        print(f"{idx}. {v['code']} | {v['manufacturer']['name']} | {v['name']['name']}")

    while True:
        try:
            selected = int(input("➡️ Выберите нужный вариант: ")) - 1
            if 0 <= selected < len(variants):
                chosen = variants[selected]
                return chosen
            else:
                print(f"❌ Пожалуйста, введите число от 1 до {len(variants)}")
        except ValueError:
            print("❌ Пожалуйста, введите корректное число")
        except KeyboardInterrupt:
            raise


def data_for_rossko(input_code, chosen):
    return f"{input_code} {chosen['manufacturer']['name']}"


def main(input_code, chosen):
    """Получает предложения от EuroAuto для выбранного варианта."""
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)
    offers = api.get_offers(
        manufacturer_id=chosen["manufacturer"]["id"],
        article=chosen["code"],
        input_article=input_code,
        brand_name=chosen["manufacturer"]["name"]
    )

    return offers