"""The keyboard window (tkinter). Thin on purpose: grid.py decides what keys exist,
controller.py decides what they do, ui_layout.py does the geometry and colour maths; this file
only draws on one Canvas and forwards mouse events.

Everything (tabs, options, keys, the key-pop bubble) is drawn on a single Canvas, so keys are
rounded, stretch when the window is resized, light up on hover and press, and the bubble can
overlap the row above without ever being a second window (a second window could take focus).

The window must never take keyboard focus from Word. On Windows that is the WS_EX_NOACTIVATE
window style, on Mac the Tk "noActivates" window attribute. Both are checked and, if they
fail, a visible note tells the user to click into their document before each key.
"""
import os
import sys
import threading
import time

import tkinter as tk
import tkinter.font as tkfont

from . import engine as EN
from . import grid as G
from . import settings as S
from . import screens as SC
from . import ui_layout as U
from .controller import Controller, NullSender
from .layer_hook import LayerHook
from .output import Observer, Sender, foreground_app, mac_trusted
from .sendq import AsyncSender

UNIT_CHIPS_MAX = 12
LONG_PRESS_MS = 600
BUBBLE_MAX_CHARS = 8

WS_EX_NOACTIVATE = 0x08000000


def enable_dpi_awareness():
    """Windows: draw at the screen's real resolution instead of letting Windows stretch (blur)
    the window. Must run before the first Tk window exists. Harmless elsewhere."""
    if not sys.platform.startswith("win"):
        return False
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)      # per-monitor
        return True
    except Exception:
        try:
            return bool(ctypes.windll.user32.SetProcessDPIAware())
        except Exception:
            return False


def apply_no_activate(root):
    """Stop the window taking focus. Returns (ok, note)."""
    try:
        root.update_idletasks()
        if sys.platform.startswith("win"):
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.GetParent.argtypes = (wintypes.HWND,)
            user32.GetParent.restype = wintypes.HWND
            user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
            user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
            hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
            style = user32.GetWindowLongW(hwnd, -20)           # GWL_EXSTYLE
            user32.SetWindowLongW(hwnd, -20, style | WS_EX_NOACTIVATE)
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0037)    # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED
            if user32.GetWindowLongW(hwnd, -20) & WS_EX_NOACTIVATE:
                return True, "focus protection on"
            return False, "focus protection failed: click into your document before each key"
        if sys.platform == "darwin":
            last = None
            # "floating" first: a "utility" panel hides itself whenever another app is active,
            # which would be always (EquaType is never the active app).
            for args in (("floating", "noActivates"), ("help", "noActivates"), ("utility", "noActivates")):
                try:
                    root.tk.call("::tk::unsupported::MacWindowStyle", "style", root._w, *args)
                    return True, "focus protection set (Mac, unverified)"
                except tk.TclError as e:
                    last = e
            return False, "focus protection unavailable (%s): click into your document before each key" % last
        return False, "focus protection not available on this system"
    except Exception as e:                                       # never let this stop the window
        return False, "focus protection error (%s): click into your document before each key" % e


