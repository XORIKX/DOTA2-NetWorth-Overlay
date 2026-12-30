"""Запуск: python main.py  (--menu сразу открыть меню)."""
import logging
import os
import sys
import threading
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox
from werkzeug.serving import make_server

from overlay import data
from overlay.config import CONFIG, USER, load_env, load_settings, read_json
from overlay.engine import Engine
from overlay.gsi import create_app
from overlay.opendota import Cache
from overlay.stratz import Stratz
from overlay.ui.hotkeys import Hotkeys
from overlay.ui.hud import Hud
from overlay.ui.icons import Icons
from overlay.ui.menu import Menu
from overlay.ui.theme import load_fonts
from tools.install_cfg import cfg_text, install


def setup_exe(app_dir):
    """Только для .exe: журнал в файл и установка cfg (без консоли и run.bat)."""
    USER.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=USER / "overlay.log", level=logging.WARNING, encoding="utf-8")
    ok, text = install(os.environ.get("DOTA_PATH"))
    logging.warning(text)
    marker = USER / "cfg_installed.txt"
    if ok and marker.exists():                 # об успехе сообщаем один раз
        return
    if ok:
        marker.write_text(text, encoding="utf-8")
    else:                                      # кладём файл рядом с программой для ручного копирования
        copy_to = app_dir / "gamestate_integration_overlay.cfg"
        copy_to.write_text(cfg_text(load_settings()["port"], os.environ.get("GSI_TOKEN", "")), encoding="utf-8")
        text += (f"\nСкопируйте файл {copy_to} в папку\n"
                 "dota 2 beta\\game\\dota\\cfg\\gamestate_integration")
    (QMessageBox.information if ok else QMessageBox.warning)(None, "Оверлей", text)


def main():
    load_env()                                             # секреты из .env
    settings = load_settings()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)                   # закрытие меню не закрывает программу
    load_fonts()
    if getattr(sys, "frozen", False):
        setup_exe(Path(sys.executable).parent)
    try:
        items = data.Items(data.fetch("items"))            # цены предметов
        heroes = data.Heroes(data.fetch("heroes"), read_json(CONFIG / "aliases.json", {}))
        cache = Cache()
        engine = Engine(settings, items, heroes, cache, Stratz())
        server = make_server("127.0.0.1", settings["port"],  # только локальный компьютер
                             create_app(engine.handle, os.environ.get("GSI_TOKEN", "")), threaded=False)
    except (RuntimeError, OSError, SystemExit) as error:   # нет данных или порт занят
        QMessageBox.critical(None, "Оверлей", f"Не удалось запуститься: {error}")
        return 1
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # не засорять консоль
    threading.Thread(target=server.serve_forever, daemon=True).start()

    icons = Icons(items, heroes)
    hud = Hud(engine, settings, icons)
    menu = Menu(engine, settings, icons, hud)
    keys = Hotkeys()
    actions = {"hotkey_menu": menu.toggle, "hotkey_hud": hud.toggle, "hotkey_layout": hud.toggle_edit,
               "game_menu": lambda: menu.toggle_page("Игра"), "enemy_menu": lambda: menu.toggle_page("Контрпредметы"),
               "goals_menu": lambda: menu.toggle_page("Предметы"), "keys_menu": lambda: menu.toggle_page("Настройки")}

    def bind():
        """(Пере)назначает клавиши из настроек."""
        chosen = {name: menu.bind_of(name) for name in actions}
        return keys.start({name: text for name, text in chosen.items() if text})

    keys.pressed.connect(lambda name: actions[name]())
    keys.failed.connect(menu.keys_failed)
    menu.rebind = bind
    if not bind() or "--menu" in sys.argv:
        menu.show()
    if not getattr(sys, "frozen", False):                  # в .exe консоли нет
        print(f"Оверлей запущен, порт {settings['port']}. Меню: {settings['hotkey_menu']}, HUD: {settings['hotkey_hud']}, расстановка: {settings['hotkey_layout']}")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
