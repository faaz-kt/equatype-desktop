"""The matrix size picker: choose the brackets and the size of any matrix.
Port of Pages.matSize / pickedMatrix / pickedLabel (pure data, no screen code)."""
from .layout import MARK, MAT, MATRIX_ID, MID, Key, TEXT, MSTYLE, PAGE, grid

MS_SQUARE, MS_ROUND, MS_DET, MS_AUG, MS_AUG2 = range(5)
MAT_STYLES = 5
PICK_ROWS, PICK_COLS = 4, 7
MATRIX_PAGE = MATRIX_ID   # the Android page number of the matrix page

MN = MAT + "(" + MARK + "&⋯&@⋮&⋱&⋮@&⋯&)"
MN_COL = MAT + "(@⋮@)"
MN_BLOCK = MN.replace(MARK, "")


def blank(rows, cols):
    """The same grid with no cursor in it (the block after an augmented matrix's bar)."""
    return grid(rows, cols).replace(MARK, "")


def picked_matrix(style, rows, cols):
    """One matrix in the given brackets; rows == 0 means the general m×n one with dots."""
    dots = rows == 0
    a = MN if dots else grid(rows, cols)
    if style == MS_ROUND:
        return "(" + a + ")"
    if style == MS_DET:
        return "|" + a + "|"
    if style == MS_AUG:
        return "[" + a + MID + (MN_COL if dots else blank(rows, 1)) + "]"
    if style == MS_AUG2:
        return "[" + a + MID + (MN_BLOCK if dots else blank(rows, rows)) + "]"
    return "[" + a + "]"


def picked_label(style, rows, cols):
    size = ("n×n" if style == MS_DET else "m×n") if rows == 0 else "%d×%d" % (rows, cols)
    if style == MS_ROUND:
        return "(" + size + ")"
    if style == MS_DET:
        return "|" + size + "|"
    if style == MS_AUG:
        return size + "∣1"
    if style == MS_AUG2:
        return size + "∣" + ("m" if rows == 0 else str(rows))
    return "[" + size + "]"


def picked_desc(style, rows, cols):
    size = "general matrix with dots" if rows == 0 else "%d by %d matrix" % (rows, cols)
    if style == MS_ROUND:
        return size + ", round brackets"
    if style == MS_DET:
        return "determinant, " + size
    if style == MS_AUG:
        return "augmented " + size + ", bar, then one column"
    if style == MS_AUG2:
        return ("augmented " + size + ", bar, then " + ("a block" if rows == 0 else "%d columns" % rows))
    return size + ", square brackets"


def size_page(style=MS_SQUARE):
    """Rows 1 to 4 going down, columns 1 to 7 going across (the top-left key is the general
    m×n matrix with dots)."""
    page = []
    for r in range(1, PICK_ROWS + 1):
        row = []
        for c in range(1, PICK_COLS + 1):
            rows = 0 if (r == 1 and c == 1) else r
            row.append(Key(picked_label(style, rows, c), picked_matrix(style, rows, c),
                           kind=TEXT, desc=picked_desc(style, rows, c)))
        page.append(row)
    return page


def bracket_row():
    """The bracket choices that sit where the digits would be, plus a back key."""
    label = ["[ ]", "( )", "| |", "[A∣b]", "[A∣B]"]
    desc = ["square brackets", "round brackets", "determinant, vertical bars",
            "augmented matrix, one column after the bar",
            "augmented matrix, a block after the bar, like A and I"]
    row = [Key(label[i], None, kind=MSTYLE, page=i, desc=desc[i]) for i in range(MAT_STYLES)]
    row.append(Key("back", None, kind=PAGE, page=MATRIX_PAGE, desc="back to the matrix page"))
    return row
