"""Оформление: шрифты из assets/fonts и стиль меню."""
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase, QPainter, QPen
from PySide6.QtWidgets import QCheckBox

BASE = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
# название в меню -> имя семейства; шрифты свободные (OFL), все с кириллицей
FONTS = {"Обычный (Segoe UI)": "Segoe UI", "Play": "Play", "Russo One": "Russo One",
         "Philosopher": "Philosopher", "Fira Condensed": "Fira Sans Condensed",
         "Пиксельный (Minecraft)": "Monocraft"}
GOLD, TEXT, MUTED = "#E5B865", "#ECE6DA", "#958F86"


def load_fonts():
    """Подключает шрифты из папки программы (в Windows ставить их не нужно)."""
    for path in sorted((BASE / "assets" / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))


def menu_style(font):
    return f"""
QWidget {{ color:{TEXT}; font-family:'{font}'; font-size:14px; }}
QWidget#root {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #191B23, stop:0.6 #12141B, stop:1 #1B1416); }}
QWidget#side {{ background:rgba(8,9,13,210); border-right:1px solid rgba(229,184,101,45); }}
QLabel#brand {{ color:{GOLD}; font-size:22px; font-weight:bold; letter-spacing:3px; }}
QListWidget#nav {{ background:transparent; border:0; outline:0; padding:4px 10px; }}
QListWidget#nav::item {{ padding:11px 10px; margin:2px 0; border-radius:10px; border-left:3px solid transparent; }}
QListWidget#nav::item:hover {{ background:rgba(255,255,255,14); }}
QListWidget#nav::item:selected {{ color:#FFF3D6; border-left:3px solid {GOLD};
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(194,60,42,150), stop:1 rgba(194,60,42,20)); }}
QLabel#title {{ font-size:26px; font-weight:bold; color:#FFF3D6; }}
QLabel#hint {{ color:{MUTED}; font-size:12px; }}
QLabel#head {{ color:{GOLD}; font-size:13px; font-weight:bold; letter-spacing:1px; }}
QFrame#card {{ background:rgba(255,255,255,9); border:1px solid rgba(255,255,255,20); border-radius:14px; }}
QFrame#line {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {GOLD}, stop:1 rgba(229,184,101,0)); border:0; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background:transparent; border:0; }}
QListWidget {{ background:rgba(0,0,0,90); border:1px solid rgba(255,255,255,18); border-radius:10px; padding:4px; outline:0; }}
QListWidget::item {{ padding:6px; border-radius:6px; }} QListWidget::item:hover {{ background:rgba(255,255,255,14); }}
QListWidget::item:selected {{ background:rgba(229,184,101,55); color:#FFF3D6; }}
QLineEdit, QComboBox, QSpinBox, QKeySequenceEdit QLineEdit {{ background:rgba(0,0,0,110);
    border:1px solid rgba(255,255,255,30); border-radius:9px; padding:7px 10px; selection-background-color:#8A5A22; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border:1px solid {GOLD}; }}
QComboBox QAbstractItemView {{ background:#1B1D25; border:1px solid #4A4030; selection-background-color:#4A3A20; }}
QPushButton {{ background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #343846, stop:1 #252833);
    border:1px solid rgba(255,255,255,30); border-radius:9px; padding:9px 16px; }}
QPushButton:hover {{ border:1px solid {GOLD}; color:#FFF3D6; }}
QPushButton:pressed {{ background:#20222B; }}
QPushButton#main {{ background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #C9482F, stop:1 #8E2A1D);
    border:1px solid #E5775C; font-weight:bold; }}
QListWidget::indicator {{ width:15px; height:15px; border:1px solid {MUTED}; border-radius:4px; }}
QListWidget::indicator:checked {{ background:{GOLD}; border:1px solid {GOLD}; }}
QScrollBar:vertical {{ background:transparent; width:9px; }}
QScrollBar::handle:vertical {{ background:rgba(229,184,101,90); border-radius:4px; min-height:30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
"""


class Switch(QCheckBox):
    """Переключатель вместо обычной галочки."""

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 56, 30)

    minimumSizeHint = sizeHint

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        track = QRectF(1, (self.height() - 20) / 2, 38, 20)
        painter.setPen(QPen(QColor(GOLD) if on or self.hasFocus() else QColor("#5A5A62"), 1))
        painter.setBrush(QColor("#8A5A22") if on else QColor("#23252E"))
        painter.drawRoundedRect(track, 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#FFE3A8") if on else QColor("#8D8A84"))
        painter.drawEllipse(QRectF(track.x() + (21 if on else 3), track.y() + 3, 14, 14))
        painter.setPen(QColor(TEXT if on else MUTED))
        painter.drawText(self.rect().adjusted(50, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())
