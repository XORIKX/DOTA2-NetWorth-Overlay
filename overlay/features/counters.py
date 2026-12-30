"""Предметы против врагов по config/counters.json: особенности героев -> предметы и опасные скиллы."""


def advise(table, enemies, position, held, limit=4):
    """enemies: имена героев. Возвращает до limit четвёрок
    (предмет, [герои], {герой: [скиллы]}, причина)."""
    found = {}                                                  # предмет -> [герои, скиллы, причины]
    for trait in table.values():                                # каждая особенность
        heroes = [h for h in enemies if h in trait["heroes"]]   # у кого из врагов она есть
        if not heroes:
            continue
        for entry in trait["items"]:
            item = entry["item"]
            if position not in entry["positions"] or held[item]:  # не ваша позиция или уже куплен
                continue
            names, skills, reasons = found.setdefault(item, [[], {}, []])
            if entry["reason"] not in reasons:
                reasons.append(entry["reason"])
            for hero in heroes:
                if hero not in names:                           # без повторов героев
                    names.append(hero)
                own = skills.setdefault(hero, [])
                for skill in trait.get("skills", {}).get(hero, "").split(", "):
                    if skill and skill not in own:
                        own.append(skill)
    ranked = sorted(found.items(), key=lambda pair: -len(pair[1][0]))  # против многих - выше
    return [(item, heroes, skills, "; ".join(reasons))
            for item, (heroes, skills, reasons) in ranked[:limit]]


def explain(heroes, skills):
    """«Juggernaut (Blade Dance, Omnislash), Riki (Cloak and Dagger)»."""
    return ", ".join(f"{h} ({', '.join(skills[h])})" if skills.get(h) else h for h in heroes)
