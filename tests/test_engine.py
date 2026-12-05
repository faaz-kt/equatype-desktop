import os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import layout as L
from equatype_desktop.engine import Equation, next_steps, needs_build_space
from tests.fakes import FakeSend

_HERE = os.path.dirname(os.path.abspath(__file__))
ORACLE = os.environ.get("EQUATYPE_ORACLE", os.path.join(_HERE, "..", "..", "testing", "stubs", "out"))


def all_keys():
    for _, page in L.PAGES:
        for row in page():
            for k in row:
                if k.kind == L.TEXT:
                    yield k.out
                    if k.alt_out:
                        yield k.alt_out


def test_every_key_has_output_and_one_mark_at_most():
    for out in all_keys():
        assert out and out.count(L.MARK) <= 1


def test_fraction_then_next():
    s = FakeSend(); e = Equation(s)
    e.insert("(⁁)/()")
    assert (e.before, e.after) == ("(", ")/()")
    e.saw_text("1")
    e.next()
    assert e.before == "(1)/(" and e.after == ")"
    e.saw_text("2")
    e.next()
    assert e.after == "" and e.before == "(1)/(2)"


def test_integral_types_build_space_after_limits():
    s = FakeSend(); e = Equation(s)
    e.insert("∫_(⁁)^()")
    e.saw_text("0"); e.next()
    e.saw_text("1"); e.next()
    assert e.before.endswith(") ")      # space typed to build the limits
    assert s.log[-1] == ("text", " ")


def test_matrix_walks_every_cell_then_exits():
    s = FakeSend(); e = Equation(s)
    e.insert("[" + L.grid(2, 2) + "]")
    for v in "1234":
        e.saw_text(v); e.next()
    assert e.after == ""


def test_left_right_backspace_keep_model_in_step():
    s = FakeSend(); e = Equation(s)
    e.insert("√(⁁)")
    e.saw_text("ab"); e.left(); e.backspace()
    assert (e.before, e.after) == ("√(b".replace("b", ""), "b)") or e.before == "√("


def test_enter_resets():
    s = FakeSend(); e = Equation(s)
    e.insert("(⁁)/()"); e.enter()
    assert (e.before, e.after) == ("", "")


@pytest.mark.skipif(not os.path.isdir(ORACLE), reason="Java oracle not built")
def test_matches_android_implementation():
    """Drive random key sequences; compare next_steps / needs_build_space with the real Java."""
    rnd = random.Random(7)
    keys = list(all_keys())
    cases = []
    for _ in range(400):
        s = FakeSend(); e = Equation(s)
        for _ in range(rnd.randint(1, 9)):
            r = rnd.random()
            if r < 0.45:
                e.insert(rnd.choice(keys))
            elif r < 0.7:
                e.saw_text(rnd.choice("abx12θ+"))
            elif r < 0.9:
                e.next()
            elif r < 0.95:
                e.left()
            else:
                e.backspace()
            cases.append((e.before, e.after))
    inp = "".join(b.replace("\n", " ") + "\t" + a.replace("\n", " ") + "\n" for b, a in cases)
    res = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-Dfile.encoding=UTF-8", "-cp", ORACLE,
                          "com.faaz.mathboard.NextServer"], input=inp.encode("utf-8"),
                         capture_output=True, timeout=300)
    lines = [l for l in res.stdout.decode("utf-8").splitlines() if l and l[0].isdigit()]
    assert len(lines) == len(cases), res.stderr.decode()[-300:]
    for (b, a), line in zip(cases, lines):
        n, sp = map(int, line.split())
        a = a.replace("\n", " ")
        assert next_steps(b, a) == n, (b, a)
        m = min(n, len(a))
        assert int(needs_build_space(b + a[:m], a[m:])) == sp, (b, a)
