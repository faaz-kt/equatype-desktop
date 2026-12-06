# EquaType Desktop

> This is the **Windows and Mac** version of EquaType, a maths keyboard that types equations into Microsoft Word (and plain Unicode or LaTeX everywhere else).
> **Download:** see the [latest preview release](https://github.com/faaz-kt/equatype-desktop/releases/tag/preview).

## Quick guide (Windows and Mac)

1. Install Python 3.11 or newer from python.org (Windows: tick "Add python.exe to PATH" and keep tcl/tk ticked).
2. Open a terminal in this folder and run: `pip install "pynput>=1.7.6"`
3. Start it: `python -m equatype_desktop` (Windows, if `python` is not found: `py -m equatype_desktop`). A small keyboard window appears.
4. **Mac only:** System Settings → Privacy & Security → **Accessibility** and **Input Monitoring**: add the program you started it from (Terminal or PyCharm), switch it on, then restart that program.
5. In Word press **Alt + =** (Mac: **Ctrl + =**) to start an equation, then tap keys in the window. **next ⇥** jumps to the next box.
6. Or type with your own keyboard: **Ctrl + Shift + Y** (Mac: Control, not Cmd) turns the maths layer on: **a** gives α, **p** gives π, **Shift + s** gives ∑, **]** is next box.
7. **Turn it off:** press **Ctrl + Shift + Y** again. Off is the default at start. Turn it off before a password or a terminal. Ctrl/Alt/Cmd shortcuts are never touched.
8. Every layer key is listed in [CHEATSHEET.md](CHEATSHEET.md). To stop the app, close its window.
9. No installer or no Python? See section 1 below.
10. Nobody has tried this in real Word or on a real Mac yet (see the next section). Please open an issue and say what you see.

## What has and has not been checked

Checked by automated tests (326 pass on Linux with Python 3.13 and the Java oracle built; 2 skip
because tkinter and a desktop are missing in that box): every key's output against the Android
code, the "next" logic, plain-text and LaTeX output, 41 real Word problems typed key by key into a
**fake** text box, random key sequences, the layer logic, settings, and the window's geometry.
On GitHub runners (Windows, macOS, Linux) the window opened and pressed every key, and real `pynput`
typed into a real Tk text box.

**Not checked by a person, or at all:**
- Typing into real Word, PowerPoint or OneNote, on Windows or on a Mac (only a fake text box and a
  Tk text box were used). That includes the Alt + = / Ctrl + = / build shortcuts.
- Anything on a real Mac: the Accessibility and Input Monitoring steps, hiding letters while the
  layer is on, the window staying out of Word's focus, Intel Macs, the unsigned app's first start.
- Whether the window keeps the focus off Word on real Windows, several monitors, 125–150 % scaling.
- Password fields and terminals (documented: turn the layer off; not detected by the app).


## About the app

A floating on-screen maths keyboard for **Windows and Mac**, ported from the Android app
EquaType. You tap a key (an integral, a fraction, a matrix…) and it types the maths into
whatever you are using:

- **In Microsoft Word / PowerPoint / OneNote** it types Word's equation text (the "linear
  format"), and Word turns it into a real, properly drawn equation.
- **Everywhere else** (Notepad, Google Docs in the browser, web chat apps…) it types plain
  Unicode such as x², ∫₀¹ x² dx, [[1,2],[3,4]].
- **LaTeX mode** types LaTeX (`\frac{1}{2}`, `\int_{0}^{1}`) for Overleaf, Notion, Obsidian…

The mode button in the window cycles **Auto → Word → Plain → LaTeX**. Auto looks at which program
is in front: Word, PowerPoint and OneNote get Word equations, everything else gets plain text.
Auto never picks LaTeX; choose that one yourself.

Your normal keyboard still types the letters and numbers. EquaType Desktop only adds the maths
keys, and it watches what you type so the **next** key knows where to jump.

## 1. Download the app (no Python needed)

