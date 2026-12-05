"""The 41 real Word problems from testing/sim/problems2.py, replayed on the desktop Typer."""
import ast, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(HERE, "..", "..", "testing", "sim", "problems2.py")
if not os.path.exists(SIM):                      # public copy keeps the file next to the tests
    SIM = os.path.join(HERE, "data", "problems2.py")
ANDROID_PAGES = ["abc", "123", "f(x)", "∫ d/dx", "[ ] Aᵀ", "αβ", "≤ ∈ ∀"]   # Android page number -> name


def load_problems():
    """[(level, title, steps, want)] read from the Android sim file (without running it)."""
    tree = ast.parse(open(SIM, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "P":
            P = eval(compile(ast.Expression(node.value), SIM, "eval"), {"N": "NEXT"})
            break
    # the sim then replaces the ket example (type α directly instead of the λ/LEFT detour)
    fixed = []
    for lvl, title, steps, want in P:
        if want is None:
            steps = ["K:|ψ⟩", "ψ", "NEXT", "=", "K@5:α", "K:|ψ⟩", "0", "NEXT", "+", "K@5:β", "K:|ψ⟩", "1", "NEXT"]
            want = "|ψ⟩=α|0⟩+β|1⟩"
        fixed.append((lvl, title, steps, want))
    return fixed


PAIRS = {"(": ")", "[": "]", "{": "}", "⌊": "⌋", "⌈": "⌉", "⟨": "⟩"}


def balanced(s):
    """Copy of sim.py's balanced(): brackets pair up (a ket |ψ⟩ and bra ⟨ψ| count as pairs)."""
    s = re.sub(r"\|([^|⟨⟩]*)⟩", r"⟨\1⟩", s)
    s = re.sub(r"⟨([^|⟨⟩]*)\|(?![^⟨]*⟩)", r"⟨\1⟩", s)
    st = []
    for c in s:
        if c in PAIRS:
            st.append(c)
        elif c in PAIRS.values() or c == "┤":
            if not st:
                return False
            o = st.pop()
            if c == "┤":
                if o != "{":
                    return False
            elif PAIRS[o] != c:
                return False
    return not st
