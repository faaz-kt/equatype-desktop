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


def is_powerpoint(name):
    return bool(name) and "powerp" in name.lower()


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
    user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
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


def mac_trusted(prompt=False):
    """macOS: may this program press keys and watch the keyboard (System Settings, Privacy &
    Security, Accessibility and Input Monitoring)? True, False, or None when it cannot be
    checked (not a Mac). prompt=True also asks macOS to show its own permission prompt, which
    adds EquaType to the lists for the user."""
    if sys.platform != "darwin":
        return None
    try:
        import HIServices                                # comes with pynput on a Mac
        if prompt:
            ax = HIServices.AXIsProcessTrustedWithOptions({HIServices.kAXTrustedCheckOptionPrompt: True})
        else:
            ax = HIServices.AXIsProcessTrusted()
    except Exception:
        return None
    listen = True
    try:
        import Quartz
        if hasattr(Quartz, "CGPreflightListenEventAccess"):
            listen = bool(Quartz.CGPreflightListenEventAccess())
            if not listen and prompt and hasattr(Quartz, "CGRequestListenEventAccess"):
                Quartz.CGRequestListenEventAccess()
    except Exception:
        pass
    return bool(ax) and listen


def _foreground_mac():
    try:                                                 # no permission needed, no process spawned
        from AppKit import NSWorkspace
        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if front is not None and front.localizedName():
            return str(front.localizedName()).lower()
    except Exception:
        pass
    script = 'tell application "System Events" to get name of first process whose frontmost is true'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=2)
    return r.stdout.strip().lower() or None


# ---------------------------------------------------------------- sending

VK_LSHIFT, VK_RSHIFT = 0xA0, 0xA1


def _win_unicode(text):
    """Windows: type each character as a Unicode packet (KEYEVENTF_UNICODE). Unlike a virtual
    key, a packet is not changed by Caps Lock or a held Shift, so "lim" never arrives as "LIM"."""
    import ctypes
    from pynput._util.win32 import INPUT, INPUT_union, KEYBDINPUT, SendInput
    for ch in text:
        data = ch.encode("utf-16le")
        units = [data[i] | (data[i + 1] << 8) for i in range(0, len(data), 2)]
        for flags in (KEYBDINPUT.UNICODE, KEYBDINPUT.UNICODE | KEYBDINPUT.KEYUP):
            seq = [INPUT(INPUT.KEYBOARD, INPUT_union(ki=KEYBDINPUT(dwFlags=flags, wScan=u))) for u in units]
            SendInput(len(seq), (INPUT * len(seq))(*seq), ctypes.sizeof(INPUT))


def _win_keybd(vk, up):
    import ctypes
    u = ctypes.windll.user32
    u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), 2 if up else 0, 0)     # 2: KEYEVENTF_KEYUP


