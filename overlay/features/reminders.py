"""Напоминания: нет телепорта, накопилось золото."""


def messages(snap, gold_limit):
    result = []
    if snap.clock > 0 and snap.hero.get("alive") and "teleport0" not in snap.items:
        result.append("Нет телепорта!")                 # слот телепорта пуст
    if snap.player["gold"] >= gold_limit:
        result.append(f"Накопилось {snap.player['gold']} золота")
    return result
