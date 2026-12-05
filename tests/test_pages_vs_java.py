import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import layout as L
from tests import oracle

pytestmark = pytest.mark.skipif(not oracle.HAVE, reason="Java oracle not built")
JAVA_NAMES = ["CALC", "FUNC", "CALCULUS", "MATRIX", "GREEK", "LOGIC", "PHYSICS", "CHEMISTRY"]


def java_keys():
    pages = {}
    for line in oracle.run("PagesDump2").split("\n"):
        f = line.split("\t")
        if len(f) < 10:
            continue
        pages.setdefault(f[0], []).append(f)
    return pages


def nn(x):
    return None if x == "<null>" else x


def test_every_maths_key_matches_java():
    jp = java_keys()
    for (name, fn), jn in zip(L.PAGES, JAVA_NAMES):
        mine = [(r, c, k) for r, row in enumerate(fn()) for c, k in enumerate(row)]
        theirs = jp[jn]
        assert len(mine) == len(theirs), name
        for (r, c, k), f in zip(mine, theirs):
            assert (int(f[1]), int(f[2])) == (r, c), name
            want_type = {L.UNIT: 15, L.PAGE: 8}.get(k.kind, 0)
            assert int(f[3]) == want_type, (name, r, c, k.label)
            assert (f[4], nn(f[5]), nn(f[6]), nn(f[7])) == (k.label, k.out, k.alt_label, k.alt_out), (name, r, c)
