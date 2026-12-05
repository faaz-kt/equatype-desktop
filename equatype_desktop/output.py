"""Talking to the operating system: sending keys, watching the physical keyboard, and finding
out which app is in front. Everything here needs a real desktop, so the logic that can be
tested without one (classifying keys, recognising Word) is in plain functions.

pynput is imported only when it is needed, so the rest of the package (and its tests) work
on machines without it:  pip install pynput
"""
import queue
import subprocess
import sys
import threading
import time

WORD_PROCESSES = ("winword.exe", "powerpnt.exe", "onenote.exe", "onenote",
                  "microsoft word", "microsoft powerpoint", "microsoft onenote")


def is_word_app(name):
    """True for Word, PowerPoint and OneNote (they have the equation editor)."""
    return bool(name) and name.strip().lower() in WORD_PROCESSES


# ---------------------------------------------------------------- which app is in front

def foreground_app():
    """Name of the app in front (process name on Windows, app name on Mac), or None."""
    try:
        if sys.platform.startswith("win"):
            return _foreground_windows()
        if sys.platform == "darwin":
            return _foreground_mac()
    except Exception:
        return None
    return None


def _foreground_windows():
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    hwnd = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)      # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value.replace("\\", "/").rsplit("/", 1)[-1].lower()
    finally:
        kernel32.CloseHandle(h)
    return None


def _foreground_mac():
    script = 'tell application "System Events" to get name of first process whose frontmost is true'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=2)
    return r.stdout.strip().lower() or None


# ---------------------------------------------------------------- sending

class Sender:
    """Types into whatever app has focus. The keyboard window must never take focus itself."""

    def __init__(self, platform=None, keyboard_module=None):
        self.platform = platform or sys.platform
        kb = keyboard_module
        if kb is None:
            from pynput import keyboard as kb          # needs: pip install pynput
        self._kb = kb
        self._ctl = kb.Controller()
        self.busy_until = 0.0

    def _mark_busy(self):
        self.busy_until = time.monotonic() + 0.06      # the listener ignores our own keys

    def text(self, s):
        if not s:
            return
        self._mark_busy()
        self._ctl.type(s)
        self._mark_busy()

    def key(self, name, times=1):
        k = getattr(self._kb.Key, {"backspace": "backspace", "left": "left", "right": "right",
                                   "enter": "enter"}[name])
        self._mark_busy()
        for _ in range(times):
            self._ctl.press(k)
            self._ctl.release(k)
        self._mark_busy()

    def equation_start(self):
        """Word: new equation box. Alt+= on Windows, Ctrl+= on Mac."""
        mod = self._kb.Key.ctrl if self.platform == "darwin" else self._kb.Key.alt
        self._mark_busy()
        with self._ctl.pressed(mod):
            self._ctl.press("=")
            self._ctl.release("=")
        self._mark_busy()


    def equation_build(self):
        """Word: build the equation being typed into a proper one. Windows: Ctrl+= (switches the
        equation between linear and professional). Mac: Return (UNVERIFIED on a real Mac Word)."""
        self._mark_busy()
        if self.platform == "darwin":
            self._ctl.press(self._kb.Key.enter)
            self._ctl.release(self._kb.Key.enter)
        else:
            with self._ctl.pressed(self._kb.Key.ctrl):
                self._ctl.press("=")
                self._ctl.release("=")
        self._mark_busy()


# ---------------------------------------------------------------- watching

def classify(key, ctrl_down=False, shift_down=False, alt_down=False):
    """What a physical key did to the text, as a tuple, or None to ignore it.
    `key` is a pynput key object, or anything with .char / .name (for tests).
    ("text", ch) ("backspace",) ("left",) ("right",) ("delete",) ("enter",) ("reset",)

    Anything whose effect on the text is not certain resets the picture: Ctrl/Cmd shortcuts
    (paste, cut, undo, redo, select all), Alt/Option combinations (menus, and on a Mac
    Option letters type unknown signs), Shift+arrows/Home/End (selection, which the next
    typed key then replaces), Shift+Delete (cut), Tab, Insert, Escape and function keys."""
    name = getattr(key, "name", None)
    ch = getattr(key, "char", None)
    if ch is not None and name is None:
        if ctrl_down or alt_down:
            return ("reset",)                           # Ctrl/Cmd/Alt shortcuts: paste, undo …
        return ("text", ch) if ch.isprintable() else None
    if name in ("shift", "shift_l", "shift_r", "caps_lock", "ctrl", "ctrl_l", "ctrl_r", "alt",
                "alt_l", "alt_r", "alt_gr", "cmd", "cmd_l", "cmd_r", "num_lock", "scroll_lock"):
        return None
    if name == "space":
        return ("text", " ")
    if ctrl_down or alt_down or (shift_down and name in ("left", "right", "delete")):
        return ("reset",)                               # Ctrl+arrows jump words; Shift+arrows select
    return {"backspace": ("backspace",), "left": ("left",), "right": ("right",),
            "delete": ("delete",), "enter": ("enter",)}.get(name, ("reset",))


