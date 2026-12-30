"""Кладёт файл GSI в папку Dota. Запуск: python tools/install_cfg.py "путь к dota 2 beta"."""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from overlay.config import load_env, load_settings  # noqa: E402

DEFAULT = r"C:\Program Files (x86)\Steam\steamapps\common\dota 2 beta"


def cfg_text(port, token=""):
    auth = f'    "auth" {{ "token" "{token}" }}\n' if token else ""
    sections = "".join(f'        "{n}" "1"\n' for n in ("provider", "map", "player", "hero", "items"))
    return ('"dota2 overlay"\n{\n'
            f'    "uri" "http://127.0.0.1:{port}/"\n'
            '    "timeout" "5.0"\n    "buffer" "0.0"\n    "throttle" "0.1"\n    "heartbeat" "10.0"\n'
            f'{auth}    "data"\n    {{\n{sections}    }}\n}}\n')


def steam_roots():
    """Где может стоять Steam: путь из реестра Windows и стандартная папка."""
    roots = []
    try:
        import winreg  # есть только в Windows
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))  # где стоит сам Steam
    except (ImportError, OSError):  # не Windows или Steam не записан в реестр
        pass
    roots.append(Path(r"C:\Program Files (x86)\Steam"))  # стандартная папка
    return roots


def find_dota(roots):
    """Ищет папку Dota во всех библиотеках Steam (они могут быть на других дисках)."""
    for root in roots:
        libraries = [root]  # основная библиотека
        vdf = root / "steamapps" / "libraryfolders.vdf"  # список остальных библиотек
        if vdf.is_file():
            text = vdf.read_text(encoding="utf-8", errors="ignore")
            libraries += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
        for library in libraries:
            dota = library / "steamapps" / "common" / "dota 2 beta"
            if (dota / "game" / "dota" / "cfg").is_dir():
                return dota
    return None


def install(dota=None):
    """Кладёт cfg в папку Dota. Возвращает (получилось, текст для человека)."""
    dota = Path(dota) if dota else find_dota(steam_roots()) or Path(DEFAULT)
    if not (dota / "game" / "dota" / "cfg").is_dir():
        return False, f"Не нашёл Dota в {dota}."
    folder = dota / "game" / "dota" / "cfg" / "gamestate_integration"
    target = folder / "gamestate_integration_overlay.cfg"
    try:
        folder.mkdir(exist_ok=True)
        target.write_text(cfg_text(load_settings()["port"], os.environ.get("GSI_TOKEN", "")), encoding="utf-8")
    except OSError as error:                       # нет прав на папку
        return False, f"Не смог записать {target}: {error}"
    text = f"Готово: {target}\nДобавьте в параметры запуска Dota: -gamestateintegration и перезапустите игру."
    old = folder / "gamestate_integration_networth.cfg"
    if old.exists():
        text += f"\nСтарый {old.name} шлёт данные на тот же порт, его можно удалить."
    return True, text


def main():
    load_env()
    ok, text = install(sys.argv[1] if len(sys.argv) > 1 else None)
    if not ok:
        sys.exit(f"{text} Запустите: install_cfg.bat \"путь к папке dota 2 beta\"")
    print(text)


if __name__ == "__main__":
    main()