class Sender:
    """Types into whatever app has focus. The keyboard window must never take focus itself."""

    def __init__(self, platform=None, keyboard_module=None, unicode_typer=None, keybd=None):
        self.platform = platform or sys.platform
        kb = keyboard_module
        if kb is None:
            from pynput import keyboard as kb          # needs: pip install pynput
        self._kb = kb
        self._ctl = kb.Controller()
        self.busy_until = 0.0
        real_win = self.platform.startswith("win") and keyboard_module is None
        self._unicode, self._keybd = unicode_typer, keybd
        if real_win:
            try:
                from pynput._util import win32 as _w   # noqa: F401  (what _win_unicode needs)
                self._unicode = self._unicode or _win_unicode
            except Exception:
                pass                                   # an older pynput: type as before
            self._keybd = self._keybd or _win_keybd
        self.physical_shift = None                     # set by the app: the Shift keys really held
        self.shift_lifted = False
        self._lifted = []

    def _mark_busy(self):
        self.busy_until = time.monotonic() + 0.06      # the listener ignores our own keys

    def text(self, s):
        if not s:
            return
        self._mark_busy()
        if self._unicode is None:
            self._ctl.type(s)
        else:
            run = ""
            for ch in s:                               # control characters (Enter, Tab) stay keys
                if ch.isprintable():
                    run += ch
                    continue
                if run:
                    self._unicode(run)
                    run = ""
                self._ctl.type(ch)
            if run:
                self._unicode(run)
        self._mark_busy()

    # --- Windows: the maths layer types a Shift sign while the finger is still on Shift ---
    def lift_shift(self):
        """Release the Shift keys the user is holding, so our Left arrows are not Shift+Left
        (which would select text) and our letters are not capitals. Windows only: on a Mac
        pynput sets the modifier flags of each key it sends itself."""
        if self._keybd is None or self.physical_shift is None:
            return
        held = self.physical_shift()
        self._lifted = [vk for vk, n in ((VK_LSHIFT, "shift_l"), (VK_RSHIFT, "shift_r")) if n in held]
        if not self._lifted:
            return
        self.shift_lifted = True                       # the hook now hides Shift's auto-repeat
        self._mark_busy()
        for vk in self._lifted:
            self._keybd(vk, True)
        self._mark_busy()

    def restore_shift(self):
        """Press Shift again if the finger is still on it, so the next key is a Shift sign too."""
        lifted, self._lifted = self._lifted, []
        try:
            if lifted:
                held = self.physical_shift() if self.physical_shift else set()
                self._mark_busy()
                for vk in lifted:
                    if {VK_LSHIFT: "shift_l", VK_RSHIFT: "shift_r"}[vk] in held:
                        self._keybd(vk, False)
                self._mark_busy()
        finally:
            self.shift_lifted = False

    def key(self, name, times=1):
        k = getattr(self._kb.Key, {"backspace": "backspace", "left": "left", "right": "right",
                                   "enter": "enter"}[name])
        self._mark_busy()
        for _ in range(times):
            self._ctl.press(k)
            self._ctl.release(k)
        self._mark_busy()

    def _chord(self, mods, key="="):
        self._mark_busy()
        with self._ctl.pressed(*mods):
            self._ctl.press(key)
            self._ctl.release(key)
        self._mark_busy()

    def equation_start(self, app=None):
        """New equation box (Microsoft's list of equation shortcuts): Alt+= on Windows; on a Mac
        Ctrl+= in Word and OneNote, Ctrl+Option+= in PowerPoint."""
        K = self._kb.Key
        if self.platform == "darwin":
            self._chord((K.ctrl, K.alt) if is_powerpoint(app) else (K.ctrl,))
        else:
            self._chord((K.alt,))

    def equation_build(self, app=None):
        """Build the equation being typed (linear -> professional). Windows: Ctrl+= in Word,
        Ctrl+Alt+= in PowerPoint (Ctrl+= there is subscript). Mac: Cmd+= in Word, Cmd+Option+=
        in PowerPoint."""
        K = self._kb.Key
        first = K.cmd if self.platform == "darwin" else K.ctrl
        self._chord((first, K.alt) if is_powerpoint(app) else (first,))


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


