"""Chemistry digits: a subscript right after an element, a bracket or another subscript
(H₂O, (OH)₂, C₁₂), normal anywhere else (2H₂O, CuSO₄·5H₂O). Port of chemDigit."""

_SUB = dict(zip("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def chem_subscript(before):
    """Does a digit typed after this text belong in a subscript?"""
    if not before:
        return False
    c = before[-1]
    return ("A" <= c <= "Z") or ("a" <= c <= "z") or c in ")]" or ("₀" <= c <= "₉")


def chem_digit(before, digit, other=False):
    """The digit to type: a subscript or a normal one. other (long-press or 2nd) flips it."""
    sub = chem_subscript(before)
    if other:
        sub = not sub
    return _SUB.get(digit, digit) if sub else digit


def is_chem_digit(key_out):
    return key_out is not None and len(key_out) == 1 and "0" <= key_out <= "9"
