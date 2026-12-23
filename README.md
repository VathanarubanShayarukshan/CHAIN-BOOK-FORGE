# 🎖 Chain Book Forge

> **Chain Key · தொடர்ச் சாவி** — generate printable, pencil-and-paper logic puzzle books for a single cadet.

Chain Book Forge is a **CPU-only, offline-first** Python web app that builds complete A4 puzzle books, ready-to-print PDFs, and a server-held answer Vault. Each mission is a **Grade 9 maths gate** followed by a chained-key route puzzle on a terrain grid. No app is needed at play time — just a printed book and a pencil.

> தனி வீரனுக்கான **தொடர்ச் சாவி (Chain-Key)** போர் புத்தகங்களை உருவாக்கும் Python web app. GPU இல்லை. இணையம் தேவையில்லை. பென்சில் + அச்சிட்ட தாள் மட்டும்.

**Version:** 1.1.0 · **Python:** 3.9+ · **Docs:** [GAME_SPEC.md](GAME_SPEC.md)

---

## ✨ What it makes

- **A full printable book** — cover + compact mission sheets, two games per A4 page.
- **Three difficulty bands** — easy, medium, and hard missions with different grid sizes, chain lengths, terrain, guards, and medal budgets.
- **Deterministic output** — the same seed and parameters produce the same maps, keys, and answers.
- **Verified missions** — every mission passes invariants **V1–V15** before it can be saved or exported.
- **Separate Vault** — the answer sheet is never inside the book. It is stored on the server and retrieved with the book's **UIC**.
- **Multiple exports** — print-ready PDF, self-contained HTML, Markdown, and redacted JSON.
- **Optional AI flavour text** — an LLM may write mission briefings only. Maths, maps, keys, validation, and answers never come from an LLM.

---

## 🚀 Quick start

### Requirements

- Python **3.9+**
- Core packages: `fastapi`, `uvicorn`, `reportlab`

### Install and run

```bash
git clone https://github.com/VathanarubanShayarukshan/CHAIN-BOOK-FORGE.git
cd CHAIN-BOOK-FORGE
pip install -r requirements.txt
python run.py
```

Open:

| URL | Purpose |
|---|---|
| <http://127.0.0.1:7860/> | Main book generator and download area |
| <http://127.0.0.1:7860/agent> | Agent UI — describe a book in natural language |

Custom host/port:

```bash
python run.py --host 127.0.0.1 --port 7860
```

### Background launch on Windows

- Double-click **`run_bg.vbs`** (hidden window), or run **`run_bg.bat`**.
- Uses `.venv\Scripts\pythonw.exe` when available.
- Server output is written to `logs/server.log`.
- If the server is already running on port 7860, the launcher opens the browser instead of starting a second instance.

### Offline CLI

Generate a book without starting the web server:

```bash
python bookgen.py --easy 3 --medium 5 --hard 2
python bookgen.py --easy 3 --medium 5 --hard 2 --lang en --theme light --seed 20261220 --out chainbook --guide
```

This writes `chainbook.html`, `chainbook.md`, `chainbook.json`, and `chainbook.pdf` (when a PDF engine is available). `--guide` also exports the separate rules and formula guide.

---

## 🎮 How to play — Chain Key

Each mission takes place on a grid with a **START**, a **VAULT**, terrain, numbers, and optional guards.

1. **Gate (வாயில்)** — Solve one Grade 9 maths question. Its answer is the base key `K₀`.
2. **Chain (சங்கிலி)** — Apply the mission's operations to get `K₁, K₂, …, Kₙ`.
3. **Route (வழி)** — From **START**, step orthogonally onto `K₁`, then `K₂`, and so on. One cell per step. Never enter blocked terrain, water, mountains, walls, guards, or sighted cells.
4. **Vault (பெட்டகம்)** — Step from `Kₙ` into the 🔒 Vault.

Then record:

- **Seal** = `K₀ + K₁ + … + Kₙ`
- **Letter** = derived from the final key
- **Steps** = number of moves taken, compared against the Gold / Silver / Bronze medal budget

The secret word is built from the letters of every mission in order. A wrong key gives no feedback during the route — the mistake is only discovered at the Vault.

### Terrain

