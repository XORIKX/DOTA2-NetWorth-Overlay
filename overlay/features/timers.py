"""Таймеры рун, стаков и отводов. Сами тайминги лежат в config/timings.json."""


def next_time(event, clock):
    """Ближайшее наступление события не раньше clock, или None."""
    if "at" in event:                                   # фиксированный список моментов
        return next((t for t in event["at"] if t >= clock), None)
    first, every = event["first"], event["every"]
    if clock <= first:
        return first
    steps = -(-(clock - first) // every)                # деление с округлением вверх
    return first + steps * every


def upcoming(events, clock, position):
    """[(секунд осталось, название)] для событий, до которых осталось меньше warn."""
    result = []
    for event in events:
        if position not in event.get("positions", [1, 2, 3, 4, 5]):  # не для вашей позиции
            continue
        when = next_time(event, clock)
        if when is not None and when - clock <= event["warn"]:
            result.append((when - clock, event["name"]))
    return sorted(result)                               # самые срочные сверху
