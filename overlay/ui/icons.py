"""Значки: свои SVG для показателей и картинки предметов и героев из CDN Steam (кэш на диске)."""
import logging
import threading

import requests
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..config import DATA

CDN = "https://cdn.cloudflare.steamstatic.com"


def _circle(color, body):
    """Цветной кружок с белым рисунком внутри."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            f'<circle cx="12" cy="12" r="11.5" fill="{color}"/><g fill="#fff" stroke="#fff" stroke-width="0">{body}</g></svg>')


def _line(d):
    """Белая линия."""
    return f'<path d="{d}" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'


SVG = {
    "networth": _circle("#D79B12", '<ellipse cx="12" cy="8" rx="6" ry="2.6"/>'
                        + _line("M6 12c0 1.4 2.7 2.6 6 2.6s6-1.2 6-2.6M6 16c0 1.4 2.7 2.6 6 2.6s6-1.2 6-2.6")),
    "gpm": _circle("#C9821A", _line("M5 16l5-5 3 3 6-7M14 7h5v5")),
    "xpm": _circle("#6D5BD0", '<path d="M12 4l2.4 5 5.4.7-4 3.8 1 5.4-4.8-2.7-4.8 2.7 1-5.4-4-3.8 5.4-.7z"/>'),
    "buyback": _circle("#2E9E6A", _line("M7 9a6 6 0 1 1-1 5M7 4v5h5")),
    "warning": _circle("#D64545", _line("M12 6v7") + '<circle cx="12" cy="17.5" r="1.6"/>'),
    "lotus": _circle("#C2418C", '<path d="M12 5c3 3 3 7 0 10-3-3-3-7 0-10zM4.5 10c4 0 6.5 2 7 6-4 0-6.5-2-7-6z'
                                 'M19.5 10c-4 0-6.5 2-7 6 4 0 6.5-2 7-6z"/>' + _line("M7 19h10")),
    "rune": _circle("#1786B8", '<path d="M12 4l6 8-6 8-6-8z"/>'),
    "wisdom": _circle("#7A4FC4", _line("M12 8c-2-2-5-2-7-1v10c2-1 5-1 7 1 2-2 5-2 7-1V7c-2-1-5-1-7 1zM12 8v10")),
    "tormentor": _circle("#C76A12", _line("M12 4l7 8-7 8-7-8zM12 8v8M8 12h8")),
    "game": _circle("#3B6FD8", '<path d="M9 7l9 5-9 5z"/>'),
    "enemy": _circle("#B23A48", _line("M7 7l10 10M17 7L7 17")),
    "goals": _circle("#2E9E6A", _line("M12 5a7 7 0 1 0 .1 0M12 10a2 2 0 1 0 .1 0")),
    "hud": _circle("#4A5568", _line("M6 6h5v5H6zM13 6h5v5h-5zM6 13h5v5H6zM13 13h5v5h-5z")),
    "bell": _circle("#1786B8", _line("M7 16h10c-1-1-1.5-3-1.5-5a3.5 3.5 0 0 0-7 0c0 2-.5 4-1.5 5M11 19h2")),
    "gear": _circle("#4A5568", _line("M12 8.5a3.5 3.5 0 1 0 .1 0M12 4v2M12 18v2M4 12h2M18 12h2")),
}


class Icons:
    def __init__(self, items, heroes, folder=None):
        self.items, self.heroes = items, heroes
        self.folder = folder or DATA / "icons"
        self.loading = set()                      # что уже качается
        self.cache = {}                           # готовые картинки

    def pixmap(self, key, size):
        """key: 'svg:gpm', 'item:item_blink' или 'hero:25'. Пока картинка качается - None."""
        if (key, size) in self.cache:
            return self.cache[(key, size)]
        kind, name = key.split(":", 1)
        if kind == "svg":
            result = QPixmap(size, size)
            result.fill(Qt.transparent)
            painter = QPainter(result)
            QSvgRenderer(QByteArray(SVG[name].encode())).render(painter, QRectF(0, 0, size, size))
            painter.end()
        else:
            result = self._picture(kind, name, size)
        if result is not None:
            self.cache[(key, size)] = result
        return result

    def icon(self, key):
        picture = self.pixmap(key, 32)
        return QIcon(picture) if picture else QIcon()

    def _picture(self, kind, name, size):
        path = self.folder / f"{kind}_{name}.png"
        if path.exists():
            picture = QPixmap(str(path))
            return None if picture.isNull() else picture.scaledToHeight(size, Qt.SmoothTransformation)
        url = self.items.image.get(name) if kind == "item" else self.heroes.image.get(int(name))
        if url and path not in self.loading:
            self.loading.add(path)
            threading.Thread(target=self._download, args=(CDN + url, path), daemon=True).start()
        return None

    def _download(self, url, path):
        try:
            response = requests.get(url, timeout=15)
            response.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(response.content)
            tmp.replace(path)                     # файл появляется целиком
        except (requests.RequestException, OSError) as error:
            logging.warning("значок не скачан: %s", error)
