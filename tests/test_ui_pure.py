"""Tests for the window's geometry, colours, next-key state and async sender (no Tk needed)."""
import os, random, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from equatype_desktop import engine as EN, grid as G, ui_layout as U
from equatype_desktop.controller import Controller
from equatype_desktop.settings import Settings
from equatype_desktop.sendq import AsyncSender
from tests import oracle
from tests.fakes import FakeDoc


# ---- geometry ----------------------------------------------------------------------------
def test_row_rects_fill_the_width_exactly_and_follow_weights():
    rects = U.row_rects(8, 800, 100, [1, 1, 2], 50, 6)
    assert rects[0][0] == 8 and rects[-1][2] == 808
    widths = [r[2] - r[0] for r in rects]
    assert abs(widths[2] - 2 * widths[0]) <= 2
    assert all(rects[i][2] + 6 == rects[i + 1][0] or abs(rects[i][2] + 6 - rects[i + 1][0]) <= 1
               for i in range(2))
    assert all(r[1] == 100 and r[3] == 150 for r in rects)


def test_row_rects_one_key_and_stretching():
    assert U.row_rects(0, 300, 0, [1], 40, 5) == [(0, 0, 300, 40)]
    narrow, wide = U.row_rects(0, 400, 0, [1, 1], 40, 5), U.row_rects(0, 800, 0, [1, 1], 40, 5)
    assert wide[0][2] > narrow[0][2]


def test_round_points_stay_in_the_rectangle_and_clamp_the_radius():
    pts = U.round_points(10, 20, 110, 70, 9)
    xs, ys = pts[0::2], pts[1::2]
    assert min(xs) == 10 and max(xs) == 110 and min(ys) == 20 and max(ys) == 70
    tiny = U.round_points(0, 0, 10, 10, 99)           # radius larger than the key: clamped
    assert min(tiny[0::2]) == 0 and max(tiny[0::2]) == 10


def test_hit_test_picks_topmost_and_none_outside():
    rects = [(0, 0, 10, 10), (5, 5, 20, 20)]
    assert U.hit_test(rects, 7, 7) == 1 and U.hit_test(rects, 2, 2) == 0
    assert U.hit_test(rects, 50, 50) is None and U.hit_test(rects, 10, 2) is None


def test_bubble_stays_inside_the_canvas_and_above_the_key():
    for kx in (0, 100, 780):
        key = (kx, 200, kx + 60, 250)
        b = U.bubble_rect(key, 40, 840, 50, 5, 8)
        assert 2 <= b[0] and b[2] <= 840 - 2 + 0 and b[3] <= key[1] and b[1] >= 0
        assert b[2] - b[0] >= 60
    top = U.bubble_rect((100, 5, 160, 55), 20, 840, 50, 5, 8)    # no room above: beside, in view
    assert top[1] >= 0 and (top[0] >= 160 or top[2] <= 100)


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def test_bubble_never_covers_the_tab_row_for_top_row_keys():
    tabs = (8, 50, 832, 82)          # tab row; keys start at 87
    keys_top = 87
    for kx in (8, 200, 400, 600, 772):
        key = (kx, keys_top, kx + 60, keys_top + 54)
        for text_px in (10, 40, 120):
            b = U.bubble_rect(key, text_px, 840, 54, 5, 8, min_top=keys_top, canvas_h=500)
            assert not _overlap(b, tabs), (kx, text_px, b)
            assert b[1] >= keys_top and 2 <= b[0] and b[2] <= 838 and b[3] <= 498
            assert not _overlap(b, key)


def test_bubble_goes_left_at_the_right_edge_and_below_when_no_side_room():
    b = U.bubble_rect((770, 87, 830, 141), 20, 840, 54, 5, 8, min_top=87)
    assert b[2] <= 770
    wide = U.bubble_rect((8, 87, 832, 141), 20, 840, 54, 5, 8, min_top=87)   # full-width key
    assert wide[1] >= 141


def test_bubble_lower_rows_still_go_above():
    b = U.bubble_rect((100, 200, 160, 254), 20, 840, 54, 5, 8, min_top=87)
    assert b[3] <= 200 and b[1] >= 87


def test_metrics_scale_and_content_height_grows_with_rows_and_units():
    m1, m2 = U.Metrics("medium", 1.0), U.Metrics("medium", 2.0)
    assert m2.key_h == 2 * m1.key_h and m2.width == 2 * m1.width
    assert U.Metrics("large").key_h > U.Metrics("medium").key_h > U.Metrics("small").key_h
    assert m1.content_height(6) > m1.content_height(5)
    assert m1.content_height(5, units=True) > m1.content_height(5)


