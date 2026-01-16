import json
from euroauto import EuroAutoAPI

def main():
    api = EuroAutoAPI("rakitinmv", "Pfdnhfcnfytnkexit321")
    input_codes = input("🔧 Введите артикулы через пробел: ").split()

    for code in input_codes:
        print(f"\n🔍 Обработка артикула: {code}")
        variants = api.find_manufacturers_by_article(code)
        if not variants:
            print("❌ Варианты не найдены.")
            continue

        for idx, v in enumerate(variants, 1):
            print(f"{idx}. {v['code']} | {v['manufacturer']['name']} | {v['name']['name']}")

        selected = int(input("➡️ Выберите нужный вариант: ")) - 1
        chosen = variants[selected]

        offers = api.get_offers(
            manufacturer_id=chosen["manufacturer"]["id"],
            article=chosen["code"],
            input_article=code,
            brand_name=chosen["manufacturer"]["name"]
        )

        print(json.dumps(offers, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()