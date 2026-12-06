"""The single-key maths layer: the map, the decisions, the platform translations, and the two
promises that matter: layer OFF never alters typing; layer ON replaces only mapped keys."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from equatype_desktop import layer as LY
from equatype_desktop import layer_hook as LH
from equatype_desktop import layermap as LM
from equatype_desktop import output as O
from equatype_desktop.layer import KeyEv, LayerCore, PASS, SWALLOW, TOGGLED
from equatype_desktop.typer import Typer
from tests.fakes import FakeDoc

KEYMAP = LM.load()
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------------------ the map

def test_map_loads_and_is_valid():
    assert len(KEYMAP) >= 70
    assert LM.next_char(KEYMAP) == "]"


def test_every_output_is_a_real_layout_key_output():
    assert LM.check_against_layout(KEYMAP) == []


def test_checker_catches_a_bad_output():
    bad = dict(KEYMAP)
    bad["q"] = ("Ω̂", "bogus")
    assert LM.check_against_layout(bad)


def test_one_sign_per_key_no_multiletter_names():
    for ch, (out, _) in KEYMAP.items():
        if out == LM.NEXT:
            continue
        assert not out.startswith("\\"), (ch, out)
        word = "".join(c for c in out if c.isascii() and c.isalpha())
        assert word in ("", "lim"), (ch, out)            # lim is the one on-screen limit key


def test_left_alone_keys_are_never_mapped():
    for ch in "0123456789+-=().,/! ":
        assert ch not in KEYMAP


def test_validate_rejects_bad_maps():
    with pytest.raises(LM.MapError):
        LM.validate({"keys": {"ab": {"out": "x"}, "]": {"out": LM.NEXT}}})
    with pytest.raises(LM.MapError):
        LM.validate({"keys": {"5": {"out": "x"}, "]": {"out": LM.NEXT}}})
    with pytest.raises(LM.MapError):
        LM.validate({"keys": {"a": {"out": "α"}}})                       # no next key
    with pytest.raises(LM.MapError):
        LM.validate({"keys": {"a": {"out": ""}, "]": {"out": LM.NEXT}}})


def test_cheatsheet_file_is_up_to_date():
    path = os.path.join(os.path.dirname(HERE), "CHEATSHEET.md")
    with open(path, encoding="utf-8", newline="") as f:
        have = f.read().replace("\r\n", "\n")
    assert have == LM.cheatsheet(KEYMAP), "run: python -m equatype_desktop.layermap > CHEATSHEET.md"


def test_legend_names_physical_keys():
    lg = LM.legend(KEYMAP)
    assert lg["α"] == "A" and lg["∀"] == "⇧A" and lg["≈"] == "~"


# ------------------------------------------------------------------------------ the hotkey

@pytest.mark.parametrize("text,ok", [("ctrl+shift+y", True), ("ctrl+shift+f9", True), ("cmd+shift+e", True),
                                     ("ctrl+tab", True), ("alt+shift+m", False), ("ctrl+alt+m", False),
                                     ("y", False), ("shift+y", False), ("", False), ("ctrl+", False),
                                     ("ctrl+shift+shift+y", False), ("tab", False), ("f9", True),
                                     ("ctrl+shift+nonsense", False), (None, False)])
def test_parse_chord(text, ok):
    assert (LY.parse_chord(text) is not None) == ok


def ev(name, char=None, mods=(), repeat=False):
    return KeyEv(name, char, frozenset(mods), repeat)


def key(c, shift=False, mods=()):
    m = set(mods) | ({"shift_l"} if shift else set())
    ch = c.upper() if (shift and c.isalpha()) else c
    return ev(c if c.isalpha() else "sym" + str(ord(c)), ch, m)


class Rec:
    """A stand-in typer that records what the layer asks for."""
    def __init__(self):
        self.log = []
    def type_out(self, out): self.log.append(("out", out))
    def next(self): self.log.append(("next",))


def core(**kw):
    r = Rec()
    kw.setdefault("typer", r)
    return LayerCore(KEYMAP, **kw), r


def test_toggle_on_off_and_swallows_the_chord():
    c, _ = core()
    chord = ev("y", "y", {"ctrl_l", "shift_l"})
    assert c.down(chord) == TOGGLED and c.on
    assert c.up(ev("y")) == SWALLOW
    assert c.down(chord) == TOGGLED and not c.on


def test_chord_repeat_does_not_flicker():
    c, _ = core()
    chord = ev("y", "y", {"ctrl_l", "shift_l"})
    c.down(chord)
    c.down(ev("y", "y", {"ctrl_l", "shift_l"}, repeat=True))
    assert c.on


def test_user_chosen_toggle():
    c, _ = core(toggle="ctrl+shift+f9")
    assert c.down(ev("y", "y", {"ctrl_l", "shift_l"})) == PASS and not c.on
    assert c.down(ev("f9", None, {"ctrl_r", "shift_r"})) == TOGGLED and c.on


def test_bad_toggle_falls_back_to_default():
    c, _ = core(toggle="alt+m")
    assert c.toggle_text() == LY.DEFAULT_TOGGLE


def test_mapped_key_types_its_sign_only_when_on():
    c, r = core()
    assert c.down(key("a")) == PASS and r.log == []
    c.toggle()
    assert c.down(key("a")) == SWALLOW and r.log == [("out", "α")]
    assert c.up(ev("a")) == SWALLOW                       # its release is hidden as well
    assert c.up(ev("a")) == PASS


def test_shift_gives_the_alternate_sign():
    c, r = core()
    c.toggle()
    c.down(key("a", shift=True))
    c.down(key("~", shift=True))
    assert r.log == [("out", "∀"), ("out", "≈")]


def test_unmapped_keys_pass_when_on():
    c, r = core()
    c.toggle()
    for k in [key("1"), key("+"), key("="), key("("), key("."), key(","), key("/"), ev("enter"),
              ev("left"), ev("backspace"), ev("space", " "), ev("f5"), ev("esc")]:
        assert c.down(k) == PASS, k
    assert r.log == []


def test_shortcuts_pass_when_on():
    c, r = core()
    c.toggle()
    for mods in ({"ctrl_l"}, {"alt_l"}, {"cmd_l"}, {"ctrl_r", "shift_l"}):
        assert c.down(ev("a", "a", mods)) == PASS
        assert c.down(ev("c", "c", mods)) == PASS
    assert r.log == []


def test_tab_is_next_only_while_a_box_is_open():
    state = {"open": False}
    c, r = core(next_open=lambda: state["open"])
    c.toggle()
    assert c.down(ev("tab")) == PASS and r.log == []
    state["open"] = True
    assert c.down(ev("tab")) == SWALLOW and r.log == [("next",)]
    assert c.down(ev("tab", None, {"shift_l"})) == PASS     # Shift+Tab stays the app's


def test_next_key_always_next():
    c, r = core()
    c.toggle()
    assert c.down(key("]")) == SWALLOW and r.log == [("next",)]


def test_hold_key_is_momentary():
    c, r = core(hold="ctrl_r")
    assert c.down(ev("ctrl_r", None)) == SWALLOW and c.holding
    assert c.down(key("a", mods={"ctrl_r"})) == SWALLOW and r.log == [("out", "α")]
    assert c.up(ev("ctrl_r")) == SWALLOW and not c.holding
    assert c.down(key("a")) == PASS


def test_hold_key_does_not_make_shortcuts_but_the_other_ctrl_does():
    c, r = core(hold="ctrl_r")
    c.down(ev("ctrl_r"))
    assert c.down(ev("a", "a", {"ctrl_r", "ctrl_l"})) == PASS     # real Ctrl+A stays Ctrl+A
    assert r.log == []


def test_hold_ignored_where_keys_cannot_be_hidden():
    c, _ = core(hold="ctrl_r", suppressing=False)
    assert c.hold == "" and c.down(ev("ctrl_r")) == PASS


def test_a_crash_never_eats_the_keyboard():
    class Boom:
        def type_out(self, out): raise RuntimeError("x")
        def next(self): raise RuntimeError("x")
    c = LayerCore(KEYMAP, Boom())
    c.toggle()
    for _ in range(LayerCore.MAX_ERRORS):
        assert c.down(key("a")) == PASS                  # a failing key is given back to the app
    assert c.broken and not c.on
    assert c.down(key("a")) == PASS
    assert c.down(ev("y", "y", {"ctrl_l", "shift_l"})) == PASS


# ------------------------------------------------------------------------------ the two promises

KEYS = [k for k in "abcdefghijklmnopqrstuvwxyz"] + list("0123456789+-=().,/!`~@#$%^&*_\\|;:'\"<>?[{] ")


def press_sequence(seq, layer_on, mode="word", suppressing=True):
    """Type `seq` (list of (char, shift_flag)) like a person would, through the layer, into a
    FakeDoc, exactly as the Observer would (unhidden keys reach the doc and the model)."""
    doc = FakeDoc()
    ty = Typer(doc, mode)
    c = LayerCore(KEYMAP, ty, send=doc, suppressing=suppressing,
                  next_open=lambda: False)
    if layer_on:
        c.toggle()
    c.submit = lambda fn: fn()
    for ch in seq:
        shift = ch.isupper() or ch in '~@#$%^&*_|:"<>?{'
        e = KeyEv(ch.lower() if ch.isalpha() else "sym" + str(ord(ch)), ch, frozenset({"shift_l"} if shift else ()))
        if not suppressing:                              # the OS gave the app the raw key first
            doc.text(ch)
        res = c.down(e)
        if res == PASS:
            if suppressing:
                doc.text(ch)
            ty.saw_text(ch)
    return doc, ty


def test_layer_off_never_alters_typing():
    rnd = random.Random(7)
    for mode in ("word", "plain", "latex"):
        for _ in range(300):
            seq = [rnd.choice(KEYS + [k.upper() for k in "abcxyz"]) for _ in range(rnd.randint(1, 25))]
            doc, ty = press_sequence(seq, layer_on=False, mode=mode)
            assert doc.value == "".join(seq), (mode, seq)


def test_layer_on_replaces_only_mapped_keys():
    rnd = random.Random(8)
    for _ in range(400):
        seq = [rnd.choice(KEYS + [k.upper() for k in "abcxyz"]) for _ in range(rnd.randint(1, 20))]
        seq = [s for s in seq if s != "]"]              # next is checked separately
        doc, ty = press_sequence(seq, layer_on=True, mode="word")
        # reference: same keys, but unmapped ones typed plainly and mapped ones as their sign
        ref_doc = FakeDoc()
        ref = Typer(ref_doc, "word")
        for ch in seq:
            if ch in KEYMAP:
                ref.type_out(KEYMAP[ch][0])
            else:
                ref_doc.text(ch)
                ref.saw_text(ch)
        assert doc.value == ref_doc.value, seq
        assert (ty.eq.before, ty.eq.after) == (ref.eq.before, ref.eq.after)


def test_mapped_letters_never_reach_the_document():
    for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
        doc, _ = press_sequence([ch], layer_on=True)
        assert ch not in doc.value, ch
        assert doc.value.replace("⁁", "") == KEYMAP[ch][0].replace("⁁", ""), ch


@pytest.mark.parametrize("mode", ["word", "plain", "latex"])
def test_fallback_gives_the_same_text_as_true_suppression(mode):
    rnd = random.Random(9)
    for _ in range(300):
        seq = [rnd.choice(KEYS + list("ABCXYZ")) for _ in range(rnd.randint(1, 20))]
        seq = [s for s in seq if s != "]"]
        a, _ = press_sequence(seq, layer_on=True, mode=mode, suppressing=True)
        b, _ = press_sequence(seq, layer_on=True, mode=mode, suppressing=False)
        assert a.value == b.value, (mode, seq, a.value, b.value)


def test_next_walks_a_template():
    doc = FakeDoc()
    ty = Typer(doc, "word")
    c = LayerCore(KEYMAP, ty, send=doc)
    c.toggle()
    c.down(ev("sym92", "\\", {"shift_l"}))              # fraction (⁁)/()
    ty.saw_text("1"); doc.text("1")
    assert c.down(ev("sym93", "]")) == SWALLOW          # next → denominator
    ty.saw_text("2"); doc.text("2")
    assert doc.value == "(1)/(2)"


# ------------------------------------------------------------------------------ Windows

def fake_to_char(vk, scan, shift):
    if 0x41 <= vk <= 0x5A:
        return chr(vk) if shift else chr(vk).lower()
    return {(0x31, True): "!", (0x31, False): "1", (0xC0, True): "~", (0xC0, False): "`",
            (0xDD, False): "]", (0xDD, True): "}"}.get((vk, shift))


class FakeListener:
    class Suppressed(Exception):
        pass
    def suppress_event(self):
        raise FakeListener.Suppressed()


class D:
    def __init__(self, vk, flags=0, scan=0):
        self.vkCode, self.flags, self.scanCode = vk, flags, scan


def win_hook(**kw):
    c, r = core(**kw)
    h = LH.LayerHook(c, platform="win32", win=LH.WinTranslator(fake_to_char))
    h.still_down = lambda name: True                    # no GetAsyncKeyState off Windows
    h.attach(FakeListener())
    return h, c, r


def feed(h, msg, vk, flags=0):
    """-> True if the key was hidden from the app."""
    try:
        assert h.win_filter(msg, D(vk, flags)) is True
        return False
    except FakeListener.Suppressed:
        return True


def test_windows_layer_end_to_end(monkeypatch):
    monkeypatch.setattr(LH, "win_cancel_hotkeys", lambda: None)
    h, c, r = win_hook()
    DN, UP = LH.WM_KEYDOWN, LH.WM_KEYUP
    # Ctrl+Shift+Y turns the layer on; the modifiers pass, the Y is hidden
    assert not feed(h, DN, 0xA2) and not feed(h, DN, 0xA0)
    assert feed(h, DN, 0x59) and c.on
    assert feed(h, UP, 0x59) and not feed(h, UP, 0xA0) and not feed(h, UP, 0xA2)
    # A is hidden and typed as α; Shift+A as ∀; a digit passes; Ctrl+A passes
    assert feed(h, DN, 0x41) and feed(h, UP, 0x41)
    assert not feed(h, DN, 0xA0) and feed(h, DN, 0x41) and feed(h, UP, 0x41) and not feed(h, UP, 0xA0)
    assert not feed(h, DN, 0x31) and not feed(h, UP, 0x31)
    assert not feed(h, DN, 0xA2) and not feed(h, DN, 0x41) and not feed(h, UP, 0x41) and not feed(h, UP, 0xA2)
    assert r.log == [("out", "α"), ("out", "∀")]
    assert h.alive


def test_windows_ignores_its_own_unicode_and_busy_keys():
    h, c, r = win_hook()
    c.toggle()
    assert not feed(h, LH.WM_KEYDOWN, LH.VK_PACKET)
    h.is_ours = lambda: True
    assert not feed(h, LH.WM_KEYDOWN, 0x41, LH.LLKHF_INJECTED)       # our own injected key
    h.is_ours = lambda: False
    assert feed(h, LH.WM_KEYDOWN, 0x41, LH.LLKHF_INJECTED)          # someone else's injected key counts
    assert r.log == [("out", "α")]


def test_windows_hold_key_swallowed_down_and_up():
    h, c, r = win_hook(hold="ctrl_r")
    assert feed(h, LH.WM_KEYDOWN, 0xA3) and c.holding
    assert feed(h, LH.WM_KEYDOWN, 0x41) and feed(h, LH.WM_KEYUP, 0x41)
    assert feed(h, LH.WM_KEYUP, 0xA3) and not c.holding
    assert not feed(h, LH.WM_KEYDOWN, 0x41)
    assert r.log == [("out", "α")]


def test_windows_caps_lock_as_hold_never_toggles_caps():
    h, c, r = win_hook(hold="caps_lock")
    assert feed(h, LH.WM_KEYDOWN, 0x14) and c.holding
    assert feed(h, LH.WM_KEYUP, 0x14) and not c.holding


def test_windows_a_crash_in_the_hook_passes_the_key():
    h, c, r = win_hook()
    c.toggle()
    h._win.to_char = lambda *a: 1 / 0
    assert not feed(h, LH.WM_KEYDOWN, 0x41)
    assert h.seen_error is not None


def test_windows_stuck_modifier_is_forgotten():
    t = LH.WinTranslator(fake_to_char)
    t.event(LH.WM_KEYDOWN, 0xA2, 0)
    assert "ctrl_l" in t.mods
    t.forget_stuck(lambda name: False)
    assert not t.mods


def test_windows_translation_uses_layout_char_and_ignores_caps():
    t = LH.WinTranslator(lambda vk, scan, shift: "z" if not shift else "Z")      # e.g. QWERTZ
    _, e = t.event(LH.WM_KEYDOWN, 0x59, 0)
    assert e.name == "y" and e.char == "z"


# ------------------------------------------------------------------------------ macOS

def test_mac_event_cases():
    down, ismod, e = LH.mac_event(LH.KEYDOWN, 0, 0, "a")
    assert (down, ismod, e.name, e.char) == (True, False, "a", "a")
    _, _, e = LH.mac_event(LH.KEYDOWN, 0, LH.MAC_FLAG["shift"] | LH.MAC_DEVICE["shift_l"], "A")
    assert e.char == "A" and "shift_l" in e.mods
    _, _, e = LH.mac_event(LH.KEYDOWN, 0, 0x10000, "A")                 # Caps Lock only: still lower case
    assert e.char == "a"
    _, _, e = LH.mac_event(LH.KEYDOWN, 0, LH.MAC_FLAG["cmd"] | LH.MAC_DEVICE["cmd_l"], "a")
    assert e.char is None                                              # Cmd+A is a shortcut
    _, _, e = LH.mac_event(LH.KEYDOWN, 16, LH.MAC_FLAG["ctrl"] | LH.MAC_FLAG["shift"] | LH.MAC_DEVICE["ctrl_l"]
                           | LH.MAC_DEVICE["shift_l"], "\x19")
    assert e.name == "y" and e.mods == {"ctrl_l", "shift_l"}           # the hotkey, whatever the text
    down, ismod, e = LH.mac_event(LH.FLAGSCHANGED, 62, LH.MAC_FLAG["ctrl"] | LH.MAC_DEVICE["ctrl_r"], "")
    assert (down, ismod, e.name) == (True, True, "ctrl_r")
    down, ismod, e = LH.mac_event(LH.FLAGSCHANGED, 62, 0, "")
    assert down is False and e.name == "ctrl_r"


def test_mac_layer_decisions_from_events():
    c, r = core()
    DN = LH.KEYDOWN
    flags = LH.MAC_FLAG["ctrl"] | LH.MAC_FLAG["shift"] | LH.MAC_DEVICE["ctrl_l"] | LH.MAC_DEVICE["shift_l"]
    _, _, e = LH.mac_event(DN, 16, flags, "\x19")
    assert c.down(e) == TOGGLED and c.on
    _, _, e = LH.mac_event(DN, 0, 0, "a")
    assert c.down(e) == SWALLOW
    _, _, e = LH.mac_event(DN, 18, 0, "1")
    assert c.down(e) == PASS
    assert r.log == [("out", "α")]


# ------------------------------------------------------------------------------ fallback via the Observer

class PK:
    def __init__(self, char=None, name=None):
        self.char, self.name = char, name


def test_observer_fallback_erases_the_raw_key_and_types_the_sign():
    doc = FakeDoc()
    ty = Typer(doc, "word")
    c = LayerCore(KEYMAP, ty, send=doc, suppressing=False)
    hook = LH.LayerHook(c, platform="linux")
    obs = O.Observer(ty, None, layer_hook=hook)
    c.submit = obs.call_later
    c.toggle()
    for ch in "a1":                                     # the OS typed it, then the observer hears it
        doc.text(ch)
        obs.on_press(PK(ch))
        obs.on_release(PK(ch))
    obs.flush()
    assert doc.value == "α1"
    assert ty.eq.before.endswith("α1")


def test_observer_fallback_hotkey_and_shift():
    doc = FakeDoc()
    ty = Typer(doc, "word")
    c = LayerCore(KEYMAP, ty, send=doc, suppressing=False)
    hook = LH.LayerHook(c, platform="linux")
    obs = O.Observer(ty, None, layer_hook=hook)
    c.submit = lambda fn: fn()
    for k in (PK(name="ctrl_l"), PK(name="shift"), PK("Y")):
        obs.on_press(k)
    for k in (PK("Y"), PK(name="shift"), PK(name="ctrl_l")):
        obs.on_release(k)
    assert c.on
    obs.on_press(PK(name="shift"))
    doc.text("A")
    obs.on_press(PK("a"))                                # pynput reports the case the OS made; Shift decides
    obs.on_release(PK("a"))
    obs.on_release(PK(name="shift"))
    assert doc.value == "∀"


def test_observer_without_a_layer_is_unchanged():
    doc = FakeDoc()
    ty = Typer(doc, "word")
    obs = O.Observer(ty, None)
    obs.on_press(PK("a"))
    assert ty.eq.before == "a"


def test_listener_kwargs_per_platform():
    c, _ = core()
    assert set(LH.LayerHook(c, platform="win32").listener_kwargs()) == {"win32_event_filter"}
    assert set(LH.LayerHook(c, platform="darwin").listener_kwargs()) == {"darwin_intercept"}
    assert LH.LayerHook(c, platform="linux").listener_kwargs() == {}
    assert LH.LayerHook(c, platform="linux").suppressing is False


# ------------------------------------------------------------------------------ review fixes

class ShiftDoc(FakeDoc):
    """A text box on Windows: while Shift is down a Left arrow selects (we only record that it
    happened) and a plain letter arrives in capitals. lift/restore are the Sender's."""
    def __init__(self):
        super().__init__()
        self.shift = False
        self.selected = False
    def lift_shift(self):
        self.log.append(("lift",))
        self.shift = False
    def restore_shift(self):
        self.log.append(("restore",))
        self.shift = True
    def text(self, s):
        super().text(s.upper() if self.shift else s)
    def key(self, name, times=1):
        if self.shift and name == "left":
            self.selected = True
        super().key(name, times)


