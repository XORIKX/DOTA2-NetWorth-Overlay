"""Средние значения из OpenDota (без токена). Запросы идут в фоне."""
import threading
import time

import requests

from .config import DATA, read_json, write_json

API = "https://api.opendota.com/api/"


class Cache:
    """get() сразу возвращает то, что есть, а недостающее качает в отдельном потоке."""

    def __init__(self, path=None, max_age=86400):
        self.path = path or DATA / "opendota.json"
        self.max_age = max_age                  # сутки
        self.store = read_json(self.path, {})   # {запрос: [когда, ответ]}
        self.busy = {}                          # {запрос: когда пробовали}
        self.lock = threading.Lock()

    def get(self, query):
        with self.lock:
            saved = self.store.get(query)
            fresh = saved and time.time() - saved[0] < self.max_age
            if not fresh and time.time() - self.busy.get(query, 0) > 60:  # не чаще раза в минуту
                self.busy[query] = time.time()
                threading.Thread(target=self._load, args=(query,), daemon=True).start()
        return saved[1] if saved else None

    def _load(self, query):
        try:
            response = requests.get(API + query, timeout=15)
            response.raise_for_status()
            value = response.json()
        except (requests.RequestException, ValueError):
            return                              # нет сети: попробуем позже
        with self.lock:
            self.store[query] = [time.time(), value]
            write_json(self.path, self.store)


def percentile(benchmarks, key, level=0.5):
    """Значение из ответа /benchmarks: level 0.5 - средний игрок, 0.9 - лучшие 10%."""
    for row in ((benchmarks or {}).get("result") or {}).get(key, []):
        if row.get("percentile") == level:
            return row.get("value")
    return None


def average_timing(rows):
    """Средний тайминг покупки: время каждой группы, взвешенное по числу игр."""
    total = sum(int(r["games"]) for r in rows or [])
    if not total:
        return None
    return sum(r["time"] * int(r["games"]) for r in rows) / total
