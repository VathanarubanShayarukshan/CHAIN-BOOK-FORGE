"""
CHAIN BOOK FORGE — agentic engine.
Plan → Tool-call → Validate → Self-heal → Report.

Safety: allow-listed tools only. No shell. No arbitrary code execution.
Writes restricted to exports/. API keys never persisted.
Offline-first: LocalPlanner works with zero models and zero network.
"""
from __future__ import annotations

import json
import os
import random
import re
import time
import traceback
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

from bookgen import AI, DifficultyModel, VERSION, generate_book
from exporters import (pdf_engine, playwright_ready, to_html, to_pdf,
                       uic_display)
import storage

DB_PATH = Path(os.environ.get("CHAINBOOK_DB", "chainbook.db"))
EXPORT_DIR = Path(os.environ.get("CHAINBOOK_EXPORTS", "exports"))
SPEC_PATH = Path(__file__).with_name("GAME_SPEC.md")
MAX_STEPS = 12
MAX_MISSIONS = 40

BLOCKED = {"mtn", "river", "wall", "guard"}


# --------------------------------------------------------------------------- #
#  storage
# --------------------------------------------------------------------------- #
def db():
    return storage.connect(DB_PATH)


def load_model() -> DifficultyModel:
    con = db()
    try:
        return storage.load_model(con)
    finally:
        con.close()


def save_model(m: DifficultyModel):
    con = db()
    try:
        storage.save_model(con, m)
    finally:
        con.close()


def pref_get(k, d=None):
    con = db()
    try:
        r = con.execute("SELECT v FROM agent_prefs WHERE k=?", (k,)).fetchone()
    finally:
        con.close()
    return json.loads(r["v"]) if r else d


def pref_set(k, v):
    con = db()
    try:
        con.execute("INSERT OR REPLACE INTO agent_prefs VALUES(?,?)",
                    (k, json.dumps(v, ensure_ascii=False)))
        con.commit()
    finally:
        con.close()


def get_book(bid: str) -> dict:
    con = db()
    try:
        return storage.get_book(con, bid)
    except KeyError:
        raise KeyError(f"book {bid} not found")
    finally:
        con.close()


def put_book(book: dict, params: dict, model_state: Optional[dict] = None) -> str:
    con = db()
    try:
        return storage.put_book(con, book, params, model_state)
    finally:
        con.close()


