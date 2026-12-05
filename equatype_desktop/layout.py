"""Key pages, ported from EquaType's Pages.java.

Keys type Word's linear format (UnicodeMath). MARK (⁁) shows where the cursor lands.
Letters are left to the physical keyboard, so only the maths pages are here.
"""
from dataclasses import dataclass
from typing import Optional

MARK = "⁁"
MAT, CASES_END, BINOM, DD, MID = "■", "┤", "¦", "ⅆ", "∣"
FN = ARG = ""
# Page numbers as the Android app uses them (targets of PAGE keys). The tabs in PAGES are a subset.
ABC_ID, CALC_ID, FUNC_ID, CALCULUS_ID, MATRIX_ID, GREEK_ID, LOGIC_ID = range(7)
PHYSICS_ID, CHEMISTRY_ID, FORMULAS_ID, SYMBOLS_ID, SYMBOLS2_ID, MATSIZE_ID = range(7, 13)
MATSIZE_PAGE = MATSIZE_ID
CHEMISTRY_NAME = "H₂O"      # the tab name of the chemistry page in PAGES

TEXT, NEXT, SECOND, BACKSPACE, ENTER, SPACE, LEFT, RIGHT, UNIT = range(9)
# page switch, ready-made formula, formula group chip, matrix bracket chip, save/undo, help line
PAGE, FORMULA, FGROUP, MSTYLE, FSAVE, INFO = range(9, 15)


@dataclass
class Key:
    label: str
    out: Optional[str] = None
    alt_label: Optional[str] = None
    alt_out: Optional[str] = None
    kind: int = TEXT
    desc: str = ""
    weight: float = 1.0
    page: int = -1                    # PAGE: which page; FGROUP: which group; MSTYLE: which brackets
    text_out: Optional[str] = None    # FORMULA: plain-text version
    latex_out: Optional[str] = None   # FORMULA: LaTeX version
    fgroup: int = -1                  # FORMULA: which ready-made formula (group, index)
    findex: int = -1
    slot: int = -1                    # FORMULA: position in ★ My formulas (long-press removes it)

    def alt(self, label, out=None):
        self.alt_label, self.alt_out = label, (label if out is None else out)
        return self

    def d(self, text):
        self.desc = text
        return self


def t(label, out=None):
    return Key(label, label if out is None else out)


def grid(rows, cols):
    s = MAT + "(" + MARK
    for r in range(rows):
        if r:
            s += "@"
        s += "&" * (cols - 1)
    return s + ")"


def calc():
    return [
        [t("x").alt("n"), t("(").alt("["), t(")").alt("]"), t("7"), t("8"), t("9"), t("÷").alt("%")],
        [t("y").alt("z"), t("xⁿ", "^(⁁)").alt("x⁻¹", "^(−1)").d("power"),
         t("x²", "^(2)").alt("x³", "^(3)").d("squared"), t("4"), t("5"), t("6"), t("×").alt("·")],
        [t("√", "√(⁁)").alt("∛", "∛(⁁)").d("square root"),
         t("a/b", "(⁁)/()").alt("ⁿ√", "√(⁁&)").d("fraction"),
         t("xₙ", "_(⁁)").alt("n!", "!").d("subscript"), t("1"), t("2"), t("3"), t("−").alt("∓")],
        [t("π").alt("∞"), t("e").alt("i"), t("=").alt("≠"), t("0"), t(".").alt(","), t(",").alt(";"),
         t("+").alt("±")],
    ]


def functions():
    f = lambda n, alt: t(n, n + FN + "(⁁)")
    return [
        [t("sin", "sin(⁁)").alt("sin⁻¹", "sin^(−1)(⁁)"), t("cos", "cos(⁁)").alt("cos⁻¹", "cos^(−1)(⁁)"),
         t("tan", "tan(⁁)").alt("tan⁻¹", "tan^(−1)(⁁)"), t("ln", "ln(⁁)").alt("eˣ", "e^(⁁)"),
         t("log", "log(⁁)").alt("logₙ", "log_(⁁)()"), t("|x|", "|⁁|").alt("‖x‖", "‖⁁‖").d("absolute value"),
         t("x").alt("t")],
        [t("sec", "sec(⁁)").alt("sinh", "sinh(⁁)"), t("csc", "csc(⁁)").alt("cosh", "cosh(⁁)"),
         t("cot", "cot(⁁)").alt("tanh", "tanh(⁁)"), t("f(x)", "f(⁁)").alt("g(x)", "g(⁁)"),
         t("nCr", "(⁁" + BINOM + ")").alt("n!", "!").d("n choose r"),
         t("⌊x⌋", "⌊⁁⌋").alt("⌈x⌉", "⌈⁁⌉"), t("y").alt("z")],
        [t("√", "√(⁁)").alt("∛", "∛(⁁)"), t("ⁿ√", "√(⁁&)").d("n-th root"),
         t("a/b", "(⁁)/()").alt("a∕b", "(⁁)∕()"), t("xⁿ", "^(⁁)").alt("x⁻¹", "^(−1)"),
         t("xₙ", "_(⁁)").alt("xₙⁿ", "_(⁁)^()"), t("eˣ", "e^(⁁)").alt("exp", "exp(⁁)"),
         t("n").alt("k")],
        [t("[2×2]", "[" + MAT + "(⁁&@&)]").alt("[3×3]", "[" + MAT + "(⁁&&@&&@&&)]").d("matrix"),
         t("(col)", "(" + MAT + "(⁁@@))").alt("(row)", "(⁁, , )").d("column vector"),
         t("{cases", "{" + MAT + "(⁁&@&)" + CASES_END).d("cases, piecewise"),
         t("a⃗", "⃗").alt("a\u0302", "\u0302").d("vector arrow over previous letter"),
         t("a̅", "̅").alt("a\u0307", "\u0307").d("bar over previous letter"),
         t("°").alt("′"), t("=").alt("≠")],
    ]


