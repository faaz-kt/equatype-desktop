"""LaTeX output (Maths output → LaTeX). Port of Latex.java.

Keys keep their Word-format outputs (layout.py); from_word() turns one of them into LaTeX,
keeping the cursor mark ⁁: (⁁)/() → \\frac{⁁}{}, ∫_(⁁)^() → \\int_{⁁}^{}. It also finds the
next empty box for the next key.
"""
import re
import unicodedata

from . import _generated as G
from .layout import MARK

NEXT_IDLE, NEXT_BOX, NEXT_OUT = 0, 1, 2

SYM = {}
for _chars, _cmds in G.LATEX_SYM:
    for _c, _m in zip(_chars, _cmds):
        SYM[_c] = _m

SUPS, SUP_PLAIN = G.LATEX_SUPS, G.LATEX_SUP_PLAIN
SUBS, SUB_PLAIN = G.LATEX_SUBS, G.LATEX_SUB_PLAIN
FUNCS = list(G.LATEX_FUNCS)


def _letter(c):
    return unicodedata.category(c).startswith("L")


def _ascii_letter(c):
    return _letter(c) and ord(c) < 128


def _digit(c):
    return unicodedata.category(c) == "Nd"


def accent(c):
    """Combining accents typed after a letter: x⃗ → \\vec{x}."""
    return {"\u20d7": "\\vec", "\u0302": "\\hat", "\u0305": "\\overline", "\u0307": "\\dot"}.get(c)


def from_word(s, chem=False):
    """One key's Word-format output → LaTeX (chem: element symbols upright)."""
    if s is None:
        return None
    if s == "(∂" + MARK + "/∂)_()":
        return "\\left(\\frac{\\partial " + MARK + "}{\\partial }\\right)_{}"
    b = []
    _conv(s, 0, len(s), b, chem)
    return _tidy("".join(b))


def _tidy(t):
    b = []
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        b.append(c)
        if c == "\\" and i + 1 < n and _letter(t[i + 1]):
            j = i + 1
            while j < n and _letter(t[j]) and ord(t[j]) < 128:
                j += 1
            b.append(t[i + 1:j])
            if j >= n or _letter(t[j]) or t[j] == MARK:
                b.append(" ")
            i = j - 1
        elif c == "\\" and i + 1 < n:
            i += 1
            b.append(t[i])
        i += 1
    return "".join(b)


def match(s, open_, end):
    o = s[open_]
    c = {"(": ")", "[": "]", "{": "}"}.get(o, "\0")
    depth = 0
    for i in range(open_, end):
        ch = s[i]
        if ch == o:
            depth += 1
        elif ch == c:
            depth -= 1
            if depth == 0:
                return i
    return -1


