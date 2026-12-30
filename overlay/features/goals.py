"""Мои цели по предметам: сколько золота и времени осталось."""
from collections import Counter


def remaining_cost(name, have, items):
    """Сколько ещё доплатить с учётом уже купленных частей. have расходуется."""
    if have[name] > 0:
        have[name] -= 1                                  # эта часть уже есть
        return 0
    parts = items.parts.get(name)
    if not parts:
        return items.cost.get(name, 0)                   # простой предмет
    return sum(remaining_cost(p, have, items) for p in parts)


def clock_text(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def line(name, held, gold, gpm, average, items):
    """Одна строка HUD для цели."""
    title = items.title.get(name, name)
    if held[name] > 0:
        return f"{title}: куплено", "good"
    need = max(remaining_cost(name, Counter(held), items) - gold, 0)
    text = f"{title}: не хватает {need}" if need else f"{title}: можно купить"
    if need and gpm > 0:
        text += f", ~{clock_text(need / gpm * 60)}"       # при текущем GPM
    if average:
        text += f" (средний тайминг {clock_text(average)})"
    return text, "info" if need else "good"
