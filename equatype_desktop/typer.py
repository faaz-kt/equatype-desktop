"""Turns key presses into typing. One Typer per keyboard window.

Word mode types Word's linear format (the equation box builds it). Plain mode types Unicode
for everything else, with powers/subscripts as a mode (x xⁿ 2 → x²) like the Android app.
LaTeX mode types LaTeX (\\frac{}{}, \\int_{}^{}) for Overleaf, Notion, Obsidian and the like.
`send` is the output sink (see output.py): text(s), key(name, times), equation_start().
"""
import functools
import re
import threading

from . import chem as C
from . import latex as LX
from . import layout as L
from . import textmode as T
from .engine import Equation


def inside_power(s):
    """Is the cursor directly inside an unclosed power, like 3×10^(8 ? (port of Units.insidePower)"""
    depth = 0
    for i in range(len(s) - 1, -1, -1):
        c = s[i]
        if c == ")":
            depth += 1
        elif c == "(":
            if depth > 0:
                depth -= 1
            else:
                return i > 0 and s[i - 1] == "^"
    return False


def _locked(fn):
    """Typer is used from the window's thread and the keyboard watcher's thread."""
    @functools.wraps(fn)
    def run(self, *a, **kw):
        with self.lock:
            return fn(self, *a, **kw)
    return run


AUTOCORRECT_TRIGGERS = set(" +-=<>*/,.;:!)]}")
_BACKSLASH_NAME = re.compile(r"\\[A-Za-z]+$")


