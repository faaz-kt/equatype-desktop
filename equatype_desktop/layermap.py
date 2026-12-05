"""The single-key maths layer's key map: which physical key types which sign.

The data lives in layer_map.json (one file, easy to edit):  {"keys": {"a": {"out": "α", "name": "alpha"}}}
A key is named by the character it types with Shift already applied, so "a" and "A" are two
entries and "~" is its own entry. One physical key press makes exactly one sign (a few signs are
templates such as ∫_(⁁)^() whose boxes the next key then walks through).

    python -m equatype_desktop.layermap > CHEATSHEET.md      # regenerate the cheat sheet
"""
import json
import os
import sys

from . import layout as L

NEXT = "<next>"                      # the out of the key that steps to the next box
MAP_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layer_map.json")

# The on-screen keyboard's rows, used to draw the cheat sheet like a real keyboard.
ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
SYMBOLS = "`~@#$%^&*_\\|;:'\"<>?[{]"


class MapError(ValueError):
    pass


def validate(data):
    """Raise MapError for anything that would make a key misbehave. Returns the key dict."""
    if not isinstance(data, dict) or not isinstance(data.get("keys"), dict):
        raise MapError("layer map needs a 'keys' object")
    keys = data["keys"]
    nexts = 0
    for ch, ent in keys.items():
        if not isinstance(ch, str) or len(ch) != 1 or not ch.isprintable() or ch.isspace():
            raise MapError("key %r must be one printable character" % (ch,))
        if ch.isdigit() or ch in "+-=().,/!":
            raise MapError("key %r is left alone on purpose (numbers and plain maths signs)" % ch)
        if not isinstance(ent, dict) or not isinstance(ent.get("out"), str) or not ent["out"]:
            raise MapError("key %r needs a non-empty 'out'" % ch)
        if ent["out"] == NEXT:
            nexts += 1
        if not isinstance(ent.get("name", ""), str):
            raise MapError("key %r: 'name' must be text" % ch)
    if nexts != 1:
        raise MapError("exactly one key must be the next key (%d found)" % nexts)
    return keys


def load(path=None):
    """{char: (out, name)}. A broken file raises MapError (the app falls back to the built-in file)."""
    try:
        with open(path or MAP_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise MapError("cannot read the layer map: %s" % e)
    keys = validate(data)
    return {ch: (e["out"], e.get("name", "")) for ch, e in keys.items()}


def next_char(keymap):
    for ch, (out, _) in keymap.items():
        if out == NEXT:
            return ch
    return None


def layout_outputs():
    """Every string a key of layout.py can type (first or second function)."""
    outs = set()
    for _, page in L.PAGES:
        for row in page():
            for k in row:
                for o in (k.out, k.alt_out):
                    if o:
                        outs.add(o)
    return outs


def check_against_layout(keymap, extras=()):
    """Problems (list of text): a mapped out that is not a real layout key output."""
    real = layout_outputs() | set(extras)
    return ["%r types %r, which is no key of the on-screen keyboard" % (ch, out)
            for ch, (out, _) in keymap.items() if out != NEXT and out not in real]


def physical_label(ch):
    """How the legend names a physical key: Q for q, ⇧Q for Shift+q, ⇧; for ':'."""
    if ch.isalpha():
        return ch.upper() if ch.islower() else "⇧" + ch
    return ch


def legend(keymap):
    """{out: label} for the on-screen keyboard: the physical key that types each sign."""
    out = {}
    for ch, (o, _) in keymap.items():
        if o != NEXT:
            out.setdefault(o, physical_label(ch))
    return out


def cheatsheet(keymap, toggle="ctrl+shift+y"):
    nx = next_char(keymap)
    lines = ["# EquaType Desktop: maths layer cheat sheet", "",
             "Turn the layer on with **%s** (the same keys on a Mac: Control, not Cmd; press it"
             " again to turn it off). While it is on, the keys below type a maths sign instead of a"
             " letter: one key, one sign. Everything not in the tables (digits, + - = ( ) . , / and"
             " every Ctrl, Alt/Option or Cmd shortcut) works as usual. The layer works in every app,"
             " so turn it off before you type ordinary text." % toggle,
             "", "Hold **Shift** for the second sign on a key. **%s** jumps to the next box of a"
             " template (a fraction, an integral, a matrix…). While the cursor is inside a template,"
             " **Tab** does the same; elsewhere Tab is an ordinary Tab." % nx, "",
             "_Generated from `layer_map.json` by `python -m equatype_desktop.layermap`. Do not edit by hand._", "",
             "## Letters", "", "| Key | Sign | Name | Shift + key | Sign | Name |", "|---|---|---|---|---|---|"]
    for row in ROWS:
        for c in row:
            a, b = keymap.get(c), keymap.get(c.upper())
            if not a and not b:
                continue
            cell = lambda e: ("`%s`" % e[0].replace("|", "\\|"), e[1]) if e else ("", "")
            (ao, an), (bo, bn) = cell(a), cell(b)
            lines.append("| %s | %s | %s | ⇧%s | %s | %s |" % (c.upper(), ao, an, c.upper(), bo, bn))
    lines += ["", "## Symbol keys", "", "| Key | Sign | Name |", "|---|---|---|"]
    for c in SYMBOLS:
        e = keymap.get(c)
        if e:
            out = "next box" if e[0] == NEXT else "`%s`" % e[0].replace("|", "\\|")
            code = "`` ` ``" if c == "`" else "`%s`" % c.replace("|", "\\|")
            lines.append("| %s | %s | %s |" % (code, out, e[1]))
    lines += ["", "Signs shown with ⁁ are templates: ⁁ is where the cursor lands, and the next key moves on.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(cheatsheet(load()))
