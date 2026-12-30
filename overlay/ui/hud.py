"""HUD из отдельных блоков. Обычно клики проходят в игру; в режиме расстановки блоки таскаются мышью."""
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..config import save_settings
from ..engine import Row
from .layout import CENTERED, default_layout, merge, normalize, split
from .shop import Area, ShopState, default_areas, poll

TITLES = {"networth": "Нетворс", "gpm": "GPM", "xpm": "XPM", "lotus": "Лотос", "rune": "Руны",
          "wisdom": "Висдом", "alerts": "Уведомления",
          "buyback": "Байбек", "reminders": "Напоминания", "goals": "Предметы",
          "counters": "Контрпредметы"}
WRAP = {"counters": 330, "alerts": 440}   # ширина текста при масштабе 100%
SNAP = 8   # с какого расстояния (в пикселях) блоки склеиваются
EDGE = 7       # на каком расстоянии от края блока можно тянуть размер


def clamp(scale):
    return round(min(max(scale, 0.6), 2.5), 2)


def edges_at(rect, point):
    """Какие края прямоугольника под мышью: строка из l, r, t, b (пусто - никакие)."""
    if not rect.adjusted(-EDGE, -EDGE, EDGE, EDGE).contains(point):
        return ""
    x, y = point.x(), point.y()
    across = "r" if abs(x - rect.right()) <= EDGE else "l" if abs(x - rect.left()) <= EDGE else ""
    down = "b" if abs(y - rect.bottom()) <= EDGE else "t" if abs(y - rect.top()) <= EDGE else ""
    return across + down


def resize_factor(width, height, edges, dx, dy):
    """Во сколько раз изменить масштаб, если край edges сдвинули на (dx, dy)."""
    factors = []
    if "r" in edges or "l" in edges:
        factors.append((width + (dx if "r" in edges else -dx)) / max(width, 1))
    if "b" in edges or "t" in edges:
        factors.append((height + (dy if "b" in edges else -dy)) / max(height, 1))
    return max(factors, key=lambda f: abs(f - 1))


