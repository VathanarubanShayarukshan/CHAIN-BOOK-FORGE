# CHAIN KEY / நிழல் வீரன் — Game & Engineering Specification

**Version:** 1.0.0 · **Status:** normative · **Audience:** humans **and** code agents

> This file is the single source of truth. If code and this file disagree, either the
> code is wrong or this file must be updated **in the same change**. Never silently
> diverge. Read this file before touching `bookgen.py`, `exporters.py`, `agent.py`.

---

## 1. Identity

| Field | Value |
|---|---|
| Product | Chain Book Forge — a puzzle-book generator |
| Game | **Chain Key** (Tamil: தொடர்ச் சாவி), themed **நிழல் வீரன் / Shadow Strike** |
| Genre | Single-player, pencil-and-paper logic + arithmetic pathfinding |
| Medium | Printed A4 book (or HTML/MD viewer). No app at play time. |
| Audience | Grade 9 Sri Lankan students (age 13+), cadet/civil-defence style framing |
| Runtime | Python 3.9+, 100% CPU, offline-first |

### 1.1 Design pillars (never violate)

1. **Determinism.** Same `(seed, params)` ⇒ byte-identical maps, keys and answers.
2. **Provability.** Every mission passes invariants **V1–V15** before it can be saved or exported.
3. **Silent failure & server-only Vault.** A wrong key never announces itself; the
   player only discovers the mistake at the seal / secret-word stage. No answer is printed
   on the puzzle page — and the Vault (answer sheet) is never inside the book at all: it is
   fetched separately from the server with the book's UIC.
4. **CPU-only, no heavy ML.** No GPU, no `numpy`, no `scikit-learn`, no downloads.
5. **AI never touches truth.** Optional LLMs write *flavour text only*. Maths, maps, keys,
   validation and exports are produced by our own algorithms.
6. **No arbitrary execution.** Agents/tools are allow-listed; no shell, no eval, writes only
   under `exports/`.

---

## 2. Player experience

### 2.1 Turn sequence (4 steps per mission)

1. **Gate (வாயில்).** Solve one Grade-9 question → base key `K₀`.
2. **Chain (சங்கிலி).** Apply the mission's operation table to get `K₁ … Kₙ`.
3. **Route (வழி).** From **START (நீ)**, walk to the cell containing `K₁`, then `K₂`, … —
   one cell per step, orthogonal moves only, never entering blocked or sighted cells.
4. **Vault (பெட்டகம்).** After `Kₙ` enter the 🔒 cell. Record steps, seal and letter.

### 2.2 Movement rules

- Orthogonal moves only (up/down/left/right). No diagonals, no jumping.
- **One cell = one step.** Steps are counted against the medal budget (§6.4).
- A step onto `mtn`, `wall`, `river`, `guard` or any cell inside a guard's sight is illegal.
- `forest` and `bridge` are walkable. `forest` blocks sight but not movement.
- The player may pass through a numbered cell that is *not* the next key — it is a decoy,
  and doing so silently ruins the rest of the chain.

### 2.3 Winning a mission

The player writes the seal (sum of all keys) and the letter derived from the last key.
Both must match the **Vault** (இறுதிப் பெட்டகம் / `VERIFY HERE ONLY`) — which is *not printed in
the book*: it lives on the server and is retrieved only by entering the book's **UIC** in the
download area (§11.1). Matching ⇒ mission cleared.

---

## 3. The chain-key security model

### 3.1 Why it cannot be bypassed

`Kᵢ` is derived only from `Kᵢ₋₁`. Guessing a later key without solving the earlier step is
impossible; skipping a step corrupts every later cell lookup. There is no local feedback —
errors compound and surface only at the final verification object.

### 3.2 Chain mathematics

```
K₀ = answer(gate question)                    # positive integer
Kᵢ = opᵢ(Kᵢ₋₁),  i = 1..n,  opᵢ ∈ {+, −, *, %}
```
Only BODMAS symbols are ever printed: `+`, `−`, `*`, `%` (and parentheses), e.g.
`K₂ = 24 * 2`, `K₃ = 48 % 4`. `%` denotes the exact-division (`div`) operation;
`*` is multiplication (`mul`).

Hard numeric contract for **every** key:

- `KEY_MIN = 3 ≤ Kᵢ ≤ KEY_MAX = 99` (two-digit, printable in one cell)
- all `Kᵢ` pairwise distinct (⇒ V1)
- `%` is legal only when `Kᵢ₋₁ % d == 0` **and** `Kᵢ₋₁ // d ≥ KEY_MIN` (⇒ V11)
- `−` is legal only when the result stays `≥ KEY_MIN`
- operation difficulty weights: `+ 0.15`, `− 0.20`, `* 0.50`, `% 0.75`