def test_dpi_scale_never_below_one():
    assert U.scale_for_dpi(96) == 1.0 and U.scale_for_dpi(72) == 1.0
    assert U.scale_for_dpi(192) == 2.0 and U.scale_for_dpi(1000) == 4.0


# ---- colours -----------------------------------------------------------------------------
def test_mix_and_key_fill():
    assert U.mix("#000000", "#ffffff", 0.5) == "#808080"
    assert U.mix("#102030", "#102030", 0.7) == "#102030"
    base = "#ffffff"
    assert U.key_fill(base, "#000000") == base
    assert U.key_fill(base, "#000000", pressed=True) != U.key_fill(base, "#000000", hover=True) != base


@pytest.mark.parametrize("theme", sorted(G.THEME_COLORS))
def test_theme_text_is_readable(theme):
    c = G.THEME_COLORS[theme]
    for bg in ("key", "fn", "ctrl", "bg"):
        assert U.contrast(c["text"], c[bg]) >= 4.5, (theme, bg)
    assert U.contrast(c["accent_text"], c["accent"]) >= 4.5
    assert U.contrast(c["hint"], c["bg"]) >= 3.5
    # the pressed look must differ from the resting look for every key colour
    for k in ("key", "fn", "ctrl", "accent"):
        assert U.key_fill(c[k], c["text"], pressed=True) != c[k]


def test_key_colours_are_distinct_in_every_theme():
    for name, c in G.THEME_COLORS.items():
        assert len({c["key"], c["fn"], c["ctrl"], c["accent"]}) == 4, name


# ---- fonts -------------------------------------------------------------------------------
def test_pick_family_prefers_in_order_and_falls_back_to_none():
    assert U.pick_family("win32", ["Cambria Math", "Segoe UI Symbol"], "key") == "Segoe UI Symbol"
    assert U.pick_family("win32", ["Cambria Math"], "key") == "Cambria Math"
    assert U.pick_family("darwin", ["Apple Symbols", "Arial"], "key") == "Apple Symbols"
    assert U.pick_family("linux", ["DejaVu Sans"], "ui") == "DejaVu Sans"
    assert U.pick_family("linux", ["Comic Sans"], "ui") is None
    assert U.pick_family("linux", ["dejavu sans"], "key") == "dejavu sans"        # case-insensitive


# ---- the next key's state ---------------------------------------------------------------
def test_next_state_cases():
    assert EN.next_state("") == EN.NEXT_IDLE
    assert EN.next_state(")/()") == EN.NEXT_BOX          # an empty box waits ahead
    assert EN.next_state("2)") == EN.NEXT_OUT            # inside a box with something in it
    assert EN.next_state("abc") == EN.NEXT_IDLE
    assert EN.next_state("\nmore") == EN.NEXT_IDLE
    assert EN.next_state("→∞ x", True) == EN.NEXT_BOX


def ctl(mode):
    doc = FakeDoc()
    c = Controller(doc, Settings(mode=mode))
    return c, doc


def press_label(c, label):
    for _, row in enumerate(c.rows()):
        for cell in row:
            if cell.label == label:
                c.press(cell)
                return
    raise KeyError(label)


def test_controller_next_lights_up_for_a_fraction_in_word_and_goes_idle():
    c, doc = ctl("word")
    assert c.next_state() == EN.NEXT_IDLE
    press_label(c, "a/b")
    assert c.next_state() == EN.NEXT_OUT or c.next_state() == EN.NEXT_BOX
    assert c.next_state() != EN.NEXT_IDLE
    for _ in range(4):
        c.typer.next()
    assert c.next_state() == EN.NEXT_IDLE


def test_controller_next_shows_script_suffix_in_plain_text():
    c, doc = ctl("plain")
    assert c.next_suffix() == ""
    press_label(c, "xⁿ")
    assert c.next_suffix() == " ⁿ" and c.next_state() == EN.NEXT_OUT
    c.typer.next()
    assert c.next_suffix() == "" and c.next_state() == EN.NEXT_IDLE
    press_label(c, "xₙ")
    assert c.next_suffix() == " ₙ"


def test_controller_next_state_in_latex_mode():
    c, doc = ctl("latex")
    press_label(c, "a/b")
    assert c.next_state() != EN.NEXT_IDLE


@pytest.mark.skipif(not oracle.HAVE, reason="Java oracle not built")
def test_next_state_matches_android():
    rnd = random.Random(11)
    alphabet = list("()[]{}|‖⌊⌋⟨⟩┤&@¦,/∣→∞ ∂ⅆdx12a;\n") + ["■(", "_(", "^("]
    lines = []
    for _ in range(3000):
        text = rnd.random() < 0.5
        s = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 12)))
        lines.append(("1" if text else "0") + "\t" + s.replace("\n", " ") if rnd.random() < 0.9
                     else ("1" if text else "0") + "\t" + s.split("\n")[0])
    got = oracle.server("NextStateServer", lines)
    for ln, g in zip(lines, got):
        text, after = ln.split("\t", 1)
        assert EN.next_state(after, text == "1") == int(g), ln


