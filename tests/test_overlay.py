import sys
from collections import Counter
from pathlib import Path

import os

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from overlay import config, data, engine as engine_module, gsi, opendota
from overlay.features import buyback, counters, farm, goals, reminders, timers
from overlay.features.networth import Networth
from overlay.ui import hotkeys, layout
from tools.install_cfg import cfg_text
from tools.replay_log import replay
from tools.simulate import payload

RAW = {"tango": {"cost": 90, "dname": "Tango"}, "branches": {"cost": 55}, "magic_stick": {"cost": 200},
       "recipe_magic_wand": {"cost": 150}, "magic_wand": {"cost": 460, "components": ["magic_stick", "branches", "branches"]},
       "aghanims_shard": {"cost": 1400}, "tpscroll": {"cost": 100}, "ward_sentry": {"cost": 50}}
ITEMS = data.Items(RAW)


def snap(gold, items=None, match="1", **hero):
    return gsi.Snapshot(match, "", 100, {"gold": gold}, {"id": 25, "alive": True, **hero}, items or {})


def stick_and_branches(where):
    names = ["item_magic_stick", "item_branches", "item_branches", "item_recipe_magic_wand"]
    return {f"{where}{i}": (n, None) for i, n in enumerate(names)}


def test_courier_keeps_value():
    calc = Networth(ITEMS)
    calc.update(snap(500, {"stash0": ("item_branches", None)}))
    assert calc.update(snap(504)) == 559
    assert calc.courier["item_branches"] == 1
    assert calc.update(snap(508, {"slot0": ("item_branches", None)})) == 563
    assert not calc.courier


def test_assembly_in_stash_is_not_counted_twice():
    calc = Networth(ITEMS)
    calc.update(snap(0, stick_and_branches("stash")))
    assert calc.update(snap(0, {"stash0": ("item_magic_wand", None)})) == 460
    assert not calc.courier


def test_recipe_bought_completes_item_from_hand():
    calc = Networth(ITEMS)
    calc.update(snap(0, stick_and_branches("slot")))
    assert calc.update(snap(0, {"slot0": ("item_magic_wand", None)})) == 460


def test_sale_from_stash_is_half_price():
    calc = Networth(ITEMS)
    calc.update(snap(100, {"stash0": ("item_magic_stick", None)}))
    assert calc.update(snap(204)) == 204


def test_big_income_is_not_a_sale():
    calc = Networth(ITEMS)
    calc.update(snap(100, {"stash0": ("item_branches", None)}))
    calc.update(snap(700))
    assert calc.courier["item_branches"] == 1


def test_shard_counted_once_and_state_survives_restart():
    calc = Networth(ITEMS)
    assert calc.update(snap(0, aghanims_shard=True)) == 1400
    calc.update(snap(0, {"stash0": ("item_branches", None)}))
    calc.update(snap(0))
    again = Networth(ITEMS)
    again.load(calc.dump())
    assert again.update(snap(0)) == 55
    assert again.update(snap(0, match="2")) == 0


@pytest.mark.parametrize("clock,expected", [(-30, 113), (113, 113), (114, 173)])
def test_next_time(clock, expected):
    assert timers.next_time({"first": 113, "every": 60}, clock) == expected


def test_timers_filter_position():
    events = [{"name": "pull", "positions": [4, 5], "warn": 10, "at": [105]}]
    assert timers.upcoming(events, 100, 4) == [(5, "pull")]
    assert timers.upcoming(events, 100, 3) == []


def test_buyback_and_reminders():
    assert buyback.status(snap(100, buyback_cost=300, buyback_cooldown=0))[1] == "warn"
    assert buyback.status(snap(400, buyback_cost=300, buyback_cooldown=0))[1] == "good"
    assert "откат" in buyback.status(snap(400, buyback_cost=300, buyback_cooldown=30))[0]
    assert len(reminders.messages(snap(2500), 2000)) == 2


def test_goal_remaining_cost():
    assert goals.remaining_cost("item_magic_wand", Counter({"item_magic_stick": 1}), ITEMS) == 260


def test_counters_limit_and_position():
    table = {"t": {"heroes": ["A"], "items": [{"item": f"item_{i}", "positions": [3], "reason": "r"} for i in range(5)]}}
    assert len(counters.advise(table, ["A"], 3, Counter())) == 4
    assert counters.advise(table, ["A"], 5, Counter()) == []


