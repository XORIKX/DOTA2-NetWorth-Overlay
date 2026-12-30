"""Печатает минутный ряд STRATZ, чтобы разобраться со значением на минуте 0.

python tools/check_stratz.py 25 4   (id героя, позиция)
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from overlay.config import load_env  # noqa: E402
from overlay.stratz import request_stats  # noqa: E402

load_env()
token = os.environ.get("STRATZ_TOKEN")
if not token:
    sys.exit("Впишите STRATZ_TOKEN в файл .env")
hero, position = int(sys.argv[1]), int(sys.argv[2])
previous = None
for row in sorted(request_stats(hero, position, token), key=lambda r: r["time"])[:21]:
    growth = "" if previous is None else f"  прирост {row['networth'] - previous:+.0f}"
    print(f"минута {row['time']:>2}: нетворс {row['networth']}, матчей {row['matchCount']}{growth}")
    previous = row["networth"]