def _top_level(s, frm, to, ch):
    depth = 0
    for i in range(frm, to):
        c = s[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ch and depth == 0:
            return i
    return -1


def _conv(s, frm, to, b, chem):
    i = frm
    while i < to:
        c = s[i]
        # ---- matrices: [■( ]  (■( )  |■( |  {■( ┤  ■( )
        if c == "■" or (c in "[(|{" and i + 1 < to and s[i + 1] == "■"):
            m = i if c == "■" else i + 1
            close = match(s, m + 1, to) if (m + 1 < to and s[m + 1] == "(") else -1
            aug = -1
            if (close > 0 and c in "[(" and close + 3 < to and s[close + 1] == "\u2223"
                    and s.startswith("■(", close + 2)):
                aug = match(s, close + 3, to)
            if aug > 0 and aug + 1 < to and s[aug + 1] == ("]" if c == "[" else ")"):
                _augmented(s, m + 2, close, close + 4, aug, c, b, chem)
                i = aug + 2
                continue
            if close > 0:
                env = {"[": "bmatrix", "(": "pmatrix", "|": "vmatrix", "{": "cases"}.get(c, "matrix")
                b.append("\\begin{" + env + "}")
                _cells(s, m + 2, close, b, chem)
                b.append("\\end{" + env + "}")
                i = close + 1
                if c != "■" and i < to and s[i] in "])|┤":
                    i += 1
                continue
        # ---- (A)/(B) → \frac{A}{B};  (A)∕(B) → {A}/{B};  (A¦B) → \binom{A}{B}
        if c == "(":
            close = match(s, i, to)
            if close > 0:
                bar = _top_level(s, i + 1, close, "¦")
                if bar >= 0:
                    b.append("\\binom{")
                    _conv(s, i + 1, bar, b, chem)
                    b.append("}{")
                    _conv(s, bar + 1, close, b, chem)
                    b.append("}")
                    i = close + 1
                    continue
                if close + 2 < to and s[close + 1] in "/∕" and s[close + 2] == "(":
                    close2 = match(s, close + 2, to)
                    if close2 > 0:
                        frac = s[close + 1] == "/"
                        b.append("\\frac{" if frac else "{")
                        _conv(s, i + 1, close, b, chem)
                        b.append("}{" if frac else "}/{")
                        _conv(s, close + 3, close2, b, chem)
                        b.append("}")
                        i = close2 + 1
                        continue
        # ---- ^(A) _(A) → ^{A} _{A};  ^2 → ^{2}
        if c in "^_" and i + 1 < to:
            b.append(c + "{")
            if s[i + 1] == "(":
                close = match(s, i + 1, to)
                if close > 0:
                    _conv(s, i + 2, close, b, chem)
                    b.append("}")
                    i = close + 1
                    continue
            _conv(s, i + 1, i + 2, b, chem)
            b.append("}")
            i += 2
            continue
        # ---- √(A&B) → \sqrt[A]{B}, √(A) → \sqrt{A}, ∛(A) → \sqrt[3]{A}
        if c in "√∛" and i + 1 < to and s[i + 1] == "(":
            close = match(s, i + 1, to)
            if close > 0:
                amp = _top_level(s, i + 2, close, "&") if c == "√" else -1
                if amp >= 0:
                    b.append("\\sqrt[")
                    _conv(s, i + 2, amp, b, chem)
                    b.append("]{")
                    _conv(s, amp + 1, close, b, chem)
                else:
                    b.append("\\sqrt{" if c == "√" else "\\sqrt[3]{")
                    _conv(s, i + 2, close, b, chem)
                b.append("}")
                i = close + 1
                continue
        # ---- "text": "tr"( → \operatorname{tr}(, otherwise \text{…}
        if c == '"':
            q = s.find('"', i + 1)
            if q > 0 and q < to:
                inner = s[i + 1:q]
                op = (q + 1 < to and s[q + 1] in "({"
                      and re.fullmatch(r"[A-Za-z]+", inner) is not None)
                b.append("\\operatorname{" if op else "\\text{")
                b.append(inner)
                b.append("}")
                i = q + 1
                continue
        # ---- {A} set braces, {A∣B}
        if c == "{":
            close = match(s, i, to)
            if close > 0:
                b.append("\\{")
                _conv(s, i + 1, close, b, chem)
                b.append("\\}")
                i = close + 1
                continue
        # ---- function names: sin, cos, log, lim…
        if _ascii_letter(c) and (i == frm or not _letter(s[i - 1])):
            fn = None
            for f in FUNCS:
                if s.startswith(f, i) and (i + len(f) >= to or not _letter(s[i + len(f)])):
                    fn = f
                    break
            if fn is not None and not chem:
                b.append("\\" + fn)
                i += len(fn)
                continue
        # ---- chemistry: runs of Latin letters are upright (element symbols)
        if chem and _ascii_letter(c):
            j = i
            while j < to and _ascii_letter(s[j]):
                j += 1
            b.append("\\mathrm{" + s[i:j] + "}")
            i = j
            continue
        # ---- Unicode superscripts / subscripts: ²⁺ → ^{2+}, ₁₂ → _{12}
        if c in SUPS or c in SUBS:
            sup = c in SUPS
            from1, to1 = (SUPS, SUP_PLAIN) if sup else (SUBS, SUB_PLAIN)
            b.append("^{" if sup else "_{")
            while i < to and s[i] in from1:
                b.append(to1[from1.index(s[i])])
                i += 1
            b.append("}")
            continue
        # ---- a letter with a combining accent after it: k̂ → \hat{k}
        if i + 1 < to and accent(s[i + 1]) is not None:
            b.append(accent(s[i + 1]) + "{")
            _conv(s, i, i + 1, b, chem)
            b.append("}")
            i += 2
            continue
        # ---- " ⅆx" (a differential) → \,dx
        if c == " " and i + 1 < to and s[i + 1] == "ⅆ":
            b.append("\\,")
            i += 1
            continue
        if c == "┤":
            i += 1
            continue
        b.append(SYM.get(c, c))
        i += 1


def _grid_cells(s, frm, to):
    rows, row = [], []
    start, depth = frm, 0
    for i in range(frm, to + 1):
        c = s[i] if i < to else "\0"
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if i == to or (depth == 0 and c in "&@"):
            row.append((start, i))
            if i == to or c == "@":
                rows.append(row)
                row = []
            start = i + 1
    return rows


def _augmented(s, a0, a1, b0, b1, open_, b, chem):
    A, B = _grid_cells(s, a0, a1), _grid_cells(s, b0, b1)
    ca = max([len(r) for r in A] + [0])
    cb = max([len(r) for r in B] + [0])
    b.append("\\left[" if open_ == "[" else "\\left(")
    b.append("\\begin{array}{" + "c" * ca + "|" + "c" * cb + "}")
    for r in range(max(len(A), len(B))):
        if r > 0:
            b.append("\\\\")
        cells = []
        if r < len(A):
            cells.extend(A[r])
        while len(cells) < ca:
            cells.append(None)
        if r < len(B):
            cells.extend(B[r])
        for k, cell in enumerate(cells):
            if k > 0:
                b.append("&")
            if cell is not None:
                _conv(s, cell[0], cell[1], b, chem)
    b.append("\\end{array}")
    b.append("\\right]" if open_ == "[" else "\\right)")


def _cells(s, frm, to, b, chem):
    start, depth = frm, 0
    for i in range(frm, to + 1):
        c = s[i] if i < to else "\0"
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if i == to or (depth == 0 and c in "&@"):
            _conv(s, start, i, b, chem)
            if i < to:
                b.append("&" if c == "&" else "\\\\")
            start = i + 1


# ------------------------------------------------------------------ units

def unit(u):
    """A physics unit in LaTeX, upright, with a thin space before it: \\,\\mathrm{m/s^{2}}."""
    b = ["\\,"]
    rm = []

    def flush():
        if rm:
            b.append("\\mathrm{" + "".join(rm) + "}")
            rm.clear()

    i = 0
    while i < len(u):
        c = u[i]
        if c == "°":
            flush()
            b.append("^{\\circ}")
        elif c in "μΩ":
            flush()
            b.append("\\mu " if c == "μ" else "\\Omega ")
        elif c in SUPS:
            flush()
            b.append("^{")
            while i < len(u) and u[i] in SUPS:
                b.append(SUP_PLAIN[SUPS.index(u[i])])
                i += 1
            i -= 1
            b.append("}")
        elif c == "·":
            flush()
            b.append("\\cdot ")
        else:
            rm.append(c)
        i += 1
    flush()
    return "".join(b).replace(" }", "}").strip()


# ------------------------------------------------------------------ chemistry digits

def chem_subscript(before):
    """Chemistry in LaTeX: does a digit typed after this text go in a subscript?"""
    if not before:
        return False
    c = before[-1]
    if c in ")]":
        return True
    if c != "}":
        return False
    return (subscript_digits_at_end(before) >= 0
            or re.search(r"\\mathrm\{[A-Za-z]+\}\Z", before) is not None)


def subscript_digits_at_end(before):
    """If the text ends with _{digits}, where those digits start; otherwise -1."""
    n = len(before)
    if n < 4 or before[n - 1] != "}":
        return -1
    j = n - 2
    while j >= 0 and _digit(before[j]):
        j -= 1
    if j == n - 2 or j < 1 or before[j] != "{" or before[j - 1] != "_":
        return -1
    return j + 1


# ------------------------------------------------------------------ next

def _empty_at(a, k, end):
    while k < end and a[k] == " ":
        k += 1
    if k >= end:
        return True
    c = a[k]
    if c in "}]&|":
        return True
    return any(a.startswith(p, k) for p in ("\\\\", "\\end", "\\}", "\\right", "\\rangle",
                                           "\\rfloor", "\\rceil", "\\|"))


def box_ahead(a, end):
    """Characters to move to reach the next empty box ahead, or -1."""
    i = 0
    while i < end:
        c = a[i]
        t = -1
        if c == "\\":
            if a.startswith("\\\\", i):
                t = i + 2
            elif a.startswith("\\to", i) or a.startswith("\\mid", i):
                t = i + (3 if a.startswith("\\to", i) else 4)
            else:
                j = i + 1
                if j < end and _letter(a[j]):
                    while j < end and _letter(a[j]):
                        j += 1
                    if a.startswith("\\begin{", i) or a.startswith("\\end{", i):
                        cl = a.find("}", j)
                        if cl >= 0:
                            j = cl + 1
                else:
                    j += 1
                i = j      # Java sets i = j - 1 then the loop adds one
                continue
            if t >= 0 and t <= end and _empty_at(a, t, end):
                return t
            i = max(i, t - 1) + 1
            continue
        if c in "{&[":
            t = i + 1
        if t >= 0 and _empty_at(a, t, end):
            return t
        i += 1
    return -1


def step_out(a, end):
    """Characters to move to step out of the box the cursor is in, or -1."""
    depth = 0
    i = 0
    closers = ["\\right", "\\rangle", "\\rfloor", "\\rceil", "\\}", "\\|"]
    openers = ["\\left", "\\langle", "\\lfloor", "\\lceil", "\\{"]
    while i < end:
        c = a[i]
        if c == "\\":
            if a.startswith("\\end{", i):
                cl = a.find("}", i)
                if cl < 0:
                    return -1
                if depth == 0:
                    if a.startswith("\\right", cl + 1) and cl + 7 < end:
                        return cl + 8
                    return cl + 1
                depth -= 1
                i = cl + 1
                continue
            if a.startswith("\\begin{", i):
                cl = a.find("}", i)
                depth += 1
                i = (end if cl < 0 else cl) + 1
                continue
            done = False
            for cl in closers:
                if a.startswith(cl, i):
                    ln = len(cl) + (1 if (cl == "\\right" and i + 6 < end) else 0)
                    if depth == 0:
                        return i + ln
                    depth -= 1
                    i += ln
                    done = True
                    break
            if done:
                continue
            for op in openers:
                if a.startswith(op, i):
                    depth += 1
                    i += len(op)
                    done = True
                    break
            if done:
                continue
            j = i + 1
            if j < end and _letter(a[j]):
                while j < end and _letter(a[j]):
                    j += 1
                i = j
            else:
                i = j + 1       # \, \\ and the like (Java: i = j, then the loop's i++)
            continue
        if c in "{([":
            depth += 1
        elif c in "})]":
            if depth == 0:
                return i + 1
            depth -= 1
        elif c == "|" and depth == 0:
            return i + 1
        i += 1
    return -1


def next_steps(after):
    """next in LaTeX: the next empty box, else out of this one, else one step right."""
    end = after.find("\n")
    if end < 0:
        end = len(after)
    if end == 0:
        return 0
    box = box_ahead(after, end)
    if box >= 0:
        return box
    out = step_out(after, end)
    if out >= 0:
        return out
    return 1


def next_state(after):
    end = after.find("\n")
    if end < 0:
        end = len(after)
    if end == 0:
        return NEXT_IDLE
    if box_ahead(after, end) >= 0:
        return NEXT_BOX
    if step_out(after, end) >= 0:
        return NEXT_OUT
    return NEXT_IDLE


def inside_power(before):
    """Is the cursor inside an unfinished ^{…} (a unit belongs after it)?"""
    depth = 0
    for i in range(len(before) - 1, -1, -1):
        c = before[i]
        if c == "}" and (i == 0 or before[i - 1] != "\\"):
            depth += 1
        elif c == "{" and (i == 0 or before[i - 1] != "\\"):
            if depth > 0:
                depth -= 1
            else:
                return i > 0 and before[i - 1] == "^"
    return False