class Observer:
    """Keeps the Typer's picture of the equation in step with the physical keyboard and mouse."""

    MODS = ("ctrl", "ctrl_l", "ctrl_r", "cmd", "cmd_l", "cmd_r")
    ALTS = ("alt", "alt_l", "alt_r")      # not alt_gr: AltGr types ordinary characters

    def __init__(self, typer, sender=None, own_window=None, clock=time.monotonic, layer_hook=None):
        self.typer, self.sender = typer, sender
        self.layer_hook = layer_hook                    # layer_hook.LayerHook of the maths layer, or None
        self.own_window = own_window or (lambda x, y: False)
        self.clock = clock
        self._mods = set()
        self._shift = set()
        self._alt = set()
        self._listeners = []
        self._q = None
        self._worker = None

    # The OS calls on_press from its own hook thread. Typing from inside that callback hangs
    # pynput on Linux and can time out the hook on Windows/macOS, so real use hands each
    # action to a worker thread (start_worker). Without it (tests), actions run immediately.
    def start_worker(self):
        if self._worker is not None:
            return
        q = self._q = queue.Queue()

        def loop():
            while True:
                act = q.get()
                try:
                    if act is None:
                        return
                    self.apply(act)
                except Exception:
                    pass
                finally:
                    q.task_done()

        self._worker = threading.Thread(target=loop, daemon=True)
        self._worker.start()

    def _submit(self, act):
        if self._q is not None:
            self._q.put(act)
        else:
            self.apply(act)

    def flush(self, timeout=5):
        """Wait until every queued action has been applied (tests)."""
        if self._q is None:
            return True
        t = threading.Thread(target=self._q.join, daemon=True)
        t.start()
        t.join(timeout)
        return not t.is_alive()

    def start(self):
        from pynput import keyboard, mouse
        self.start_worker()
        extra = self.layer_hook.listener_kwargs() if self.layer_hook else {}
        kl = keyboard.Listener(on_press=self.on_press, on_release=self.on_release, **extra)
        if self.layer_hook:
            self.layer_hook.attach(kl)
        ml = mouse.Listener(on_click=self.on_click)
        for l in (kl, ml):
            l.daemon = True
            l.start()
            self._listeners.append(l)

    def stop(self):
        for l in self._listeners:
            l.stop()
        self._listeners = []
        if self._q is not None:
            self._q.put(None)
            self._worker = self._q = None

    def _ours(self):
        return self.sender is not None and self.clock() < self.sender.busy_until

    def call_later(self, fn):
        """Run fn on the worker thread, in order with the other actions (the layer's fallback)."""
        self._submit(("call", fn))

    def on_press(self, key):
        if self.layer_hook is not None and not self._ours() and self.layer_hook.observed_press(key):
            return                                      # the layer typed a sign for this key
        name = getattr(key, "name", None)
        if name in self.MODS:
            self._mods.add(name)
            return
        if name in ("shift", "shift_l", "shift_r"):
            self._shift.add(name)
            return
        if name in self.ALTS:
            self._alt.add(name)
            if not self._ours():
                self._submit(("reset",))                # a bare Alt opens the menu bar on Windows
            return
        if self._ours():
            return
        act = classify(key, ctrl_down=bool(self._mods), shift_down=bool(self._shift),
                       alt_down=bool(self._alt))
        if act is not None:
            self._submit(act)

    def on_release(self, key):
        if self.layer_hook is not None:
            self.layer_hook.observed_release(key)
        n = getattr(key, "name", None)
        self._mods.discard(n)
        self._shift.discard(n)
        self._alt.discard(n)

    def on_click(self, x, y, button, pressed):
        # Any button, pressed or released, outside our window: a click moves the cursor, a drag
        # selects (released elsewhere), a right-click menu can paste or cut. The release resets
        # too, so a menu item chosen with the mouse is never missed.
        if not self.own_window(x, y):
            self._submit(("reset",))

    def apply(self, act):
        if act is None:
            return
        with self.typer.lock:
            self._apply(act)

    def _apply(self, act):
        t = self.typer
        kind = act[0]
        if kind == "text":
            t.saw_text(act[1])
        elif kind == "backspace":
            t.saw_backspace()
        elif kind == "left":
            t.saw_left()
        elif kind == "right":
            t.saw_right()
        elif kind == "delete":
            t.eq.after = t.eq.after[1:]
        elif kind == "enter":
            t.saw_enter()
        elif kind == "call":
            act[1]()
        else:
            t.reset()
