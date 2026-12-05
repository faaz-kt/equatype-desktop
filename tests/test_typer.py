import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import layout as L
from equatype_desktop.typer import Typer
from tests.fakes import FakeDoc


def find(label, page=None):
    for name, f in L.PAGES:
        if page and name != page:
            continue
        for row in f():
            for k in row:
                if k.label == label:
                    return k
    raise KeyError(label)


def phys(doc, ty, s):
    """Type on the physical keyboard: the box gets it, and so does the listener."""
    doc.text(s)
    ty.saw_text(s)


def run(mode, steps):
    doc = FakeDoc()
    ty = Typer(doc, mode)
    for st in steps:
        if isinstance(st, str) and st.startswith("="):
            phys(doc, ty, st[1:])
        elif st == "NEXT":
            ty.next()
        else:
            ty.press(find(st[0], st[1]) if isinstance(st, tuple) else find(st))
    return doc


def test_plain_square():
    doc = run("plain", [("x", "123"), ("xⁿ", "123"), ("2", "123")])
    assert doc.value == "x²"


def test_plain_fraction():
    doc = run("plain", [("a/b", "123"), "=1", "NEXT", "=2"])
    assert doc.value == "1/2"


def test_plain_integral():
    doc = run("plain", [("∫ₐᵇ", "∫ d/dx"), "=0", "NEXT", "=1", "NEXT", ("x", "123"), ("xⁿ", "123"), ("2", "123"),
                        "NEXT", ("dx", "∫ d/dx")])
    assert doc.value == "∫₀¹ x² dx"


def test_word_fraction_next_walks_boxes():
    doc = run("word", [("a/b", "123"), "=1", "NEXT", "=2", "NEXT"])
    assert doc.value == "(1)/(2)"
    assert doc.after == ""


def test_word_integral_builds_with_space():
    doc = run("word", [("∫ₐᵇ", "∫ d/dx"), "=0", "NEXT", "=1", "NEXT", ("x", "123"), ("dx", "∫ d/dx")])
    assert doc.value == "∫_(0)^(1) x ⅆx"


def test_word_matrix_2x2():
    doc = run("word", [("[2×2]", "[ ] Aᵀ")] + sum([["=" + v, "NEXT"] for v in "1234"], []))
    assert doc.value == "[■(1&2@3&4)]"
    assert doc.after == ""


def test_unit_after_power_in_word():
    doc = run("word", [("×10ⁿ", "m/s²")] + ["=8"] + [("m/s", "m/s²")])
    assert doc.value == '×10^(8)" m/s"'   # same as Android: the gap goes inside the quotes


def test_unit_plain_gets_a_gap():
    doc = run("plain", ["=9.8", ("m/s²", "m/s²")])
    assert doc.value == "9.8 m/s²"


def test_second_function():
    doc = FakeDoc(); ty = Typer(doc, "word")
    ty.press(find("x²", "123"), second=True)
    assert doc.value == "^(3)"


def test_mode_switch_resets():
    doc = FakeDoc(); ty = Typer(doc, "word")
    ty.press(find("a/b", "123"))
    ty.set_mode("plain")
    assert (ty.eq.before, ty.eq.after) == ("", "")


def test_physical_typing_keeps_next_in_sync():
    doc = run("word", [("a/b", "123"), "=12+3", "NEXT", "=4", "NEXT"])
    assert doc.value == "(12+3)/(4)"
