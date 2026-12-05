"""Everything ported in this step, compared with the real Android code."""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import layout as L, formulas as FM, formulas_page as FP, matsize as MS
from equatype_desktop import latex as LX, units as U
from tests import oracle

pytestmark = pytest.mark.skipif(not oracle.HAVE, reason="Java oracle not built")

JAVA_TYPE = {0: L.TEXT, 15: L.UNIT, 8: L.PAGE, 16: L.FGROUP, 17: L.FORMULA, 18: L.FSAVE, 19: L.INFO,
             20: L.MSTYLE}


def nn(x):
    return None if x == "<null>" else x


def java_pages():
    pages = {}
    for line in oracle.run("PagesDump2").split("\n"):
        f = line.split("\t")
        if len(f) >= 15:
            pages.setdefault(f[0], []).append(f)
    return pages


def key_tuple_java(f):
    return (JAVA_TYPE[int(f[3])], f[4], nn(f[5]), nn(f[6]), nn(f[7]), nn(f[8]), nn(f[9]),
            int(f[10]), int(f[11]), int(f[12]), int(f[13]), nn(f[14]))


def key_tuple(k):
    return (k.kind, k.label, k.out, k.alt_label, k.alt_out, k.text_out, k.latex_out, k.page,
            k.fgroup, k.findex, k.slot, k.desc if k.desc else None)


def check_page(jp, name, rows, with_desc=True):
    theirs = jp[name]
    mine = [(r, c, k) for r, row in enumerate(rows) for c, k in enumerate(row)]
    assert len(mine) == len(theirs), name
    for (r, c, k), f in zip(mine, theirs):
        assert (int(f[1]), int(f[2])) == (r, c), name
        a, b = key_tuple_java(f), key_tuple(k)
        if not with_desc:
            a, b = a[:-1], b[:-1]
        assert a == b, (name, r, c)


def test_formulas_match_java():
    out = oracle.run("FormulaDump").split("\n")
    fs = [l.split("\t") for l in out if l.startswith("F\t")]
    assert len(fs) == sum(len(g) for g in FM.ALL)
    for f in fs:
        g, i = int(f[1]), int(f[2])
        assert tuple(FM.ALL[g][i]) == tuple(f[3:8]), (g, i)
    line = [l for l in out if l.startswith("G\t")][0].split("\t")
    assert (line[1], line[2]) == ("|".join(FM.GROUPS), "|".join(FM.SHORT))
    vis = lambda s: s.replace(FM.RS, "~").replace(FM.FS, "^")
    items = [FM.Saved.own(FM.WORD, "a^2+b^2"), FM.Saved.ready_made(2, 3),
             FM.Saved.own(FM.LATEX, "\\frac{a}{b}")]
    d = {l.split("\t")[0]: l.split("\t")[1:] for l in out if l and l[0] in "SLPDC"}
    assert vis(FM.store(items)) == d["S"][0]
    back = FM.load(FM.store(items))
    assert (str(len(back)), vis(FM.store(back))) == tuple(d["L"])
    p = []
    for i in range(6):
        FM.push_front(p, FM.Saved.ready_made(0, i % 4), 3)
    FM.push_front(p, FM.Saved.own(FM.PLAIN, "x"), 3)
    FM.push_front(p, FM.Saved.own(FM.PLAIN, "x"), 3)
    assert vis(FM.store(p)) == d["P"][0]
    sizes = ["%d" % len(FM.load("r\x1f9\x1f9")), "%d" % len(FM.load("m\x1fx\x1ftext")),
             "%d" % len(FM.load("r\x1f1\x1f2\x1em\x1f0\x1fhi"))]
    assert sizes == d["D"]
    assert d["C"] == [str(FM.MINE), str(FM.RECENT), str(FM.CHIP_ORDER).replace("[", "[").replace("]", "]"),
                      str(FM.MINE_MAX), str(FM.RECENT_MAX)]


