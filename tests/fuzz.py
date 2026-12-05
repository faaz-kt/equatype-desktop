"""Random-sequence fuzzing of Typer against a fake text box.

    python tests/fuzz.py [sequences] [seed] [processes]

Invariants after every step (only keyboard keys and physical typing are used):
  * nothing raises
  * the typer's picture of the equation matches the text box:  doc.before ends with
    model.before and doc.after starts with model.after (exact equality until the first
    Enter / new-equation reset)
  * the cursor is inside the text
"""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import layout as L
from equatype_desktop.typer import Typer
from tests.fakes import FakeDoc

KEYS = [k for _, f in L.PAGES for row in f() for k in row if k.kind in (L.TEXT, L.UNIT)]
CTRL = [L.Key("", None, kind=L.NEXT)] * 6 + [L.Key("", None, kind=L.BACKSPACE)] * 2 + [
    L.Key("", None, kind=L.LEFT), L.Key("", None, kind=L.RIGHT), L.Key("", None, kind=L.SPACE)]
PHYS = list("abcxyz0123456789+-=*/() ,.")


def step(rnd, doc, ty):
    r = rnd.random()
    if r < 0.40:
        ty.press(rnd.choice(KEYS), second=rnd.random() < 0.25)
    elif r < 0.55:
        ty.press(rnd.choice(CTRL))
    elif r < 0.80:
        ch = rnd.choice(PHYS)
        doc.text(ch)
        ty.saw_text(ch)
    elif r < 0.84:
        doc.key("backspace")
        ty.saw_backspace()
    elif r < 0.88:
        doc.key("left")
        ty.saw_left()
    elif r < 0.92:
        doc.key("right")
        ty.saw_right()
    elif r < 0.94:
        if doc.pos < len(doc.buf):                     # physical Delete
            del doc.buf[doc.pos]
        ty.eq.after = ty.eq.after[1:]
    elif r < 0.96:
        ty.press(L.Key("", None, kind=L.ENTER))
        return True
    elif r < 0.97:
        ty.new_equation()
        return True
    else:
        ty.press(L.Key("", None, kind=L.UNIT) if False else rnd.choice(KEYS))
    return False


def check(doc, ty, exact):
    e = ty.eq
    assert 0 <= doc.pos <= len(doc.buf), "cursor outside text"
    if exact:
        assert doc.before == e.before and doc.after == e.after, (doc.before, e.before, doc.after, e.after)
    else:
        assert doc.before.endswith(e.before) and doc.after.startswith(e.after), (doc.before, e.before, doc.after, e.after)


def one(seed, mode):
    rnd = random.Random(seed)
    doc = FakeDoc()
    ty = Typer(doc, mode)
    exact = True
    log = []
    for _ in range(rnd.randint(1, 25)):
        state = (doc.before, doc.after, ty.eq.before, ty.eq.after, ty.script, len(ty.pending))
        n = len(doc.log)
        r0 = ty.eq.resets
        reset = step(rnd, doc, ty)
        if reset or ty.eq.resets != r0:
            exact = False
        log.append((state, doc.log[n:]))
        check(doc, ty, exact)
    return doc


def worker(args):
    start, count, mode = args
    fails = []
    for s in range(start, start + count):
        try:
            one(s, mode)
        except Exception as ex:          # AssertionError or crash
            fails.append((s, mode, repr(ex)[:300]))
            if len(fails) >= 20:
                break
    return fails


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    procs = int(sys.argv[3]) if len(sys.argv) > 3 else os.cpu_count()
    import multiprocessing as mp
    chunk = max(1, n // (procs * 4))
    jobs = [(seed * 10_000_000 + i, min(chunk, n - i), m) for i in range(0, n, chunk) for m in ("word", "plain")]
    with mp.Pool(procs) as pool:
        allf = [f for r in pool.map(worker, jobs) for f in r]
    print("sequences: %d per mode (x2 modes), failures: %d" % (n, len(allf)))
    for f in allf[:10]:
        print(f)
    return 1 if allf else 0


if __name__ == "__main__":
    sys.exit(main())