def test_shift_sign_lifts_shift_around_the_typing():
    """Shift+L (lim) and Shift+S (∑ template) with the finger still on Shift: no Shift+Left
    selection, no LIM, and Shift is back afterwards for the next Shift sign."""
    for ch in "LS":
        doc = ShiftDoc()
        doc.shift = True                                 # the user is holding Shift
        ty = Typer(doc, "word")
        c = LayerCore(KEYMAP, ty, send=doc)
        c.toggle()
        assert c.down(key(ch.lower(), shift=True)) == SWALLOW
        assert not doc.selected, ch
        assert doc.value.replace("⁁", "") == KEYMAP[ch][0].replace("⁁", ""), (ch, doc.value)
        assert doc.log[0] == ("lift",) and doc.log[-1] == ("restore",) and doc.shift
        assert (doc.before, doc.after) == (ty.eq.before, ty.eq.after)


def test_unshifted_sign_does_not_touch_shift():
    doc = ShiftDoc()
    c = LayerCore(KEYMAP, Typer(doc, "word"), send=doc)
    c.toggle()
    c.down(key("a"))
    assert ("lift",) not in doc.log


def test_sender_lift_releases_only_held_shifts_and_restores_if_still_held():
    from tests.test_output import fake_pynput
    kb, _ = fake_pynput()
    sent = []
    s = O.Sender(platform="win32", keyboard_module=kb, keybd=lambda vk, up: sent.append((vk, up)))
    held = {"shift_l"}
    s.physical_shift = lambda: set(held)
    s.lift_shift()
    assert sent == [(O.VK_LSHIFT, True)] and s.shift_lifted
    s.restore_shift()
    assert sent[-1] == (O.VK_LSHIFT, False) and not s.shift_lifted
    sent.clear()
    s.lift_shift()
    held.clear()                                         # the finger came off Shift meanwhile
    s.restore_shift()
    assert sent == [(O.VK_LSHIFT, True)] and not s.shift_lifted
    sent.clear()
    s.lift_shift(); s.restore_shift()                    # nothing held: nothing sent
    assert sent == []


