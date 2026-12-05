"""Every key on every maths page (label, output, 2nd label/output, plain-text output)
must equal what the Android app has at the same place."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import layout as L, textmode as T

_HERE = os.path.dirname(os.path.abspath(__file__))
ORACLE = os.environ.get("EQUATYPE_ORACLE", os.path.join(_HERE, "..", "..", "testing", "stubs", "out"))
pytestmark = pytest.mark.skipif(not os.path.isdir(ORACLE), reason="Java oracle not built")


def plan(w):
    if w is None:
        return "-"
    p = T.plan(w)
    return p.put + "~" + str(p.script) + "~" + "".join("%d:%s|" % (s.script, s.text) for s in p.steps)


def android_keys():
    r = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-Dfile.encoding=UTF-8", "-cp", ORACLE,
                        "com.faaz.mathboard.KeyDump"], capture_output=True, timeout=120)
    rows = [l.split("\t") for l in r.stdout.decode("utf-8").splitlines() if l.count("\t") >= 9]
    assert rows, r.stderr.decode()[-300:]
    return rows


def desktop_keys():
    out = []
    for pi, (_, f) in enumerate(L.PAGES):
        for r, row in enumerate(f()):
            for c, k in enumerate(row):
                out.append((pi, r, c, k))
    return out


def test_same_number_of_keys_in_same_places():
    a = [(int(x[0]), int(x[1]), int(x[2])) for x in android_keys()]
    d = [(pi, r, c) for pi, r, c, _ in desktop_keys()]
    assert a == d


def test_every_key_matches():
    bad = []
    for x, (pi, r, c, k) in zip(android_keys(), desktop_keys()):
        n = lambda s: "-" if s is None else s
        atype = int(x[3])
        kind_ok = ((atype == 0 and k.kind == L.TEXT) or (atype == 15 and k.kind == L.UNIT)
                   or (atype == 8 and k.kind == L.PAGE))
        got = [n(k.label), n(k.out), n(k.alt_label), n(k.alt_out), plan(k.out), plan(k.alt_out)]
        if not kind_ok or got != x[4:10]:
            bad.append(((pi, r, c), x[4:10], got))
    assert not bad, bad[:5]
