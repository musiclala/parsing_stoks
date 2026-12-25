"""Поиск вариантов производителя без интерактивного выбора."""

from ea.euroauto import EuroAutoAPI
from core.config import EA_LOGIN, EA_PASSWORD


def find_variants(input_code: str):
    """Возвращает варианты производителей для артикула или None."""
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)
    variants = api.find_manufacturers_by_article(input_code)
    return variants if variants else None


def get_variant_by_index(input_code: str, index: int):
    """Возвращает вариант производителя по индексу или None."""
    variants = find_variants(input_code)
    if not variants or index < 0 or index >= len(variants):
        return None
    return variants[index]
