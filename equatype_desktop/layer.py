"""The single-key maths layer, with no operating system in it (so it can be tested anywhere).

While the layer is on, a mapped physical key types its sign instead of its letter; every other
key (digits, + - = ( ) . , /, Ctrl/Alt/Cmd shortcuts, arrows, Enter …) is left completely alone.
The layer is turned on and off by a hotkey, or held on with an optional hold key.

The platform glue (layer_hook.py) turns each real key event into a KeyEv and asks this core what
to do. The answer is PASS (let the app have the key), SWALLOW (we dealt with it, hide it from
the app) or TOGGLED (the layer hotkey: hide it too). Where the OS cannot hide keys (Linux/X11)
the glue runs in fallback mode: the key reaches the app, then we send Backspace and the sign.
"""
from dataclasses import dataclass

from . import layermap as LM

PASS, SWALLOW, TOGGLED = 0, 1, 2
GENERIC = ("ctrl", "shift", "alt", "cmd")
DEFAULT_TOGGLE = "ctrl+shift+y"
HOLD_CHOICES = ("", "ctrl_r", "caps_lock", "menu")       # "" = no hold key
CHORD_KEYS_OK = ("tab", "space", "enter", "esc", "pause", "scroll_lock", "menu", "insert") + \
    tuple("f%d" % i for i in range(1, 25))


@dataclass(frozen=True)
class KeyEv:
    """One key press or release, as the platform glue describes it.
    name  the key's own name: 'a', 'tab', 'f9', 'ctrl_r', 'shift_l' … (letters in lower case)
    char  what it types with Shift applied but ignoring Caps Lock, Ctrl, Alt, Cmd; None if nothing
    mods  the modifier keys down, by side: {'ctrl_l', 'shift_r', …} (not including this key)"""
    name: str
    char: object = None
    mods: frozenset = frozenset()
    repeat: bool = False


def generic(mods):
    return frozenset(m.split("_")[0] for m in mods)


def parse_chord(text):
    """'ctrl+shift+y' -> (frozenset({'ctrl','shift'}), 'y'), or None if it is not safe to use.
    Alt is refused: Windows opens the ribbon menu when Alt is pressed and released alone, which
    happens when we hide the last key of an Alt chord. A bare printable key is refused too."""
    if not isinstance(text, str):
        return None
    parts = [p.strip().lower() for p in text.split("+")]
    if not parts or not parts[-1] or any(not p for p in parts):
        return None
    key, mods = parts[-1], parts[:-1]
    if len(set(mods)) != len(mods) or any(m not in ("ctrl", "shift", "cmd") for m in mods):
        return None
    if len(key) == 1:
        if not (key.isalpha() or key.isdigit()) or not mods:      # punctuation: no fixed key code on every layout
            return None
        if mods == ["shift"]:
            return None                          # Shift+letter is ordinary typing
    elif key not in CHORD_KEYS_OK:
        return None
    elif not mods and key in ("tab", "space", "enter", "esc"):
        return None
    return frozenset(mods), key


def chord_text(mods, key):
    order = [m for m in ("ctrl", "shift", "cmd") if m in mods]
    return "+".join(order + [key])


