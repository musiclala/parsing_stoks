"""
Вспомогательные функции для работы с ботом.
"""

from ea.euroauto import EuroAutoAPI
from core.config import EA_LOGIN, EA_PASSWORD


def find_variants(input_code: str):
    """
    Находит варианты производителей для артикула (без интерактивного выбора).
    
    Args:
        input_code: Артикул для поиска
    
    Returns:
        Список вариантов или None
    """
    api = EuroAutoAPI(EA_LOGIN, EA_PASSWORD)
    variants = api.find_manufacturers_by_article(input_code)
    return variants if variants else None


def get_variant_by_index(input_code: str, index: int):
    """
    Получает вариант производителя по индексу.
    
    Args:
        input_code: Артикул
        index: Индекс варианта (начиная с 0)
    
    Returns:
        Выбранный вариант или None
    """
    variants = find_variants(input_code)
    if not variants or index < 0 or index >= len(variants):
        return None
    return variants[index]