class Typer:
    MODES = ("word", "plain", "latex")

    def __init__(self, send, mode="word", store=None):
        self.lock = threading.RLock()
        self.send = send
        self.mode = mode
        self.eq = Equation(send, plain=(mode == "plain"), latex=(mode == "latex"))
        self.script = T.NONE
        self.pending = []
        # Physical keys retyped in plain script mode (2 -> ²) wait here until the key has been
        # released: only then is the key's own character surely in the document. Sending the
        # Backspace any earlier can overtake that key (seen on Windows: x then 2 became ²2).
        # The watcher turns this on (it sees releases); without it fixes are sent at once.
        self.defer_fixes = False
        self._fixes = []          # (raw char in the document, what it should be)
        self.page = None          # name of the page on screen (layout.PAGES), set by the window
        self.store = store        # formulas.FormulaStore, if the window keeps one
        self.front = None         # the app in front (its equation shortcuts), set by the controller

    # --- modes ---------------------------------------------------------------------
    @property
    def plain(self):
        return self.mode == "plain"

    @property
    def latex(self):
        return self.mode == "latex"

    @property
    def chem(self):
        return self.page == L.CHEMISTRY_NAME

    def set_mode(self, mode):
        self.mode = mode
        self.eq = Equation(self.send, plain=(mode == "plain"), latex=(mode == "latex"))
        self.script = T.NONE
        self.pending = []

    def set_page(self, name):
        self.page = name

    def reset(self):
        self.eq.reset()
        self.script = T.NONE
        self.pending = []
        self._fixes = []          # the cursor moved somewhere unknown: nothing left to fix

    def scripting(self):
        return self.plain and (self.script != T.NONE or bool(self.pending))

    def _end_script(self):
        self.script = T.NONE
        self.pending = []

    # --- keys ----------------------------------------------------------------------
    @_locked
    def press(self, key, second=False):
        k = key.kind
        if k == L.TEXT:
            if self.chem and C.is_chem_digit(key.out):
                self.chem_digit(key.out, second)
                return
            out = key.alt_out if (second and key.alt_out is not None) else key.out
            self.type_out(out)
        elif k == L.FORMULA:
            self.insert_formula(key)
        elif k == L.UNIT:
            self.unit(key.alt_out if (second and key.alt_out) else key.out)
        elif k == L.NEXT:
            self.next()
        elif k == L.BACKSPACE:
            self.eq.backspace()
        elif k == L.ENTER:
            if self.scripting():
                self._end_script()
            self.eq.enter()
        elif k == L.SPACE:
            if self.scripting():
                self._end_script()
            self.eq.insert(" ")
        elif k == L.LEFT:
            self.eq.left()
        elif k == L.RIGHT:
            self.eq.right()

    @_locked
    def type_out(self, out):
        if self.latex:
            self.type_latex(out)
            return
        if not self.plain:
            self.eq.insert(out)
            return
        template = L.MARK in out or "^(" in out or "_(" in out
        if self.script != T.NONE and not template:
            self.eq.insert(T.map_script(out.replace("ⅆ", "d"), self.script))
            return
        p = T.plan(out)
        if p.put:
            self.eq.insert(p.put)
        if p.script != T.NONE or p.steps:
            self.pending = list(p.steps)
            self.script = p.script

    def type_latex(self, out):
        """A key's Word-format output, typed as LaTeX. A lone accent wraps the letter before it."""
        if out is None:
            return
        if len(out) == 1 and LX.accent(out) is not None:
            cmd = LX.accent(out)
            b = self.eq.before[-1:]
            if len(b) == 1 and (b.isalpha() or b.isdigit()):
                self.eq.backspace()
                self.eq.insert(cmd + "{" + b + "}")
            else:
                self.eq.insert(cmd + "{" + L.MARK + "}")
            return
        self.eq.insert(LX.from_word(out, self.chem))

    def chem_digit(self, digit, other=False):
        """Chemistry page digit: a subscript after an element/bracket (H2 → H₂), else normal."""
        before = self.eq.before
        if self.latex:
            sub = LX.chem_subscript(before)
            if other:
                sub = not sub
            if not sub:
                self.eq.insert(digit)
            elif LX.subscript_digits_at_end(before) >= 0:
                self.eq.backspace()                     # the closing }
                self.eq.insert(digit + "}")
            else:
                self.eq.insert("_{" + digit + "}")
            return
        d = C.chem_digit(before[-1:], digit, other)
        if self.plain:
            self.type_out(d)
        else:
            self.eq.insert(d)

    def insert_formula(self, key):
        """A whole ready-made formula, in the format in use (Word, plain text or LaTeX)."""
        if self.store is not None:
            self.store.remember(key, {"word": 0, "plain": 1, "latex": 2}[self.mode])
        if self.latex:
            self.eq.insert_raw(key.latex_out if key.latex_out is not None else key.out)
        elif self.plain:
            if self.scripting():
                self._end_script()                       # a formula never goes inside a power
            self.eq.insert_raw(key.text_out if key.text_out is not None else key.out)
        else:
            self.eq.insert_raw(key.out)

    def save_formula(self, text=None):
        """★ Save: the text given, or else the equation being typed."""
        if self.store is None:
            return "empty"
        t = text if text is not None else self.eq.before + self.eq.after
        return self.store.save(t, {"word": 0, "plain": 1, "latex": 2}[self.mode])

    def next(self):
        if self.scripting():
            step = self.pending.pop(0) if self.pending else None
            self.script = T.NONE
            if step is not None:
                if step.script != T.NONE:
                    self.script = step.script
                elif step.text:
                    self.eq.insert(step.text)
            return
        self.eq.next()

    @_locked
    def unit(self, unit):
        if self.scripting():
            self._end_script()
        if self.latex:
            for _ in range(8):                      # 3\\times10^{8|} → the unit goes after it
                if not LX.inside_power(self.eq.before):
                    break
                if self.eq.after.startswith("}"):
                    self.eq.right()
                else:
                    self.eq.insert("}")
            self.eq.insert(LX.unit(unit))
            return
        if not self.plain:
            for _ in range(8):                      # 3×10^(8|) → the unit goes after the power
                if not inside_power(self.eq.before):
                    break
                if self.eq.after.startswith(")"):
                    self.eq.right()
                else:
                    self.eq.insert(")")
        b = self.eq.before[-1:]
        gap = bool(b) and not b.isspace() and b not in "([{"
        u = (" " if gap else "") + unit
        self.eq.insert(u if self.plain else '"' + u + '"')

    def new_equation(self, build=False):
        """Word: start a new equation box (Alt+= on Windows, Ctrl+= on Mac); build=True builds
        the one being typed (the Android long-press). LaTeX: inline $…$ or display $$…$$."""
        if self.latex:
            self.eq.insert("$$" + L.MARK + "$$" if build else "$" + L.MARK + "$")
            return
        if build:
            fn = getattr(self.send, "equation_build", None)
            if fn is not None:
                fn(self.front)
            self.reset()              # Word turned the text into built objects: steps no longer match
            return
        self.eq.reset()
        self.send.equation_start(self.front)

    # --- the physical keyboard (reported by the listener) --------------------------
    @_locked
    def saw_text(self, s):
        """A character typed on the physical keyboard. In plain mode, inside a power or
        subscript, it is replaced by its raised/lowered form (x^2 typed as x then 2 → x²)."""
        if self.mode == "word" and s in AUTOCORRECT_TRIGGERS and _BACKSLASH_NAME.search(self.eq.before):
            # Word's Math AutoCorrect turns \alpha + space into α (and eats the space): the
            # picture no longer matches the text, so forget it rather than step wrongly.
            self.reset()
            return
        if self.plain and s == " " and self.scripting():
            self._end_script()            # a space ends a power or subscript, as the on-screen Space does
        mapped = s
        if self.plain and self.script != T.NONE:
            mapped = T.map_script(s, self.script)
        if mapped != s or self._fixes:
            if not self.defer_fixes:
                self.send.key("backspace", 1)
                self.send.text(mapped)
            else:
                # Keys typed after one still waiting are in the document after it: they join
                # the queue so the Backspaces count them too.
                self._fixes.append((s, mapped))
            self.eq.saw_text(mapped)
            return
        self.eq.saw_text(s)

    def set_defer_fixes(self, on):
        self.defer_fixes = bool(on)
        if not on:
            self.flush_fixes()

    def flush_fixes(self):
        """Every key is up: the raw characters are in the document. Replace them."""
        fixes, self._fixes = self._fixes, []
        if any(raw != out for raw, out in fixes):
            self.send.key("backspace", len(fixes))
            self.send.text("".join(out for _, out in fixes))

    def has_fixes(self):
        return bool(self._fixes)

    def _abandon_fixes(self):
        """The cursor moves before the fixes could be sent: leave the raw characters, and make
        the picture say so."""
        fixes, self._fixes = self._fixes, []
        if fixes:
            n = len("".join(out for _, out in fixes))
            self.eq.before = self.eq.before[:len(self.eq.before) - n] + "".join(raw for raw, _ in fixes)

    @_locked
    def saw_backspace(self):
        if self._fixes:
            self._fixes.pop()     # the physical Backspace removed the last raw character
        self.eq.saw_backspace()

    @_locked
    def saw_left(self):
        self._abandon_fixes()
        self.eq.saw_left()

    @_locked
    def saw_right(self):
        self._abandon_fixes()
        self.eq.saw_right()

    @_locked
    def saw_enter(self):
        self.reset()


def _flush_first(fn):
    """A method that types: any fix still waiting goes out first, so the document matches."""
    @functools.wraps(fn)
    def run(self, *a, **kw):
        if self._fixes:
            self.flush_fixes()
        return fn(self, *a, **kw)
    return run


for _name in ("press", "type_out", "type_latex", "chem_digit", "insert_formula", "next", "unit",
              "new_equation"):
    setattr(Typer, _name, _flush_first(vars(Typer)[_name]))

# Every public method runs under the lock (the window and the key watcher are different threads).
for _name, _fn in list(vars(Typer).items()):
    if callable(_fn) and not _name.startswith("_") and not isinstance(_fn, (property, staticmethod, classmethod)):
        setattr(Typer, _name, _locked(_fn))
del _name, _fn
