"""The window's geometry and colour maths as pure functions (no Tk), so they can be tested
anywhere. app.py draws what these compute."""

# key height in pixels at 96 dpi, and font sizes in points
KEY_H = {"small": 40, "medium": 54, "large": 68}
KEY_PT = {"small": 12, "medium": 14, "large": 17}
UI_PT = {"small": 9, "medium": 10, "large": 12}
BADGE_PT = {"small": 8, "medium": 8, "large": 9}   # the maths layer's corner legend (bold UI font)
BASE_WIDTH = 860          # default window width at 96 dpi
MIN_WIDTH = {"small": 600, "medium": 640, "large": 760}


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
        self.badge_pt = BADGE_PT[height]
        self.badge_dy = s(round(0.10 * KEY_H[height]))      # main label shift when a badge is shown
        self.width = s(BASE_WIDTH)
        self.min_width = s(MIN_WIDTH[height])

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


def badge_anchor(rect, m):
    """Top-right anchor (anchor="ne") of a key's corner badge: inside the rounded corner."""
    x1, y1, x2, y2 = rect
    return x2 - max(5, m.radius // 2), y1 + 2


def badge_clear(rect, m, badge_wh, label_wh, label_dy):
    """True when the badge box (top-right) and the centred main label (moved down by label_dy)
    do not overlap and both stay inside the key. Sizes are (width, height) in pixels."""
    x1, y1, x2, y2 = rect
    bx2, by1 = badge_anchor(rect, m)
    bx1, by2 = bx2 - badge_wh[0], by1 + badge_wh[1]
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2 + label_dy
    lx1, lx2 = cx - label_wh[0] / 2, cx + label_wh[0] / 2
    ly1, ly2 = cy - label_wh[1] / 2, cy + label_wh[1] / 2
    inside = bx1 >= x1 and ly2 <= y2
    apart = bx1 >= lx2 or by2 <= ly1
    return inside and apart


def default_chrome(platform, scale=1.0):
    """Height of the title bar above the content, when it cannot be measured yet."""
    return int(round((28 if platform == "darwin" else 32) * scale))


def clamp_position(x, y, w, h, screen_w, screen_h, platform, scale=1.0, chrome=None):
    """Fallback when the OS cannot say where the monitors are: keep the window on the primary
    screen, below the Mac menu bar, above the Windows taskbar or the Dock, with room for the
    title bar. Reserves grow with the display scale (a 150 % taskbar is ~72 px, not 48)."""
    mac = platform == "darwin"
    top = int(round((25 if mac else 0) * scale))
    if chrome is None:
        chrome = default_chrome(platform, scale)
    reserve = int(round((90 if mac else (50 if platform.startswith("win") else 40)) * scale))
    y_max = max(top, screen_h - reserve - chrome - h)
    x_max = max(0, screen_w - w - 8)
    return max(-w + 120, min(x, x_max)), max(top, min(y, y_max))


def pick_area(areas, x, y, w, h):
    """The monitor area the window is on: the one holding its centre, else the nearest one."""
    if not areas:
        return None
    cx, cy = x + w / 2, y + 10
    for a in areas:
        if a[0] <= cx < a[2] and a[1] <= cy < a[3]:
            return a

    def dist(a):
        dx = max(a[0] - cx, 0, cx - a[2])
        dy = max(a[1] - cy, 0, cy - a[3])
        return dx * dx + dy * dy
    return min(areas, key=dist)


def clamp_in_area(x, y, w, h, area, chrome):
    """Keep a window (frame top-left x, y; content w x h under a title bar `chrome` px tall)
    inside one monitor's usable area (left, top, right, bottom). Coordinates may be negative:
    a monitor to the left of or above the main one."""
    l, t, r, b = area
    x = max(l, min(x, r - w)) if w <= r - l else l
    y_max = b - chrome - h
    y = max(t, min(y, y_max)) if y_max >= t else t
    return x, y


def in_own_window(rect, chrome, x, y):
    """Is the screen point (x, y) on our window? rect = (x, y, w, h) of the content (below the
    title bar), chrome = the real title bar height. A click in Word just above the title bar
    must NOT count as ours (it moves Word's cursor), so the allowance is the measured title bar,
    not a fixed number."""
    rx, ry, rw, rh = rect
    return rx <= x < rx + rw and ry - chrome <= y < ry + rh


def fit_width(wanted, min_w, max_w):
    """The window width to start with: the saved one, but never narrower than this size's
    minimum (a width saved at size S is too narrow for L) and never wider than the monitor it
    opens on (a width saved on a big monitor that is no longer plugged in). The minimum wins
    if the monitor is narrower than the minimum."""
    w = int(wanted)
    if max_w and max_w > 0:
        w = min(w, int(max_w))
    return max(w, int(min_w))


def parse_geometry_pos(geo):
    """The x, y of a Tk geometry string: "860x400+80+600", "860x400+-1500+200" (a monitor to the
    left) or "+80+600". None if it has no position."""
    import re
    mt = re.search(r"([+-])(-?\d+)([+-])(-?\d+)$", geo or "")
    if not mt:
        return None
    x, y = int(mt.group(2)), int(mt.group(4))
    if mt.group(1) == "-" and x >= 0:
        x = -x
    if mt.group(3) == "-" and y >= 0:
        y = -y
    return x, y


def grow_only(old, new):
    """After the window got taller (a page with more rows, the units strip): move it up only if
    its bottom now runs off the monitor. Never moves it sideways or down."""
    return old[0], min(old[1], new[1])


def fit_top_bar(chip_widths, title_w, hint_w, width, pad, gap):
    """What the top bar has room for, left to right: (show_title, show_hint, chips_fit).
    The option chips are right-aligned; the title and the "drag here" hint only show when they
    do not run under the first chip."""
    chips = sum(chip_widths) + gap * (len(chip_widths) - 1)
    first_chip_x = width - pad - chips
    title_end = pad + 4 + title_w
    show_title = title_end + pad <= first_chip_x
    show_hint = show_title and title_end + pad + hint_w + pad <= first_chip_x
    return show_title, show_hint, first_chip_x >= pad + 40
