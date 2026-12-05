"""End-to-end typing for the ported features, through a fake text box."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import layout as L, formulas as FM, formulas_page as FP, matsize as MS
from equatype_desktop.typer import Typer
from tests.fakes import FakeDoc
from tests.test_typer import find, phys


def keyof(page, label):
    return find(label, page)


def typer(mode, page=None, store=None):
    d = FakeDoc()
    t = Typer(d, mode, store=store)
    if page:
        t.set_page(page)
    return d, t


def test_latex_fraction_walk():
    d, t = typer("latex")
    t.press(keyof("123", "a/b"))
    assert d.value == "\\frac{}{}" and d.before == "\\frac{"
    phys(d, t, "1"); t.next(); phys(d, t, "2"); t.next()
    assert d.value == "\\frac{1}{2}" and d.after == ""


def test_latex_integral_with_differential():
    d, t = typer("latex")
    t.press(keyof("∫ d/dx", "∫ₐᵇ"))
    phys(d, t, "0"); t.next(); phys(d, t, "1"); t.next()
    t.press(keyof("123", "x")); t.press(keyof("∫ d/dx", "dx"))
    assert d.value == "\\int_{0}^{1}x\\,dx"


def test_latex_matrix_cells():
    d, t = typer("latex")
    t.press(keyof("[ ] Aᵀ", "[2×2]"))
    for v in "1234":
        phys(d, t, v); t.next()
    assert d.value == "\\begin{bmatrix}1&2\\\\3&4\\end{bmatrix}" and d.after == ""


def test_latex_accent_wraps_previous_letter():
    d, t = typer("latex")
    phys(d, t, "v")
    t.press(keyof("f(x)", "a⃗"))
    assert d.value == "\\vec{v}"
    d2, t2 = typer("latex")
    t2.press(keyof("f(x)", "a⃗"))
    assert d2.value == "\\vec{}" and d2.before == "\\vec{"


def test_latex_unit_goes_after_the_power():
    d, t = typer("latex")
    t.press(keyof("m/s²", "×10ⁿ"))
    phys(d, t, "8")
    t.press(keyof("m/s²", "m/s"))
    assert d.value == "\\times10^{8}\\,\\mathrm{m/s}"


def test_latex_new_equation_markers():
    d, t = typer("latex")
    t.new_equation()
    assert d.value == "$$" and d.before == "$"
    d2, t2 = typer("latex")
    t2.new_equation(build=True)
    assert d2.value == "$$$$" and d2.before == "$$"


def digit(n, chem=True):
    return [k for k in L.number_row(chemistry=chem) if k.out == str(n)][0]


def test_chemistry_digits_word_and_plain():
    for mode in ("word", "plain"):
        d, t = typer(mode, "H₂O")
        t.press(digit(2))                      # nothing before: normal 2
        t.press(keyof("H₂O", "H")); t.press(digit(2)); t.press(keyof("H₂O", "O"))
        assert d.value == "2H₂O", mode
        t.press(digit(3), second=True)         # long-press: the other kind (after O: normal)
        assert d.value == "2H₂O3", mode


def test_chemistry_digits_latex_grow_in_braces():
    d, t = typer("latex", "H₂O")
    t.press(keyof("H₂O", "C")); t.press(digit(1)); t.press(digit(2))
    assert d.value == "\\mathrm{C}_{12}"
    t.press(keyof("H₂O", "O")); t.press(digit(2))
    assert d.value == "\\mathrm{C}_{12}\\mathrm{O}_{2}"


def test_formula_in_three_formats_and_recent():
    key = FP.ready_made_key(1, 1)              # a² + b² = c²
    for mode, want in (("word", "a^2+b^2=c^2"), ("plain", "a² + b² = c²"),
                       ("latex", "a^{2} + b^{2} = c^{2}")):
        store = FM.FormulaStore()
        d, t = typer(mode, store=store)
        t.press(key)
        assert d.value == want, mode
        assert store.recent[0].group == 1 and store.recent[0].index == 1


def test_formula_never_goes_inside_a_power_in_plain_mode():
    d, t = typer("plain")
    t.press(keyof("123", "x")); t.press(keyof("123", "xⁿ"))
    t.press(FP.ready_made_key(3, 3))           # F = ma
    assert d.value.endswith("F = ma") and t.script == 0


def test_save_and_undo_my_formulas():
    store = FM.FormulaStore()
    d, t = typer("word", store=store)
    assert t.save_formula() == "empty"
    t.press(keyof("123", "x")); phys(d, t, "=2")
    assert t.save_formula() == "saved" and store.mine[0].text == "x=2"
    assert t.save_formula() == "already"
    assert store.remove(0) and store.undo_available
    store.undo()
    assert store.mine[0].text == "x=2" and not store.undo_available
    for i in range(FM.MINE_MAX):
        store.save("f%d" % i, 0)
    assert store.save("one more", 0) == "full"
    again = FM.FormulaStore(*store.stored())
    assert [m.text for m in again.mine] == [m.text for m in store.mine]


def test_matrix_picker_types_a_matrix_in_each_mode():
    k = [x for row in MS.size_page(MS.MS_ROUND) for x in row if x.label == "(2×3)"][0]
    d, t = typer("word")
    t.press(k)
    for v in "123456":
        phys(d, t, v); t.next()
    assert d.value == "(■(1&2&3@4&5&6))" and d.after == ""
    d2, t2 = typer("latex")
    t2.press(k)
    for v in "123456":
        phys(d2, t2, v); t2.next()
    assert d2.value == "\\begin{pmatrix}1&2&3\\\\4&5&6\\end{pmatrix}" and d2.after == ""
    d3, t3 = typer("plain")
    t3.press(k)
    for v in "123456":
        phys(d3, t3, v); t3.next()
    assert d3.value == "[[1,2,3],[4,5,6]]" and d3.after == ""