Band → operation pool: `simple` = `{+, −}`, `mixed` = `{+, −, *, %}`.

### 3.3 Verification objects

| Object | Formula | Purpose |
|---|---|---|
| Seal | `seal = Σ Kᵢ` (i = 0..n) | detects any single arithmetic slip |
| Letter | `offset = last − v`, `letter = chr(64 + v)`, `1 ≤ v ≤ 26` | detects a wrong *last* key |
| Secret word | `code = concat(letter of every mission)` | detects a wrong mission order/content |
| Step count | `gold ≤ steps ≤ silver` | detects an inefficient/invalid route |

---

## 4. Board model

- Grid is `n × n`, `n ∈ {6, 7, 8}` (an explicit `grid` override may raise it to 9).
- Coordinates are `(x, y)` with `x, y ∈ [0, n)`; `x` grows right, `y` grows **down**
  (row 0 is the top edge). Display labels use `A…H` for `x` and `1…n` for `y`
  (e.g. `(0,0)` → `A1`, bottom-left start row is `y = n-1`).
- Manhattan distance: `man(a,b) = |ax−bx| + |ay−by|`. Neighbours are the 4 orthogonal cells.
- **START** is always on the bottom row (`y = n-1`). **VAULT** is an unused cell
  orthogonally adjacent to the last path cell.

### 4.1 Terrain

| Terrain | Walkable | Blocks movement | Blocks sight | Numberable |
|---|---|---|---|---|
| `grass` | ✔ | | | ✔ |
| `forest` | ✔ | | ✔ | ✔ |
| `bridge` | ✔ | | | ✔ |
| `mtn` | ✘ | ✔ | ✔ | ✘ |
| `river` | ✘ | ✔ | | ✘ |
| `wall` | ✘ | ✔ | ✔ | ✘ |
| `guard` | ✘ | ✔ | ✔ | ✘ |
| `start` / `vault` | ✔ | | | marker only |

Code sets (authoritative, `bookgen.py`):

```python
BLOCK_TERRAIN = {"mtn", "river", "wall", "guard"}
SIGHT_BLOCK   = {"mtn", "wall", "forest", "guard"}
NUMBERABLE    = {"grass", "bridge", "forest"}
```

`river` is intentionally **not** in `SIGHT_BLOCK`: sight rays may pass over water, which
keeps bridges tactically interesting.

### 4.2 Guard sight (raycasting)

For a guard at `p` facing unit vector `d` with reach `r ∈ [2,3]`:

```
cur = p
repeat r times:
    cur = cur + d
    if cur outside grid: stop
    if grid[cur].terrain in SIGHT_BLOCK: stop
    mark cur.sight = True; append cur to ray
```

Guards are placed **only on grass, never on a solution cell**, and a candidate is rejected
if any ray cell touches the solution (`protected = path ∪ {start, vault}`). `sight` is a
boolean on the cell *and* the full ray is stored in `mission.guards[].see` so that the
validator can double-check flags against rays (V15).

### 4.3 River rule

At most **one** river row exists. A row `r` may become the river only if the solution path
crosses it **exactly once** and `r ∉ {start.y, vault.y}`. All cells of that row become
`river` except the single crossing cell, which becomes `bridge` and must lie on the path.
When the band requests a river but none fits, generation retries; `relax=True` (final
fallback) accepts a river-less map.

---

## 5. Maths layer — Grade 9 (Sri Lankan) syllabus

Ten templates, each returning **a positive integer answer** in a printable range.
`QUESTION_BANK` in `bookgen.py` is the registry; adding a topic = adding one function.

| # | Topic (EN) | Topic (TA) | Template shape | Answer range |
|---|---|---|---|---|
| 1 | Percentage | சதவீதம் | `p% of W` , `W·p % 100 == 0` | 1–60 |
| 2 | Mean | சராசரி | `mean(a, a+d, a+2d)` = middle term | 3–15 |
| 3 | Pythagoras | பிதாகரஸ் | Pythagorean triple, find hypotenuse or leg | 3–29 |
| 4 | Indices | சுட்டிகள் | `bᵐ * bⁿ = b^?` or `bᵐ + bⁿ` | 2–34 |
| 5 | Identity | முற்றொருமை | `(x+a)(x−a) = x²−?` or `(x+a)²` | 4–81 |
| 6 | Equation | சமன்பாடு | `ax + b = c → x` | 2–12 |
| 7 | Speed | வேகம் | `d km / v km/h = ? h` | 2–6 |
| 8 | Circle | வட்டம் | `r ∈ {7,14}`, `C = 2·(22/7)·r` | 44 / 88 |
| 9 | Scale | அளவுத்திட்டம் | `1 : 50 000 → c cm = ? km` | 1–5 |
| 10 | Standard form | நியம வடிவம் | `ax² + bx + c = 0 → c` | 1–25 |

