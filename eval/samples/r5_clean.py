"""Невеликий модуль без навмисних дефектів (перевірка хибних спрацювань)."""

from collections.abc import Iterable


def mean(values: Iterable[float]) -> float:
    """Повертає середнє арифметичне; для порожньої послідовності – ValueError."""
    items = list(values)
    if not items:
        raise ValueError("mean() of empty sequence")
    return sum(items) / len(items)
