"""Прогоняет старый networth_log.txt через новый расчёт: python tools/replay_log.py путь."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from overlay import data  # noqa: E402
from overlay.features.networth import Networth  # noqa: E402
from overlay.gsi import Snapshot  # noqa: E402

HEAD = re.compile(r"=== Матч (\d+)")
TICK = re.compile(r"\[(-?)(\d+):(\d\d)\] золото (\d+) \(([+-]\d+)\) \| расчёт (\d+)")
CHANGE = re.compile(r"  ([+-]) (\w+): (item_\w+) \(заряды (\w+),")


def ticks(lines):
    """Выдаёт (матч, время, золото, прирост, инвентарь, старый расчёт)."""
    match, slots, current = None, {}, None
    for line in list(lines) + ["=== Матч 0"]:          # в конце выталкиваем последний тик
        head, tick, change = HEAD.search(line), TICK.match(line), CHANGE.match(line)
        if (head or tick) and current:
            yield (match, *current[:3], dict(slots), current[3])
            current = None
        if head:
            if head[1] != match:                       # тот же матч после перезапуска не сбрасываем
                match, slots = head[1], {}
        elif tick:
            sign = -1 if tick[1] else 1
            current = (sign * (int(tick[2]) * 60 + int(tick[3])), int(tick[4]), int(tick[5]), int(tick[6]))
        elif change:
            op, slot, name, charges = change.groups()
            if op == "+":
                slots[slot] = (name, None if charges == "None" else int(charges))
            elif slots.get(slot, (None,))[0] == name:
                del slots[slot]


def replay(lines, items):
    """{матч: (наш расчёт, старый расчёт, что на курьере)} на последнем тике."""
    calc, result = Networth(items), {}
    for match, clock, gold, delta, slots, old in ticks(lines):
        if match != calc.match:
            calc.reset()
            calc.match, calc.gold = match, gold - delta
        calc.gold = gold - delta                       # прирост берём из лога
        snap = Snapshot(match, "", clock, {"gold": gold}, {}, slots)
        calc.update(snap)
        result[match] = (calc.total, old, dict(calc.courier))
    return result


if __name__ == "__main__":
    log = Path(sys.argv[1]).read_text(encoding="utf-8-sig").splitlines()
    for match, (new, old, courier) in replay(log, data.Items(data.fetch("items"))).items():
        print(f"Матч {match}: новый расчёт {new}, старый {old}, курьер {courier}")