Contract of a question dict:

```python
dict(topic_ta=str, topic_en=str, q_ta=str, q_en=str, a=int)   # a > 0
```

The gate answer `a` seeds `K₀`; `a` is then transformed by the chain rules, so `K₀` may be
outside 3–99 only if… it never is: `_make_chain` starts from `a`, but **`a` itself must lie
in `[KEY_MIN, KEY_MAX]`** (V10 covers `K₀`). Templates above that could exceed 99 (Identity
81, Circle 132) are only used as `K₀` after the range check inside `_attempt` rejects them.

---

## 6. Generation algorithm

```
DIFF_SPEC = {
  easy:   n=6 chain=5 guards=0 blocks=3 forests=2 river=False slack=3 kind=simple target=0.24
  medium: n=7 chain=7 guards=1 blocks=5 forests=2 river=True  slack=2 kind=mixed  target=0.55
  hard:   n=8 chain=9 guards=2 blocks=8 forests=3 river=True  slack=1 kind=mixed  target=0.83
}
```

Per mission (`generate_mission`):

1. `autotune=True` → up to 8 attempts, each mutating `chain/guards/blocks/slack` ±small.
2. Inside `_attempt`, up to 90 rebuilds:
   `_make_path` (randomised DFS, length = chain) → gate question → `_make_chain` →
   `_build_map` (river → blocks → forests → guards+sight) → `_numbers` → **V1–V15**.
3. `DifficultyModel.predict` scores the candidate; the candidate closest to the band
   `target` (tolerance `0.06`, early-exit) is kept.
4. If everything fails, one `relax=True` attempt accepts a river-less map; if that fails too,
   `RuntimeError("generation failed for <band> #<idx>")` is raised — callers must self-heal
   (§16.3).

**Numbers layer (`_numbers`).** Real keys are written on their path cells. Decoys are drawn
from the error set `{k±1, k±2, k±3, k+5, k+7, 2k}` clipped to `[KEY_MIN, KEY_MAX]` and
placed on neighbours of the *previous* correct cell — the cell a player looks at right after
a slip. Remaining numberable cells are filled with unique random values from `4…99`.
All board numbers are unique, so every key is locatable in exactly one cell.

### 6.4 Step budget / medals

```
gold   = len(path) + 1            # the intended route length
silver = gold + slack = limit     # anything above limit = no medal
```

Gold ≤ steps ≤ Silver → gold; steps == Silver → silver; otherwise bronze (still solvable,
just inefficient — but never longer than `limit`, enforced by V9).

---

## 7. Difficulty model (CPU-only, pure Python)

Online **SGD logistic regression**, no third-party maths library.

| # | Feature | Normalisation |
|---|---|---|
| 1 | chain length | `len(ops) / 10` |
| 2 | grid size | `n / 10` |
| 3 | mul/div ratio | `count(mul,div) / max(1,len(ops))` |
| 4 | decoy density | `numbered_cells / n²` |
| 5 | guards | `len(guards) / 4` |
| 6 | sight density | `sighted_cells / n²` |
| 7 | tightness | `1 − min(1, slack/4)` |
| 8 | block density | `blocked_cells / n²` |
| 9 | magnitude | `mean(keys) / 70` |

```
score = sigmoid(b + Σ wᵢxᵢ)            # clamp z to ±30
target(easy/right/hard) = 0.20/0.55/0.88 from user ratings
δ = 2·(score − target)·score·(1 − score)
wᵢ ← wᵢ − lr·δ·xᵢ ;  b ← b − lr·δ ;  loss ← 0.9·loss + 0.1·(score − target)²
band: < 0.40 easy · < 0.70 medium · else hard
```

`PRIOR = [1.15,0.55,0.85,0.45,0.70,0.55,0.60,0.35,0.30]`, `BIAS = −2.05`, `lr = 0.35`.
State persists in SQLite table `model` under key `w`.

---

## 8. AI layer contract

Class `AI` in `bookgen.py`. Backends: `local` (templates, default), `ollama`, `openai`,
`gguf`. Rules:

1. Only the mission **briefing text** may come from a model. Max 45 words, 20–420 chars
   accepted, otherwise treated as failure.
2. Any exception, timeout, or out-of-range output ⇒ **fall back to local templates** and
   record `AI.last_error`. Generation never fails because of the AI layer.
