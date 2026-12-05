import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import layout as L, matsize as MS
from equatype_desktop.typer import Typer
from tests.fakes import FakeDoc
from tests.problems import load_problems, balanced, ANDROID_PAGES

PROBLEMS = load_problems()


def all_keys(page_name=None):
    for name, f in L.PAGES:
        if page_name and name != page_name:
            continue
        for row in f():
            for k in row:
                yield name, k
    if page_name is None:                       # the matrix size picker ("[m×n]" is one of its keys)
        for row in MS.size_page(MS.MS_SQUARE):
            for k in row:
                yield "matsize", k


def find_key(label=None, out=None, page=None, second=None):
    """(key, second) by label (primary, else second label) or by the text it types."""
    pname = ANDROID_PAGES[page] if page is not None else None
    cands = []
    for name, k in all_keys(pname):
        if label is not None:
            if k.label == label and second is not True:
                cands.append((k, False))
            elif k.alt_label == label and second is not False:
                cands.append((k, True))
        else:
            if k.out == out:
                cands.append((k, False))
            elif k.alt_out == out:
                cands.append((k, True))
    if not cands:
        raise KeyError(label if label is not None else out)
    cands.sort(key=lambda c: c[1])        # primary first
    return cands[0]


def play(steps, mode="word"):
    doc = FakeDoc()
    ty = Typer(doc, mode)
    for s in steps:
        if s == "NEXT":
            ty.next()
        elif s == "LEFT":
            ty.eq.left()
        elif s[0] in "K2" and ":" in s and (s[1] == ":" or s[1] == "@"):
            head, label = s.split(":", 1)
            page = int(head.split("@")[1]) if "@" in head else None
            want_second = True if head[0] == "2" else None      # "2:" = the 2nd label only
            k, alt = find_key(label=label, page=page, second=want_second)
            ty.press(k, second=alt)
        else:
            for ch in s:
                if ord(ch) < 128:
                    doc.text(ch)                     # physical keyboard
                    ty.saw_text(ch)
                else:                                # not on a physical keyboard: our key
                    k, alt = find_key(out=ch)
                    ty.press(k, second=alt)
    return doc


MARKED = [pytest.param(*p, id=p[1]) for p in PROBLEMS]


@pytest.mark.parametrize("lvl,title,steps,want", MARKED)
def test_word_problem(lvl, title, steps, want):
    got = play(steps, "word").value
    assert got.replace(" ", "") == want.replace(" ", ""), got
    assert balanced(got)


def test_there_are_41():
    assert len(PROBLEMS) == 41


@pytest.mark.parametrize("lvl,title,steps,want", MARKED)
def test_plain_mode_runs_and_has_no_word_syntax(lvl, title, steps, want):
    got = play(steps, "plain").value
    assert "■" not in got and "ⅆ" not in got and "^(" not in got, got
