import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import grid as G, settings as S, layout as L
from equatype_desktop.controller import Controller
from tests.fakes import FakeDoc


def test_every_page_builds_with_number_row_rule():
    for p, name in enumerate(G.PAGE_NAMES):
        rows = G.build(p)
        acts = [c.action for c in rows[-1]]
        assert acts[0] == G.NEWEQ and G.NEXT in acts and G.BUILD in acts and G.SECOND in acts
        assert (len(rows[0]) == 14) == G.has_number_row(p)
        assert all(c.weight > 0 and c.label for r in rows for c in r)


def test_second_label_shows_alt():
    c = next(c for _, c in G.all_cells() if c.label == "x²")
    assert G.display_label(c, False) == "x²" and G.display_label(c, True) == "x³"


def test_heights_and_themes_complete():
    assert set(G.KEY_HEIGHT) == set(S.HEIGHTS) == set(G.FONT_SIZE)
    assert set(G.THEME_COLORS) == set(S.THEMES)
    need = {"bg", "key", "fn", "ctrl", "accent", "text", "accent_text", "press", "hint", "shadow", "pop", "legend"}
    assert all(set(v) == need for v in G.THEME_COLORS.values())


def test_settings_roundtrip_and_bad_files(tmp_path):
    p = str(tmp_path / "sub" / "settings.json")
    s = S.Settings(height="large", theme="amoled", mode="plain", layer_hold="ctrl_r", page=3, x=10, y=20)
    assert S.save(s, p)
    assert S.load(p) == s
    open(p, "w").write("{not json")
    assert S.load(p) == S.Settings()
    open(p, "w").write(json.dumps({"height": "huge", "theme": 5, "page": 99, "x": "a", "evil": 1}))
    d = S.load(p)
    assert (d.height, d.theme, d.page, d.x) == ("medium", "light", 0, None)
    open(p, "w").write("[1,2]")
    assert S.load(p) == S.Settings()
    assert S.load(str(tmp_path / "missing.json")) == S.Settings()


def test_save_failure_does_not_raise(tmp_path):
    f = tmp_path / "file"; f.write_text("x")
    assert S.save(S.Settings(), str(f / "x" / "settings.json")) is False


def test_config_dir_per_platform():
    assert S.config_dir("win32", {"APPDATA": "C:/A"}).startswith("C:/A")
    assert "Application Support" in S.config_dir("darwin", {})
    assert S.config_dir("linux", {"XDG_CONFIG_HOME": "/x"}).startswith("/x")


def test_cycle():
    assert S.cycle("small", S.HEIGHTS) == "medium" and S.cycle("large", S.HEIGHTS) == "small"


def cell(label, page=None):
    for p, c in G.all_cells():
        if c.label == label and (page is None or p == page):
            return c
    raise KeyError(label)


def test_controller_second_applies_once():
    doc = FakeDoc(); c = Controller(doc, S.Settings(mode="word"))
    c.press(cell("2nd")); assert c.second
    c.press(cell("x²", 0)); c.press(cell("x²", 0))
    assert doc.value == "^(3)^(2)"


def test_controller_fraction_next_and_buttons():
    doc = FakeDoc(); c = Controller(doc, S.Settings(mode="word"))
    c.press(cell("a/b", 0))
    doc.text("1"); c.watcher_view.saw_text("1")
    c.press(cell("next ⇥"))
    doc.text("2"); c.watcher_view.saw_text("2")
    c.press(cell("next ⇥"))
    assert doc.value == "(1)/(2)"
    c.press(cell("⌫")); assert doc.value == "(1)/(2"
    c.press(cell("space")); c.press(cell("↵"))
    assert "\n" in doc.value


def test_auto_mode_follows_front_app_and_ignores_ourselves():
    doc = FakeDoc(); c = Controller(doc, S.Settings(mode="auto"))
    c.set_front("notepad.exe"); assert c.mode == "plain"
    c.set_front("python.exe"); assert c.mode == "plain"       # our own window: keep
    c.set_front("WINWORD.EXE"); assert c.mode == "word"
    c.set_front("python.exe"); assert c.mode == "word"


def test_fixed_mode_wins_over_the_front_app():
    doc = FakeDoc(); c = Controller(doc, S.Settings(mode="plain"))
    c.set_front("winword.exe"); assert c.mode == "plain"


def test_layer_settings_are_checked():
    s = S.Settings(layer_toggle="alt+m", layer_hold="x", layer_tab_next=0).validate()
    assert (s.layer_toggle, s.layer_hold, s.layer_tab_next) == ("ctrl+shift+y", "", False)
    s = S.Settings(layer_toggle="Shift+Ctrl+F9", layer_hold="caps_lock").validate()
    assert (s.layer_toggle, s.layer_hold) == ("ctrl+shift+f9", "caps_lock")


def test_new_equation_only_in_word():
    doc = FakeDoc(); c = Controller(doc, S.Settings(mode="plain"))
    c.press(cell("+ Eq")); assert ("equation_start",) not in doc.log
    c2 = Controller(doc, S.Settings(mode="word"))
    c2.press(cell("+ Eq")); assert ("equation_start",) in doc.log


def test_mode_change_resets_equation():
    doc = FakeDoc(); s = S.Settings(mode="word"); c = Controller(doc, s)
    c.press(cell("a/b", 0))
    s.mode = "plain"; c.refresh_mode()
    assert (c.typer.eq.before, c.typer.eq.after) == ("", "")


def test_every_key_every_page_runs_both_modes_and_second():
    for mode in ("word", "plain"):
        for second in (False, True):
            for p, cl in G.all_cells():
                doc = FakeDoc(); c = Controller(doc, S.Settings(mode=mode))
                c.second = second
                c.press(cl); c.press(cell("next ⇥")); c.press(cell("⌫"))
