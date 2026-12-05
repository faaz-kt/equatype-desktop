"""The brain: a model of the equation being typed, and the "next" key.

On Android EquaType can read the text around the cursor. A desktop keyboard can't, so it
keeps its own copy (`before` / `after` the cursor) of what was typed into the current
equation. Keys it sends and physical keys it sees both update that copy. The rules for
"next" are a direct port of MathKeyboardService.nextSteps.
"""
from . import latex as _latex
from .layout import MARK

SLOT_STARTS = "(→&@¦,/∣"
SLOT_PREFIX = "(∂ⅆ"
OPENERS = "([{⌊⌈⟨"
CLOSERS = ")]}⌋⌉⟩┤"
BARS = "|‖"
EMPTY_IF_NEXT = ")]}⌋⌉⟩┤|‖&@¦,∣"
NARY = "∫∬∭∮∯∰∑∏∐⋃⋂⋁⋀"


def _is_empty_box(after, k, end, text=False):
    while k < end and after[k] == " ":
        k += 1
    if k >= end:
        return True
    c = after[k]
    return c in EMPTY_IF_NEXT or (text and c == ";")


def _box_ahead(after, end, text=False):
    starts = SLOT_STARTS + ("[;" if text else "")
    prefix = SLOT_PREFIX + ("d" if text else "")
    for i in range(end):
        if after[i] in starts:
            t = i + 1
            while t < end and after[t] in prefix:
                t += 1
            if _is_empty_box(after, t, end, text):
                return t
    return -1


NEXT_IDLE, NEXT_BOX, NEXT_OUT = 0, 1, 2


def next_state(after, text=False):
    """Whether the next key should light up (port of MathKeyboardService.nextState):
    NEXT_BOX when an empty box is waiting ahead, NEXT_OUT when the cursor is inside a box that
    next would step out of, NEXT_IDLE otherwise."""
    end = after.find("\n")
    if end < 0:
        end = len(after)
    if end == 0:
        return NEXT_IDLE
    if text and after.startswith("→∞"):
        return NEXT_BOX
    if _box_ahead(after, end, text) >= 0:
        return NEXT_BOX
    depth = 0
    for j in range(end):
        c = after[j]
        if c in OPENERS:
            depth += 1
        elif c in CLOSERS or c in BARS:
            if depth == 0:
                return NEXT_OUT
            if c in CLOSERS:
                depth -= 1
    return NEXT_IDLE


def _closes_grid(s):
    depth = 0
    for i in range(len(s) - 1, -1, -1):
        c = s[i]
        if c in CLOSERS:
            depth += 1
        elif c in OPENERS:
            if depth == 0:
                return c == "(" and i > 0 and s[i - 1] in "■█"
            depth -= 1
    return False


def next_steps(before, after, text=False):
    """How many characters to move right: to the next empty box, else out of this one."""
    n = len(after)
    if n == 0:
        return 0
    end = after.find("\n")
    if end < 0:
        end = n
    if text and after.startswith("→∞"):
        return 3 if after.startswith("→∞ ") else 2
    box = _box_ahead(after, end, text)
    if box >= 0:
        return box
    depth = 0
    for j in range(end):
        c = after[j]
        if c in OPENERS:
            depth += 1
        elif c in CLOSERS or c in BARS:
            if depth == 0:
                t = j + 1
                if c == ")" and _closes_grid(before + after[:j]) and t < end and (
                        after[t] in CLOSERS or after[t] in BARS):
                    t += 1
                if text and c == "]" and t < end and after[t] == "]":
                    t += 1
                return t
            if c in CLOSERS:
                depth -= 1
    return 0 if end == 0 else 1


def _open_of(s, end):
    if end < 0 or end >= len(s) or s[end] != ")":
        return -1
    depth = 0
    for i in range(end, -1, -1):
        c = s[i]
        if c == ")":
            depth += 1
        elif c == "(":
            depth -= 1
            if depth == 0:
                return i
    return -1


def needs_build_space(before, after):
    """True right after the last limit of an integral/sum/lim that Word hasn't built yet."""
    if after.startswith(" "):
        return False
    i = _open_of(before, len(before) - 1)
    if i < 2:
        return False
    op, base = before[i - 1], i - 2
    if op == "_":
        if after.startswith("^"):
            return False
        return before[base] in NARY or (base >= 2 and before.startswith("lim", base - 2))
    if op == "^":
        if before[base] in NARY:
            return True
        j = _open_of(before, base)
        return j >= 2 and before[j - 1] == "_" and before[j - 2] in NARY
    return False


class Equation:
    """The text of the equation being typed, split at the cursor. `send` is the output
    sink: send.text(str), send.key(name, times) (names: left, right, enter, backspace)."""

    def __init__(self, send, plain=False, latex=False):
        self.send = send
        self.plain = plain          # plain-text mode: Unicode, no Word build spaces
        self.latex = latex          # LaTeX mode: next follows LaTeX boxes, no Word build spaces
        self.before = ""
        self.after = ""
        self.resets = 0             # how many times the model was started afresh (for tests)

    def reset(self):
        self.before = self.after = ""
        self.resets += 1

    # --- what the keyboard types -------------------------------------------------
    def insert(self, out):
        """Type a key's text. The MARK says where the cursor ends up."""
        if MARK in out:
            head, tail = out.split(MARK, 1)
        else:
            head, tail = out, ""
        if (not self.plain and not self.latex and self.before
                and needs_build_space(self.before, self.after) and head[:1] not in "^_ "):
            head = " " + head                      # leaving a limit by typing builds it
        self.send.text(head + tail)
        self.before += head
        self.after = tail + self.after
        if tail:
            self.send.key("left", len(tail))

    def insert_raw(self, text):
        """Type text exactly as it is (a whole formula): no cursor mark, no Word build space."""
        if not text:
            return
        self.send.text(text)
        self.before += text

    def next(self):
        steps = (_latex.next_steps(self.after) if self.latex
                 else next_steps(self.before, self.after, self.plain))
        if steps <= 0:
            # Nothing known ahead: the equation is finished. Right arrow steps out of Word's
            # equation box; the cursor is now somewhere the model can't see, so start afresh.
            self.send.key("right", 1)
            self.reset()
            return
        m = min(steps, len(self.after))
        moved = self.after[:m]
        self.send.key("right", m)
        self.before += moved
        self.after = self.after[m:]
        if not self.plain and not self.latex and needs_build_space(self.before, self.after):
            self.send.text(" ")                    # Word builds limits when a space follows
            self.before += " "

    def backspace(self):
        self.send.key("backspace", 1)
        self.before = self.before[:-1]

    def left(self):
        self.send.key("left", 1)
        self.saw_left()

    def right(self):
        self.send.key("right", 1)
        self.saw_right()

    def enter(self):
        self.send.key("enter", 1)
        self.reset()

    # --- what the physical keyboard did (seen by the listener) ---------------------
    def saw_text(self, s):
        self.before += s

    def saw_backspace(self):
        self.before = self.before[:-1]

    def saw_left(self):
        if self.before:
            self.after = self.before[-1] + self.after
            self.before = self.before[:-1]
        else:
            self.reset()            # the cursor left the part of the text we know about

    def saw_right(self):
        if self.after:
            self.before += self.after[0]
            self.after = self.after[1:]
        else:
            self.reset()
