"""The brain of the window, free of Tk: which page, whether 2nd is on, which mode (Word, plain
or LaTeX), the formulas and the matrix picker, the units strip, and what each cell does. Safe to
use from the window thread and the key-watcher thread."""
import threading

from . import engine as EN
from . import formulas as FM
from . import grid as G
from . import latex as LX
from . import layer as LY
from . import layermap as LM
from . import layout as L
from . import units as U
from .output import is_word_app
from .typer import Typer

OWN_PROCESSES = ("python", "python.exe", "pythonw.exe", "python3", "equatype", "equatype.exe")
MODE_NUMBER = {"word": FM.WORD, "plain": FM.PLAIN, "latex": FM.LATEX}
SAVE_MESSAGES = {"saved": "Saved to ★ My formulas", "already": "Already in ★ My formulas",
                 "full": "★ My formulas is full: long-press one to remove it",
                 "empty": "Nothing to save: type a formula first"}


class NullSender:
    """Used when pynput is missing: the window works but types nothing."""
    def text(self, s): pass
    def key(self, name, times=1): pass
    def equation_start(self, app=None): pass
    def equation_build(self, app=None): pass


class LockedTyper:
    """Lets the key-watcher thread update the Typer without racing the window thread."""
    def __init__(self, typer, lock):
        self._t, self._lock = typer, lock

    def __getattr__(self, name):
        attr = getattr(self._t, name)
        if not callable(attr):
            return attr
        def wrapped(*a, **k):
            with self._lock:
                return attr(*a, **k)
        return wrapped


