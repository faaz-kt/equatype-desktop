"""Key sequences for the injection test. Same step language as tests/test_typer.py:
("label", "page")  an on-screen key        "=text"  typed on the physical keyboard
"NEXT"             the next key           ("2nd", label, page)  a second function
Expected text comes from running the same steps against FakeDoc (no OS involved)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from equatype_desktop import layout as L          # noqa: E402

SCENARIOS = [
    ("word fraction", "word", [("a/b", "123"), "=1", "NEXT", "=2", "NEXT"]),
    ("word integral", "word", [("∫ₐᵇ", "∫ d/dx"), "=0", "NEXT", "=1", "NEXT", ("x", "123"),
                               ("dx", "∫ d/dx")]),
    ("word matrix 2x2", "word", [("[2×2]", "[ ] Aᵀ")] + sum([["=" + v, "NEXT"] for v in "1234"], [])),
    ("word sqrt + physical typing", "word", [("√", "123"), "=12+3", "NEXT", "=4"]),
    ("word unit after power", "word", [("×10ⁿ", "m/s²"), "=8", ("m/s", "m/s²")]),
    ("plain x squared", "plain", [("x", "123"), ("xⁿ", "123"), ("2", "123")]),
    ("plain physical digit raised", "plain", [("x", "123"), ("xⁿ", "123"), "=2"]),
    ("plain integral", "plain", [("∫ₐᵇ", "∫ d/dx"), "=0", "NEXT", "=1", "NEXT", ("x", "123"),
                                 ("xⁿ", "123"), ("2", "123"), "NEXT", ("dx", "∫ d/dx")]),
    ("plain unit gap", "plain", ["=9.8", ("m/s²", "m/s²")]),
    ("plain fraction", "plain", [("a/b", "123"), "=1", "NEXT", "=2"]),
]


def find(label, page):
    for name, f in L.PAGES:
        if name != page:
            continue
        for row in f():
            for k in row:
                if k.label == label:
                    return k
    raise KeyError((label, page))
