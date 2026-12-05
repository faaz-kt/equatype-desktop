"""Every physical action whose effect on the document is uncertain must reset the keyboard's
picture of the equation, so the next ⇥ never jumps by a stale amount."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import output as O
from equatype_desktop.typer import Typer
from tests.fakes import FakeSend


class K:
    def __init__(self, char=None, name=None):
        self.char, self.name = char, name


def setup(text="ab"):
    ty = Typer(FakeSend(), "word")
    ob = O.Observer(ty, own_window=lambda x, y: x < 10)
    for ch in text:
        ob.on_press(K(ch))
    assert ty.eq.before == text
    return ty, ob


def chord(ob, mods, key):
    for m in mods:
        ob.on_press(K(name=m))
    ob.on_press(key)
    for m in reversed(mods):
        ob.on_release(K(name=m))


def test_typing_over_a_shift_selection_starts_afresh():
    ty, ob = setup()
    chord(ob, ["shift"], K(name="left"))           # select the "b"
    assert ty.eq.before == "" and ty.eq.after == ""
    ob.on_press(K("c"))                            # replaces the selection
    assert ty.eq.before == "c" and ty.eq.after == ""
    for n in ("home", "end", "up", "down"):
        ty, ob = setup()
        chord(ob, ["shift"], K(name=n))
        assert ty.eq.before == ""


def test_shift_letters_still_type():
    ty, ob = setup("")
    chord(ob, ["shift"], K("X"))
    assert ty.eq.before == "X"


def test_mouse_drag_selection_resets_on_press_and_release():
    ty, ob = setup()
    r0 = ty.eq.resets
    ob.on_click(500, 50, "left", True)
    ob.on_press(K("z"))
    ob.on_click(600, 50, "left", False)            # drag ends: a selection now exists
    assert ty.eq.before == "" and ty.eq.resets >= r0 + 2


def test_right_click_menu_paste_resets():
    ty, ob = setup()
    ob.on_click(500, 50, "right", True)
    ob.on_click(500, 50, "right", False)
    ob.on_press(K("q"))                             # stale text would make this "abq"
    ob.on_click(520, 80, "left", True)              # picks "Paste" in the menu
    ob.on_click(520, 80, "left", False)
    assert ty.eq.before == ""


def test_clicks_on_our_window_never_reset():
    ty, ob = setup()
    ob.on_click(5, 5, "left", True)
    ob.on_click(5, 5, "left", False)
    assert ty.eq.before == "ab"


def test_menu_paste_via_alt_and_shift_insert_reset():
    ty, ob = setup()
    chord(ob, ["alt_l"], K("e"))                   # Alt+E opens Edit
    ob.on_press(K("p"))
    assert ty.eq.before == "p"                     # the Alt itself reset; "p" was typed after
    ty, ob = setup()
    ob.on_press(K(name="alt"))
    assert ty.eq.before == ""                      # a bare Alt (menu bar) resets
    ob.on_release(K(name="alt"))
    ty, ob = setup()
    chord(ob, ["shift"], K(name="insert"))
    assert ty.eq.before == ""


def test_altgr_characters_are_typed_text():
    ty, ob = setup("")
    ob.on_press(K(name="alt_gr"))
    ob.on_press(K("€"))
    ob.on_release(K(name="alt_gr"))
    assert ty.eq.before == "€"


def test_delete_removes_one_char_ahead_and_shift_delete_resets():
    ty, ob = setup("ab")
    ob.on_press(K(name="left")); ob.on_press(K(name="left"))
    assert ty.eq.before == "" and ty.eq.after == "ab"
    ob.on_press(K(name="delete"))
    assert ty.eq.after == "b"
    chord(ob, ["shift"], K(name="delete"))         # cut
    assert ty.eq.before == "" and ty.eq.after == ""
    ty, ob = setup()
    chord(ob, ["ctrl_l"], K(name="delete"))        # delete word
    assert ty.eq.before == ""


def test_undo_redo_cut_select_all_reset_on_windows_and_mac():
    for mod in ("ctrl_l", "ctrl_r", "cmd", "cmd_l"):
        for ch in ("z", "y", "x", "a", "v", "Z"):
            ty, ob = setup()
            chord(ob, [mod], K(ch))
            assert ty.eq.before == "", (mod, ch)
            ob.on_press(K("m"))                    # modifier released: typing works again
            assert ty.eq.before == "m"


def test_ctrl_shift_z_redo_resets():
    ty, ob = setup()
    chord(ob, ["ctrl_l", "shift"], K("Z"))
    assert ty.eq.before == ""


def test_tab_shift_tab_escape_and_function_keys_reset():
    for keys in (["tab"], ["shift", "tab"], ["esc"], ["f2"], ["f4"]):
        ty, ob = setup()
        if len(keys) == 2:
            chord(ob, [keys[0]], K(name=keys[1]))
        else:
            ob.on_press(K(name=keys[0]))
        assert ty.eq.before == "", keys


def test_option_letters_on_mac_reset():
    ty, ob = setup()
    chord(ob, ["alt"], K("π"))                     # Option+p
    assert ty.eq.before == ""


def test_next_after_selection_does_not_jump_with_stale_text():
    ty = Typer(FakeSend(), "word")
    ob = O.Observer(ty, own_window=lambda x, y: x < 10)
    ty.eq.before, ty.eq.after = "(", ")/()"          # inside a fraction: a box waits ahead
    chord(ob, ["shift"], K(name="left"))             # user selects: picture reset
    n = len(ty.send.log)
    ty.eq.next()
    assert ty.send.log[n:] == [("key", "right", 1)]  # one plain step, never a stale multi-jump
