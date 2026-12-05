"""Platform glue for the maths layer: real key events in, LayerCore decisions out.

  Windows  pynput Listener(win32_event_filter=...) + listener.suppress_event()  (true suppression)
  macOS    pynput Listener(darwin_intercept=...), returning None hides the key  (true suppression)
  Linux    X11 cannot hide keys: fallback = let the key through, then Backspace and the sign.

Each platform has a pure function that turns the raw numbers of an event into a KeyEv, so the
translation is unit-tested on every OS without a keyboard. What only a real OS can show (that the
hook really hides the key) is checked on the Windows CI runner by tests/inject/runner.py
(the "maths layer" rows); macOS runners cannot grant Accessibility, so there it stays unit-tested.
"""
import os
import sys
import threading

from . import layer as LY
from .layer import KeyEv, PASS

# ----------------------------------------------------------------------------- Windows

WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
LLKHF_INJECTED = 0x10
VK_PACKET = 0xE7                 # what pynput sends for text (KEYEVENTF_UNICODE): always ours
VK_UNASSIGNED = 0xE8             # pressed after the layer hotkey so Windows sees "another key"
VK_SHIFTS = (0xA0, 0xA1)         # left and right Shift
# Keys the Sender itself injects (text goes as VK_PACKET). An injected one of these is never
# looked at, even if it arrives late, after the "ours" time window: otherwise a slow hook could
# feed our own keys back into the layer.
# (Modifiers are left out: a late one of ours is balanced by its release, and the CI test
# presses Shift/Ctrl with injected keys to stand in for a person.)
OUR_VKS = {0x08, 0x0D, 0x25, 0x27, 0xBB}         # Backspace, Enter, Left, Right, =

WIN_MODS = {0xA0: "shift_l", 0xA1: "shift_r", 0xA2: "ctrl_l", 0xA3: "ctrl_r", 0xA4: "alt_l",
            0xA5: "alt_r", 0x5B: "cmd_l", 0x5C: "cmd_r"}
WIN_NAMES = {0x08: "backspace", 0x09: "tab", 0x0D: "enter", 0x1B: "esc", 0x20: "space", 0x14: "caps_lock",
             0x5D: "menu", 0x13: "pause", 0x91: "scroll_lock", 0x2D: "insert", 0x25: "left", 0x27: "right",
             0x26: "up", 0x28: "down", 0x2E: "delete", 0x24: "home", 0x23: "end"}
for _i in range(24):
    WIN_NAMES[0x70 + _i] = "f%d" % (_i + 1)
WIN_PRINTABLE = set(range(0x30, 0x3A)) | set(range(0x41, 0x5B)) | set(range(0xBA, 0xC1)) | \
    set(range(0xDB, 0xDF)) | {0xE2}
VK_OF_NAME = {v: k for k, v in WIN_NAMES.items()}


def win_name(vk):
    if vk in WIN_MODS:
        return WIN_MODS[vk]
    if vk in WIN_NAMES:
        return WIN_NAMES[vk]
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        return chr(vk).lower()
    return "vk%02x" % vk


class WinTranslator:
    """Keeps the modifier picture and turns (msg, vk, scan, flags) into a KeyEv."""

    def __init__(self, to_char):
        self.to_char = to_char                  # (vk, scan, shift) -> str or None
        self.mods = set()
        self.held = set()
        self._lock = threading.Lock()           # mods is read from the sender thread too

    def event(self, msg, vk, scan):
        """-> (is_down, KeyEv). Updates the state."""
        down = msg in (WM_KEYDOWN, WM_SYSKEYDOWN)
        name = win_name(vk)
        mods_before = frozenset(self.mods)
        if vk in WIN_MODS:
            with self._lock:
                (self.mods.add if down else self.mods.discard)(name)
        repeat = down and name in self.held
        (self.held.add if down else self.held.discard)(name)
        char = None
        if vk in WIN_PRINTABLE:
            char = self.to_char(vk, scan, "shift" in LY.generic(mods_before))
        return down, KeyEv(name, char, mods_before, repeat)

    def forget_stuck(self, still_down):
        """A modifier whose release we never saw (Ctrl+Alt+Del, Win+L, a UAC prompt: the hook is
        not called on the secure desktop): drop it. Without this a stuck Ctrl would turn Shift+Y
        into the layer hotkey and make every mapped key look like a shortcut."""
        with self._lock:
            names = list(self.mods)
        for name in names:
            if not still_down(name):
                with self._lock:
                    self.mods.discard(name)
                self.held.discard(name)

    def shift_down(self):
        """The Shift keys physically down, as {'shift_l', 'shift_r'} (our own keys never count)."""
        with self._lock:
            mods = set(self.mods)
        return {m for m in mods if m.startswith("shift")}


