"""Compact key-book storage shared by the web app and the agent.

The database stores ONLY the compact key book for each generated book:
UIC, seed, language/theme/page settings, counts and, for every mission,
its number, difficulty, seal, letter data and the full key chain
``keys = [K0, K1, ... Kn]``.  Heavy map data (grid cells, paths, guards,
texts) is never stored in SQLite — the full playable book is rebuilt
deterministically on demand from the stored parameters plus the saved
difficulty-model snapshot.

A legacy row that still contains a full book is migrated automatically:
it is regenerated once with the current generator/model, its row is
replaced by the compact key book, old heavy JSON is dropped and the
database is VACUUMed.
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from bookgen import AI, DifficultyModel, VERSION, generate_book

DEFAULT_DB = Path(os.environ.get("CHAINBOOK_DB", "chainbook.db"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY, created INT, title TEXT,
    params TEXT, book TEXT);
CREATE TABLE IF NOT EXISTS ratings(id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT, idx INT, target REAL, score REAL, ts INT);
CREATE TABLE IF NOT EXISTS model(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS agent_runs(id TEXT PRIMARY KEY, ts INT, request TEXT,
    plan TEXT, result TEXT, ok INT);
CREATE TABLE IF NOT EXISTS agent_prefs(k TEXT PRIMARY KEY, v TEXT);
"""
_CACHE: Dict[str, dict] = {}
_CACHE_ORDER: List[str] = []
_CACHE_MAX = 12
_LOCK = threading.Lock()


def connect(path=None) -> sqlite3.Connection:
    dbp = Path(path) if path else DEFAULT_DB
    con = sqlite3.connect(str(dbp))
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def norm_uic(s: str) -> str:
    """Normalise a user-typed UIC (XXXX-XXXX-XXXX, any case) to 12 lowercase hex chars."""
    raw = str(s or "").strip().lower().replace("-", "").replace(" ", "")
    return raw if len(raw) == 12 and all(ch in "0123456789abcdef" for ch in raw) else ""


# --------------------------------------------------------------------------- #
#  model helpers (shared SQLite table)
# --------------------------------------------------------------------------- #
def load_model(con) -> DifficultyModel:
    r = con.execute("SELECT v FROM model WHERE k='w'").fetchone()
    return DifficultyModel(json.loads(r["v"]) if r else None)


def save_model(con, m: DifficultyModel):
    con.execute("INSERT OR REPLACE INTO model(k,v) VALUES('w',?)",
                (json.dumps(m.state()),))
    con.commit()


# --------------------------------------------------------------------------- #
#  compact key book
# --------------------------------------------------------------------------- #
def compact_from_book(book: dict) -> dict:
    """Extract the small key book that is persisted in SQLite."""
    missions = []
    for i, m in enumerate(book.get("missions", [])):
        missions.append(dict(
            no=m.get("no", f"{i + 1:02d}"),
            idx=int(m.get("idx", i)),
            difficulty=m.get("difficulty", "easy"),
            seal=int(m.get("seal", 0)),
            letter_offset=int(m.get("letter_offset", 0)),
            letter_value=int(m.get("letter_value", 0)),
            letter=m.get("letter", ""),
            keys=[int(k) for k in m.get("keys", [])],
        ))
    return dict(
        kind="keybook-v1",
        version=book.get("version", VERSION),
        uic=book.get("uic", ""),
        seed=int(book.get("seed", 0)),
        lang=book.get("lang", "en"),
        title=book.get("title", ""),
        subtitle=book.get("subtitle", ""),
        owner=book.get("owner", ""),
        theme=book.get("theme", "light"),
        page_size=book.get("page_size", "A4"),
        counts={d: int((book.get("counts") or {}).get(d, 0)) for d in ("easy", "medium", "hard")},
        pages=int(book.get("pages", 1)),
        code=book.get("code", ""),
        created=int(book.get("created", int(time.time()))),
        ai_backend=book.get("ai_backend", "local"),
        ai_model=book.get("ai_model", ""),
        missions=missions,
    )


