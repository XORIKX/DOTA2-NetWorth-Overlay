"""Соединяет функции: принимает данные игры и отдаёт строки для HUD."""
import copy
import logging
import threading
import time
from collections import Counter
from typing import NamedTuple

from . import gsi
from .config import CONFIG, DATA, read_json, write_json
from .features import buyback, counters, farm, goals, reminders, timers
from .features.networth import Networth
from .opendota import average_timing


COLORS = {"info": "#F2F4F8", "good": "#7CFC8A", "warn": "#FFD166", "alert": "#FF6B6B"}


class Row(NamedTuple):
    """Одна строка HUD: значки, текст, цвет."""
    icons: tuple
    text: str
    color: str = COLORS["info"]


class Engine:
    def __init__(self, settings, items, heroes, cache, stratz):
        self.settings, self.items, self.heroes = settings, items, heroes
        self.cache, self.stratz = cache, stratz
        self.timings = read_json(CONFIG / "timings.json", [])
        self.counter_table = read_json(CONFIG / "counters.json", {})
        self.networth = Networth(items)
        self.networth.load(read_json(DATA / "state.json", None))  # восстановление после перезапуска
        self.snap = None              # последние данные
        self.seen = 0                 # когда пришли
        self.lock = threading.Lock()  # Flask и HUD работают в разных потоках
        self.saved = None             # что уже записано в state.json
        self.hero_ids = {name: i for i, name in heroes.names.items()}

    def handle(self, data):
        """Вызывается сервером на каждый POST от игры."""
        snap = gsi.parse(data)
        if snap is None:
            return
        with self.lock:
            self.snap, self.seen = snap, time.time()
            self.networth.update(snap, self.settings["count_blessing"])
            state = self.networth.dump()
            if state == self.saved:            # данные идут 10 раз в секунду, пишем только изменения
                return
            try:
                write_json(DATA / "state.json", state)
                self.saved = copy.deepcopy(state)
            except OSError as error:          # антивирус мог занять файл
                logging.warning("state.json не записан: %s", error)

    def view(self):
        """{блок: [Row]} для HUD."""
        with self.lock:
            if self.snap is None or time.time() - self.seen > 30:  # heartbeat раз в 10 с
                blocks = {"networth": [Row(("svg:gear",), "Жду данные от Dota...")]}
                return blocks
            return self._blocks(self.snap)

    def suggestions(self, position=None, held=()):
        """Предметы против выбранных врагов: (предмет, [герои], причина)."""
        names = [self.heroes.names[i] for i in self.settings["enemies"] if i in self.heroes.names]
        return counters.advise(self.counter_table, names, position or self.settings["position"], Counter(held))

    def _blocks(self, snap):
        s, on = self.settings, self.settings["features"]
        hero_id, position = snap.hero["id"], s["position"]
        held = self.networth.count(snap.items.values()) + self.networth.courier
        blocks = {key: [] for key in on}
        stats = None if s["turbo"] else self.cache.get(f"benchmarks?hero_id={hero_id}")  # в Turbo не сравниваем
        wanted = farm.targets(stats, snap.clock, s["target_level"])
        if s["compare_networth"] and not s["turbo"]:        # вместо оценки - STRATZ, если включён
            average = self.stratz.networth_at(hero_id, position, max(snap.clock // 60, 0))
            wanted["networth"] = average or wanted["networth"]
        for key, title, mine in (("networth", "Нетворс", self.networth.total),
                                 ("gpm", "GPM", snap.player.get("gpm", 0)), ("xpm", "XPM", snap.player.get("xpm", 0))):
            text, level = farm.compare(mine, wanted[key])
            if key == "networth":                          # у нетворса свои цвета
                level = farm.networth_level(mine, wanted[key])
            blocks[key] = [Row((f"svg:{key}",), f"{title}  {text}", COLORS[level])]
        status = buyback.status(snap)
        if status:
            blocks["buyback"] = [Row(("svg:buyback",), status[0], COLORS[status[1]])]
        blocks["reminders"] = [Row(("svg:warning",), m, COLORS["alert"])
                               for m in reminders.messages(snap, s["gold_reminder"])]
        if snap.state != gsi.POST_GAME:
            self._timers(snap.clock, position, blocks)
        blocks["goals"] = self._goal_rows(snap, hero_id, held)
        self._counter_rows(position, held, blocks)
        return {key: rows if on.get(key) else [] for key, rows in blocks.items()}

    def _counter_rows(self, position, held, blocks):
        """Список контрпредметов (без всплывающих уведомлений)."""
        for item, heroes, skills, reason in self.suggestions(position, held):
            icons = (f"item:{item}",) + tuple(f"hero:{self.hero_ids[h]}" for h in heroes)
            title = f"{self.items.title.get(item, item)} против {counters.explain(heroes, skills)}: {reason}"
            blocks["counters"].append(Row(icons, title))

    def _timers(self, clock, position, blocks):
        """Постоянные отсчёты под таймером игры и всплывающие уведомления."""
        nearest = {}                                        # вид -> (секунд осталось, событие)
        for event in self.timings:
            when = timers.next_time(event, clock)
            if when is None or position not in event.get("positions", [1, 2, 3, 4, 5]):
                continue
            left, kind = when - clock, event["kind"]
            if left <= event["warn"]:
                text = f"{event['name']}: через {left} с" if left else f"{event['name']}: сейчас!"
                blocks["alerts"].append(Row((f"svg:{kind}",), text, self.settings["colors"][kind]))
            if kind != "tormentor" and (kind not in nearest or left < nearest[kind][0]):
                nearest[kind] = (left, event)
        for kind in ("lotus", "rune", "wisdom"):
            if kind in nearest:
                left, event = nearest[kind]
                blocks[kind].append(Row((f"svg:{kind}",), f"{event['short']} {goals.clock_text(left)}",
                                            self.settings["colors"][kind]))

    def _goal_rows(self, snap, hero_id, held):
        rows = []
        for goal in self.settings["goals"]:
            if goal.get("paused"):                     # цель на паузе не показываем
                continue
            name = goal["item"]
            average = None
            if not self.settings["turbo"]:
                found = self.cache.get(f"scenarios/itemTimings?hero_id={hero_id}&item={name[5:]}")
                average = average_timing(found)
            text, level = goals.line(name, Counter(held), snap.player["gold"],
                                     snap.player.get("gpm", 0), average, self.items)
            rows.append(Row((f"item:{name}",), text, COLORS[level]))
        return rows