def test_compare_format_and_targets():
    bench = {"result": {"gold_per_min": [{"percentile": 0.5, "value": 400}], "xp_per_min": []}}
    wanted = farm.targets(bench, 600, 0.5)
    assert wanted == {"gpm": 400, "xpm": None, "networth": 4600}
    assert farm.compare(41686, 22400) == ("41 686 | 22 400", "good")
    assert farm.compare(100, None) == ("100", "info")
    assert opendota.average_timing([{"time": 600, "games": "1"}, {"time": 900, "games": "2"}]) == 800


def test_eaten_moon_shard_counted_once():
    items = data.Items({"moon_shard": {"cost": 4000}})
    calc = Networth(items)
    two = {"slot0": ("item_moon_shard", None), "slot1": ("item_moon_shard", None)}
    assert calc.update(snap(0, two)) == 8000
    assert calc.update(snap(0, {"slot0": ("item_moon_shard", None)})) == 8000  # один съеден
    again = Networth(items)
    again.load(calc.dump())
    assert again.update(snap(0, {"slot0": ("item_moon_shard", None)})) == 8000


def test_sold_or_stashed_moon_shard_is_not_eaten():
    items = data.Items({"moon_shard": {"cost": 4000}})
    sold, stashed = Networth(items), Networth(items)
    for calc in (sold, stashed):
        calc.update(snap(0, {"slot0": ("item_moon_shard", None)}))
    assert sold.update(snap(2000)) == 2000
    assert stashed.update(snap(0, {"stash0": ("item_moon_shard", None)})) == 4000


def test_layout_merge_split_and_restore():
    default = layout.default_layout(1920, 1080)
    saved = layout.normalize([], default)
    assert saved == default
    networth = next(g for g in saved if g["items"] == ["networth"])
    buyback_block = next(g for g in saved if g["items"] == ["buyback"])
    layout.merge(saved, networth, buyback_block, "h", False, (0, 0))
    assert networth["items"] == ["networth", "buyback"] and buyback_block not in saved
    assert layout.normalize(saved, default) == saved
    layout.split(saved, networth)
    assert sorted(k for g in saved for k in g["items"]) == sorted(k for g in default for k in g["items"])
    assert all(len(g["items"]) == 1 for g in saved if set(g["items"]) & {"networth", "buyback"})


def test_shipped_counters_and_timings():
    table = config.read_json(config.CONFIG / "counters.json", {})
    result = counters.advise(table, ["Riki", "Phantom Assassin"], 5, Counter())
    assert ("item_dust", ["Riki"]) in [(i, h) for i, h, _, _ in result]
    assert any(h == ["Phantom Assassin"] for _, h, _, _ in result)
    events = config.read_json(config.CONFIG / "timings.json", [])
    assert {e["kind"] for e in events} == {"lotus", "rune", "wisdom", "tormentor"}


def test_hero_search_by_part_and_alias():
    heroes = data.Heroes({"1": {"id": 1, "localized_name": "Anti-Mage"}, "2": {"id": 2, "localized_name": "Magnus"}},
                         {"Anti-Mage": ["ам"]})
    assert heroes.search("mag") == [2, 1] and heroes.search("ам") == [1] and heroes.search("") == []


def test_server_token_and_bad_body():
    got = []
    client = gsi.create_app(got.append, "t").test_client()
    assert client.post("/", data="junk").status_code == 400
    assert client.post("/", json={"auth": {"token": "no"}}).status_code == 403
    assert client.post("/", json={"auth": {"token": "t"}}).status_code == 200 and len(got) == 1


def test_engine_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(engine_module, "DATA", tmp_path)

    class Offline:
        def get(self, query): return None
        def networth_at(self, *a): return None

    heroes = data.Heroes({"1": {"id": 1, "localized_name": "Riki"}}, {})
    settings = {**config.DEFAULTS, "position": 5, "enemies": [1], "goals": [{"item": "item_magic_wand"}]}
    e = engine_module.Engine(settings, ITEMS, heroes, Offline(), Offline())
    assert "Жду" in e.view()["networth"][0].text
    e.handle({"hero": {}})
    e.handle(payload(350, 1900))
    view = e.view()
    text = {key: " ".join(r.text for r in rows) for key, rows in view.items()}
    assert "2 045" in text["networth"] and "Нет телепорта" in text["reminders"]
    assert "Сила 0:10" in text["rune"] and "Лотос" in text["lotus"] and "Висдом" in text["wisdom"]
    assert "Сила 0:10" not in text["lotus"]
    assert "Руна силы: через 10 с" in text["alerts"]
    assert text["counters"] == "" and "Предлагаю" not in text["alerts"]       # по умолчанию только в меню
    settings["features"] = {**settings["features"], "counters": True}
    view = e.view()
    assert "против Riki" in view["counters"][0].text and "против" not in str(view["alerts"])
    assert "Ластхиты" not in str(view) and "медиана" not in str(view)
    settings["features"] = {**settings["features"], "rune": False}
    assert e.view()["rune"] == [] and e.view()["lotus"]


