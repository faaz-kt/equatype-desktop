"""Plain-text output for apps without Word's equation editor. Port of TextMode.java.

Keys are defined in Word's linear format. plan() turns a key's Word text into ordinary
Unicode: powers and subscripts become ²/₂-style characters, fractions become a/b, matrices
become [[1,2],[3,4]]. Powers and subscripts work as a mode: after xⁿ everything typed is
raised until "next" (or space) ends it.
"""
import re
from .layout import MARK

NONE, SUP, SUB = 0, 1, 2
M = MARK
NARY = "∫∬∭∮∯∰∑∏∐⋃⋂⋁⋀"


class Step:
    def __init__(self, script, text):
        self.script, self.text = script, text

    def __repr__(self):
        return "Step(%d,%r)" % (self.script, self.text)


class Plan:
    def __init__(self):
        self.put = ""
        self.script = NONE
        self.steps = []


def _pairs(frm, to):
    return dict(zip(frm, to))


SUPS = {}
SUPS.update(_pairs("0123456789+−-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾"))
SUPS.update(_pairs("abcdefghijklmnoprstuvwxyz", "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ"))
SUPS.update(_pairs("ABDEGHIJKLMNOPRTUVW", "ᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂ"))
SUPS.update(_pairs("αβγδεθιφχ", "ᵅᵝᵞᵟᵋᶿᶥᵠᵡ"))
SUBS = {}
SUBS.update(_pairs("0123456789+−-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎"))
SUBS.update(_pairs("aehijklmnoprstuvx", "ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"))
SUBS.update(_pairs("βγρφχ", "ᵦᵧᵨᵩᵪ"))


def map_script(s, script):
    """Raise or lower every character that has a Unicode form; keep the rest."""
    if script == NONE:
        return s
    m = SUPS if script == SUP else SUBS
    return "".join(m.get(c, c) for c in s)


FIXED = {}


def _fixed(word, text):
    FIXED[word.replace("@M", M)] = text.replace("@M", M)


for _w, _t in [
    ("(@M)/()", "@M/"), ("(@M)∕()", "@M∕"), ("lim_(@M→)", "lim @M→ "),
    ("lim_(@M→∞)", "lim @M→∞ "), ("(ⅆ)/(ⅆx)", "d/dx"), ("(ⅆ^2)/(ⅆx^2)", "d²/dx²"),
    ("(ⅆ@M)/(ⅆ)", "d@M/d"), ("(ⅆ^2 @M)/(ⅆ)", "d²@M/d"), ("(∂@M)/(∂)", "∂@M/∂"),
    ("(∂^2 @M)/(∂)", "∂²@M/∂"), ("(∂@M/∂)_()", "(∂@M/∂)"), ("(@M¦)", "C(@M,)"),
    ("\"@M\"", "@M"), ("\"tr\"(@M)", "tr(@M)"), ("\"rank\"(@M)", "rank(@M)"),
    ("k_(B)", "k_B"), ("N_(A)", "N_A"),
    ("[■(@M&@&)]", "[[@M,],[,]]"), ("[■(@M&&@&&@&&)]", "[[@M,,],[,,],[,,]]"),
    ("(■(@M&@&))", "[[@M,],[,]]"), ("(■(@M&&@&&@&&))", "[[@M,,],[,,],[,,]]"),
    ("|■(@M&@&)|", "det[[@M,],[,]]"), ("|■(@M&&@&&@&&)|", "det[[@M,,],[,,],[,,]]"),
    ("[■(@M&⋯&@⋮&⋱&⋮@&⋯&)]", "[[@M,…,],[⋮,⋱,⋮],[,…,]]"),
    ("(■(@M&⋯&@⋮&⋱&⋮@&⋯&))", "[[@M,…,],[⋮,⋱,⋮],[,…,]]"),
    ("(■(@M@))", "(@M,)"), ("(■(@M@@))", "(@M,,)"), ("(@M, , )", "(@M,,)"),
    ("{■(@M&@&)┤", "{@M,;,}"),
]:
    _fixed(_w, _t)