class Block(QWidget):
    """Одно окно HUD: один параметр или несколько склеенных."""

    def __init__(self, hud, group):
        super().__init__()
        self.hud, self.group = hud, group
        self.shown = None        # что сейчас нарисовано
        self.drag = None         # смещение мыши при перетаскивании
        self.setAttribute(Qt.WA_TranslucentBackground)     # прозрачный фон
        self.setAttribute(Qt.WA_ShowWithoutActivating)     # не забирает фокус
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.frame = QFrame(objectName="card")
        outer.addWidget(self.frame)
        direction = QHBoxLayout if group["dir"] == "h" else QVBoxLayout
        self.box = direction(self.frame)
        self.restyle()
        self.set_edit(hud.edit)

    def restyle(self):
        """Отступы под текущий масштаб."""
        scale = self.hud.scale_of(self.group["items"][0])
        self.box.setContentsMargins(*(round(v * scale) for v in (10, 6, 12, 6)))
        self.box.setSpacing(round((16 if self.group["dir"] == "h" else 6) * scale))

    def set_edit(self, edit):
        flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
        if not edit:
            flags |= Qt.WindowTransparentForInput          # клики проходят в игру
        self.setWindowFlags(flags)
        border = "2px dashed #5AD1FF" if edit else "1px solid rgba(229,184,101,80)"
        self.frame.setStyleSheet("#card { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(30,30,40,218), "
                                 f"stop:1 rgba(12,13,19,205)); border: {border}; border-radius: 12px; }}")
        self.setCursor(Qt.SizeAllCursor if edit else Qt.ArrowCursor)
        self.shown = None

    def draw(self, content):
        """content: ((блок, ((строка, готовые значки), ...)), ...). Перерисовываем только при изменениях."""
        if content == self.shown:
            return
        self.shown = content
        while self.box.count():                            # убираем старое
            widget = self.box.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        for key, rows in content:
            part = self.part(key, rows)
            self.box.addWidget(part)
            part.show()                    # сразу, иначе размер окна посчитается без него
        self.box.activate()
        self.layout().activate()
        self.place()

    def part(self, key, rows):
        """Виджет одного параметра в своём масштабе."""
        scale = self.hud.scale_of(key)

        def px(value):
            return max(1, round(value * scale))

        size = self.hud.settings["font_size"]
        font = px(size + 3 if key == "alerts" else size)
        part = QWidget()
        lines = QVBoxLayout(part)
        lines.setContentsMargins(0, 0, 0, 0)
        lines.setSpacing(px(4))
        for row, pictures in rows:
            line = QWidget()
            cells = QHBoxLayout(line)
            cells.setContentsMargins(0, 0, 0, 0)
            cells.setSpacing(px(6))
            for number, name in enumerate(pictures):
                big = size + (16 if key == "alerts" else 9) if number == 0 else size + 5
                pixmap = self.hud.icons.pixmap(name, px(big))
                if pixmap:
                    image = QLabel()
                    image.setPixmap(pixmap)
                    cells.addWidget(image)
            text = QLabel(row.text)
            text.setTextFormat(Qt.PlainText)
            text.setStyleSheet(f"color: {row.color}; font: bold {font}px '{self.hud.settings['font']}';")
            text.ensurePolished()
            if key in WRAP and text.sizeHint().width() > px(WRAP[key]):   # длинный текст переносим
                text.setWordWrap(True)
                text.setFixedWidth(px(WRAP[key]))
            cells.addWidget(text)
            cells.addStretch()
            lines.addWidget(line)
        return part

    def place(self):
        """Ставит окно по сохранённым координатам, не давая уйти за экран."""
        if self.drag is not None:
            return
        screen = QGuiApplication.primaryScreen().geometry()
        width, height = self.sizeHint().width(), self.sizeHint().height()
        x = self.group["x"] - (width // 2 if self.group["items"][0] in CENTERED else 0)
        x = max(screen.left(), min(x, screen.right() - width))
        y = max(screen.top(), min(self.group["y"], screen.bottom() - height))
        self.setGeometry(x, y, width, height)

    def mousePressEvent(self, event):
        if self.hud.edit and event.button() == Qt.LeftButton:
            self.drag = event.globalPosition().toPoint() - self.pos()
        elif self.hud.edit and event.button() == Qt.RightButton:
            QTimer.singleShot(0, lambda: self.hud.split_block(self.group))  # разделить склеенный блок

    def wheelEvent(self, event):
        if self.hud.edit and event.angleDelta().y():       # колесо меняет масштаб
            step = 0.1 if event.angleDelta().y() > 0 else -0.1
            QTimer.singleShot(0, lambda: self.hud.zoom(self.group["items"], step))

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            self.move(event.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, event):
        if self.drag is not None:
            self.drag = None
            QTimer.singleShot(0, lambda: self.hud.dropped(self))


class Grip(QWidget):
    """Голубая полоска на краю блока (только в режиме расстановки): тянете её - меняется размер."""
    CURSORS = {"l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor, "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
               "lt": Qt.SizeFDiagCursor, "rb": Qt.SizeFDiagCursor, "rt": Qt.SizeBDiagCursor, "lb": Qt.SizeBDiagCursor}

    def __init__(self, hud):
        super().__init__()
        self.hud, self.block, self.edges, self.start = hud, None, "", None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    def attach(self, block, edges):
        self.block, self.edges = block, edges
        r = block.geometry()
        x = r.right() if "r" in edges else r.left()
        y = r.bottom() if "b" in edges else r.top()
        if len(edges) == 2:                                  # угол
            self.setGeometry(x - 9, y - 9, 18, 18)
        elif edges in ("l", "r"):
            self.setGeometry(x - EDGE, r.top(), 2 * EDGE, r.height())
        else:
            self.setGeometry(r.left(), y - EDGE, r.width(), 2 * EDGE)
        self.setCursor(self.CURSORS[edges])
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 2))     # почти прозрачный фон ловит мышь
        bar = self.rect()
        if len(self.edges) == 1:
            bar = bar.adjusted(5, 3, -5, -3) if self.edges in ("l", "r") else bar.adjusted(3, 5, -3, -5)
        else:
            bar = bar.adjusted(4, 4, -4, -4)
        painter.fillRect(bar, QColor(90, 209, 255, 220))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.block:
            items = self.block.group["items"]
            self.start = (event.globalPosition().toPoint(), QRect(self.block.geometry()),
                          {key: self.hud.scale_of(key) for key in items})

    def mouseMoveEvent(self, event):
        if self.start:
            self.hud.resize_block(self.block, self.edges, self.start, event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event):
        if self.start:
            self.start = None
            self.hud.save()
            self.hide()