3. The prompt contains no board data other than `n`, link count, guard count, codename.
   The model is never asked to produce numbers, coordinates or answers.
4. `gguf` runs `llama-cpp-python` with `n_gpu_layers=0` (CPU only).

---

## 9. Validation invariants — V1 … V15

`validate_mission(m, require_river=False)` returns
`{"ok": bool, "results": [{"id","name","ok","detail"}, …]}`.
**All 15 must be `ok` before a mission is saved or exported.**

| ID | Name | Predicate | Failure means |
|---|---|---|---|
| V1 | unique-keys | `len(set(keys)) == len(keys)` | a slip silently lands on 2 cells |
| V2 | unique-numbers | every non-null cell number appears once | board is ambiguous |
| V3 | locatable | each key exists among cell numbers | chain leads nowhere |
| V4 | step-start | `man(start, path[0]) == 1` | illegal first hop |
| V5 | step-chain | `man(path[i], path[i+1]) == 1` for all i | illegal hop inside chain |
| V6 | step-vault | `man(path[-1], vault) == 1` | vault unreachable in one hop |
| V7 | clear-route | no cell of `start+path+vault` is in `BLOCK_TERRAIN` | route physically blocked |
| V8 | reachable | BFS (blocked + sight avoided) finds `start → vault` | puzzle unsolvable |
| V9 | budget | `len(chain) − 1 ≤ limit` | medal budget impossible |
| V10 | key-range | `KEY_MIN ≤ k ≤ KEY_MAX` for every key incl. `K₀` | key won't print / won't fit |
| V11 | chain-integrity | replay ops from `base.a` reproduces `keys`; every `%` divides exactly | chain is not derivable |
| V12 | seal | `seal == sum(keys)` | answer key wrong |
| V13 | letter | `1 ≤ letter_value ≤ 26` and `letter == chr(64+letter_value)` | secret word corrupt |
| V14 | river | river rows ≤ 1; each has exactly 1 bridge; bridge ∈ path (hard when `require_river`) | crossing rule broken |
| V15 | sight-clear | no solution cell flagged `sight`, and `guards[].see` never contains a solution cell | guard blocks the only route |

`validate_book(book, …)` aggregates per-mission results and adds book-level checks:
non-empty mission list, unique `no`, letters A–Z, `code == Σ letters`,
`uic` is 12 lowercase hex characters (one per book; used to fetch the Vault), and
`pages == 1 + ceil(len(missions) / 2)` (cover + mission sheets only — the Vault is
**never** part of the book).

Book page layout: cover, then **two games per A4 page** (upper half + lower half, split
by a dashed **✂ CUT HERE** line) in level order (easy → medium → hard, mission numbers
running). There are **no level divider pages** (they wasted a full sheet each), **no
scratch-notes/memo strip**, and **no Vault page in the book**. Each half-slot is a
complete, compact game whose map takes the dominant share of the left side (`.mmap` 55%,
big square SVG ~395 px wide on A4) with a narrower right column (`.mcol`, ≈314 px) whose
rule/key table is 90% of the column width (≈283 px) and whose key-write rows stretch to
fill the slot (`td.wr` inline height 25–44 px), ending in a pinned result strip (`.mres`:
"🏁 When done — Steps ____ · Medal 🥇 🥈 🥉"). The map is still a compact square card, not
a full-page stretch. Each half is self-contained on a fixed A4 sheet (`height: 297mm`), so
duplex printing gives **4 games per sheet** (2 per side); an odd last mission simply sits
alone in the top half of the final sheet. The rules + formula sheet are a **separate
permanent guide** (`guide_html` / `guide_pdf`, default English `lang="en"`, previewed from the
app nav **Guide** and downloaded via the single **📖 Guide HTML** button — there is no duplicate
guide PDF button) and are **not** included in the mission book — regular players who know the
game do not need it.
There is no campaign log and no certificate page.

---

## 10. Data schemas

### 10.1 Book

```jsonc
{
  "version": "1.0.0", "seed": 20261220, "lang": "en|ta",   // default "en"
  "uic": "a1b2c3d4e5f6",            // 12 lowercase hex; displayed A1B2-C3D4-E5F6; == SQLite books.id
  "title": "…", "subtitle": "…", "owner": "…",
  "theme": "light|dark|ink", "page_size": "A4",
  "counts": {"easy": 3, "medium": 5, "hard": 2},
  "missions": [ Mission, … ],
  "code": "ABCD…",                  // secret word, one letter per mission
  "pages": 1 + ceil(len(missions) / 2),   // cover + mission sheets (Vault excluded)
  "ai_backend": "local", "ai_model": "",
  "created": 1735000000, "build_ms": 412
}
```

