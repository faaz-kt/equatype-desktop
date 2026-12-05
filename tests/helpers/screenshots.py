"""Opens the real window and saves a PNG of every page in every theme (run on CI runners).
usage: python tests/helpers/screenshots.py OUT_DIR"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import tkinter as tk
from PIL import ImageGrab
from equatype_desktop import grid as G, settings as S
from equatype_desktop.app import KeyboardApp
from tests.fakes import FakeDoc

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tag = sys.platform.replace("darwin", "mac").replace("win32", "windows").replace("linux", "linux")
root = None


def shot(name):
    root.update_idletasks(); root.update()
    time.sleep(0.4)
    root.update()
    img = ImageGrab.grab()
    scale = img.width / max(1, root.winfo_screenwidth())
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    box = tuple(int(v * scale) for v in (max(0, x - 12), max(0, y - 40), x + w + 12, y + h + 12))
    img.crop(box).save(os.path.join(out, "%s_%s.png" % (tag, name)))
    print("saved", name, img.size, box, flush=True)


from equatype_desktop.app import enable_dpi_awareness
enable_dpi_awareness()
root = tk.Tk()          # one window for the whole run: a second tk.Tk() crashes Tk on macOS
root.geometry("+80+80")


def new_app(theme, **kw):
    for w in root.winfo_children():
        w.destroy()
    kw.setdefault("x", 80)
    kw.setdefault("y", 60)                          # a known place, clear of the taskbar and Dock
    settings = S.Settings(mode=kw.pop("mode", "word"), theme=theme, **kw)
    doc = FakeDoc()
    app = KeyboardApp(root, sender=doc, settings=settings, start_observer=False, poll=False,
                      save=lambda s: True)
    return app, doc


def key(app, label):
    return next(w for c, w in app.cells if c.label == label)


def press_hold(app, label):
    """Press a key and keep it down, as a finger would, so the shot shows the pop bubble."""
    w = key(app, label)
    w.event_generate("<ButtonPress-1>")
    root.update()
    return w


def release(w):
    w.event_generate("<ButtonRelease-1>")
    root.update()


for theme in ("light", "dark", "amoled"):
    app, doc = new_app(theme)
    for p in (range(len(G.PAGE_NAMES)) if theme != "amoled" else (0, 2, 5)):
        app.show_page(p)
        shot("%s_page%d" % (theme, p))
    app._stop = True

for theme in ("light", "dark"):
    app, doc = new_app(theme)
    app.show_page(0)
    w = press_hold(app, "7")
    shot("%s_pressed_bubble" % theme)
    release(w)
    # a top-row key: the bubble must sit beside it, never over the page tabs
    top = min((wd for _, wd in app.cells if getattr(wd, "bubble", False)),
              key=lambda wd: (wd.rect[1], wd.rect[0]))
    top.event_generate("<ButtonPress-1>")
    root.update()
    shot("%s_top_row_bubble" % theme)
    release(top)
    app.cv.event_generate("<Motion>", x=key(app, "8").cx, y=key(app, "8").cy)
    root.update()
    shot("%s_hover" % theme)
    app.cv.event_generate("<Leave>")
    # an empty fraction box is waiting: the next key lights up
    app.press(next(c for c, _ in app.cells if c.label == "a/b"))
    shot("%s_next_lit" % theme)
    app._stop = True

app, doc = new_app("light", mode="plain")
app.show_page(0)
app.ctl.typer.script = 1
app.refresh_next()
shot("plain_script_next")
app._stop = True

for name, page, extra in (("formulas", G.FORMULAS_PAGE, {}), ("matrix_picker", G.MATSIZE_PAGE, {}),
                          ("chemistry", G.CHEM_PAGE, {})):
    app, doc = new_app("light", **extra)
    app.show_page(page)
    shot(name)
    app._stop = True

app, doc = new_app("dark", height="large")
app.show_page(2)
shot("dark_large_page2")
app._stop = True
app, doc = new_app("light", height="small", width=700)
app.show_page(0)
shot("light_small_narrow")
app._stop = True


def layer_on(app):
    app.ctl.make_layer(suppressing=True)
    app.ctl.layer.toggle()
    app._layer_changed()


def second_on(app):
    app.press(next(c for c, _ in app.cells if c.action == G.SECOND))


# every size, with the maths layer legend and with 2nd on (the corner labels must never collide)
for height in ("small", "medium", "large"):
    for theme in ("light", "dark"):
        app, doc = new_app(theme, height=height)
        for p in (0, 1, 4, 5):
            app.show_page(p)
            shot("%s_%s_page%d" % (theme, height, p))
        layer_on(app)
        for p in (0, 1, 2, 4, 5, 6):
            app.show_page(p)
            shot("%s_%s_layer_page%d" % (theme, height, p))
        app.show_page(1)
        second_on(app)
        shot("%s_%s_layer_2nd_page1" % (theme, height))
        app._stop = True

for height in ("small", "large"):
    app, doc = new_app("amoled", height=height)
    layer_on(app)
    for p in (0, 4):
        app.show_page(p)
        shot("amoled_%s_layer_page%d" % (height, p))
    app._stop = True

app, doc = new_app("light")
for p in (0, 2, 5, 7):
    app.show_page(p)
    second_on(app)
    shot("light_2nd_page%d" % p)
    second_on(app)                                   # off again
layer_on(app)
for p in (3, 7, 8):
    app.show_page(p)
    shot("light_layer_page%d" % p)
app.show_page(6)
app.ctl.typer.eq.saw_text("v = 9.8")
app.update_units()
shot("light_layer_units_page6")
app._stop = True

for height in ("small", "medium", "large"):          # the top bar at the narrowest window
    from equatype_desktop import ui_layout as UL
    w = UL.Metrics(height).min_width
    app, doc = new_app("light", height=height, width=w, mode="auto")
    layer_on(app)
    app.show_page(4)
    shot("light_%s_minwidth_layer_page4" % height)
    top = max((wd for _, wd in app.cells if getattr(wd, "bubble", False)),
              key=lambda wd: (-wd.rect[1], wd.rect[0]))
    top.event_generate("<ButtonPress-1>")
    root.update()
    shot("light_%s_minwidth_rightmost_bubble" % height)
    release(top)
    app._stop = True

app, doc = new_app("dark")
app.note = "Mac: allow EquaType in Privacy & Security › Accessibility + Input Monitoring, then reopen it"
app.refresh_status()
shot("dark_long_status_note")
app._stop = True
root.destroy()