def test_sender_lift_is_a_no_op_off_windows():
    from tests.test_output import fake_pynput
    kb, _ = fake_pynput()
    s = O.Sender(platform="darwin", keyboard_module=kb)
    s.physical_shift = lambda: {"shift_l"}
    s.lift_shift(); s.restore_shift()
    assert not s.shift_lifted


def test_async_sender_keeps_lift_and_restore_in_order():
    from equatype_desktop.sendq import AsyncSender
    doc = ShiftDoc()
    a = AsyncSender(doc)
    a.lift_shift(); a.text("x"); a.key("left"); a.restore_shift()
    assert a.flush()
    assert doc.log == [("lift",), ("text", "x"), ("key", "left", 1), ("restore",)]
    a.close()


def test_windows_text_goes_as_unicode_packets_except_control_keys():
    from tests.test_output import fake_pynput
    kb, log = fake_pynput()
    got = []
    s = O.Sender(platform="win32", keyboard_module=kb, unicode_typer=got.append)
    s.text("lim_(→)\tx")
    assert got == ["lim_(→)", "x"] and ("type", "\t") in log


def test_windows_shift_repeat_is_hidden_while_lifted():
    h, c, r = win_hook()
    c.toggle()
    lifted = [False]
    h.shift_lifted = lambda: lifted[0]
    assert not feed(h, LH.WM_KEYDOWN, 0xA0)              # Shift down reaches the app
    lifted[0] = True
    assert feed(h, LH.WM_KEYDOWN, 0xA0)                  # its auto-repeat would re-press it: hidden
    assert h.physical_shift() == {"shift_l"}             # but we still know the finger is on it
    assert not feed(h, LH.WM_KEYUP, 0xA0)                # a release always passes
    assert h.physical_shift() == set()


