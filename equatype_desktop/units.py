"""Physics units the strip suggests after a number. Port of Units.java (pure functions)."""
import re
import unicodedata

from . import _generated as G

COMMON = list(G.UNITS_COMMON)
BY_SYMBOL = {}
for _symbols, _units in G.UNITS_BY_SYMBOL:
    for _s in _symbols.split(" "):
        BY_SYMBOL[_s] = _units

SUBSCRIPTS = "₀₁₂₃₄₅₆₇₈₉ₐₑₒₓᵢⱼₙₘₖₗₚₛₜ"

# [0-9] and an explicit space set, because Java's \d and \s are ASCII-only and Python's are not
NUMBER_AT_END = re.compile(
    r"[−\-]?[0-9]+(?:[.,][0-9]+)?(?:[ \t\n\x0b\f\r]*[×x·*][ \t\n\x0b\f\r]*10"
    r"(?:\^\(?[−\-]?[0-9]+\)?|[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)?)? ?\Z")


def is_letter(c):
    return unicodedata.category(c).startswith("L")


def is_digit(c):
    return unicodedata.category(c) == "Nd"


def is_letter_or_digit(c):
    return is_letter(c) or is_digit(c)


def suggest(before, need_symbol=False):
    """Units to offer after `before` (the text before the cursor), or None. With need_symbol
    only "symbol = value" counts, so plain numbers in chats don't bring up units."""
    if not before:
        return None
    m = NUMBER_AT_END.search(before)
    if not m:
        return None
    prefix = before[:m.start()]
    if inside_script(before):
        return None
    if prefix:
        c = prefix[-1]
        if is_letter_or_digit(c) or c in "_^." or c in SUBSCRIPTS:
            return None
    symbol = symbol_before(prefix)
    mine = BY_SYMBOL.get(symbol) if symbol is not None else None
    if mine is None and need_symbol:
        return None
    out = []
    for u in (mine or []) + COMMON:
        if u not in out:
            out.append(u)
    return out


def inside_script(s):
    """Is the end of this text inside a power or subscript that isn't closed: x^(1+2, a_(n+1."""
    depth = 0
    for i in range(len(s) - 1, -1, -1):
        c = s[i]
        if c == ")":
            depth += 1
        elif c == "(":
            if depth > 0:
                depth -= 1
            elif i > 0 and s[i - 1] in "^_":
                return True
    return False


def symbol_before(prefix):
    """"v_0 = " → "v", "ΔE ≈ " → "E", "F_net=" → "F"; None if there's no "symbol =" before."""
    i = len(prefix) - 1
    while i >= 0 and prefix[i] == " ":
        i -= 1
    if i < 0 or prefix[i] not in "=≈~≃":
        return None
    i -= 1
    while i >= 0 and prefix[i] == " ":
        i -= 1
    end = i + 1
    while i >= 0:
        c = prefix[i]
        part = (is_letter_or_digit(c) or c in "_()" or c in SUBSCRIPTS
                or unicodedata.category(c) == "Mn")
        if not part:
            break
        i -= 1
    token = prefix[i + 1:end]
    par = token.find("(")
    if par > 0 and token[par - 1] != "_":
        return None
    if token.startswith("Δ") or token.startswith("δ"):
        token = token[1:]
    base = []
    for k, c in enumerate(token):
        if not is_letter(c):
            break
        base.append(c)
        if k + 1 < len(token) and is_letter(token[k + 1]):
            return None
    return "".join(base) if base else None


def inside_power(s):
    """Directly inside an unclosed power like 3×10^(8 : a unit belongs after it."""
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


def all_units():
    out = list(COMMON)
    for us in BY_SYMBOL.values():
        for u in us:
            if u not in out:
                out.append(u)
    return out