### 10.2 Mission

```jsonc
{
  "no": "01", "idx": 0, "difficulty": "easy|medium|hard",
  "n": 7, "name_ta": "…", "name_en": "…",
  "base": {"topic_ta":"…","topic_en":"…","q_ta":"…","q_en":"…","a": 12},
  "keys": [12, 24, 21, …],           // K₀ … Kₙ   (len = len(path) + 1)
  "ops":  [{"kind":"mul","n":2,"label":"* 2","cost":0.5}, …],  // len = len(path)
  "start": [x,y], "path": [[x,y], …], "vault": [x,y],
  "cells": [ {"x":0,"y":0,"terrain":"grass","num":57,"sight":false}, … ],  // row-major, n² items
  "guards":[{"x":3,"y":2,"dx":0,"dy":-1,"see":[[3,1],[3,0]]}],
  "limit": 11, "gold": 8, "silver": 11, "slack": 3,
  "seal": 214, "last": 45, "letter_offset": 19, "letter_value": 26, "letter": "Z",
  "brief": "…", "difficulty_score": 0.53, "difficulty_band": "medium"
}
```

`cells` is the only positional truth: `cells[y*n + x]`, and every cell carries its own
`x`/`y`. Exporters must look cells up by `(x,y)`, never by list index arithmetic.

### 10.3 SQLite (`chainbook.db`)

```sql
books(id TEXT PRIMARY KEY, created INT, title TEXT, params TEXT, book TEXT)
ratings(id INTEGER PRIMARY KEY AUTOINCREMENT, book_id TEXT, idx INT, target REAL, score REAL, ts INT)
model(k TEXT PRIMARY KEY, v TEXT)                 -- key 'w' = DifficultyModel.state() JSON
agent_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INT, query TEXT, plan TEXT,
           status TEXT, ms INT, book_id TEXT, detail TEXT)
agent_prefs(key TEXT PRIMARY KEY, value TEXT, updated INT)   -- learned user defaults
```

`books.id` **is** the book's UIC (12 hex). Legacy rows saved before UICs existed are read
with `uic = id`. The Vault is derived on demand from the stored mission data (`seal`,
`letter_offset`, `code`) and served only through the Vault routes (§12.1), so no book export
can contain it.

---

## 11. Export formats

| Format | Function | Notes |
|---|---|---|
| HTML | `to_html(book, preview=False)` | fully self-contained: inline CSS + inline SVG maps, no CDN at print time; **never contains the Vault** |
| Markdown | `to_markdown(book)` | SVG map grid per mission; **no answers / seal / letter / Vault content** (only a pointer to the Vault + UIC) |
| JSON | `to_json(book)` | `ensure_ascii=False`, indent 2 — **redacted** (`public_book`: no `keys`, `path`, `seal`, `last`, letter fields, `base.a`, `validation` or `code`; adds `"answers_withheld": true`); `to_json(book, redact=False)` is the raw internal dump, never served |
| PDF | `to_pdf(book, engine="auto")` | `playwright` (headless Chromium print — perfect Tamil) → `weasyprint` → `reportlab` (ASCII-folded) → raise; page count = `book["pages"]` |
| Vault HTML | `vault_html(book, preview=False)` | **separate** `VERIFY HERE ONLY` answer sheet, never bundled; served by UIC |
| Vault PDF | `vault_pdf(book, engine="auto")` | separate ReportLab Vault PDF: 1 page (`missions ≤ 24`) or 2 pages (`> 24`: seal check / letter check + secret-word boxes) |
| Guide HTML | `guide_html(lang, theme)` | 2-page rules+formula sheet, separate from the book |
| Guide PDF | `guide_pdf(lang, theme, engine="auto")` | permanent separate guide PDF (not bundled into mission books) |
| Helpers | `uic_display(uic)` | `"a1b2c3d4e5f6"` → `"A1B2-C3D4-E5F6"` |

Themes: `light`, `dark`, `ink` (ink-saver, near-monochrome for photocopying) — see
`exporters.THEMES`.

PDF engine auto-detection (`exporters.pdf_engine()`): **playwright** (requires the
`playwright` package plus a Chromium binary — Playwright's own download, a system
Chrome/Edge, or `CHAINBOOK_CHROMIUM`) → **weasyprint** (if importable) → **reportlab** →
`none`. The Playwright renderer loads the self-contained HTML into headless Chromium and
prints with `print_background=True`, `prefer_css_page_size=True` (A4, zero margin) so the
`@page`/`.page` layout is preserved and Tamil shaping is native.

### 11.1 Vault & UIC (anti-cheat rule)