class Hud:
    """Управляет всеми блоками."""

    def __init__(self, engine, settings, icons):
        self.engine, self.settings, self.icons = engine, settings, icons
        self.edit, self.visible, self.blocks = False, True, []
        self.menu_open = False      # пока открыто меню, всплывающие уведомления не показываем
        self.grip = Grip(self)
        self.shop, self.areas = ShopState(), []
        screen = QGuiApplication.primaryScreen().geometry()
        self.layout = normalize(settings["layout"], default_layout(screen.width(), screen.height()))
        self.done = QPushButton("Готово: сохранить расположение\nтащите мышью, тяните за край, чтобы изменить размер; правая кнопка разделяет\nрамки «Зона лавки» и «Кнопка золота» поставьте на свою лавку и своё золото")
        self.done.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.done.setStyleSheet("background:#2E9E6A; color:white; font:bold 15px 'Segoe UI';"
                                "padding:12px 18px; border:0;")
        self.done.clicked.connect(self.toggle_edit)
        self.done.adjustSize()
        self.done.move(screen.center().x() - self.done.width() // 2, screen.center().y())
        self.rebuild()
        self.timer = QTimer()                              # обновление 4 раза в секунду
        self.timer.timeout.connect(self.refresh)
        self.timer.start(250)
        self.hover = QTimer()                              # в расстановке следим, не на краю ли блока мышь
        self.hover.timeout.connect(self.watch_cursor)
        self.hover.start(50)
        self.watcher = QTimer()                            # следим за лавкой
        self.watcher.timeout.connect(self.watch_shop)
        self.watcher.start(20)

    def area(self, name):
        """Прямоугольник зоны лавки (zone) или кнопки золота (gold)."""
        saved = self.settings["shop"].get(name)
        return QRect(*(saved or default_areas(QGuiApplication.primaryScreen().geometry())[name]))

    def set_area(self, name, rect):
        self.settings["shop"] = {**self.settings["shop"], name: rect}
        save_settings(self.settings)

    def watch_shop(self):
        if self.edit or not self.settings["hide_in_shop"]:
            changed, self.shop.open = self.shop.open, False
        else:
            was = self.shop.open
            changed = was != poll(self.shop, self.settings["shop_key"], self.area("gold"))
        if changed:
            self.refresh()

    def covers_shop(self, block):
        return self.shop.open and not self.edit and block.geometry().intersects(self.area("zone"))

    def scale_of(self, key):
        return clamp(self.settings["scales"].get(key, 1.0))

    def zoom(self, keys, step):
        for key in keys:
            self.settings["scales"][key] = clamp(self.scale_of(key) + step)
        save_settings(self.settings)
        self.rebuild()

    def watch_cursor(self, point=None):
        """Ручка изменения размера. Только в режиме расстановки: в игре блоки мышь не ловят."""
        if not self.edit:
            self.grip.start = None
            self.grip.hide()
            return
        if self.grip.start or any(block.drag is not None for block in self.blocks):
            return
        point = point or QCursor.pos()
        found = next(((b, edges_at(b.geometry(), point)) for b in self.blocks
                      if b.isVisible() and edges_at(b.geometry(), point)), None)
        if found is None:
            self.grip.hide()
        elif not self.grip.isVisible() or (self.grip.block, self.grip.edges) != found:
            self.grip.attach(*found)

    def resize_block(self, block, edges, start, point):
        """Масштаб блока идёт за мышью, противоположный край стоит на месте."""
        origin, rect, scales = start
        delta = point - origin
        factor = resize_factor(rect.width(), rect.height(), edges, delta.x(), delta.y())
        new = {key: clamp(value * factor) for key, value in scales.items()}
        if all(new[key] == self.scale_of(key) for key in new):
            return
        self.settings["scales"].update(new)
        block.restyle()
        content, block.shown = block.shown, None
        block.draw(content)
        size = block.sizeHint()
        x = rect.right() + 1 - size.width() if "l" in edges else rect.left()
        y = rect.bottom() + 1 - size.height() if "t" in edges else rect.top()
        block.group["x"] = x + size.width() // 2 if block.group["items"][0] in CENTERED else x
        block.group["y"] = y
        block.place()

    def rebuild(self):
        self.grip.hide()
        for block in self.blocks:
            block.hide()
            block.deleteLater()
        self.blocks = [Block(self, group) for group in self.layout]
        self.refresh()

    def refresh(self):
        view = self.engine.view()
        for block in self.blocks:
            content = []
            for key in block.group["items"]:
                rows = view.get(key) or []
                if not rows and self.edit:                 # пустой блок виден при расстановке
                    rows = [Row((), TITLES[key])]
                if rows:
                    # готовые значки входят в сравнение: докачалась картинка - блок перерисуется
                    content.append((key, tuple((row, tuple(i for i in row.icons if self.icons.pixmap(i, 24)))
                                               for row in rows)))
            block.draw(tuple(content))
            wanted = bool(content) and self.visible and not self.covers_shop(block)
            if self.menu_open and not self.edit and "alerts" in block.group["items"]:
                wanted = False
            if wanted != block.isVisible():
                block.setVisible(wanted)

    def toggle(self):
        self.visible = not self.visible
        self.grip.hide()
        self.refresh()

    def toggle_edit(self):
        self.edit = not self.edit
        self.visible = True
        self.grip.hide()
        for area in self.areas:
            area.hide()
            area.deleteLater()
        self.areas = []
        if self.edit and self.settings["hide_in_shop"]:     # рамки лавки под блоками
            for name, title, color in (("zone", "ЗОНА ЛАВКИ\nпока лавка открыта, блоки здесь прячутся", "#FFB347"),
                                       ("gold", "КНОПКА ЗОЛОТА", "#FFD700")):
                area = Area(title, color, self.area(name).getRect(), lambda rect, n=name: self.set_area(n, rect))
                area.show()
                self.areas.append(area)
        self.done.setVisible(self.edit)
        for block in self.blocks:
            block.hide()
            block.set_edit(self.edit)
        self.refresh()

    def save(self):
        self.settings["layout"] = self.layout
        save_settings(self.settings)

    def dropped(self, block):
        """Блок отпустили: запоминаем место и склеиваем, если он вплотную к другому."""
        rect, group = QRect(block.geometry()), block.group
        position = (rect.center().x() if group["items"][0] in CENTERED else rect.x(), rect.y())
        group["x"], group["y"] = position
        near = rect.adjusted(-SNAP, -SNAP, SNAP, SNAP)

        def overlap(block_):                            # насколько блоки соприкасаются
            common = near.intersected(block_.geometry())
            return common.width() * common.height()

        others = [o for o in self.blocks if o is not block and o.isVisible() and near.intersects(o.geometry())]
        if others:
            other = max(others, key=overlap)                # с самым близким
            target = other.geometry()
            dx = (rect.center().x() - target.center().x()) / max(target.width(), 1)
            dy = (rect.center().y() - target.center().y()) / max(target.height(), 1)
            beside = abs(dx) > abs(dy)             # сбоку или сверху/снизу
            merge(self.layout, other.group, group, "h" if beside else "v", (dx if beside else dy) < 0, position)
            self.save()
            self.rebuild()
            return
        self.save()

    def split_block(self, group):
        if len(group["items"]) > 1:
            split(self.layout, group)
            self.save()
            self.rebuild()

    def reset_layout(self):
        screen = QGuiApplication.primaryScreen().geometry()
        self.layout = default_layout(screen.width(), screen.height())
        self.save()
        self.rebuild()