def test_windows_stuck_ctrl_is_dropped_before_the_next_key():
    """Ctrl released on the lock screen (no key-up seen): Shift+Y must stay a capital Y,
    not the layer hotkey, and the layer must not think every key is a shortcut."""
    h, c, r = win_hook()
    really_down = {"ctrl_l"}
    h.still_down = lambda name: name in really_down
    assert not feed(h, LH.WM_KEYDOWN, 0xA2)              # Ctrl down ... then Win+L
    really_down.clear()
    assert not feed(h, LH.WM_KEYDOWN, 0xA0)              # back: Shift + Y
    assert not feed(h, LH.WM_KEYDOWN, 0x59)
    assert not c.on


def test_hold_key_can_be_switched_off_for_the_mac():
    from equatype_desktop.controller import Controller, NullSender
    from equatype_desktop.settings import Settings
    ctl = Controller(NullSender(), Settings(layer_hold="ctrl_r"))
    assert ctl.make_layer(suppressing=True, hold_ok=False).hold == ""
    assert ctl.make_layer(suppressing=True, hold_ok=True).hold == "ctrl_r"


def test_mac_generic_flags_without_side_bits_still_count():
    flags = LH.MAC_FLAG["ctrl"] | LH.MAC_FLAG["shift"]   # e.g. a remapper that sets no side bit
    assert LH.mac_mods(flags) == {"ctrl_l", "shift_l"}
    assert LH.mac_mods(LH.MAC_FLAG["shift"] | LH.MAC_DEVICE["shift_r"]) == {"shift_r"}