def is_legacy_full(book: dict) -> bool:
    """True if the stored JSON is a legacy full book (contains map cells)."""
    if not isinstance(book, dict):
        return True
    if book.get("kind") == "keybook-v1":
        return False
    ms = book.get("missions") or []
    if not ms:
        return True
    return any(("cells" in m) or ("path" in m) or ("base" in m) for m in ms)


def _snapshot_params(params: dict, book: dict, model_state: Optional[dict]) -> dict:
    """Parameters needed to regenerate the full book byte-for-byte."""
    p = dict(params or {})
    p["seed"] = int(book.get("seed", p.get("seed", 0) or 0))
    p["counts"] = {d: int((book.get("counts") or {}).get(d, 0)) for d in ("easy", "medium", "hard")}
    p["lang"] = book.get("lang", p.get("lang", "en"))
    p["theme"] = book.get("theme", p.get("theme", "light"))
    p["page_size"] = book.get("page_size", p.get("page_size", "A4"))
    p["title"] = book.get("title", p.get("title", ""))
    p["subtitle"] = book.get("subtitle", p.get("subtitle", ""))
    p["owner"] = book.get("owner", p.get("owner", ""))
    p["uic"] = book.get("uic", p.get("uic", ""))
    p["created"] = int(book.get("created", p.get("created", int(time.time()))))
    if model_state is not None:
        p["model_state"] = model_state
    return p


def rebuild_book(compact: dict, params: dict) -> dict:
    """Rebuild the full playable book from the compact key book + saved params."""
    p = dict(params or {})
    p["seed"] = int(compact.get("seed") or p.get("seed") or 0)
    p["counts"] = {d: int((compact.get("counts") or {}).get(d, 0)) for d in ("easy", "medium", "hard")}
    p["lang"] = compact.get("lang", "en")
    p["theme"] = compact.get("theme", "light")
    p["page_size"] = compact.get("page_size", "A4")
    p["title"] = compact.get("title", "")
    p["subtitle"] = compact.get("subtitle", "")
    p["owner"] = compact.get("owner", "")
    p.setdefault("autotune", True)
    p.setdefault("grid", 0)
    p.setdefault("shuffle", True)
    state = p.get("model_state")
    mdl = DifficultyModel(state) if state else DifficultyModel()
    ai = AI("local")                       # deterministic offline briefings
    full = generate_book(p, mdl, ai)
    full["uic"] = compact.get("uic") or p.get("uic") or full.get("uic")
    full["created"] = int(compact.get("created") or full.get("created") or time.time())
    full["build_ms"] = 0
    full["ai_backend"] = compact.get("ai_backend", full.get("ai_backend"))
    full["ai_model"] = compact.get("ai_model", full.get("ai_model"))
    # safety: the rebuilt puzzle must match the stored key book exactly
    cm = compact.get("missions") or []
    if len(cm) != len(full.get("missions", [])):
        raise RuntimeError("stored key book mission count does not match generator output")
    for a, b in zip(cm, full["missions"]):
        if (list(a.get("keys") or []) != list(b.get("keys") or [])
                or int(a.get("seal", -1)) != int(b.get("seal", -2))
                or a.get("letter") != b.get("letter")):
            raise RuntimeError(f"stored key book mismatch at mission {a.get('no')}; "
                               "regenerate this book with a new seed")
    return full


def _cache_get(bid: str) -> Optional[dict]:
    with _LOCK:
        return _CACHE.get(bid)


def _cache_put(bid: str, book: dict):
    with _LOCK:
        if bid in _CACHE_ORDER:
            _CACHE_ORDER.remove(bid)
        _CACHE_ORDER.append(bid)
        _CACHE[bid] = book
        while len(_CACHE_ORDER) > _CACHE_MAX:
            old = _CACHE_ORDER.pop(0)
            _CACHE.pop(old, None)


def clear_cache(bid: Optional[str] = None):
    with _LOCK:
        if bid:
            _CACHE.pop(bid, None)
            if bid in _CACHE_ORDER:
                _CACHE_ORDER.remove(bid)
        else:
            _CACHE.clear()
            _CACHE_ORDER.clear()


