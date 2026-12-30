"""Байбек: хватает ли золота и прошёл ли откат."""


def status(snap):
    cost = snap.hero.get("buyback_cost")
    if cost is None:                                   # GSI не прислал поле
        return None
    cooldown = snap.hero.get("buyback_cooldown") or 0
    missing = cost - snap.player["gold"]
    if cooldown > 0:
        return f"Байбек: откат {int(cooldown)} с", "warn"
    if missing > 0:
        return f"Байбек: не хватает {missing}", "warn"
    return f"Байбек: есть ({cost})", "good"