def mac_setup():
    """The macOS order of calls: pynput runs on_press BEFORE darwin_intercept for each event."""
    doc = FakeDoc()
    ty = Typer(doc, "word")
    c = LayerCore(KEYMAP, ty, send=doc, next_open=lambda: ty.eq.after != "")
    hook = LH.LayerHook(c, platform="darwin")
    hook._mac_decide = lambda et, raw: hook.mac_decision(et, *raw)      # no Quartz off a Mac
    obs = O.Observer(ty, None, layer_hook=hook)

    def press(pk, raw):
        obs.on_press(pk)
        hidden = hook.mac_intercept(LH.KEYDOWN, raw) is None
        if not hidden and pk.char:
            doc.text(pk.char)                            # the app got the key
        return hidden
    return doc, ty, c, press


def test_mac_hidden_key_is_not_counted_by_the_observer():
    doc, ty, c, press = mac_setup()
    c.toggle()
    assert press(PK("a"), (0, 0, "a", 0))                # A: hidden, α typed
    assert not press(PK("1"), (18, 0, "1", 0))           # 1: reaches the app and the model
    assert doc.value == "α1"
    assert ty.eq.before == "α1"                          # not "αa1": the model matches the text


def test_mac_tab_as_next_does_not_reset_the_model():
    doc, ty, c, press = mac_setup()
    c.toggle()
    press(PK("\\"), (42, LH.MAC_FLAG["shift"] | LH.MAC_DEVICE["shift_l"], "|", 0))   # |⁁|
    assert ty.eq.after == "|"
    assert press(PK(name="tab"), (48, 0, "\t", 0))        # Tab = next: hidden, and no reset
    assert ty.eq.after == "" and ty.eq.before == "||"


