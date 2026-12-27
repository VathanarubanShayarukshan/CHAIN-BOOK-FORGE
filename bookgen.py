"""
CHAIN BOOK FORGE — puzzle book generator.
100% CPU. No GPU. No external service required.

Design contract
---------------
* Maps + math are produced by OUR OWN deterministic constraint algorithm and
  are ALWAYS validated (solvability, uniqueness, reachability, guard-sight).
* AI (optional) writes ONLY mission flavour text. It never touches the maths,
  so a hallucinating model can never break a puzzle.
* A tiny online-learning linear model (pure python, SGD) estimates difficulty
  and improves from user ratings stored in SQLite.
"""
from __future__ import annotations

import json
import math
import os
import random
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

VERSION = "1.2.0"
KEY_MIN, KEY_MAX = 3, 99

# --------------------------------------------------------------------------- #
#  helpers
# --------------------------------------------------------------------------- #
Coord = Tuple[int, int]
BLOCK_TERRAIN = {"mtn", "river", "wall", "guard"}
SIGHT_BLOCK = {"mtn", "wall", "forest", "guard"}
NUMBERABLE = {"grass", "bridge", "forest"}


def man(a: Coord, b: Coord) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def nbrs(p: Coord, n: int) -> List[Coord]:
    x, y = p
    out = [(x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)]
    return [q for q in out if 0 <= q[0] < n and 0 <= q[1] < n]


# --------------------------------------------------------------------------- #
#  Grade-9 base-key question bank (every answer is a positive integer)
#  Every question is a clear, single-step Grade-9 question with a printed
#  hint (formula reminder) so a student can solve it without guesswork.
#  Difficulty comes from the MAP (guards, river, blocks, chain length), never
#  from harder gate maths.
# --------------------------------------------------------------------------- #
def _q_dict(topic_ta, topic_en, q_ta, q_en, a, hint_ta, hint_en):
    return dict(topic_ta=topic_ta, topic_en=topic_en, q_ta=q_ta, q_en=q_en,
                a=a, hint_ta=hint_ta, hint_en=hint_en)


def _q_percentage(rng: random.Random, lang: str):
    p = rng.choice([10, 20, 25, 50, 75])
    whole = rng.choice([40, 60, 80, 120])
    ans = whole * p // 100                        # 4 .. 90
    return _q_dict(
        "சதவீதம்", "Percentage",
        f"{whole} இன் {p}% = ?", f"What is {p}% of {whole}?", ans,
        f"{whole} இன் {p}% = ({p} ÷ 100) × {whole} = {ans}",
        f"{p}% of {whole} = ({p} ÷ 100) × {whole} = {ans}")


def _q_mean(rng: random.Random, lang: str):
    a = rng.randint(2, 12)
    d = rng.randint(2, 6)
    s = a + (a + d) + (a + 2 * d)
    ans = s // 3
    return _q_dict(
        "சராசரி", "Mean",
        f"{a}, {a + d}, {a + 2 * d} இன் சராசரி = ?",
        f"Find the mean of {a}, {a + d}, {a + 2 * d}.", ans,
        f"சராசரி = ({a} + {a + d} + {a + 2 * d}) ÷ 3 = {s} ÷ 3 = {ans}",
        f"mean = ({a} + {a + d} + {a + 2 * d}) ÷ 3 = {s} ÷ 3 = {ans}")


def _q_pyth(rng: random.Random, lang: str):
    a, b, c = rng.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25)])
    if rng.random() < 0.5:
        h_ta = f"a² + b² = c² → {a}² + {b}² = {a * a} + {b * b} = {a * a + b * b} ⇒ c = {c}"
        h_en = f"a² + b² = c² → {a}² + {b}² = {a * a} + {b * b} = {a * a + b * b}, so c = {c}"
        return _q_dict(
            "பிதாகரஸ்", "Pythagoras",
            f"செங்கோண முக்கோணத்தின் பக்கங்கள் {a} cm, {b} cm. கர்ணம் c = ?",
            f"Right triangle: legs {a} cm and {b} cm. Find hypotenuse c.",
            c, h_ta, h_en)
    h_ta = f"c² − {a}² = b² → {c * c} − {a * a} = {c * c - a * a} ⇒ b = {b}"
    h_en = f"c² − {a}² = b² → {c * c} − {a * a} = {c * c - a * a}, so b = {b}"
    return _q_dict(
        "பிதாகரஸ்", "Pythagoras",
        f"செங்கோண முக்கோணத்தின் கர்ணம் {c} cm, ஒரு பக்கம் {a} cm. மற்ற பக்கம் b = ?",
        f"Right triangle: hypotenuse {c} cm, one leg {a} cm. Find leg b.",
        b, h_ta, h_en)


def _q_indices(rng: random.Random, lang: str):
    base = rng.choice([2, 3, 5])
    if rng.random() < 0.5:                       # multiplication law
        m, n = rng.randint(2, 5), rng.randint(2, 5)
        return _q_dict(
            "சுட்டிகள்", "Indices",
            f"எளிமைப்படுத்துக: {base}^{m} × {base}^{n} = {base}^k  →  k = ?",
            f"Simplify: {base}^{m} × {base}^{n} = {base}^k. Find k.", m + n,
            f"aᵐ × aⁿ = aᵐ⁺ⁿ  →  {m} + {n} = {m + n}",
            f"aᵐ × aⁿ = aᵐ⁺ⁿ  (same base → add the powers: {m} + {n} = {m + n})")
    m = rng.choice([5, 6, 7])                   # division law (keeps k = m − n ≥ 3)
    d = rng.choice([v for v in (3, 4, 5) if v < m])
    n = m - d                                    # ≥ 1
    return _q_dict(
        "சுட்டிகள்", "Indices",
        f"எளிமைப்படுத்துக: {base}^{m} ÷ {base}^{n} = {base}^k  →  k = ?",
        f"Simplify: {base}^{m} ÷ {base}^{n} = {base}^k. Find k.", d,
        f"aᵐ ÷ aⁿ = aᵐ⁻ⁿ  →  {m} − {n} = {d}",
        f"aᵐ ÷ aⁿ = aᵐ⁻ⁿ  (same base → subtract the powers: {m} − {n} = {d})")


