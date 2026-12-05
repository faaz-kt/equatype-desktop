"""next_steps and needs_build_space vs the real Android code on states reached by fuzzing.

N=300000 python -m pytest tests/test_oracle_large.py   # more states (default 20000)
"""
import os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop.engine import next_steps, needs_build_space
from equatype_desktop.typer import Typer
from tests import fuzz
from tests.fakes import FakeDoc

_HERE = os.path.dirname(os.path.abspath(__file__))
ORACLE = os.environ.get("EQUATYPE_ORACLE", os.path.join(_HERE, "..", "..", "testing", "stubs", "out"))
N = int(os.environ.get("N", "20000"))
pytestmark = pytest.mark.skipif(not os.path.isdir(ORACLE), reason="Java oracle not built")


def states(mode, n, seed):
    rnd = random.Random(seed)
    out = set()
    while len(out) < n:
        doc = FakeDoc(); ty = Typer(doc, mode)
        for _ in range(rnd.randint(1, 25)):
            fuzz.step(rnd, doc, ty)
            out.add((ty.eq.before.replace("\n", " "), ty.eq.after.replace("\n", " ")))
    return sorted(out)


def java(cls, cases):
    inp = "".join(b + "\t" + a + "\n" for b, a in cases)
    r = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-Dfile.encoding=UTF-8", "-cp", ORACLE,
                        "com.faaz.mathboard." + cls], input=inp.encode("utf-8"), capture_output=True, timeout=1800)
    lines = [l for l in r.stdout.decode("utf-8").splitlines() if l and l[0].isdigit()]
    assert len(lines) == len(cases), r.stderr.decode()[-300:]
    return [tuple(map(int, l.split())) for l in lines]


@pytest.mark.parametrize("mode,cls", [("word", "NextServer"), ("plain", "NextServerText")])
def test_next_steps_match(mode, cls):
    cases = states(mode, N, 99)
    got = java(cls, cases)
    for (b, a), (n, sp) in zip(cases, got):
        assert next_steps(b, a, mode == "plain") == n, (mode, b, a)
        if mode == "word":
            m = min(n, len(a))
            assert int(needs_build_space(b + a[:m], a[m:])) == sp, (b, a)