# --------------------------------------------------------------------------- #
#  legacy migration
# --------------------------------------------------------------------------- #
def _migrate_legacy(con, row) -> dict:
    """Regenerate one legacy full-book row into a compact key-book row."""
    bid = row["id"]
    params = json.loads(row["params"] or "{}")
    old = json.loads(row["book"])
    p = dict(params or {})
    resolved = int(old.get("seed") or p.get("seed") or 0)
    p["seed"] = resolved or random.randrange(1, 999_999)
    p["counts"] = dict(old.get("counts") or p.get("counts") or {"easy": 3, "medium": 5, "hard": 2})
    p["lang"] = old.get("lang", p.get("lang", "en"))
    p["theme"] = old.get("theme", p.get("theme", "light"))
    p["page_size"] = old.get("page_size", p.get("page_size", "A4"))
    p["title"] = p.get("title") or old.get("title") or ""
    p["subtitle"] = p.get("subtitle") or old.get("subtitle") or ""
    p["owner"] = old.get("owner", p.get("owner", "")) or ""
    p.setdefault("autotune", True)
    p.setdefault("grid", 0)
    p.setdefault("shuffle", True)
    mdl = load_model(con)
    full = generate_book(p, mdl, AI("local"))
    full["uic"] = bid
    full["created"] = int(row["created"] or old.get("created") or time.time())
    new_params = _snapshot_params(p, full, mdl.state())
    compact = compact_from_book(full)
    con.execute("UPDATE books SET title=?, params=?, book=? WHERE id=?",
                (full["title"],
                 json.dumps(new_params, ensure_ascii=False),
                 json.dumps(compact, ensure_ascii=False, separators=(",", ":")),
                 bid))
    con.commit()
    _cache_put(bid, full)
    return full


def _sanitize_legacy_rows(con) -> int:
    """Strip the hidden secret word from old agent history and old export formats."""
    n = 0
    try:
        rows = con.execute("SELECT id,result FROM agent_runs").fetchall()
    except sqlite3.OperationalError:
        rows = []
    for r in rows:
        try:
            res = json.loads(r["result"] or "{}")
        except Exception:                                  # noqa: BLE001
            continue
        if isinstance(res, dict) and "code" in res:
            res.pop("code", None)
            con.execute("UPDATE agent_runs SET result=? WHERE id=?",
                        (json.dumps(res, ensure_ascii=False), r["id"]))
            n += 1
    try:
        r = con.execute("SELECT v FROM agent_prefs WHERE k='formats'").fetchone()
    except sqlite3.OperationalError:
        r = None
    if r:
        try:
            fmts = json.loads(r["v"] or "[]")
        except Exception:                                  # noqa: BLE001
            fmts = []
        keep = [f for f in fmts if f in ("pdf", "html")] or ["pdf", "html"]
        if keep != fmts:
            con.execute("INSERT OR REPLACE INTO agent_prefs(k,v) VALUES('formats',?)",
                        (json.dumps(keep),))
            n += 1
    if n:
        con.commit()
    return n


def migrate(con, vacuum: bool = True) -> dict:
    """Migrate every legacy full-book row to compact key-book storage."""
    migrated, errors = [], []
    rows = con.execute("SELECT id,created,title,params,book FROM books").fetchall()
    for r in rows:
        try:
            bk = json.loads(r["book"])
        except Exception as exc:                       # noqa: BLE001
            errors.append(f"{r['id']}: bad json ({exc})")
            continue
        if not is_legacy_full(bk):
            continue
        try:
            _migrate_legacy(con, r)
            migrated.append(r["id"])
        except Exception as exc:                        # noqa: BLE001
            errors.append(f"{r['id']}: {type(exc).__name__}: {exc}")
    try:
        sanitized = _sanitize_legacy_rows(con)
    except Exception as exc:                            # noqa: BLE001
        sanitized = 0
        errors.append(f"sanitize: {exc}")
    if (migrated or sanitized) and vacuum:
        try:
            con.commit()
            con.execute("VACUUM")
        except Exception as exc:                        # noqa: BLE001
            errors.append(f"vacuum: {exc}")
    return dict(migrated=migrated, errors=errors, sanitized=sanitized)