class LayerCore:
    """Decides, key by key, what the layer does. Safe against any error: a bug here must never
    be able to eat the keyboard, so after 5 errors the layer switches itself off."""

    MAX_ERRORS = 5

    def __init__(self, keymap, typer, send=None, toggle=DEFAULT_TOGGLE, hold="", suppressing=True,
                 tab_next=True, next_open=None, submit=None, on_change=None):
        self.keymap = keymap
        self.typer, self.send = typer, send
        self.suppressing = suppressing
        self.chord = parse_chord(toggle) or parse_chord(DEFAULT_TOGGLE)
        self.hold = hold if (suppressing and hold in HOLD_CHOICES) else ""
        self.tab_next = bool(tab_next) and suppressing         # Tab can only be hidden when we can hide keys
        self.next_open = next_open or (lambda: False)
        self.submit = submit or (lambda fn: fn())
        self.on_change = on_change or (lambda: None)
        self.next_char = LM.next_char(keymap)
        self.on = False
        self.holding = False
        self.broken = False
        self.errors = 0
        self._swallowed = set()                  # keys whose press we hid: hide their release too

    # --- state -------------------------------------------------------------------------
    @property
    def active(self):
        return (self.on or self.holding) and not self.broken

    def set_on(self, value):
        value = bool(value) and not self.broken
        if value != self.on:
            self.on = value
            self.on_change()

    def toggle(self):
        self.set_on(not self.on)

    def toggle_text(self):
        return chord_text(*self.chord)

    # --- events ------------------------------------------------------------------------
    def down(self, ev):
        if self.broken:
            return PASS
        try:
            return self._down(ev)
        except Exception:
            self._fail()
            return PASS

    def up(self, ev):
        if self.broken:
            return PASS
        try:
            if ev.name == self.hold and self.hold:
                if self.holding:
                    self.holding = False
                    self.on_change()
                self._swallowed.discard(ev.name)
                return SWALLOW
            if ev.name in self._swallowed:
                self._swallowed.discard(ev.name)
                return SWALLOW
            return PASS
        except Exception:
            self._fail()
            return PASS

    def _fail(self):
        self.errors += 1
        if self.errors >= self.MAX_ERRORS and not self.broken:
            self.broken = True                   # stop touching the keyboard, tell the window
            self.on = self.holding = False
            try:
                self.on_change()
            except Exception:
                pass

    def _down(self, ev):
        mods = ev.mods - ({self.hold} if self.hold else set())
        gen = generic(mods)
        # 1. the layer hotkey
        if gen == self.chord[0] and ev.name == self.chord[1]:
            if not ev.repeat:
                self.toggle()
            self._swallowed.add(ev.name)
            return TOGGLED
        # 2. the hold key
        if self.hold and ev.name == self.hold:
            if not self.holding:
                self.holding = True
                self.on_change()
            self._swallowed.add(ev.name)
            return SWALLOW
        if not self.active:
            return PASS
        # 3. shortcuts belong to the app
        if gen & {"ctrl", "alt", "cmd"}:
            return PASS
        # 4. Tab = next, only while an empty box or a template is open
        if ev.name == "tab" and not gen:
            if self.tab_next and self.next_open():
                self._swallowed.add(ev.name)
                self._run(self._do_next, ev)
                return SWALLOW
            return PASS
        # 5. a mapped key
        ent = self.keymap.get(ev.char) if ev.char else None
        if ent is None:
            return PASS
        self._swallowed.add(ev.name)
        out = ent[0]
        self._run(self._do_next if out == LM.NEXT else (lambda e, o=out: self._do_out(o, e)), ev)
        return SWALLOW

    # --- doing ---------------------------------------------------------------------------
    def _run(self, fn, ev):
        """The decision (hide or not) is made on the OS hook thread; the typing is handed to the
        Observer's worker (submit), in order with the keys it has seen, so the hook never waits."""
        if self.suppressing:
            # The key never reached the app: just type. If Shift is held (the second sign), the
            # app would see our Left arrows as Shift+Left (a selection) and our plain letters in
            # capitals ("lim" -> "LIM"), so the Sender lifts Shift around the sign and puts it
            # back if the finger is still on it.
            lift = "shift" in generic(ev.mods) and hasattr(self.send, "lift_shift")

            def work():
                if lift:
                    self.send.lift_shift()
                try:
                    fn(ev)
                finally:
                    if lift:
                        self.send.restore_shift()
        else:
            def work():                           # it did reach the app: remove it first
                self._erase_raw()
                fn(ev)
        self.submit(lambda: self._guarded(work))

    def _guarded(self, work):
        try:
            work()
        except Exception:
            self._fail()
            raise

    def _erase_raw(self):
        if self.send is not None:
            self.send.key("backspace")

    def _do_out(self, out, ev):
        self.typer.type_out(out)

    def _do_next(self, ev):
        self.typer.next()