class Btn:
    """One drawn button (a key, tab, option chip or unit chip). Looks like a small widget to the
    tests: cget("text"), cget("bg"), event_generate()."""

    def __init__(self, app, rect, text, base, fg, font="key", role="key", cell=None, on_press=None,
                 on_release=None, bubble=False, shadow=True, outline=None, wrap=False):
        self.app, self.rect, self.text, self.base, self.fg = app, rect, text, base, fg
        self.font, self.role, self.cell = font, role, cell
        self.on_press, self.on_release = on_press, on_release
        self.bubble, self.shadow, self.outline, self.wrap = bubble, shadow, outline, wrap
        self.hover = self.pressed = False
        self.dy = 0
        self.badge = ""                     # small corner label: the physical key (maths layer legend)
        self.poly = self.sh = self.txt = self.bt = None

    # --- drawing ---------------------------------------------------------------------
    def draw(self):
        a = self.app
        cv, m, c = a.cv, a.m, a.colors()
        x1, y1, x2, y2 = self.rect
        if self.shadow and m.shadow:
            self.sh = cv.create_polygon(U.round_points(x1, y1 + m.shadow, x2, y2 + m.shadow, m.radius),
                                        smooth=True, fill=c["shadow"], outline="")
        self.poly = cv.create_polygon(U.round_points(x1, y1, x2, y2, m.radius), smooth=True,
                                      fill=self.fill(), outline=self.outline or "",
                                      width=2 if self.outline else 0)
        self.txt = cv.create_text((x1 + x2) // 2, (y1 + y2) // 2 + self.label_dy(), text=self.text,
                                  fill=self.fg, font=a.font_for(self.font), justify="center",
                                  width=(x2 - x1 - 10) if self.wrap else 0)
        self._draw_badge()

    def label_dy(self):
        """While the layer is on every sign key's label moves down a little (badge or not, so a
        row's labels stay level) and the corner badge never touches it."""
        if self.role == "key" and self.cell is not None and self.cell.action in (G.TEXT, G.UNIT) \
                and self.app.ctl.layer_active():
            return self.app.m.badge_dy
        return 0

    def _draw_badge(self):
        a = self.app
        x1, y1, x2, y2 = self.rect
        if self.badge:
            bx, by = U.badge_anchor(self.rect, a.m)
            self.bt = a.cv.create_text(bx, by + self.dy, text=badge_text(self.badge), anchor="ne",
                                       fill=a.colors().get("legend", a.colors()["accent"]),
                                       font=a.font_for("badge"))

    def fill(self):
        return U.key_fill(self.base, self.app.colors()["text"], hover=self.hover and not self.pressed,
                          pressed=self.pressed)

    def paint(self):
        cv = self.app.cv
        if self.poly is None:               # the drag zone has nothing to draw
            return
        cv.itemconfigure(self.poly, fill=self.fill(), outline=self.outline or "",
                         width=2 if self.outline else 0)
        want = self.app.m.shadow if (self.pressed and self.shadow) else 0
        if want != self.dy:                       # a pressed key sinks into its shadow
            cv.move(self.poly, 0, want - self.dy)
            cv.move(self.txt, 0, want - self.dy)
            if self.bt is not None:
                cv.move(self.bt, 0, want - self.dy)
            self.dy = want

    def set(self, text=None, base=None, fg=None, outline="keep", badge=None):
        if badge is not None and badge != self.badge and self.txt is not None:
            old_dy = self.label_dy()
            self.badge = badge
            if self.bt is not None:
                self.app.cv.delete(self.bt)
                self.bt = None
            self._draw_badge()
            self.app.cv.move(self.txt, 0, self.label_dy() - old_dy)
        if text is not None:
            self.text = text
            self.app.cv.itemconfigure(self.txt, text=text)
        if base is not None:
            self.base = base
        if fg is not None:
            self.fg = fg
            self.app.cv.itemconfigure(self.txt, fill=fg)
        if outline != "keep":
            self.outline = outline
        self.paint()

    # --- test helpers ----------------------------------------------------------------
    @property
    def cx(self):
        return (self.rect[0] + self.rect[2]) // 2

    @property
    def cy(self):
        return (self.rect[1] + self.rect[3]) // 2

    def cget(self, name):
        return {"text": self.text, "bg": self.base, "fg": self.fg}[name]

    def event_generate(self, sequence, x=None, y=None):
        """Send a real mouse event to the canvas at this button's centre."""
        self.app.cv.event_generate(sequence, x=self.cx, y=self.cy)


def badge_text(label):
    """Windows: Segoe UI Symbol draws ⇧ as a faint hairline and bold Segoe UI has no ⬆ (it shows
    an empty box), so the Shift legend uses ↑, which bold Segoe UI has."""
    return label.replace("⇧", "↑") if sys.platform.startswith("win") else label


class Status:
    """The status line, with the widget-like cget the tests use."""

    def __init__(self, app):
        self.app = app

    def cget(self, name):
        return self.app.note or "ready"