def test_formula_pages_match_java():
    jp = java_pages()
    for g in range(6):
        check_page(jp, "FORMULAS%d" % g, FP.formulas_page(g))
    mine = [FM.Saved.own(FM.WORD, "x^2"), FM.Saved.own(FM.PLAIN, "y"),
            FM.Saved.own(FM.LATEX, "\\frac{a}{b}"), FM.Saved.ready_made(1, 2)]
    rec = [FM.Saved.ready_made(0, 0), FM.Saved.own(FM.WORD, "a+b")]
    for mode in range(3):
        check_page(jp, "FMINE0_%d" % mode, FP.formulas_page(FM.MINE, [], [], mode))
        check_page(jp, "FREC0_%d" % mode, FP.formulas_page(FM.RECENT, [], [], mode))
        check_page(jp, "FMINE_%d" % mode, FP.formulas_page(FM.MINE, mine, rec, mode))
        check_page(jp, "FREC_%d" % mode, FP.formulas_page(FM.RECENT, mine, rec, mode))
        check_page(jp, "FMINEU_%d" % mode, FP.formulas_page(FM.MINE, mine, rec, mode, True))


def test_matrix_picker_matches_java():
    jp = java_pages()
    for st in range(MS.MAT_STYLES):
        check_page(jp, "MATSIZE%d" % st, MS.size_page(st))
    check_page(jp, "NUMROW%d" % 12, [MS.bracket_row()])


def test_number_rows_match_java():
    jp = java_pages()
    check_page(jp, "NUMROW2", [L.number_row()], with_desc=False)
    check_page(jp, "NUMROW8", [L.number_row(chemistry=True)], with_desc=False)
    check_page(jp, "NUMROW9", [FP.group_chips()])


# ------------------------------------------------------------------------------ LaTeX

def all_outs():
    for _, page in L.PAGES:
        for row in page():
            for k in row:
                if k.kind in (L.TEXT, L.UNIT):
                    yield k.out
                    if k.alt_out:
                        yield k.alt_out
    for st in range(MS.MAT_STYLES):
        for row in MS.size_page(st):
            for k in row:
                yield k.out
    for g in FM.ALL:
        for f in g:
            yield f.word


def test_latex_conversion_matches_java():
    words = sorted(set(all_outs()))
    extra = ["^2", "_(i)", "x^(2)_(3)", "\"tr\"(⁁)", "(⁁¦)", "[■(⁁&@&)∣■(@)]", "{■(⁁&@&)┤", "sin(⁁)",
             "e^(−1)", "H₂SO₄", "Fe³⁺", "→", "(s)", "pH", "ΔH", "k̂", "x⃗y", " ⅆx", "∮_(⁁)", "ψ", "ℝ^(⁁)"]
    words += extra
    for chem in (False, True):
        got = oracle.server("LatexServer", [("fwc\t" if chem else "fw\t") + w for w in words])
        for w, j in zip(words, got):
            assert LX.from_word(w, chem) == j, (chem, w)


def test_latex_units_and_helpers_match_java():
    units = sorted(set(U.all_units()) | {"m", "m/s²", "°C", "μC", "Ω", "kΩ", "mol/dm³", "N·m", "kg·m/s", "°"})
    got = oracle.server("LatexServer", ["unit\t" + u for u in units])
    for u, j in zip(units, got):
        assert LX.unit(u) == j, u
    rnd = random.Random(5)
    alphabet = "{}_^\\mathrm()ab12 []"
    cases = ["".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 24))) for _ in range(500)]
    cases += ["\\mathrm{H}", "\\mathrm{H}_{2}", "C_{12}", "x)", "a^{", "10^{8", "\\{^{", "_{12}", "_{1}"]
    for op, fn in (("ip", LX.inside_power), ("cs", LX.chem_subscript), ("sde", LX.subscript_digits_at_end)):
        got = oracle.server("LatexServer", [op + "\t" + c for c in cases])
        for c, j in zip(cases, got):
            want = fn(c)
            assert (str(want).lower() if isinstance(want, bool) else str(want)) == j, (op, c)
    for ch in ["⃗", "̂", "̅", "̇", "x", ""]:
        j = oracle.server("LatexServer", ["acc\t" + ch])[0]
        assert str(LX.accent(ch) if ch else None) == ("None" if j in ("<null>", "null") else j), repr(ch)


