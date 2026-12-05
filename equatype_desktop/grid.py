"""The keyboard as plain data: tabs, rows of cells, themes and sizes. No Tk in here, so it
can be tested anywhere. The window (app.py) only draws what this builds."""
from dataclasses import dataclass
from typing import Optional

from . import formulas as FM
from . import formulas_page as FP
from . import layout as L
from . import matsize as MS

# The tabs: the maths pages of layout.PAGES, then the ready-made formulas page. The matrix size
# picker is a page too, but it is reached from the matrix page (m×n…), not from a tab.
PAGE_NAMES = [name for name, _ in L.PAGES] + ["πr²"]
FORMULAS_PAGE = len(L.PAGES)            # 8
MATSIZE_PAGE = FORMULAS_PAGE + 1        # 9 (no tab)
MATRIX_PAGE = 3
CHEM_PAGE = [name for name, _ in L.PAGES].index(L.CHEMISTRY_NAME)
PAGE_COUNT = MATSIZE_PAGE + 1

_ANDROID_TO_INDEX = {L.CALC_ID: 0, L.FUNC_ID: 1, L.CALCULUS_ID: 2, L.MATRIX_ID: 3, L.GREEK_ID: 4,
                     L.LOGIC_ID: 5, L.PHYSICS_ID: 6, L.CHEMISTRY_ID: 7, L.FORMULAS_ID: FORMULAS_PAGE,
                     L.MATSIZE_ID: MATSIZE_PAGE}


def page_index(android_id):
    """The desktop page number for a PAGE key's Android page number, or None (letters pages)."""
    return _ANDROID_TO_INDEX.get(android_id)


def page_name(i):
    """The name the Typer is told (Typer.set_page): the tab name, or "matsize" for the picker."""
    return PAGE_NAMES[i] if 0 <= i < len(PAGE_NAMES) else "matsize"

# pixel height of one key row
KEY_HEIGHT = {"small": 34, "medium": 44, "large": 56}
FONT_SIZE = {"small": 11, "medium": 13, "large": 16}

THEME_COLORS = {
    "light": dict(bg="#e6e9ef", key="#ffffff", fn="#dde1e9", ctrl="#c3c9d4", accent="#1a73e8",
                  text="#1b1f27", accent_text="#ffffff", press="#a9b3c4", hint="#626a77",
                  shadow="#b4bbc8", pop="#ffffff", legend="#174ea6"),
    "dark": dict(bg="#16181d", key="#3b3f47", fn="#272a31", ctrl="#444851", accent="#8ab4f8",
                 text="#eceff4", accent_text="#14161a", press="#6b7076", hint="#9aa1ad",
                 shadow="#0b0c0e", pop="#50555f", legend="#8ab4f8"),
    "amoled": dict(bg="#000000", key="#1f2025", fn="#121317", ctrl="#2c2e35", accent="#8ab4f8",
                   text="#f1f3f6", accent_text="#000000", press="#5a5a60", hint="#8c919b",
                   shadow="#000000", pop="#34363d", legend="#8ab4f8"),
}

# cell actions
TEXT, UNIT, SECOND, NEXT, BACK, SPACE, LEFT, RIGHT, ENTER, NEWEQ = (
    "text", "unit", "second", "next", "back", "space", "left", "right", "enter", "neweq")
BUILD, PAGE, FORMULA, FGROUP, MSTYLE, FSAVE, INFO = (
    "build", "page", "formula", "fgroup", "mstyle", "fsave", "info")
REPEATING = (BACK, LEFT, RIGHT)


@dataclass
class Cell:
    label: str
    action: str
    key: Optional[L.Key] = None
    weight: float = 1.0
    style: str = "fn"        # num | fn | ctrl | accent


@dataclass
class Context:
    """What the formulas page and the matrix picker need to know to draw themselves."""
    formula_group: int = 0
    mine: tuple = ()
    recent: tuple = ()
    output_mode: int = 0          # 0 Word, 1 plain, 2 LaTeX (formulas.WORD/PLAIN/LATEX)
    undo_available: bool = False
    mat_style: int = 0


