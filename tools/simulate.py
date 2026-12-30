"""Проверка без игры: шлёт оверлею выдуманный матч (данные не настоящие)."""
import os
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from overlay.config import load_env, load_settings  # noqa: E402


def payload(clock, gold, deaths=0, state="DOTA_GAMERULES_STATE_GAME_IN_PROGRESS", token=""):
    return {"auth": {"token": token},
            "map": {"matchid": "0", "clock_time": clock, "game_state": state},
            "player": {"gold": gold, "gpm": 420, "xpm": 500, "last_hits": 45, "deaths": deaths},
            "hero": {"id": 25, "name": "npc_dota_hero_lina", "alive": True, "buyback_cost": 700,
                     "buyback_cooldown": 0},
            "items": {"slot0": {"name": "item_branches"}, "slot1": {"name": "item_tango", "charges": 3}}}


if __name__ == "__main__":
    load_env()
    url = f"http://127.0.0.1:{load_settings()['port']}/"
    token = os.environ.get("GSI_TOKEN", "")
    for second in range(30):
        requests.post(url, json=payload(350 + second, 1900 + second * 10, token=token), timeout=5)
        time.sleep(1)
    requests.post(url, json=payload(1900, 500, 4, "DOTA_GAMERULES_STATE_POST_GAME", token), timeout=5)