def test_mac_a_failing_decision_still_lets_the_observer_count_the_key():
    doc, ty, c, press = mac_setup()
    obs_hook = LH.LayerHook(c, platform="darwin")
    obs = O.Observer(ty, None, layer_hook=obs_hook)
    obs.on_press(PK("x"))
    assert obs_hook.mac_intercept(LH.KEYDOWN, object()) is not None   # Quartz missing -> pass
    assert ty.eq.before == "x"


def test_one_lock_for_window_watcher_and_layer():
    """Two locks taken in opposite orders (window: controller->typer; watcher: typer->controller)
    could freeze the window and the key hook for good."""
    from equatype_desktop.controller import Controller, NullSender
    from equatype_desktop.settings import Settings
    ctl = Controller(NullSender(), Settings())
    assert ctl.lock is ctl.typer.lock
    import threading
    obs = O.Observer(ctl.watcher_view, None)
    def watcher():
        for _ in range(3000):
            obs.apply(("text", "1"))
    t = threading.Thread(target=watcher, daemon=True)
    t.start()
    for _ in range(3000):
        with ctl.lock:
            ctl.typer.eq.left()
    t.join(10)
    assert not t.is_alive()


def test_layer_typing_runs_on_the_worker_not_the_hook():
    queued = []
    c, r = core(submit=queued.append)
    c.toggle()
    assert c.down(key("a")) == SWALLOW and r.log == []     # decided now ...
    queued.pop()()
    assert r.log == [("out", "α")]                          # ... typed later, off the hook thread