Open the [preview release](https://github.com/faaz-kt/equatype-desktop/releases/tag/preview) and
download the zip for your computer. It is built by the `build.yml` workflow on every change and has never been run by a person. The apps are not signed (that costs money every year), so Windows and
macOS warn you the first time. That is expected.

**Windows** (`EquaType-windows.zip`)

1. Right-click the zip → **Extract All** → Extract. (Running it from inside the zip also works,
   but extracting is safer.)
2. Double-click **EquaType.exe**. It takes a few seconds to start the first time.
3. If a blue box says *"Windows protected your PC"*, click **More info**, then **Run anyway**.
4. Nothing is installed. Your settings are kept in `%APPDATA%\EquaTypeDesktop`. To remove
   EquaType, delete the exe and that folder.

**Mac**: there are two zips. Apple menu → **About This Mac**: if it says **Chip: Apple M…**,
download `EquaType-mac-apple-silicon.zip`; if it says **Processor: Intel**, download
`EquaType-mac-intel.zip`.

1. Double-click the zip to unpack it, then drag **EquaType.app** into your **Applications**
   folder.
2. Open it once: macOS says it cannot check the app for malicious software. Click **Done**
   (or **Cancel**), open **System Settings → Privacy & Security**, scroll down and click
   **Open Anyway** next to the EquaType message, then confirm. (On macOS 14 and older you can
   instead Control-click the app → **Open** → **Open**.)
3. Give it the two permissions it needs to press keys and see your typing: **System Settings →
   Privacy & Security → Accessibility**, then **Input Monitoring**. In each list click **+**,
   pick **EquaType** from Applications and switch it on. Then quit EquaType (click the red close
   button on its window, or right-click EquaType in the Dock → **Quit**; Cmd + Q would quit
   whichever app is in front, because EquaType never takes the focus) and open it again. Until you do this it types nothing; the line at the bottom
   of its window reminds you.
4. In **Auto** mode macOS may (rarely) ask *"EquaType wants access to control System Events"*.
   Click **Allow**: that is its backup way of seeing whether Word is in front. If you click Don't Allow, pick
   **Word** or **Plain** with the mode button yourself.
5. After downloading a newer version, remove the old EquaType from both permission lists
   (select it, click **−**) and add the new one, or the permissions will not work.

## 2. Run from Python (to work on the code)

1. Install **Python 3.11 or newer** from python.org. On Windows, tick *"Add python.exe to PATH"*,
   and keep the *tcl/tk* option ticked (it is needed for the window). On a Mac, use the
   installer from python.org (Homebrew's Python needs `brew install python-tk` as well).
2. Install the one extra library: open a terminal in this folder and run

       pip install "pynput>=1.7.6"

   (`pynput` is what presses keys for you and notices the keys you press.)

**In PyCharm:** File → Open → pick this folder. Settings → Project → Python
Interpreter → `+` → search `pynput` → Install. Then right-click `run_equatype.py` → Run
'run_equatype', or use the terminal at the bottom.

Then start it. From this folder:

    python -m equatype_desktop

On a Mac, give the program you start it from (Terminal, PyCharm or Python) the Accessibility
and Input Monitoring permissions as in step 3 above.

A small keyboard window appears and stays on top. Click inside your Word document first, then
tap keys on the keyboard window. It should **not** take over the cursor from Word.

## 3. Using it in Word

1. In Word: Insert → Equation (or **Alt + =** on Windows, **Ctrl + =** on a Mac).
2. Tap a template key, for example the fraction **a/b**. The cursor lands in the first box.
3. Type the top with your normal keyboard, tap **next ⇥** to jump to the bottom, type it.
4. **next ⇥** again steps out of the box, one level each time, like the arrow keys.
5. Tap **2nd** and the keys that have a second function change their label to it; the next key
   you tap types that second function, then 2nd switches off by itself.

If something goes odd (you clicked somewhere with the mouse, for example), press the reset
button in the window. Clicking in your document with the mouse also resets it by itself.

### Typing maths with your own keyboard (the Σ layer)

Press **Ctrl + Shift + Y** (on a Mac too: Control, not Cmd), or click **Σ Layer** in the
window, to turn the maths layer on. While it is on, each letter key types one maths sign:
**a** → α, **p** → π, **i** → ∫, **s** → σ. Hold **Shift** for the second sign on the key
(**Shift + s** → ∑), and press **]** to jump to the next box. While the cursor is inside a
template, **Tab** jumps to the next box too (elsewhere it stays a normal Tab). Digits,
+ − = ( ) . , / and every Ctrl, Alt/Option or Cmd shortcut work as usual. The on-screen keys
show the matching physical key in a small blue corner label, and
[CHEATSHEET.md](CHEATSHEET.md) has the full list. Press **Ctrl + Shift + Y** again to type
normal letters.

- The layer is always off when EquaType starts, and the window's status line says when it is on.
- It works in **every** program, not only Word, so turn it off before you type a chat message
  or a password.
- Ctrl + Shift + Y belongs to EquaType while it is running (whether the layer is on or off),
  so that shortcut no longer reaches other programs.

## 4. The pages and extras

Nine tabs along the top: **123**, **f(x)**, **∫ d/dx**, **[ ] Aᵀ**, **αβ**, **≤ ∈ ∀**, **m/s²**
(physics), **H₂O** (chemistry) and **πr²** (ready-made formulas).

- **Matrix of any size:** on the matrix page tap **m×n…**. Pick the brackets in the top row
  (`[ ]`, `( )`, `| |` for a determinant, or an augmented matrix `[A∣b]` / `[A∣B]`), then tap a
  size. The top-left key is the general m×n matrix with dots. After you tap one you are back on
  the matrix page. Then fill it in with **next ⇥**.
- **Formulas (πr²):** the chips along the top pick a group (Calc, Algebra, Lin alg, Trig,
  Physics, Chem). Tap a formula and it types in the current mode (Word, plain or LaTeX).
  **★** is *My formulas*: type something, tap **★ Save**, and it is kept (up to 7, between
  sessions). Tap a saved one to type it; **hold it for about 0.6 seconds to remove it**, and
  **↶ Undo** brings the last removed one back. **Recent** lists what you used last.
- **Chemistry:** on the **H₂O** page digits become subscripts by themselves after an element or
  bracket (H then 2 gives H₂). Turn **2nd** on before a digit to get a plain digit instead. This
  only works for digits you tap in the window, not for digits typed on the physical keyboard.
- **Units strip:** after a number on the **m/s²** page (or after "v = 9.8" on the 123 page) a row
  of unit buttons appears above the keys. Tap one to type it (in Word it is typed upright). The
  **✕** hides the strip until your next number. The **units** button in the top row turns the
  strip off for good.
- **+ Eq** starts a new equation: **Alt + =** on Windows, **Ctrl + =** on a Mac
  (Ctrl + Option + = in Mac PowerPoint). In LaTeX mode it types `$$` with the cursor between
  the two signs.
- **build** turns the equation you are typing into a built-up one, with Microsoft's shortcut for
  "linear to professional" (inside an equation): **Ctrl + =** in Windows Word, **Ctrl + Alt + =** in Windows
  PowerPoint, **Cmd + =** in Mac Word, **Cmd + Option + =** in Mac PowerPoint. After it the
  keyboard forgets its picture of the equation, so **next ⇥** starts afresh. In LaTeX mode it
  types `$$$$` with the cursor in the middle. It does nothing in plain mode.
- These shortcuts assume = is a key of its own (US/UK layouts). On a layout where = needs Shift
  (German, French…), press Alt + = (or Word's Insert → Equation) yourself.

### Moving the window

Drag the grey **"⋮⋮ EquaType · drag here to move"** strip at the very top. That strip never
takes the cursor out of your document. **Do not drag the normal title bar** (the bar with the
program name and the close button): on some systems clicking it makes the window take the
focus, and your next key would then go to the keyboard window instead of Word. We kept the
normal title bar because removing it (a window with no frame) was not something we could
check on Windows, Mac and Linux, so it stays until someone has tried it on each.

You can also drag the window's left or right edge to make it wider or narrower.

### The buttons in the top bar

- **Auto · Word / Word / Plain / LaTeX**: the output mode (tap to cycle).
- **Size S / M / L**: key size (tap to cycle). The window never takes the focus from your
  document, so use this button rather than a keyboard shortcut.
- **Light / Dark / Amoled**: colours.
- **Units ✓**: the units strip on or off.
- **Σ Layer**: the maths layer (same as Ctrl + Shift + Y).
- **↺ Reset**: forget the equation being typed (use it when **next ⇥** goes to the wrong place).

In a very narrow window the buttons shorten to **A·Word**, **M**, **U ✓**, **Σ**, **↺**.

### Where settings are saved

Size, colours, mode, page, window position and width, ★ My formulas and Recent are saved when
you close the window, in `%APPDATA%\EquaTypeDesktop\settings.json` on Windows and
`~/Library/Application Support/EquaTypeDesktop/settings.json` on a Mac. Delete that file to go
back to the defaults. If EquaType ever fails to start, it shows the error and saves it as
`crash.log` in the same folder. In `settings.json` you can also change the layer hotkey
(`"layer_toggle"`, for example `"ctrl+shift+f9"`; Alt is not allowed), switch off Tab = next
(`"layer_tab_next": false`), and on Windows only add a hold-to-use key (`"layer_hold"`:
`"ctrl_r"`, `"caps_lock"` or `"menu"`; ignored on a Mac): the layer is on only while you hold it.

## Known limits

- It keeps its own picture of the equation you are typing, because a desktop program cannot
  read the text next to the cursor the way the Android keyboard can. If you edit with the mouse
  or shortcuts (Ctrl + V, Ctrl + Z…) it forgets and starts afresh. Typing, Backspace, Delete
  and the arrow keys are followed correctly.
- In plain-text mode, inside a power or subscript, a number you type on the physical keyboard
  is swapped for its raised form a moment later (you may see it flicker).
- Not copied from the Android app: typing a name like "alpha" to get its symbol, and the letters
  / ?123 pages (use your physical keyboard for letters).
- Chemistry subscripts and the plain-text raised numbers only work for keys tapped in the window
  (the plain-text raised numbers also fix themselves for physical digits, chemistry does not).
- Word's Math AutoCorrect (typing `\alpha` then a space to get α) changes the text behind the
  keyboard's back; when it sees that happen it forgets its picture, so **next ⇥** starts afresh.
- When another program comes to the front, the maths layer switches itself off.
- Word in a web browser counts as "everything else" in Auto mode: choose **Word** yourself there.
- If Word runs "as administrator", EquaType must be started the same way, or Windows stops it
  from typing into Word.
- On Linux the maths layer cannot hide a key: the letter appears and is replaced a moment later.
- Untested by a person so far (please report what you see): see "What has and has not been
  checked" at the top.
- On a Mac, the key-watching library (pynput) has a known rare crash on some newer macOS
  versions, sometimes set off by Caps Lock. If EquaType closes by itself, note what you
  pressed and report it; `crash.log` (see "Where settings are saved") may say more.
- On Windows one dropped character was seen once in an automated run and not reproduced in 300
  later runs; the cause is unknown. If a character goes missing, press reset.

## Tests

    pip install pytest
    python -m pytest -q tests

Many tests were also checked against the real Android code with Java; that part needs the private Android source, so here those tests are skipped (and say so). Everything else runs. `test_gui_smoke.py` needs tkinter and `test_inject.py` needs `EQUATYPE_INJECT=1`,
pynput and a desktop; otherwise they skip.

What the tests cover:

| Test file | What it checks |
|---|---|
| `test_keys_vs_android.py` | every key on the 8 maths pages: label, output, 2nd output and plain-text output equal the Android app's |
| `test_problems.py` | the 41 real Word problems (quadratic formula to Schrödinger) typed key by key |
| `test_engine.py`, `test_oracle_large.py` | the **next** logic against the Java code on hundreds of thousands of states |
| `test_textmode.py` | plain-text output against the Java code |
| `test_typer.py`, `test_output.py` | end-to-end typing into a fake text box; the key sender with a fake `pynput` |
| `test_integration_features.py` | formulas (every group, ★ save / remove / undo, saved between sessions), the matrix picker, chemistry digits, the units strip, LaTeX mode, the build key, dragging, settings: all through the same controller the window uses |
| `test_gui_smoke.py` | opens the real window and presses every key of every page in Word, plain and LaTeX mode, into a fake text box (real Word is not covered by any test); the formulas chips; the picker; the units strip; the long-press remove; the drag handle (needs tkinter, so it runs on the Windows, Mac and Linux GitHub runners, not in every dev setup) |
| `test_fuzz.py`, `fuzz.py` | random key sequences (millions) check the model never drifts from the text |
| `test_pages_vs_java.py`, `test_port_vs_java.py`, `test_typer_ports.py` | the pages, formulas, matrix picker, units and LaTeX against the Java code, and typing them end to end |
| `test_grid_settings.py`, `test_ui_pure.py` | settings load/save, the window's grid, sizes, colours and next-key state, without Tk |
| `test_inject.py` | real `pynput` typing into a real Tk text box (only with `EQUATYPE_INJECT=1`; this is what the GitHub injection workflow runs) |
| `test_docs.py` | this README starts with the 10-line quick start, says what is unverified, and names only files that exist |
| `test_repro.py` | one small test for each bug the fuzzer found |
| `test_layer.py` | the Σ layer: the key map, the hotkey, what is hidden and typed on Windows, Mac and Linux, Shift held for a second sign |
| `test_startup_safety.py` | starting without pynput fails soft; the saved window width is kept inside the minimum and the monitor (with a stand-in tkinter, so it runs without tkinter) |
| `test_desync.py` | every key or click whose effect on the text is uncertain resets the keyboard's picture of the equation |
| `test_fixes.py` | in plain mode a raised digit (x then 2 → x²) is fixed only once the key is released, so the fix can't overtake the key |

Bigger runs:

    python tests/fuzz.py 1000000 7          # 1,000,000 sequences per mode
    N=400000 python -m pytest -q tests/test_oracle_large.py

On GitHub, `.github/workflows/tests.yml` runs the tests on Windows, macOS and Linux for every
push to `main` (`typing.yml`, `screenshots.yml` and `build.yml` do
the injection test, screenshots and the app build).

## Building the app yourself

    pip install pyinstaller pynput
    pyinstaller equatype_desktop.spec

This makes `dist/EquaType.exe` on Windows and `dist/EquaType.app` on a Mac (for the kind of Mac
you build on). GitHub builds the same files for the release page.

## License

MIT, see [LICENSE](LICENSE).
