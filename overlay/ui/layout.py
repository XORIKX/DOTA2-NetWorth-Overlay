"""Расположение блоков: список групп {items, x, y, dir}. Чистые функции, проверяются тестами."""
CENTERED = ("lotus", "rune", "wisdom", "alerts")  # у этих x - это центр блока (под таймером игры)


def group(items, x, y, direction="v"):
    return {"items": list(items), "x": int(x), "y": int(y), "dir": direction}


def default_layout(width, height):
    """Таймеры и уведомления под таймером игры, остальное в левой колонке."""
    return [group(["lotus"], width / 2 - 190, height * 0.085), group(["rune"], width / 2, height * 0.085),
            group(["wisdom"], width / 2 + 190, height * 0.085), group(["alerts"], width / 2, height * 0.16),
            group(["networth"], 20, 190), group(["gpm", "xpm"], 20, 240, "h"), group(["buyback"], 20, 290),
            group(["reminders"], 20, 340), group(["goals"], 20, 420), group(["counters"], 20, 540)]


def normalize(saved, default):
    """Берёт сохранённое, выкидывает неизвестное и повторы, добавляет недостающие блоки."""
    known = [key for g in default for key in g["items"]]
    result, used = [], set()
    for g in saved or []:
        items = [k for k in g.get("items", []) if k in known and k not in used]
        used.update(items)
        if items:
            result.append(group(items, g.get("x", 20), g.get("y", 200), g.get("dir", "v")))
    for g in default:
        items = [k for k in g["items"] if k not in used]
        if items:
            result.append(group(items, g["x"], g["y"], g["dir"]))
    return result


def merge(layout, target, moved, direction, moved_first, position):
    """Склеивает moved с target. moved_first - принесли слева или сверху, position - (x, y) нового начала."""
    if moved_first:
        target["items"] = moved["items"] + target["items"]
        target["x"], target["y"] = position
    else:
        target["items"] = target["items"] + moved["items"]
    target["dir"] = direction
    layout.remove(moved)


def split(layout, merged):
    """Разбирает группу обратно на отдельные блоки лесенкой."""
    layout.remove(merged)
    for number, key in enumerate(merged["items"]):
        layout.append(group([key], merged["x"], merged["y"] + number * 48))
