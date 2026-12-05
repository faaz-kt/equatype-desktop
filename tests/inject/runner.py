"""End-to-end injection test: real pynput Sender + Observer + Typer typing into a separate
Tk text box process. Prints a PASS / FAIL / BLOCKED table and writes results.json.

    python tests/inject/runner.py [outdir]

BLOCKED means the machine would not deliver synthetic input (the reason is recorded). It is
never reported as PASS. Exit code is 1 only for FAIL.
"""
import faulthandler
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from tests.fakes import FakeDoc                       # noqa: E402
from tests.inject.scenarios import SCENARIOS, find   # noqa: E402
from equatype_desktop.typer import Typer             # noqa: E402

BOX = os.path.join(os.path.dirname(HERE), "helpers", "target_box.py")


# ------------------------------------------------------------------ expected (no OS)

def expected(mode, steps):
    doc = FakeDoc()
    ty = Typer(doc, mode)
    for st in steps:
        if isinstance(st, str) and st.startswith("="):
            doc.text(st[1:]); ty.saw_text(st[1:])
        elif st == "NEXT":
            ty.next()
        else:
            ty.press(find(*st))
    return doc.value


# ------------------------------------------------------------------ the target box

class Box:
    def __init__(self, tmp, name):
        self.out = os.path.join(tmp, name + ".out")
        self.ready = os.path.join(tmp, name + ".ready")
        self.stop = os.path.join(tmp, name + ".stop")
        self.proc = subprocess.Popen([sys.executable, BOX, "--out", self.out, "--ready", self.ready,
                                      "--stop", self.stop, "--timeout", "90"],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t0 = time.time()
        while not os.path.exists(self.ready):
            if self.proc.poll() is not None or time.time() - t0 > 30:
                raise RuntimeError("target box did not start: " + (self.proc.stdout.read() if self.proc.stdout else ""))
            time.sleep(0.1)
        self.info = open(self.ready, encoding="utf-8").read().strip()
        time.sleep(0.8)                                # let the OS settle focus

    def text(self):
        open(self.stop, "w").close()
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        if not os.path.exists(self.out):
            return None
        return open(self.out, encoding="utf-8").read()


# ------------------------------------------------------------------ real runs

def say(msg):
    print("[inject %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


class Hub:
    """ONE real pynput keyboard listener for the whole run, like the real app has. (Starting
    and stopping listeners over and over hangs on Linux/Xlib, which a real app never does.)
    It records every key it sees and forwards each to the Observer under test."""

    def __init__(self, keyboard):
        self.seen = []
        self.target = None
        self.listener = keyboard.Listener(on_press=self.press, on_release=self.release)
        self.listener.daemon = True
        self.listener.start()
        time.sleep(0.8)

    def press(self, key):
        self.seen.append(key)
        if self.target is not None:
            self.target.on_press(key)

    def release(self, key):
        if self.target is not None:
            self.target.on_release(key)


def settle(t=0.12):
    time.sleep(t)


def run_real(mode, steps, tmp, name, kb, hub):
    from equatype_desktop.output import Sender, Observer
    box = Box(tmp, name)
    sender = Sender()
    ty = Typer(sender, mode)
    obs = Observer(ty, sender)                         # the real Observer, fed by the real listener
    obs.start_worker()                                 # as in the app: work leaves the hook thread
    hub.target = obs
    raw = kb.Controller()                              # stands in for the physical keyboard
    try:
        time.sleep(0.4)
        for st in steps:
            if isinstance(st, str) and st.startswith("="):
                for ch in st[1:]:
                    before = len(ty.eq.before)
                    raw.type(ch)
                    t0 = time.time()
                    while time.time() - t0 < 2:        # wait for the listener to report it
                        if len(ty.eq.before) != before:
                            break
                        time.sleep(0.02)
                    time.sleep(0.3 if mode == "plain" else 0.1)
            elif st == "NEXT":
                ty.next(); settle()
            else:
                ty.press(find(*st)); settle()
        settle(0.5)
        obs.flush()
    finally:
        hub.target = None
        obs.stop()
    return box.text(), box.info


HINT = {"darwin": "macOS needs Accessibility permission for the process that sends keys (not granted on this runner)",
        "win32": "this Windows session did not deliver synthetic keys to the window"}


def preflight(kb, tmp, hub):
    """Can this machine deliver synthetic keys to a Tk box, and can the listener see them?"""
    try:
        box = Box(tmp, "probe")
    except Exception as e:
        reason = "cannot open a Tk window: %s" % str(e)[:200]
        return {"send": ("BLOCKED", reason), "listen": ("BLOCKED", reason)}
    n0 = len(hub.seen)
    ctl = kb.Controller()
    for ch in "probe":
        ctl.press(ch); ctl.release(ch); time.sleep(0.05)
    time.sleep(0.8)
    got = box.text()
    seen = len(hub.seen) - n0
    hint = HINT.get(sys.platform, "no X server, or the X window did not get the keys")
    return {
        "send": ("PASS", "box received %r" % got) if got and "probe" in got else
                ("BLOCKED", "box received %r. %s. box said: %s" % (got, hint, box.info)),
        "listen": ("PASS", "listener saw %d key presses" % seen) if seen >= 5 else
                  ("BLOCKED", "listener saw %d of 5 key presses. %s" % (seen, hint)),
    }


def main():
    faulthandler.dump_traceback_later(1300, exit=True)   # never hang a CI job: dump where we are
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "inject-out")
    os.makedirs(outdir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="inject-")
    repeat = int(os.environ.get("INJECT_REPEAT", "1"))
    try:
        from pynput import keyboard as kb
        hub = Hub(kb)
    except Exception as e:
        rows = [{"name": "pynput import / listener start", "status": "BLOCKED", "detail": repr(e)}]
        return finish(rows, outdir)
    rows = []
    say("preflight")
    pre = preflight(kb, tmp, hub)
    say("preflight done: %s / %s" % (pre["send"][0], pre["listen"][0]))
    rows.append({"name": "preflight: send keys into a Tk box", "status": pre["send"][0], "detail": pre["send"][1]})
    rows.append({"name": "preflight: listener sees keys", "status": pre["listen"][0], "detail": pre["listen"][1]})
    can_send = pre["send"][0] == "PASS"
    for i, (name, mode, steps) in enumerate(SCENARIOS):
        want = expected(mode, steps)
        if not can_send:
            rows.append({"name": name, "status": "BLOCKED", "expected": want,
                         "detail": "synthetic input is not delivered here (see preflight)"})
            continue
        passed, first_bad = 0, None
        for r in range(repeat):
            say("scenario %d.%d: %s" % (i, r, name))
            try:
                got, binfo = run_real(mode, steps, tmp, "s%d_%d" % (i, r), kb, hub)
            except Exception as e:
                got = "error: %r" % (e,)
            if got == want:
                passed += 1
            elif first_bad is None:
                first_bad = got
        rows.append({"name": name, "status": "PASS" if passed == repeat else "FAIL", "expected": want,
                     "got": first_bad, "detail": "%d/%d runs matched" % (passed, repeat)})
    if can_send and pre["listen"][0] == "PASS":
        rows.append(own_keys_row(tmp, kb, hub))
    return finish(rows, outdir)


def own_keys_row(tmp, kb, hub):
    from equatype_desktop.output import Sender, Observer
    name = "observer ignores keys the Sender types"
    try:
        box = Box(tmp, "own")
        sender = Sender()
        ty = Typer(sender, "word")
        obs = Observer(ty, sender)
        obs.start_worker()
        hub.target = obs
        time.sleep(0.4)
        ty.press(find("a/b", "123")); time.sleep(0.8)
        obs.flush()
        before = (ty.eq.before, ty.eq.after)
        hub.target = None
        obs.stop()
        got = box.text()
        ok = before == ("(", ")/()") and got == "()/()"
        return {"name": name, "status": "PASS" if ok else "FAIL", "expected": "('(', ')/()') box='()/()'",
                "got": repr(before) + " box=" + repr(got),
                "detail": "" if ok else "shadow model was changed by our own keys"}
    except Exception as e:
        return {"name": name, "status": "FAIL", "detail": repr(e)}


def finish(rows, outdir):
    with open(os.path.join(outdir, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"platform": sys.platform, "python": sys.version, "rows": rows}, f, ensure_ascii=False, indent=1)
    w = max(len(r["name"]) for r in rows)
    lines = ["", "INJECTION TEST on %s" % sys.platform, "-" * 70]
    for r in rows:
        lines.append("%-8s %-*s %s" % (r["status"], w, r["name"], r.get("detail", "")[:200]))
        if r["status"] == "FAIL" and "got" in r:
            lines.append("         expected %r\n         got      %r" % (r.get("expected"), r.get("got")))
    n = {s: sum(1 for r in rows if r["status"] == s) for s in ("PASS", "FAIL", "BLOCKED")}
    lines.append("-" * 70)
    lines.append("SUMMARY %s: PASS=%d FAIL=%d BLOCKED=%d" % (sys.platform, n["PASS"], n["FAIL"], n["BLOCKED"]))
    text = "\n".join(lines)
    print(text)
    with open(os.path.join(outdir, "table.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
