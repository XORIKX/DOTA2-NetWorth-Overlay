"""Лавка: прячет блоки, которые её перекрывают.
GSI не присылает признак открытой лавки, поэтому следим сами: клик по кнопке золота или клавиша лавки
открывают и закрывают, Esc закрывает. Читаем только мышь и клавиатуру Windows, в игру ничего не вмешиваем."""
import ctypes
import sys

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .hotkeys import KEYS

VK_LBUTTON, VK_ESCAPE = 0x01, 0x1B


def default_areas(screen):
    """Зона лавки и кнопка золота для лавки слева. Точное место вы двигаете мышью в режиме F10."""
    w, h = screen.width(), screen.height()
    return {"zone": [screen.x(), screen.y(), round(w * 0.25), round(h * 0.82)],
            "gold": [screen.x(), screen.y() + round(h * 0.93), round(w * 0.09), round(h * 0.07)]}


class ShopState:
    """Открыта ли лавка. Только логика, без Windows, поэтому проверяется тестами."""

    def __init__(self):
        self.open, self.before = False, (False, False)

    def update(self, click, key, escape, on_gold):
        """click и key - нажаты ли сейчас; реагируем только на момент нажатия."""
        was_click, was_key = self.before
        self.before = (click, key)
        if escape:
            self.open = False
        elif (click and not was_click and on_gold) or (key and not was_key):
            self.open = not self.open
        return self.open


def dota_is_active():
    """Сейчас активно окно Dota?"""
    user32 = ctypes.windll.user32
    title = ctypes.create_unicode_buffer(64)
    user32.GetWindowTextW(user32.GetForegroundWindow(), title, 64)
    return title.value.startswith("Dota 2")


def poll(state, key_name, gold):
    """Один опрос мыши и клавиатуры (только Windows). Возвращает, открыта ли лавка."""
    if sys.platform != "win32" or not dota_is_active():
        return state.open

    def down(code):
        return bool(ctypes.windll.user32.GetAsyncKeyState(code) & 0x8000)

    key = bool(key_name in KEYS and down(KEYS[key_name]))
    return state.update(down(VK_LBUTTON), key, down(VK_ESCAPE), gold.contains(QCursor.pos()))


class Area(QWidget):
    """Рамка в режиме расстановки: тащите, чтобы передвинуть; правый нижний угол меняет размер."""

    def __init__(self, title, color, rect, changed):
        super().__init__()
        self.title, self.color, self.changed, self.start = title, QColor(color), changed, None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setGeometry(QRect(*rect))

    def paintEvent(self, event):
        painter = QPainter(self)
        fill = QColor(self.color)
        fill.setAlpha(45)
        painter.fillRect(self.rect(), fill)
        painter.setPen(QPen(self.color, 2, Qt.DashLine))
        painter.drawRect(self.rect().adjusted(1, 1, -2, -2))
        painter.setPen(Qt.white)
        painter.drawText(self.rect().adjusted(6, 4, -6, -4), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self.title)
        painter.fillRect(QRect(self.width() - 16, self.height() - 16, 14, 14), self.color)

    def mousePressEvent(self, event):
        corner = QRect(self.width() - 20, self.height() - 20, 20, 20).contains(event.position().toPoint())
        self.start = (event.globalPosition().toPoint(), QRect(self.geometry()), corner)

    def mouseMoveEvent(self, event):
        if not self.start:
            return
        origin, rect, corner = self.start
        delta = event.globalPosition().toPoint() - origin
        if corner:
            self.resize(max(rect.width() + delta.x(), 60), max(rect.height() + delta.y(), 40))
        else:
            self.move(rect.topLeft() + delta)

    def mouseReleaseEvent(self, event):
        if self.start:
            self.start = None
            self.changed(list(self.geometry().getRect()))