# ---- the async sender --------------------------------------------------------------------
def test_async_sender_keeps_order_and_flushes():
    doc = FakeDoc()
    a = AsyncSender(doc)
    for i in range(200):
        a.text(str(i % 10))
        if i % 7 == 0:
            a.key("left", 1)
    assert a.flush(5)
    assert len(doc.log) == 200 + 29
    assert doc.log[0] == ("text", "0") and doc.log[1] == ("key", "left", 1)
    assert not a.errors
    a.close()


def test_async_sender_does_not_block_the_caller():
    gate = threading.Event()

    class Slow:
        busy_until = 0.0
        def text(self, s):
            gate.wait(2)
    a = AsyncSender(Slow())
    t0 = time.time()
    a.text("x")
    assert time.time() - t0 < 0.5                      # returned at once while the send waits
    assert a.busy_until > time.monotonic()             # the key watcher must ignore the pending send
    gate.set()
    assert a.flush(3)
    a.close()


def test_async_sender_survives_a_failing_send_and_missing_methods():
    class Bad:
        def text(self, s):
            raise RuntimeError("blocked")
    a = AsyncSender(Bad())
    a.text("a"); a.equation_build(); a.text("b")
    assert a.flush(3) and len(a.errors) == 2
    a.close()


def test_controller_with_async_sender_types_the_same_text():
    doc = FakeDoc()
    a = AsyncSender(doc)
    c = Controller(a, Settings(mode="word"))
    press_label(c, "a/b")
    assert a.flush(3)
    doc.text("1")                                      # typed on the physical keyboard
    c.typer.eq.saw_text("1")
    c.typer.next()
    assert a.flush(3)
    assert doc.value == "(1)/()" and doc.after == ")"
    a.close()


# ------------------------------------------------------------------ review: badge, screen, top bar

def _contrast(a, b):
    def lum(h):
        r, g, b_ = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b_)
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_layer_legend_colour_is_readable_on_every_key_colour():
    from equatype_desktop import grid as G
    for theme, c in G.THEME_COLORS.items():
        for bg in ("key", "fn", "ctrl"):
            assert _contrast(c["legend"], c[bg]) >= 4.3, (theme, bg)


def test_badge_never_touches_the_label():
    """Worst cases from the screenshots: a narrow number-row key at Small and a wide label at
    Large. Text sizes are generous estimates (pixels) of the real fonts."""
    from equatype_desktop import ui_layout as U
    for height, key_w, badge, label in (("small", 35, (16, 10), (10, 17)), ("small", 56, (16, 10), (24, 17)),
                                        ("medium", 45, (18, 11), (12, 20)), ("large", 56, (20, 13), (16, 24)),
                                        ("large", 90, (20, 13), (60, 24))):
        m = U.Metrics(height)
        rect = (0, 0, key_w, m.key_h)
        assert U.badge_clear(rect, m, badge, label, m.badge_dy), (height, key_w)
        assert not U.badge_clear(rect, m, (key_w, 30), label, 0)       # the check does catch overlaps


def test_window_is_clamped_above_the_taskbar_and_dock():
    from equatype_desktop import ui_layout as U
    for plat, reserve in (("win32", 50), ("darwin", 90), ("linux", 40)):
        x, y = U.clamp_position(80, 10000, 860, 580, 1920, 1080, plat)
        assert y + 580 <= 1080 - reserve and x == 80, plat
    assert U.clamp_position(5000, -50, 860, 400, 1920, 1080, "darwin") == (1920 - 868, 25)


def test_top_bar_hides_hint_then_title_before_anything_overlaps():
    from equatype_desktop import ui_layout as U
    chips = [90, 60, 55, 60, 80, 70]
    assert U.fit_top_bar(chips, 100, 120, 900, 8, 5) == (True, True, True)
    assert U.fit_top_bar(chips, 100, 120, 600, 8, 5) == (True, False, True)
    assert U.fit_top_bar(chips, 100, 120, 500, 8, 5)[:2] == (False, False)
    assert U.fit_top_bar(chips, 100, 120, 400, 8, 5)[2] is False


def test_min_width_grows_with_key_size():
    from equatype_desktop import ui_layout as U
    assert U.Metrics("small").min_width < U.Metrics("medium").min_width < U.Metrics("large").min_width


