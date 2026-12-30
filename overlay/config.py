"""Настройки и секреты: всё лежит отдельно от кода."""
import copy                      # глубокая копия значений по умолчанию
import json                      # чтение и запись JSON
import os                        # переменные окружения
import shutil                    # перенос старых файлов
import sys                       # чтобы узнать, запущены ли мы из .exe
from pathlib import Path         # удобные пути к файлам

# В .exe папки config и data лежат рядом с программой, иначе в корне проекта.
ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"         # справочники программы (тайминги, контрпредметы)


def user_dir():
    """Папка пользователя вне программы: настройки переживают закрытие и новые версии."""
    if os.environ.get("OVERLAY_HOME"):                       # можно указать свою
        return Path(os.environ["OVERLAY_HOME"])
    appdata = os.environ.get("APPDATA")                      # есть в Windows
    return Path(appdata) / "DotaOverlay" if appdata else Path.home() / ".config" / "DotaOverlay"


USER = user_dir()                # здесь settings.json
DATA = USER / "data"             # кэш и состояние матча

DEFAULTS = {                     # значения, если в settings.json чего-то нет
    "port": 3001,                # порт, на который Dota шлёт данные
    "position": 3,               # ваша позиция: 3, 4 или 5
    "turbo": False,              # режим Turbo (GSI его не сообщает, включается вручную)
    "enemies": [],               # id вражеских героев (выбираются в меню)
    "goals": [],                 # мои цели: [{"item": "item_blink", "paused": false}]
    "features": {"networth": True, "gpm": True, "xpm": True, "alerts": True, "buyback": True,
                 "reminders": True, "goals": True, "counters": False, "lotus": True, "rune": True,
                 "wisdom": True},
    "target_level": 0.5,         # желаемый уровень: 0.5 средний, 0.7 хороший, 0.9 отличный
    "colors": {"lotus": "#FF7AC8", "rune": "#5AD1FF", "wisdom": "#B58CFF",   # цвета уведомлений
               "tormentor": "#FFB347"},
    "layout": [],                # расположение блоков HUD (пусто = по умолчанию)
    "compare_networth": False,   # сравнение нетворса со STRATZ: выключено, пока не проверен минутный ряд
    "gold_reminder": 2000,       # напоминать, если накопилось столько золота
    "count_blessing": True,      # считать съеденный Aghanim's Scepter (проверьте в игре)
    "font_size": 14,             # размер шрифта HUD
    "hotkey_menu": "F8",         # открыть меню
    "hotkey_hud": "Ctrl+F9",     # не F9: это пауза в Dota; спрятать или показать HUD
    "hotkey_layout": "F10",      # расставить блоки мышью и закончить
    "binds": {"enemy_menu": "Ctrl+F3", "goals_menu": "Ctrl+F6", "game_menu": "", "keys_menu": ""},  # остальные клавиши
    "scales": {},                # масштаб блоков: {"rune": 1.5}
    "font": "Segoe UI",          # шрифт меню и HUD
    "hide_in_shop": True,        # прятать блоки над открытой лавкой
    "shop_key": "F4",            # клавиша лавки в самой Dota
    "shop": {},                  # где зона лавки и кнопка золота (двигаются в режиме F10)
    "version": 8,                # версия настроек
}


def read_json(path, default):
    """Читает JSON; если файла нет или он испорчен, возвращает default."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))  # читаем и разбираем
    except (OSError, ValueError):                                  # нет файла или битый JSON
        return default


def write_json(path, value):
    """Пишет JSON через временный файл, чтобы не испортить при сбое."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)     # создаём папку
    tmp = path.with_name(path.name + ".tmp")           # временный файл рядом
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)                              # атомарная замена


ENV_FILES = (".env", ".env.txt", "env.txt", "token.txt")   # Блокнот любит дописывать .txt


def clean_token(text):
    """Убирает всё лишнее вокруг токена: кавычки, STRATZ_TOKEN=, Bearer, пробелы и переносы."""
    text = str(text).strip().strip("\"' ")
    text = text.split("=", 1)[1] if text.upper().startswith("STRATZ_TOKEN") and "=" in text else text
    text = text.strip().strip("\"' ")
    if text.lower().startswith("bearer "):
        text = text[7:]
    return "".join(text.split())


def load_env(root=None):
    """Читает .env (или похожий файл) в переменные окружения."""
    for name in ENV_FILES:
        path = (root or ROOT) / name
        if not path.exists():
            continue
        raw = path.read_bytes()                              # Блокнот может сохранить в UTF-16
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="ignore")
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("eyJ"):                       # вставили только сам токен
                line = "STRATZ_TOKEN=" + line
            if "=" in line and not line.startswith("#"):
                key, value = (part.strip() for part in line.split("=", 1))
                value = clean_token(value) if key == "STRATZ_TOKEN" else value
                if value and not os.environ.get(key):
                    os.environ[key] = value


def find_old(root=None):
    """settings.json прошлой версии: в папке программы или в соседних распакованных папках."""
    root = root or ROOT
    found = []
    for base, pattern in ((root, "config/settings.json"), (root.parent, "*/config/settings.json"),
                          (root.parent.parent, "*/config/settings.json"), (root.parent.parent, "*/*/config/settings.json")):
        try:
            found += [p for p in base.glob(pattern) if "hotkey_menu" in read_json(p, {})]  # только наши
        except OSError:                                                  # чужая закрытая папка
            continue
    return max(found, key=lambda p: p.stat().st_mtime, default=None)     # самый свежий


def migrate(root=None):
    """Один раз переносит настройки и историю из старой папки. Возвращает откуда или None."""
    target = USER / "settings.json"
    if target.exists():
        return None
    old = find_old(root)
    if not old:
        return None
    USER.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(old, target)
    for path in (old.parent.parent / "data").glob("*.json"):             # состояние матча и кэш
        DATA.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, DATA / path.name)
    return old


def load_settings():
    """settings.json поверх значений по умолчанию."""
    migrate()
    user = read_json(USER / "settings.json", {})
    merged = {**copy.deepcopy(DEFAULTS), **user}                           # пользовательское важнее
    if user and user.get("version", 0) < 6 and merged["hotkey_hud"] == "F9":  # F9 это пауза в Dota
        merged["hotkey_hud"] = DEFAULTS["hotkey_hud"]
    old_version = user.get("version", 0)
    merged["version"] = DEFAULTS["version"]
    for key in ("features", "colors", "binds"):                     # вложенные словари объединяем отдельно
        merged[key] = {**DEFAULTS[key], **user.get(key, {})}
    for key in ("features", "colors", "binds"):                     # убираем то, чего в программе больше нет
        merged[key] = {k: v for k, v in merged[key].items() if k in DEFAULTS[key]}
    for key in ("wards", "camera_key", "camera_locked", "ward_scale", "exercises"):
        merged.pop(key, None)
    if user and old_version < 8:                                    # контрпредметы теперь только в меню
        merged["features"]["counters"] = False
    return merged


def save_settings(settings):
    write_json(USER / "settings.json", settings)     # сохраняем выбор из меню