def _q_identity(rng: random.Random, lang: str):
    a = rng.randint(2, 9)
    if rng.random() < 0.5:
        return _q_dict(
            "முற்றொருமை", "Identity",
            f"(x + {a})(x − {a}) = x² − ___ . கோடிட்ட இடத்தில் வரும் எண் = ?",
            f"(x + {a})(x − {a}) = x² − ___. Find the missing number.", a * a,
            f"(x + a)(x − a) = x² − a²  →  {a}² = {a * a}",
            f"(x + a)(x − a) = x² − a²  (square of {a} = {a * a})")
    return _q_dict(
        "முற்றொருமை", "Identity",
        f"(x + {a})² = x² + {2 * a}x + ___ . கோடிட்ட இடத்தில் வரும் எண் = ?",
        f"(x + {a})² = x² + {2 * a}x + ___. Find the missing number.", a * a,
        f"(x + a)² = x² + 2ax + a²  →  {a}² = {a * a}",
        f"(x + a)² = x² + 2ax + a²  (last term = square of {a} = {a * a})")


def _q_linear(rng: random.Random, lang: str):
    a = rng.randint(2, 6)
    x = rng.randint(3, 12)
    b = rng.randint(1, 12)
    c = a * x + b
    return _q_dict(
        "சமன்பாடு", "Equation",
        f"{a}x + {b} = {c} எனில் x = ?", f"Solve for x: {a}x + {b} = {c}", x,
        f"x = ({c} − {b}) ÷ {a}  (முதலில் {b}-ஐ நகர்த்து, பின் {a}-ஆல் வகு)",
        f"x = ({c} − {b}) ÷ {a}  (move {b} across, then divide by {a})")


def _q_speed(rng: random.Random, lang: str):
    v = rng.choice([4, 5, 6, 8, 10, 12])
    t = rng.randint(3, 8)
    d = v * t                                    # 12 .. 96
    pick = rng.randrange(3)
    if pick == 0:                                # find speed
        return _q_dict("வேகம்", "Speed",
                       f"ஒரு பேருந்து {t} மணி நேரத்தில் {d} km செல்கிறது. அதன் வேகம் (km/h) = ?",
                       f"A bus travels {d} km in {t} hours. Find its speed in km/h.", v,
                       f"வேகம் = தூரம் ÷ நேரம் = {d} ÷ {t} = {v}",
                       f"speed = distance ÷ time = {d} ÷ {t} = {v}")
    if pick == 1:                                # find time
        return _q_dict("வேகம்", "Speed",
                       f"{d} km தூரத்தை {v} km/h வேகத்தில் செல்ல எத்தனை மணி நேரம் ஆகும்?",
                       f"A bus travels {d} km at {v} km/h. How many hours does the journey take?", t,
                       f"நேரம் = தூரம் ÷ வேகம் = {d} ÷ {v} = {t}",
                       f"time = distance ÷ speed = {d} ÷ {v} = {t}")
    return _q_dict("வேகம்", "Speed",             # find distance
                   f"ஒரு பேருந்து {v} km/h வேகத்தில் {t} மணி நேரம் செல்கிறது. கடந்த தூரம் (km) = ?",
                   f"A bus travels at {v} km/h for {t} hours. Find the distance in km.", d,
                   f"தூரம் = வேகம் × நேரம் = {v} × {t} = {d}",
                   f"distance = speed × time = {v} × {t} = {d}")


def _q_circle(rng: random.Random, lang: str):
    r = rng.choice([7, 14])
    c = 2 * 22 * r // 7                          # 44 or 88
    return _q_dict(
        "வட்டம்", "Circle",
        f"ஆரம் r = {r} cm உள்ள வட்டத்தின் சுற்றளவு = ? (π = 22/7)",
        f"A circle has radius r = {r} cm. Find its circumference. (π = 22/7)", c,
        f"சுற்றளவு C = 2 × (22/7) × {r} = {2 * 22 * r // 7}",
        f"Circumference C = 2 × (22/7) × {r} = {2 * 22 * r // 7}")


def _q_scale(rng: random.Random, lang: str):
    cm = rng.choice([6, 8, 10])
    km = cm // 2                                 # 3 .. 5
    return _q_dict(
        "அளவுத்திட்டம்", "Scale",
        f"வரைபட அளவு 1 : 50 000. வரைபடத்தில் {cm} cm என்பது உண்மையில் எத்தனை km?",
        f"A map scale is 1 : 50 000. What real distance in km is {cm} cm on the map?", km,
        f"உண்மை நீளம் = {cm} × 50 000 cm = {cm * 50000} cm = {km} km",
        f"real length = {cm} × 50 000 cm = {cm * 50000} cm = {km} km")


def _q_substitute(rng: random.Random, lang: str):
    x, y = rng.randint(2, 9), rng.randint(2, 9)
    a, b = rng.randint(2, 5), rng.randint(2, 5)
    ans = a * x + b * y                          # 8 .. 90
    return _q_dict(
        "பிரதியிடுதல்", "Substitution",
        f"x = {x}, y = {y} எனில், {a}x + {b}y இன் மதிப்பு = ?",
        f"If x = {x} and y = {y}, find the value of {a}x + {b}y.", ans,
        f"{a}({x}) + {b}({y}) = {a * x} + {b * y} = {ans}",
        f"{a}({x}) + {b}({y}) = {a * x} + {b * y} = {ans}")


QUESTION_BANK = [_q_percentage, _q_mean, _q_pyth, _q_indices, _q_identity,
                 _q_linear, _q_speed, _q_circle, _q_scale, _q_substitute]


# --------------------------------------------------------------------------- #
#  chain operations
# --------------------------------------------------------------------------- #
@dataclass
class Op:
    kind: str
    n: int

    def apply(self, k: int) -> Optional[int]:
        if self.kind == "add":
            return k + self.n
        if self.kind == "sub":
            return k - self.n
        if self.kind == "mul":
            return k * self.n
        if self.kind == "div":
            return k // self.n if k % self.n == 0 else None
        return None

    def label(self) -> str:
        return {"add": f"+ {self.n}", "sub": f"− {self.n}",
                "mul": f"* {self.n}", "div": f"% {self.n}"}[self.kind]

    def cost(self) -> float:
        return {"add": 0.15, "sub": 0.2, "mul": 0.5, "div": 0.75}[self.kind]


