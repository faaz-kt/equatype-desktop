"""Opens the real window and presses every key. Skipped where there is no tkinter or display
(like the dev sandbox); the Windows, Mac and Linux CI runners do run it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest

tk = pytest.importorskip("tkinter")
from equatype_desktop import grid as G, settings as S
from equatype_desktop.app import KeyboardApp
from tests.fakes import FakeDoc


APPS = []


@pytest.fixture(scope="module")
def _tk_root():
    """One Tk root for the whole module: making and destroying many roots makes Windows' Tcl
    sometimes fail to find init.tcl, which is a test-setup flake, not a keyboard bug."""
    try:
        r = tk.Tk()
    except tk.TclError as e:
        pytest.skip("no display: %s" % e)
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def root(_tk_root):
    yield _tk_root
    for app in APPS:                       # stop the old window's timers, then clear the root
        app._stop = True
        app.stop_observer()
    APPS.clear()
    for w in _tk_root.winfo_children():
        w.destroy()


def new_app(root, **kw):
    app = KeyboardApp(root, **kw)
    APPS.append(app)
    return app


def make(root, **kw):
    doc = FakeDoc()
    app = new_app(root, sender=doc, settings=S.Settings(mode=kw.pop("mode", "word"), **kw),
                  start_observer=False, poll=False, save=lambda s: True)   # never write real settings
    return app, doc


def pump(root, seconds=0.0):
    """Let Tk process events (and timers) for a while."""
    end = time.time() + seconds
    root.update()
    while time.time() < end:
        root.update()
        time.sleep(0.02)


class Ev:
    """A stand-in for a mouse event."""
    def __init__(self, x_root, y_root):
        self.x_root, self.y_root, self.x, self.y = x_root, y_root, 0, 0


def test_every_page_builds_and_every_key_presses(root):
    app, doc = make(root)
    for mode in ("word", "plain", "latex"):
        app.settings.mode = mode
        app.ctl.refresh_mode()
        for p in range(G.PAGE_COUNT):                # the tabs, the formulas page and the picker
            for second in (False, True):
                app.show_page(p)
                pump(root)
                assert len(app.cells) == sum(len(r) for r in app.ctl.rows())
                if app.ctl.second != second:
                    app.press(next(c for c, _ in app.cells if c.action == G.SECOND))
                for cell, w in list(app.cells):
                    app.press(cell)                  # may change page; the next loop resets it
                    app.ctl.second = second
                pump(root)
    assert doc.log          # something was typed


def test_formulas_page_every_group_and_every_formula(root):
    app, doc = make(root, mode="plain")
    app.show_page(G.FORMULAS_PAGE)
    pump(root)
    chips = [c for c, _ in app.cells if c.action == G.FGROUP]
    assert len(chips) == 8
    for chip in chips:
        app.press(next(c for c, _ in app.cells if c.action == G.FGROUP and c.key.page == chip.key.page))
        pump(root)
        assert app.settings.formula_group == chip.key.page
        for cell, w in list(app.cells):
            if cell.action == G.FORMULA:
                app.press(cell)
    assert doc.value                                  # formulas were typed


def test_matrix_picker_through_the_window(root):
    app, doc = make(root)
    app.show_page(G.MATRIX_PAGE)
    pump(root)
    app.press(next(c for c, _ in app.cells if c.label == "m×n…"))
    pump(root)
    assert app.ctl.page == G.MATSIZE_PAGE and len(app.cells) == sum(len(r) for r in G.build(G.MATSIZE_PAGE))
    for i in range(5):                                # every bracket style, every size
        app.press(next(c for c, _ in app.cells if c.action == G.MSTYLE and c.key.page == i))
        pump(root)
        assert app.ctl.mat_style == i
    app.press(next(c for c, _ in app.cells if c.action == G.TEXT))     # a matrix from the picker
    pump(root)
    assert app.ctl.page == G.MATRIX_PAGE and "■(" in doc.value
    assert app.tab_widgets[G.MATRIX_PAGE].cget("bg") == app.colors()["accent"]    # the matrix tab is lit


def test_chemistry_page_subscripts(root):
    app, doc = make(root)
    app.show_page(G.CHEM_PAGE)
    pump(root)
    app.press(next(c for c, _ in app.cells if c.label == "H"))
    app.press(next(c for c, _ in app.cells if c.label == "2"))
    assert doc.value == "H₂"
    sub = next(w for c, w in app.cells if c.label == "2")
    app.press(next(c for c, _ in app.cells if c.action == G.SECOND))
    assert sub.cget("text") == "₂"


def test_units_strip_appears_after_a_number_and_hides(root):
    app, doc = make(root)
    app.show_page(6)                                  # physics
    pump(root)
    assert not app.unit_btns and app.units_shown is None
    doc.text("9.8"); app.ctl.typer.saw_text("9.8")
    app.update_units(); pump(root)
    assert app.units_shown and app.unit_btns
    chips = app.unit_btns
    assert chips[0].cget("text") == "✕" and len(chips) > 2
    chips[1].event_generate("<ButtonPress-1>")        # the strip redraws itself on the press
    pump(root)
    assert "m" in doc.value.replace('"', "") and doc.value.startswith("9.8")
    app.ctl.reset(); doc.buf, doc.pos = [], 0
    doc.text("4"); app.ctl.typer.saw_text("4")
    app.update_units(); pump(root)
    assert app.units_shown
    app._hide_units(); pump(root)
    assert app.units_shown is None and not app.unit_btns
    app.toggle_units(); app.toggle_units(); pump(root)    # off and on again without errors
    app.show_page(2)
    app.update_units()
    assert app.units_shown is None                    # maths pages never suggest


def test_save_formula_long_press_removes_and_undo(root):
    saved = []
    doc = FakeDoc()
    app = new_app(root, sender=doc, settings=S.Settings(mode="word", page=G.FORMULAS_PAGE,
                                                        formula_group=6),
                  start_observer=False, poll=False, save=saved.append)
    pump(root)
    doc.text("F=ma"); app.ctl.typer.saw_text("F=ma")
    app.press(next(c for c, _ in app.cells if c.action == G.FSAVE))
    pump(root)
    assert "Saved" in app.status.cget("text") and saved and saved[-1].mine
    w = next(w for c, w in app.cells if c.action == G.FORMULA)
    w.event_generate("<ButtonPress-1>")
    pump(root, 0.9)                                    # hold past the long-press time
    w.event_generate("<ButtonRelease-1>")              # the key was removed (and redrawn) meanwhile
    pump(root)
    assert not app.ctl.store.mine
    undo = next(w for c, w in app.cells if c.action == G.FSAVE)
    assert undo.cget("text") == "↶ Undo"
    app.press(next(c for c, _ in app.cells if c.action == G.FSAVE))
    assert len(app.ctl.store.mine) == 1
    # a short tap types the saved formula and does not remove it
    doc.buf, doc.pos = [], 0
    app.ctl.reset()
    pump(root)                                         # the redrawn keys must be on screen first
    w = next(w for c, w in app.cells if c.action == G.FORMULA)
    w.event_generate("<ButtonPress-1>"); w.event_generate("<ButtonRelease-1>")
    pump(root)
    assert doc.value == "F=ma" and len(app.ctl.store.mine) == 1


def test_drag_handle_moves_the_window(root):
    app, _ = make(root)
    root.geometry("+100+100"); pump(root)
    x0, y0 = root.winfo_x(), root.winfo_y()
    app._drag_start(Ev(500, 500))
    app._drag_move(Ev(540, 520))
    pump(root)
    assert (root.winfo_x(), root.winfo_y()) != (x0, y0) or sys.platform == "darwin"
    app._drag_end(Ev(540, 520))
    assert app.settings.x is not None and app._drag is None


def test_latex_mode_labels_and_build_key(root):
    app, doc = make(root, mode="latex")
    pump(root)
    texts = {c.action: w.cget("text") for c, w in app.cells if c.action in (G.NEWEQ, G.BUILD)}
    assert texts == {G.NEWEQ: "$ $", G.BUILD: "$$"}
    app.settings.mode = "word"; app.ctl.refresh_mode(); app._mode_changed()
    texts = {c.action: w.cget("text") for c, w in app.cells if c.action in (G.NEWEQ, G.BUILD)}
    assert texts == {G.NEWEQ: "+ Eq", G.BUILD: "build"}
    app.press(next(c for c, _ in app.cells if c.action == G.BUILD))
    assert ("equation_build",) in doc.log


def test_mode_button_cycles_through_all_four(root):
    app, _ = make(root, mode="auto")
    seen = []
    for _ in range(4):
        seen.append(app.settings.mode)
        app.cycle_mode()
    assert seen == ["auto", "word", "plain", "latex"] and app.settings.mode == "auto"


def test_clicking_a_widget_types(root):
    app, doc = make(root)
    app.show_page(0)
    root.update_idletasks(); root.update()
    cell, w = next((c, w) for c, w in app.cells if c.label == "a/b")
    w.event_generate("<ButtonPress-1>")
    w.event_generate("<ButtonRelease-1>")
    root.update()
    assert doc.value == "()/()", doc.value


def test_theme_height_mode_and_toggles(root):
    app, doc = make(root)
    for _ in range(4):
        app.cycle_theme(); app.cycle_height(); app.cycle_mode()
        root.update()


def test_labels_change_with_second(root):
    app, _ = make(root)
    app.show_page(0)
    sq = next(w for c, w in app.cells if c.label == "x²")
    assert sq.cget("text") == "x²"
    app.press(next(c for c, _ in app.cells if c.action == G.SECOND))
    assert sq.cget("text") == "x³"


def test_focus_protection_reported_and_on_windows_really_set(root):
    app, _ = make(root)
    assert isinstance(app.focus_ok, bool) and "focus" in app.note
    if sys.platform.startswith("win"):
        assert app.focus_ok, app.note            # the style bit was set and read back


# ---------------------------------------------------------------- the new look and feel

def key_btn(app, label):
    return next(w for c, w in app.cells if c.label == label)


def test_press_darkens_key_and_shows_bubble_without_a_new_window(root):
    app, doc = make(root)
    app.show_page(0); pump(root)
    w = key_btn(app, "7")
    top_windows = len(root.winfo_children())
    base = w.fill()
    w.event_generate("<ButtonPress-1>"); pump(root)
    assert w.pressed and w.fill() != base                         # darker while held
    assert app.cv.find_withtag("bubble")                          # the key-pop bubble is on the canvas
    assert len(root.winfo_children()) == top_windows              # ...not a window that could take focus
    assert doc.value == "7"                                       # the key typed on press
    w.event_generate("<ButtonRelease-1>"); pump(root)
    assert not w.pressed and w.fill() == base
    assert not app.cv.find_withtag("bubble")


def test_hover_highlights_and_leaving_restores(root):
    app, _ = make(root)
    app.show_page(0); pump(root)
    w = key_btn(app, "7")
    base = w.fill()
    app.cv.event_generate("<Motion>", x=w.cx, y=w.cy); pump(root)
    assert w.hover and w.fill() != base
    app.cv.event_generate("<Leave>"); pump(root)
    assert not w.hover and w.fill() == base


def test_next_key_lights_up_when_it_has_somewhere_to_go(root):
    app, doc = make(root)
    app.show_page(0); pump(root)
    nxt = app.next_btn
    c = app.colors()
    assert nxt.base == c["ctrl"]                                  # nothing ahead: grey
    app.press(next(c_ for c_, _ in app.cells if c_.label == "a/b")); pump(root)
    assert app.next_btn.base == c["accent"]                       # an empty box is waiting: accent
    app.press(next(c_ for c_, _ in app.cells if c_.action == G.NEXT)); pump(root)
    app.ctl.typer.saw_text("1")
    app.refresh_next()
    assert app.next_btn.base in (c["accent"], c["ctrl"]) or app.next_btn.outline


def test_next_key_shows_script_suffix_in_plain_mode(root):
    app, _ = make(root, mode="plain")
    app.show_page(0); pump(root)
    app.ctl.typer.script = 1
    app.refresh_next()
    assert app.next_btn.cget("text").endswith("ⁿ")
    app.ctl.typer.script = 2
    app.refresh_next()
    assert app.next_btn.cget("text").endswith("ₙ")
    app.ctl.typer.script = 0
    app.refresh_next()
    assert "ⁿ" not in app.next_btn.cget("text") and "ₙ" not in app.next_btn.cget("text")


def test_resize_stretches_keys_and_remembers_the_width(root):
    app, _ = make(root)
    pump(root)
    w0 = app.cells[0][1].rect[2] - app.cells[0][1].rect[0]
    app.cur_w = 1100
    app.build_all(); pump(root)
    w1 = app.cells[0][1].rect[2] - app.cells[0][1].rect[0]
    assert w1 > w0
    app.settings.width = 1100
    assert S.Settings(width=1100).validate(10).width == 1100


def test_every_theme_and_size_draws_every_page(root):
    app, _ = make(root)
    for theme in S.THEMES:
        for height in S.HEIGHTS:
            app.settings.theme, app.settings.height = theme, height
            app._size_changed()
            for p in range(G.PAGE_COUNT):
                app.show_page(p)
            pump(root)
    assert app.cv.winfo_height() > 100


def test_zoom_keys_change_the_size(root):
    app, _ = make(root, height="medium")
    app.zoom(1); assert app.settings.height == "large"
    app.zoom(1); assert app.settings.height == "large"
    app.zoom(-1); assert app.settings.height == "medium"


def test_async_sender_wiring_does_not_block_and_flushes_on_close(root):
    from equatype_desktop.sendq import AsyncSender
    doc = FakeDoc()
    app = new_app(root, sender=doc, settings=S.Settings(mode="word"), start_observer=False,
                  poll=False, save=lambda s: True, async_send=True)
    assert isinstance(app.sender, AsyncSender)
    app.show_page(0); pump(root)
    t0 = time.time()
    for ch in "123":
        app.press(next(c for c, _ in app.cells if c.label == ch))
    assert time.time() - t0 < 0.5
    app.sender.flush(2)
    assert doc.value == "123"
    app.sender.close()


def test_fonts_have_glyph_families_chosen(root):
    app, _ = make(root)
    assert app.family_key and app.family_ui


def test_held_repeat_survives_a_redraw_and_stops_on_release(root):
    app, doc = make(root)
    cell = next(c for row in app.ctl.rows() for c in row if c.action == G.BACK)
    app._start_repeat(cell)
    assert app._repeat is not None
    app.build_all(); root.update()                 # e.g. the units strip appearing
    assert app._repeat is not None                 # still repeating
    app.active = None
    app._on_release(type("E", (), {"x": 0, "y": 0})())
    assert app._repeat is None
