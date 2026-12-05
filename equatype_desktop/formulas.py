"""Ready-made formulas and the ★ My formulas / Recent lists. Port of Formulas.java.

The formula text itself is copied from the Android source (see _generated.py). Each formula is
kept three times: Word's equation format, plain text, and LaTeX.
"""
from collections import namedtuple

from . import _generated as G

F = namedtuple("F", "label word text latex name")
GROUPS = list(G.FORMULA_GROUPS)
SHORT = list(G.FORMULA_SHORT)
ALL = [[F(*rec) for rec in group] for group in G.FORMULAS]

MINE, RECENT = 6, 7
CHIP_ORDER = [MINE, RECENT, 0, 1, 5, 2, 3, 4]
MINE_MAX, RECENT_MAX = 7, 8

RS, FS = "\u001e", "\u001f"
WORD, PLAIN, LATEX = 0, 1, 2


class Saved:
    """One entry of ★ or Recent: an own formula (its text, in the format it was typed in) or a
    ready-made one (group and index, so it types in whatever format is in use when tapped)."""

    def __init__(self, mode, text, group, index):
        self.mode, self.text, self.group, self.index = mode, text, group, index

    @staticmethod
    def own(mode, text):
        return Saved(mode, text, -1, -1)

    @staticmethod
    def ready_made(group, index):
        return Saved(-1, None, group, index)

    def is_own(self):
        return self.text is not None

    def formula(self):
        if 0 <= self.group < len(ALL) and 0 <= self.index < len(ALL[self.group]):
            return ALL[self.group][self.index]
        return None

    def same(self, o):
        if self.is_own():
            return o.is_own() and self.text == o.text
        return (not o.is_own()) and self.group == o.group and self.index == o.index

    def encode(self):
        if self.is_own():
            return "m%s%d%s%s" % (FS, self.mode, FS, self.text)
        return "r%s%d%s%d" % (FS, self.group, FS, self.index)

    @staticmethod
    def decode(e):
        p = e.split(FS, 2)
        try:
            if len(p) == 3 and p[0] == "m":
                return Saved.own(_parse_int(p[1]), p[2])
            if len(p) == 3 and p[0] == "r":
                s = Saved.ready_made(_parse_int(p[1]), _parse_int(p[2]))
                return s if s.formula() is not None else None
        except ValueError:
            pass            # a damaged entry is skipped
        return None


def _parse_int(s):
    """Like Java's Integer.parseInt: optional sign then ASCII digits, nothing else."""
    if not s or not (s[0] in "+-" and s[1:].isascii() and s[1:].isdigit()
                     or s.isascii() and s.isdigit()):
        raise ValueError(s)
    return int(s)


def load(stored):
    out = []
    if not stored:
        return out
    parts = stored.split(RS)
    while parts and parts[-1] == "":        # Java's split drops trailing empty strings
        parts.pop()
    for e in parts:
        s = Saved.decode(e)
        if s is not None:
            out.append(s)
    return out


def store(items):
    return RS.join(s.encode() for s in items)


def push_front(items, s, max_n):
    """Puts s first, without duplicates, keeping at most max_n."""
    items[:] = [x for x in items if not x.same(s)]
    items.insert(0, s)
    del items[max_n:]


class FormulaStore:
    """★ My formulas and Recent, with the Undo for a removed one. The caller keeps the two
    strings from stored() (a settings file) and passes them back in next time."""

    def __init__(self, mine="", recent=""):
        self.mine = load(mine)
        self.recent = load(recent)
        self.removed = None
        self.removed_slot = 0
        self.undo_available = False

    def stored(self):
        return store(self.mine), store(self.recent)

    def remember(self, key, mode):
        """A formula key was used: put it first in Recent."""
        s = Saved.ready_made(key.fgroup, key.findex) if key.fgroup >= 0 else Saved.own(mode, key.out)
        push_front(self.recent, s, RECENT_MAX)

    def save(self, text, mode):
        """★ Save. Returns 'saved', 'already', 'full' or 'empty'."""
        t = (text or "").strip()
        if not t:
            return "empty"
        t = t[:400]
        s = Saved.own(mode, t)
        already = any(m.same(s) for m in self.mine)
        if not already and len(self.mine) >= MINE_MAX:
            return "full"
        push_front(self.mine, s, MINE_MAX)
        self.undo_available = False
        return "already" if already else "saved"

    def remove(self, slot):
        if slot < 0 or slot >= len(self.mine):
            return False
        self.removed = self.mine.pop(slot)
        self.removed_slot = slot
        self.undo_available = True
        return True

    def undo(self):
        self.undo_available = False
        if self.removed is not None:
            self.mine.insert(min(self.removed_slot, len(self.mine)), self.removed)
            del self.mine[MINE_MAX:]
            self.removed = None
