"""The ported features, reached the way the window reaches them: through Controller + grid
(no Tk, so this runs everywhere, including the dev sandbox)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import formulas as FM, grid as G, layout as L, settings as S, units as U
from equatype_desktop.controller import Controller
from tests.fakes import FakeDoc


def make(**kw):
    doc = FakeDoc()
    ctl = Controller(doc, S.Settings(**kw))
    return ctl, doc


def cell(ctl, label=None, action=None, predicate=None):
    for row in ctl.rows():
        for c in row:
            if ((label is None or c.label == label) and (action is None or c.action == action)
                    and (predicate is None or predicate(c))):
                return c
    raise KeyError((label, action))


def phys(ctl, doc, s):
    doc.text(s)
    ctl.typer.saw_text(s)


# ---------------------------------------------------------------- pages and the picker

def test_page_index_mapping_covers_every_page_key():
    assert G.page_index(L.MATRIX_ID) == G.MATRIX_PAGE == 3
    assert G.page_index(L.MATSIZE_ID) == G.MATSIZE_PAGE
    assert G.page_index(L.FORMULAS_ID) == G.FORMULAS_PAGE
    assert G.page_index(L.CHEMISTRY_ID) == G.CHEM_PAGE
    assert G.page_index(L.ABC_ID) is None                       # no letters page on the desktop
    for i in range(G.FORMULAS_PAGE):
        assert G.page_index(i + 1) == i
    for p, c in G.all_cells():
        if c.action == G.PAGE:
            assert G.page_index(c.key.page) is not None, (p, c.label)


def test_every_page_tells_the_typer_its_name():
    ctl, _ = make()
    for i in range(G.PAGE_COUNT):
        ctl.set_page(i)
        assert ctl.typer.page == G.page_name(i)
    assert G.page_name(G.MATSIZE_PAGE) == "matsize"
    assert ctl.settings.page == G.MATRIX_PAGE                    # the picker is not remembered


def test_matrix_picker_types_and_returns_to_matrix_page():
    ctl, doc = make(mode="word", page=G.MATRIX_PAGE)
    assert ctl.press(cell(ctl, "m×n…")) == "rebuild"
    assert ctl.page == G.MATSIZE_PAGE
    assert ctl.press(cell(ctl, "[2×3]")) == "rebuild"
    assert ctl.page == G.MATRIX_PAGE
    assert doc.value == "[■(&&@&&)]"
    assert doc.before == "[■("                                    # cursor in the first box


def test_matrix_picker_brackets_change_the_keys():
    ctl, doc = make(mode="word", page=G.MATSIZE_PAGE)
    ctl.press(cell(ctl, "| |"))
    assert ctl.mat_style == 2
    assert cell(ctl, "|2×2|") is not None
    ctl.press(cell(ctl, "|2×2|"))
    assert doc.value.startswith("|■(") and doc.value.endswith(")|")
    ctl.set_page(G.MATSIZE_PAGE)
    ctl.press(cell(ctl, "back"))
    assert ctl.page == G.MATRIX_PAGE


def test_picker_has_the_whole_grid():
    rows = G.build(G.MATSIZE_PAGE)
    assert len(rows) == 1 + 4 + 1 and [len(r) for r in rows[1:5]] == [7] * 4
    assert sum(1 for c in rows[0] if c.action == G.MSTYLE) == 5


# ---------------------------------------------------------------- formulas

@pytest.mark.parametrize("mode", ["word", "plain", "latex"])
def test_ready_made_formula_types_in_the_current_format(mode):
    ctl, doc = make(mode=mode, page=G.FORMULAS_PAGE)
    ctl.press(cell(ctl, "Calc", G.FGROUP))
    c = next(c for row in ctl.rows() for c in row if c.action == G.FORMULA)
    ctl.press(c)
    want = {"word": c.key.out, "plain": c.key.text_out, "latex": c.key.latex_out}[mode]
    assert doc.value == want.replace(L.MARK, "")
    assert doc.value


def test_formula_groups_all_open_and_chip_is_selected():
    ctl, _ = make(page=G.FORMULAS_PAGE)
    for grp in FM.CHIP_ORDER:
        chip = next(c for c in ctl.rows()[0] if c.key.page == grp)
        ctl.press(chip)
        assert ctl.settings.formula_group == grp
        chips = ctl.rows()[0]
        assert [c.style for c in chips].count("accent") == 1
        assert next(c for c in chips if c.style == "accent").key.page == grp


def test_save_formula_undo_remove_and_persistence():
    ctl, doc = make(mode="word", page=G.FORMULAS_PAGE)
    ctl.press(cell(ctl, "★", G.FGROUP))
    save = cell(ctl, action=G.FSAVE)
    assert save.label == "★ Save"
    ctl.press(save)
    assert "Nothing to save" in ctl.take_message()
    phys(ctl, doc, "E=mc^2")
    assert ctl.press(cell(ctl, action=G.FSAVE)) == "rebuild"
    assert "Saved" in ctl.take_message() and ctl.take_dirty()
    assert len(ctl.store.mine) == 1 and ctl.settings.mine
    ctl.press(cell(ctl, action=G.FSAVE))
    assert "Already" in ctl.take_message()
    mine_key = cell(ctl, action=G.FORMULA)
    assert mine_key.key.slot == 0 and mine_key.label == "E=mc^2"
    # tapping it types exactly what was saved
    doc.buf, doc.pos = [], 0
    ctl.reset()
    ctl.press(mine_key)
    assert doc.value == "E=mc^2"
    # long-press removes it, Undo brings it back
    assert ctl.remove_saved(0) == "rebuild"
    assert not ctl.store.mine and cell(ctl, action=G.FSAVE).label == "↶ Undo"
    ctl.press(cell(ctl, action=G.FSAVE))
    assert len(ctl.store.mine) == 1 and cell(ctl, action=G.FSAVE).label == "★ Save"
    # a new session reads it back from the settings
    ctl2 = Controller(FakeDoc(), S.Settings(mine=ctl.settings.mine, recent=ctl.settings.recent,
                                            page=G.FORMULAS_PAGE, formula_group=FM.MINE))
    assert [m.text for m in ctl2.store.mine] == ["E=mc^2"]


def test_save_is_limited_and_formula_saved_in_another_format_says_so():
    ctl, doc = make(mode="word", page=G.FORMULAS_PAGE, formula_group=FM.MINE)
    for i in range(FM.MINE_MAX + 1):
        ctl.reset(); doc.buf, doc.pos = [], 0
        phys(ctl, doc, "f%d" % i)
        ctl.press(cell(ctl, action=G.FSAVE))
    assert "full" in ctl.take_message() and len(ctl.store.mine) == FM.MINE_MAX
    ctl.settings.mode = "latex"; ctl.refresh_mode()
    assert any("· Word" in c.label for row in ctl.rows() for c in row if c.action == G.FORMULA)


def test_recent_remembers_used_formulas():
    ctl, doc = make(mode="plain", page=G.FORMULAS_PAGE, formula_group=0)
    first = next(c for row in ctl.rows() for c in row if c.action == G.FORMULA)
    ctl.press(first)
    ctl.press(cell(ctl, "Recent", G.FGROUP))
    labels = [c.label for row in ctl.rows() for c in row if c.action == G.FORMULA]
    assert labels == [first.label]




# ---------------------------------------------------------------- chemistry

@pytest.mark.parametrize("mode,want", [("word", "H₂O"), ("plain", "H₂O")])
def test_chemistry_digits_become_subscripts(mode, want):
    ctl, doc = make(mode=mode, page=G.CHEM_PAGE)
    ctl.press(cell(ctl, "H"))
    ctl.press(cell(ctl, "2", predicate=lambda c: c.action == G.TEXT))
    ctl.press(cell(ctl, "O"))
    assert doc.value == want


def test_chemistry_long_press_digit_gives_the_other_kind_and_other_pages_do_not_subscript():
    ctl, doc = make(mode="word", page=G.CHEM_PAGE)
    ctl.press(cell(ctl, "H"))
    ctl.second = True
    ctl.press(cell(ctl, "2", predicate=lambda c: c.action == G.TEXT))
    assert doc.value == "H2"
    ctl2, doc2 = make(mode="word", page=1)
    ctl2.press(cell(ctl2, "x"))
    ctl2.press(cell(ctl2, "2", predicate=lambda c: c.action == G.TEXT))
    assert doc2.value == "x2"


def test_chemistry_number_row_has_subscript_second_labels():
    row = G.build(G.CHEM_PAGE)[0]
    assert [c.key.alt_label for c in row[:3]] == ["₁", "₂", "₃"]
    assert G.build(1)[0][0].key.alt_label is None


# ---------------------------------------------------------------- units strip

def test_units_after_a_number_on_physics_page_and_after_symbol_equals_on_123():
    ctl, doc = make(mode="word", page=6)
    assert ctl.unit_suggestions() is None
    phys(ctl, doc, "9.8")
    sug = ctl.unit_suggestions()
    assert sug and "m" in sug
    ctl.press_unit("m/s²")
    assert doc.value == '9.8" m/s²"'
    ctl.set_page(0)
    ctl.reset(); doc.buf, doc.pos = [], 0
    phys(ctl, doc, "12")
    assert ctl.unit_suggestions() is None                        # 123 page: only "symbol = value"
    ctl.reset(); doc.buf, doc.pos = [], 0
    phys(ctl, doc, "v=12")
    assert ctl.unit_suggestions()


def test_units_hide_until_the_next_value_and_obey_settings():
    ctl, doc = make(mode="plain", page=6)
    phys(ctl, doc, "5")
    assert ctl.unit_suggestions()
    ctl.dismiss_units()
    assert ctl.unit_suggestions() is None
    phys(ctl, doc, " apples")
    assert ctl.unit_suggestions() is None
    phys(ctl, doc, " 7")
    assert ctl.unit_suggestions()                                # dismissed state was reset
    ctl.settings.units_strip = False
    assert ctl.unit_suggestions() is None
    ctl.settings.units_strip = True
    assert U.suggest("9.8") and U.suggest("hello") is None


def test_maths_pages_never_suggest_units():
    ctl, doc = make(page=2)
    phys(ctl, doc, "9.8")
    assert ctl.unit_suggestions() is None


# ---------------------------------------------------------------- modes and the build key

def test_latex_mode_types_latex_and_labels():
    ctl, doc = make(mode="latex", page=0)
    assert ctl.mode == "latex" and ctl.mode_label() == "LaTeX"
    ctl.press(cell(ctl, "a/b"))
    assert doc.value.startswith("\\frac{") and "}{" in doc.value
    assert ctl.neweq_enabled()


def test_mode_cycle_includes_latex_and_auto_never_picks_it():
    assert S.cycle("plain", S.MODES) == "latex" and S.cycle("latex", S.MODES) == "auto"
    ctl, _ = make(mode="auto")
    ctl.set_front("winword.exe"); assert ctl.mode == "word"
    ctl.set_front("notepad.exe"); assert ctl.mode == "plain"
    assert ctl.mode_label() == "Auto: Plain"


def test_build_key_in_word_builds_and_in_plain_does_nothing():
    ctl, doc = make(mode="word")
    ctl.press(cell(ctl, action=G.BUILD))
    assert ("equation_build",) in doc.log
    ctl2, doc2 = make(mode="plain")
    ctl2.press(cell(ctl2, action=G.BUILD)); ctl2.press(cell(ctl2, action=G.NEWEQ))
    assert not any(e[0].startswith("equation") for e in doc2.log) and doc2.value == ""
    ctl3, doc3 = make(mode="latex")
    ctl3.press(cell(ctl3, action=G.NEWEQ))
    assert doc3.value == "$$" and doc3.before == "$"
    ctl3.press(cell(ctl3, action=G.BUILD))
    assert "$$$$" in doc3.value


def test_new_equation_in_word_sends_the_shortcut():
    ctl, doc = make(mode="word")
    ctl.press(cell(ctl, action=G.NEWEQ))
    assert ("equation_start",) in doc.log


# ---------------------------------------------------------------- settings and dragging

def test_settings_new_fields_roundtrip_and_validate(tmp_path):
    p = str(tmp_path / "s.json")
    s = S.Settings(mode="latex", formula_group=FM.RECENT, mine="a", recent="b", units_strip=False)
    assert S.save(s, p) and S.load(p) == s
    bad = S.Settings(mode="nope", formula_group=99, mine=5, recent=None, units_strip=0).validate()
    assert (bad.mode, bad.formula_group, bad.mine, bad.recent, bad.units_strip) == ("auto", 0, "", "", False)
    assert S.Settings(page=G.FORMULAS_PAGE).validate(G.PAGE_COUNT).page == G.FORMULAS_PAGE
    assert S.Settings(page=G.PAGE_COUNT).validate(G.PAGE_COUNT).page == 0


def test_drag_position_follows_the_mouse_and_stays_on_screen():
    assert G.drag_position((100, 200), (10, 10), (30, 5)) == (120, 195)
    x, y = G.drag_position((100, 200), (10, 10), (5000, 5000), screen=(1920, 1080))
    assert x == 1920 - 60 and y == 1080 - 60
    x, y = G.drag_position((100, 200), (500, 500), (0, 0), screen=(1920, 1080))
    assert x >= -340 and y >= 0


def test_every_cell_of_every_page_is_pressable_without_error():
    for mode in ("word", "plain", "latex"):
        ctl, doc = make(mode=mode)
        for p in range(G.PAGE_COUNT):
            for second in (False, True):
                for row in G.build(p, ctl.context()):
                    for c in row:
                        ctl.set_page(p)
                        ctl.second = second
                        ctl.press(c)
                ctl.reset()