class Controller:
    def __init__(self, sender, settings):
        self.settings = settings
        self.store = FM.FormulaStore(settings.mine, settings.recent)
        self.typer = Typer(sender, "word", store=self.store)
        # ONE lock for the window, the key watcher and the layer: two locks taken in opposite
        # orders (window: controller then typer; watcher: typer then controller) could deadlock.
        self.lock = self.typer.lock
        self.watcher_view = LockedTyper(self.typer, self.lock)
        self.second = False
        self.page = settings.page
        self.typer.set_page(G.page_name(self.page))
        self.mat_style = 0
        self.front = None            # the app last seen in front (name), or None
        self.mode = "word"
        self.message = ""            # a line for the status bar ("Saved to ★ …")
        self.dirty = False           # settings changed in a way worth saving now
        self.units_dismissed = False
        self.layer = None            # the single-key maths layer (layer.LayerCore), see make_layer
        self.layer_legend = {}       # sign -> the physical key that types it
        self.refresh_mode()

    # --- the maths layer ------------------------------------------------------------
    def make_layer(self, suppressing, submit=None, on_change=None, hold_ok=True):
        """Build the layer from layer_map.json and the user's settings. None if the map is broken
        (the keyboard then works as before, with a message). hold_ok=False ignores the hold key
        (a Mac cannot hide a modifier, so a held right Ctrl would turn every key into a shortcut)."""
        try:
            keymap = LM.load()
        except LM.MapError as e:
            self.message = "Maths layer off: %s" % e
            return None
        s = self.settings
        self.layer_legend = LM.legend(keymap)
        self.layer = LY.LayerCore(keymap, self.watcher_view, send=self.typer.send, toggle=s.layer_toggle,
                                  hold=s.layer_hold if hold_ok else "", suppressing=suppressing, tab_next=s.layer_tab_next,
                                  next_open=self.next_open_quick, submit=submit,
                                  on_change=on_change)
        return self.layer

    def layer_active(self):
        return bool(self.layer and self.layer.active)

    def legend_for(self, cell):
        """The physical key that types this on-screen key's sign while the layer is on, or ""."""
        k = cell.key
        if not self.layer_active():
            return ""
        if cell.action == G.NEXT:
            return self.layer.next_char or ""          # ] steps to the next box too
        if cell.action != G.TEXT or k is None:
            return ""
        out = k.alt_out if (self.second and k.alt_label and k.alt_out is not None) else k.out
        return self.layer_legend.get(out, "")         # only the sign this key types right now

    # --- mode -------------------------------------------------------------------
    def resolve_mode(self):
        s = self.settings
        if s.mode != "auto":
            return s.mode
        if self.front is None:
            return self.mode
        return "word" if is_word_app(self.front) else "plain"

    def refresh_mode(self):
        new = self.resolve_mode()
        if new != self.mode:
            with self.lock:
                self.mode = new
                self.typer.set_mode(new)
        return self.mode

    def set_front(self, app):
        """The app now in front (from the poller). Our own window never counts."""
        if app and (app.lower() in OWN_PROCESSES or app.lower().startswith(("python", "equatype"))):
            return self.mode
        self.front = app
        self.typer.front = app               # PowerPoint's equation shortcuts differ from Word's
        return self.refresh_mode()

    def mode_label(self):
        s = self.settings
        name = {"word": "Word", "plain": "Plain", "latex": "LaTeX"}[self.mode]
        return ("Auto: " if s.mode == "auto" else "") + name

    # --- pages / 2nd --------------------------------------------------------------
    def set_page(self, i):
        self.page = i
        if i != G.MATSIZE_PAGE:              # the picker is a detour: reopen on the matrix page
            self.settings.page = i
        else:
            self.settings.page = G.MATRIX_PAGE
        with self.lock:
            self.typer.set_page(G.page_name(i))

    def context(self):
        """What the formulas page and the picker draw themselves from."""
        s = self.settings
        return G.Context(formula_group=s.formula_group, mine=tuple(self.store.mine),
                         recent=tuple(self.store.recent), output_mode=MODE_NUMBER[self.mode],
                         undo_available=self.store.undo_available, mat_style=self.mat_style)

    def rows(self):
        return G.build(self.page, self.context())

    def toggle_second(self):
        self.second = not self.second
        return self.second

    def reset(self):
        with self.lock:
            self.typer.reset()

    # --- the next key lights up when it has somewhere to go --------------------------
    def next_state(self):
        """engine.NEXT_IDLE / NEXT_BOX / NEXT_OUT for the key's colour (Android's nextState)."""
        with self.lock:
            t = self.typer
            if t.scripting():                       # plain text: still raised or lowered
                return EN.NEXT_OUT
            after = t.eq.after
            if t.mode == "latex":
                return LX.next_state(after)
            return EN.next_state(after, t.mode == "plain")

    def next_open_quick(self):
        """For the layer's Tab, asked on the OS key hook: never wait long for the lock there (a
        slow hook makes Windows drop it). Busy = say no, and Tab stays a Tab."""
        if not self.lock.acquire(timeout=0.03):
            return False
        try:
            return self.next_state() != EN.NEXT_IDLE
        finally:
            self.lock.release()

    def next_suffix(self):
        """' ⁿ' / ' ₙ' on the next key while a power or subscript is being typed (plain text)."""
        with self.lock:
            t = self.typer
            if t.plain and t.script == 1:
                return " ⁿ"
            if t.plain and t.script == 2:
                return " ₙ"
        return ""

    # --- units strip ----------------------------------------------------------------
    def unit_suggestions(self):
        """Units to offer right now (a list), or None. Like Android: only on the 123 and physics
        pages, and on 123 only after "symbol = value"."""
        if not self.settings.units_strip:
            return None
        physics = G.PAGE_NAMES[self.page] == "m/s²" if self.page < len(G.PAGE_NAMES) else False
        if not (physics or self.page == 0):
            return None
        with self.lock:
            before = self.typer.eq.before[-40:]
        units = U.suggest(before, not physics)
        if units is None:
            self.units_dismissed = False       # the next value can show units again
        if self.units_dismissed:
            return None
        return units

    def dismiss_units(self):
        self.units_dismissed = True

    def press_unit(self, unit):
        with self.lock:
            self.typer.unit(unit)

    # --- pressing: returns "rebuild" when the keys on screen must be redrawn ---------------
    def press(self, cell):
        a = cell.action
        if a == G.SECOND:
            self.toggle_second()
            return None
        k = cell.key
        with self.lock:
            if a in (G.TEXT, G.UNIT):
                self.typer.press(k, second=self.second)
                self.second = False
                if self.page == G.MATSIZE_PAGE:         # a matrix typed: back to the matrix page
                    self.set_page(G.MATRIX_PAGE)
                    return "rebuild"
            elif a == G.NEXT:
                self.typer.next()
            elif a == G.BACK:
                self.typer.eq.backspace()
            elif a == G.SPACE:
                self._simple("SPACE")
            elif a == G.LEFT:
                self.typer.eq.left()
            elif a == G.RIGHT:
                self.typer.eq.right()
            elif a == G.ENTER:
                self._simple("ENTER")
            elif a == G.NEWEQ:
                if self.neweq_enabled():
                    self.typer.new_equation()
            elif a == G.BUILD:
                if self.neweq_enabled():
                    self.typer.new_equation(build=True)
            elif a == G.PAGE:
                i = G.page_index(k.page)
                if i is not None and i != self.page:
                    self.set_page(i)
                    return "rebuild"
            elif a == G.FGROUP:
                if self.settings.formula_group != k.page:
                    self.settings.formula_group = k.page
                    self.dirty = True
                    return "rebuild"
            elif a == G.MSTYLE:
                if self.mat_style != k.page:
                    self.mat_style = k.page
                    return "rebuild"
            elif a == G.FORMULA:
                self.typer.press(k)
                self.second = False
                self._store_changed()
                return "rebuild" if self.settings.formula_group == FM.RECENT else None
            elif a == G.FSAVE:
                if self.store.undo_available:
                    self.store.undo()
                    self.message = "Brought it back"
                else:
                    self.message = SAVE_MESSAGES[self.typer.save_formula()]
                self._store_changed()
                return "rebuild"
        return None

    def remove_saved(self, slot):
        """Long-press on a ★ formula: removed, with Undo on the Save key until something else."""
        with self.lock:
            if self.store.remove(slot):
                self.message = "Removed. Tap ↶ Undo to bring it back"
                self._store_changed()
                return "rebuild"
        return None

    def _store_changed(self):
        self.settings.mine, self.settings.recent = self.store.stored()
        self.dirty = True

    def take_dirty(self):
        d, self.dirty = self.dirty, False
        return d

    def take_message(self):
        m, self.message = self.message, ""
        return m

    def _simple(self, name):
        self.typer.press(L.Key("", kind=getattr(L, name)))

    def neweq_enabled(self):
        """+ Eq and build work in Word (equation box) and LaTeX ($ … $); plain text has none."""
        return self.mode in ("word", "latex")