# Difficulty lives in the MAP and RULES only (never in harder gate maths):
# more guards + sight rays, more blocks/walls/mountains, more forest, longer
# chain, tighter step slack and a river crossing for medium/hard.
DIFF_SPEC = {
    "easy":   dict(n=6, chain=5, guards=0, blocks=3, forests=2, river=False,
                   slack=3, kind="simple", target=0.24),
    "medium": dict(n=7, chain=8, guards=2, blocks=6, forests=3, river=True,
                   slack=2, kind="mixed", target=0.60),
    "hard":   dict(n=8, chain=10, guards=3, blocks=10, forests=4, river=True,
                   slack=1, kind="mixed", target=0.88),
}


def _pick_op(rng: random.Random, k: int, kind: str, seen: List[int]) -> Op:
    pool = ["add", "sub"] if kind == "simple" else ["add", "sub", "mul", "div"]
    for _ in range(80):
        kindx = rng.choice(pool)
        if kindx == "add":
            op = Op("add", rng.randint(2, 12 if kind == "simple" else 15))
        elif kindx == "sub":
            op = Op("sub", rng.randint(2, min(9, max(2, k - 3))))
        elif kindx == "mul":
            op = Op("mul", rng.choice([2, 2, 3, 4]))
        else:
            divs = [d for d in (2, 3, 4, 5) if k % d == 0 and k // d >= 3]
            if not divs:
                continue
            op = Op("div", rng.choice(divs))
        v = op.apply(k)
        if v is not None and 3 <= v <= 99 and v not in seen:
            return op
    return Op("add", 3)


def _make_chain(rng: random.Random, base: int, length: int, kind: str):
    keys, ops = [], []
    k = base
    seen = [base]
    for _ in range(length):
        op = _pick_op(rng, k, kind, seen)
        k = op.apply(k)
        keys.append(k)
        ops.append(op)
        seen.append(k)
    return keys, ops


# --------------------------------------------------------------------------- #
#  map construction
# --------------------------------------------------------------------------- #
# The solution route must not be trivial to guess: no straight line and no
# "L" / "l" (single-turn) shapes.  Require at least 3 turns and a 3x3 spread.
MIN_ROUTE_TURNS = 3
MIN_ROUTE_SPAN = 3


def route_shape(start, path, vault) -> dict:
    """Turn count and row/column spread of the full solution route."""
    chain = [tuple(start)] + [tuple(p) for p in path] + [tuple(vault)]
    dirs = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(chain, chain[1:])]
    turns = sum(1 for a, b in zip(dirs, dirs[1:]) if a != b)
    return dict(turns=turns,
                rows=len({p[1] for p in chain}),
                cols=len({p[0] for p in chain}),
                man=man(chain[0], chain[-1]))


def route_shape_ok(start, path, vault) -> bool:
    st = route_shape(start, path, vault)
    return (st["turns"] >= MIN_ROUTE_TURNS and st["rows"] >= MIN_ROUTE_SPAN
            and st["cols"] >= MIN_ROUTE_SPAN)


def _make_path(rng: random.Random, n: int, length: int):
    """Pick a bottom-row start, a self-avoiding `length`-cell path and a
    vault cell next to its end.  The full route (start + path + vault) must
    have >= 3 turns and span >= 3 rows and columns, so it cannot be a
    straight line or an L/l shape."""
    for _ in range(40):
        start = (rng.randrange(n), n - 1)
        used = {start}
        path: List[Coord] = []
        last_dir = [None]

        def dfs(cur: Coord, depth: int) -> bool:
            if depth == length:
                return True
            prev_d = last_dir[0]
            cand = []
            for p in nbrs(cur, n):
                if p in used:
                    continue
                d = (p[0] - cur[0], p[1] - cur[1])
                # prefer changing direction so routes are never near-straight
                turn = 0 if prev_d is not None and d != prev_d else 1
                cand.append((turn, rng.random(), p, d))
            cand.sort(key=lambda t: (t[0], t[1]))
            if rng.random() < 0.25:
                rng.shuffle(cand)
            for _t, _r, p, d in cand:
                old = last_dir[0]
                last_dir[0] = d
                used.add(p)
                path.append(p)
                if dfs(p, depth + 1):
                    return True
                path.pop()
                used.discard(p)
                last_dir[0] = old
            return False

        if not dfs(start, 0):
            continue
        last = path[-1]
        order = [(last[0], last[1] - 1), (last[0] - 1, last[1]),
                 (last[0] + 1, last[1]), (last[0], last[1] + 1)]
        vaults = [p for p in order
                  if 0 <= p[0] < n and 0 <= p[1] < n and p not in used]
        rng.shuffle(vaults)
        for vault in vaults:
            if route_shape_ok(start, path, vault):
                return start, path, vault
    return None


def _bfs(grid: Dict[Coord, dict], n: int, src: Coord, dst: Coord,
         avoid_sight: bool = True) -> Optional[List[Coord]]:
    from collections import deque
    q = deque([src])
    prev = {src: None}
    while q:
        cur = q.popleft()
        if cur == dst:
            out = []
            while cur is not None:
                out.append(cur)
                cur = prev[cur]
            return out[::-1]
        for p in nbrs(cur, n):
            if p in prev:
                continue
            c = grid[p]
            if c["terrain"] in BLOCK_TERRAIN:
                continue
            if avoid_sight and c["sight"]:
                continue
            prev[p] = cur
            q.append(p)
    return None


