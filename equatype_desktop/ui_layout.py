"""The window's geometry and colour maths as pure functions (no Tk), so they can be tested
anywhere. app.py draws what these compute."""

# key height in pixels at 96 dpi, and font sizes in points
KEY_H = {"small": 40, "medium": 54, "large": 68}
KEY_PT = {"small": 12, "medium": 14, "large": 17}
UI_PT = {"small": 9, "medium": 10, "large": 12}
BASE_WIDTH = 860          # default window width at 96 dpi
MIN_WIDTH = 640


class Metrics:
    """Sizes for one size setting on one screen (scale 1.0 = 96 dpi)."""

    def __init__(self, height="medium", scale=1.0):
        self.scale = scale
        s = lambda v: max(1, int(round(v * scale)))
        self.key_h = s(KEY_H[height])
        self.gap = s(5)
        self.pad = s(8)
        self.radius = s(9)
        self.bar_h = s(38)       # drag handle + options
        self.tab_h = s(32)
        self.chip_h = s(30)      # the units strip
        self.status_h = s(22)
        self.shadow = s(2)
        self.key_pt = KEY_PT[height]
        self.ui_pt = UI_PT[height]
        self.pop_pt = int(round(KEY_PT[height] * 1.9))
        self.width = s(BASE_WIDTH)
        self.min_width = s(MIN_WIDTH)

    def content_height(self, n_rows, units=False):
        h = self.pad + self.bar_h + self.gap + self.tab_h + self.gap
        if units:
            h += self.chip_h + self.gap
        h += n_rows * (self.key_h + self.gap)
        return h + self.status_h + self.pad // 2


def row_rects(x0, width, y, weights, key_h, gap):
    """Rectangles (x1, y1, x2, y2) for one row of keys that share `width` by their weights."""
    n = len(weights)
    usable = max(1.0, width - gap * (n - 1))
    total = float(sum(weights))
    rects, x = [], float(x0)
    for i, w in enumerate(weights):
        w_px = usable * w / total
        x2 = x + w_px
        rects.append((int(round(x)), y, int(round(x2)) if i < n - 1 else int(round(x0 + width)), y + key_h))
        x = x2 + gap
    return rects


def round_points(x1, y1, x2, y2, r):
    """Polygon points for a rounded rectangle (use with canvas.create_polygon(smooth=True))."""
    r = max(0, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
    return [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
            x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]


def inside(rect, x, y):
    return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]


def hit_test(rects, x, y):
    """Index of the last (topmost) rect holding the point, or None."""
    for i in range(len(rects) - 1, -1, -1):
        if inside(rects[i], x, y):
            return i
    return None


def bubble_rect(key_rect, text_px, canvas_w, key_h, gap, pad, min_top=0, canvas_h=None):
    """The key-pop bubble for a pressed key: at least as wide as the key, wide enough for the
    label, kept inside the canvas. It sits above the key when there is room below `min_top`
    (the bottom of the tab row / units strip, which it must never cover); otherwise it goes
    beside the key (right, else left), and if neither side has room, below the key."""
    kx1, ky1, kx2, ky2 = key_rect
    w = max(kx2 - kx1 + 2 * pad, text_px + 2 * pad)
    h = int(key_h * 1.15)
    m = max(2, gap // 2)
    lo, hi = 2, canvas_w - 2 - w
    # 1. above
    y2 = ky1 - m
    if y2 - h >= min_top:
        cx = (kx1 + kx2) // 2
        x1 = max(lo, min(cx - w // 2, hi))
        return (x1, y2 - h, x1 + w, y2)
    # 2. beside, vertically aligned with the key's top but never above min_top
    y1 = max(min_top, ky1 - (h - (ky2 - ky1)) // 2)
    if canvas_h is not None:
        y1 = max(min_top, min(y1, canvas_h - 2 - h))
    if kx2 + m + w <= canvas_w - 2:
        return (kx2 + m, y1, kx2 + m + w, y1 + h)
    if kx1 - m - w >= 2:
        return (kx1 - m - w, y1, kx1 - m, y1 + h)
    # 3. below
    cx = (kx1 + kx2) // 2
    x1 = max(lo, min(cx - w // 2, hi))
    y1 = max(min_top, ky2 + m)
    return (x1, y1, x1 + w, y1 + h)


def _rgb(c):
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(c1, c2, t):
    """Colour t of the way from c1 to c2 (both "#rrggbb")."""
    a, b = _rgb(c1), _rgb(c2)
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def luminance(c):
    r, g, b = (v / 255.0 for v in _rgb(c))
    f = lambda u: u / 12.92 if u <= 0.03928 else ((u + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(c1, c2):
    a, b = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def key_fill(base, text, hover=False, pressed=False):
    """A key's fill: darker/lighter toward the text colour when hovered or pressed."""
    if pressed:
        return mix(base, text, 0.22)
    if hover:
        return mix(base, text, 0.09)
    return base


FONT_PREFS = {
    # text font for tabs, options and key labels; symbol fonts cover maths when the text font lacks them
    "win": {"ui": ("Segoe UI", "Arial"), "key": ("Segoe UI Symbol", "Cambria Math", "Segoe UI")},
    "mac": {"ui": ("SF Pro Text", "Helvetica Neue", "Helvetica"),
            "key": ("Helvetica Neue", "Apple Symbols", "STIX Two Math")},
    "linux": {"ui": ("Noto Sans", "DejaVu Sans", "Liberation Sans"),
              "key": ("DejaVu Sans", "Noto Sans Math", "Noto Sans Symbols2")},
}


def platform_key(platform):
    return "win" if platform.startswith("win") else "mac" if platform == "darwin" else "linux"


def pick_family(platform, available, kind):
    """First preferred font family that is installed, or None (then use Tk's default)."""
    have = {f.lower(): f for f in available}
    for name in FONT_PREFS[platform_key(platform)][kind]:
        if name.lower() in have:
            return have[name.lower()]
    return None


def scale_for_dpi(pixels_per_inch):
    """UI scale from the screen's dpi, never below 1 (Tk reports ~96 on a 100% screen)."""
    return max(1.0, min(4.0, pixels_per_inch / 96.0))
