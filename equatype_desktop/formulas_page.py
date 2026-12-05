"""The formulas page as plain key data. Port of Pages.formulas / readyMadeKey / savedKey."""
from . import formulas as FM
from .layout import FGROUP, FORMULA, FSAVE, INFO, Key


def ready_made_key(g, i):
    f = FM.ALL[g][i]
    k = Key(f.label, f.word, kind=FORMULA, desc=f.name)
    k.text_out, k.latex_out, k.fgroup, k.findex = f.text, f.latex, g, i
    return k


def saved_key(s, output_mode):
    if not s.is_own():
        return ready_made_key(s.group, s.index)
    # an own formula types exactly what was saved; saved in another format, it says which
    if s.mode == output_mode:
        tag = ""
    elif s.mode == FM.WORD:
        tag = "  · Word"
    elif s.mode == FM.LATEX:
        tag = "  · LaTeX"
    else:
        tag = "  · text"
    k = Key(s.text + tag, s.text, kind=FORMULA,
            desc="my formula: " + s.text + ("" if not tag else ", saved as " + tag[4:]))
    k.text_out = k.latex_out = s.text
    return k


def group_chips():
    """The group chips that sit where the digits would be."""
    row = []
    for grp in FM.CHIP_ORDER:
        label = "★" if grp == FM.MINE else "Recent" if grp == FM.RECENT else FM.SHORT[grp]
        desc = ("My formulas" if grp == FM.MINE else "Recent formulas" if grp == FM.RECENT
                else FM.GROUPS[grp] + " formulas")
        row.append(Key(label, None, kind=FGROUP, page=grp, desc=desc))
    return row


def formulas_page(group, mine=(), recent=(), output_mode=FM.WORD, undo_available=False):
    """One group of formulas, two to a row: ready-made, ★ My formulas, or Recent."""
    keys = []
    if group == FM.MINE:
        keys.append(Key("↶ Undo" if undo_available else "★ Save", None, kind=FSAVE,
                        desc=("undo, bring back the formula just removed" if undo_available
                              else "save the formula you selected or are typing to My formulas")))
        for i, s in enumerate(mine):
            k = saved_key(s, output_mode)
            k.slot = i
            k.desc = k.desc + ". Long press: remove it"
            keys.append(k)
        if not mine:
            keys.append(Key("Type or select a formula, then tap ★ Save. "
                            "Long-press a saved one to remove it.", None, kind=INFO,
                            desc="how to save formulas"))
    elif group == FM.RECENT:
        keys.extend(saved_key(s, output_mode) for s in recent)
        if not recent:
            keys.append(Key("The formulas you use show up here.", None, kind=INFO,
                            desc="recent formulas will show here"))
    else:
        g = max(0, min(len(FM.ALL) - 1, group))
        keys.extend(ready_made_key(g, i) for i in range(len(FM.ALL[g])))
    return [keys[i:i + 2] for i in range(0, len(keys), 2)]
