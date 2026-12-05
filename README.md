# EquaType Desktop

> This is the **Windows and Mac** version of EquaType, a maths keyboard that types equations into Microsoft Word (and plain Unicode or LaTeX everywhere else).
> **Download:** see the [latest preview release](https://github.com/faaz-kt/equatype-desktop/releases/tag/preview).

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

> Honest status: the typing logic is tested a lot (see "Tests" below). The pieces that need a
> real screen have **not** been tried by a person yet: the window, real Word, and anything on a
> Mac. 

## 1. Install

1. Install **Python 3.11 or newer** from python.org. On Windows, tick *"Add python.exe to PATH"*,
   and keep the *tcl/tk* option ticked (it is needed for the window). On a Mac, use the
   installer from python.org (Homebrew's Python needs `brew install python-tk` as well).
2. Install the one extra library: open a terminal in this folder and run

       pip install pynput

   (`pynput` is what presses keys for you and notices the keys you press.)

**In PyCharm:** File → Open → pick this folder. Settings → Project → Python
Interpreter → `+` → search `pynput` → Install. Then right-click `equatype_desktop` → Run, or
use the terminal at the bottom.

## 2. Run

From this folder:

    python -m equatype_desktop

A small keyboard window appears and stays on top. Click inside your Word document first, then
tap keys on the keyboard window. It should **not** take over the cursor from Word.

## 3. Using it in Word

1. In Word: Insert → Equation (or **Alt + =** on Windows, **Ctrl + =** on a Mac).
2. Tap a template key, for example the fraction **a/b**. The cursor lands in the first box.
3. Type the top with your normal keyboard, tap **next ⇥** to jump to the bottom, type it.
4. **next ⇥** again steps out of the box, one level each time, like the arrow keys.
5. The keys with a small label in the corner have a second function (the **2nd** key).

If something goes odd (you clicked somewhere with the mouse, for example), press the reset
button in the window. Clicking in your document with the mouse also resets it by itself.

### Typing maths with your own keyboard (the Σ layer)

Press **Ctrl + Shift + Y** (or click **Σ Layer** in the window) to turn the maths layer on.
While it is on, each letter key types one maths sign: **a** → α, **p** → π, **i** → ∫,
**s** → σ. Hold **Shift** for the second sign on the key (**Shift + s** → ∑), and press **]** to
jump to the next box. Digits, + − = ( ) and every Ctrl or Cmd shortcut work as usual. The
on-screen keys show the matching physical key in a small blue corner label, and
[CHEATSHEET.md](CHEATSHEET.md) has the full list. Press **Ctrl + Shift + Y** again to type
normal letters.

### Mac: permissions (needed once)

macOS blocks programs from pressing keys or watching the keyboard until you allow it. Open
System Settings → Privacy & Security and add the program you run it from (Terminal, PyCharm,
or the Python app) under **Accessibility** and **Input Monitoring**. Then quit and start it
again.

## 4. The pages and extras

Tabs along the top: **123**, **f(x)**, **∫ d/dx**, **[ ] Aᵀ**, **αβ**, **≤ ∈ ∀**, **m/s²**
(physics), **H₂O** (chemistry) and **πr²** (ready-made formulas).

- **Matrix of any size:** on the matrix page tap **m×n…**. Pick the brackets in the top row
  (`[ ]`, `( )`, `| |` for a determinant, or an augmented matrix `[A∣b]` / `[A∣B]`), then tap a
  size. The top-left key is the general m×n matrix with dots. After you tap one you are back on
  the matrix page. Then fill it in with **next ⇥**.
- **Formulas (πr²):** the chips along the top pick a group (Calc, Algebra, Lin alg, Trig,
  Physics, Chem). Tap a formula and it types in the current mode (Word, plain or LaTeX).
  **★** is *My formulas*: type something, tap **★ Save**, and it is kept (up to 7, between
  sessions). Tap a saved one to type it; **hold it for about half a second to remove it**, and
  **↶ Undo** brings the last removed one back. **Recent** lists what you used last.
- **Chemistry:** on the **H₂O** page digits become subscripts by themselves after an element or
  bracket (H then 2 gives H₂). Turn **2nd** on before a digit to get a plain digit instead. This
  only works for digits you tap in the window, not for digits typed on the physical keyboard.
- **Units strip:** after a number on the **m/s²** page (or after "v = 9.8" on the 123 page) a row
  of unit buttons appears above the keys. Tap one to type it (in Word it is typed upright). The
  **✕** hides the strip until your next number. The **units** button in the top row turns the
  strip off for good.
- **+ Eq** starts a new equation: Word **Alt + =** on Windows, **Ctrl + =** on a Mac. In LaTeX
  mode it types `$ $`.
- **build** turns the equation you are typing into a built-up one. On Windows it presses
  **Ctrl + =** (Word's switch between linear and professional). On a Mac it presses **Return**,
  which is a guess that nobody has tried in real Mac Word yet. In LaTeX mode it types `$$ $$`.
  It does nothing in plain mode.

### Moving the window

Drag the grey **"⋮⋮ EquaType · drag here to move"** strip at the very top. That strip never
takes the cursor out of your document. **Do not drag the normal title bar** (the bar with the
program name and the close button): on some systems clicking it makes the window take the
focus, and your next key would then go to the keyboard window instead of Word. We kept the
normal title bar because removing it (a window with no frame) was not something we could
check on Windows, Mac and Linux, so it stays until someone has tried it on each.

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
- Untested by a person: real Word (Windows and Mac), the window's focus behaviour, a real Mac.

## Tests

    pip install pytest
    python -m pytest -q tests

Many tests were also checked against the real Android code with Java; that part needs the private Android source, so here those tests are skipped (and say so). Everything else runs.

What the tests cover:

| Test file | What it checks |
|---|---|
| `test_keys_vs_android.py` | every key on the 8 maths pages: label, output, 2nd output and plain-text output equal the Android app's |
| `test_problems.py` | the 41 real Word problems (quadratic formula to Schrödinger) typed key by key |
| `test_engine.py`, `test_oracle_large.py` | the **next** logic against the Java code on hundreds of thousands of states |
| `test_textmode.py` | plain-text output against the Java code |
| `test_typer.py`, `test_output.py` | end-to-end typing into a fake text box; the key sender with a fake `pynput` |
| `test_integration_features.py` | formulas (every group, ★ save / remove / undo, saved between sessions), the matrix picker, chemistry digits, the units strip, LaTeX mode, the build key, dragging, settings: all through the same controller the window uses |
| `test_gui_smoke.py` | opens the real window and presses every key of every page in Word, plain and LaTeX mode; the formulas chips; the picker; the units strip; the long-press remove; the drag handle (needs tkinter, so it runs on the Windows, Mac and Linux GitHub runners, not in every dev setup) |
| `test_fuzz.py`, `fuzz.py` | random key sequences (millions) check the model never drifts from the text |
| `test_repro.py` | one small test for each bug the fuzzer found |

Bigger runs:

    python tests/fuzz.py 1000000 7          # 1,000,000 sequences per mode
    N=400000 python -m pytest -q tests/test_oracle_large.py

On GitHub, `.github/workflows/tests.yml` runs the tests on Windows, macOS and Linux for every
push to `main`.

## Making a double-click program later (not needed yet)

    pip install pyinstaller
    pyinstaller --noconsole --name EquaTypeDesktop -m equatype_desktop

On a Mac use `--windowed` and expect to re-grant the Accessibility permission to the new app.
Test the build on a clean machine before sharing it.