def number_row(chemistry=False):
    return L.number_row(chemistry)


_KIND_ACTION = {L.TEXT: TEXT, L.UNIT: UNIT, L.PAGE: PAGE, L.FORMULA: FORMULA, L.FGROUP: FGROUP,
                L.MSTYLE: MSTYLE, L.FSAVE: FSAVE, L.INFO: INFO}


def _style(key):
    return "num" if len(key.label) == 1 and key.label.isalnum() else "fn"


def _cell(key, selected=False):
    action = _KIND_ACTION.get(key.kind, TEXT)
    if action == FORMULA:
        style = "num"
    elif action in (FGROUP, MSTYLE):
        style = "accent" if selected else "fn"
    elif action in (PAGE, FSAVE):
        style = "ctrl"
    else:
        style = _style(key)
    return Cell(key.label, action, key, 1.0, style)


def has_number_row(page):
    return page not in (0, FORMULAS_PAGE, MATSIZE_PAGE)    # 123 is a number pad; the others have chips


def page_rows(page, ctx=None):
    """The key rows of one page, with the number row on top where the Android app has it."""
    ctx = ctx or Context()
    rows = []
    if page == FORMULAS_PAGE:
        rows.append([_cell(k, k.page == ctx.formula_group) for k in FP.group_chips()])
        for row in FP.formulas_page(ctx.formula_group, ctx.mine, ctx.recent, ctx.output_mode,
                                    ctx.undo_available):
            rows.append([_cell(k) for k in row])
        return rows
    if page == MATSIZE_PAGE:
        rows.append([_cell(k, k.kind == L.MSTYLE and k.page == ctx.mat_style)
                     for k in MS.bracket_row()])
        for row in MS.size_page(ctx.mat_style):
            rows.append([_cell(k) for k in row])
        return rows
    if has_number_row(page):
        rows.append([_cell(k) for k in number_row(chemistry=(page == CHEM_PAGE))])
    for row in L.PAGES[page][1]():
        rows.append([_cell(k) for k in row])
    return rows


def control_row():
    return [
        Cell("+ Eq", NEWEQ, None, 1.3, "ctrl"),
        Cell("build", BUILD, None, 1.1, "ctrl"),
        Cell("2nd", SECOND, None, 1.2, "ctrl"),
        Cell("next ⇥", NEXT, None, 1.5, "accent"),
        Cell("⌫", BACK, None, 1.2, "ctrl"),
        Cell("space", SPACE, None, 3.0, "num"),
        Cell("◀", LEFT, None, 0.9, "ctrl"),
        Cell("▶", RIGHT, None, 0.9, "ctrl"),
        Cell("↵", ENTER, None, 1.2, "accent"),
    ]


def build(page, ctx=None):
    """All rows shown for a page: key rows, then the control row."""
    return page_rows(page, ctx) + [control_row()]


def display_label(cell, second):
    """What a cell shows: with 2nd on, a key shows its second function."""
    if cell.key is not None and second and cell.key.alt_label:
        return cell.key.alt_label
    return cell.label


def all_cells(ctx=None):
    """Every cell of every page, the picker included (for tests)."""
    for p in range(PAGE_COUNT):
        for row in build(p, ctx):
            for c in row:
                yield p, c


def drag_position(win_xy, press_xy, now_xy, screen=None, margin=60):
    """Where the window goes while its drag handle is dragged: the window position when the
    press happened, moved by how far the mouse moved, kept at least `margin` pixels on screen."""
    x = win_xy[0] + now_xy[0] - press_xy[0]
    y = win_xy[1] + now_xy[1] - press_xy[1]
    if screen:
        # screen = (width, height) of the primary screen, or (left, top, right, bottom) of all
        # monitors together (a monitor left of or above the main one has negative coordinates)
        l, t, r, b = (0, 0) + tuple(screen) if len(screen) == 2 else tuple(screen)
        x = max(l + margin - 400, min(x, r - margin))
        y = max(t, min(y, b - margin))
    return x, y
