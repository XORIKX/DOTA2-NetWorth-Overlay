"""«Мой показатель | желаемый». Желаемый берётся из статистики героя OpenDota (все ранги)."""
from ..opendota import percentile

START_GOLD = 600  # золото в начале матча
BEHIND = 0.9      # нетворс ниже 90% желаемого - отставание, красный


def number(value):
    """41686 -> '41 686'."""
    return f"{int(round(value)):,}".replace(",", " ")


def compare(mine, wanted):
    """(текст, уровень): без цели показываем только своё значение."""
    if wanted is None:
        return number(mine), "info"
    return f"{number(mine)} | {number(wanted)}", "good" if mine >= wanted else "warn"


def networth_level(mine, wanted):
    """Цвет нетворса: зелёный - на желаемом или выше, красный - сильно ниже, иначе обычный."""
    if wanted is None:
        return "info"
    if mine >= wanted:
        return "good"
    return "alert" if mine < wanted * BEHIND else "info"


def targets(benchmarks, clock, level):
    """Желаемые GPM, XPM и нетворс. Нетворс - оценка: стартовое золото + GPM * минуты."""
    gpm = percentile(benchmarks, "gold_per_min", level)
    xpm = percentile(benchmarks, "xp_per_min", level)
    networth = None if gpm is None else START_GOLD + gpm * max(clock, 0) / 60
    return {"gpm": gpm, "xpm": xpm, "networth": networth}