| Terrain | Walkable | Blocks movement | Blocks sight |
|---|---:|---:|---:|
| Grass | ✔ | — | — |
| Forest | ✔ | — | ✔ |
| Bridge | ✔ | — | — |
| Mountain | — | ✔ | ✔ |
| River | — | ✔ | — |
| Wall | — | ✔ | ✔ |
| Guard | — | ✔ | ✔ |

Guards watch in a straight line up to 2–3 cells. Their sight never covers the intended solution route.

---

## 🧠 Difficulty and verification

| Band | Grid | Chain ops | Guards | Blocks | Forests | River | Decoy slack |
|---|---:|---:|---:|---:|---:|---:|---:|
| Easy | 6×6 | 5 | 0 | 3 | 2 | No | 3 |
| Medium | 7×7 | 7 | 1 | 5 | 2 | Yes | 2 |
| Hard | 8×8 | 9 | 2 | 8 | 3 | Yes | 1 |

Every mission is checked against **15 invariants** before saving or exporting — including unique keys, locatable numbers, legal orthogonal steps, reachable route, key range 3–99, exact division, seal/letter integrity, river crossing rules, and clean guard sight lines.

The difficulty model is a small online logistic-regression learner written in pure Python. Player ratings (`easy` / `right` / `hard`) train it and are stored in SQLite.

---

## 🔐 Vault and Book UIC

Every generated book gets a unique **Book UIC** — 12 lowercase hex characters displayed as `XXXX-XXXX-XXXX`.

- The **book exports never contain the Vault**. They only show the UIC and instructions for retrieving the answer sheet.
- The **Vault** (`VERIFY HERE ONLY`) contains the seal check table, letter check table, and secret-word boxes.
- Open the main app's **Vault box**, enter a book's UIC, then preview or download its Vault.
- The Vault is fetched from the server that stores the book in `chainbook.db`. A UIC from another server or a deleted book returns not found.

---

## 🖥 Main app

The main UI at `/` lets you configure:

- Mission counts for **Easy / Medium / Hard**
- **Language**: English (default) or Tamil
- **Paper**: A4
- **Theme**: Light, Dark, or Ink-saver
- **Seed** and optional **Grid size**
- **ML auto-tune** for difficulty balancing
- Optional **Title** and **Commander name** for the cover

After generating, the app shows a live preview, grouped mission list, download buttons (PDF, HTML, MD, JSON), a separate **📖 Guide HTML** button, and the **Vault box**. The ⚙️ Settings area holds AI briefing settings, the book library, the ML model panel, and system health.

The **Guide** is a separate rules/formula sheet and is not bundled into the mission book. The printable Vault PDF uses one page for up to 24 missions and two pages above 24.

---

## 🤖 Agent

The Agent UI at `/agent` turns a plain-language request into a validated plan and runs it.

Example requests:

```text
3 easy 5 medium 2 hard, light mode, english, pdf and html
4 easy 4 medium 2 hard, ink-saver, english, all formats
5 medium 2 hard, dark mode, english, pdf
3 easy 5 medium tamil pdf
```

The agent uses an allow-listed tool set only:

`book.generate`, `book.validate`, `book.export`, `book.inspect`, `book.list`, `book.delete`, `model.rate`, `model.state`, `model.reset`, `docs.read`, `sys.health`

Safety rules:

- No shell execution, arbitrary imports, or evaluation of model output.
- Writes are confined to `exports/`.
- Document reads are restricted to `GAME_SPEC.md`, `README.md`, and `AGENTS.md`.
- Unknown or out-of-schema tool calls are rejected.
- Failed generation/export triggers a self-heal fallback; invalid books are never shipped.

Agent endpoints are mounted under `/agent`: `GET /api/tools`, `GET /api/docs`, `GET /api/history`, `POST /api/run`, `POST /api/stream`, and `GET /exports/<file>`.

---

## 📦 Export formats

| Format | Contents |
|---|---|
| **PDF** | Print-ready book using Playwright/Chromium, then WeasyPrint, then ReportLab |
| **HTML** | Fully self-contained book with inline CSS and SVG maps |
| **Markdown** | Mission maps and printable instructions; no answer fields |
| **JSON** | Redacted public book (`answers_withheld: true`); internal raw dump is never served |
| **Vault HTML / PDF** | Separate answer sheet, served only by UIC |
| **Guide HTML / PDF** | Separate rules and formula guide, independent of mission books |

PDF engine selection is automatic:

1. **Playwright** — headless Chromium, best Tamil rendering
2. **WeasyPrint** — fallback
3. **ReportLab** — built-in fallback, ASCII-folded Tamil

For Playwright, install the optional package; the app can reuse an installed Chrome/Edge or a Chromium binary pointed to by `CHAINBOOK_CHROMIUM`.

---

## 🔌 API reference

### Main app

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/` | Main web UI |
| `GET` | `/api/health` | Versions, optional deps, PDF engine, model state |
| `GET` | `/api/guide/preview?lang=en&theme=light` | Preview guide HTML |
| `GET` | `/api/guide/download/{html,pdf}?lang=en&theme=light` | Download guide |
| `POST` | `/api/generate` | Generate and save a book |
| `GET` | `/api/book/{id}/preview` | Preview book HTML |
| `GET` | `/api/book/{id}/download/{html,md,json,pdf}` | Download book export (never the Vault) |
| `GET` | `/api/book/{uic}/vault/preview` | Preview Vault HTML |
| `GET` | `/api/book/{uic}/vault/download/{html,pdf}` | Download Vault export |
| `GET` | `/api/library` | List saved books |
| `DELETE` | `/api/book/{id}` | Delete a saved book |
| `POST` | `/api/rate` | Rate a mission to train the difficulty model |
| `GET` | `/api/model` | Inspect model state |
| `POST` | `/api/model/reset` | Reset the difficulty model |
| `POST` | `/api/ai/test` | Test an AI backend |

Example generation request:

```bash
curl -X POST http://127.0.0.1:7860/api/generate \
  -H "Content-Type: application/json" \
  -d '{"counts":{"easy":3,"medium":5,"hard":2},"lang":"en","theme":"light","seed":20261220}'
```

The response includes the book `id` (also its UIC), formatted `uic`, `pages`, secret `code`, and mission summaries. Use the `id` with the book download routes and the `uic` with the Vault routes.

---

## ⚙️ Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CHAINBOOK_DB` | `chainbook.db` | SQLite database path for books, ratings, and model |
| `CHAINBOOK_API_KEY` | — | API key for an OpenAI-compatible backend |
| `CHAINBOOK_CHROMIUM` | auto-detected | Chromium/Chrome executable for Playwright PDF rendering |

### AI briefing backends

AI is **optional** and only ever writes mission briefing text.

- **local** (default) — built-in templates, no network
- **ollama** — local Ollama server
- **openai** — OpenAI-compatible API
- **gguf** — local GGUF model through `llama-cpp-python`, CPU only

Any error, timeout, length violation, or missing dependency falls back to the local briefing templates. Generation never fails because of the AI layer.

### Optional packages

```bash
pip install playwright        # best PDF output and Tamil shaping
playwright install chromium   # optional; installed Chrome/Edge can also be used
pip install weasyprint        # fallback PDF engine
pip install llama-cpp-python  # local GGUF AI briefings
```

---

## 🗂 Project structure

```text
.
├── run.py              # Single entry point — mounts main app + /agent, adds Agent button
├── app.py              # FastAPI main app, UI, API routes, SQLite storage
├── agent.py            # Agent planner, tool allow-list, and execution engine
├── agent_web.py        # Agent UI and agent API router (/agent)
├── bookgen.py          # Puzzle generator, maths layer, difficulty model, AI briefings
├── exporters.py        # HTML, Markdown, JSON, PDF, Vault, and Guide exporters
├── launch_bg.py        # Background server launcher with log redirection
├── run_bg.bat          # Windows background launcher
├── run_bg.vbs          # Hidden-window Windows launcher
├── assets/             # App icon
├── requirements.txt    # Core and optional Python dependencies
├── GAME_SPEC.md        # Normative game and engineering specification
├── AGENTS.md           # Operating instructions for code agents
└── README.md
```

Runtime files such as `chainbook.db`, `exports/`, `logs/`, generated books, and virtual environments are excluded by `.gitignore`.

---

## 📚 Documentation

- **[GAME_SPEC.md](GAME_SPEC.md)** — single source of truth for game rules, generation algorithm, schemas, invariants, exports, API, agent tools, and acceptance checks.
- **[AGENTS.md](AGENTS.md)** — instructions and guardrails for code agents working on this project.

Built for Grade 9 Sri Lankan students (age 13+) with a cadet / civil-defence theme.
