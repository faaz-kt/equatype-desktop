"""Plain script mode retypes a physical key (x, xⁿ, 2 -> x²) with a Backspace and the raised
character. The Backspace must not reach the document before the key's own character: on a
busy Windows machine it did (the injection test caught x² arriving as ²2, ∫₀¹ as ∫¹1). With
the key watcher running, the fix now waits until the key is released.

These tests model the document the way the OS behaves in the bad case: the physical
character lands in the document late, only by the time its key is released."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from equatype_desktop import output as O                     # noqa: E402
from equatype_desktop.typer import Typer                     # noqa: E402
from tests.fakes import FakeDoc                              # noqa: E402
from tests.inject.scenarios import find                      # noqa: E402


class K:
    def __init__(self, char=None, name=None, vk=None):
        self.char, self.name, self.vk = char, name, vk


def plain_power(defer=True):
    doc = FakeDoc()
    ty = Typer(doc, "plain")
    ty.set_defer_fixes(defer)
    ty.press(find("x", "123"))
    ty.press(find("xⁿ", "123"))
    return doc, ty


def test_old_behaviour_loses_the_race():
    """Without waiting, a Backspace sent before the late '2' lands deletes the x: ²2."""
    doc, ty = plain_power(defer=False)
    ty.saw_text("2")                 # the watcher saw the key ...
    doc.text("2")                    # ... but its character reached the document only now
    assert doc.value == "²2"


def test_fix_waits_for_release():
    doc, ty = plain_power()
    ty.saw_text("2")
    assert doc.value == "x"          # nothing sent while the key is down
    assert ty.eq.before == "x²"      # the picture already shows the result
    doc.text("2")                    # the key's character arrives
    ty.flush_fixes()                 # the key is up
    assert doc.value == "x²"


def test_rollover_two_keys_down_at_once():
    doc, ty = plain_power()
    ty.saw_text("2")
    ty.saw_text("3")                 # 3 pressed before 2 was released
    doc.text("23")
    ty.flush_fixes()
    assert doc.value == "x²³" and ty.eq.before == "x²³"


def test_unmapped_key_after_a_waiting_fix_is_counted():
    doc, ty = plain_power()
    ty.saw_text("2")
    ty.saw_text(" ")                 # a space ends the power, typed before 2 was let go
    doc.text("2 ")
    ty.flush_fixes()
    assert doc.value == "x² "


def test_physical_backspace_cancels_the_last_waiting_fix():
    doc, ty = plain_power()
    ty.saw_text("2")
    doc.text("2")
    doc.key("backspace")
    ty.saw_backspace()
    ty.flush_fixes()
    assert doc.value == "x" and ty.eq.before == "x"


def test_arrow_before_release_keeps_the_raw_character():
    doc, ty = plain_power()
    ty.saw_text("2")
    doc.text("2")
    ty.saw_left()                    # the cursor moved: too late to fix safely
    ty.flush_fixes()
    assert doc.value == "x2" and ty.eq.before + ty.eq.after == "x2"


def test_on_screen_key_sends_the_waiting_fix_first():
    doc, ty = plain_power()
    ty.saw_text("2")
    doc.text("2")
    ty.press(find("+", "123"))
    assert doc.value.startswith("x²")


def test_observer_sends_the_fix_on_release():
    doc, ty = plain_power(defer=False)
    ob = O.Observer(ty, None)
    ob.start_worker()                # turns waiting on
    try:
        two = K(char="2", vk=0x32)
        ob.on_press(two)
        ob.flush()
        assert doc.value == "x"
        doc.text("2")                # the character lands late
        ob.on_release(two)
        ob.flush()
        assert doc.value == "x²"
    finally:
        ob.stop()


def test_observer_release_seen_with_another_character():
    """Shift let go before the key: press says '@'-like, release says '2'. Same key (vk)."""
    doc, ty = plain_power(defer=False)
    ob = O.Observer(ty, None)
    ob.start_worker()
    try:
        ob.on_press(K(char="2", vk=0x32))
        ob.flush()
        doc.text("2")
        ob.on_release(K(char="@", vk=0x32))
        ob.flush()
        assert doc.value == "x²"
    finally:
        ob.stop()


def test_observer_missed_release_still_sends_after_a_while():
    doc, ty = plain_power(defer=False)
    ob = O.Observer(ty, None)
    ob.STALE = 0.1
    ob.start_worker()
    try:
        ob.on_press(K(char="2", vk=0x32))
        doc.text("2")
        t0 = time.time()
        while doc.value != "x²" and time.time() - t0 < 3:
            time.sleep(0.05)
        assert doc.value == "x²"
    finally:
        ob.stop()


def test_word_mode_is_unchanged():
    doc = FakeDoc()
    ty = Typer(doc, "word")
    ty.set_defer_fixes(True)
    ty.saw_text("2")
    assert doc.log == [] and ty.eq.before == "2" and not ty.has_fixes()