Every generated book carries a unique **Book UIC** (12 lowercase hex, shown as
`XXXX-XXXX-XXXX` on the cover plate, footer, preview bar, app stats and library list). The
**Vault** (`VERIFY HERE ONLY` / `🔒 இறுதிப் பெட்டகம்`) holds the seal check table, the
letter check table and the secret-word boxes. It is **never** part of the book exports
(HTML/PDF/MD/JSON) — the cover and every mission sheet only say that the Vault is separate
and is fetched with the UIC. The user retrieves it separately in the download area by
typing the UIC (`GET /api/book/<uic>/vault/preview` or `.../vault/download/{html,pdf}`);
lookup accepts any case/dashes and normalises strictly to 12 hex chars, unknown UIC ⇒ 404.

### 11.2 Layout notes

**Two games per A4 page** (sheet), ordered easy → medium → hard (no level divider pages,
no scratch-notes strip, no Vault page). Each page is `<section class='page sheet'>` with
two `.mslot` halves (each `height: calc(50% - 8px)`) separated by a dashed `.cut` line
(✂ CUT HERE); an odd final mission keeps the top half only. Inside a `.mslot`: compact
title strip (`.mph`), brief (`.mbrief`), then `.mrow` — a square SVG map card on the left
(`.mmap`, 55% width, drawn square and centred) and a narrower right column (`.mcol`,
≈314 px) with gate (`.mgate`), rule/key table (`width:90%`, colgroup 15/47/38, key-write
rows `td.wr` inline-height 25–44 px so they stretch to fill the slot), warning, step track,
medals and a bottom-pinned result strip (`.mres`). On screen and in print pages are fixed
`height: 297mm` (`overflow:hidden`) — exactly two games per sheet side, so duplex printing
gives **4 games per sheet**. Only the cover is a full page inside the book.

**Cover** (`<section class='page cover'>`): brand bar with the **BOOK UIC** plate, kicker,
big title, accent rule, subtitle, chain-example chips, 4 "how to play" cards, then a
two-card middle: left = mission index (1 column ≤ 12 missions, 2 columns above; rows cap at
44 px; three medal tick circles per row in 1-column mode) + **secret-word letter boxes**
(one box per mission, numbered, smaller when > 24) with hint; right = field notes: medal
scoring, legend, a worked 3×3 **example mini-map** (`example_svg`) with step-by-step lines,
"how the chain works", "before you start" checklist and the vault note. Bottom row:
commander signature plate + meta plate (seed, missions, pages, level counts).

**Vault** (`<section class='page vault'>`): full pages, rendered only by `vault_html` /
`vault_pdf`. 1–24 missions ⇒ one page (`.tblwrap` flex wrappers stretch the check tables
and the word boxes fill the height; `dense` typography above 16 missions). More than 24
missions ⇒ **two pages**: page 1 = seal check table, page 2 = letter check table + secret
word boxes, each with header, warning and `Page n / 2` footer. The ReportLab fallback
(`_reportlab_vault_pdf`) mirrors this (row heights derived from the free span, centred when
small, wrapped centred word boxes, 2 pages when `missions > 24`).

The ReportLab book fallback (`_reportlab_pdf`) renders the same layout: a full **cover**
(brand + UIC plate, hero block: kicker / big title / accent rule / subtitle / chain chips /
4 how-to cards, index card with medal ticks & 2-col grid + numbered secret-word boxes at its
bottom, field-notes card with legend, worked 3×3 example map, chain explainer, checklist
and pinned vault note, commander + meta plates) and `draw_half()` per game (title strip, optional brief, square map card
left, gate / narrow rule table with stretched rows / warning / step track / medals / result
strip right, per-game footer strip), with a dashed CUT HERE line between the halves (no
memo, no dividers, no Vault, single pass — never duplicated pages).

---

## 12. Web app contract