def test_cfg_has_required_sections():
    text = cfg_text(3001, "abc")
    assert '"items" "1"' in text and '"token" "abc"' in text and "3001" in text


def test_replay_of_real_log():
    log = Path(__file__).parent / "fixtures" / "networth_log.txt"
    prices = config.ROOT / "data" / "items.json"             # кэш цен из прошлой версии или скачанный вручную
    if not log.exists() or not prices.exists():
        pytest.skip("нужен лог и кэш цен")
    items = data.Items(config.read_json(prices, {}))
    total, old, courier = replay(log.read_text(encoding="utf-8").splitlines(), items)["9179838537"]
    assert (total, old) == (43358, 41958)
    assert courier == {"item_aghanims_shard": 1}


def test_find_dota_in_second_steam_library(tmp_path):
    """Dota на другом диске находится через libraryfolders.vdf."""
    from tools.install_cfg import find_dota

    steam, library = tmp_path / "Steam", tmp_path / "Lib"
    (steam / "steamapps").mkdir(parents=True)
    escaped = str(library).replace("\\", "\\\\")
    (steam / "steamapps" / "libraryfolders.vdf").write_text(f'"path"\t\t"{escaped}"', encoding="utf-8")
    cfg = library / "steamapps" / "common" / "dota 2 beta" / "game" / "dota" / "cfg"
    cfg.mkdir(parents=True)
    assert find_dota([steam]) == cfg.parents[2]
    assert find_dota([tmp_path / "none"]) is None


def test_counter_reason_names_the_skill():
    table = config.read_json(config.CONFIG / "counters.json", {})
    assert all(set(t["heroes"]) == set(t["skills"]) for t in table.values())
    found = {i: (h, s) for i, h, s, _ in counters.advise(table, ["Juggernaut"], 3, Counter())}
    heroes, skills = found["item_heavens_halberd"]
    assert counters.explain(heroes, skills) == "Juggernaut (Blade Dance, Omnislash)"


@pytest.mark.parametrize("name,content,encoding", [
    (".env", "STRATZ_TOKEN=abc.def", "utf-8"), (".env.txt", 'STRATZ_TOKEN="abc.def"', "utf-8-sig"),
    ("token.txt", "STRATZ_TOKEN = Bearer abc.def ", "utf-16"), (".env", "eyJabc.def", "utf-8")])
def test_token_file_is_forgiving(tmp_path, monkeypatch, name, content, encoding):
    monkeypatch.setenv("STRATZ_TOKEN", "")
    (tmp_path / name).write_text(content, encoding=encoding)
    config.load_env(tmp_path)
    assert os.environ["STRATZ_TOKEN"] in ("abc.def", "eyJabc.def")


def test_edge_drag_resizes():
    from PySide6.QtCore import QPoint, QRect
    from overlay.ui.hud import edges_at, resize_factor
    rect = QRect(100, 100, 200, 50)
    assert edges_at(rect, QPoint(300, 120)) == "r" and edges_at(rect, QPoint(100, 150)) == "lb"
    assert edges_at(rect, QPoint(200, 125)) == "" and edges_at(rect, QPoint(400, 125)) == ""
    assert resize_factor(200, 50, "r", 100, 0) == 1.5 and resize_factor(200, 50, "l", 100, 0) == 0.5
    assert resize_factor(200, 50, "rb", 20, 25) == 1.5


def test_scale_is_per_block_and_limited():
    from overlay.ui.hud import Hud
    hud = Hud.__new__(Hud)
    hud.settings = {"scales": {"rune": 1.5, "lotus": 9}}
    assert (hud.scale_of("rune"), hud.scale_of("lotus"), hud.scale_of("wisdom")) == (1.5, 2.5, 1.0)