_U32 = None


def _user32():
    """user32 with 64-bit-safe signatures (an HKL or HWND does not fit a C int)."""
    global _U32
    if _U32 is None:
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.c_void_p)
        u.GetWindowThreadProcessId.restype = wintypes.DWORD
        u.GetKeyboardLayout.argtypes = (wintypes.DWORD,)
        u.GetKeyboardLayout.restype = wintypes.HKL
        u.ToUnicodeEx.argtypes = (wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.LPWSTR,
                                  ctypes.c_int, wintypes.UINT, wintypes.HKL)
        u.ToUnicodeEx.restype = ctypes.c_int
        _U32 = u
    return _U32


def win_to_char(vk, scan, shift):
    """What this key types with only Shift applied (Caps Lock ignored), in the layout of the
    window in front. None for dead keys and keys that type nothing."""
    import ctypes
    u = _user32()
    state = (ctypes.c_ubyte * 256)()
    if shift:
        state[0x10] = 0x80
    tid = u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
    hkl = u.GetKeyboardLayout(tid)
    buf = ctypes.create_unicode_buffer(8)
    n = u.ToUnicodeEx(vk, scan, state, buf, 8, 0x4, hkl)      # 0x4: do not touch the dead-key state
    if n == 1 and buf.value.isprintable():
        return buf.value
    return None


_VK_OF_MOD = {v: k for k, v in WIN_MODS.items()}


def win_still_down(name):
    """Is this modifier (our name, or pynput's: 'ctrl_l', 'alt_gr' …) down right now?"""
    import ctypes
    vk = _VK_OF_MOD.get(name) or _VK_OF_MOD.get({"alt_gr": "alt_r"}.get(name, ""))
    return vk is None or bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def win_cancel_hotkeys():
    """Called after the layer hotkey: Windows would otherwise see Ctrl+Shift pressed and released
    on their own and may switch the input language. One unassigned key in between prevents it."""
    import ctypes
    u = ctypes.windll.user32
    u.keybd_event(VK_UNASSIGNED, 0, 0, 0)
    u.keybd_event(VK_UNASSIGNED, 0, 2, 0)


# ----------------------------------------------------------------------------- macOS

KEYDOWN, KEYUP, FLAGSCHANGED = 10, 11, 12
MAC_FLAG = {"shift": 0x20000, "ctrl": 0x40000, "alt": 0x80000, "cmd": 0x100000}
MAC_DEVICE = {"ctrl_l": 0x1, "shift_l": 0x2, "shift_r": 0x4, "cmd_l": 0x8, "cmd_r": 0x10,
              "alt_l": 0x20, "alt_r": 0x40, "ctrl_r": 0x2000}
MAC_MODKEYS = {59: "ctrl_l", 62: "ctrl_r", 56: "shift_l", 60: "shift_r", 58: "alt_l", 61: "alt_r",
               55: "cmd_l", 54: "cmd_r"}
# physical positions (ANSI), used to recognise the layer hotkey whatever the keyboard layout is
MAC_KEYS = {0: "a", 1: "s", 2: "d", 3: "f", 4: "h", 5: "g", 6: "z", 7: "x", 8: "c", 9: "v", 11: "b",
            12: "q", 13: "w", 14: "e", 15: "r", 16: "y", 17: "t", 18: "1", 19: "2", 20: "3", 21: "4",
            22: "6", 23: "5", 25: "9", 26: "7", 28: "8", 29: "0", 31: "o", 32: "u", 34: "i", 35: "p",
            37: "l", 38: "j", 40: "k", 45: "n", 46: "m", 48: "tab", 49: "space", 36: "enter",
            51: "backspace", 53: "esc", 123: "left", 124: "right", 125: "down", 126: "up",
            105: "f13", 107: "f14", 113: "f15", 106: "f16", 64: "f17", 79: "f18", 80: "f19",
            122: "f1", 120: "f2", 99: "f3", 118: "f4", 96: "f5", 97: "f6", 98: "f7", 100: "f8",
            101: "f9", 109: "f10", 103: "f11", 111: "f12", 110: "menu"}