### 12.1 Main app (`app.py`)

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | main UI — **English** labels; form field order: mission counts → Language (default **English**, Tamil optional) / Paper → Theme → Seed / Grid size → ML auto-tune → Title *(optional)* → Commander name *(optional · printed on the cover)* → ⚡ Generate book; preview iframe + level-grouped mission list + **Vault box** (enter a book UIC → Preview / PDF); download area has PDF/HTML/MD/JSON + Vault + a single **📖 Guide HTML** button (no guide PDF button); ⚙️ settings modal holds the AI (story-only), 📚 library, 🧠 ML model and 🩺 system-health panels |
| GET | `/favicon.ico` | shortcut icon (`assets/chain-book-forge.ico`; 404 if the file is missing) |
| GET | `/api/health` | versions, optional deps, PDF engine, model state |
| GET | `/api/guide/preview?lang=en&theme=light` · `/api/guide/download/{html,pdf}?lang=en&theme=light` | guide preview/download; `lang` defaults to `en`, `ta` optional |
| POST | `/api/generate` | body = params → `{id, uic, pages, code, missions[…]}` (`uic` displayed `XXXX-XXXX-XXXX`; `books.id` is the raw 12-hex UIC, collision-checked before insert; missing `lang` defaults to `en`) |
| GET | `/api/book/<id>/preview` | HTML preview (`preview=True`) — **no Vault** |
| GET | `/api/book/<id>/download/<fmt>` | `html` / `md` / `json` / `pdf` — **no Vault** |
| GET | `/api/book/<uic>/vault/preview` | **Vault** HTML (`vault_html`, preview bar with Print/PDF); `<uic>` = 12 hex, case/dashes ignored; unknown ⇒ 404 |
| GET | `/api/book/<uic>/vault/download/<fmt>` | Vault `html` / `pdf` (`?engine=` for PDF), filename `vault_<seed>_<uic>.<ext>` |
| GET | `/api/library` · DELETE `/api/book/<id>` | library management (each item includes `id` + formatted `uic`) |
| POST | `/api/rate` | `{id, idx, rating∈easy/right/hard}` → trains the model |
| GET | `/api/model` · POST `/api/model/reset` | weight inspection / reset |
| POST | `/api/ai/test` | probes an AI backend |

UI Vault flow: after generating a book the app pre-fills `#vaultId` with the new book's UIC
and explains that the Vault is stored on the server only. The user can type any other book's
UIC (`XXXX-XXXX-XXXX`, auto-dashed); **👁 Preview** opens the Vault HTML in a new tab,
**📕 PDF** downloads the Vault PDF. A missing/invalid UIC shows a toast error. Library cards
show the UIC and a 🔒 Vault link.

### 12.2 Agent (`agent_web.py`, prefix `/agent`)

`GET /` UI · `GET /api/tools` · `GET /api/docs[?file=]` · `GET /api/history` ·
`POST /api/run` (sync) · `GET /api/stream?q=` (SSE) · `GET /files/<name>` (exports).

The agent UI is **English** (English presets such as `3 easy 5 medium 2 hard, light mode, english, pdf and html`); the offline `LocalPlanner` still understands Tamil keywords, and requests without an explicit language default to `lang="en"` (say `tamil` to get Tamil). `run.py` mounts both, injects a floating **🤖 Agent** link into the main UI, and accepts `--host --port --prod`.

---

## 13. Agent tool contract

Allow-list only. `TOOLS` keys, arguments and returns:

| Tool | Args | Returns `ok:true` payload |
|---|---|---|
| `book.generate` | `easy, medium, hard, lang, theme, seed, grid, title, autotune, fmt` | `{book_id, uic, pages, code, missions, validated, ms}` (`uic` = `XXXX-XXXX-XXXX`; `put_book` reuses the book's UIC or generates a fresh unique one) |
| `book.validate` | `book_id` | `{ok, missions:[{no, fails:[…]}]}` |
| `book.export` | `book_id, fmt∈html/md/json/pdf` | `{file, bytes, engine}` |
| `book.inspect` | `book_id, mission?` | book summary or full mission JSON |
| `book.list` | — | `[{id, title, counts, created}]` |
| `book.delete` | `book_id` | `{deleted}` |
| `model.rate` | `book_id, idx, rating` | `{before, after, trained}` |
| `model.state` | — | weights, bias, n, loss |
| `model.reset` | — | `{reset:true}` |
| `docs.read` | `file∈GAME_SPEC.md\|README.md\|AGENTS.md` | `{content, chars}` |
| `sys.health` | — | deps, engines, paths |

### 13.1 Safety rules for the agent

1. Every tool returns `{"ok": bool, …}`; a failure sets `error` and never raises past the executor.
2. No tool executes shell commands, imports arbitrary modules, or evaluates model text.
3. Writes are confined to `exports/`; documents are read-only and path-restricted to the
   allow-list in §12 (no `..`, no absolute paths).
4. Unknown tool ⇒ `ok:false, error:"tool not allowed"` and the plan is truncated, not guessed.
5. LLM plans are **validated against the allow-list and argument schema** before execution;
   anything invalid falls back to `LocalPlanner`.
6. Self-heal ladder: `book.generate` fails → retry once with `autotune=False` + new random
   seed → still failing → report the invariant list instead of shipping an invalid book.
   `book.export(pdf)` fails → export HTML and say why.

---

## 14. Acceptance tests (`python selftest.py`)

1. `bookgen` self-generates 1 easy + 1 medium + 1 hard and reports **0 invariant failures**.
2. Determinism: two books from the same seed have identical `code`, keys and paths.
3. Tamper test: corrupt one key ⇒ V11 fails; remove a board number ⇒ V2/V3 fail; put a guard
   ray on the path ⇒ V15 fails. The validator must catch each.
4. Exports: HTML non-empty and contains `<svg`; MD contains no Vault answers (no seal /
   letter values) and points to the Vault; JSON parses and is redacted (no `keys`, `path`,
   `seal`, `last`, letter fields, `base.a` or `code`; `answers_withheld: true`); PDF returns
   `%PDF` with `book["pages"]` pages when an engine exists (skipped otherwise); Vault
   HTML/PDF exist separately (`vault_html` / `vault_pdf`, 2 pages when missions > 24) and
   the book exports never contain the Vault (`VERIFY HERE ONLY`, seal table or word boxes).
5. Agent: natural-language `"3 easy 5 medium tamil pdf"` ⇒ plan `[book.generate, book.export]`
   and both succeed; unknown tool and out-of-`exports/` write are refused.

---

## 15. Guardrails for code agents

- Never weaken or delete a V-check to make generation pass. Fix the generator instead.
- Never let an LLM emit numbers/maps/coordinates; `AI` is text-only by contract.
- Keep the pure-Python constraint: no `numpy`, `scipy`, `sklearn`, `torch`, no network in
  the generation path (AI is opt-in and always fallible → fallback).
- Preserve determinism: use `random.Random(seed)` instances, never the global `random`
  module state, inside generation.
- Never put the Vault (`VERIFY HERE ONLY` / seal table / word boxes) or its answer data
  (`keys`, `path`, `seal`, `last`, letter fields, `base.a`, `code`) into `to_html`, `to_pdf`,
  `to_markdown` or `to_json` (redacted by default via `public_book`); it is served only by
  the UIC Vault routes. Raw `to_json(book, redact=False)` is internal only — never serve it.
- Tamil strings live in `exporters.L` and `bookgen.NAMES_TA/TA_TPL` — add keys to both `ta`
  and `en` or the exporter raises `KeyError`.
- UI text (main app and agent) is **English**; books default to English (`lang="en"`) and Tamil stays selectable via the app's `#lang` select, `?lang=ta` on guide routes, or `tamil` in an agent request (CLI `--lang ta`). Code comments stay in English.
- Regenerate `selftest.py` runs after any change to path, river, sight or number logic.

---

## 16. Tamil glossary (player-facing strings)

| EN | TA |
|---|---|
| Chain Key | தொடர்ச் சாவி |
| Mission | பணி |
| Gate / base key | வாயில் / அடிப்படைச் சாவி |
| Key | சாவி |
| Cell | கட்டம் |
| Step track | அடிப் பாதை |
| Vault | இறுதிப் பெட்டகம் |
| Vault kicker (`VERIFY HERE ONLY`) | VERIFY HERE ONLY (kept in English on both languages) |
| Book UIC | புத்தக UIC (e.g. `A1B2-C3D4-E5F6`) — needed to fetch the Vault |
| Seal | முத்திரை (சாவிகளின் கூட்டு) |
| Secret word | ரகசியச் சொல் |
| Commander | தளபதி |
| Guard sight | காவலன் பார்வை |
| Forest / Mountain / River / Bridge / Wall | காடு / மலை / ஆறு / பாலம் / சுவர் |
| Gold / Silver / Bronze medal | தங்க / வெள்ளி / வெண்கலப் பதக்கம் |
| Formula sheet | சூத்திரப் பக்கம் |
| Rules | தொடர்ச் சாவி விதிகள் |

---

## 17. Worked example (verified)

```
Gate:  40 இல் 20% = ?            → K₀ = 8
Ops:   * 3, − 6, % 2, + 11, * 2
Keys:  8 → 24 → 18 → 9 → 20 → 40
Path:  F6 → F5 → E5 → E4 → D4 → D3      (n=6, gold=6, slack=3, limit=9)
Seal:  8+24+18+9+20+40 = 119
Letter: last=40, offset=40−23=17, letter = chr(64+23) = 'W'
```

Checks: keys distinct ✔ all in 3–99 ✔ `% 2` exact (18 / 2 = 9) ✔ replay reproduces keys ✔
seal ✔ letter ✔.

---

## 18. Quick start

```bash
pip install -r requirements.txt
# optional Tamil-perfect PDF: pip install playwright  (reuses installed Chrome/Edge, or run: playwright install chromium)
python run.py            # → http://127.0.0.1:7860  (main UI)  and  /agent  (agent UI)
python selftest.py       # invariant + determinism + export + agent checks
```