def test_hotkeys_parse_and_defaults():
    assert hotkeys.parse("F8") == (0, 0x77) and hotkeys.parse("Ctrl+F1") == (2, 0x70)
    assert hotkeys.parse("Ctrl+Shift+B") == (6, ord("B"))
    assert hotkeys.parse("B") is None and hotkeys.parse("Shift+1") is None and hotkeys.parse("Ctrl+Esc") is None
    keys = [config.DEFAULTS[k] for k in ("hotkey_menu", "hotkey_hud", "hotkey_layout")]
    keys += [v for v in config.DEFAULTS["binds"].values() if v]
    assert len(keys) == len(set(keys)) and all(hotkeys.parse(k) for k in keys)


def test_shop_opens_by_gold_click_or_key_and_closes():
    from overlay.ui.shop import ShopState
    shop = ShopState()
    assert not shop.update(True, False, False, False)      # клик мимо золота
    shop.update(False, False, False, False)
    assert shop.update(True, False, False, True)           # клик по золоту
    assert shop.update(True, False, False, True)           # кнопку держат: без повторов
    shop.update(False, False, False, True)
    assert not shop.update(True, False, False, True)       # второй клик закрывает
    assert shop.update(False, True, False, False)          # клавиша лавки
    assert not shop.update(False, False, True, False)      # Esc


def test_old_f9_is_moved_away_from_dota_pause(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "USER", tmp_path)
    config.write_json(tmp_path / "settings.json", {"hotkey_hud": "F9", "features": {"build": True}})
    loaded = config.load_settings()
    assert loaded["hotkey_hud"] == "Ctrl+F9" and "build" not in loaded["features"]
    config.write_json(tmp_path / "settings.json", {"hotkey_hud": "F9", "version": 6})
    assert config.load_settings()["hotkey_hud"] == "F9"       # выбрано вами уже в новой версии


@pytest.mark.parametrize("mine,wanted,level", [
    (8999, 10000, "alert"), (9000, 10000, "info"), (9999, 10000, "info"),
    (10000, 10000, "good"), (12000, 10000, "good"), (500, None, "info")])
def test_networth_colour(mine, wanted, level):
    assert farm.networth_level(mine, wanted) == level


def test_settings_are_carried_over_from_old_folder(tmp_path, monkeypatch):
    old = tmp_path / "dota2-overlay-v6" / "dota2-overlay"
    new = tmp_path / "dota2-overlay-v7" / "dota2-overlay"
    config.write_json(old / "config" / "settings.json", {"hotkey_menu": "F6", "position": 5, "version": 6})
    config.write_json(old / "data" / "state.json", {"match": "1"})
    new.mkdir(parents=True)
    monkeypatch.setattr(config, "USER", tmp_path / "user")
    monkeypatch.setattr(config, "DATA", tmp_path / "user" / "data")
    assert config.migrate(new) == old / "config" / "settings.json"
    loaded = config.load_settings()
    assert (loaded["hotkey_menu"], loaded["position"]) == ("F6", 5) and (config.DATA / "state.json").exists()
    loaded["font"] = "Play"
    config.save_settings(loaded)
    assert config.migrate(new) is None and config.load_settings()["font"] == "Play"   # старое не затирает новое


def test_removed_features_leave_old_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "USER", tmp_path)
    config.write_json(tmp_path / "settings.json", {
        "version": 7, "wards": {}, "exercises": {}, "features": {"training": True, "counters": True},
        "binds": {"ward_sentry": "Ctrl+F8"}, "colors": {"counter": "#000000"}})
    loaded = config.load_settings()
    assert "wards" not in loaded and "exercises" not in loaded and "ward_sentry" not in loaded["binds"]
    assert "training" not in loaded["features"] and "counter" not in loaded["colors"]
    assert loaded["features"]["counters"] is False
    loaded["features"]["counters"] = True                    # включили снова: выбор сохраняется
    config.save_settings(loaded)
    assert config.load_settings()["features"]["counters"] is True


def test_pixel_font_is_shipped():
    from overlay.ui.theme import FONTS
    assert "Monocraft" in FONTS.values()
    assert (config.ROOT / "assets" / "fonts" / "Monocraft-Regular.ttf").exists()


def test_cfg_install_reports_missing_dota(tmp_path):
    from tools.install_cfg import install
    ok, text = install(tmp_path)
    assert not ok and "Не нашёл" in text
    (tmp_path / "game" / "dota" / "cfg").mkdir(parents=True)
    ok, text = install(tmp_path)
    assert ok and (tmp_path / "game/dota/cfg/gamestate_integration/gamestate_integration_overlay.cfg").exists()
