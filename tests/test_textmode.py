import os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import layout as L, textmode as T

_HERE = os.path.dirname(os.path.abspath(__file__))
ORACLE = os.environ.get("EQUATYPE_ORACLE", os.path.join(_HERE, "..", "..", "testing", "stubs", "out"))
needs_oracle = pytest.mark.skipif(not os.path.isdir(ORACLE), reason="Java oracle not built")


def all_outs():
    for _, page in L.PAGES:
        for row in page():
            for k in row:
                if k.kind == L.TEXT:
                    yield k.out
                    if k.alt_out:
                        yield k.alt_out


def java(cls, lines):
    r = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-Dfile.encoding=UTF-8", "-cp", ORACLE,
                        "com.faaz.mathboard." + cls], input="".join(l + "\n" for l in lines).encode("utf-8"),
                       capture_output=True, timeout=300)
    out = [l[1:] for l in r.stdout.decode("utf-8").splitlines() if l.startswith("R")]
    assert len(out) == len(lines), r.stderr.decode()[-300:]
    return out


def test_simple_cases():
    assert T.plan("(⁁)/()").put == "⁁/"
    assert T.plan("^(2)").put == "²"
    p = T.plan("^(⁁)")
    assert p.put == "" and p.script == T.SUP
    assert T.plan("[■(⁁&@&)]").put == "[[⁁,],[,]]"
    assert T.plan("∫_(⁁)^()").script == T.SUB


def test_map_script():
    assert T.map_script("2n", T.SUP) == "²ⁿ"
    assert T.map_script("12", T.SUB) == "₁₂"


@needs_oracle
def test_plan_matches_android():
    words = sorted(set(all_outs()))
    # also sizes of picker matrices and a few hand-made ones
    for r in range(1, 5):
        for c in range(1, 8):
            g = L.grid(r, c)
            words += ["[" + g + "]", "(" + g + ")", "|" + g + "|", "[" + g + L.MID + "■(@@)]"]
    words += ["\"span\"{⁁}", "log_(⁁)()", "_(⁁)^()", "e^(⁁)", "×10^(⁁)", "x^(2)_(i)"]
    got = java("PlanServer", words)
    for w, line in zip(words, got):
        p = T.plan(w)
        steps = "".join("%d:%s|" % (s.script, s.text) for s in p.steps)
        assert "%s\t%d\t%s" % (p.put, p.script, steps) == line, w


@needs_oracle
def test_map_and_grid_match_android():
    rnd = random.Random(3)
    alphabet = "0123456789+−-=()abxyzαβ^_&@⁁⋯⋮■[]|∣ "
    lines = []
    for _ in range(600):
        s = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 14)))
        lines.append("%d\t%s" % (rnd.choice([0, 1, 2]), s))
    got = java("MapServer", lines)
    for ln, g in zip(lines, got):
        mode, s = ln.split("\t", 1)
        gt = T.grid_text(s)
        assert "%s\t%s\t%s" % (T.map_script(s, int(mode)), T.raise_fixed_scripts(s),
                               "<null>" if gt is None else gt) == g, ln
