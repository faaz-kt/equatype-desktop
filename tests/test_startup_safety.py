"""S6 review: starting without pynput or tkinter must fail soft, and two window helpers that need
no real Tk (checked with a stand-in tkinter, so they also run where tkinter is missing)."""
import importlib
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest

from equatype_desktop import grid as G, settings as S, ui_layout as U
from equatype_desktop.controller import Controller, NullSender


def test_sender_without_pynput_raises_import_error_and_the_controller_still_works(monkeypatch):
    from equatype_desktop import output
    monkeypatch.setitem(sys.modules, "pynput", None)           # "import pynput" now raises ImportError
    with pytest.raises(ImportError):
        output.Sender()
    ctl = Controller(NullSender(), S.Settings())                # what the window falls back to
    first = ctl.rows()[0][0]
    ctl.press(first)                                            # a key press types nothing, crashes nothing
    assert ctl.make_layer(suppressing=lambda: False) is not None


def test_observer_start_without_pynput_raises_import_error(monkeypatch):
    from equatype_desktop import output
    monkeypatch.setitem(sys.modules, "pynput", None)
    obs = output.Observer(Controller(NullSender(), S.Settings()).watcher_view)
    with pytest.raises(ImportError):                            # app.start_observer catches this
        obs.start()


@pytest.fixture
def app_module(monkeypatch):
    """equatype_desktop.app imported against a stand-in tkinter (only if the real one is absent)."""
    try:
        import tkinter  # noqa: F401
        yield importlib.import_module("equatype_desktop.app")
        return
    except ImportError:
        pass
    tk = types.ModuleType("tkinter")
    tk.TclError = type("TclError", (Exception,), {})
    font = types.ModuleType("tkinter.font")
    tk.font = font
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setitem(sys.modules, "tkinter.font", font)
    monkeypatch.delitem(sys.modules, "equatype_desktop.app", raising=False)
    mod = importlib.import_module("equatype_desktop.app")
    yield mod
    sys.modules.pop("equatype_desktop.app", None)


def test_start_width_is_inside_the_minimum_and_the_screen(app_module, monkeypatch):
    KA = app_module.KeyboardApp
    fake = types.SimpleNamespace(settings=S.Settings(width=5000, x=100, y=100), m=U.Metrics("large", 1.0))
    root = types.SimpleNamespace(winfo_screenwidth=lambda: 1366)
    monkeypatch.setattr(app_module.SC, "work_area", lambda *a, **k: None)
    assert KA._start_width(fake, root) == 1366                  # saved on a big monitor, now a laptop
    fake.settings.width = 300
    assert KA._start_width(fake, root) == fake.m.min_width      # too narrow for this size
    fake.settings.width = None
    assert KA._start_width(fake, root) == fake.m.width
    monkeypatch.setattr(app_module.SC, "work_area", lambda *a, **k: (0, 0, 1000, 700))
    fake.settings.width = 1500
    assert KA._start_width(fake, root) == 1000                  # the monitor's own work area wins


def test_layer_chip_without_a_key_watcher_says_why(app_module):
    KA = app_module.KeyboardApp
    shown = []
    fake = types.SimpleNamespace(ctl=types.SimpleNamespace(layer=None), note="",
                                 refresh_status=lambda: shown.append(fake.note))
    KA.toggle_layer(fake)
    assert shown and "pynput" in shown[0]