def _build_map(rng, n, start, path, vault, spec):
    grid = {(x, y): dict(x=x, y=y, terrain="grass", num=None, sight=False)
            for y in range(n) for x in range(n)}
    protected = set(path) | {start, vault}

    # river with exactly one bridge on the solution path
    if spec["river"]:
        rows = [r for r in range(1, n - 1)
                if sum(1 for p in path if p[1] == r) == 1
                and start[1] != r and vault[1] != r]
        if rows:
            r = rng.choice(rows)
            cross = next(p for p in path if p[1] == r)
            for x in range(n):
                grid[(x, r)]["terrain"] = "bridge" if (x, r) == cross else "river"

    free = [p for p in grid if p not in protected and grid[p]["terrain"] == "grass"]
    rng.shuffle(free)
    for p in free[:spec["blocks"]]:
        grid[p]["terrain"] = rng.choice(["mtn", "mtn", "wall"])
    free2 = [p for p in grid if p not in protected and grid[p]["terrain"] == "grass"]
    rng.shuffle(free2)
    for p in free2[:spec["forests"]]:
        grid[p]["terrain"] = "forest"

    # guards + sight rays (never touching the solution)
    guards = []
    spots = [p for p in grid if p not in protected and grid[p]["terrain"] == "grass"]
    rng.shuffle(spots)
    for p in spots:
        if len(guards) >= spec["guards"]:
            break
        d = rng.choice([(0, -1), (0, 1), (-1, 0), (1, 0)])
        reach = rng.randint(2, 3)
        ray, cur = [], p
        for _ in range(reach):
            cur = (cur[0] + d[0], cur[1] + d[1])
            if not (0 <= cur[0] < n and 0 <= cur[1] < n):
                break
            if grid[cur]["terrain"] in SIGHT_BLOCK:
                break
            ray.append(cur)
        if not ray or any(q in protected for q in ray):
            continue
        grid[p]["terrain"] = "guard"
        for q in ray:
            grid[q]["sight"] = True
        guards.append(dict(x=p[0], y=p[1], dx=d[0], dy=d[1],
                           see=[[q[0], q[1]] for q in ray]))
    return grid, guards


def _numbers(rng, grid, path, keys, n):
    used = set(keys)
    for p, k in zip(path, keys):
        grid[p]["num"] = k

    def free_cells():
        return [p for p, c in grid.items()
                if c["num"] is None and c["terrain"] in NUMBERABLE]

    # plausible wrong answers placed adjacent to the previous correct cell
    errors = []
    for k in keys:
        for v in (k + 1, k - 1, k + 3, k - 3, k * 2, k + 5, k - 2, k + 7):
            if 3 <= v <= 99 and v not in used:
                errors.append(v)
    rng.shuffle(errors)
    for i, p in enumerate(path):
        prev = path[i - 1] if i else None
        anchor = prev
        if anchor is None:
            continue
        for q in nbrs(anchor, n):
            c = grid[q]
            if c["num"] is None and c["terrain"] in NUMBERABLE and errors:
                while errors:
                    v = errors.pop()
                    if v not in used:
                        c["num"] = v
                        used.add(v)
                        break
    pool = [v for v in range(4, 100) if v not in used]
    rng.shuffle(pool)
    for p in free_cells():
        if pool:
            v = pool.pop()
            grid[p]["num"] = v
            used.add(v)
    return used


def _validate(grid, n, start, path, vault, keys, budget):
    """Legacy shim kept for external callers; V1-V16 lives in validate_mission()."""
    cells = [grid[(x, y)] for y in range(n) for x in range(n)]
    m = dict(n=n, cells=cells, guards=[], start=list(start), path=[list(p) for p in path],
             vault=list(vault), keys=keys, ops=[], base={"a": keys[0] if keys else 0},
             limit=budget, seal=sum(keys), slack=max(0, budget - len(path) - 1))
    return validate_mission(m)["ok"], validate_mission(m)["failed"]


# --------------------------------------------------------------------------- #
#  validation invariants V1-V16  (see GAME_SPEC.md §9)
# --------------------------------------------------------------------------- #
INVARIANTS = [
    ("V1", "unique-keys"), ("V2", "unique-board-numbers"), ("V3", "keys-locatable"),
    ("V4", "adjacent-start-step"), ("V5", "adjacent-chain-steps"),
    ("V6", "adjacent-vault-step"), ("V7", "route-not-blocked"),
    ("V8", "vault-reachable"), ("V9", "inside-step-budget"), ("V10", "key-range"),
    ("V11", "chain-integrity"), ("V12", "seal-sum"), ("V13", "letter-a-z"),
    ("V14", "river-crossing"), ("V15", "sight-clear"), ("V16", "route-shape"),
]
INVARIANT_NAMES = dict(INVARIANTS)


def _sight_rays(guards) -> set:
    """Every cell a guard can see, recomputed from the stored rays."""
    out = set()
    for g in guards or []:
        for q in g.get("see", []):
            out.add((q[0], q[1]))
    return out