MAC_KEYPAD = {65, 67, 69, 71, 75, 76, 78, 81} | set(range(82, 93))


def mac_mods(flags):
    """The modifiers down, by side. Some keyboards and remappers (Karabiner, remote desktop) set
    only the generic Shift/Ctrl/Option/Cmd flag without the left/right bit: count it as left."""
    mods = {n for n, bit in MAC_DEVICE.items() if flags & bit}
    for gen, bit in MAC_FLAG.items():
        if flags & bit and not any(m.startswith(gen) for m in mods):
            mods.add(gen + "_l")
    return frozenset(mods)


def mac_event(etype, keycode, flags, text, autorepeat=0):
    """Raw numbers of a Quartz keyboard event -> (is_down, is_modifier_change, KeyEv).
    For a Shift-letter the case comes from Shift alone (Caps Lock is ignored)."""
    mods = mac_mods(flags)
    if etype == FLAGSCHANGED:
        name = MAC_MODKEYS.get(keycode)
        if name is None:
            return False, True, None
        down = bool(flags & MAC_DEVICE.get(name, 0))
        return down, True, KeyEv(name, None, mods - {name}, False)
    name = MAC_KEYS.get(keycode, "key%d" % keycode)
    char = None
    if keycode in MAC_KEYPAD:
        text = ""                                # keypad * / + - … pass, as on Windows
    if text and len(text) == 1 and text.isprintable() and not text.isspace():
        shift = bool(flags & MAC_FLAG["shift"])
        char = (text.upper() if shift else text.lower()) if text.isalpha() else text
    if flags & (MAC_FLAG["ctrl"] | MAC_FLAG["alt"] | MAC_FLAG["cmd"]):
        char = None                              # shortcuts: the layer never touches them
    return etype == KEYDOWN, False, KeyEv(name, char, mods, bool(autorepeat))


# ----------------------------------------------------------------------------- Linux / fallback

PY_MODS = {"shift": "shift_l", "shift_l": "shift_l", "shift_r": "shift_r", "ctrl": "ctrl_l",
           "ctrl_l": "ctrl_l", "ctrl_r": "ctrl_r", "alt": "alt_l", "alt_l": "alt_l", "alt_r": "alt_r",
           "alt_gr": "alt_r", "cmd": "cmd_l", "cmd_l": "cmd_l", "cmd_r": "cmd_r"}


def pynput_name(key):
    """Our key name for a pynput key object (or anything with .name / .char)."""
    n = getattr(key, "name", None)
    if n:
        return PY_MODS.get(n, n)
    c = getattr(key, "char", None)
    return c.lower() if isinstance(c, str) and len(c) == 1 else None


# ----------------------------------------------------------------------------- the glue