def calculus():
    return [
        [t("∫ₐᵇ", "∫_(⁁)^()").alt("∫").d("definite integral"), t("∬", "∬_(⁁)").alt("∭", "∭_(⁁)"),
         t("∮", "∮_(⁁)").alt("∯", "∯_(⁁)"), t("dx", " ⅆx").alt("dy", " ⅆy"),
         t("dr", " ⅆr").alt("dθ", " ⅆθ"), t("d", " ⅆ").alt("dφ", " ⅆφ"), t("∂").alt("∇")],
        [t("lim", "lim_(⁁→)").alt("lim→∞", "lim_(⁁→∞)"),
         t("d/dx", "(ⅆ)/(ⅆx)").alt("d²/dx²", "(ⅆ^2)/(ⅆx^2)"),
         t("d□/d□", "(ⅆ⁁)/(ⅆ)").alt("d²□/d□²", "(ⅆ^2 ⁁)/(ⅆ)"),
         t("∂□/∂□", "(∂⁁)/(∂)").alt("∂²□/∂□²", "(∂^2 ⁁)/(∂)"),
         t("(∂/∂)ᵥ", "(∂⁁/∂)_()"), t("f′", "′").alt("f″", "″"), t("∞").alt("−∞")],
        [t("∑", "∑_(⁁)^()").alt("∏", "∏_(⁁)^()"), t("Δ").alt("δ"), t("±").alt("∓"), t("≈").alt("∝"),
         t("→").alt("⇒"), t("eˣ", "e^(⁁)").alt("ln", "ln(⁁)"), t("xⁿ", "^(⁁)").alt("xₙ", "_(⁁)")],
        [t("( )", "(⁁)").alt("[ ]", "[⁁]"), t("xₙⁿ", "_(⁁)^()").alt("\"text\"", "\"⁁\""),
         t("x").alt("y"), t("r").alt("θ"), t("=").alt("≠"), t("!").alt("·"), t("a/b", "(⁁)/()")],
    ]


def matrix():
    g = grid
    return [
        [t("[2×2]", "[" + g(2, 2) + "]").alt("[3×3]", "[" + g(3, 3) + "]"),
         t("(2×2)", "(" + g(2, 2) + ")").alt("(3×3)", "(" + g(3, 3) + ")"),
         t("|2×2|", "|" + g(2, 2) + "|").alt("|3×3|", "|" + g(3, 3) + "|"),
         Key("m×n…", None, kind=PAGE, page=MATSIZE_PAGE, desc="any size: choose rows and columns"),
         t("(col₂)", "(" + g(2, 1) + ")").alt("(col₃)", "(" + g(3, 1) + ")"),
         t("⋯").alt("…"), t("⋮").alt("⋱")],
        [t("Aᵀ", "^(T)").alt("A†", "^(†)"), t("A⁻¹", "^(−1)").alt("Aⁿ", "^(⁁)"),
         t("det", "det(⁁)").alt("tr", "\"tr\"(⁁)"), t("rank", "\"rank\"(⁁)").alt("dim", "dim(⁁)"),
         t("‖x‖", "‖⁁‖").alt("|x|", "|⁁|"), t("a⃗", "⃗").alt("\u00e2", "\u0302"),
         t("xᵢⱼ", "_(⁁)").alt("xₙⁿ", "_(⁁)^()")],
        [t("{ }", "{⁁}").alt("{ ∣ }", "{⁁" + MID + "}"), t("⟨ ⟩", "⟨⁁⟩").alt("⟨ | ⟩", "⟨⁁" + MID + "⟩"),
         t("Rᵢ", "R_(⁁)").alt("↔"), t("∣", MID).alt("|ψ⟩", "|⁁⟩"), t("·").alt("×"),
         t("span", "\"span\"{⁁}").alt("ker", "ker(⁁)"), t("λ").alt("Λ")],
        [t("A").alt("B"), t("x").alt("v"), t("i").alt("j"), t("n").alt("m"), t("I").alt("O"),
         t("→").alt("∼"), t("=").alt("≠")],
    ]