def validate_mission(m: dict, require_river: bool = False) -> dict:
    """Return {"ok", "results": [16 entries], "failed": [ids]} for one mission."""
    res: Dict[str, Tuple[bool, str]] = {}

    def chk(vid: str, ok: bool, detail: str = ""):
        res[vid] = (bool(ok), detail[:220])

    n = int(m["n"])
    start = tuple(m["start"])
    vault = tuple(m["vault"])
    path = [tuple(p) for p in m["path"]]
    chain = [start] + path + [vault]
    keys = [int(k) for k in m["keys"]]
    cells = {(int(c["x"]), int(c["y"])): c for c in m["cells"]}
    guards = m.get("guards") or []
    ops = m.get("ops") or []
    base = int((m.get("base") or {}).get("a", keys[0] if keys else 0))

    if len(cells) != n * n:
        chk("V1", False, f"board has {len(cells)} cells, expected {n * n}")
        for vid in [v for v, _ in INVARIANTS if v not in res]:
            chk(vid, False, "skipped: malformed board")
        return _pack(res)

    vals = [c["num"] for c in cells.values() if c.get("num") is not None]
    kseq = keys                     # K0 (gate answer) followed by K1 … Kn
    chk("V1", len(set(kseq)) == len(kseq),
        f"{len(kseq)} keys, {len(set(kseq))} distinct")
    chk("V2", len(vals) == len(set(vals)),
        f"{len(vals)} numbers, {len(set(vals))} distinct")
    missing = [k for k in keys if vals.count(k) != 1]
    chk("V3", not missing, f"missing/duplicated key cell: {missing[:4]}")

    chk("V4", bool(path) and man(start, path[0]) == 1,
        "start not adjacent to first link" if not path
        else f"man={man(start, path[0])}")
    bad = [i for i in range(len(path) - 1) if man(path[i], path[i + 1]) != 1]
    chk("V5", not bad, f"non-adjacent hop at index {bad[:4]}")
    chk("V6", bool(path) and man(path[-1], vault) == 1,
        "last link not adjacent to vault" if not path
        else f"man={man(path[-1], vault)}")

    off_route = [f"{_label(p)}:{cells[p]['terrain']}" for p in chain if p in cells
                 and cells[p]["terrain"] in BLOCK_TERRAIN]
    chk("V7", not off_route, f"blocked terrain on solution {off_route[:4]}")

    route = _bfs(cells, n, start, vault)
    chk("V8", route is not None, "no path avoids blocks and sight" if route is None
        else f"BFS {len(route) - 1} steps")
    steps = len(chain) - 1
    chk("V9", steps <= int(m.get("limit", steps)),
        f"{steps} steps vs limit {m.get('limit')}")

    outr = [k for k in keys if not KEY_MIN <= k <= KEY_MAX]
    chk("V10", not outr, f"keys outside {KEY_MIN}-{KEY_MAX}: {outr[:4]}")

    replay, broken, nondiv = base, [], []
    for i, o in enumerate(ops):
        kind, val = o.get("kind"), int(o.get("n", 0))
        if kind == "add":
            replay += val
        elif kind == "sub":
            replay -= val
        elif kind == "mul":
            replay *= val
        elif kind == "div":
            if val <= 0 or replay % val:
                nondiv.append(f"{replay}/{val}")
                broken.append(i + 1)
                break
            replay //= val
        else:
            broken.append(i + 1)
            break
        if replay != keys[i + 1]:
            broken.append(i + 1)
    chk("V11", not broken and not nondiv and base == keys[0],
        f"replay mismatch at {broken[:4]} non-divisible {nondiv[:3]}"
        if broken or nondiv else ("K0 != gate answer" if base != keys[0] else "chain reproducible"))

    seal = int(m.get("seal", -1))
    chk("V12", seal == sum(keys), f"seal {seal} vs Σkeys {sum(keys)}")

    lv, letter = int(m.get("letter_value", -1)), m.get("letter", "")
    chk("V13", 1 <= lv <= 26 and letter == chr(64 + lv), f"value {lv} → {letter!r}")

    sighted = {p for p, c in cells.items() if c.get("sight")}
    rays = _sight_rays(guards)
    rows = sorted({y for (x, y), c in cells.items() if c["terrain"] in ("river", "bridge")})
    bridges = [p for p, c in cells.items() if c["terrain"] == "bridge"]
    if not require_river and not rows:
        chk("V14", True, "no river on this map")
    else:
        rbad = []
        if len(rows) > 1:
            rbad.append(f"{len(rows)} river rows")
        if len(bridges) > 1:
            rbad.append(f"{len(bridges)} bridges")
        if bridges and tuple(bridges[0]) not in path:
            rbad.append("bridge off-path")
        if require_river and not bridges:
            rbad.append("no crossing cell")
        chk("V14", not rbad, "; ".join(rbad) or
            f"row {rows[0] if rows else '-'} crossed once at {bridges[:1]}")
    on_route = [f"{_label(p)}:flag" for p in chain if p in sighted] + \
               [f"{_label(p)}:ray" for p in chain if p in rays]
    chk("V15", not on_route and sighted == rays,
        f"sight touches solution {on_route[:4]}" if on_route else
        ("guard rays disagree with cell flags" if sighted != rays else
         f"{len(sighted)} sighted cells clear"))
    shape = route_shape(start, path, vault)
    chk("V16", shape["turns"] >= MIN_ROUTE_TURNS and shape["rows"] >= MIN_ROUTE_SPAN
        and shape["cols"] >= MIN_ROUTE_SPAN,
        f"{shape['turns']} turns, {shape['rows']} rows x {shape['cols']} cols")
    return _pack(res)


def _label(p: Coord) -> str:
    return f"{'ABCDEFGH'[p[0]] if p[0] < 8 else p[0]}{p[1] + 1}"


def _pack(res: Dict[str, Tuple[bool, str]]) -> dict:
    results = [dict(id=v, name=INVARIANT_NAMES[v], ok=res[v][0], detail=res[v][1])
               for v, _name in INVARIANTS]
    return dict(ok=all(r["ok"] for r in results), results=results,
                failed=[r["id"] for r in results if not r["ok"]])


def book_pages(n_missions: int, per_page: int = 2, cover: bool = True) -> int:
    """Total book pages = optional cover + mission sheets (ceil(n / per_page))."""
    pp = 3 if int(per_page or 2) == 3 else 2
    n = max(0, int(n_missions))
    return (1 if cover else 0) + (n + pp - 1) // pp


def validate_book(book: dict) -> dict:
    """Book-level wrapper around validate_mission + cross-mission checks."""
    per, fails = [], []
    for m in book.get("missions", []):
        r = validate_mission(m, require_river=False)
        per.append(dict(no=m["no"], ok=r["ok"], failed=r["failed"]))
        if not r["ok"]:
            fails.append(f"{m['no']}: {','.join(r['failed'])}")
    nos = [m["no"] for m in book.get("missions", [])]
    letters = [m.get("letter", "") for m in book.get("missions", [])]
    book_issues = []
    if not nos:
        book_issues.append("no missions")
    if len(set(nos)) != len(nos):
        book_issues.append("duplicate mission numbers")
    if any(not ("A" <= (l or "") <= "Z") for l in letters):
        book_issues.append("letter outside A-Z")
    if book.get("code", "") != "".join(letters):
        book_issues.append("secret word does not match mission letters")
    raw_pp = book.get("per_page", 2)
    if raw_pp not in (2, 3):
        book_issues.append("invalid per_page (must be 2 or 3)")
    per_page = 3 if raw_pp == 3 else 2
    cover = book.get("cover", True)
    if not isinstance(cover, bool):
        book_issues.append("invalid cover flag")
        cover = bool(cover)
    expected_pages = book_pages(len(nos), per_page, cover)
    if book.get("pages") != expected_pages:
        book_issues.append("page count mismatch")
    uic = str(book.get("uic", ""))
    if len(uic) != 12 or any(ch not in "0123456789abcdef" for ch in uic.lower()):
        book_issues.append("missing/invalid uic")
    ok = not fails and not book_issues
    return dict(ok=ok, missions=per, book_issues=book_issues,
                checked=len(nos) * len(INVARIANTS),
                failed=[f"{m['no']}:{','.join(p['failed'])}" for m, p in
                        zip(book.get("missions", []), per) if p["failed"]])