def test_legend_follows_second_and_only_names_the_sign_typed():
    from equatype_desktop import grid as G
    from equatype_desktop.controller import Controller, NullSender
    from equatype_desktop.settings import Settings
    ctl = Controller(NullSender(), Settings())
    ctl.make_layer(suppressing=True)
    ctl.layer.toggle()
    plus = next(c for p, c in G.all_cells() if c.action == G.TEXT and c.key and c.key.out == "+")
    assert ctl.legend_for(plus) == ""                  # + is not on the layer (±, its 2nd, is)
    ctl.second = True
    assert ctl.legend_for(plus) == "⇧M"


def test_window_stays_on_its_own_monitor():
    """Cycle-2 review: the clamp used the primary screen only, so a window on a second monitor
    (even one left of the main one, at negative x) was pulled back on every page change."""
    from equatype_desktop import ui_layout as U
    left = (-1920, 0, 0, 1040)                   # a monitor left of the main one, taskbar at 1040
    main = (0, 0, 1920, 1040)
    assert U.pick_area([main, left], -1500, 200, 860, 400) == left
    assert U.clamp_in_area(-1500, 200, 860, 400, left, 32) == (-1500, 200)
    # off the bottom of that monitor: moved up above its taskbar, not over to the main screen
    x, y = U.clamp_in_area(-1500, 900, 860, 400, left, 45)
    assert x == -1500 and y + 45 + 400 <= 1040
    # a saved position from a monitor that is gone: the nearest monitor takes it
    gone = U.pick_area([main], 3000, 200, 860, 400)
    assert gone == main and U.clamp_in_area(3000, 200, 860, 400, gone, 32)[0] == 1920 - 860


def test_fallback_clamp_scales_the_taskbar_with_dpi():
    from equatype_desktop import ui_layout as U
    _, y1 = U.clamp_position(80, 10000, 860, 580, 1920, 1080, "win32", 1.0)
    _, y15 = U.clamp_position(80, 10000, 860, 580, 1920, 1080, "win32", 1.5)
    assert y1 - y15 == (50 + 32) * 0.5          # 150 %: taskbar 75 px and title bar 48 px


def test_growing_only_moves_the_window_up():
    from equatype_desktop import ui_layout as U
    assert U.grow_only((-1500, 300), (0, 200)) == (-1500, 200)
    assert U.grow_only((-1500, 300), (0, 600)) == (-1500, 300)


def test_geometry_position_parsing():
    from equatype_desktop import ui_layout as U
    assert U.parse_geometry_pos("860x400+-1500+200") == (-1500, 200)
    assert U.parse_geometry_pos("860x400+80+600") == (80, 600)
    assert U.parse_geometry_pos("860x400") is None


def test_mac_screen_frames_become_top_left_areas():
    from equatype_desktop import screens as SC
    # main 1440x900 with a 25 px menu bar and a 70 px Dock; a second screen above it
    frames = [((0, 70, 1440, 805), (0, 0, 1440, 900)),
              ((0, 900, 1920, 1055), (0, 900, 1920, 1080))]
    assert SC.mac_areas_from_frames(frames) == [(0, 25, 1440, 830), (0, -1055, 1920, 0)]


def test_drag_can_reach_a_monitor_left_of_the_main_one():
    from equatype_desktop import grid as G
    x, y = G.drag_position((100, 200), (500, 500), (-1000, 500), screen=(-1920, 0, 1920, 1080))
    assert x == -1400
    x, _ = G.drag_position((100, 200), (500, 500), (-1000, 500), screen=(1920, 1080))
    assert x == 60 - 400                         # old two-number form: primary screen only


# ---- starting width (S6 review) ---------------------------------------------------------------
def test_fit_width_saved_width_is_kept_inside_minimum_and_monitor():
    assert U.fit_width(860, 640, 1920) == 860
    assert U.fit_width(520, 760, 1920) == 760          # saved at size S, now size L: too narrow
    assert U.fit_width(5000, 640, 1366) == 1366        # saved on a big monitor, now a laptop
    assert U.fit_width(5000, 760, 700) == 760          # monitor narrower than the minimum: minimum wins
    assert U.fit_width(860, 640, None) == 860          # monitor unknown: unchanged


def test_in_own_window_uses_the_measured_title_bar():
    rect = (100, 200, 800, 300)                       # content below a title bar
    assert U.in_own_window(rect, 32, 150, 180)        # on the title bar
    assert not U.in_own_window(rect, 32, 150, 160)    # in Word, above the title bar: not ours
    assert U.in_own_window(rect, 48, 150, 160)        # a taller title bar (150 % scale) is ours
    assert not U.in_own_window(rect, 32, 99, 250) and not U.in_own_window(rect, 32, 900, 250)
    assert U.in_own_window(rect, 32, 150, 499) and not U.in_own_window(rect, 32, 150, 500)