class LayerHook:
    """Connects a LayerCore to the real keyboard. One per app. `is_ours()` says whether a key
    event is one we sent ourselves (those are never looked at)."""

    def __init__(self, core, platform=None, is_ours=None, win=None):
        self.core = core
        self.platform = platform or sys.platform
        self.is_ours = is_ours or (lambda: False)
        self.listener = None
        self.alive = False                       # set when the OS has called us at least once
        self.seen_error = None
        self._win = win or WinTranslator(win_to_char)
        self._mods = set()                       # fallback: modifiers seen by the observer
        self._deferred = None                    # macOS: the Observer's work for the event in hand
        self._last_ours = None                   # was the event in hand sent by a program? None = unknown
        self.shift_lifted = lambda: False        # Windows: True while the Sender has Shift lifted
        self.still_down = win_still_down         # Windows: is this modifier really still down?

    @property
    def suppressing(self):
        return self.platform.startswith("win") or self.platform == "darwin"

    def attach(self, listener):
        self.listener = listener

    def defer_observer(self, fn):
        """pynput on macOS calls on_press BEFORE darwin_intercept, so the Observer would count a
        letter the layer is about to hide (its model would then hold both 'a' and α). The
        Observer hands its work here instead; mac_intercept runs it only if the key reaches the
        app. True = deferred (macOS); False = the Observer should go ahead itself."""
        if self.platform != "darwin":
            return False
        self._deferred = fn
        return True

    def event_ours(self):
        """For the Observer, called on the hook thread right after win_filter / inside
        mac_intercept for the same event: True = injected by a program (us), False = a real key,
        None = this platform cannot tell (use the time window)."""
        return self._last_ours

    def physical_shift(self):
        """Windows: the Shift keys physically held (for output.Sender.restore_shift)."""
        return self._win.shift_down()

    def listener_kwargs(self):
        if self.platform.startswith("win"):
            return {"win32_event_filter": self.win_filter}
        if self.platform == "darwin":
            return {"darwin_intercept": self.mac_intercept}
        return {}

    # --- Windows ---------------------------------------------------------------------
    def win_filter(self, msg, data):
        """pynput calls this for every key event, on the hook thread. Return True = carry on as
        normal; suppress_event() = the app never sees the key. Must be fast and never raise
        except through suppress_event."""
        decision = PASS
        self._last_ours = None
        try:
            self.alive = True
            vk = data.vkCode
            injected = bool(data.flags & LLKHF_INJECTED)
            self._last_ours = injected
            if vk == VK_PACKET or vk == VK_UNASSIGNED or (injected and (vk in OUR_VKS or self.is_ours())):
                return True
            lifted = self.shift_lifted()
            if self._win.mods and not lifted:
                try:
                    self._win.forget_stuck(self.still_down)
                except Exception as e:
                    self.seen_error = e
            down, ev = self._win.event(msg, vk, data.scanCode)
            if lifted and down and vk in VK_SHIFTS and not injected:
                decision = LY.SWALLOW            # Shift's auto-repeat would undo the lift mid-sign
            else:
                decision = self.core.down(ev) if down else self.core.up(ev)
            if decision == LY.TOGGLED:
                win_cancel_hotkeys_safe()
        except Exception as e:
            self.seen_error = e
            decision = PASS
        if decision != PASS and self.listener is not None:
            self.listener.suppress_event()       # raises: unwinds the callback
        return True

    # --- macOS -----------------------------------------------------------------------
    def mac_intercept(self, event_type, event):
        """pynput: return the event to let it through, None to hide it from the app."""
        pending, self._deferred = self._deferred, None
        self._last_ours = None
        hidden = False
        try:
            hidden = self._mac_decide(event_type, event)
        finally:
            if pending is not None and not hidden:
                try:
                    pending()                    # the key reaches the app: the Observer counts it
                except Exception as e:
                    self.seen_error = e
        return None if hidden else event

    def _mac_decide(self, event_type, event):
        """True = hide this event from the app."""
        try:
            self.alive = True
            import Quartz as Q
            ours = Q.CGEventGetIntegerValueField(event, 41) == os.getpid()    # sent by us
            self._last_ours = ours
            if ours:
                return False
            if event_type not in (KEYDOWN, KEYUP, FLAGSCHANGED):
                return False
            keycode = Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventKeycode)
            flags = Q.CGEventGetFlags(event)
            text = ""
            if event_type != FLAGSCHANGED:
                _, text = Q.CGEventKeyboardGetUnicodeString(event, 8, None, None)
            auto = Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventAutorepeat)
            return self.mac_decision(event_type, keycode, flags, text, auto)
        except Exception as e:
            self.seen_error = e
            return False

    def mac_decision(self, event_type, keycode, flags, text, auto=0):
        """The layer's answer for one macOS key event, from its raw numbers. True = hide it."""
        down, is_mod, ev = mac_event(event_type, keycode, flags, text, auto)
        if ev is None:
            return False
        decision = self.core.down(ev) if down else self.core.up(ev)
        if is_mod:
            return False                         # never hide a modifier change: the system would lose track
        return decision != PASS

    # --- Linux and anything else: let the key through, then correct it ---------------------
    def observed_press(self, key):
        """Called by the Observer for every key it sees (all platforms; only does something where
        we cannot hide keys). True = the layer typed a sign: the Observer must not process the key."""
        if self.suppressing:
            return False
        name = pynput_name(key)
        if name in PY_MODS.values():
            self._mods.add(name)
            return False
        if name is None:
            return False
        ch = getattr(key, "char", None)
        if isinstance(ch, str) and len(ch) == 1 and ch.isalpha():
            ch = ch.upper() if {"shift_l", "shift_r"} & self._mods else ch.lower()
        ev = KeyEv(name, ch if isinstance(ch, str) and len(ch) == 1 and ch.isprintable() else None,
                   frozenset(self._mods), False)
        self.alive = True
        return self.core.down(ev) == LY.SWALLOW

    def observed_release(self, key):
        if self.suppressing:
            return
        name = pynput_name(key)
        self._mods.discard(name)


def win_cancel_hotkeys_safe():
    try:
        win_cancel_hotkeys()
    except Exception:
        pass