class KeyboardApp:
    def __init__(self, root, sender=None, settings=None, start_observer=True, poll=True, save=None,
                 async_send=None):
        self.root = root
        self.save = save or S.save        # tests pass a stand-in so real settings are never touched
        self.settings = (settings or S.Settings()).validate(len(G.PAGE_NAMES))
        self.note = ""
        made_sender = sender is None
        if sender is None:
            try:
                sender = Sender()
            except Exception as e:                               # pynput missing or blocked
                sender = NullSender()
                self.note = "typing is OFF (%s)" % e
                if not getattr(sys, "frozen", False):
                    self.note += ". Install it with: pip install pynput"
        if async_send is None:
            async_send = made_sender and not isinstance(sender, NullSender)
        if async_send:                       # the window never waits for the operating system
            sender = AsyncSender(sender)
        self.sender = sender
        self.ctl = Controller(sender, self.settings)
        self.scale = U.scale_for_dpi(root.winfo_fpixels("1i"))
        self.m = U.Metrics(self.settings.height, self.scale)
        self.cells = []            # (cell, Btn) of the key rows now shown
        self.tab_widgets = []
        self.btns = []             # every button, in drawing order (the last one is on top)
        self.opts = {}
        self.unit_btns = []
        self.next_btn = None
        self._next_key = None
        self._repeat = None
        self._stop = False
        self._drag = None
        self.active = None         # the button the mouse is down on
        self.hover = None
        self.cur_w = self._start_width(root)
        self._relayout_job = None
        self.units_shown = None
        self.root.title("EquaType")
        self.root.attributes("-topmost", True)
        self.root.resizable(True, False)
        self.root.minsize(self.m.min_width, 100)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.status = Status(self)
        self._make_fonts()
        self.cv = tk.Canvas(root, width=self.cur_w, height=200, highlightthickness=0, bd=0, takefocus=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<ButtonPress-1>", self._on_press)
        self.cv.bind("<ButtonRelease-1>", self._on_release)
        self.cv.bind("<B1-Motion>", self._on_motion)
        self.cv.bind("<Motion>", self._on_motion)
        self.cv.bind("<Leave>", self._on_leave)
        self.cv.bind("<Configure>", self._on_configure)
        root.bind("<Control-plus>", lambda e: self.zoom(1))
        root.bind("<Control-equal>", lambda e: self.zoom(1))
        root.bind("<Control-minus>", lambda e: self.zoom(-1))
        self.build_all()
        if self.settings.x is not None and self.settings.y is not None:
            root.geometry("+%d+%d" % (self.settings.x, self.settings.y))
        else:
            root.geometry("+%d+%d" % (80, root.winfo_screenheight()))   # clamped up to just above the taskbar
        self.clamp_on_screen()
        self.focus_ok, focus_note = apply_no_activate(root)
        if root.state() == "withdrawn":
            root.deiconify()
        self.note = (self.note + "  " if self.note else "") + focus_note
        self._base_note = self.note        # what the status line goes back to when the layer is off
        self.refresh_status()
        self.observer = None
        self._layer_dirty = False
        self._latest_front = None
        if start_observer and not isinstance(sender, NullSender):
            self.start_observer()
        if poll:
            threading.Thread(target=self._poll_front, daemon=True).start()
            self.root.after(300, self._apply_front)
        self.root.after(250, self._tick)

    def _start_width(self, root):
        """Saved width, kept inside this size's minimum and the monitor it will open on."""
        wanted = self.settings.width or self.m.width
        try:
            x = self.settings.x if self.settings.x is not None else 80
            y = self.settings.y if self.settings.y is not None else 80
            area = SC.work_area(x, y, wanted, 100)
            max_w = (area[2] - area[0]) if area else root.winfo_screenwidth()
        except Exception:
            max_w = None
        return U.fit_width(wanted, self.m.min_width, max_w)

    # --- fonts and colours -------------------------------------------------------------
    @staticmethod
    def pt(size):
        """Tk's point on a Mac is a 72-dpi point (looks about a quarter smaller than on Windows)."""
        return int(round(size * 1.3)) if sys.platform == "darwin" else size

    def _make_fonts(self):
        fams = list(tkfont.families(self.root))
        ui = U.pick_family(sys.platform, fams, "ui") or tkfont.nametofont("TkDefaultFont").actual("family")
        key = U.pick_family(sys.platform, fams, "key") or ui
        self.family_ui, self.family_key = ui, key
        m = self.m
        self.fonts = {
            "key": tkfont.Font(root=self.root, family=key, size=self.pt(m.key_pt)),
            "small": tkfont.Font(root=self.root, family=key, size=self.pt(max(8, m.key_pt - 3))),
            "ui": tkfont.Font(root=self.root, family=ui, size=self.pt(m.ui_pt)),
            "uib": tkfont.Font(root=self.root, family=ui, size=self.pt(m.ui_pt), weight="bold"),
            "pop": tkfont.Font(root=self.root, family=key, size=self.pt(m.pop_pt)),
            "badge": tkfont.Font(root=self.root, family=ui, size=self.pt(m.badge_pt), weight="bold"),
        }

    def _resize_fonts(self):
        m = self.m
        for name, size in (("key", m.key_pt), ("small", max(8, m.key_pt - 3)), ("ui", m.ui_pt),
                           ("uib", m.ui_pt), ("pop", m.pop_pt), ("badge", m.badge_pt)):
            self.fonts[name].configure(size=self.pt(size))

    def font_for(self, name):
        return self.fonts[name]

    def colors(self):
        return G.THEME_COLORS[self.settings.theme]

    # --- building the picture ---------------------------------------------------------------
    def _units_key(self):
        try:
            units = self.ctl.unit_suggestions()
        except Exception:
            units = None
        return tuple(units[:UNIT_CHIPS_MAX]) if units else None

    def _add(self, btn, draw=True):
        self.btns.append(btn)
        if draw:
            btn.draw()
        return btn

    def build_all(self):
        """Draw everything again (page, theme, size, width or units strip changed)."""
        cv, m, c = self.cv, self.m, self.colors()
        self.cancel_interaction(keep_repeat=True)      # a held key keeps repeating over a redraw
        cv.delete("all")
        cv.configure(bg=c["bg"])
        self.root.configure(bg=c["bg"])
        self.btns, self.cells, self.tab_widgets, self.unit_btns = [], [], [], []
        self.opts, self.next_btn = {}, None
        self._next_key = None
        W = self.cur_w
        inner = W - 2 * m.pad
        y = m.pad // 2

        # --- top bar: drag handle on the left, option chips on the right
        chips = [("mode", self.cycle_mode), ("size", self.cycle_height), ("theme", self.cycle_theme),
                 ("units", self.toggle_units), ("layer", self.toggle_layer), ("reset", self.reset)]
        labels = self._option_labels()
        ui, uib = self.fonts["ui"], self.fonts["uib"]
        title, hint = "⋮⋮  EquaType", "drag here to move"
        widths = [ui.measure(labels[n]) + 2 * m.pad for n, _ in chips]
        show_title, show_hint, fits = U.fit_top_bar(widths, uib.measure(title), ui.measure(hint), W, m.pad, m.gap)
        if not fits:                                  # very narrow: shorter chip labels
            labels = self._option_labels(short=True)
            widths = [ui.measure(labels[n]) + 2 * m.pad for n, _ in chips]
            show_title, show_hint, fits = U.fit_top_bar(widths, uib.measure(title), ui.measure(hint), W, m.pad, m.gap)
        x = W - m.pad
        rects = []
        for wpx in reversed(widths):
            rects.append((x - wpx, y, x, y + m.bar_h - m.gap))
            x -= wpx + m.gap
        rects.reverse()
        handle = Btn(self, (m.pad, y, max(m.pad + 40, x), y + m.bar_h - m.gap), "", c["bg"], c["hint"],
                     role="drag", shadow=False)
        self._add(handle, draw=False)
        cv.create_text(m.pad + 4, y + (m.bar_h - m.gap) // 2, anchor="w",
                       text=title if show_title else "⋮⋮", fill=c["text"], font=uib)
        if show_hint:
            cv.create_text(m.pad + 4 + uib.measure(title) + m.pad, y + (m.bar_h - m.gap) // 2, anchor="w",
                           text=hint, fill=c["hint"], font=ui)
        for (name, cmd), r in zip(chips, rects):
            b = self._add(Btn(self, r, labels[name], c["fn"], c["text"], font="ui", role="opt",
                              on_release=cmd, shadow=False))
            self.opts[name] = b
        y += m.bar_h + m.gap

        # --- tabs
        shown = self.ctl.page if self.ctl.page < len(G.PAGE_NAMES) else G.MATRIX_PAGE
        weights = [len(n) + 3 for n in G.PAGE_NAMES]
        for i, (name, r) in enumerate(zip(G.PAGE_NAMES, U.row_rects(m.pad, inner, y, weights, m.tab_h, m.gap))):
            sel = i == shown
            b = self._add(Btn(self, r, name, c["accent"] if sel else c["fn"],
                              c["accent_text"] if sel else c["text"], font="ui", role="tab",
                              on_press=lambda i=i: self.show_page(i), shadow=False))
            self.tab_widgets.append(b)
        y += m.tab_h + m.gap

        # --- units strip (only while units are being suggested)
        self.units_shown = self._units_key()
        if self.units_shown:
            x = m.pad
            close = Btn(self, (x, y, x + m.chip_h, y + m.chip_h - 4), "✕", c["bg"], c["hint"], font="ui",
                        role="chip", on_press=self._hide_units, shadow=False)
            self._add(close)
            self.unit_btns.append(close)
            x += m.chip_h + m.gap
            for u in self.units_shown:
                wpx = max(m.chip_h, self.fonts["ui"].measure(u) + 2 * m.pad)
                if x + wpx > W - m.pad:
                    break                             # no chip may run off the right edge
                b = Btn(self, (x, y, x + wpx, y + m.chip_h - 4), u, c["key"], c["text"], font="ui",
                        role="chip", on_press=lambda u=u: self._press_unit(u), shadow=True)
                self._add(b)
                self.unit_btns.append(b)
                x += wpx + m.gap
            y += m.chip_h + m.gap

        # --- keys
        self.keys_top = y
        rows = self.ctl.rows()
        for row in rows:
            rects = U.row_rects(m.pad, inner, y, [cell.weight for cell in row], m.key_h, m.gap)
            for cell, r in zip(row, rects):
                self._add_cell(cell, r)
            y += m.key_h + m.gap

        # --- status line
        self.status_item = cv.create_text(m.pad + 2, y + m.status_h // 2 - 2, anchor="w",
                                          text=self.status_text(), fill=c["hint"], font=self.fonts["ui"])
        height = m.content_height(len(rows), units=bool(self.units_shown))
        self.cv.configure(width=W, height=height)
        self.root.geometry("%dx%d" % (W, height))
        self._height = height
        self.clamp_on_screen(grow_only=True)
        self.refresh_next()

    def _add_cell(self, cell, r):
        base, fg = self.cell_colors(cell)
        repeating = cell.action in G.REPEATING
        slot = getattr(cell.key, "slot", -1) if cell.action == G.FORMULA else -1
        small = cell.action in (G.FORMULA, G.INFO, G.FGROUP, G.MSTYLE)
        text = self.cell_text(cell)
        on_press = on_release = None
        if cell.action == G.INFO:
            pass
        elif repeating:
            on_press, on_release = (lambda cell=cell: self._start_repeat(cell)), self._stop_repeat
        elif slot >= 0:
            on_press, on_release = self._long_press_handlers(cell, slot)
        else:
            on_press = lambda cell=cell: self.press(cell)
        bubble = cell.action in (G.TEXT, G.UNIT) and 0 < len(text) <= BUBBLE_MAX_CHARS
        b = Btn(self, r, text, base, fg, font="small" if small else "key", role="key", cell=cell,
                on_press=on_press, on_release=on_release, bubble=bubble, wrap=small)
        b.badge = self.ctl.legend_for(cell)             # the physical key, while the maths layer is on
        if cell.action == G.NEXT:
            self.next_btn = b
            b.outline = self.next_colors(self.ctl.next_state())[2]
        self._add(b)
        self.cells.append((cell, b))

    def _option_labels(self, short=False):
        s = self.settings
        on = self.ctl.layer_active()
        if short:
            return {"mode": self.ctl.mode_label().replace("Auto: ", "A·"),
                    "size": s.height[0].upper(), "theme": s.theme.capitalize(),
                    "units": "U ✓" if s.units_strip else "U",
                    "layer": "Σ ON" if on else "Σ", "reset": "↺"}
        return {"mode": self.ctl.mode_label().replace("Auto: ", "Auto · "),
                "size": "Size " + s.height[0].upper(),
                "theme": s.theme.capitalize(),
                "units": "Units ✓" if s.units_strip else "Units",
                "layer": "Σ Layer ON" if on else "Σ Layer",
                "reset": "↺ Reset"}

    def cell_text(self, cell):
        if cell.action == G.BUILD and self.ctl.mode == "latex":
            return "$$"
        if cell.action == G.NEWEQ and self.ctl.mode == "latex":
            return "$ $"
        if cell.action == G.NEXT:
            return cell.label + self.ctl.next_suffix()
        return G.display_label(cell, self.ctl.second)

    def next_colors(self, state):
        """The next key: grey when idle, soft blue with an outline when it will step out of a box,
        solid accent when an empty box is waiting."""
        c = self.colors()
        if state == EN.NEXT_BOX:
            return c["accent"], c["accent_text"], None
        if state == EN.NEXT_OUT:
            return U.mix(c["ctrl"], c["accent"], 0.4), c["text"], c["accent"]
        return c["ctrl"], c["text"], None

    def cell_colors(self, cell):
        c = self.colors()
        if cell.action == G.NEXT:
            base, fg, _ = self.next_colors(self.ctl.next_state())
            return base, fg
        if cell.style == "accent":
            return c["accent"], c["accent_text"]
        return {"num": (c["key"], c["text"]), "fn": (c["fn"], c["text"]),
                "ctrl": (c["ctrl"], c["text"])}.get(cell.style, (c["fn"], c["text"]))

    def refresh_cells(self):
        c = self.colors()
        for cell, b in self.cells:
            base, fg = self.cell_colors(cell)
            if cell.action == G.SECOND and self.ctl.second:
                base, fg = c["accent"], c["accent_text"]
            if cell.action in (G.NEWEQ, G.BUILD) and not self.ctl.neweq_enabled():
                fg = c["hint"]
            if cell.action == G.NEXT:
                self._next_key = None            # refresh_next below repaints it
                continue
            b.set(text=self.cell_text(cell), base=base, fg=fg, badge=self.ctl.legend_for(cell))
        self.refresh_next()

    def refresh_next(self):
        """Colour and label of the next key from what is after the cursor."""
        b = self.next_btn
        if b is None:
            return
        state, suffix = self.ctl.next_state(), self.ctl.next_suffix()
        key = (state, suffix, self.settings.theme)
        if key == self._next_key:
            return
        self._next_key = key
        base, fg, outline = self.next_colors(state)
        b.set(text=b.cell.label + suffix, base=base, fg=fg, outline=outline)

    def refresh_options(self):
        labels, short = self._option_labels(), self._option_labels(short=True)
        for name, b in self.opts.items():
            if b.text != labels[name] and b.text != short[name]:
                self.relayout()               # the chip widths changed: draw the bar again
                return

    def status_text(self):
        """The note, cut with … to the window's width (the status line is one line high)."""
        t = self.note or "ready"
        room = self.cur_w - 2 * self.m.pad - 4
        f = self.fonts["ui"]
        if f.measure(t) <= room:
            return t
        while len(t) > 1 and f.measure(t + "…") > room:
            t = t[:-1]
        return t.rstrip() + "…"

    def refresh_status(self):
        try:
            self.cv.itemconfigure(self.status_item, text=self.status_text())
        except (AttributeError, tk.TclError):
            pass

    def relayout(self):
        self.build_all()

    def clamp_on_screen(self, grow_only=False):
        """Keep the whole window on the monitor it is on, above the taskbar or Dock. Runs at
        startup and after a size change; after the window merely grew (grow_only) it only moves
        up, never sideways, so a window on a second monitor stays there."""
        try:
            r = self.root
            x, y = r.winfo_x(), r.winfo_y()
            # before the window is shown winfo_x/y are 0: use what geometry() asked for
            pos = U.parse_geometry_pos(r.geometry())
            if pos is not None:
                x, y = pos
            w, h = self.cur_w, getattr(self, "_height", 300)
            chrome = self._chrome_height()
            area = SC.work_area(x, y, w, h)
            if area is not None:
                nx, ny = U.clamp_in_area(x, y, w, h, area, chrome)
            else:
                nx, ny = U.clamp_position(x, y, w, h, r.winfo_screenwidth(), r.winfo_screenheight(),
                                          sys.platform, self.scale, chrome)
            if grow_only:
                nx, ny = U.grow_only((x, y), (nx, ny))
            if (nx, ny) != (x, y):
                r.geometry("+%d+%d" % (nx, ny))
            self._remember_rect(nx, ny)
        except (tk.TclError, ValueError, IndexError):
            pass

    def _chrome_height(self):
        """The title bar's real height when the window is shown, else a scaled guess."""
        try:
            r = self.root
            if r.winfo_ismapped():
                d = r.winfo_rooty() - r.winfo_y()
                if 0 < d < 200:
                    return d
        except tk.TclError:
            pass
        return U.default_chrome(sys.platform, self.scale)

    def _remember_rect(self, x=None, y=None):
        """The window's place on screen, kept in a plain tuple for the mouse-hook thread (which
        must never call Tk)."""
        try:
            r = self.root
            if x is None:
                x, y = r.winfo_rootx(), r.winfo_rooty()
                self._chrome_px = self._chrome_height() + 2      # the real title bar, at any display scale
            self._rect = (x, y, max(r.winfo_width(), self.cur_w), max(r.winfo_height(), getattr(self, "_height", 0)))
        except tk.TclError:
            pass

    # --- mouse ---------------------------------------------------------------------------
    def _button_at(self, x, y):
        i = U.hit_test([b.rect for b in self.btns], x, y)
        return None if i is None else self.btns[i]

    def cancel_interaction(self, keep_repeat=False):
        self.active = None
        self.hover = None
        if not keep_repeat:
            self._stop_repeat()
        self._drag = None
        try:
            self.cv.delete("bubble")
        except tk.TclError:
            pass

    def _on_press(self, e):
        b = self._button_at(e.x, e.y)
        self.active = b
        if b is None:
            return
        if b.role == "drag":
            self._drag_start(e)
            return
        b.pressed = True
        b.paint()
        if b.bubble:
            self.show_bubble(b)
        if b.on_press:
            b.on_press()

    def _on_release(self, e):
        b, self.active = self.active, None
        self.cv.delete("bubble")
        if b is None or b not in self.btns and b.role != "drag":
            self._stop_repeat()                          # the button was redrawn while held
            if b is None:
                return
        if b.role == "drag":
            self._drag_end(e)
            return
        if b in self.btns:
            b.pressed = False
            b.paint()
        if b.on_release and (U.inside(b.rect, e.x, e.y) or b.on_release == self._stop_repeat
                             or b.cell is not None and b.cell.action in G.REPEATING):
            b.on_release()

    def _on_motion(self, e):
        if self.active is not None:
            if self.active.role == "drag":
                self._drag_move(e)
            return
        b = self._button_at(e.x, e.y)
        new = b if (b is not None and b.role != "drag") else None
        self.cv.configure(cursor="fleur" if (b is not None and b.role == "drag") else "")
        if new is not self.hover:
            if self.hover is not None and self.hover in self.btns:
                self.hover.hover = False
                self.hover.paint()
            self.hover = new
            if new is not None:
                new.hover = True
                new.paint()

    def _on_leave(self, e):
        if self.hover is not None and self.hover in self.btns:
            self.hover.hover = False
            self.hover.paint()
        self.hover = None

    def _on_configure(self, e):
        if e.width > 50 and e.width != self.cur_w:
            self.cur_w = e.width
            self.settings.width = e.width
            if self._relayout_job is not None:
                self.root.after_cancel(self._relayout_job)
            self._relayout_job = self.root.after(30, self._relayout_now)

    def _relayout_now(self):
        self._relayout_job = None
        if not self._stop:
            self.build_all()

    # --- the key-pop bubble -------------------------------------------------------------------
    def show_bubble(self, b):
        """A Gboard-style bubble with the label above the pressed key. It is drawn on the canvas,
        so it is never a window of its own and cannot take focus."""
        cv, m, c = self.cv, self.m, self.colors()
        cv.delete("bubble")
        text_px = self.fonts["pop"].measure(b.text)
        x1, y1, x2, y2 = U.bubble_rect(b.rect, text_px, self.cur_w, m.key_h, m.gap, m.pad,
                                        min_top=getattr(self, "keys_top", 0),
                                        canvas_h=self.cv.winfo_height() or None)
        cv.create_polygon(U.round_points(x1, y1 + m.shadow * 2, x2, y2 + m.shadow * 2, m.radius + 2),
                          smooth=True, fill=c["shadow"], outline="", tags="bubble")
        cv.create_polygon(U.round_points(x1, y1, x2, y2, m.radius + 2), smooth=True, fill=c["pop"],
                          outline=c["accent"], width=2, tags="bubble")
        cv.create_text((x1 + x2) // 2, (y1 + y2) // 2, text=b.text, fill=c["text"],
                       font=self.fonts["pop"], tags="bubble")
        cv.tag_raise("bubble")

    # --- actions ----------------------------------------------------------------------
    def press(self, cell):
        result = self.ctl.press(cell)
        self._after_press(result)

    def _after_press(self, result):
        msg = self.ctl.take_message()
        if msg:
            self.note = msg
            self.refresh_status()
        if self.ctl.take_dirty():
            self.save(self.settings)
        if result == "rebuild":
            self.build_all()
        else:
            self.refresh_cells()
        self.update_units()

    def remove_saved(self, slot):
        self._after_press(self.ctl.remove_saved(slot))

    def show_page(self, i):
        self.ctl.set_page(i)
        self.build_all()

    def reset(self):
        self.ctl.reset()
        self.refresh_next()
        self.update_units()

    def toggle_units(self):
        self.settings.units_strip = not self.settings.units_strip
        self.build_all()

    def zoom(self, step):
        """Ctrl +/-: the next bigger or smaller size."""
        i = max(0, min(len(S.HEIGHTS) - 1, S.HEIGHTS.index(self.settings.height) + step))
        if S.HEIGHTS[i] != self.settings.height:
            self.settings.height = S.HEIGHTS[i]
            self._size_changed()

    # --- the units strip ---------------------------------------------------------------
    def update_units(self):
        """Show chips for the units that fit the number just typed, hide the strip otherwise."""
        if self._units_key() != self.units_shown:
            self.build_all()

    def _hide_units(self):
        self.ctl.dismiss_units()
        self.update_units()

    def _press_unit(self, u):
        self.ctl.press_unit(u)
        self.update_units()

    def _tick(self):
        """Every quarter second: keep the units strip and the next key in step with what the
        physical keyboard typed."""
        if self._stop:
            return
        try:
            if self._layer_dirty:
                self._layer_dirty = False
                self._layer_changed()
            self.update_units()
            self.refresh_next()
            self._remember_rect()
            self._show_errors()
        except tk.TclError:
            return
        self.root.after(250, self._tick)

    def _show_errors(self):
        """A key that failed to send, or a key-watcher error: say so instead of failing silently."""
        errs = getattr(self.sender, "errors", None)
        err = errs.pop() if errs else None
        if errs:
            errs.clear()
        obs = self.observer
        if err is None and obs is not None and obs.last_error is not None:
            err, obs.last_error = obs.last_error, None
        if err is not None:
            self.note = "a key could not be sent or read (%s)" % (str(err) or type(err).__name__)
            self.refresh_status()

    # --- dragging by the handle (the handle never takes focus, the title bar might) ----------
    def _drag_start(self, e):
        self._drag = (self.root.winfo_x(), self.root.winfo_y(), e.x_root, e.y_root)

    def _drag_move(self, e):
        if self._drag is None:
            return
        x, y = G.drag_position(self._drag[:2], self._drag[2:], (e.x_root, e.y_root),
                               SC.virtual_bounds() or (0, 0, self.root.winfo_screenwidth(),
                                                       self.root.winfo_screenheight()))
        self.root.geometry("+%d+%d" % (x, y))

    def _drag_end(self, e):
        self._drag = None
        try:
            self.settings.x, self.settings.y = self.root.winfo_x(), self.root.winfo_y()
        except tk.TclError:
            pass
        self._remember_rect()

    def cycle_mode(self):
        s = self.settings
        s.mode = S.cycle(s.mode, S.MODES)
        self.ctl.refresh_mode()
        self._mode_changed()

    def _mode_changed(self):
        """The output format changed: relabel the keys (the formulas page also notes which
        saved formulas are in another format, so it is redrawn)."""
        self.refresh_options()
        if self.ctl.page == G.FORMULAS_PAGE:
            self.build_all()
        else:
            self.refresh_cells()
        self.update_units()

    def _size_changed(self):
        self.m = U.Metrics(self.settings.height, self.scale)
        self.cur_w = max(self.cur_w, self.m.min_width)
        self.root.minsize(self.m.min_width, 100)
        self._resize_fonts()
        self.build_all()
        self.clamp_on_screen()

    def cycle_height(self):
        self.settings.height = S.cycle(self.settings.height, S.HEIGHTS)
        self._size_changed()

    def cycle_theme(self):
        self.settings.theme = S.cycle(self.settings.theme, S.THEMES)
        self.build_all()

    def toggle_layer(self):
        """The Σ Layer chip: same as the layer hotkey."""
        if self.ctl.layer is None:
            # no key watcher (pynput missing or blocked): say so instead of doing nothing
            self.note = "maths layer unavailable: the key watcher is not running (pip install pynput)"
            self.refresh_status()
            return
        self.ctl.layer.toggle()
        self._layer_changed()

    def _layer_changed(self):
        """The layer went on or off: show or hide the key legend on the keys."""
        self.note = ("maths layer ON: %s turns it off. Blue letters show which key types what."
                     % self.ctl.layer.toggle_text()) if self.ctl.layer_active() else self._base_note
        self.build_all()

    # --- hold to repeat, and a long press on a ★ formula --------------------------------
    def _start_repeat(self, cell):
        self._stop_repeat()
        self.press(cell)
        self._repeat = self.root.after(400, lambda: self._repeat_tick(cell))

    def _repeat_tick(self, cell):
        self.press(cell)
        self._repeat = self.root.after(60, lambda: self._repeat_tick(cell))

    def _stop_repeat(self):
        if self._repeat is not None:
            self.root.after_cancel(self._repeat)
            self._repeat = None

    def _long_press_handlers(self, cell, slot):
        """A ★ formula: a tap types it, holding it removes it (like the Android app)."""
        state = {"timer": None, "fired": False}

        def fire():
            state["fired"] = True
            state["timer"] = None
            self.remove_saved(slot)

        def down():
            state["fired"] = False
            state["timer"] = self.root.after(LONG_PRESS_MS, fire)

        def up():
            if state["timer"] is not None:
                self.root.after_cancel(state["timer"])
                state["timer"] = None
            if not state["fired"]:
                self.press(cell)

        return down, up

    # --- watching the world ----------------------------------------------------------------
    def own_window(self, x, y):
        """Called on the mouse-hook thread: reads only the cached rectangle, never Tk."""
        return U.in_own_window(getattr(self, "_rect", (0, 0, 0, 0)), getattr(self, "_chrome_px", 40), x, y)

    def start_observer(self):
        if self.observer is not None:
            return
        try:
            self.observer = Observer(self.ctl.watcher_view, self.sender, own_window=self.own_window)
            self._attach_layer(self.observer)
            self.observer.start()
            if sys.platform == "darwin":
                self.root.after(1500, self._check_mac_permission)
        except Exception as e:
            self.observer = None
            self.note = self._base_note = "not watching the physical keyboard (%s)" % e
            self.refresh_status()

    def _attach_layer(self, observer):
        """Hook the maths layer to the key watcher. The hook thread only sets a flag; the window
        redraws from its own timer (Tk is not thread safe)."""
        layer = self.ctl.make_layer(suppressing=LayerHook(None).suppressing,
                                    on_change=lambda: setattr(self, "_layer_dirty", True),
                                    hold_ok=sys.platform.startswith("win"))
        if layer is None:
            self.note = self._base_note = self.ctl.message or self.note
            return
        hook = LayerHook(layer, is_ours=observer._time_ours)
        if sys.platform.startswith("win"):
            from .layer_hook import win_still_down
            observer.still_down = win_still_down
        layer.submit = observer.call_later
        observer.layer_hook = hook
        inner = getattr(self.sender, "inner", self.sender)      # the real Sender behind the queue
        if hasattr(inner, "physical_shift"):
            inner.physical_shift = hook.physical_shift
        hook.shift_lifted = lambda: bool(getattr(inner, "shift_lifted", False))

    def _check_mac_permission(self):
        """A Mac without the Accessibility permission types nothing and sees no keys, silently:
        say so in the status line instead."""
        if self._stop or mac_trusted(prompt=True) is not False:
            return
        self.note = "Mac: allow EquaType in Privacy & Security › Accessibility + Input Monitoring, then reopen it"
        self._base_note = self.note
        self.refresh_status()

    def stop_observer(self):
        if self.observer is not None:
            self.observer.stop()
            self.observer = None

    def _poll_front(self):
        while not self._stop:
            self._latest_front = foreground_app()      # also needed to switch the layer off
            time.sleep(0.5)

    def _apply_front(self):
        if self._stop:
            return
        app = getattr(self, "_latest_front", None)
        if app is not None:
            before, front_before = self.ctl.mode, self.ctl.front
            self.ctl.set_front(app)
            if self.ctl.mode != before:
                self._mode_changed()
            if (front_before is not None and self.ctl.front != front_before
                    and self.ctl.layer_active() and self.ctl.layer.on):
                # another program came to the front: the layer would turn its letters into signs
                self.ctl.layer.set_on(False)
                self._layer_dirty = False
                self._layer_changed()
                self.note = "maths layer turned off: you switched to another program"
                self.refresh_status()
        self.root.after(500, self._apply_front)

    def close(self):
        self._stop = True
        self.stop_observer()
        if isinstance(self.sender, AsyncSender):
            self.sender.close()
        try:
            self.settings.x, self.settings.y = self.root.winfo_x(), self.root.winfo_y()
        except tk.TclError:
            pass
        self.save(self.settings)
        self.root.destroy()


def main():
    try:
        enable_dpi_awareness()
        root = tk.Tk()
        if sys.platform == "darwin":
            root.withdraw()             # the no-focus window style only works before the first show
        KeyboardApp(root, settings=S.load())
        root.mainloop()
    except Exception:
        report_crash()
        raise


def report_crash():
    """The double-click app has no console: show the error and keep it in crash.log."""
    import traceback
    msg = traceback.format_exc()
    log = os.path.join(S.config_dir(), "crash.log")
    try:
        os.makedirs(S.config_dir(), exist_ok=True)
        with open(log, "w", encoding="utf-8") as f:
            f.write(msg)
    except OSError:
        log = "(could not write crash.log)"
    try:
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror("EquaType could not start", msg[-1500:] + "\n\nSaved in " + log)
        r.destroy()
    except Exception:
        pass