def _letters(rows):
    out = []
    for row in rows:
        r = []
        for ch in row:
            k = t(ch)
            if ch.upper() != ch:
                k.alt(ch.upper())
            r.append(k)
        out.append(r)
    return out


def greek():
    return _letters([list("αβγδεϵζ"), list("ηθϑικλμ"), list("νξοπρστ"), list("υφϕχψωℏ")])


def logic():
    p = [[t(c) for c in r] for r in ("<>≤≥≠≈≡∝", "∈∉⊂⊆∪∩∅∖", "∀∃¬∧∨⇒⇔∴", "ℝℕℤℚℂ→⊥∥")]
    for (r, c, a, o) in [(0, 0, "≪", None), (0, 1, "≫", None), (0, 6, "≅", None), (1, 0, "∋", None),
                         (1, 2, "⊃", None), (1, 3, "⊇", None), (1, 4, "⋃", "⋃_(⁁)"), (1, 5, "⋂", "⋂_(⁁)"),
                         (2, 1, "∄", None), (2, 3, "⊗", None), (2, 4, "⊕", None), (2, 6, "⇌", None),
                         (2, 7, "∵", None), (3, 0, "ℝⁿ", "ℝ^(⁁)"), (3, 5, "↦", None), (3, 6, "←", None),
                         (3, 7, "↔", None)]:
        p[r][c].alt(a, o)
    return p


def _unit(u, alt=None):
    k = Key(u, u, kind=UNIT)
    if alt:
        k.alt(alt)
    return k


def physics():
    return [
        [_unit("m", "km"), _unit("s", "ms"), _unit("kg", "g"), _unit("N", "kN"), _unit("J", "kJ"),
         _unit("W", "kW"), _unit("Pa", "kPa"), _unit("K", "°C")],
        [_unit("m/s", "km/h"), _unit("m/s²", "rad/s²"), _unit("mol", "mol/L"), _unit("A", "mA"),
         _unit("V", "kV"), _unit("Ω", "kΩ"), _unit("Hz", "kHz"), _unit("C", "μC")],
        [t("g").alt("G"), t("c"), t("h").alt("ħ", "ℏ"), t("k_B", "k_(B)").alt("σ"),
         t("e").alt("mₑ"), t("ε₀").alt("μ₀"), t("N_A", "N_(A)").alt("R"), _unit("eV", "MeV")],
        [t("×10ⁿ", "×10^(⁁)"), t("î"), t("ĵ"), t("k̂"), t("Δ").alt("δ"), t("°").alt("′"),
         t("a⃗", "⃗").alt("\u00e2", "\u0302"), _unit("T", "mT")],
    ]


def chemistry():
    c = lambda s, a: t(s).alt(a)
    return [
        [c("H", "He"), c("C", "Ca"), c("N", "Na"), c("O", "Mg"), c("S", "Si"), c("P", "K"),
         c("Cl", "Br"), c("Fe", "Cu")],
        [c("OH", "OH⁻"), c("SO₄", "SO₄²⁻"), c("NO₃", "NO₃⁻"), c("CO₃", "CO₃²⁻"), c("NH₄", "NH₄⁺"),
         c("PO₄", "PO₄³⁻"), c("H₂O", "H₃O⁺"), c("e⁻", "H⁺")],
        [c("⁺", "²⁺"), c("⁻", "²⁻"), c("³⁺", "³⁻"), c("→", "⟶"), c("⇌", "⇄"), c("↑", "↓"),
         c("Δ", "⦵"), c("·", "×")],
        [c("(s)", "(l)"), c("(aq)", "(g)"), t("( )", "(⁁)").alt("[ ]", "[⁁]"), c("δ⁺", "δ⁻"),
         c("pH", "pOH"), c("ΔH", "ΔG"), c("mol", "mol/dm³"), c("E⦵", "Kₐ")],
    ]


NUMBER_ROW = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]
_SUB_DIGITS = dict(zip("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def number_row(chemistry=False):
    """The digits, . + − / strip above the maths pages (on chemistry, long-press = subscript)."""
    row = []
    for d in NUMBER_ROW:
        k = t(d)
        if chemistry:
            k.alt(_SUB_DIGITS[d])
        row.append(k)
    row.append(t(".").alt(","))
    row.append(t("+").alt("±"))
    row.append(t("−").alt("∓").d("minus"))
    row.append(t("/").alt("∕").d("slash. Long press keeps the fraction on one line"))
    return row

PAGES = [
    ("123", calc), ("f(x)", functions), ("∫ d/dx", calculus), ("[ ] Aᵀ", matrix),
    ("αβ", greek), ("≤ ∈ ∀", logic), ("m/s²", physics), ("H₂O", chemistry),
]
