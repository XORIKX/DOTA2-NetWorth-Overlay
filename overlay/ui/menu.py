"""Меню: вкладки слева, значки, тёмная тема. Всё применяется и сохраняется сразу."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (QColorDialog, QComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QInputDialog, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from ..config import save_settings
from ..features.counters import explain
from .hotkeys import KEYS, parse
from .hud import TITLES
from .theme import FONTS, Switch, menu_style

LEVELS = [("Средний игрок (50%)", 0.5), ("Хороший (70%)", 0.7), ("Отличный (90%)", 0.9)]
BINDS = [("hotkey_menu", "Открыть или закрыть меню"), ("hotkey_hud", "Спрятать весь HUD"),
         ("hotkey_layout", "Расстановка блоков"),
         ("game_menu", "Меню: Игра"), ("enemy_menu", "Меню: Контрпредметы"),
         ("goals_menu", "Меню: Предметы"), ("keys_menu", "Меню: Настройки")]
COLOR_TITLES = {"lotus": "Лотос", "rune": "Руны", "wisdom": "Висдом", "tormentor": "Торментор"}


class Menu(QWidget):
    def __init__(self, engine, settings, icons, hud):
        super().__init__(objectName="root")
        self.engine, self.settings, self.icons, self.hud = engine, settings, icons, hud
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle("Настройки оверлея")
        self.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint)
        self.setStyleSheet(menu_style(settings["font"]))
        self.resize(980, 720)
        self.rebind = lambda: False          # main.py подставляет переназначение клавиш
        self.feature_boxes, self.positions, self.titles = {}, [], []
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        side = QWidget(objectName="side")
        side.setAttribute(Qt.WA_StyledBackground)
        side.setFixedWidth(230)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 18, 0, 12)
        brand = QLabel("◆ OVERLAY", objectName="brand")
        brand.setAlignment(Qt.AlignCenter)
        self.nav = QListWidget(objectName="nav")
        self.nav.setIconSize(QSize(28, 28))
        column.addWidget(brand)
        column.addSpacing(12)
        column.addWidget(self.nav)
        self.pages = QStackedWidget()
        outer.addWidget(side)
        outer.addWidget(self.pages)
        for title, icon, build in (("Игра", "game", self.game_page), ("Контрпредметы", "enemy", self.enemy_page),
                                   ("Предметы", "goals", self.goals_page), ("Блоки HUD", "hud", self.hud_page),
                                   ("Уведомления", "bell", self.colors_page), ("Настройки", "gear", self.keys_page)):
            self.titles.append(title)
            self.nav.addItem(QListWidgetItem(icons.icon(f"svg:{icon}"), title))
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(28, 22, 28, 22)
            layout.setSpacing(12)
            layout.addWidget(QLabel(title, objectName="title"))
            line = QFrame(objectName="line")
            line.setFixedHeight(2)
            layout.addWidget(line)
            build(layout)
            scroll = QScrollArea()                 # на маленьком экране страница прокручивается
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.pages.addWidget(scroll)
        self.nav.currentRowChanged.connect(self.open_page)
        self.nav.setCurrentRow(0)

    def card(self, layout, title, stretch=0):
        """Карточка с заголовком; возвращает её внутреннюю раскладку."""
        frame = QFrame(objectName="card")
        inner = QVBoxLayout(frame)
        inner.setContentsMargins(16, 12, 16, 14)
        inner.setSpacing(9)
        inner.addWidget(QLabel(title.upper(), objectName="head"))
        layout.addWidget(frame, stretch)
        return inner

    def open_page(self, row):
        self.pages.setCurrentIndex(row)
        self.show_advice()                    # картинки могли докачаться
        if hasattr(self, "goals"):
            self.fill_goals()

    def toggle_page(self, title):
        row = self.titles.index(title)
        if self.isVisible() and self.nav.currentRow() == row:
            self.hide()
            return
        self.nav.setCurrentRow(row)
        self.open_page(row)
        self.show()
        self.raise_()
        self.activateWindow()

    # --- вкладка «Настройки»: шрифт и клавиши ---
    def keys_page(self, layout):
        look = self.card(layout, "Шрифт меню и HUD")
        self.font_box = QComboBox()
        for title, family in FONTS.items():
            self.font_box.addItem(title, family)
        self.font_box.setCurrentIndex(max(self.font_box.findData(self.settings["font"]), 0))
        self.font_box.currentIndexChanged.connect(lambda i: self.set_font(self.font_box.itemData(i)))
        look.addWidget(self.font_box)
        self.preview = QLabel("Нетворс 12 450 | 13 000   Руна силы 1:40   GPM 512")
        look.addWidget(self.preview)
        card = self.card(layout, "Клавиши")
        self.hint(card, "Нажмите на поле и введите сочетание: F1-F12, с Ctrl, Alt или Shift, "
                        "буквы и цифры только с Ctrl или Alt. Крестик убирает клавишу.")
        grid = QGridLayout()
        card.addLayout(grid)
        self.key_edits = {}
        for number, (name, title) in enumerate(BINDS):
            edit = QKeySequenceEdit(QKeySequence(self.bind_of(name)))
            edit.editingFinished.connect(lambda n=name: self.set_bind(n, self.key_edits[n].keySequence()))
            edit.findChild(QLineEdit).setPlaceholderText("не назначена")
            clear = QPushButton("✕")
            clear.setFixedWidth(44)
            clear.clicked.connect(lambda _=False, n=name: self.set_bind(n, QKeySequence()))
            self.key_edits[name] = edit
            grid.addWidget(QLabel(title), number, 0)
            grid.addWidget(edit, number, 1)
            grid.addWidget(clear, number, 2)
        self.key_note = QLabel(objectName="hint")
        self.key_note.setWordWrap(True)
        card.addWidget(self.key_note)
        self.hint(layout, "Настройки сохраняются сами, в папке пользователя "
                          "(%APPDATA%\\DotaOverlay), и остаются после обновления программы.")
        layout.addStretch()

    def set_font(self, family):
        self.set("font", family)
        self.setStyleSheet(menu_style(family))
        self.hud.rebuild()

    def bind_of(self, name):
        return self.settings[name] if name.startswith("hotkey_") else self.settings["binds"].get(name, "")

    def set_bind(self, name, sequence):
        text = sequence.toString().split(", ")[0]
        self.key_note.setText("")
        if text and not parse(text):
            self.key_note.setText(f"{text} не подходит: нужна F1-F12 или буква/цифра с Ctrl или Alt.")
            text = self.bind_of(name)
        elif text and any(self.bind_of(other) == text for other, _ in BINDS if other != name):
            self.key_note.setText(f"{text} уже занята другим действием.")
            text = self.bind_of(name)
        self.key_edits[name].setKeySequence(QKeySequence(text))
        if text == self.bind_of(name):
            return
        if name.startswith("hotkey_"):
            self.set(name, text)
        else:
            self.set("binds", {**self.settings["binds"], name: text})
        self.rebind()

    def keys_failed(self, names):
        self.key_note.setText(f"Windows не отдала клавиши: {names}. Их занимает другая программа.")

    def set(self, key, value):
        self.settings[key] = value
        save_settings(self.settings)

    def hint(self, layout, text):
        label = QLabel(text, objectName="hint")
        label.setWordWrap(True)
        layout.addWidget(label)

    # --- вкладка «Игра» ---
    def game_page(self, layout):
        card = self.card(layout, "Ваш матч")
        form = QFormLayout()
        form.setVerticalSpacing(12)
        card.addLayout(form)
        form.addRow("Позиция", self.position_box())
        level = QComboBox()
        for title, value in LEVELS:
            level.addItem(title, value)
        level.setCurrentIndex(max(level.findData(self.settings["target_level"]), 0))
        level.currentIndexChanged.connect(lambda i: self.set("target_level", level.itemData(i)))
        form.addRow("С кем сравнивать", level)
        turbo = Switch("Turbo (сравнения отключены)")
        turbo.setChecked(self.settings["turbo"])
        turbo.toggled.connect(lambda v: self.set("turbo", v))
        form.addRow("Режим", turbo)
        self.hint(card, "Желаемые GPM и XPM берутся из статистики вашего героя (OpenDota, все ранги). "
                        "Желаемый нетворс это оценка: 600 + желаемый GPM × минуты.")
        layout.addStretch()

    def position_box(self):
        box = QComboBox()
        box.addItems(["1", "2", "3", "4", "5"])
        box.setCurrentText(str(self.settings["position"]))
        box.currentTextChanged.connect(self.set_position)
        self.positions.append(box)
        return box

    def set_position(self, text):
        self.set("position", int(text))
        for box in self.positions:                            # списки на двух вкладках совпадают
            box.blockSignals(True)
            box.setCurrentText(text)
            box.blockSignals(False)
        self.show_advice()

    # --- вкладка «Контрпредметы» ---
    def enemy_page(self, layout):
        self.faces, self.edits = [], []
        card = self.card(layout, "Враги в этом матче")
        for number in range(5):
            row = QHBoxLayout()
            face, chosen = QLabel(), QLabel()
            edit = QLineEdit(placeholderText=f"Враг {number + 1}: имя или прозвище")
            face.setFixedSize(34, 34)
            chosen.setFixedWidth(170)
            for widget in (face, edit, chosen):
                row.addWidget(widget)
            card.addLayout(row)
            self.faces.append((face, chosen))
            self.edits.append(edit)
            edit.textChanged.connect(lambda text, n=number: self.pick_enemy(n, text))
        clear = QPushButton("Очистить врагов (новый матч)")
        clear.clicked.connect(self.clear_enemies)
        card.addWidget(clear)
        offer = self.card(layout, "Предлагаемые предметы", 1)
        self.advice = QListWidget(minimumHeight=220)
        self.advice.setIconSize(QSize(44, 32))
        self.advice.setWordWrap(True)
        offer.addWidget(self.advice)
        self.hint(offer, "Подбор по особенностям героев (config/counters.json), это не статистика побед.")

    def enemies(self):
        return (self.settings["enemies"] + [0] * 5)[:5]      # всегда пять ячеек

    def pick_enemy(self, number, text):
        found = self.engine.heroes.search(text)
        current = self.enemies()
        current[number] = found[0] if found else 0           # берём лучшее совпадение
        self.set("enemies", current)
        self.show_advice()

    def clear_enemies(self):
        for edit in self.edits:
            edit.blockSignals(True)
            edit.clear()
            edit.blockSignals(False)
        self.set("enemies", [0] * 5)
        self.show_advice()

    def show_advice(self):
        if not hasattr(self, "advice"):
            return
        for hero_id, (face, chosen) in zip(self.enemies(), self.faces):
            chosen.setText(self.engine.heroes.names.get(hero_id, ""))
            picture = self.icons.pixmap(f"hero:{hero_id}", 32) if hero_id else None
            face.clear()
            if picture:
                face.setPixmap(picture)
        self.advice.clear()
        for item, heroes, skills, reason in self.engine.suggestions():
            title = self.engine.items.title.get(item, item)
            self.advice.addItem(QListWidgetItem(self.icons.icon(f"item:{item}"),
                                                f"{title}  против {explain(heroes, skills)}: {reason}"))

    # --- вкладка «Предметы» ---
    def goals_page(self, layout):
        find = self.card(layout, "Добавить предмет")
        self.hint(find, "Начните вводить название и нажмите на предмет.")
        self.search = QLineEdit(placeholderText="Найти предмет")
        self.results = QListWidget(minimumHeight=170, maximumHeight=190)
        find.addWidget(self.search)
        find.addWidget(self.results)
        mine = self.card(layout, "Что собираю", 1)
        self.hint(mine, "Галочка: показывать на экране, без галочки: пауза.")
        self.goals = QListWidget(minimumHeight=190)
        for listing in (self.results, self.goals):
            listing.setIconSize(QSize(36, 26))
        self.search.textChanged.connect(self.find_item)
        self.results.itemClicked.connect(self.add_goal)
        self.goals.itemChanged.connect(self.pause_goal)
        remove = QPushButton("Удалить выбранный предмет")
        remove.clicked.connect(self.remove_goal)
        mine.addWidget(self.goals)
        mine.addWidget(remove)
        self.fill_goals()

    def find_item(self, text):
        self.results.clear()
        text = text.strip().lower()
        if len(text) < 2:
            return
        for name, title in self.engine.items.title.items():
            if text in title.lower() and "recipe" not in name and self.engine.items.cost.get(name):
                entry = QListWidgetItem(self.icons.icon(f"item:{name}"), title)
                entry.setData(Qt.UserRole, name)
                self.results.addItem(entry)

    def fill_goals(self):
        self.goals.blockSignals(True)
        self.goals.clear()
        for goal in self.settings["goals"]:
            entry = QListWidgetItem(self.icons.icon(f"item:{goal['item']}"),
                                    self.engine.items.title.get(goal["item"], goal["item"]))
            entry.setFlags(entry.flags() | Qt.ItemIsUserCheckable)
            entry.setCheckState(Qt.Unchecked if goal.get("paused") else Qt.Checked)
            self.goals.addItem(entry)
        self.goals.blockSignals(False)

    def add_goal(self, entry):
        name = entry.data(Qt.UserRole)
        if all(g["item"] != name for g in self.settings["goals"]):
            self.set("goals", self.settings["goals"] + [{"item": name, "paused": False}])
            self.fill_goals()

    def pause_goal(self, entry):
        self.settings["goals"][self.goals.row(entry)]["paused"] = entry.checkState() != Qt.Checked
        save_settings(self.settings)

    def remove_goal(self):
        row = self.goals.currentRow()
        if row >= 0:
            del self.settings["goals"][row]
            save_settings(self.settings)
            self.fill_goals()

    # --- вкладка «Блоки HUD» ---
    def hud_page(self, layout):
        place = self.card(layout, "Расположение и размер")
        arrange = QPushButton(f"Расставить блоки мышью ({self.settings['hotkey_layout']})", objectName="main")
        arrange.clicked.connect(self.arrange)
        reset = QPushButton("Вернуть расположение по умолчанию")
        reset.clicked.connect(self.hud.reset_layout)
        place.addWidget(arrange)
        place.addWidget(reset)
        self.hint(place, "Подведите блок вплотную к другому и отпустите: они объединятся. "
                         "Правая кнопка по объединённому блоку разделяет его. "
                         "Размер: в режиме расстановки потяните за край или угол блока.")
        row = QHBoxLayout()
        size = QSpinBox(minimum=10, maximum=28, value=self.settings["font_size"])
        size.valueChanged.connect(self.set_size)
        row.addWidget(QLabel("Общий размер шрифта"))
        row.addWidget(size)
        row.addStretch()
        place.addLayout(row)

        show = self.card(layout, "Что показывать")
        grid = QGridLayout()
        show.addLayout(grid)
        for number, (name, title) in enumerate(TITLES.items()):
            box = Switch(title)
            box.setChecked(self.settings["features"][name])
            box.toggled.connect(lambda value, k=name: self.set_feature(k, value))
            self.feature_boxes[name] = box
            grid.addWidget(box, *divmod(number, 2))

        store = self.card(layout, "Лавка")
        shop = Switch("Прятать блоки, пока открыта лавка")
        shop.setChecked(self.settings["hide_in_shop"])
        shop.toggled.connect(lambda v: self.set("hide_in_shop", v))
        store.addWidget(shop)
        row = QHBoxLayout()
        key = QComboBox()
        key.addItems(["нет", *KEYS])
        key.setCurrentText(self.settings["shop_key"] or "нет")
        key.currentTextChanged.connect(lambda text: self.set("shop_key", "" if text == "нет" else text))
        row.addWidget(QLabel("Клавиша лавки в Dota"))
        row.addWidget(key)
        row.addStretch()
        store.addLayout(row)
        self.hint(store, "Оверлей считает лавку открытой после клика по кнопке золота или клавиши лавки, "
                         "закрытой после повторного нажатия или Esc. Кнопку золота и зону лавки "
                         "поставьте на место в режиме расстановки.")
        layout.addStretch()

    def arrange(self):
        self.hide()
        self.hud.toggle_edit()

    def set_feature(self, key, value):
        self.settings["features"][key] = value
        save_settings(self.settings)

    def set_size(self, value):
        self.set("font_size", value)
        self.hud.rebuild()

    # --- вкладка «Уведомления» ---
    def colors_page(self, layout):
        card = self.card(layout, "Цвета")
        self.hint(card, "Нажмите на кнопку и выберите цвет уведомления и отсчёта.")
        self.color_buttons = {}
        for key, title in COLOR_TITLES.items():
            button = QPushButton(title)
            button.setIcon(self.icons.icon(f"svg:{key}"))
            button.setIconSize(QSize(26, 26))
            button.clicked.connect(lambda _=False, k=key: self.pick_color(k))
            self.color_buttons[key] = button
            self.paint_button(key)
            card.addWidget(button)
        layout.addStretch()

    def paint_button(self, key):
        color = self.settings["colors"][key]
        self.color_buttons[key].setStyleSheet(f"text-align:left; color:{color}; border:2px solid {color};")

    def pick_color(self, key):
        color = QColorDialog.getColor(QColor(self.settings["colors"][key]), self, COLOR_TITLES[key])
        if color.isValid():
            self.settings["colors"][key] = color.name()
            save_settings(self.settings)
            self.paint_button(key)

    def showEvent(self, event):
        self.hud.menu_open = True                  # уведомления не должны закрывать меню
        self.hud.refresh()
        super().showEvent(event)

    def hideEvent(self, event):
        self.hud.menu_open = False
        self.hud.refresh()
        super().hideEvent(event)

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self.show_advice()
            self.show()
            self.raise_()
            self.activateWindow()