def _key_id(key):
    """The same physical key on press and release (the character can differ: Shift let go first)."""
    vk = getattr(key, "vk", None)
    if vk is not None:
        return ("vk", vk)
    name = getattr(key, "name", None)
    return ("name", name) if name is not None else ("char", getattr(key, "char", None))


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
        self.last_error = None
        self.still_down = None              # Windows: name -> is that modifier really down?
        self._held = set()                  # typing keys down now (their fixes wait for release)
        self._last_text = 0.0
        self._event_ours = None             # per event: True/False from the OS hook, None = unknown

    # The OS calls on_press from its own hook thread. Typing from inside that callback hangs
    # pynput on Linux and can time out the hook on Windows/macOS, so real use hands each
    # action to a worker thread (start_worker). Without it (tests), actions run immediately.
    def start_worker(self):
        if self._worker is not None:
            return
        q = self._q = queue.Queue()
        if hasattr(self.typer, "set_defer_fixes"):
            self.typer.set_defer_fixes(True)           # we see releases: fixes wait for them

        def loop():
            while True:
                try:
                    act = q.get(timeout=0.25)
                except queue.Empty:
                    self._idle()
                    continue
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

    STALE = 0.8

    def _idle(self):
        """A release we never saw (focus changed mid-key, a dropped event) must not hold a fix
        forever: after a quiet moment send it anyway."""
        try:
            t = self.typer
            if self.clock() - self._last_text > self.STALE and getattr(t, "has_fixes", lambda: False)():
                self._held.clear()
                with t.lock:
                    t.flush_fixes()
        except Exception as e:
            self.last_error = e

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

    def _time_ours(self):
        """Fallback guess: a key arriving while we are sending (or just after) is one of ours."""
        return self.sender is not None and self.clock() < self.sender.busy_until

    def _ours(self):
        """Is the key event in hand one we sent ourselves? Decided per event where the OS says so
        (Windows: LLKHF_INJECTED; macOS: the sending process id), so a real key typed while a
        sign is still being sent is counted, and a late key of ours is not. The time window is
        only the fallback (Linux, or no layer hook)."""
        if self._event_ours is not None:
            return self._event_ours
        return self._time_ours()

    def call_later(self, fn):
        """Run fn on the worker thread, in order with the other actions (the layer's fallback)."""
        self._submit(("call", fn))

    # pynput stops a listener for good if a callback raises: never let one escape.
    def on_press(self, key, injected=None):
        # pynput >= 1.8 passes `injected` itself; older versions call on_press(key) only.
        try:
            hook = self.layer_hook
            if hook is not None and hook.defer_observer(lambda: self._on_press_safe(key, injected)):
                return                                  # macOS: run after the layer has decided
            self._on_press_event(key, injected)
        except Exception as e:
            self.last_error = e

    def _on_press_safe(self, key, injected=None):
        try:
            self._on_press_event(key, injected)
        except Exception as e:
            self.last_error = e

    def _on_press_event(self, key, injected=None):
        ours = None
        if self.layer_hook is not None:
            ours = self.layer_hook.event_ours()         # what the OS hook saw for this very event
        if ours is None and injected is not None:
            ours = bool(injected)
        self._event_ours = ours
        try:
            self._on_press(key)
        finally:
            self._event_ours = None

    def _forget_stuck(self):
        """A Ctrl/Alt whose release we never saw (Ctrl+Alt+Del, Win+L): drop it, or every key
        after it would reset the picture."""
        if self.still_down is None:
            return
        groups = [self._mods, self._alt]
        if not getattr(self.sender, "shift_lifted", False):
            groups.append(self._shift)                  # Shift is only lifted by us: still held
        for group in groups:
            for n in list(group):
                if not self.still_down(n):
                    group.discard(n)

    def _on_press(self, key):
        if getattr(key, "vk", None) == 0xE8:            # the layer hotkey's helper key: not typing
            return
        if (self._mods or self._alt) and getattr(key, "name", None) is None:
            self._forget_stuck()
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
            if act[0] == "text":
                self._held.add(_key_id(key))
                self._last_text = self.clock()
            self._submit(act)

    def on_release(self, key):
        try:
            if self.layer_hook is not None:
                self.layer_hook.observed_release(key)
            n = getattr(key, "name", None)
            self._mods.discard(n)
            self._shift.discard(n)
            self._alt.discard(n)
            k = _key_id(key)
            if k in self._held:
                self._held.discard(k)
                if not self._held:
                    self._submit(("released",))     # every typing key is up: send waiting fixes
        except Exception as e:
            self.last_error = e

    def on_click(self, x, y, button, pressed):
        # Any button, pressed or released, outside our window: a click moves the cursor, a drag
        # selects (released elsewhere), a right-click menu can paste or cut. The release resets
        # too, so a menu item chosen with the mouse is never missed.
        try:
            if not self.own_window(x, y):
                self._submit(("reset",))
        except Exception as e:
            self.last_error = e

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
        elif kind == "released":
            if hasattr(t, "flush_fixes"):
                t.flush_fixes()
        else:
            t.reset()
