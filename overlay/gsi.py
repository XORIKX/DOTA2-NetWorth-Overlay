"""Приём данных Game State Integration и разбор в удобный объект."""
from dataclasses import dataclass          # простой класс-структура

from flask import Flask, request           # маленький веб-сервер

POST_GAME = "DOTA_GAMERULES_STATE_POST_GAME"   # так GSI обозначает конец матча


@dataclass
class Snapshot:
    match: str          # id матча ("0" в демо)
    state: str          # стадия игры
    clock: int          # время на игровых часах, сек
    player: dict        # секция player как есть
    hero: dict          # секция hero как есть
    items: dict         # {слот: (имя, заряды)} без пустых слотов


def parse(data):
    """Возвращает Snapshot или None, если это не данные игрока в матче."""
    player = data.get("player") or {}
    hero = data.get("hero") or {}
    game = data.get("map") or {}
    if "gold" not in player or (hero.get("id") or 0) <= 0:   # меню, зритель или герой не выбран
        return None
    items = {}
    for slot, item in (data.get("items") or {}).items():      # обходим все слоты
        name = item.get("name", "empty")
        if name != "empty":                                   # пустые не храним
            items[slot] = (name, item.get("charges"))
    return Snapshot(str(game.get("matchid", "0")), game.get("game_state", ""),
                    int(game.get("clock_time", 0)), player, hero, items)


def create_app(on_data, token=""):
    """Flask-приложение; on_data получает сырой JSON от игры."""
    app = Flask(__name__)

    @app.post("/")                                   # Dota шлёт POST на корень
    def receive():
        data = request.get_json(silent=True)         # не падаем на мусоре
        if not isinstance(data, dict):
            return "bad request", 400
        if token and (data.get("auth") or {}).get("token") != token:  # чужой отправитель
            return "forbidden", 403
        on_data(data)
        return "ok"

    return app
