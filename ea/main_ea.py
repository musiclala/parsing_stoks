from ea.euroauto import EuroAutoAPI
from core.config import EA_LOGIN, EA_PASSWORD


def prepare(input_code):
    """Находит варианты производителей и предлагает выбрать нужный в консоли."""
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)

    print(f"\nОбработка артикула: {input_code}")
    variants = api.find_manufacturers_by_article(input_code)
    if not variants:
        raise ValueError("Варианты не найдены.")

    for idx, variant in enumerate(variants, 1):
        print(
            f"{idx}. {variant['code']} | "
            f"{variant['manufacturer']['name']} | "
            f"{variant['name']['name']}"
        )

    while True:
        try:
            selected = int(input("Выберите нужный вариант: ")) - 1
            if 0 <= selected < len(variants):
                return variants[selected]
            print(f"Введите число от 1 до {len(variants)}")
        except ValueError:
            print("Введите корректное число")
        except KeyboardInterrupt:
            raise


def data_for_rossko(input_code, chosen):
    return f"{input_code} {chosen['manufacturer']['name']}"


def main(input_code, chosen):
    """Возвращает предложения EuroAuto для выбранного варианта."""
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)
    return api.get_offers(
        manufacturer_id=chosen["manufacturer"]["id"],
        article=chosen["code"],
        input_article=input_code,
        brand_name=chosen["manufacturer"]["name"],
    )
