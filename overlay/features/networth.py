"""Нетворс: золото + предметы на герое и в тайнике + курьер + съеденные улучшения.

GSI не показывает инвентарь курьера, поэтому он восстанавливается по изменениям:
предмет пропал из тайника и не продан -> он на курьере.
"""
from collections import Counter          # мультимножество: {предмет: количество}

# Расходники, которые лежат стопкой: имя -> штук в одной покупке
PACK = {"item_tango": 3, "item_tpscroll": 1, "item_ward_sentry": 1, "item_ward_dispenser": 1,
        "item_clarity": 1, "item_flask": 1, "item_enchanted_mango": 1, "item_smoke_of_deceit": 1}
TOLERANCE = 15     # погрешность на пассивный доход при распознавании продажи


class Networth:
    def __init__(self, items):
        self.items = items                  # справочник цен
        self.reset()

    def reset(self):
        self.match = None                   # id матча
        self.courier = Counter()            # что сейчас везёт курьер
        self.old = {}                       # инвентарь на прошлом тике
        self.gold = 0                       # золото на прошлом тике
        self.total = 0                      # итоговый нетворс
        self.moon = False                   # съеден ли Moon Shard

    def unit_price(self, name):
        """Цена одной штуки (заряда)."""
        priced = "item_ward_sentry" if name == "item_ward_dispenser" else name
        return self.items.cost.get(priced, 0) / PACK.get(name, 1)

    def count(self, entries):
        """[(имя, заряды)] -> Counter штук."""
        result = Counter()
        for name, charges in entries:
            result[name] += charges if name in PACK and charges else 1
        return result

    def value(self, counter):
        return sum(self.unit_price(n) * c for n, c in counter.items())

    def use_parts(self, name, lost_hand):
        """Собран предмет name: его части берём из пропавших у героя, затем с курьера."""
        for part in self.items.parts.get(name, []):
            if lost_hand[part] > 0:
                lost_hand[part] -= 1            # часть была у героя, курьер ни при чём
            elif self.courier[part] > 0:
                self.courier[part] -= 1         # часть пришла с курьера
            else:
                self.use_parts(part, lost_hand) # ищем части этой части

    def move(self, new, gold_delta):
        """Обновляет курьера по разнице инвентарей."""
        before, after = self.count(self.old.values()), self.count(new.values())
        stash = self.count(v for s, v in self.old.items() if s.startswith("stash"))
        lost, gained = before - after, after - before
        lost_stash = lost & stash               # пропало именно из тайника
        lost_hand = lost - lost_stash           # пропало у героя
        value = self.value(lost)                # сколько стоит всё пропавшее
        # Продажа даёт ровно половину цены (или всю цену в первые 10 секунд)
        sold = value > 0 and not gained and (abs(gold_delta - value / 2) <= TOLERANCE
                                             or abs(gold_delta - value) <= TOLERANCE)
        if not sold:
            self.courier += lost_stash          # СНАЧАЛА грузим курьера
        for name in list(gained.elements()):    # ПОТОМ разбираем появившееся
            if self.courier[name] > 0:
                self.courier[name] -= 1         # просто доставлен
            else:
                self.use_parts(name, lost_hand) # собран из частей
        self.courier = +self.courier            # убираем нули

    def upgrades(self, snap, held, count_blessing):
        """Стоимость съеденных улучшений Aghanim."""
        extra = 0
        if snap.hero.get("aghanims_shard") and not held["item_aghanims_shard"]:
            extra += self.items.cost.get("item_aghanims_shard", 0)
        scepter = ("item_ultimate_scepter", "item_ultimate_scepter_2", "item_ultimate_scepter_roshan")
        if count_blessing and snap.hero.get("aghanims_scepter") and not any(held[s] for s in scepter):
            extra += self.items.cost.get("item_ultimate_scepter_2", 0)
        return extra

    def consumed_moon(self, snap, gold_delta):
        """Moon Shard съеден: есть в бафах GSI или пропал с героя без продажи."""
        if "moon_shard" in str(snap.hero.get("permanent_buffs") or ""):
            return True
        def count(items, stash):
            return sum(1 for s, v in items.items() if v[0] == "item_moon_shard" and s.startswith("stash") == stash)
        gone = count(self.old, False) > count(snap.items, False) and count(snap.items, True) <= count(self.old, True)
        half = self.items.cost.get("item_moon_shard", 0) / 2
        return gone and gold_delta < half - TOLERANCE       # золото не пришло: это не продажа

    def update(self, snap, count_blessing=True):
        if snap.match != self.match:            # новый матч: всё с нуля
            self.reset()
            self.match = snap.match
            self.old, self.gold = {}, snap.player["gold"]
        delta = snap.player["gold"] - self.gold
        self.moon = self.consumed_moon(snap, delta) or self.moon   # один раз за матч
        self.move(snap.items, delta)
        self.old, self.gold = dict(snap.items), snap.player["gold"]
        held = self.count(snap.items.values()) + self.courier
        self.total = round(self.gold + self.value(held) + self.upgrades(snap, held, count_blessing)
                           + (self.items.cost.get("item_moon_shard", 0) if self.moon else 0))
        return self.total

    def dump(self):
        """Состояние для сохранения: переживает перезапуск программы посреди матча."""
        return {"match": self.match, "courier": dict(self.courier), "old": self.old, "gold": self.gold, "moon": self.moon}

    def load(self, state):
        if not state or state.get("match") in (None, "0"):
            return
        self.match, self.gold = state["match"], state["gold"]
        self.courier = Counter(state["courier"])
        self.moon = state.get("moon", False)
        self.old = {slot: tuple(v) for slot, v in state["old"].items()}