def latex_after_strings(n, seed):
    rnd = random.Random(seed)
    pieces = [LX.from_word(w.replace(L.MARK, ""), False) for w in sorted(set(all_outs()))]
    pieces += list("abx12+ ") + ["\\,", "}", "{", "\\\\", "&"]
    out = []
    for _ in range(n):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(1, 4)))
        if "\n" in s:
            continue
        cut = rnd.randint(0, len(s))
        out.append(s[cut:])
        if rnd.random() < 0.3:
            out.append(s)
    return out


def test_latex_next_matches_java():
    afters = latex_after_strings(900, 11)
    got_s = oracle.server("LatexServer", ["ns\t" + a for a in afters])
    got_t = oracle.server("LatexServer", ["nstate\t" + a for a in afters])
    for a, s, t in zip(afters, got_s, got_t):
        assert str(LX.next_steps(a)) == s, a
        assert str(LX.next_state(a)) == t, a


# ------------------------------------------------------------------------------ units

def unit_strings(n, seed):
    rnd = random.Random(seed)
    prefixes = ["", "v = ", "F=", "T = ", "x", "ΔE ≈ ", "f(x) = ", "speed = ", "H", "see you at ",
                "a_(n+1", "10^(", "v_0 = ", "m = ", "δx ~ ", "F_net=", "R = ", "θ = ", "ρ = ", "Q ≃ ",
                "x^(1+", "V = (", "k₂ = ", "2", "ab = ", "e = ", "ω = ", "p= "]
    nums = ["3", "−2.5", "-7", "6.02×10²³", "3×10^(8)", "3×10^(8", "1,5", "42 ", "7 ×10", "9.8", "0",
            "5x10", "2·10⁻³", "12.", "", "4 ", "1 e"]
    suffix = ["", "", "", " ", "  ", "m", ")"]
    return [rnd.choice(prefixes) + rnd.choice(nums) + rnd.choice(suffix) for _ in range(n)]


def test_unit_suggestions_match_java():
    cases = unit_strings(1500, 3)
    for need, op in ((False, "sug0"), (True, "sug1")):
        got = oracle.server("UnitsServer", [op + "\t" + c for c in cases])
        for c, j in zip(cases, got):
            r = U.suggest(c, need)
            assert ("<null>" if r is None else "|".join(r)) == j, (need, c)
    got = oracle.server("UnitsServer", ["sym\t" + c for c in cases])
    for c, j in zip(cases, got):
        r = U.symbol_before(c)
        assert ("<null>" if r is None else r) == j, c
    got = oracle.server("UnitsServer", ["isc\t" + c for c in cases])
    for c, j in zip(cases, got):
        assert str(U.inside_script(c)).lower() == j, c
    got = oracle.server("LatexServer", ["ipw\t" + c for c in cases])
    for c, j in zip(cases, got):
        assert str(U.inside_power(c)).lower() == j, c


def test_chem_subscript_matches_java():
    from equatype_desktop import chem
    rnd = random.Random(9)
    alphabet = "AaZzHO)]₀₉1x ([-"
    cases = ["".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 5))) for _ in range(400)]
    got = oracle.server("LatexServer", ["ccs\t" + c for c in cases])
    for c, j in zip(cases, got):
        assert str(chem.chem_subscript(c)).lower() == j, c


def test_plain_text_plan_covers_picker_and_formula_keys():
    from equatype_desktop import textmode as T
    words = sorted(set(MS.picked_matrix(st, r, c) for st in range(MS.MAT_STYLES) for r in range(5)
                       for c in range(1, 8) if not (r == 0 and c > 1) and not (r == 0 and False)))
    got = oracle.server("PlanServer", words)
    for w, line in zip(words, got):
        p = T.plan(w)
        steps = "".join("%d:%s|" % (s.script, s.text) for s in p.steps)
        assert "%s\t%d\t%s" % (p.put, p.script, steps) == line, w