def ensure_migrated(path=None) -> dict:
    con = connect(path)
    try:
        return migrate(con, vacuum=True)
    finally:
        con.close()


# --------------------------------------------------------------------------- #
#  public book operations (connection passed in)
# --------------------------------------------------------------------------- #
def _row(con, bid: str):
    return con.execute("SELECT id,created,title,params,book FROM books WHERE id=?",
                       (bid,)).fetchone()


def get_compact(con, bid: str) -> dict:
    """Return the compact key book (used for the Vault / key book pages)."""
    key = str(bid or "").lower()
    r = _row(con, key)
    if not r:
        raise KeyError(bid)
    bk = json.loads(r["book"])
    if is_legacy_full(bk):
        full = _migrate_legacy(con, r)
        bk = compact_from_book(full)
    bk["uic"] = key
    return bk


def get_book(con, bid: str) -> dict:
    """Return the full playable book, rebuilding it from the compact key book."""
    key = str(bid or "").lower()
    cached = _cache_get(key)
    if cached is not None:
        return cached
    r = _row(con, key)
    if not r:
        raise KeyError(bid)
    stored = json.loads(r["book"])
    if is_legacy_full(stored):
        full = _migrate_legacy(con, r)
        return full
    full = rebuild_book(stored, json.loads(r["params"] or "{}"))
    _cache_put(key, full)
    return full


def put_book(con, book: dict, params: dict, model_state: Optional[dict] = None) -> str:
    """Persist ONLY the compact key book; returns the book UIC/id."""
    bid = str(book.get("uic") or "").lower()
    ok = len(bid) == 12 and all(ch in "0123456789abcdef" for ch in bid)
    while (not ok) or _row(con, bid) is not None:
        bid = uuid.uuid4().hex[:12]
        ok = True
    book["uic"] = bid
    full_params = _snapshot_params(params, book, model_state)
    compact = compact_from_book(book)
    con.execute("INSERT INTO books VALUES(?,?,?,?,?)",
                (bid, int(book.get("created", time.time())), book.get("title", ""),
                 json.dumps(full_params, ensure_ascii=False),
                 json.dumps(compact, ensure_ascii=False, separators=(",", ":"))))
    con.commit()
    _cache_put(bid, book)
    return bid


def list_books(con, limit: int = 40) -> List[dict]:
    rows = con.execute("SELECT id,created,title,params FROM books ORDER BY created DESC LIMIT ?",
                       (int(limit),)).fetchall()
    out = []
    for r in rows:
        try:
            p = json.loads(r["params"] or "{}")
        except Exception:                              # noqa: BLE001
            p = {}
        out.append(dict(id=r["id"], uic=r["id"], created=r["created"], title=r["title"],
                        counts=p.get("counts", {}), lang=p.get("lang"), theme=p.get("theme"),
                        seed=p.get("seed")))
    return out


def delete_book(con, bid: str) -> bool:
    key = str(bid or "").lower()
    cur = con.execute("DELETE FROM books WHERE id=?", (key,))
    con.commit()
    clear_cache(key)
    return cur.rowcount > 0


def db_stats(path=None) -> dict:
    dbp = Path(path) if path else DEFAULT_DB
    con = connect(dbp)
    try:
        n = con.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        total = con.execute("SELECT COALESCE(SUM(length(book)),0) FROM books").fetchone()[0] or 0
        maxb = con.execute("SELECT COALESCE(MAX(length(book)),0) FROM books").fetchone()[0] or 0
    finally:
        con.close()
    return dict(path=str(dbp), size_bytes=os.path.getsize(dbp) if dbp.exists() else 0,
                books=n, book_json_chars=total, max_book_json_chars=maxb)
