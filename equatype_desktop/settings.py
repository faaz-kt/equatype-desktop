"""User settings, saved as JSON in the user's config folder. Bad or missing files never crash."""
import json
import os
import sys
from dataclasses import dataclass, asdict, fields

from . import layer as LY

HEIGHTS = ("small", "medium", "large")
THEMES = ("light", "dark", "amoled")
MODES = ("auto", "word", "plain", "latex")


def config_dir(platform=None, environ=None):
    platform = platform or sys.platform
    env = os.environ if environ is None else environ
    if platform.startswith("win"):
        base = env.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    elif platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = env.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "EquaTypeDesktop")


def default_path():
    return os.path.join(config_dir(), "settings.json")


@dataclass
class Settings:
    height: str = "medium"
    theme: str = "light"
    mode: str = "auto"
    page: int = 0
    formula_group: int = 0       # which chip of the formulas page is open (formulas.CHIP_ORDER)
    mine: str = ""               # ★ My formulas, as formulas.store() writes them
    recent: str = ""             # Recent formulas, the same way
    units_strip: bool = True     # suggest units after a number
    layer_toggle: str = "ctrl+shift+y"   # hotkey of the maths layer (see layer.parse_chord)
    layer_hold: str = ""                 # optional hold-to-use key: "", "ctrl_r", "caps_lock", "menu"
    layer_tab_next: bool = True          # Tab = next while a box is open (layer on)
    x: object = None
    y: object = None
    width: object = None         # window width the user dragged it to

    def validate(self, page_count=9):
        d = Settings()
        if self.height not in HEIGHTS:
            self.height = d.height
        if self.theme not in THEMES:
            self.theme = d.theme
        if self.mode not in MODES:
            self.mode = d.mode
        if not isinstance(self.page, int) or isinstance(self.page, bool) or not 0 <= self.page < page_count:
            self.page = 0
        if (not isinstance(self.formula_group, int) or isinstance(self.formula_group, bool)
                or not 0 <= self.formula_group <= 7):
            self.formula_group = 0
        for n in ("mine", "recent"):
            v = getattr(self, n)
            if not isinstance(v, str) or len(v) > 20000:
                setattr(self, n, "")
        self.units_strip = bool(self.units_strip)
        if LY.parse_chord(self.layer_toggle) is None:
            self.layer_toggle = d.layer_toggle
        else:
            self.layer_toggle = LY.chord_text(*LY.parse_chord(self.layer_toggle))
        if self.layer_hold not in LY.HOLD_CHOICES:
            self.layer_hold = ""
        self.layer_tab_next = bool(self.layer_tab_next)
        if not isinstance(self.width, int) or isinstance(self.width, bool) or not 400 <= self.width <= 6000:
            self.width = None
        for n in ("x", "y"):
            v = getattr(self, n)
            if not isinstance(v, int) or isinstance(v, bool) or not -10000 <= v <= 20000:
                setattr(self, n, None)
        return self


def load(path=None):
    path = path or default_path()
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError
    except (OSError, ValueError):
        return Settings()
    known = {f.name for f in fields(Settings)}
    return Settings(**{k: v for k, v in raw.items() if k in known}).validate()


def save(settings, path=None):
    """Returns True if saved. A read-only folder must not stop the keyboard."""
    path = path or default_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(settings), f, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def cycle(value, options):
    return options[(options.index(value) + 1) % len(options)]