# --------------------------------------------------------------------------- #
#  CPU-only difficulty model (online SGD logistic regression, pure python)
# --------------------------------------------------------------------------- #
class DifficultyModel:
    FEATURES = ["chain", "grid", "muldiv", "decoys", "guards",
                "sight", "tight", "blocks", "magnitude"]
    PRIOR = [1.15, 0.55, 0.85, 0.45, 0.70, 0.55, 0.60, 0.35, 0.30]
    BIAS = -2.05

    def __init__(self, state: Optional[dict] = None):
        s = state or {}
        self.w = list(s.get("w", self.PRIOR))
        self.b = float(s.get("b", self.BIAS))
        self.n = int(s.get("n", 0))
        self.lr = float(s.get("lr", 0.35))
        self.loss = float(s.get("loss", 0.0))

    @staticmethod
    def features(m: dict) -> List[float]:
        n = m["n"]
        cells = n * n
        ops = m["ops"]
        md = sum(1 for o in ops if o["kind"] in ("mul", "div")) / max(1, len(ops))
        numbered = sum(1 for c in m["cells"] if c["num"] is not None)
        sight = sum(1 for c in m["cells"] if c["sight"])
        blocks = sum(1 for c in m["cells"] if c["terrain"] in BLOCK_TERRAIN)
        return [
            len(ops) / 10.0,
            n / 10.0,
            md,
            numbered / cells,
            len(m["guards"]) / 4.0,
            sight / cells,
            1.0 - min(1.0, m["slack"] / 4.0),
            blocks / cells,
            (sum(m["keys"]) / max(1, len(m["keys"]))) / 70.0,
        ]

    def predict(self, m: dict) -> float:
        x = self.features(m)
        z = self.b + sum(w * v for w, v in zip(self.w, x))
        return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))

    def update(self, m: dict, target: float) -> float:
        x = self.features(m)
        s = self.predict(m)
        err = s - target
        g = 2.0 * err * s * (1.0 - s)
        self.w = [w - self.lr * g * v for w, v in zip(self.w, x)]
        self.b -= self.lr * g
        self.n += 1
        self.loss = 0.9 * self.loss + 0.1 * (err ** 2)
        return s

    def state(self) -> dict:
        return dict(w=self.w, b=self.b, n=self.n, lr=self.lr, loss=self.loss)

    def band(self, score: float) -> str:
        return "easy" if score < 0.40 else ("medium" if score < 0.70 else "hard")


# --------------------------------------------------------------------------- #
#  AI backends — flavour text ONLY
# --------------------------------------------------------------------------- #
TA_TPL = [
    "<b>{time}</b> — {place}. {n} கண்ணிகள் கொண்ட சங்கிலி உன்னைக் காத்திருக்கிறது. ஒரு சாவி தவறினால் இறுதி வரை தெரியாது!",
    "<b>{time}</b> — {place}. காவலர்கள் உறங்குகிறார்கள், ஆனால் அவர்கள் பார்வை சிவப்பாக அச்சிடப்பட்டுள்ளது. மெதுவாகக் கணக்கிடு.",
    "<b>{time}</b> — {place}. பெட்டகம் தொலைவில் தெரிகிறது. வழி உன் கணக்கில் மட்டுமே உள்ளது — ஊகம் வேலை செய்யாது!",
    "<b>{time}</b> — {place}. ஒவ்வொரு எண்ணும் ஒரு அடி. ஒவ்வொரு அடியும் ஒரு முடிவு. சங்கிலியை நம்பு, தளபதி.",
]
EN_TPL = [
    "<b>{time}</b> — {place}. A chain of {n} links awaits. One wrong key and you will only learn it at the very end!",
    "<b>{time}</b> — {place}. The guards sleep, but their sight is printed in red. Calculate slowly.",
    "<b>{time}</b> — {place}. The vault glimmers in the distance. The route lives only inside your arithmetic.",
    "<b>{time}</b> — {place}. Every number is a step. Every step is a decision. Trust the chain, commander.",
]
PLACES_TA = ["எல்லைச் சோதனைச் சாவடி", "ஆற்றுப் பாலம்", "மலைக் கோட்டை",
             "கைவிடப்பட்ட ரேடார் நிலையம்", "இரும்புத் தலைமையகம்", "மணல் பதுங்கறை"]
PLACES_EN = ["border checkpoint", "river bridge", "mountain fort",
             "abandoned radar post", "iron headquarters", "sandbag bunker"]
TIMES = ["05:00", "12:30", "17:45", "23:00", "02:15", "04:40"]


