"""Глобальные горячие клавиши Windows (RegisterHotKey). Память игры не трогаем."""
import ctypes
import sys
import threading

from PySide6.QtCore import QObject, Signal

WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
MODS = {"Alt": 0x1, "Ctrl": 0x2, "Shift": 0x4}
KEYS = {f"F{n}": 0x6F + n for n in range(1, 13)}                 # F1..F12
KEYS.update({c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"})


def parse(text):
    """«Ctrl+F1» -> (модификаторы, код клавиши) или None.
    Букву и цифру без Ctrl/Alt не берём: Windows забрала бы её у игры."""
    *mods, key = text.split("+")
    if key not in KEYS or any(m not in MODS for m in mods):
        return None
    if not key.startswith("F") or len(key) == 1:
        if not {"Ctrl", "Alt"} & set(mods):
            return None
    return sum(MODS[m] for m in set(mods)), KEYS[key]


class Hotkeys(QObject):
    pressed = Signal(str)        # имя действия, в главный поток
    failed = Signal(str)         # какие сочетания не удалось занять

    def __init__(self):
        super().__init__()
        self.thread, self.thread_id = None, 0

    def start(self, bindings):
        """bindings: {действие: «F8»}. Можно вызывать повторно. False, если это не Windows."""
        if sys.platform != "win32":
            return False
        self.stop()
        ready = threading.Event()
        self.thread = threading.Thread(target=self._listen, args=(dict(bindings), ready), daemon=True)
        self.thread.start()
        ready.wait(2)
        return True

    def stop(self):
        if self.thread and self.thread.is_alive():
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
            self.thread.join(2)

    def _listen(self, bindings, ready):
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)     # создаёт очередь сообщений потока
        self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        names, busy = list(bindings), []
        for index, name in enumerate(names):
            parsed = parse(bindings[name])
            if not parsed or not user32.RegisterHotKey(None, index, parsed[0] | 0x4000, parsed[1]):  # без автоповтора
                busy.append(bindings[name])
        if busy:
            self.failed.emit(", ".join(busy))
        ready.set()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:  # ждём нажатий
            if message.message == WM_HOTKEY:
                self.pressed.emit(names[message.wParam])
        for index in range(len(names)):
            user32.UnregisterHotKey(None, index)