def test_observer_callbacks_never_raise():
    class Bad:
        def __getattr__(self, n): raise RuntimeError("boom")
    obs = O.Observer(Typer(FakeDoc(), "word"), None, own_window=lambda x, y: 1 / 0)
    obs.on_click(1, 2, None, True)
    obs.on_press(Bad())
    obs.on_release(Bad())
    assert obs.last_error is not None


def test_observer_drops_a_stuck_ctrl():
    ty = Typer(FakeDoc(), "word")
    obs = O.Observer(ty, None)
    obs.on_press(PK(name="ctrl_l"))                        # its release was never seen
    obs.still_down = lambda n: False
    obs.on_press(PK("x"))
    assert ty.eq.before == "x"                             # typed, not a reset


def test_hotkey_helper_key_is_not_a_reset():
    ty = Typer(FakeDoc(), "word")
    ty.eq.saw_text("ab")
    obs = O.Observer(ty, None)
    k = PK(); k.vk = 0xE8
    obs.on_press(k)
    assert ty.eq.before == "ab"


def test_windows_late_injected_arrow_is_never_fed_to_the_layer():
    h, c, r = win_hook()
    c.toggle()
    h.is_ours = lambda: False                              # the time window has already closed
    assert not feed(h, LH.WM_KEYDOWN, 0x25, LH.LLKHF_INJECTED)
    assert not feed(h, LH.WM_KEYDOWN, 0x08, LH.LLKHF_INJECTED)


def test_mac_keypad_star_passes():
    _, _, e = LH.mac_event(LH.KEYDOWN, 67, 0, "*")
    assert e.char is None


def test_build_and_word_autocorrect_reset_the_picture():
    doc = FakeDoc()
    ty = Typer(doc, "word")
    ty.type_out("(⁁)/()")
    ty.new_equation(build=True)
    assert (ty.eq.before, ty.eq.after) == ("", "")
    for ch in "\\alpha":
        ty.saw_text(ch)
    ty.saw_text(" ")                                       # Word turns \alpha + space into α
    assert (ty.eq.before, ty.eq.after) == ("", "")


def test_review_small_fixes():
    from equatype_desktop import grid as G
    from equatype_desktop.controller import Controller, NullSender
    from equatype_desktop.settings import Settings
    assert LY.parse_chord("ctrl+shift+;") is None           # no fixed key code on every layout
    ctl = Controller(NullSender(), Settings())
    ctl.set_front("winword.exe")
    assert ctl.set_front("python3.12") == "word" and ctl.front == "winword.exe"
    ctl.make_layer(suppressing=True)
    ctl.layer.toggle()
    nxt = next(c for p, c in G.all_cells() if c.action == G.NEXT)
    assert ctl.legend_for(nxt) == "]"
    ty = Typer(FakeDoc(), "plain")
    ty.type_out("^(⁁)")
    assert ty.scripting()
    ty.saw_text(" ")
    assert not ty.scripting()


# --- per-event "ours" (cycle-2 review): decided by the OS flag, not a time window --------------