def plan(word):
    """Turn a key's Word output into what plain-text mode types."""
    p = Plan()
    t = FIXED.get(word)
    if t is not None:
        p.put = t
        return p
    t = grid_text(word)
    if t is not None:
        p.put = t
        return p
    word = re.sub(r"\"([A-Za-z]+)\"", r"\1", word)
    if word == "√(" + M + "&)":
        p.script = SUP
        p.steps.append(Step(NONE, "√(" + M + ")"))
        return p
    t = word.replace("ⅆ", "d")
    t = raise_fixed_scripts(t)

    sup = t.find("^(" + M + ")")
    sub = t.find("_(" + M + ")")
    if sup < 0:
        at = sub
    elif sub < 0:
        at = sup
    else:
        at = min(sub, sup)
    if at < 0:
        p.put = t
        return p
    p.put = t[:at]
    p.script = SUB if at == sub else SUP
    rest = t[at + 4:]
    if rest.startswith("^()"):
        p.steps.append(Step(SUP, ""))
        rest = rest[3:]
    if rest.startswith("()"):
        p.steps.append(Step(NONE, "(" + M + ")"))
        rest = rest[2:]
    if rest:
        p.steps.append(Step(NONE, rest))
    if p.put and p.put[-1] in NARY:
        p.steps.append(Step(NONE, " "))
    return p


def grid_text(w):
    """A matrix of any size from the size picker, or None."""
    open_ = w[0] if w else ""
    g = 0 if open_ == "■" else 1
    if not w.startswith("■(", g) or (g == 1 and open_ not in "[(|") or not open_:
        return None
    a1 = w.find(")", g + 2)
    if a1 < 0:
        return None
    a = w[g + 2:a1]
    b = None
    end = a1 + 1
    if w.startswith("∣■(", end):
        b1 = w.find(")", end + 3)
        if b1 < 0:
            return None
        b = w[end + 3:b1]
        end = b1 + 1
    close = {"[": "]", "(": ")", "|": "|"}.get(open_, "")
    if w[end:] != close:
        return None
    if re.sub("[⁁&@⋯⋮⋱]", "", a) or (b is not None and re.sub("[&@⋯⋮⋱]", "", b)):
        return None
    ra = a.split("@")
    rb = None if b is None else b.split("@")
    if rb is not None and len(rb) != len(ra):
        return None
    if open_ == "(" and rb is None and "&" not in a:
        return "(" + ",".join(ra).replace("⋯", "…") + ")"
    t = "det[" if open_ == "|" else "["
    for r, row in enumerate(ra):
        if r:
            t += ","
        t += "[" + row.replace("&", ",")
        if rb is not None:
            t += "∣" + rb[r].replace("&", ",")
        t += "]"
    return (t + "]").replace("⋯", "…")


def raise_fixed_scripts(t):
    """^(2) → ², _(ij) → ᵢⱼ, ^(−1) → ⁻¹ for scripts the key already fills in."""
    b = []
    i = 0
    while i < len(t):
        c = t[i]
        if c in "^_" and i + 1 < len(t) and t[i + 1] == "(":
            close = t.find(")", i + 2)
            inner = None if close < 0 else t[i + 2:close]
            if inner and "(" not in inner and M not in inner:
                b.append(map_script(inner, SUP if c == "^" else SUB))
                i = close + 1
                continue
        if c == "^" and i + 1 < len(t) and t[i + 1].isdigit():
            b.append(map_script(t[i + 1], SUP))
            i += 2
            continue
        b.append(c)
        i += 1
    return "".join(b)


def word_app(pkg):
    return pkg in ("com.microsoft.office.word", "com.microsoft.office.powerpoint",
                   "com.microsoft.office.onenote", "com.microsoft.office.officehubrow")