class AI:
    """Flavour-text provider. Always falls back to local templates."""

    def __init__(self, backend="local", model="", base_url="", api_key="",
                 gguf_path="", threads=0, timeout=25):
        self.backend = (backend or "local").lower()
        self.model = model or ""
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key or os.environ.get("CHAINBOOK_API_KEY", "")
        self.gguf_path = gguf_path
        self.threads = threads or max(1, (os.cpu_count() or 2) - 1)
        self.timeout = timeout
        self._llm = None
        self.last_error = ""

    # ---------- public ----------
    def briefing(self, mission: dict, lang: str, seed: int) -> str:
        rng = random.Random(seed)
        local = self._local(mission, lang, rng)
        if self.backend == "local":
            return local
        prompt = self._prompt(mission, lang)
        try:
            if self.backend == "ollama":
                txt = self._ollama(prompt)
            elif self.backend == "openai":
                txt = self._openai(prompt)
            elif self.backend == "gguf":
                txt = self._gguf(prompt)
            else:
                return local
            txt = " ".join((txt or "").split())
            if 20 <= len(txt) <= 420:
                return txt
            self.last_error = "response length out of range"
        except Exception as exc:                       # noqa: BLE001
            self.last_error = f"{type(exc).__name__}: {exc}"[:200]
        return local

    def health(self) -> dict:
        out = dict(backend=self.backend, model=self.model, ok=False, note="")
        if self.backend == "local":
            out.update(ok=True, note="Local templates — no network, CPU only.")
        elif self.backend == "ollama":
            try:
                req = urllib.request.Request(f"{self.base_url or 'http://127.0.0.1:11434'}/api/tags")
                with urllib.request.urlopen(req, timeout=6) as r:
                    data = json.loads(r.read().decode())
                names = [m.get("name", "") for m in data.get("models", [])]
                out.update(ok=True, note=f"{len(names)} model(s)", models=names[:12])
            except Exception as exc:                   # noqa: BLE001
                out.update(note=f"{type(exc).__name__}: {exc}"[:160])
        elif self.backend == "openai":
            out.update(ok=bool(self.base_url and self.api_key),
                       note="Needs base URL + API key." if not (self.base_url and self.api_key) else "Configured.")
        elif self.backend == "gguf":
            try:
                import llama_cpp                        # noqa: F401
                out.update(ok=os.path.isfile(self.gguf_path),
                           note="llama-cpp-python present." if os.path.isfile(self.gguf_path)
                           else "GGUF file not found.")
            except Exception as exc:                   # noqa: BLE001
                out.update(note=f"llama-cpp-python missing: {exc}"[:160])
        return out

    # ---------- internals ----------
    def _local(self, m, lang, rng):
        tpl = rng.choice(TA_TPL if lang == "ta" else EN_TPL)
        place = rng.choice(PLACES_TA if lang == "ta" else PLACES_EN)
        return tpl.format(time=rng.choice(TIMES), place=place, n=len(m["keys"]))

    def _prompt(self, m, lang):
        langname = "Tamil" if lang == "ta" else "English"
        return (
            f"Write ONE short mission briefing (max 45 words) in {langname} for a "
            f"paper puzzle war-game called Chain Key. Mission {m['no']}, codename {m['name_en']}, "
            f"grid {m['n']}x{m['n']}, {len(m['keys'])} chain links, {len(m['guards'])} guards. "
            "Tone: tense, encouraging, kid-friendly (age 13+). No spoilers, no numbers, "
            "no markdown, no lists. Output only the briefing sentence(s)."
        )

    def _post(self, url, payload, headers):
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", **headers}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode())

    def _ollama(self, prompt):
        base = self.base_url or "http://127.0.0.1:11434"
        data = self._post(f"{base}/api/chat", dict(
            model=self.model or "qwen2.5:1.5b-instruct",
            messages=[dict(role="user", content=prompt)],
            stream=False,
            options=dict(temperature=0.75, num_predict=110, num_ctx=1024)), {})
        return data.get("message", {}).get("content", "")

    def _openai(self, prompt):
        data = self._post(f"{self.base_url}/chat/completions", dict(
            model=self.model or "gpt-4o-mini",
            messages=[dict(role="user", content=prompt)],
            max_tokens=110, temperature=0.75),
            {"Authorization": f"Bearer {self.api_key}"})
        return data["choices"][0]["message"]["content"]

    def _gguf(self, prompt):
        from llama_cpp import Llama
        if self._llm is None:
            self._llm = Llama(model_path=self.gguf_path, n_ctx=2048,
                              n_threads=self.threads, n_gpu_layers=0, verbose=False)
        out = self._llm.create_chat_completion(
            messages=[dict(role="user", content=prompt)],
            max_tokens=110, temperature=0.75)
        return out["choices"][0]["message"]["content"]


# --------------------------------------------------------------------------- #
#  mission + book generation
# --------------------------------------------------------------------------- #
NAMES_TA = {"easy": ["பயிற்சி முகாம்", "முதல் கண்ணி", "அமைதிப் பாதை", "விடியல் ஊடுருவல்"],
            "medium": ["ஆற்றுச் சங்கிலி", "காவல் கோடு", "மணல் பதுங்கறை", "இரவு ரோந்து"],
            "hard": ["மலைச் சங்கிலி", "இரும்பு இதயம்", "இறுதி ஊடுருவல்", "நிழல்ப் புயல்"]}
NAMES_EN = {"easy": ["Training Camp", "First Link", "Silent Path", "Dawn Infiltration"],
            "medium": ["River Chain", "Guard Line", "Sandbag Bunker", "Night Patrol"],
            "hard": ["Mountain Chain", "Iron Heart", "Final Infiltration", "Shadow Storm"]}


def generate_mission(diff: str, idx: int, seed: int, ai: AI, lang: str,
                     model: DifficultyModel, autotune: bool = True,
                     grid_override: int = 0) -> dict:
    spec = dict(DIFF_SPEC[diff])
    best = None
    tries = 8 if autotune else 1
    for t in range(tries):
        jr = random.Random(seed * 7919 + idx * 131 + t * 17)
        s = dict(spec)
        if t:
            s["chain"] = max(4, spec["chain"] + jr.choice([-1, 0, 1]))
            s["guards"] = max(0, spec["guards"] + jr.choice([-1, 0, 1]))
            s["blocks"] = max(1, spec["blocks"] + jr.choice([-2, 0, 2]))
            s["slack"] = max(1, spec["slack"] + jr.choice([-1, 0, 1]))
        if grid_override:
            s["n"] = grid_override
        m = _attempt(s, diff, idx, seed + t * 101, ai, lang)
        if m is None:
            continue
        score = model.predict(m)
        m["difficulty_score"] = round(score, 4)
        m["difficulty_band"] = model.band(score)
        err = abs(score - spec["target"])
        if best is None or err < best[0]:
            best = (err, m)
        if err < 0.06:
            break
    if best is None:
        m = _attempt(dict(DIFF_SPEC[diff]), diff, idx, seed, ai, lang, relax=True)
        if m is None:
            raise RuntimeError(f"generation failed for {diff} #{idx}")
        m["difficulty_score"] = round(model.predict(m), 4)
        m["difficulty_band"] = model.band(m["difficulty_score"])
        best = (0, m)
    return best[1]


