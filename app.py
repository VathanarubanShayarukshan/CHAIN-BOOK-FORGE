"""CHAIN BOOK FORGE — web app (FastAPI).  Run:  python run.py  →  http://127.0.0.1:7860"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from bookgen import AI, DifficultyModel, VERSION, generate_book
from exporters import (guide_html, guide_pdf, pdf_engine, playwright_ready, to_html,
                       to_json, to_markdown, to_pdf, uic_display, vault_html, vault_pdf)

DB = Path(os.environ.get("CHAINBOOK_DB", "chainbook.db"))
FAVICON = Path(__file__).resolve().parent / "assets" / "chain-book-forge.ico"
app = FastAPI(title="Chain Book Forge", version=VERSION)


@app.middleware("http")
async def _payload_limit(request: Request, call_next):
    cl = request.headers.get("content-length")
    if cl and int(cl) > 2 * 1024 * 1024:
        return JSONResponse({"error": "payload too large"}, status_code=413)
    return await call_next(request)


@app.exception_handler(HTTPException)
async def _http_err(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


async def _body(request: Request) -> dict:
    try:
        d = await request.json()
    except Exception:                                       # noqa: BLE001
        return {}
    return d or {}


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.executescript("""
    CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY,created INT,title TEXT,
        params TEXT,book TEXT);
    CREATE TABLE IF NOT EXISTS ratings(id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id TEXT,idx INT,target REAL,score REAL,ts INT);
    CREATE TABLE IF NOT EXISTS model(k TEXT PRIMARY KEY,v TEXT);
    """)
    return con


def load_model() -> DifficultyModel:
    with db() as c:
        r = c.execute("SELECT v FROM model WHERE k='w'").fetchone()
    return DifficultyModel(json.loads(r["v"]) if r else None)


def save_model(m: DifficultyModel):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO model(k,v) VALUES('w',?)",
                  (json.dumps(m.state()),))


def _norm_uic(s: str) -> str:
    """Normalise a user-typed UIC (XXXX-XXXX-XXXX, any case) to 12 lowercase hex chars."""
    raw = str(s or "").strip().lower().replace("-", "").replace(" ", "")
    return raw if len(raw) == 12 and all(ch in "0123456789abcdef" for ch in raw) else ""


def get_book(bid: str) -> dict:
    with db() as c:
        r = c.execute("SELECT book FROM books WHERE id=?", (bid,)).fetchone()
    if not r:
        raise KeyError(bid)
    book = json.loads(r["book"])
    book.setdefault("uic", bid)
    return book


def vault_book(uic: str) -> dict:
    """Look up a book by its UIC (the server keeps the vault; the book never contains it)."""
    bid = _norm_uic(uic)
    if not bid:
        raise KeyError(uic)
    return get_book(bid)


@app.get("/favicon.ico")
def favicon():
    if FAVICON.exists():
        return Response(FAVICON.read_bytes(), media_type="image/x-icon",
                        headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(404, "no icon")


@app.get("/api/guide/preview", response_class=HTMLResponse)
def guide_preview(lang: str = "en", theme: str = "light"):
    return guide_html(lang, theme)


@app.get("/api/guide/download/{fmt}")
def download_guide(fmt: str, lang: str = "en", theme: str = "light", request: Request = None):
    if fmt == "html":
        data = guide_html(lang, theme).encode("utf-8")
        return Response(data, media_type="text/html",
                        headers={"Content-Disposition": 'attachment; filename="guide.html"'})
    elif fmt == "pdf":
        try:
            data = guide_pdf(lang, theme)
        except Exception as exc:
            raise HTTPException(500, str(exc))
        return Response(data, media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="guide.pdf"'})
    raise HTTPException(400, "bad format")


@app.get("/api/health")
def health():
    return dict(
        ok=True,
        version=VERSION, pdf_engine=pdf_engine(),
        cpu_threads=max(1, (os.cpu_count() or 2) - 1),
        playwright=playwright_ready(), weasyprint=_has("weasyprint"), reportlab=_has("reportlab"),
        llama_cpp=_has("llama_cpp"), waitress=_has("uvicorn"),
        model=load_model().state())


def _has(mod):
    try:
        __import__(mod)
        return True
    except Exception:                                       # noqa: BLE001
        return False


@app.post("/api/ai/test")
async def ai_test(request: Request):
    d = await _body(request)
    ai = AI(d.get("backend", "local"), d.get("model", ""), d.get("base_url", ""),
            d.get("api_key", ""), d.get("gguf_path", ""))
    return ai.health()


@app.post("/api/generate")
async def generate(request: Request):
    d = await _body(request)
    counts = {k: max(0, min(30, int((d.get("counts") or {}).get(k, 0) or 0)))
              for k in ("easy", "medium", "hard")}
    if sum(counts.values()) == 0:
        raise HTTPException(400, "At least one mission required")
    if sum(counts.values()) > 40:
        raise HTTPException(400, "Max 40 missions per book")
    seed_raw = d.get("seed")
    seed = int(seed_raw) if str(seed_raw or "").strip() else 0
    params = dict(
        counts=counts, lang=d.get("lang", "en"),
        theme=d.get("theme", "light"), page_size=d.get("page_size", "A4"),
        seed=seed,
        title=(d.get("title") or "").strip()[:80],
        subtitle=(d.get("subtitle") or "").strip()[:120],
        owner=(d.get("owner") or "").strip()[:60],
        grid=max(0, min(9, int(d.get("grid", 0) or 0))),
        autotune=bool(d.get("autotune", True)),
        shuffle=bool(d.get("shuffle", True)))
    ai_cfg = d.get("ai") or {}
    ai = AI(ai_cfg.get("backend", "local"),
            ai_cfg.get("model", ""),
            ai_cfg.get("base_url", ""),
            ai_cfg.get("api_key", ""),
            ai_cfg.get("gguf_path", ""))
    mdl = load_model()
    try:
        book = generate_book(params, mdl, ai)
    except Exception as exc:                                # noqa: BLE001
        raise HTTPException(500, f"Generation failed: {exc}")
    bid = book["uic"]
    with db() as c:
        while c.execute("SELECT 1 FROM books WHERE id=?", (bid,)).fetchone():
            bid = uuid.uuid4().hex[:12]
            book["uic"] = bid
        c.execute("INSERT INTO books VALUES(?,?,?,?,?)",
                  (bid, book["created"], book["title"],
                   json.dumps(params, ensure_ascii=False),
                   json.dumps(book, ensure_ascii=False)))
    return dict(id=bid, uic=uic_display(bid), pages=book["pages"], code=book["code"],
                seed=book["seed"], build_ms=book["build_ms"],
                ai_note=ai.last_error,
                missions=[dict(no=m["no"], difficulty=m["difficulty"],
                               score=m["difficulty_score"],
                               band=m["difficulty_band"],
                               name=m["name_ta"] if params["lang"] == "ta" else m["name_en"],
                               links=len(m["keys"]), n=m["n"], limit=m["limit"])
                          for m in book["missions"]])


@app.get("/api/book/{bid}/preview", response_class=HTMLResponse)
def preview(bid: str):
    try:
        return to_html(get_book(bid), preview=True)
    except KeyError:
        raise HTTPException(404, "Book not found")


@app.get("/api/book/{bid}/download/{fmt}")
def download(bid: str, fmt: str, request: Request):
    try:
        book = get_book(bid)
    except KeyError:
        raise HTTPException(404, "not found")
    stem = f"chainbook_{book['seed']}_{bid}"
    if fmt == "html":
        data, mime, ext = to_html(book).encode("utf-8"), "text/html", "html"
    elif fmt == "md":
        data, mime, ext = to_markdown(book).encode("utf-8"), "text/markdown", "md"
    elif fmt == "json":
        data, mime, ext = to_json(book).encode("utf-8"), "application/json", "json"
    elif fmt == "pdf":
        try:
            data = to_pdf(book, request.query_params.get("engine", "auto"))
        except Exception as exc:                            # noqa: BLE001
            raise HTTPException(500, str(exc))
        mime, ext = "application/pdf", "pdf"
    else:
        raise HTTPException(400, "bad format")
    return Response(data, media_type=mime,
                    headers={"Content-Disposition": f'attachment; filename="{stem}.{ext}"'})


@app.get("/api/book/{bid}/vault/preview", response_class=HTMLResponse)
def vault_preview(bid: str):
    try:
        return vault_html(vault_book(bid), preview=True)
    except KeyError:
        raise HTTPException(404, "Book not found for this UIC")


@app.get("/api/book/{bid}/vault/download/{fmt}")
def vault_download(bid: str, fmt: str, request: Request):
    try:
        book = vault_book(bid)
    except KeyError:
        raise HTTPException(404, "Book not found for this UIC")
    raw = _norm_uic(bid)
    stem = f"vault_{book['seed']}_{raw}"
    if fmt == "html":
        data, mime, ext = vault_html(book).encode("utf-8"), "text/html", "html"
    elif fmt == "pdf":
        try:
            data = vault_pdf(book, request.query_params.get("engine", "auto"))
        except Exception as exc:                            # noqa: BLE001
            raise HTTPException(500, str(exc))
        mime, ext = "application/pdf", "pdf"
    else:
        raise HTTPException(400, "bad format")
    return Response(data, media_type=mime,
                    headers={"Content-Disposition": f'attachment; filename="{stem}.{ext}"'})


@app.get("/api/library")
def library():
    with db() as c:
        rows = c.execute("SELECT id,created,title,params FROM books "
                         "ORDER BY created DESC LIMIT 40").fetchall()
    out = []
    for r in rows:
        p = json.loads(r["params"])
        out.append(dict(id=r["id"], uic=uic_display(r["id"]), created=r["created"],
                        title=r["title"], counts=p.get("counts", {}),
                        lang=p.get("lang"), theme=p.get("theme")))
    return out


@app.delete("/api/book/{bid}")
def delete(bid: str):
    with db() as c:
        c.execute("DELETE FROM books WHERE id=?", (bid,))
    return {"ok": True}


@app.post("/api/rate")
async def rate(request: Request):
    d = await _body(request)
    try:
        book = get_book(d["id"])
        m = book["missions"][int(d["idx"])]
    except Exception:                                       # noqa: BLE001
        raise HTTPException(400, "bad request")
    target = {"easy": 0.20, "right": 0.55, "hard": 0.88}.get(d.get("rating"), 0.55)
    mdl = load_model()
    before = mdl.predict(m)
    mdl.update(m, target)
    save_model(mdl)
    with db() as c:
        c.execute("INSERT INTO ratings(book_id,idx,target,score,ts) VALUES(?,?,?,?,?)",
                  (d["id"], int(d["idx"]), target, before, int(time.time())))
    return dict(before=round(before, 4), after=round(mdl.predict(m), 4),
                trained=mdl.n, loss=round(mdl.loss, 5), weights=mdl.state())


@app.get("/api/model")
def model_state():
    m = load_model()
    with db() as c:
        n = c.execute("SELECT COUNT(*) n FROM ratings").fetchone()["n"]
    return dict(state=m.state(), features=m.FEATURES, ratings=n)


@app.post("/api/model/reset")
def model_reset():
    save_model(DifficultyModel())
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX


# --------------------------------------------------------------------------- #
INDEX = r"""<!DOCTYPE html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chain Book Forge — Chain Key puzzle-book generator</title>
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Black+Ops+One&family=Noto+Sans+Tamil:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>
:root{--bg:#0c1109;--bg2:#131a0f;--pan:#1b2415;--pan2:#26331b;--line:#33421f;
--ink:#e9ddc2;--dim:#c8b78a;--mut:#8b8f74;--amber:#f0a91f;--fire:#ff8330;
--red:#cf3b32;--grn:#93e88a;--steel:#4d84c4;--gold:#dfb03f;
--disp:'Black Ops One','Segoe UI',system-ui,sans-serif;--tam:'Segoe UI',system-ui,'Noto Sans Tamil','Nirmala UI',sans-serif}
*{margin:0;padding:0;box-sizing:border-box}
html{scroll-behavior:smooth}
body{font-family:var(--tam);background:var(--bg);color:var(--ink);line-height:1.6;overflow-x:hidden}
::-webkit-scrollbar{width:11px;height:11px}
::-webkit-scrollbar-track{background:var(--bg2)}
::-webkit-scrollbar-thumb{background:linear-gradient(180deg,#6f8a41,#4c6130);border-radius:7px;border:2px solid var(--bg2)}
::-webkit-scrollbar-thumb:hover{background:linear-gradient(180deg,var(--amber),var(--fire))}
*{scrollbar-width:thin;scrollbar-color:#6f8a41 var(--bg2)}
button,input,select,textarea{font-family:var(--tam);font-size:14px}
button{cursor:pointer;border:none;background:none;color:inherit}
:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
nav{position:fixed;inset:0 0 auto 0;height:60px;z-index:100;display:flex;align-items:center;gap:8px;
padding:0 16px;background:rgba(12,17,9,.92);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:9px;margin-right:auto}
.brand .logo{width:32px;height:32px;flex:none;overflow:hidden;border-radius:9px;box-shadow:0 2px 8px rgba(0,0,0,.45)}
.brand .logo img{width:32px;height:32px;display:block}
.brand b{font-family:var(--disp);font-size:15px;letter-spacing:.05em;display:block;line-height:1.1}
.brand small{font-size:9.5px;color:var(--dim)}
.nbtn{padding:8px 13px;border-radius:9px;font-weight:800;font-size:13px;border:1.5px solid var(--line);color:var(--dim);transition:.18s}
.nbtn:hover{border-color:var(--amber);color:var(--amber)}
.nbtn.p{background:linear-gradient(135deg,var(--amber),var(--fire));color:#0c1109;border:none}
main{max-width:1400px;margin:0 auto;padding:80px 20px 60px}
.hero{padding:26px 0 30px;position:relative}
.tag{display:inline-block;background:rgba(207,59,50,.15);border:1.5px solid var(--red);color:#ff9e97;
padding:5px 14px;border-radius:5px;font-family:var(--disp);font-size:11px;letter-spacing:.26em;transform:rotate(-1deg)}
h1{font-size:clamp(32px,5.4vw,58px);font-weight:900;line-height:1.1;margin:14px 0 8px;
text-shadow:3px 3px 0 rgba(207,59,50,.45)}
h1 span{color:var(--amber)}
.lead{color:var(--dim);max-width:820px;font-size:15px}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
.chip{background:var(--pan);border:1px solid var(--line);border-radius:99px;padding:6px 14px;font-size:12.5px;font-weight:700}
.chip b{color:var(--grn)}
.grid{display:grid;grid-template-columns:400px minmax(0,1fr);gap:22px;margin-top:26px}
@media(max-width:1080px){.grid{grid-template-columns:1fr}}
.panel{background:linear-gradient(165deg,var(--pan2),var(--pan));border:1px solid var(--line);border-radius:16px;padding:18px}
.panel h3{font-family:var(--disp);font-size:12px;letter-spacing:.2em;color:var(--grn);margin-bottom:12px}
.field{margin-bottom:13px}
.field label{display:block;font-size:12px;font-weight:800;color:var(--dim);margin-bottom:5px}
.field input[type=text],.field input[type=number],.field select,.field input[type=password]{
width:100%;background:var(--bg);border:1.5px solid var(--line);color:var(--ink);padding:9px 11px;border-radius:9px;font-weight:600}
.field input:focus,.field select:focus{border-color:var(--amber)}
.counts{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}
.cnt{background:var(--bg);border:1.5px solid var(--line);border-radius:11px;padding:9px;text-align:center}
.cnt.easy{border-color:#4c6130}.cnt.medium{border-color:#8a6a10}.cnt.hard{border-color:#8a2a22}
.cnt small{display:block;font-size:10.5px;font-weight:800;color:var(--dim)}
.cnt .stepper{display:flex;align-items:center;gap:5px;margin-top:5px}
.cnt button{width:26px;height:26px;border-radius:7px;background:var(--pan2);font-weight:900;font-size:15px;line-height:1}
.cnt button:hover{background:var(--amber);color:#0c1109}
.cnt input{width:100%;text-align:center;background:transparent;border:none;color:var(--ink);font-family:var(--disp);font-size:20px}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:9px}
.seg{display:flex;gap:5px;background:var(--bg);border:1.5px solid var(--line);border-radius:10px;padding:4px}
.seg button{flex:1;padding:7px;border-radius:7px;font-weight:800;font-size:12px;color:var(--dim)}
.seg button.on{background:linear-gradient(135deg,var(--amber),var(--fire));color:#0c1109}
.toggle{display:flex;align-items:center;gap:9px;font-size:12.5px;font-weight:700;color:var(--dim);margin-bottom:9px;cursor:pointer}
.toggle input{width:17px;height:17px;accent-color:var(--amber)}
.go{width:100%;padding:14px;border-radius:12px;background:linear-gradient(135deg,var(--amber),var(--fire));
color:#0c1109;font-weight:900;font-size:16px;margin-top:6px;transition:.2s;box-shadow:0 8px 24px rgba(240,169,31,.32)}
.go:hover:not(:disabled){transform:translateY(-2px)}
.go:disabled{opacity:.5}
.stats{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.stat{background:var(--bg);border:1px solid var(--line);border-radius:9px;padding:7px 12px;font-size:11.5px;font-weight:700;color:var(--dim)}
.stat b{display:block;font-family:var(--disp);font-size:16px;color:var(--ink)}
.dl{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}
.dl a{display:block;text-align:center;padding:11px 6px;border-radius:10px;border:1.5px solid var(--line);
font-weight:800;font-size:12.5px;color:var(--dim);text-decoration:none;transition:.18s}
.dl a:hover{border-color:var(--grn);color:var(--grn);transform:translateY(-2px)}
.dl a.off{opacity:.35;pointer-events:none}
.preview{background:var(--pan);border:1px solid var(--line);border-radius:16px;overflow:hidden;display:flex;flex-direction:column;min-height:640px}
.pbar{display:flex;align-items:center;gap:10px;padding:11px 15px;border-bottom:1px solid var(--line);background:var(--bg2)}
.pbar b{font-size:13px}
.pbar .sp{margin-left:auto;font-size:11.5px;color:var(--mut)}
iframe{flex:1;width:100%;border:none;background:#2b2f26;min-height:600px}
.empty{flex:1;display:grid;place-items:center;text-align:center;padding:40px;color:var(--mut)}
.empty .big{font-size:52px;margin-bottom:10px}
.missions{margin-top:14px;display:flex;flex-direction:column;gap:6px;max-height:280px;overflow-y:auto}
.mi{display:flex;align-items:center;gap:9px;background:var(--bg);border:1px solid var(--line);border-radius:9px;padding:7px 10px;font-size:12px}
.mi .no{font-family:var(--disp);color:var(--amber);width:24px}
.mi .nm{flex:1;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mi .bd{font-size:9.5px;font-weight:900;padding:2px 8px;border-radius:99px}
.bd.easy{background:rgba(147,232,138,.16);color:var(--grn)}
.bd.medium{background:rgba(240,169,31,.16);color:var(--amber)}
.bd.hard{background:rgba(207,59,50,.18);color:#ff9e97}
.rate{display:flex;gap:4px}
.rate button{width:24px;height:24px;border-radius:6px;background:var(--pan2);font-size:12px}
.rate button:hover{background:var(--amber);color:#0c1109}
.modal{display:none;position:fixed;inset:0;z-index:300;background:rgba(6,9,5,.75);backdrop-filter:blur(4px)}
.modalbox{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:min(780px,94vw);max-height:86vh;overflow:auto;
background:linear-gradient(165deg,var(--pan2),var(--pan));border:1.5px solid var(--line);border-radius:16px;padding:16px}
.mhead{display:flex;align-items:center;margin-bottom:12px}
.mhead b{font-family:var(--disp);font-size:14px;letter-spacing:.1em;color:var(--grn)}
.mhead button{margin-left:auto;padding:6px 12px;border-radius:9px;border:1.5px solid var(--line);color:var(--dim);font-weight:800}
.mhead button:hover{border-color:var(--red);color:#ff9e97}
.mtabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.mtabs button{padding:8px 14px;border-radius:9px;border:1.5px solid var(--line);font-weight:800;font-size:12.5px;color:var(--dim)}
.mtabs button.on{background:var(--pan2);border-color:var(--amber);color:var(--amber)}
.lib{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.bk{background:var(--pan);border:1px solid var(--line);border-radius:13px;padding:14px}
.bk b{display:block;font-size:13.5px;margin-bottom:4px}
.bk small{color:var(--mut);font-size:11px}
.bk .acts{display:flex;gap:6px;margin-top:10px}
.bk .acts a,.bk .acts button{flex:1;text-align:center;padding:6px;border-radius:8px;border:1px solid var(--line);
font-size:11px;font-weight:800;color:var(--dim);text-decoration:none}
.bk .acts a:hover{border-color:var(--grn);color:var(--grn)}
.bk .acts button:hover{border-color:var(--red);color:#ff9e97}
.ml{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:800px){.ml{grid-template-columns:1fr}}
.bars{display:flex;flex-direction:column;gap:7px}
.bar{display:flex;align-items:center;gap:9px;font-size:11.5px;font-weight:700}
.bar .lb{width:92px;color:var(--dim)}
.bar .tr{flex:1;height:9px;background:var(--bg);border-radius:5px;overflow:hidden}
.bar .fl{height:100%;background:linear-gradient(90deg,var(--grn),var(--amber));border-radius:5px;transition:width .5s}
.bar .vl{width:52px;text-align:right;font-family:var(--disp);color:var(--amber)}
.health{display:flex;flex-direction:column;gap:7px}
.hl{display:flex;align-items:center;gap:9px;font-size:12.5px;font-weight:700;background:var(--bg);
border:1px solid var(--line);border-radius:9px;padding:8px 12px}
.dot{width:9px;height:9px;border-radius:50%;flex:none}
.dot.ok{background:var(--grn);box-shadow:0 0 8px var(--grn)}
.dot.no{background:var(--mut)}
.hl small{margin-left:auto;color:var(--mut);font-weight:600;font-size:11px}
#toasts{position:fixed;bottom:18px;left:18px;z-index:200;display:flex;flex-direction:column;gap:8px;max-width:min(360px,86vw)}
.toast{background:var(--pan2);border:1px solid var(--line);border-left:4px solid var(--steel);
padding:11px 15px;border-radius:10px;font-size:12.5px;font-weight:700;box-shadow:0 10px 28px rgba(0,0,0,.5);animation:tin .26s both}
.toast.ok{border-left-color:var(--grn)}.toast.bad{border-left-color:var(--red)}.toast.warn{border-left-color:var(--amber)}
@keyframes tin{from{opacity:0;transform:translateX(-24px)}to{opacity:1;transform:none}}
.spin{display:inline-block;width:15px;height:15px;border:2.5px solid rgba(0,0,0,.25);border-top-color:#0c1109;border-radius:50%;animation:sp .7s linear infinite;vertical-align:-2px}
@keyframes sp{to{transform:rotate(360deg)}}
.rv{opacity:0;transform:translateY(22px);transition:.6s}.rv.in{opacity:1;transform:none}
footer{text-align:center;padding:30px;color:var(--mut);font-size:12px;border-top:1px solid var(--line);margin-top:40px}
footer b{font-family:var(--disp);color:var(--gold)}
.note{font-size:11.5px;color:var(--mut);margin-top:8px;line-height:1.5}
.stat b.uic{font-family:Consolas,'Courier New',monospace;font-size:12.5px;letter-spacing:.04em;color:var(--amber)}
.vaultbox{margin-top:12px;border:1.5px solid #6b2a22;border-radius:13px;padding:12px 13px;background:linear-gradient(160deg,rgba(207,59,50,.16),rgba(27,36,21,.92))}
.vbh{display:flex;align-items:center;gap:8px;margin-bottom:5px;flex-wrap:wrap}
.vbl{font-weight:900;font-size:13.5px;color:#ffb4ac}
.vbl small{font-family:var(--disp);font-size:10px;letter-spacing:.12em;color:var(--amber);margin-left:4px}
.vbt{margin-left:auto;font-size:10px;font-weight:800;color:var(--dim);border:1px solid var(--line);border-radius:99px;padding:2px 8px;white-space:nowrap}
.vbd{font-size:11.5px;color:var(--dim);line-height:1.5;margin-bottom:8px}
.vbf{display:flex;gap:6px}
.vbf input{flex:1;min-width:0;background:var(--bg);border:1.5px solid #7a3a30;color:var(--amber);padding:9px 10px;border-radius:9px;font-family:Consolas,'Courier New',monospace;font-weight:800;font-size:13.5px;letter-spacing:.08em;text-transform:uppercase}
.vbf input::placeholder{color:#6c5a3a}
.vbf input:focus{border-color:var(--amber);outline:none}
.vb{padding:9px 11px;border-radius:9px;border:1.5px solid #7a3a30;font-weight:800;font-size:12px;color:#ffb4ac;white-space:nowrap;transition:.18s}
.vb:hover{background:rgba(207,59,50,.25);border-color:var(--red);color:#fff}
.vb.pdf{background:linear-gradient(135deg,var(--amber),var(--fire));border:none;color:#0c1109}
.vb.pdf:hover{filter:brightness(1.08);color:#0c1109}
.vbn{font-size:10.5px;color:var(--mut);margin-top:7px;line-height:1.45}
</style></head><body>
<nav>
  <div class="brand"><div class="logo"><img src="/favicon.ico" alt="Chain Book Forge"></div><div><b>CHAIN BOOK FORGE</b><small>Chain Key puzzle-book generator</small></div></div>
  <button class="nbtn" id="snd">🔊 <span>Sound</span></button>
  <button class="nbtn" id="guideBtn" onclick="window.open('/api/guide/preview?lang='+$('#lang').value+'&theme='+(document.querySelector('#theme button.on')?.dataset.v||'light'),'_blank')">📖 <span>Guide</span></button>
  <button class="nbtn" id="setbtn">⚙️ <span>Settings</span></button>
  <button class="nbtn p" id="topGen">⚡ Generate</button>
</nav>
<main>
  <div class="hero rv">
    <span class="tag">★ CPU ONLY · NO GPU · OFFLINE READY ★</span>
    <h1>Forge your own <span>Chain Key book</span></h1>
    <p class="lead">Choose how many easy / medium / hard missions you want — the algorithm builds every map, <b>verifies</b> it (solvability + guard sight + uniqueness) and hands it to you as PDF / HTML / Markdown / JSON. AI writes only the story; the math is our own algorithm.</p>
    <div class="chips">
      <span class="chip">🧮 <b>Constraint solver</b> + validator</span>
      <span class="chip">🧠 <b>SGD difficulty model</b> (pure Python)</span>
      <span class="chip">🤖 AI: local / Ollama / API / GGUF</span>
      <span class="chip">🖨 PDF · HTML · MD · JSON</span>
      <span class="chip">🎨 Light · Dark · Ink-saver</span>
    </div>
  </div>

  <div class="grid">
    <div>
      <div class="panel rv">
        <h3>⚙️ Book setup</h3>
        <div class="field"><label>Number of missions</label>
          <div class="counts">
            <div class="cnt easy"><small>😌 Easy</small><div class="stepper">
              <button data-d="easy" data-s="-1">−</button><input id="c_easy" type="number" value="3" min="0" max="30"><button data-d="easy" data-s="1">+</button></div></div>
            <div class="cnt medium"><small>⚔️ Medium</small><div class="stepper">
              <button data-d="medium" data-s="-1">−</button><input id="c_medium" type="number" value="5" min="0" max="30"><button data-d="medium" data-s="1">+</button></div></div>
            <div class="cnt hard"><small>🔥 Hard</small><div class="stepper">
              <button data-d="hard" data-s="-1">−</button><input id="c_hard" type="number" value="2" min="0" max="30"><button data-d="hard" data-s="1">+</button></div></div>
          </div>
        </div>
        <div class="row2">
          <div class="field"><label>Language</label><select id="lang"><option value="en" selected>English</option><option value="ta">தமிழ் (Tamil)</option></select></div>
          <div class="field"><label>Paper</label><select id="page"><option>A4</option><option>Letter</option></select></div>
        </div>
        <div class="field"><label>Theme</label>
          <div class="seg" id="theme"><button data-v="light" class="on">☀️ Light</button><button data-v="dark">🌙 Dark</button><button data-v="ink">🖨 Ink-saver</button></div></div>
        <div class="row2">
          <div class="field"><label>Seed (blank = random)</label><input id="seed" type="number" placeholder="20261220"></div>
          <div class="field"><label>Grid size (0 = auto)</label><input id="grid" type="number" value="0" min="0" max="9"></div>
        </div>
        <label class="toggle"><input type="checkbox" id="autotune" checked>🧠 ML auto-tune (match difficulty targets)</label>
        <div class="field" style="margin-top:2px"><label>Title <span style="color:var(--mut);font-weight:600">(optional)</span></label><input id="title" type="text" placeholder="Shadow Strike — Chain Key"></div>
        <div class="field"><label>Commander name <span style="color:var(--mut);font-weight:600">(optional · printed on the cover)</span></label><input id="owner" type="text" placeholder="SHAYARU"></div>
        <button class="go" id="gen">⚡ Generate book</button>
        <div class="stats" id="stats"></div>
        <div class="dl" id="dl">
          <a class="off" id="d_pdf">📕 PDF</a><a class="off" id="d_html">🌐 HTML</a>
          <a class="off" id="d_md">📝 MD</a><a class="off" id="d_json">{ } JSON</a>
        </div>
        <p class="note" id="pdfnote"></p>
        <div class="vaultbox" id="vaultbox">
          <div class="vbh"><span class="vbl">🔒 Final Vault <small>VERIFY HERE ONLY</small></span><span class="vbt">Server only</span></div>
          <p class="vbd">The <b>Final Vault</b> with the answers is <b>not</b> in the book or its PDF / HTML / MD (so nobody can cheat by peeking). Enter the book's <b>UIC</b> to fetch it separately here.</p>
          <div class="vbf">
            <input id="vaultId" type="text" placeholder="XXXX-XXXX-XXXX" maxlength="16" autocomplete="off" spellcheck="false" aria-label="Book UIC">
            <button class="vb" id="vaultPrev">👁 Preview</button>
            <button class="vb pdf" id="vaultPdf">📕 PDF</button>
          </div>
          <p class="vbn" id="vaultNote">After generating a book its UIC is filled in here automatically — or type any other book's UIC.</p>
        </div>
        <div class="dl" style="grid-template-columns:1fr">
          <a id="g_html" href="/api/guide/download/html">📖 Guide HTML</a>
        </div>
        <p class="note">Guide = rules + formulas (2 pages). It is not included in mission books — returning players do not need it.</p>
      </div>
    </div>

    <div>
      <div class="preview rv">
        <div class="pbar"><b>📖 Preview</b><span class="sp" id="pinfo">No book yet</span></div>
        <div class="empty" id="empty"><div><div class="big">📖</div>
          <p>Choose your settings on the left,<br>then press <b>“Generate book”</b></p></div></div>
        <iframe id="frame" style="display:none" title="preview"></iframe>
      </div>
      <div class="panel rv" style="margin-top:16px">
        <h3>🎯 Missions + difficulty score (easy → medium → hard)</h3>
        <div class="missions" id="missions"><p class="note">Appears here after you generate a book.</p></div>
      </div>
    </div>
  </div>

  <div id="settings" class="modal"><div class="modalbox">
    <div class="mhead"><b>⚙️ Settings</b><button id="setx">✕</button></div>
    <div class="mtabs">
      <button data-st="ai">🤖 AI (story only)</button>
      <button data-st="lib">📚 Library</button>
      <button data-st="ml">🧠 ML model</button>
      <button data-st="health">🩺 System health</button>
    </div>
    <div id="st_ai">
      <div class="field"><label>Backend</label><select id="ai_b">
        <option value="local">🏠 Local templates (offline)</option>
        <option value="ollama">🦙 Ollama (local GGUF)</option>
        <option value="openai">🔑 OpenAI-compatible API</option>
        <option value="gguf">📦 llama-cpp-python (GGUF file)</option></select></div>
      <div class="field"><label>Model name</label><input id="ai_m" type="text" placeholder="qwen2.5:1.5b-instruct"></div>
      <div class="field" id="f_url" style="display:none"><label>Base URL</label><input id="ai_u" type="text" placeholder="http://127.0.0.1:11434"></div>
      <div class="field" id="f_key" style="display:none"><label>API key (never saved)</label><input id="ai_k" type="password" placeholder="sk-..."></div>
      <div class="field" id="f_gguf" style="display:none"><label>GGUF file path</label><input id="ai_g" type="text" placeholder="/home/user/models/qwen2.5-1.5b-q4_k_m.gguf"></div>
      <button class="nbtn" id="ai_test" style="width:100%">🔌 Test connection</button>
      <p class="note">⚠️ AI writes only the story lines. Maps / math / answers — all from our own algorithm. If the AI fails, a local template is used automatically.</p>
    </div>
    <div id="st_lib" style="display:none"><div class="lib" id="lib"></div></div>
    <div id="st_ml" style="display:none"><div class="ml">
      <div class="panel"><h3>Weights</h3><div class="bars" id="bars"></div>
        <div class="stats" id="mlstats"></div>
        <button class="nbtn" id="mlreset" style="margin-top:12px">↺ Reset model</button></div>
      <div class="panel"><h3>How does it work?</h3>
        <p class="note" style="font-size:12.5px;color:var(--dim)">
        It is a <b>logistic regression</b> — pure Python, no libraries, no GPU.<br><br>
        <b>Features:</b> chain length, grid size, * / % ratio, decoy density, guards, sight squares, step-limit tightness, obstacles, key size.<br><br>
        <b>Training:</b> when you rate a mission “easy / right / hard”, the weights are updated with SGD:<br>
        <code>w ← w − η · 2(s−t) · s(1−s) · x</code><br><br>
        Next time you generate a book, auto-tune uses this model to pick a difficulty that matches your taste. Weights are stored in SQLite.</p></div>
    </div></div>
    <div id="st_health" style="display:none"><div class="panel"><h3>System</h3><div class="health" id="health"></div>
      <p class="note">PDF: with Playwright (headless Chromium), Tamil prints fully; otherwise ReportLab prints with English labels. HTML always renders Tamil correctly.</p></div></div>
  </div></div>
</main>
<footer>CHAIN BOOK FORGE v<span id="ver"></span> · made for <b>SHAYARU</b> · CPU only · your data stays on your machine</footer>
<div id="toasts"></div>

<script>
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
let BID=null, mute=localStorage.getItem('cbf_mute')==='1', AC=null;
function beep(f,d,t){if(mute)return;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();
const o=AC.createOscillator(),g=AC.createGain();o.type=t||'square';o.frequency.value=f;
g.gain.setValueAtTime(.09,AC.currentTime);g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+d);
o.connect(g);g.connect(AC.destination);o.start();o.stop(AC.currentTime+d)}catch(e){}}
function ok(){beep(660,.09);setTimeout(()=>beep(880,.12),90)}
function toast(m,t){const e=document.createElement('div');e.className='toast '+(t||'');e.textContent=m;
$('#toasts').appendChild(e);setTimeout(()=>{e.style.opacity=0;setTimeout(()=>e.remove(),300)},3200)}
$('#snd').onclick=()=>{mute=!mute;localStorage.setItem('cbf_mute',mute?'1':'0');
$('#snd').innerHTML=mute?'🔇 <span>Muted</span>':'🔊 <span>Sound</span>';if(!mute)beep(700,.07)};
if(mute)$('#snd').innerHTML='🔇 <span>Muted</span>';
$$('.cnt button').forEach(b=>b.onclick=()=>{const i=$('#c_'+b.dataset.d);
i.value=Math.max(0,Math.min(30,(+i.value||0)+ +b.dataset.s));beep(520,.04)});
$$('#theme button').forEach(b=>b.onclick=()=>{$$('#theme button').forEach(x=>x.classList.remove('on'));
b.classList.add('on');beep(600,.04)});
$('#g_html').onclick=function(){const th=document.querySelector('#theme button.on')?.dataset.v||'light';
 this.href='/api/guide/download/html?lang='+$('#lang').value+'&theme='+th};
function setTab(s){$$('.mtabs button').forEach(x=>x.classList.toggle('on',x.dataset.st===s));
['ai','lib','ml','health'].forEach(k=>$('#st_'+k).style.display=k===s?'':'none');
localStorage.setItem('cbf_st',s);beep(560,.04);
if(s==='lib')loadLib();if(s==='ml')loadModel();if(s==='health')loadHealth()}
$$('.mtabs button').forEach(b=>b.onclick=()=>setTab(b.dataset.st));
$('#setbtn').onclick=()=>{$('#settings').style.display='block';setTab(localStorage.getItem('cbf_st')||'ai')};
$('#setx').onclick=()=>$('#settings').style.display='none';
$('#settings').onclick=e=>{if(e.target.id==='settings')$('#settings').style.display='none'};
$('#ai_b').onchange=()=>{const v=$('#ai_b').value;
$('#f_url').style.display=(v==='ollama'||v==='openai')?'':'none';
$('#f_key').style.display=v==='openai'?'':'none';
$('#f_gguf').style.display=v==='gguf'?'':'none';
$('#ai_u').placeholder=v==='ollama'?'http://127.0.0.1:11434':'https://api.openai.com/v1';
$('#ai_m').placeholder=v==='ollama'?'qwen2.5:1.5b-instruct':v==='openai'?'gpt-4o-mini':'(GGUF uses file path)'};
function aiCfg(){return{backend:$('#ai_b').value,model:$('#ai_m').value.trim(),
base_url:$('#ai_u').value.trim(),api_key:$('#ai_k').value,gguf_path:$('#ai_g').value.trim()}}
$('#ai_test').onclick=async()=>{beep(600,.05);const r=await fetch('/api/ai/test',{method:'POST',
headers:{'Content-Type':'application/json'},body:JSON.stringify(aiCfg())});const d=await r.json();
toast((d.ok?'✔ ':'✖ ')+(d.note||d.backend),d.ok?'ok':'bad');if(d.ok)ok()};
async function generate(){
 const counts={easy:+$('#c_easy').value||0,medium:+$('#c_medium').value||0,hard:+$('#c_hard').value||0};
 if(counts.easy+counts.medium+counts.hard===0)return toast('At least one mission is required!','bad');
 const btn=$('#gen');btn.disabled=true;btn.innerHTML='<span class="spin"></span> Generating…';
 const payload={counts,lang:$('#lang').value,page_size:$('#page').value,
  theme:$$('#theme button').find(b=>b.classList.contains('on')).dataset.v,
  seed:$('#seed').value,title:$('#title').value,owner:$('#owner').value,
  grid:+$('#grid').value||0,autotune:$('#autotune').checked,ai:aiCfg()};
 try{
  const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const d=await r.json();if(!r.ok)throw new Error(d.error||'failed');
  BID=d.id;ok();
  $('#stats').innerHTML=`<div class="stat">Pages<b>${d.pages}</b></div>
   <div class="stat">Missions<b>${d.missions.length}</b></div>
   <div class="stat">Seed<b>${d.seed}</b></div>
   <div class="stat">Time<b>${d.build_ms}ms</b></div>
   <div class="stat">Secret word<b>${d.code}</b></div>
   <div class="stat">UIC<b class="uic">${d.uic||d.id}</b></div>`;
  ['pdf','html','md','json'].forEach(f=>{const a=$('#d_'+f);a.classList.remove('off');
   a.href=`/api/book/${BID}/download/${f}`;a.download=''});
  $('#empty').style.display='none';$('#frame').style.display='';
  $('#frame').src=`/api/book/${BID}/preview`;
  $('#pinfo').textContent=`${d.pages} pages · seed ${d.seed} · UIC ${d.uic||d.id}`;
  $('#vaultId').value=d.uic||d.id||'';
  $('#vaultNote').textContent="This book's UIC is filled in above — press Preview or PDF to fetch the 🔒 Final Vault.";
  const lv=['easy','medium','hard'],ln={easy:'😌 Easy',medium:'⚔️ Medium',hard:'🔥 Hard'};
  const sorted=d.missions.map((m,i)=>({...m,i})).sort((a,b)=>lv.indexOf(a.band)-lv.indexOf(b.band));
  $('#missions').innerHTML=sorted.map(m=>`<div class="mi"><span class="no">${m.no}</span>
   <span class="bd ${m.band}">${ln[m.band]||m.band}</span>
   <span class="nm">${m.name}</span>
   <span style="color:var(--mut);font-size:10.5px">${m.n}×${m.n}·${m.links}</span>
   <span class="rate"><button data-i="${m.i}" data-r="easy" title="Make easier">😌</button>
   <button data-i="${m.i}" data-r="right" title="Just right">👍</button>
   <button data-i="${m.i}" data-r="hard" title="Make harder">🔥</button></span></div>`).join('');
  $$('.rate button').forEach(b=>b.onclick=()=>rate(+b.dataset.i,b.dataset.r));
  if(d.ai_note)toast('AI note: '+d.ai_note+' (used local template)','warn');
  toast(`✔ ${d.pages} pages generated!`,'ok');
 }catch(e){toast('✖ '+e.message,'bad')}
 btn.disabled=false;btn.innerHTML='⚡ Generate book';
}
$('#gen').onclick=generate;$('#topGen').onclick=()=>{scrollTo({top:0,behavior:'smooth'});generate()};
async function vaultGo(kind){beep(600,.05);
 const raw=$('#vaultId').value.toUpperCase().replace(/[^0-9A-F]/g,'');
 if(raw.length!==12)return toast('UIC: 12 hex characters required (e.g. A1B2-C3D4-E5F6)','bad');
 const id=raw.toLowerCase();
 try{
  if(kind==='preview'){
   const r=await fetch('/api/book/'+id+'/vault/preview');
   if(!r.ok){const e=await r.json().catch(()=>({}));return toast('✖ '+(e.error||'Book not found'),'bad')}
   const html=await r.text();
   window.open(URL.createObjectURL(new Blob([html],{type:'text/html'})),'_blank');
  }else{
   const r=await fetch('/api/book/'+id+'/vault/download/pdf');
   if(!r.ok){const e=await r.json().catch(()=>({}));return toast('✖ '+(e.error||'Book not found'),'bad')}
   const blob=await r.blob(),a=document.createElement('a');
   a.href=URL.createObjectURL(blob);a.download='vault_'+id+'.pdf';document.body.appendChild(a);a.click();a.remove();
   setTimeout(()=>URL.revokeObjectURL(a.href),4000);
  }
  ok();
 }catch(e){toast('✖ '+e.message,'bad')}
}
$('#vaultPrev').onclick=()=>vaultGo('preview');
$('#vaultPdf').onclick=()=>vaultGo('pdf');
$('#vaultId').addEventListener('keydown',e=>{if(e.key==='Enter')vaultGo('preview')});
$('#vaultId').addEventListener('input',()=>{const v=$('#vaultId').value.replace(/[^0-9a-fA-F]/g,'').toUpperCase().slice(0,12);
 $('#vaultId').value=v.replace(/(.{4})(?=.)/g,'$1-')});
async function rate(i,r){beep(700,.05);const res=await fetch('/api/rate',{method:'POST',
headers:{'Content-Type':'application/json'},body:JSON.stringify({id:BID,idx:i,rating:r})});
const d=await res.json();if(d.error)return toast(d.error,'bad');
toast(`🧠 Training #${d.trained}: ${d.before.toFixed(3)} → ${d.after.toFixed(3)}`,'ok');loadModel()}
async function loadLib(){const d=await (await fetch('/api/library')).json();
$('#lib').innerHTML=d.length?d.map(b=>`<div class="bk"><b>${b.title}</b>
 <small>${new Date(b.created*1000).toLocaleString()}<br>😌${b.counts.easy} ⚔️${b.counts.medium} 🔥${b.counts.hard} · ${b.theme} · ${b.lang}<br><span style="font-family:Consolas,monospace;color:var(--amber)">UIC ${b.uic||b.id}</span></small>
 <div class="acts" style="flex-wrap:wrap"><a href="/api/book/${b.id}/preview" target="_blank">👁 Open</a>
 <a href="/api/book/${b.id}/download/pdf">📕</a><a href="/api/book/${b.id}/download/html">🌐</a>
 <a href="/api/book/${b.id}/vault/preview" target="_blank" title="🔒 Final Vault">🔒</a>
 <button data-del="${b.id}">🗑</button></div></div>`).join(''):'<p class="note">No books yet.</p>';
$$('[data-del]').forEach(b=>b.onclick=async()=>{await fetch('/api/book/'+b.dataset.del,{method:'DELETE'});loadLib();toast('Deleted','warn')})}
async function loadModel(){const d=await (await fetch('/api/model')).json();
const mx=Math.max(...d.state.w.map(Math.abs),1);
$('#bars').innerHTML=d.features.map((f,i)=>`<div class="bar"><span class="lb">${f}</span>
 <span class="tr"><span class="fl"></span></span><span class="vl">${d.state.w[i].toFixed(3)}</span></div>`).join('');
$$('#bars .fl').forEach((e,i)=>e.style.width=Math.abs(d.state.w[i])/mx*100+'%');
$('#mlstats').innerHTML=`<div class="stat">Trainings<b>${d.state.n}</b></div>
 <div class="stat">Loss<b>${d.state.loss.toFixed(4)}</b></div>
 <div class="stat">Bias<b>${d.state.b.toFixed(3)}</b></div>
 <div class="stat">Ratings<b>${d.ratings}</b></div>`}
$('#mlreset').onclick=async()=>{await fetch('/api/model/reset',{method:'POST'});loadModel();toast('Model reset','warn')};
async function loadHealth(){const d=await (await fetch('/api/health')).json();
$('#ver').textContent=d.version;
const rows=[['PDF engine: '+d.pdf_engine,d.pdf_engine!=='none'],['Playwright (Chromium PDF · Tamil)',d.playwright],
['WeasyPrint (fallback PDF)',d.weasyprint],['ReportLab (fast PDF)',d.reportlab],['llama-cpp-python (GGUF)',d.llama_cpp],
['Waitress (production)',d.waitress],['CPU threads',true]];
$('#health').innerHTML=rows.map(r=>`<div class="hl"><span class="dot ${r[1]?'ok':'no'}"></span>${r[0]}
 <small>${r[0].startsWith('CPU')?d.cpu_threads:(r[1]?'ready':'missing')}</small></div>`).join('');
$('#pdfnote').textContent=d.pdf_engine==='playwright'
?'✔ Playwright (headless Chromium) is available — Tamil PDF prints fully.'
:d.pdf_engine==='weasyprint'?'✔ WeasyPrint is available — Tamil PDF prints fully.'
:d.pdf_engine==='reportlab'?'ℹ ReportLab only — PDF comes with English labels. Use HTML for Tamil or install Playwright + Chrome.'
:'⚠ No PDF engine — pip install reportlab. HTML/MD always works.'}
const io=new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('in');io.unobserve(x.target)}}),{threshold:.08});
$$('.rv').forEach(e=>io.observe(e));
loadHealth();
</script></body></html>"""

# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7860)
    a = ap.parse_args()
    import uvicorn
    print(f"\n  CHAIN BOOK FORGE v{VERSION}")
    print(f"  ->  http://{a.host}:{a.port}")
    print(f"  PDF engine: {pdf_engine()}   CPU threads: {max(1,(os.cpu_count() or 2)-1)}\n")
    uvicorn.run(app, host=a.host, port=a.port)