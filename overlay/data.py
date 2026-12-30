"""Справочники предметов и героев (dotaconstants) с кэшем на диске."""
import logging

import requests

from .config import DATA, read_json, write_json

BASE = "https://raw.githubusercontent.com/odota/dotaconstants/master/build/"


def fetch(name):
    """Скачивает name.json; при ошибке сети берёт прошлую копию."""
    path = DATA / f"{name}.json"
    try:
        response = requests.get(BASE + f"{name}.json", timeout=15)
        response.raise_for_status()          # 404 и 500 считаем ошибкой
        value = response.json()
        write_json(path, value)              # обновляем кэш
        return value
    except (requests.RequestException, ValueError) as error:
        logging.warning("%s не скачан (%s), беру кэш", name, error)
        cached = read_json(path, None)
        if cached is None:                   # первый запуск без интернета
            raise RuntimeError(f"Нет интернета и кэша для {name}") from error
        return cached


class Items:
    """Цены и составы предметов."""

    def __init__(self, raw):
        self.cost = {"item_" + n: (i.get("cost") or 0) for n, i in raw.items()}
        self.title = {"item_" + n: i.get("dname") or n for n, i in raw.items()}
        self.image = {"item_" + n: i.get("img") for n, i in raw.items()}  # пути к картинкам
        self.by_id = {i["id"]: "item_" + n for n, i in raw.items() if "id" in i}
        self.parts = {}
        for name, info in raw.items():
            parts = ["item_" + p for p in info.get("components") or []]
            recipe = "item_recipe_" + name
            if parts and self.cost.get(recipe):      # свиток рецепта тоже часть предмета
                parts.append(recipe)
            self.parts["item_" + name] = parts
        self.parts["item_ward_dispenser"] = ["item_ward_observer", "item_ward_sentry"]


class Heroes:
    """Имена героев и поиск по части имени или прозвищу."""

    def __init__(self, raw, aliases):
        self.names = {int(h["id"]): h["localized_name"] for h in raw.values()}
        self.image = {int(h["id"]): h.get("icon") for h in raw.values()}  # значки героев
        self.internal = {int(h["id"]): h.get("name") for h in raw.values()}  # npc_dota_hero_...
        self.aliases = aliases                        # {"английское имя": ["прозвища"]}

    def search(self, text):
        """Список id: сначала совпадения с начала слова, потом внутри."""
        text = text.strip().lower()
        if not text:
            return []
        found = []
        for hero_id, name in self.names.items():
            keys = [name.lower()] + [a.lower() for a in self.aliases.get(name, [])]
            if any(text == k for k in keys):
                rank = 0                              # точное совпадение
            elif any(k.startswith(text) for k in keys):
                rank = 1                              # начало имени
            elif any(text in k for k in keys):
                rank = 2                              # где-то внутри
            else:
                continue
            found.append((rank, name, hero_id))
        return [hero_id for _, _, hero_id in sorted(found)]