def _attempt(spec, diff, idx, seed, ai, lang, relax=False) -> Optional[dict]:
    require_river = bool(spec.get("river")) and not relax
    for attempt in range(90):
        rng = random.Random(seed * 1000003 + idx * 9176 + attempt * 31)
        n = spec["n"]
        built = _make_path(rng, n, spec["chain"])
        if not built:
            continue
        start, path, vault = built
        base = None
        for _ in range(40):                       # K0 must be printable in one cell (V10)
            q = rng.choice(QUESTION_BANK)(rng, lang)
            if KEY_MIN <= int(q["a"]) <= KEY_MAX:
                base = q
                break
        if base is None:
            continue
        keys, ops = _make_chain(rng, base["a"], len(path), spec["kind"])
        grid, guards = _build_map(rng, n, start, path, vault, spec)
        _numbers(rng, grid, path, keys, n)
        budget = len(path) + 1 + spec["slack"]
        cells = [grid[(x, y)] for y in range(n) for x in range(n)]
        m = dict(
            no=f"{idx + 1:02d}", idx=idx, difficulty=diff, n=n,
            name_ta=rng.choice(NAMES_TA[diff]), name_en=rng.choice(NAMES_EN[diff]),
            base=base, keys=[base["a"]] + keys,
            ops=[dict(kind=o.kind, n=o.n, label=o.label(), cost=o.cost()) for o in ops],
            start=list(start), path=[list(p) for p in path], vault=list(vault),
            cells=cells, guards=guards, limit=budget,
            gold=len(path) + 1, silver=budget, slack=spec["slack"],
            seal=sum([base["a"]] + keys), last=keys[-1],
        )
        m["letter_offset"] = max(0, m["last"] - rng.randint(1, 26))
        m["letter_value"] = m["last"] - m["letter_offset"]
        m["letter"] = chr(64 + m["letter_value"])
        report = validate_mission(m, require_river=require_river)
        if not report["ok"]:
            continue
        m["validation"] = report["results"]
        m["brief"] = ai.briefing(m, lang, seed + idx * 7)
        return m
    return None


def _parse_bool(v, default: bool = True) -> bool:
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() not in ("0", "false", "no", "off", "")
    return bool(v)


def generate_book(params: dict, model: DifficultyModel,
                  ai: Optional[AI] = None) -> dict:
    t0 = time.time()
    seed = int(params.get("seed") or random.randrange(1, 999_999))
    lang = params.get("lang", "en")
    counts = params.get("counts", {"easy": 3, "medium": 5, "hard": 2})
    try:
        per_page = 3 if int(params.get("per_page", 2)) == 3 else 2
    except (TypeError, ValueError):
        per_page = 2
    cover = _parse_bool(params.get("cover", True), True)
    ai = ai or AI()
    order: List[str] = []
    for d in ("easy", "medium", "hard"):
        order += [d] * max(0, min(40, int(counts.get(d, 0))))
    if not order:
        order = ["easy"]
    missions = []
    for i, d in enumerate(order):
        missions.append(generate_mission(
            d, i, seed, ai, lang, model,
            autotune=bool(params.get("autotune", True)),
            grid_override=int(params.get("grid", 0) or 0)))
    code = "".join(m["letter"] for m in missions)
    book = dict(
        version=VERSION, seed=seed, lang=lang,
        title=params.get("title") or ("நிழல் வீரன் — தொடர்ச் சாவி" if lang == "ta"
                                      else "SHADOW STRIKE — CHAIN KEY"),
        subtitle=params.get("subtitle") or ("தொடர்ச் சாவி போர் புத்தகம்" if lang == "ta"
                                            else "The Chain-Key War Book"),
        owner=params.get("owner", ""),
        theme=params.get("theme", "light"),
        page_size=params.get("page_size", "A4"),
        per_page=per_page, cover=cover,
        counts={d: order.count(d) for d in ("easy", "medium", "hard")},
        missions=missions, code=code,
        uic=uuid.uuid4().hex[:12],
        pages=book_pages(len(missions), per_page, cover),
        ai_backend=ai.backend, ai_model=ai.model,
        created=int(time.time()),
        build_ms=int((time.time() - t0) * 1000),
    )
    return book


# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Chain Book Forge — offline demo")
    ap.add_argument("--easy", type=int, default=3)
    ap.add_argument("--medium", type=int, default=5)
    ap.add_argument("--hard", type=int, default=2)
    ap.add_argument("--lang", default="en", choices=["ta", "en"])
    ap.add_argument("--theme", default="light", choices=["light", "dark", "ink"])
    ap.add_argument("--seed", type=int, default=20261220)
    ap.add_argument("--out", default="chainbook")
    ap.add_argument("--per-page", type=int, default=2, choices=[2, 3],
                    help="Mission games printed per page (2 or 3)")
    ap.add_argument("--no-cover", action="store_true", help="Do not include the front cover page")
    ap.add_argument("--guide", action="store_true", help="Also export the separate rules/formula guide (guide.html/.pdf)")
    a = ap.parse_args()
    mdl = DifficultyModel()
    bk = generate_book(dict(counts=dict(easy=a.easy, medium=a.medium, hard=a.hard),
                            lang=a.lang, theme=a.theme, seed=a.seed,
                            per_page=a.per_page, cover=not a.no_cover), mdl)
    from exporters import to_html, to_pdf, guide_html, guide_pdf
    open(a.out + ".html", "w", encoding="utf-8").write(to_html(bk))
    try:
        open(a.out + ".pdf", "wb").write(to_pdf(bk))
        print("PDF OK")
    except Exception as e:                              # noqa: BLE001
        print("PDF skipped:", e)
    if a.guide:
        gbase = "chainkey_guide_" + a.lang
        open(gbase + ".html", "w", encoding="utf-8").write(guide_html(a.lang, a.theme))
        try:
            open(gbase + ".pdf", "wb").write(guide_pdf(a.lang, a.theme))
            print(f"Guide PDF OK -> {gbase}.pdf")
        except Exception as e:                          # noqa: BLE001
            print("Guide PDF skipped:", e)
        print(f"Guide HTML -> {gbase}.html")
    print(f"OK {bk['pages']} pages, {len(bk['missions'])} missions, "
          f"{bk['build_ms']} ms -> {a.out}.html/.pdf")