# --------------------------------------------------------------------------- #
#  independent verifier (V1–V15)
# --------------------------------------------------------------------------- #
def _man(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _apply(op, k):
    kind, n = op["kind"], op["n"]
    if kind == "add":
        return k + n
    if kind == "sub":
        return k - n
    if kind == "mul":
        return k * n
    if kind == "div":
        return k // n if k % n == 0 else None
    return None


def _bfs(m, src, dst):
    n = m["n"]
    cells = {(c["x"], c["y"]): c for c in m["cells"]}
    q, seen = deque([tuple(src)]), {tuple(src)}
    while q:
        cur = q.popleft()
        if cur == tuple(dst):
            return True
        x, y = cur
        for p in ((x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)):
            if not (0 <= p[0] < n and 0 <= p[1] < n) or p in seen:
                continue
            c = cells.get(p)
            if not c or c["terrain"] in BLOCKED or c["sight"]:
                continue
            seen.add(p)
            q.append(p)
    return False


def verify_mission(m: dict) -> List[str]:
    err = []
    keys, ops = m["keys"], m["ops"]
    cells = {(c["x"], c["y"]): c for c in m["cells"]}
    chain = [tuple(m["start"])] + [tuple(p) for p in m["path"]] + [tuple(m["vault"])]

    if len(set(keys)) != len(keys):
        err.append("V1 duplicate keys")
    nums = [c["num"] for c in m["cells"] if c["num"] is not None]
    if len(nums) != len(set(nums)):
        err.append("V2 duplicate board numbers")
    for k in keys:
        if nums.count(k) != 1:
            err.append(f"V3 key {k} not uniquely locatable")
    for a, b in zip(chain, chain[1:]):
        if _man(a, b) != 1:
            err.append(f"V4-6 non-adjacent step {a}->{b}")
    for p in chain:
        c = cells.get(p)
        if c is None:
            err.append(f"V7 {p} outside grid")
        elif c["sight"] or c["terrain"] in BLOCKED:
            err.append(f"V7 {p} blocked/sighted")
    if not _bfs(m, m["start"], m["vault"]):
        err.append("V8 vault unreachable")
    if len(m["path"]) + 1 > m["limit"]:
        err.append("V9 over budget")
    if any(not isinstance(k, int) or not (3 <= k <= 99) for k in keys):
        err.append("V10 key out of range")
    k = m["base"]["a"]
    for i, op in enumerate(ops):
        k = _apply(op, k)
        if k is None:
            err.append(f"V11 op {op['label']} not divisible")
            break
        if k != keys[i + 1]:
            err.append(f"V11 chain mismatch at {op['label']}: {k} != {keys[i + 1]}")
    if sum(keys) != m["seal"]:
        err.append("V12 seal mismatch")
    if not (1 <= m["letter_value"] <= 26):
        err.append("V13 letter out of A..Z")
    rivers = [c for c in m["cells"] if c["terrain"] == "river"]
    if rivers:
        rows = {c["y"] for c in rivers}
        for r in rows:
            crossings = sum(1 for p in m["path"] if p[1] == r)
            if crossings != 1:
                err.append(f"V14 river row {r} crossed {crossings} times")
    for g in m["guards"]:
        for s in g["see"]:
            if tuple(s) in chain:
                err.append("V15 guard sight on solution")
    return err


# --------------------------------------------------------------------------- #
#  tools
# --------------------------------------------------------------------------- #
@dataclass
class Tool:
    name: str
    desc: str
    params: Dict[str, str]
    fn: Callable[..., dict]


def t_generate(ctx, counts=None, lang=None, theme=None, page_size="A4", seed=None,
               title="", owner="", grid=0, autotune=True, shuffle=True, ai=None, **_):
    prefs = pref_get("defaults", {})
    counts = counts or prefs.get("counts", {"easy": 3, "medium": 5, "hard": 2})
    counts = {k: max(0, min(30, int(counts.get(k, 0)))) for k in ("easy", "medium", "hard")}
    if sum(counts.values()) == 0:
        return {"ok": False, "error": "at least one mission required"}
    if sum(counts.values()) > MAX_MISSIONS:
        return {"ok": False, "error": f"max {MAX_MISSIONS} missions"}
    lang = lang or prefs.get("lang", "en")
    theme = theme or prefs.get("theme", "light")
    params = dict(counts=counts, lang=lang, theme=theme, page_size=page_size,
                  seed=int(seed) if seed else 0, title=title, owner=owner,
                  grid=max(0, min(9, int(grid or 0))),
                  autotune=bool(autotune), shuffle=bool(shuffle))
    cfg = ai or ctx.get("ai", {})
    ai_obj = AI(cfg.get("backend", "local"), cfg.get("model", ""), cfg.get("base_url", ""),
                cfg.get("api_key", ""), cfg.get("gguf_path", ""))
    mdl = load_model()
    book = generate_book(params, mdl, ai_obj)
    bid = put_book(book, params, mdl.state())
    pref_set("defaults", dict(counts=counts, lang=lang, theme=theme))
    return {"ok": True, "id": bid, "uic": uic_display(bid), "pages": book["pages"],
            "seed": book["seed"], "build_ms": book["build_ms"],
            "missions": [{"no": m["no"], "difficulty": m["difficulty"],
                          "name": m["name_ta"] if lang == "ta" else m["name_en"],
                          "links": len(m["keys"]), "n": m["n"], "limit": m["limit"],
                          "score": m["difficulty_score"]} for m in book["missions"]],
            "ai_note": ai_obj.last_error,
            "preview": f"/api/book/{bid}/preview"}


def t_validate(ctx, id=None, **_):
    if not id:
        return {"ok": False, "error": "id required"}
    try:
        book = get_book(id)
    except (KeyError, RuntimeError) as exc:
        return {"ok": False, "error": str(exc)}
    report, bad = [], 0
    for m in book["missions"]:
        errs = verify_mission(m)
        bad += bool(errs)
        report.append({"no": m["no"], "difficulty": m["difficulty"],
                       "pass": not errs, "errors": errs})
    return {"ok": bad == 0, "id": id, "checked": len(report), "failed": bad, "report": report}


def t_export(ctx, id=None, formats=None, engine="auto", **_):
    if not id:
        return {"ok": False, "error": "id required"}
    try:
        book = get_book(id)
    except (KeyError, RuntimeError) as exc:
        return {"ok": False, "error": str(exc)}
    formats = formats or pref_get("formats", ["pdf", "html"])
    if isinstance(formats, str):
        formats = [formats]
    formats = [str(f).lower() for f in formats]
    out_dir = EXPORT_DIR / id
    out_dir.mkdir(parents=True, exist_ok=True)
    files, notes = [], []
    for fmt in formats:
        try:
            if fmt in ("md", "markdown", "json"):
                notes.append(f"format {fmt} is not supported (only html, pdf)")
                continue
            if fmt == "pdf":
                data, ext, mime = to_pdf(book, engine), "pdf", "application/pdf"
            elif fmt == "html":
                data, ext, mime = to_html(book).encode(), "html", "text/html"
            else:
                notes.append(f"unknown format {fmt}")
                continue
            name = f"chainbook_{book['seed']}.{ext}"
            (out_dir / name).write_bytes(data)
            files.append({"fmt": ext, "bytes": len(data),
                          "file": f"/agent/exports/{id}/{name}",
                          "api": f"/api/book/{id}/download/{ext}"})
        except Exception as exc:                        # noqa: BLE001
            notes.append(f"{fmt}: {exc}")
            if fmt == "pdf":
                try:
                    data = to_html(book).encode()
                    name = f"chainbook_{book['seed']}.html"
                    (out_dir / name).write_bytes(data)
                    files.append({"fmt": "html", "bytes": len(data),
                                  "file": f"/agent/exports/{id}/{name}",
                                  "api": f"/api/book/{id}/download/html"})
                    notes.append("PDF unavailable → exported HTML instead")
                except Exception as exc2:               # noqa: BLE001
                    notes.append(f"html fallback: {exc2}")
    dedup = {}
    for f in files:
        dedup[f["file"]] = f
    files = list(dedup.values())
    saved = [f["fmt"] for f in files] or [f for f in formats if f in ("pdf", "html")] or ["pdf", "html"]
    pref_set("formats", saved)
    return {"ok": bool(files), "id": id, "files": files, "notes": notes}


def t_inspect(ctx, id=None, idx=0, reveal=False, **_):
    if not id:
        return {"ok": False, "error": "id required"}
    try:
        book = get_book(id)
    except (KeyError, RuntimeError) as exc:
        return {"ok": False, "error": str(exc)}
    m = book["missions"][int(idx)]
    ql = "ta" if book.get("lang") == "ta" else "en"
    out = {"no": m["no"], "difficulty": m["difficulty"], "n": m["n"],
           "name": m["name_ta"] if ql == "ta" else m["name_en"],
           "name_ta": m["name_ta"], "name_en": m["name_en"],
           "question": m["base"]["q_" + ql],
           "hint": m["base"].get("hint_" + ql, ""),
           "topic": m["base"]["topic_" + ql],
           "rules": [f"K{i+1} = K{i} {op['label']}" for i, op in enumerate(m["ops"])],
           "links": len(m["keys"]), "limit": m["limit"], "gold": m["gold"],
           "guards": len(m["guards"]), "score": m["difficulty_score"]}
    if reveal:
        out.update(base_key=m["base"]["a"], keys=m["keys"], seal=m["seal"],
                   letter=m["letter"], route=[m["start"]] + m["path"] + [m["vault"]])
    return {"ok": True, "id": id, "idx": int(idx), "mission": out, "revealed": bool(reveal)}


def t_list(ctx, limit=12, **_):
    con = db()
    try:
        books = storage.list_books(con, int(limit))
    finally:
        con.close()
    return {"ok": True, "books": [{"id": b["id"], "uic": uic_display(b["id"]),
                                   "title": b["title"], "created": b["created"],
                                   "counts": b.get("counts", {}), "lang": b.get("lang"),
                                   "theme": b.get("theme")} for b in books]}


def t_delete(ctx, id=None, **_):
    con = db()
    try:
        removed = storage.delete_book(con, id or "")
    finally:
        con.close()
    return {"ok": True, "deleted": id, "removed": bool(removed)}


def t_rate(ctx, id=None, idx=0, rating="right", **_):
    con = db()
    try:
        try:
            book = storage.get_book(con, id or "")
            m = book["missions"][int(idx)]
        except Exception as exc:                        # noqa: BLE001
            return {"ok": False, "error": f"book/mission not found: {exc}"}
        target = {"easy": 0.20, "right": 0.55, "hard": 0.88}.get(rating, 0.55)
        mdl = storage.load_model(con)
        before = mdl.predict(m)
        mdl.update(m, target)
        storage.save_model(con, mdl)
        con.execute("INSERT INTO ratings(book_id,idx,target,score,ts) VALUES(?,?,?,?,?)",
                    (id, int(idx), target, before, int(time.time())))
        con.commit()
        after = mdl.predict(m)
        return {"ok": True, "before": round(before, 4), "after": round(after, 4),
                "trained": mdl.n, "loss": round(mdl.loss, 5)}
    finally:
        con.close()


def t_model_state(ctx, **_):
    m = load_model()
    return {"ok": True, "state": m.state(), "features": m.FEATURES}


def t_model_reset(ctx, **_):
    save_model(DifficultyModel())
    return {"ok": True, "reset": True}


def t_docs(ctx, section="", **_):
    text = SPEC_PATH.read_text(encoding="utf-8") if SPEC_PATH.exists() else \
        "GAME_SPEC.md missing. Chain key: each key derives from the previous one; verify only at the end."
    if section:
        pat = re.compile(r"^##\s.*" + re.escape(section) + r".*$", re.I | re.M)
        hit = pat.search(text)
        if hit:
            nxt = re.search(r"^##\s", text[hit.end():], re.M)
            end = hit.end() + (nxt.start() if nxt else len(text))
            text = text[hit.start():end]
    return {"ok": True, "chars": len(text), "text": text[:6000]}


def t_health(ctx, **_):
    def has(mod):
        try:
            __import__(mod)
            return True
        except Exception:                               # noqa: BLE001
            return False
    return {"ok": True, "version": VERSION, "pdf_engine": pdf_engine(),
            "cpu_threads": max(1, (os.cpu_count() or 2) - 1),
            "playwright": playwright_ready(), "weasyprint": has("weasyprint"),
            "reportlab": has("reportlab"), "llama_cpp": has("llama_cpp")}


TOOLS: Dict[str, Tool] = {
    "book.generate": Tool("book.generate", "Create a validated puzzle book (stores compact key book only)",
                          {"counts": "{easy,medium,hard}", "lang": "ta|en", "theme": "light|dark|ink",
                           "page_size": "A4|Letter", "seed": "int", "title": "str", "owner": "str",
                           "grid": "0=auto", "autotune": "bool", "shuffle": "bool"}, t_generate),
    "book.validate": Tool("book.validate", "Re-check invariants V1–V15", {"id": "book id"}, t_validate),
    "book.export": Tool("book.export", "Write PDF/HTML files",
                        {"id": "book id", "formats": "[pdf,html]", "engine": "auto|playwright|weasyprint|reportlab"}, t_export),
    "book.inspect": Tool("book.inspect", "Show one mission (answers hidden unless reveal)",
                         {"id": "book id", "idx": "int", "reveal": "bool"}, t_inspect),
    "book.list": Tool("book.list", "Library", {"limit": "int"}, t_list),
    "book.delete": Tool("book.delete", "Delete a book", {"id": "book id"}, t_delete),
    "model.rate": Tool("model.rate", "Train difficulty model from feedback",
                       {"id": "book id", "idx": "int", "rating": "easy|right|hard"}, t_rate),
    "model.state": Tool("model.state", "Show ML weights", {}, t_model_state),
    "model.reset": Tool("model.reset", "Reset ML weights", {}, t_model_reset),
    "docs.read": Tool("docs.read", "Read the game specification", {"section": "str"}, t_docs),
    "sys.health": Tool("sys.health", "Engines and CPU info", {}, t_health),
}


# --------------------------------------------------------------------------- #
#  planners
# --------------------------------------------------------------------------- #
DIFF_WORDS = {
    "easy": r"(easy|easiest|simple|எளிது|எளிதான|சுலபம்|எளிமையான)",
    "medium": r"(medium|normal|mid|நடுத்தரம்|நடுத்தர|சாதாரண)",
    "hard": r"(hard|difficult|tough|கடினம்|கடினமான|கஷ்டம்)",
}
THEME_WORDS = {"light": r"(light|bright|வெளிர்|லைட்)",
               "dark": r"(dark|night|இருள்|இரவு|டார்க்)",
               "ink": r"(ink|ink[- ]?saver|மை|மை சேமிப்பு|சேமிப்பு)"}


def _counts_from(text: str) -> Optional[dict]:
    out, found = {}, False
    for band, words in DIFF_WORDS.items():
        m = re.search(r"(\d+)\s*" + words, text, re.I) or \
            re.search(words + r"\s*[:=]?\s*(\d+)", text, re.I)
        if m:
            out[band] = max(0, min(30, int(m.group(1))))
            found = True
        else:
            out[band] = 0
    return out if found else None


class LocalPlanner:
    """Offline intent parser. Tamil + English. No model, no network."""

    name = "local"

    def plan(self, text: str) -> dict:
        t = text.lower()
        prefs = pref_get("defaults", {})
        steps: List[dict] = []

        if re.search(r"(health|status|நிலை|engine|என்ஜின்)", t):
            steps.append({"tool": "sys.health", "args": {}})
        if re.search(r"(library|list|நூலகம்|பட்டியல்|existing books)", t):
            steps.append({"tool": "book.list", "args": {"limit": 12}})
        if re.search(r"(rules|explain|spec|விதிகள்|விளக்கு|எப்படி)", t):
            steps.append({"tool": "docs.read", "args": {"section": "Player experience"}})
        if re.search(r"(weights|model state|எடைகள்|மாடல்)", t):
            steps.append({"tool": "model.state", "args": {}})

        wants_book = re.search(r"(book|புத்தகம்|generate|create|make|உருவாக்கு|தயார்|mission|பணி)", t)
        if wants_book or not steps:
            counts = _counts_from(text) or prefs.get("counts", {"easy": 3, "medium": 5, "hard": 2})
            lang = "en" if re.search(r"(english|ஆங்கிலம்|\ben\b)", t) else \
                   ("ta" if re.search(r"(tamil|தமிழ்|\bta\b)", t) else prefs.get("lang", "en"))
            theme = prefs.get("theme", "light")
            for th, words in THEME_WORDS.items():
                if re.search(words, t, re.I):
                    theme = th
                    break
            seed = re.search(r"seed\s*[:=]?\s*(\d+)", t)
            owner = re.search(r"(?:owner|commander|name|பெயர்)\s*[:=]\s*([\w ]{2,30})", text, re.I)
            title = re.search(r'title\s*[:=]\s*"([^"]{2,60})"', text, re.I)
            fmts = [f for f, pat in (("pdf", r"pdf"), ("html", r"html|web"))
                    if re.search(pat, t)]
            if re.search(r"(all formats|எல்லா வடிவ|everything)", t):
                fmts = ["pdf", "html"]
            fmts = [f for f in (fmts or pref_get("formats", ["pdf", "html"])) if f in ("pdf", "html")] or ["pdf", "html"]
            args = dict(counts=counts, lang=lang, theme=theme,
                        page_size="Letter" if re.search(r"letter", t) else "A4",
                        seed=int(seed.group(1)) if seed else None,
                        owner=owner.group(1).strip() if owner else "",
                        title=title.group(1) if title else "",
                        autotune=not re.search(r"(no auto|autotune off)", t))
            steps.append({"tool": "book.generate", "args": args})
            steps.append({"tool": "book.validate", "args": {"id": "$last_id"}})
            steps.append({"tool": "book.export", "args": {"id": "$last_id", "formats": fmts}})

        return {"planner": self.name,
                "say": "Plan ready — I will generate, validate and export.",
                "steps": steps[:MAX_STEPS]}


class LLMPlanner:
    """Optional model planner. Falls back to LocalPlanner on any problem."""

    name = "llm"

    def __init__(self, cfg: dict):
        self.cfg = cfg or {}
        self.ai = AI(self.cfg.get("backend", "local"), self.cfg.get("model", ""),
                     self.cfg.get("base_url", ""), self.cfg.get("api_key", ""),
                     self.cfg.get("gguf_path", ""))

    def _prompt(self, text: str) -> str:
        tools = "\n".join(f"- {t.name}: {t.desc} args={json.dumps(t.params, ensure_ascii=False)}"
                          for t in TOOLS.values())
        return (
            "You are the planning module of a puzzle-book generator agent.\n"
            "Convert the user request into a JSON plan using ONLY these tools:\n"
            f"{tools}\n\n"
            'Reply with JSON only: {"say":"<one short sentence>","steps":[{"tool":"...","args":{...}}]}\n'
            "Rules: max 6 steps. Use book.generate then book.validate then book.export. "
            'Use "$last_id" for the id of a freshly generated book. '
            "counts keys are easy/medium/hard integers. lang is en (default) or ta. theme is light/dark/ink. "
            "Export formats are only pdf and/or html (md and json are not supported). "
            "Never invent tools. Never output prose outside JSON.\n\n"
            f"User request: {text}"
        )

    def plan(self, text: str) -> dict:
        fallback = LocalPlanner().plan(text)
        if self.ai.backend == "local":
            return fallback
        try:
            raw = self.ai._ollama(self._prompt(text)) if self.ai.backend == "ollama" else \
                  self.ai._openai(self._prompt(text)) if self.ai.backend == "openai" else \
                  self.ai._gguf(self._prompt(text))
            m = re.search(r"\{.*\}", raw or "", re.S)
            data = json.loads(m.group(0)) if m else {}
            steps = []
            for s in (data.get("steps") or [])[:MAX_STEPS]:
                name = s.get("tool")
                if name in TOOLS:
                    args = s.get("args") or {}
                    steps.append({"tool": name, "args": args if isinstance(args, dict) else {}})
            if not steps:
                return fallback
            return {"planner": f"llm:{self.ai.backend}",
                    "say": (data.get("say") or "Plan ready.")[:200], "steps": steps}
        except Exception:                               # noqa: BLE001
            fallback["planner"] = "local (llm fallback)"
            return fallback


# --------------------------------------------------------------------------- #
#  executor
# --------------------------------------------------------------------------- #
@dataclass
class Agent:
    cfg: dict = field(default_factory=dict)
    use_llm: bool = False
    autofix: bool = True
    reveal: bool = False

    def make_plan(self, text: str) -> dict:
        return (LLMPlanner(self.cfg).plan(text) if self.use_llm else LocalPlanner().plan(text))

    def run(self, text: str, plan: Optional[dict] = None) -> Iterator[dict]:
        run_id = uuid.uuid4().hex[:10]
        t0 = time.time()
        plan = plan or self.make_plan(text)
        yield {"type": "plan", "run": run_id, "planner": plan.get("planner", "local"),
               "say": plan.get("say", ""), "steps": plan["steps"]}
        ctx = {"ai": self.cfg, "reveal": self.reveal}
        last_id, results, ok_all = None, [], True

        for i, step in enumerate(plan["steps"][:MAX_STEPS]):
            name, args = step["tool"], dict(step.get("args") or {})
            if name not in TOOLS:
                yield {"type": "step", "i": i, "tool": name, "status": "skipped",
                       "error": "unknown tool"}
                ok_all = False
                continue
            for k, v in list(args.items()):
                if v == "$last_id":
                    args[k] = last_id
            if name == "book.inspect":
                args["reveal"] = bool(self.reveal)
            yield {"type": "step", "i": i, "tool": name, "args": args, "status": "running"}
            ts = time.time()
            try:
                res = TOOLS[name].fn(ctx, **args)
            except Exception as exc:                    # noqa: BLE001
                res = {"ok": False, "error": f"{type(exc).__name__}: {exc}",
                       "trace": traceback.format_exc(limit=2)}
            # ---- self-heal
            if not res.get("ok") and self.autofix:
                if name == "book.generate":
                    retry = dict(args, autotune=False, seed=random.randrange(1, 999999))
                    yield {"type": "heal", "i": i, "tool": name, "action": "retry without autotune"}
                    try:
                        res = TOOLS[name].fn(ctx, **retry)
                        args = retry
                    except Exception as exc:            # noqa: BLE001
                        res = {"ok": False, "error": str(exc)}
                elif name == "book.validate" and last_id:
                    yield {"type": "heal", "i": i, "tool": name, "action": "regenerate book"}
                    try:
                        res2 = t_generate(ctx, **(plan["steps"][max(0, i - 1)].get("args") or {}))
                        if res2.get("ok"):
                            last_id = res2["id"]
                            res = t_validate(ctx, id=last_id)
                    except Exception as exc:            # noqa: BLE001
                        res = {"ok": False, "error": str(exc)}
            if res.get("id") and name == "book.generate":
                last_id = res["id"]
            ok_all &= bool(res.get("ok"))
            results.append({"tool": name, "args": args, "result": res})
            yield {"type": "step", "i": i, "tool": name, "args": args,
                   "status": "ok" if res.get("ok") else "error",
                   "ms": int((time.time() - ts) * 1000), "result": res}

        summary = {"run": run_id, "ok": ok_all, "id": last_id,
                   "ms": int((time.time() - t0) * 1000),
                   "files": next((r["result"].get("files", []) for r in reversed(results)
                                  if r["tool"] == "book.export"), []),
                   "pages": next((r["result"].get("pages") for r in results
                                  if r["tool"] == "book.generate"), None)}
        con = db()
        try:
            con.execute("INSERT OR REPLACE INTO agent_runs VALUES(?,?,?,?,?,?)",
                        (run_id, int(time.time()), text, json.dumps(plan, ensure_ascii=False),
                         json.dumps(summary, ensure_ascii=False), int(ok_all)))
            con.commit()
        finally:
            con.close()
        yield {"type": "done", **summary}


def history(limit=20):
    con = db()
    try:
        rows = con.execute("SELECT id,ts,request,result,ok FROM agent_runs ORDER BY ts DESC LIMIT ?",
                           (int(limit),)).fetchall()
    finally:
        con.close()
    out = []
    for r in rows:
        try:
            res = json.loads(r["result"])
        except Exception:                                  # noqa: BLE001
            res = {}
        if isinstance(res, dict):
            res.pop("code", None)
        else:
            res = {}
        out.append({"id": r["id"], "ts": r["ts"], "request": r["request"],
                    "result": res, "ok": bool(r["ok"])})
    return out