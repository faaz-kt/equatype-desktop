import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import output as O
from equatype_desktop.typer import Typer
from tests.fakes import FakeSend


class K:
    def __init__(self, char=None, name=None):
        self.char, self.name = char, name


def fake_pynput():
    log = []
    class Key:
        backspace, left, right, enter, ctrl, alt, cmd = "BS", "LEFT", "RIGHT", "ENTER", "CTRL", "ALT", "CMD"
    class Controller:
        def type(self, s): log.append(("type", s))
        def press(self, k): log.append(("press", k))
        def release(self, k): log.append(("release", k))
        def pressed(self, *ms):
            for m in ms:
                log.append(("hold", m))
            class C:
                def __enter__(s): return s
                def __exit__(s, *a): log.extend(("unhold", m) for m in ms)
            return C()
    return types.SimpleNamespace(Key=Key, Controller=Controller), log


def test_is_word_app():
    assert O.is_word_app("WINWORD.EXE") and O.is_word_app("Microsoft Word")
    assert not O.is_word_app("notepad.exe") and not O.is_word_app(None)


def test_classify():
    assert O.classify(K("a")) == ("text", "a")
    assert O.classify(K(name="space")) == ("text", " ")
    assert O.classify(K(name="backspace")) == ("backspace",)
    assert O.classify(K(name="up")) == ("reset",)
    assert O.classify(K(name="shift")) is None
    assert O.classify(K("v"), ctrl_down=True) == ("reset",)


def test_sender_sends_keys_and_marks_busy():
    kb, log = fake_pynput()
    s = O.Sender(platform="win32", keyboard_module=kb)
    s.text("ab"); s.key("left", 2)
    assert ("type", "ab") in log and log.count(("press", "LEFT")) == 2
    assert s.busy_until > 0


def test_equation_start_per_platform():
    for plat, mod in (("win32", "ALT"), ("darwin", "CTRL")):
        kb, log = fake_pynput()
        O.Sender(platform=plat, keyboard_module=kb).equation_start()
        assert ("hold", mod) in log


def test_equation_build_per_platform():
    kb, log = fake_pynput()
    O.Sender(platform="win32", keyboard_module=kb).equation_build()
    assert ("hold", "CTRL") in log and ("press", "=") in log
    kb, log = fake_pynput()
    O.Sender(platform="darwin", keyboard_module=kb).equation_build()
    assert ("hold", "CMD") in log and ("press", "=") in log and ("press", "ENTER") not in log


def test_powerpoint_equation_shortcuts():
    """Microsoft's equation shortcuts: PowerPoint adds Alt/Option (Ctrl+= is subscript there)."""
    for plat, app, start, build in (("win32", "powerpnt.exe", {"ALT"}, {"CTRL", "ALT"}),
                                    ("win32", "winword.exe", {"ALT"}, {"CTRL"}),
                                    ("darwin", "microsoft powerpoint", {"CTRL", "ALT"}, {"CMD", "ALT"}),
                                    ("darwin", "microsoft word", {"CTRL"}, {"CMD"})):
        kb, log = fake_pynput()
        O.Sender(platform=plat, keyboard_module=kb).equation_start(app)
        assert {e[1] for e in log if e[0] == "hold"} == start, (plat, app)
        kb, log = fake_pynput()
        O.Sender(platform=plat, keyboard_module=kb).equation_build(app)
        assert {e[1] for e in log if e[0] == "hold"} == build, (plat, app)


def test_observer_ignores_own_keys_and_follows_physical():
    kb, _ = fake_pynput()
    sender = O.Sender(platform="win32", keyboard_module=kb)
    ty = Typer(FakeSend(), "word")
    now = [100.0]
    ob = O.Observer(ty, sender, clock=lambda: now[0])
    ob.on_press(K("1"))
    assert ty.eq.before == "1"
    sender.busy_until = 100.05                         # we just injected something
    ob.on_press(K("2"))
    assert ty.eq.before == "1"                         # ignored
    now[0] = 100.5
    ob.on_press(K("3"))
    assert ty.eq.before == "13"
    ob.on_press(K(name="ctrl")); ob.on_press(K("v"))   # Ctrl+V
    assert ty.eq.before == ""
    ob.on_release(K(name="ctrl"))


def test_clicks_reset_unless_on_our_window():
    ty = Typer(FakeSend(), "word")
    ty.saw_text("x")
    ob = O.Observer(ty, own_window=lambda x, y: x < 10)
    ob.on_click(5, 5, None, True)
    assert ty.eq.before == "x"
    ob.on_click(500, 5, None, True)
    assert ty.eq.before == ""


def test_import_works_without_pynput():
    import importlib
    importlib.reload(O)      # module itself must import with no pynput installed


def test_observer_worker_applies_in_order_off_the_hook_thread():
    import threading
    kb, _ = fake_pynput()
    sender = O.Sender(platform="win32", keyboard_module=kb)
    ty = Typer(FakeSend(), "word")
    ob = O.Observer(ty, sender, clock=lambda: 1e9)
    ob.start_worker()
    here = threading.get_ident()
    seen_threads = []
    orig = ob.apply
    ob.apply = lambda act: (seen_threads.append(threading.get_ident()), orig(act))
    for ch in "123":
        ob.on_press(K(ch))
    assert ob.flush()
    assert ty.eq.before == "123"
    assert seen_threads and all(t != here for t in seen_threads)
    ob.stop()


def test_typer_lock_is_reentrant():
    ty = Typer(FakeSend(), "word")
    with ty.lock:
        ty.saw_text("a")        # same thread may re-enter
    assert ty.eq.before == "a"


def test_ctrl_and_shift_arrows_and_navigation_reset_the_picture():
    from types import SimpleNamespace as K
    from equatype_desktop.output import classify
    assert classify(K(name="left", char=None)) == ("left",)
    assert classify(K(name="left", char=None), ctrl_down=True) == ("reset",)
    assert classify(K(name="right", char=None), shift_down=True) == ("reset",)
    for n in ("home", "end", "page_up", "page_down", "up", "down"):
        assert classify(K(name=n, char=None)) == ("reset",)
    assert classify(K(name="backspace", char=None), ctrl_down=True) == ("reset",)
