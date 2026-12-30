"""STRATZ: нетворс героя по минутам. Токен только из переменной STRATZ_TOKEN."""
import os
import threading
import time

import requests

URL = "https://api.stratz.com/graphql"
BRACKET = "CRUSADER_ARCHON"   # у STRATZ Crusader объединён с Archon
QUERY = """
query($hero: Short!, $pos: [MatchPlayerPositionType]) {
  heroStats {
    stats(heroIds: [$hero], bracketBasicIds: [%s], positionIds: $pos,
          groupByTime: true, maxTime: 75) { time networth matchCount }
  }
}
""" % BRACKET


def request_stats(hero_id, position, token):
    """Один запрос; возвращает список строк {time, networth, matchCount}."""
    response = requests.post(
        URL, timeout=20,
        headers={"Authorization": f"Bearer {token}", "User-Agent": "STRATZ_API"},  # без User-Agent не пускает
        json={"query": QUERY, "variables": {"hero": hero_id, "pos": [f"POSITION_{position}"]}})
    body = response.json()
    if response.status_code != 200 or body.get("errors"):
        raise RuntimeError(f"STRATZ {response.status_code}: {body.get('errors')}")
    return body["data"]["heroStats"]["stats"]


class Stratz:
    """Фоновая загрузка и кэш на время работы программы."""

    def __init__(self, token=None):
        self.token = token if token is not None else os.environ.get("STRATZ_TOKEN", "")
        self.rows = {}      # {(герой, позиция): {минута: нетворс}}
        self.tried = {}     # когда пробовали в последний раз

    def networth_at(self, hero_id, position, minute):
        key = (hero_id, position)
        if key not in self.rows and self.token and time.time() - self.tried.get(key, 0) > 60:
            self.tried[key] = time.time()
            threading.Thread(target=self._load, args=key, daemon=True).start()
        return self.rows.get(key, {}).get(minute)

    def _load(self, hero_id, position):
        try:
            rows = request_stats(hero_id, position, self.token)
        except (requests.RequestException, ValueError, KeyError, TypeError, RuntimeError) as error:
            print(f"STRATZ недоступен: {type(error).__name__}")  # без деталей, чтобы не светить токен
            return
        self.rows[(hero_id, position)] = {r["time"]: r["networth"] for r in rows}
