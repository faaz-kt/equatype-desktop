# Independent code review

## Medium

### Windows: lost modifier releases can leave the layer permanently bypassed

**Location:** `equatype_desktop/layer_hook.py:55-74, 200-212`; `equatype_desktop/layer.py:168-170`

**Failure scenario:** If Windows does not deliver a modifier key-up (for example, a keyboard is disconnected or a session is interrupted while Ctrl is held), `WinTranslator.mods` retains that modifier. `LayerHook.win_filter` never calls the existing `forget_stuck` helper, so later mapped keys are treated as shortcuts and passed through as ordinary letters for the rest of the session.

**Suggested fix:** Reconcile tracked modifiers with `GetAsyncKeyState` after focus/session recovery or periodically while the hook runs, and call `forget_stuck` for modifiers no longer physically down.

### macOS: configured Ctrl hold key leaks through the event tap

**Location:** `equatype_desktop/layer_hook.py:238-244`; `equatype_desktop/layer.py:76-83, 159-170`; `equatype_desktop/settings.py:40-42`

**Failure scenario:** If `layer_hold` is set to `ctrl_r`, `LayerCore` reports the hold-key event as swallowed, but `mac_intercept` always returns modifier-change events to macOS. Ctrl therefore remains held in the target application while mapped signs are typed; the target may interpret output as a Ctrl-modified action rather than plain text.

**Suggested fix:** Do not enable a modifier hold key on macOS; validate or disable `ctrl_r` there and provide a clear status message, or use a hold key that can actually be suppressed by the event tap.

## Low

### README PyInstaller command does not provide an entry-point script

**Location:** `README.md:159-164`

**Failure scenario:** Following the documented build command passes `-m equatype_desktop` to PyInstaller. `-m` is its manifest option, not Python's module-launch option, and no script is supplied, so the documented packaging command fails instead of producing an app.

**Suggested fix:** Document `pyinstaller --noconsole --name EquaTypeDesktop run_equatype.py` (or the supported `pyinstaller equatype_desktop.spec` build).

### README says the GUI smoke test types into Word, but it uses a fake document

**Location:** `README.md:147`; `tests/test_gui_smoke.py:48-52`

**Failure scenario:** A reader can reasonably conclude that CI verifies live equation entry into Microsoft Word. The GUI test constructs `FakeDoc` as its sender; it tests the real Tk window and controller, not Word or Word's equation parser.

**Suggested fix:** Describe this as GUI/controller smoke coverage using a fake document, and state separately that live Word behavior is not covered.
