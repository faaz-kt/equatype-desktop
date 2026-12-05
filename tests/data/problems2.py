"""Problems from school level to linear algebra and quantum, typed key by key."""
from sim import Board, balanced, show

N = "NEXT"
# Step syntax: "K:label" tap, "2:label" 2nd / long-press, "K@3:label" a key on page 3,
# "LEFT" = ◀, anything else = typed characters.
P = [
 # ---------------- Level 1: school
 ("1 School", "Quadratic formula", ["x=", "K:a/b", "−b", "K:±", "K:√", "b", "K:x²", "−4ac", N, "2a"],
  "x=(−b±√(b^(2)−4ac))/(2a)"),
 ("1 School", "log₂ 8 = 3", ["2:logₙ", "2", N, "8", N, "=3"], "log_(2)(8)=3"),
 ("1 School", "∛27 = 3", ["2:∛", "27", N, "=3"], "∛(27)=3"),
 ("1 School", "5th root of 32 = 2", ["K:ⁿ√", "5", N, "32", N, "=2"], "√(5&32)=2"),
 ("1 School", "⁵C₂ = 10", ["K:nCr", "5", N, "2", N, "=10"], "(5¦2)=10"),
 ("1 School", "sin²θ + cos²θ = 1", ["K:sin", "LEFT", "K:xⁿ", "2", N, "θ", N, "+",
                                    "K:cos", "LEFT", "K:xⁿ", "2", N, "θ", N, "=1"], "sin^(2)(θ)+cos^(2)(θ)=1"),
 ("1 School", "Fraction of fractions (1/2)/(3/4)", ["K:a/b", "K:a/b", "1", N, "2", N, "K:a/b", "3", N, "4", N, N],
  "((1)/(2))/((3)/(4))"),
 # ---------------- Level 2: calculus
 ("2 Calculus", "∫₀^π sin x dx = 2", ["K:∫ₐᵇ", "0", N, "π", N, "K:sin", "x", N, "K:dx", "=2"], "∫_(0)^(π)sin(x) ⅆx=2"),
 ("2 Calculus", "∫₀¹ 1/(1+x²) dx = π/4", ["K:∫ₐᵇ", "0", N, "1", N, "K:a/b", "1", N, "1+x", "K:xⁿ", "2", N, N,
                                           "K:dx", "=", "K:a/b", "π", N, "4"], "∫_(0)^(1)(1)/(1+x^(2)) ⅆx=(π)/(4)"),
 ("2 Calculus", "lim x→0 sin x / x = 1", ["K:lim", "x", N, "0", N, "K:a/b", "K:sin", "x", N, "x", N, "=1"],
  "lim_(x→0)(sin(x))/(x)=1"),
 ("2 Calculus", "lim n→∞ (1 + 1/n)ⁿ = e", ["2:lim→∞", "n", N, "K:( )", "1+", "K:a/b", "1", N, "n", N, N,
                                          "K:xⁿ", "n", N, "=e"], "lim_(n→∞)(1+(1)/(n))^(n)=e"),
 ("2 Calculus", "Σ k = n(n+1)/2", ["K:∑", "k=1", N, "n", N, "k=", "K:a/b", "n(n+1)", N, "2"], "∑_(k=1)^(n)k=(n(n+1))/(2)"),
 ("2 Calculus", "Taylor: eˣ = Σ xⁿ/n!", ["K:eˣ", "x", N, "=", "K:∑", "n=0", N, "∞", N, "K:a/b", "x", "K:xⁿ", "n", N,
                                         "n!", N], "e^(x)=∑_(n=0)^(∞)(x^(n))/(n!)"),
 ("2 Calculus", "∂²f/∂x²", ["2:∂²□/∂□²", "f", N, "x", "K:xⁿ", "2", N], "(∂^2 f)/(∂x^(2))"),
 ("2 Calculus", "(∂P/∂T)ᵥ = nR/V", ["K:(∂/∂)ᵥ", "P", N, "T", N, "V", N, "=", "K:a/b", "nR", N, "V"],
  "(∂P/∂T)_(V)=(nR)/(V)"),
 ("2 Calculus", "∬_R f dA", ["K:∬", "R", N, "f", "K@3:d", "A"], "∬_(R)f ⅆA"),
 ("2 Calculus", "Normalisation integral", ["4πN", "K:x²", "K:∫ₐᵇ", "0", N, "∞", N, "r", "K:x²", "K:eˣ", "−2r/a",
                                           "K:xₙ", "0", N, N, "K:dr", "=1"],
  "4πN^(2)∫_(0)^(∞)r^(2)e^(−2r/a_(0)) ⅆr=1"),
 # ---------------- Level 3: matrices and linear algebra
 ("3 Linear algebra", "A = [1 2; 3 4]", ["A=", "K:[2×2]", "1", N, "2", N, "3", N, "4", N], "A=[■(1&2@3&4)]"),
 ("3 Linear algebra", "Round-bracket matrix", ["B=", "K:(2×2)", "a", N, "b", N, "c", N, "d", N, "+I"],
  "B=(■(a&b@c&d))+I"),
 ("3 Linear algebra", "3×3 identity", ["I=", "2:[3×3]", "1", N, "0", N, "0", N, "0", N, "1", N, "0", N, "0", N, "0", N,
                                       "1", N], "I=[■(1&0&0@0&1&0@0&0&1)]"),
 ("3 Linear algebra", "det = |1 2; 3 4| = −2", ["K:|2×2|", "1", N, "2", N, "3", N, "4", N, "=−2"], "|■(1&2@3&4)|=−2"),
 ("3 Linear algebra", "General m×n matrix", ["A=", "K:[m×n]", "a", "K:xᵢⱼ", "11", N, "a", "K:xᵢⱼ", "1n", N,
                                             "a", "K:xᵢⱼ", "m1", N, "a", "K:xᵢⱼ", "mn", N, N],
  "A=[■(a_(11)&⋯&a_(1n)@⋮&⋱&⋮@a_(m1)&⋯&a_(mn))]"),
 ("3 Linear algebra", "A⁻¹ = 1/(ad−bc)[d −b; −c a]", ["A", "K:A⁻¹", "=", "K:a/b", "1", N, "ad−bc", N, "K:[2×2]", "d", N,
                                                      "−b", N, "−c", N, "a", N], "A^(−1)=(1)/(ad−bc)[■(d&−b@−c&a)]"),
 ("3 Linear algebra", "(AB)ᵀ = BᵀAᵀ", ["(AB)", "K:Aᵀ", "=B", "K:Aᵀ", "A", "K:Aᵀ"], "(AB)^(T)=B^(T)A^(T)"),
 ("3 Linear algebra", "det(A − λI) = 0", ["K:det", "A−", "K:λ", "I", N, "=0"], "det(A−λI)=0"),
 ("3 Linear algebra", "Av⃗ = λv⃗", ["A", "K:x", "K:a⃗", "=", "K:λ", "K:x", "K:a⃗"], "Ax⃗=λx⃗"),
 ("3 Linear algebra", "rank A = 2", ["K:rank", "A", N, "=2"], "\"rank\"(A)=2"),
 ("3 Linear algebra", "Column vector (x₁, x₂, x₃)", ["x", "K:a⃗", "=", "2:(col₃)", "x", "K:xᵢⱼ", "1", N, "x", "K:xᵢⱼ",
                                                     "2", N, "x", "K:xᵢⱼ", "3", N, N, "+0"],
  "x⃗=(■(x_(1)@x_(2)@x_(3)))+0"),
 ("3 Linear algebra", "(AB)ᵢⱼ = Σ aᵢₖ bₖⱼ", ["(AB)", "K:xᵢⱼ", "ij", N, "=", "K:∑", "k=1", N, "n", N, "a", "K:xₙ", "ik", N,
                                             "b", "K:xₙ", "kj", N], "(AB)_(ij)=∑_(k=1)^(n)a_(ik)b_(kj)"),
 ("3 Linear algebra", "cos θ = u⃗·v⃗ / (‖u⃗‖‖v⃗‖)", ["K:cos", "θ", N, "=", "K:a/b", "u", "K:a⃗", "K:·", "v", "K:a⃗", N,
                                                  "K:‖x‖", "u", "K:a⃗", N, "K:‖x‖", "v", "K:a⃗", N, N],
  "cos(θ)=(u⃗·v⃗)/(‖u⃗‖‖v⃗‖)"),
 ("3 Linear algebra", "2×2 system of equations", ["K:{cases", "2x+y=5", N, N, "x−y=1", N, N],
  "{■(2x+y=5&@x−y=1&)┤"),
 # ---------------- Level 4: physics, chemistry, quantum, probability
 ("4 Sciences", "Schrödinger equation", ["−", "K:a/b", "ℏ", "K:xⁿ", "2", N, "2m", N, "2:∂²□/∂□²", "ψ", N, "x",
                                         "K:xⁿ", "2", N, N, "+Vψ=Eψ"], "−(ℏ^(2))/(2m)(∂^2 ψ)/(∂x^(2))+Vψ=Eψ"),
 ("4 Sciences", "⟨ψ∣ψ⟩ = 1", ["2:⟨ | ⟩", "ψ", N, "ψ", N, "=1"], "⟨ψ∣ψ⟩=1"),
 ("4 Sciences", "|ψ⟩ = α|0⟩ + β|1⟩", ["K:|ψ⟩", "ψ", N, "=", "K:λ", "LEFT", "K@5:α", "K:|ψ⟩", "0", N, "+",
                                      "K@5:β", "K:|ψ⟩", "1", N], None),
 ("4 Sciences", "N₂ + 3H₂ ⇌ 2NH₃", ["N", "K:xₙ", "2", N, "+3H", "K:xₙ", "2", N, "2:⇌", "2NH", "K:xₙ", "3", N],
  "N_(2)+3H_(2)⇌2NH_(3)"),
 ("4 Sciences", "Kp for ammonia", ["K", "K:xₙ", "p", N, "=", "K:a/b", "p", "K:xₙⁿ", "NH", "K:xₙ", "3", N, "2", N,
                                   "p", "K:xₙ", "N", "K:xₙ", "2", N, N, "p", "K:xₙⁿ", "H", "K:xₙ", "2", N, "3", N, N],
  "K_(p)=(p_(NH_(3))^(2))/(p_(N_(2))p_(H_(2))^(3))"),
 ("4 Sciences", "Piecewise |x|", ["K:f(x)", "x", N, "=", "K:{cases", "x", N, "x≥0", N, "−x", N, "x<0", N],
  "f(x)={■(x&x≥0@−x&x<0)┤"),
 ("4 Sciences", "e^(iθ) = cos θ + i sin θ", ["K:eˣ", "iθ", N, "=", "K:cos", "θ", N, "+i ", "K:sin", "θ", N],
  "e^(iθ)=cos(θ)+i sin(θ)"),
 ("4 Sciences", "Mean x̄ = (1/n)Σxᵢ", ["x", "K:a̅", "=", "K:a/b", "1", N, "n", N, "K:∑", "i=1", N, "n", N, "x", "K:xₙ",
                                     "i", N], "x̅=(1)/(n)∑_(i=1)^(n)x_(i)"),
 ("4 Sciences", "Set {x ∈ ℝ ∣ x > 0}", ["A=", "2:{ ∣ }", "x∈ℝ", N, "x>0", N], "A={x∈ℝ∣x>0}"),
 ("4 Sciences", "P(A∣B) = P(A∩B)/P(B)", ["P(A", "K:∣", "B)=", "K:a/b", "P(A∩B)", N, "P(B)", N],
  "P(A∣B)=(P(A∩B))/(P(B))"),
]
# fix the ket example: type α directly instead of the λ/LEFT detour
P = [(l, t, ["K:|ψ⟩", "ψ", N, "=", "K@5:α", "K:|ψ⟩", "0", N, "+", "K@5:β", "K:|ψ⟩", "1", N], "|ψ⟩=α|0⟩+β|1⟩")
     if w is None else (l, t, s, w) for (l, t, s, w) in P]


def play(steps):
    b = Board()
    for s in steps:
        if s == N:
            b.nxt()
        elif s == 'LEFT':
            b.taps += 1
            b.cur -= 1
        elif s[0] in "K2" and ':' in s and (s[1] == ':' or s[1] == '@'):
            head, label = s.split(':', 1)
            page = int(head.split('@')[1]) if '@' in head else None
            b.press(label, second=(head[0] == '2'), page=page)
        else:
            b.type(s)
    return b


if __name__ == "__main__":
    fails = 0
    level = None
    for lvl, title, steps, want in P:
        if lvl != level:
            print(f"\n== {lvl}")
            level = lvl
        try:
            b = play(steps)
            got, err = show(b.doc), None
        except KeyError as e:
            got, err, b = "", f"no key types {e}", None
        ok = err is None and got.replace(" ", "") == want.replace(" ", "") and balanced(got)
        fails += not ok
        taps = f"{b.taps} taps" if b else ""
        print(f"[{'OK  ' if ok else 'FAIL'}] {title:<34} {taps:>9}   → {got if ok else ''}")
        if not ok:
            print("        got : " + (err or got))
            print("        want: " + want)
    print(f"\n{len(P) - fails}/{len(P)} correct")