def test_windows_real_key_while_sending_is_counted_and_injected_one_is_not():
    """A real Backspace typed while a sign is still being sent reached Word, so the model must
    count it; a late key of ours (injected) must not be counted even after the window closed."""
    doc = FakeDoc()
    ty = Typer(doc, "word")
    c = LayerCore(KEYMAP, ty, send=doc, next_open=lambda: False)
    hook = LH.LayerHook(c, platform="win32", win=LH.WinTranslator(fake_to_char))
    hook.still_down = lambda name: True
    hook.attach(FakeListener())

    class Busy:
        busy_until = 1e18                               # the time window says "ours" forever
        shift_lifted = False
    obs = O.Observer(ty, Busy(), layer_hook=hook)

    def press(vk, flags, pk):
        assert hook.win_filter(LH.WM_KEYDOWN, D(vk, flags)) is True   # not hidden
        obs.on_press(pk)                                 # pynput: same thread, same event
    press(0x31, 0, PK("1"))                              # a real key, during "busy"
    assert ty.eq.before == "1"

    class Idle:
        busy_until = 0.0                                 # the time window says "not ours"
        shift_lifted = False
    obs.sender = Idle()
    hook.is_ours = lambda: True
    press(0x32, LH.LLKHF_INJECTED, PK("2"))              # one of ours, arriving late
    assert ty.eq.before == "1"


def test_mac_event_from_our_process_is_ours_and_others_are_not(monkeypatch):
    doc = FakeDoc()
    ty = Typer(doc, "word")
    c = LayerCore(KEYMAP, ty, send=doc, next_open=lambda: False)
    hook = LH.LayerHook(c, platform="darwin")
    pids = {"x": os.getpid(), "y": os.getpid() + 1}

    def decide(et, ev):                                  # stands in for Quartz's field 41
        hook._last_ours = pids[ev] == os.getpid()
        return False
    hook._mac_decide = decide

    class Busy:
        busy_until = 1e18
        shift_lifted = False
    obs = O.Observer(ty, Busy(), layer_hook=hook)
    obs.on_press(PK("y")); hook.mac_intercept(LH.KEYDOWN, "y")   # real key while busy: counted
    obs.on_press(PK("x")); hook.mac_intercept(LH.KEYDOWN, "x")   # ours: not counted
    assert ty.eq.before == "y"


def test_linux_falls_back_to_the_time_window():
    ty = Typer(FakeDoc(), "word")
    c = LayerCore(KEYMAP, ty, send=FakeDoc(), next_open=lambda: False)
    hook = LH.LayerHook(c, platform="linux")

    class Busy:
        busy_until = 1e18
        shift_lifted = False
    obs = O.Observer(ty, Busy(), layer_hook=hook)
    obs.on_press(PK("1"))
    assert ty.eq.before == ""                            # no OS flag: treated as ours


def test_pynput_injected_argument_is_used_without_a_hook():
    ty = Typer(FakeDoc(), "word")

    class Busy:
        busy_until = 1e18
        shift_lifted = False
    obs = O.Observer(ty, Busy())
    obs.on_press(PK("1"), False)                         # pynput >= 1.8: a real key
    obs.on_press(PK("2"), True)                          # injected
    assert ty.eq.before == "1"


def test_shift_is_not_forgotten_while_we_lifted_it():
    ty = Typer(FakeDoc(), "word")

    class Lifted:
        busy_until = 0.0
        shift_lifted = True
    obs = O.Observer(ty, Lifted())
    obs.still_down = lambda name: False                  # GetAsyncKeyState: everything up
    obs._shift.add("shift"); obs._mods.add("ctrl")
    obs._forget_stuck()
    assert obs._shift == {"shift"} and obs._mods == set()
    obs.sender.shift_lifted = False
    obs._forget_stuck()
    assert obs._shift == set()


def test_shift_down_is_safe_while_the_hook_changes_mods():
    import threading
    w = LH.WinTranslator(fake_to_char)
    stop = []

    def hook_thread():
        while not stop:
            w.event(LH.WM_KEYDOWN, 0xA0, 0); w.event(LH.WM_KEYUP, 0xA0, 0)
            w.event(LH.WM_KEYDOWN, 0xA2, 0); w.event(LH.WM_KEYUP, 0xA2, 0)
    t = threading.Thread(target=hook_thread, daemon=True)
    t.start()
    try:
        for _ in range(20000):
            w.shift_down()                               # must never raise
    finally:
        stop.append(1)
        t.join(2)


def test_readme_has_the_quick_guide_and_no_exam_mode():
    import re
    here = os.path.dirname(HERE)
    text = open(os.path.join(here, "README.md"), encoding="utf-8").read()
    for needle in ("Quick guide (Windows and Mac)", "pip install", "Ctrl + Shift + Y", "CHEATSHEET.md", "Turn it off"):
        assert needle in text
    assert not re.search(r"exam[_ ]mode", text, re.I)
    d = os.path.join(here, "equatype_desktop")
    for fn in os.listdir(d):
        if fn.endswith((".py", ".json")):
            assert not re.search(r"exam[_ ]mode", open(os.path.join(d, fn), encoding="utf-8").read(), re.I), fn
