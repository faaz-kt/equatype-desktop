"""Bugs found by tests/fuzz.py, each kept as a small reproduction."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import layout as L
from equatype_desktop.typer import Typer
from tests.fakes import FakeDoc


def test_next_at_end_of_equation_steps_out_and_forgets():
    """Bug 1: next with nothing ahead sent Right but kept the old picture, so the model
    drifted from the real text. Now it steps out and starts afresh."""
    doc = FakeDoc(); ty = Typer(doc, "word")
    doc.text("x"); ty.saw_text("x")
    doc.text("tail"); doc.key("left", 4)            # text after the cursor the model never saw
    ty.reset()
    ty.next()
    assert (ty.eq.before, ty.eq.after) == ("", "")
    assert doc.pos == 2                              # the Right arrow was sent


def test_arrow_past_the_edge_of_the_known_text_forgets():
    """Bug 2: Left/Right beyond the part of the text the model knows left it out of step."""
    doc = FakeDoc(); ty = Typer(doc, "word")
    doc.text("abc"); doc.key("left", 3)              # cursor at the start, model knows nothing
    ty.eq.reset()
    ty.eq.right()
    assert (ty.eq.before, ty.eq.after) == ("", "")
    ty.eq.saw_text("z")
    ty.eq.left(); ty.eq.left()                       # second Left goes past what it knows
    assert ty.eq.before == "" and ty.eq.after == ""


def test_physical_arrows_inside_known_text_still_track():
    doc = FakeDoc(); ty = Typer(doc, "word")
    ty.press(L.Key("a/b", "(⁁)/()"))
    doc.text("1"); ty.saw_text("1")
    doc.key("left"); ty.saw_left()
    assert (ty.eq.before, ty.eq.after) == ("(", "1)/()")


def test_label_characters_match_android():
    """Bug 3 (cosmetic): hat labels used the wrong Unicode form on two pages."""
    from tests.test_keys_vs_android import desktop_keys
    keys = {(pi, r, c): k for pi, r, c, k in desktop_keys()}
    assert keys[(1, 3, 3)].alt_label == "a\u0302"
    assert keys[(3, 1, 5)].alt_label == "\u00e2"
