"""CHAIN BOOK FORGE — web app (FastAPI).  Run:  python run.py  →  http://127.0.0.1:7860"""
from __future__ import annotations

import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

import storage
from bookgen import AI, DifficultyModel, VERSION, generate_book
from exporters import (guide_html, guide_pdf, pdf_engine, playwright_ready, to_html,
                       to_pdf, uic_display, vault_html, vault_pdf)

DB = Path(os.environ.get("CHAINBOOK_DB", "chainbook.db"))
FAVICON = Path(__file__).resolve().parent / "assets" / "chain-book-forge.ico"
app = FastAPI(title="Chain Book Forge", version=VERSION)

# Migrate legacy full-book rows to compact key-book storage once on startup.
try:
    storage.ensure_migrated(DB)
except Exception as _exc:                                       # noqa: BLE001
    print(f"  [warn] storage migration: {_exc}")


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


# --------------------------------------------------------------------------- #
#  storage glue (compact key-book SQLite via storage.py)
# --------------------------------------------------------------------------- #
def db():
    return storage.connect(DB)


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


def get_book(bid: str) -> dict:
    con = db()
    try:
        return storage.get_book(con, bid)
    finally:
        con.close()


def vault_book(uic: str) -> dict:
    """Look up the compact key book by UIC (the server keeps the vault; the book never contains it)."""
    bid = storage.norm_uic(uic)
    if not bid:
        raise KeyError(uic)
    con = db()
    try:
        return storage.get_compact(con, bid)
    finally:
        con.close()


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
        model=load_model().state(),
        storage=storage.db_stats(DB))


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
    lang = d.get("lang", "en")
    if lang not in ("en", "ta"):
        lang = "en"
    params = dict(
        counts=counts, lang=lang,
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
    con = db()
    try:
        # Only the compact key book + regeneration snapshot is stored.
        bid = storage.put_book(con, book, params, mdl.state())
    finally:
        con.close()
    return dict(id=bid, uic=uic_display(bid), pages=book["pages"],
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
    except RuntimeError as exc:
        raise HTTPException(500, str(exc))


@app.get("/api/book/{bid}/download/{fmt}")
def download(bid: str, fmt: str, request: Request):
    if fmt not in ("html", "pdf"):
        raise HTTPException(400, "bad format (only html and pdf are supported)")
    try:
        book = get_book(bid)
    except KeyError:
        raise HTTPException(404, "not found")
    except RuntimeError as exc:
        raise HTTPException(500, str(exc))
    stem = f"chainbook_{book['seed']}_{bid}"
    if fmt == "html":
        data, mime, ext = to_html(book).encode("utf-8"), "text/html", "html"
    else:
        try:
            data = to_pdf(book, request.query_params.get("engine", "auto"))
        except Exception as exc:                            # noqa: BLE001
            raise HTTPException(500, str(exc))
        mime, ext = "application/pdf", "pdf"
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
    if fmt not in ("html", "pdf"):
        raise HTTPException(400, "bad format (only html and pdf are supported)")
    try:
        book = vault_book(bid)
    except KeyError:
        raise HTTPException(404, "Book not found for this UIC")
    raw = storage.norm_uic(bid)
    stem = f"vault_{book['seed']}_{raw}"
    if fmt == "html":
        data, mime, ext = vault_html(book).encode("utf-8"), "text/html", "html"
    else:
        try:
            data = vault_pdf(book, request.query_params.get("engine", "auto"))
        except Exception as exc:                            # noqa: BLE001
            raise HTTPException(500, str(exc))
        mime, ext = "application/pdf", "pdf"
    return Response(data, media_type=mime,
                    headers={"Content-Disposition": f'attachment; filename="{stem}.{ext}"'})


@app.get("/api/library")
def library():
    con = db()
    try:
        rows = storage.list_books(con)
    finally:
        con.close()
    return [dict(item, uic=uic_display(item["id"])) for item in rows]


@app.delete("/api/book/{bid}")
def delete(bid: str):
    con = db()
    try:
        storage.delete_book(con, bid)
    finally:
        con.close()
    return {"ok": True}


@app.post("/api/rate")
async def rate(request: Request):
    d = await _body(request)
    con = db()
    try:
        try:
            book = storage.get_book(con, str(d.get("id") or ""))
            m = book["missions"][int(d["idx"])]
        except Exception:                                   # noqa: BLE001
            raise HTTPException(400, "bad request")
        target = {"easy": 0.20, "right": 0.55, "hard": 0.88}.get(d.get("rating"), 0.55)
        mdl = storage.load_model(con)
        before = mdl.predict(m)
        mdl.update(m, target)
        storage.save_model(con, mdl)
        con.execute("INSERT INTO ratings(book_id,idx,target,score,ts) VALUES(?,?,?,?,?)",
                    (d["id"], int(d["idx"]), target, before, int(time.time())))
        con.commit()
        after = mdl.predict(m)
        return dict(before=round(before, 4), after=round(after, 4),
                    trained=mdl.n, loss=round(mdl.loss, 5), weights=mdl.state())
    finally:
        con.close()


@app.get("/api/model")
def model_state():
    con = db()
    try:
        m = storage.load_model(con)
        n = con.execute("SELECT COUNT(*) n FROM ratings").fetchone()["n"]
    finally:
        con.close()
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
.dl{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-top:12px}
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
.langrow{background:var(--bg);border:1.5px solid var(--line);border-radius:11px;padding:10px 12px;margin-bottom:13px;display:flex;align-items:center;gap:12px}
.langrow label{font-size:12px;font-weight:800;color:var(--dim);white-space:nowrap}
.langrow select{flex:1;max-width:260px;margin-left:auto;background:var(--pan);border:1.5px solid var(--line);color:var(--ink);padding:8px 10px;border-radius:9px;font-weight:700}
</style></head><body>
<nav>
  <div class="brand"><div class="logo"><img src="/favicon.ico" alt="Chain Book Forge"></div><div><b>CHAIN BOOK FORGE</b><small data-i18n="brandSub">Chain Key puzzle-book generator</small></div></div>
  <button class="nbtn" id="snd">🔊 <span>Sound</span></button>
  <button class="nbtn" id="guideBtn" data-i18n="guide">📖 Guide</button>
  <button class="nbtn" id="setbtn" data-i18n="settings">⚙️ Settings</button>
  <button class="nbtn p" id="topGen" data-i18n="generate">⚡ Generate</button>
</nav>
<main>
  <div class="hero rv">
    <span class="tag" data-i18n="tag">★ CPU ONLY · NO GPU · OFFLINE READY ★</span>
    <h1 data-i18n="heroTitle">Forge your own <span>Chain Key book</span></h1>
    <p class="lead" data-i18n="lead">Choose how many easy / medium / hard missions you want — the algorithm builds every map, <b>verifies</b> it (solvability + guard sight + uniqueness) and hands it to you as PDF / HTML. AI writes only the story; the math is our own algorithm. The database stores only the compact key book.</p>
    <div class="chips">
      <span class="chip" data-i18n="chip1">🧮 <b>Constraint solver</b> + validator</span>
      <span class="chip" data-i18n="chip2">🧠 <b>SGD difficulty model</b> (pure Python)</span>
      <span class="chip" data-i18n="chip3">🤖 AI: local / Ollama / API / GGUF</span>
      <span class="chip" data-i18n="chip4">🖨 <b>PDF · HTML</b></span>
      <span class="chip" data-i18n="chip5">🎨 Light · Dark · Ink-saver</span>
    </div>
  </div>

  <div class="grid">
    <div>
      <div class="panel rv">
        <h3 data-i18n="setup">⚙️ Book setup</h3>
        <div class="field"><label data-i18n="numMissions">Number of missions</label>
          <div class="counts">
            <div class="cnt easy"><small data-i18n="easy">😌 Easy</small><div class="stepper">
              <button data-d="easy" data-s="-1">−</button><input id="c_easy" type="number" value="3" min="0" max="30"><button data-d="easy" data-s="1">+</button></div></div>
            <div class="cnt medium"><small data-i18n="medium">⚔️ Medium</small><div class="stepper">
              <button data-d="medium" data-s="-1">−</button><input id="c_medium" type="number" value="5" min="0" max="30"><button data-d="medium" data-s="1">+</button></div></div>
            <div class="cnt hard"><small data-i18n="hard">🔥 Hard</small><div class="stepper">
              <button data-d="hard" data-s="-1">−</button><input id="c_hard" type="number" value="2" min="0" max="30"><button data-d="hard" data-s="1">+</button></div></div>
          </div>
        </div>
        <div class="row2">
          <div class="field"><label data-i18n="bookLang">Book language</label><select id="lang"><option value="en" selected>English</option><option value="ta">தமிழ் (Tamil)</option></select></div>
          <div class="field"><label data-i18n="paper">Paper</label><select id="page"><option>A4</option><option>Letter</option></select></div>
        </div>
        <div class="field"><label data-i18n="theme">Theme</label>
          <div class="seg" id="theme"><button data-v="light" class="on" data-i18n="themeLight">☀️ Light</button><button data-v="dark" data-i18n="themeDark">🌙 Dark</button><button data-v="ink" data-i18n="themeInk">🖨 Ink-saver</button></div></div>
        <div class="row2">
          <div class="field"><label data-i18n="seed">Seed (blank = random)</label><input id="seed" type="number" placeholder="20261220"></div>
          <div class="field"><label data-i18n="grid">Grid size (0 = auto)</label><input id="grid" type="number" value="0" min="0" max="9"></div>
        </div>
        <label class="toggle"><input type="checkbox" id="autotune" checked><span data-i18n="autotune">🧠 ML auto-tune (match difficulty targets)</span></label>
        <div class="field" style="margin-top:2px"><label><span data-i18n="titleLbl">Title</span> <span style="color:var(--mut);font-weight:600" data-i18n="optional">(optional)</span></label><input id="title" type="text" data-i18n-ph="titlePh" placeholder="Shadow Strike — Chain Key"></div>
        <div class="field"><label><span data-i18n="ownerLbl">Commander name</span> <span style="color:var(--mut);font-weight:600" data-i18n="ownerOpt">(optional · printed on the cover)</span></label><input id="owner" type="text" data-i18n-ph="ownerPh" placeholder="SHAYARU"></div>
        <button class="go" id="gen" data-i18n="genBtn">⚡ Generate book</button>
        <div class="stats" id="stats"></div>
        <div class="dl" id="dl">
          <a class="off" id="d_pdf">📕 PDF</a><a class="off" id="d_html">🌐 HTML</a>
        </div>
        <p class="note" id="pdfnote"></p>
        <div class="vaultbox" id="vaultbox">
          <div class="vbh"><span class="vbl" data-i18n="vaultTitle">🔒 Final Vault <small>VERIFY HERE ONLY</small></span><span class="vbt" data-i18n="vaultTag">Server only</span></div>
          <p class="vbd" data-i18n="vaultDesc">The <b>Final Vault</b> — the complete key book with every mission's keys K₀…Kₙ, seals, letters and the secret-word check — is <b>not</b> in the book or its PDF / HTML. The server stores only this compact key book. Enter the book's <b>UIC</b> to fetch the Vault here.</p>
          <div class="vbf">
            <input id="vaultId" type="text" placeholder="XXXX-XXXX-XXXX" maxlength="16" autocomplete="off" spellcheck="false" aria-label="Book UIC">
            <button class="vb" id="vaultPrev" data-i18n="vaultPrev">👁 Preview</button>
            <button class="vb pdf" id="vaultPdf" data-i18n="vaultPdf">📕 PDF</button>
          </div>
          <p class="vbn" id="vaultNote" data-i18n="vaultNote">After generating a book its UIC is filled in here automatically — or type any other book's UIC.</p>
        </div>
        <div class="dl" style="grid-template-columns:1fr">
          <a id="g_html" href="/api/guide/download/html" data-i18n="guideBtn2">📖 Guide HTML</a>
        </div>
        <p class="note" data-i18n="guideNote">Guide = rules + 10 Grade 9 formulas (2 pages). It is not included in mission books — returning players do not need it.</p>
      </div>
    </div>

    <div>
      <div class="preview rv">
        <div class="pbar"><b data-i18n="preview">📖 Preview</b><span class="sp" id="pinfo" data-i18n="noBook">No book yet</span></div>
        <div class="empty" id="empty"><div><div class="big">📖</div>
          <p data-i18n="empty">Choose your settings on the left,<br>then press <b>“Generate book”</b></p></div></div>
        <iframe id="frame" style="display:none" title="preview"></iframe>
      </div>
      <div class="panel rv" style="margin-top:16px">
        <h3 data-i18n="missionsH">🎯 Missions + difficulty score (easy → medium → hard)</h3>
        <div class="missions" id="missions"><p class="note" data-i18n="missionsEmpty">Appears here after you generate a book.</p></div>
      </div>
    </div>
  </div>

  <div id="settings" class="modal"><div class="modalbox">
    <div class="mhead"><b data-i18n="settingsTitle">⚙️ Settings</b><button id="setx">✕</button></div>
    <div class="langrow"><label data-i18n="uiLang">App language</label><select id="uiLang"><option value="en">English</option><option value="ta">தமிழ் (Tamil)</option></select></div>
    <div class="mtabs">
      <button data-st="ai" data-i18n="tabAi">🤖 AI (story only)</button>
      <button data-st="lib" data-i18n="tabLib">📚 Library</button>
      <button data-st="ml" data-i18n="tabMl">🧠 ML model</button>
      <button data-st="health" data-i18n="tabHealth">🩺 System health</button>
    </div>
    <div id="st_ai">
      <div class="field"><label data-i18n="backend">Backend</label><select id="ai_b">
        <option value="local" data-i18n="aiLocal">🏠 Local templates (offline)</option>
        <option value="ollama" data-i18n="aiOllama">🦙 Ollama (local GGUF)</option>
        <option value="openai" data-i18n="aiOpenai">🔑 OpenAI-compatible API</option>
        <option value="gguf" data-i18n="aiGguf">📦 llama-cpp-python (GGUF file)</option></select></div>
      <div class="field"><label data-i18n="modelName">Model name</label><input id="ai_m" type="text" placeholder="qwen2.5:1.5b-instruct"></div>
      <div class="field" id="f_url" style="display:none"><label data-i18n="baseUrl">Base URL</label><input id="ai_u" type="text" placeholder="http://127.0.0.1:11434"></div>
      <div class="field" id="f_key" style="display:none"><label data-i18n="apiKey">API key (never saved)</label><input id="ai_k" type="password" placeholder="sk-..."></div>
      <div class="field" id="f_gguf" style="display:none"><label data-i18n="ggufPath">GGUF file path</label><input id="ai_g" type="text" placeholder="/home/user/models/qwen2.5-1.5b-q4_k_m.gguf"></div>
      <button class="nbtn" id="ai_test" style="width:100%" data-i18n="testConn">🔌 Test connection</button>
      <p class="note" data-i18n="aiNote">⚠️ AI writes only the story lines. Maps / math / answers — all from our own algorithm. If the AI fails, a local template is used automatically.</p>
    </div>
    <div id="st_lib" style="display:none"><div class="lib" id="lib"></div></div>
    <div id="st_ml" style="display:none"><div class="ml">
      <div class="panel"><h3 data-i18n="weights">Weights</h3><div class="bars" id="bars"></div>
        <div class="stats" id="mlstats"></div>
        <button class="nbtn" id="mlreset" style="margin-top:12px" data-i18n="resetModel">↺ Reset model</button></div>
      <div class="panel"><h3 data-i18n="howWork">How does it work?</h3>
        <p class="note" style="font-size:12.5px;color:var(--dim)" data-i18n="howWorkText">It is a <b>logistic regression</b> — pure Python, no libraries, no GPU.<br><br><b>Features:</b> chain length, grid size, * / % ratio, decoy density, guards, sight squares, step-limit tightness, obstacles, key size.<br><br><b>Training:</b> when you rate a mission “easy / right / hard”, the weights are updated with SGD:<br><code>w ← w − η · 2(s−t) · s(1−s) · x</code><br><br>Next time you generate a book, auto-tune uses this model to pick a difficulty that matches your taste. Weights are stored in SQLite.</p></div>
    </div></div>
    <div id="st_health" style="display:none"><div class="panel"><h3 data-i18n="system">System</h3><div class="health" id="health"></div>
      <p class="note" data-i18n="healthNote">PDF: with Playwright (headless Chromium), Tamil prints fully; otherwise ReportLab prints with English labels. HTML always renders Tamil correctly.</p></div></div>
  </div></div>
</main>
<footer><span data-i18n="footerA">CHAIN BOOK FORGE v</span><span id="ver"></span><span data-i18n="footerB"> · made for </span><b>SHAYARU</b><span data-i18n="footerC"> · CPU only · your data stays on your machine</span></footer>
<div id="toasts"></div>
<script>
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const I18N={
en:{
 docTitle:"Chain Book Forge — Chain Key puzzle-book generator",
 brandSub:"Chain Key puzzle-book generator", sound:"🔊 Sound", muted:"🔇 Muted",
 guide:"📖 Guide", settings:"⚙️ Settings", generate:"⚡ Generate",
 tag:"★ CPU ONLY · NO GPU · OFFLINE READY ★",
 heroTitle:"Forge your own <span>Chain Key book</span>",
 lead:"Choose how many easy / medium / hard missions you want — the algorithm builds every map, <b>verifies</b> it (solvability + guard sight + uniqueness) and hands it to you as PDF / HTML. AI writes only the story; the math is our own algorithm. The database stores only the compact key book.",
 chip1:"🧮 <b>Constraint solver</b> + validator", chip2:"🧠 <b>SGD difficulty model</b> (pure Python)",
 chip3:"🤖 AI: local / Ollama / API / GGUF", chip4:"🖨 <b>PDF · HTML</b>", chip5:"🎨 Light · Dark · Ink-saver",
 setup:"⚙️ Book setup", numMissions:"Number of missions",
 easy:"😌 Easy", medium:"⚔️ Medium", hard:"🔥 Hard",
 bookLang:"Book language", paper:"Paper", theme:"Theme",
 themeLight:"☀️ Light", themeDark:"🌙 Dark", themeInk:"🖨 Ink-saver",
 seed:"Seed (blank = random)", grid:"Grid size (0 = auto)",
 autotune:"🧠 ML auto-tune (match difficulty targets)",
 titleLbl:"Title", optional:"(optional)", titlePh:"Shadow Strike — Chain Key",
 ownerLbl:"Commander name", ownerOpt:"(optional · printed on the cover)", ownerPh:"SHAYARU",
 genBtn:"⚡ Generate book", vaultTitle:"🔒 Final Vault <small>VERIFY HERE ONLY</small>",
 vaultTag:"Server only",
 vaultDesc:"The <b>Final Vault</b> — the complete key book with every mission's keys K₀…Kₙ, seals, letters and the secret-word check — is <b>not</b> in the book or its PDF / HTML. The server stores only this compact key book. Enter the book's <b>UIC</b> to fetch the Vault here.",
 vaultPrev:"👁 Preview", vaultPdf:"📕 PDF",
 vaultNote:"After generating a book its UIC is filled in here automatically — or type any other book's UIC.",
 vaultNoteSet:"This book's UIC is filled in above — press Preview or PDF to fetch the 🔒 Final Vault.",
 guideBtn2:"📖 Guide HTML",
 guideNote:"Guide = rules + 10 Grade 9 formulas (2 pages). It is not included in mission books — returning players do not need it.",
 preview:"📖 Preview", noBook:"No book yet",
 empty:"Choose your settings on the left,<br>then press <b>“Generate book”</b>",
 missionsH:"🎯 Missions + difficulty score (easy → medium → hard)",
 missionsEmpty:"Appears here after you generate a book.",
 settingsTitle:"⚙️ Settings", uiLang:"App language",
 tabAi:"🤖 AI (story only)", tabLib:"📚 Library", tabMl:"🧠 ML model", tabHealth:"🩺 System health",
 backend:"Backend", aiLocal:"🏠 Local templates (offline)", aiOllama:"🦙 Ollama (local GGUF)",
 aiOpenai:"🔑 OpenAI-compatible API", aiGguf:"📦 llama-cpp-python (GGUF file)",
 modelName:"Model name", baseUrl:"Base URL", apiKey:"API key (never saved)", ggufPath:"GGUF file path",
 testConn:"🔌 Test connection",
 aiNote:"⚠️ AI writes only the story lines. Maps / math / answers — all from our own algorithm. If the AI fails, a local template is used automatically.",
 weights:"Weights", resetModel:"↺ Reset model", howWork:"How does it work?",
 howWorkText:"It is a <b>logistic regression</b> — pure Python, no libraries, no GPU.<br><br><b>Features:</b> chain length, grid size, * / % ratio, decoy density, guards, sight squares, step-limit tightness, obstacles, key size.<br><br><b>Training:</b> when you rate a mission “easy / right / hard”, the weights are updated with SGD:<br><code>w ← w − η · 2(s−t) · s(1−s) · x</code><br><br>Next time you generate a book, auto-tune uses this model to pick a difficulty that matches your taste. Weights are stored in SQLite.",
 system:"System",
 healthNote:"PDF: with Playwright (headless Chromium), Tamil prints fully; otherwise ReportLab prints with English labels. HTML always renders Tamil correctly.",
 footerA:"CHAIN BOOK FORGE v", footerB:" · made for ", footerC:" · CPU only · your data stays on your machine",
 pages:"Pages", missions:"Missions", seed:"Seed", time:"Time", uic:"UIC",
 pagesLc:"pages", seedLc:"seed",
 needMission:"At least one mission is required!", genWorking:"Generating…",
 genDone:"✔ {n} pages generated!", aiNoteToast:"AI note: {m} (used local template)",
 rateEasy:"Make easier", rateRight:"Just right", rateHard:"Make harder",
 rateToast:"🧠 Training #{n}: {b} → {a}",
 vaultUicBad:"UIC: 12 hex characters required (e.g. A1B2-C3D4-E5F6)",
 vaultNotFound:"Book not found",
 libEmpty:"No books yet.", deleted:"Deleted", libOpen:"Open", libVault:"Final Vault",
 trainings:"Trainings", loss:"Loss", bias:"Bias", ratings:"Ratings", modelReset:"Model reset",
 ready:"ready", missing:"missing",
 pdfPlaywright:"✔ Playwright (headless Chromium) is available — Tamil PDF prints fully.",
 pdfWeasyprint:"✔ WeasyPrint is available — Tamil PDF prints fully.",
 pdfReportlab:"ℹ ReportLab only — PDF comes with English labels. Use HTML for Tamil or install Playwright + Chrome.",
 pdfNone:"⚠ No PDF engine — pip install reportlab. HTML always works.",
 hPdfEngine:"PDF engine", hPlaywright:"Playwright (Chromium PDF · Tamil)", hWeasyprint:"WeasyPrint (fallback PDF)",
 hReportlab:"ReportLab (fast PDF)", hLlama:"llama-cpp-python (GGUF)", hWaitress:"Waitress (production)",
 hCpu:"CPU threads", hStorage:"Key-book storage only",
 f_chain:"chain", f_grid:"grid", f_muldiv:"mul/div", f_decoys:"decoys", f_guards:"guards",
 f_sight:"sight", f_tight:"tight", f_blocks:"blocks", f_magnitude:"magnitude"
},
ta:{
 docTitle:"Chain Book Forge — சங்கிலிச் சாவி புதிர் புத்தக உருவாக்கி",
 brandSub:"சங்கிலிச் சாவி புதிர் புத்தக உருவாக்கி", sound:"🔊 ஒலி", muted:"🔇 ஒலி அணைப்பு",
 guide:"📖 வழிகாட்டி", settings:"⚙️ அமைப்புகள்", generate:"⚡ உருவாக்கு",
 tag:"★ CPU மட்டும் · GPU தேவையில்லை · ஆஃப்லைன் தயார் ★",
 heroTitle:"உங்கள் சொந்த <span>சங்கிலிச் சாவி புத்தகத்தை</span> உருவாக்குங்கள்",
 lead:"எத்தனை எளிது / நடுத்தரம் / கடினம் பணிகள் வேண்டும் என்று தேர்வு செய்யுங்கள் — அல்காரிதம் ஒவ்வொரு வரைபடத்தையும் உருவாக்கி, <b>சரிபார்த்து</b> (தீர்க்கக்கூடியது + காவலர் பார்வை + தனித்துவம்), PDF / HTML ஆக உங்களிடம் தருகிறது. AI கதை வரிகளை மட்டுமே எழுதுகிறது; கணிதம் நமது சொந்த அல்காரிதம். தரவுத்தளம் சுருக்கச் சாவிப் புத்தகத்தை மட்டுமே சேமிக்கிறது.",
 chip1:"🧮 <b>கட்டுப்பாட்டுத் தீர்வி</b> + சரிபார்ப்பு", chip2:"🧠 <b>SGD கடினத்தன்மை மாதிரி</b> (தூய Python)",
 chip3:"🤖 AI: உள்ளூர் / Ollama / API / GGUF", chip4:"🖨 <b>PDF · HTML</b>", chip5:"🎨 வெளிர் · இருள் · மை சேமிப்பு",
 setup:"⚙️ புத்தக அமைப்பு", numMissions:"பணிகளின் எண்ணிக்கை",
 easy:"😌 எளிது", medium:"⚔️ நடுத்தரம்", hard:"🔥 கடினம்",
 bookLang:"புத்தக மொழி", paper:"காகிதம்", theme:"தீம்",
 themeLight:"☀️ வெளிர்", themeDark:"🌙 இருள்", themeInk:"🖨 மை சேமிப்பு",
 seed:"விதை (காலியாக = சீரற்றது)", grid:"கட்ட அளவு (0 = தானியங்கி)",
 autotune:"🧠 ML தானியங்கி சரிசெய்தல் (கடினத்தன்மை இலக்கங்களைப் பொருத்து)",
 titleLbl:"தலைப்பு", optional:"(விருப்பம்)", titlePh:"நிழல் வீரன் — தொடர்ச் சாவி",
 ownerLbl:"தளபதி பெயர்", ownerOpt:"(விருப்பம் · அட்டையில் அச்சிடப்படும்)", ownerPh:"SHAYARU",
 genBtn:"⚡ புத்தகம் உருவாக்கு", vaultTitle:"🔒 இறுதிப் பெட்டகம் <small>VERIFY HERE ONLY</small>",
 vaultTag:"சேவையகத்தில் மட்டும்",
 vaultDesc:"முழுச் சாவிப் புத்தகமான <b>இறுதிப் பெட்டகத்தில்</b> ஒவ்வொரு பணியின் சாவிகள் K₀…Kₙ, முத்திரைகள், எழுத்துகள் மற்றும் ரகசியச் சொல் சரிபார்ப்பு உள்ளன — இது புத்தகத்திலோ அதன் PDF / HTML-லோ <b>இல்லை</b>. சேவையகம் இந்தச் சுருக்கச் சாவிப் புத்தகத்தை மட்டுமே சேமிக்கிறது. பெட்டகத்தை இங்கே பெற புத்தகத்தின் <b>UIC</b>-ஐ உள்ளிடுக.",
 vaultPrev:"👁 முன்னோட்டம்", vaultPdf:"📕 PDF",
 vaultNote:"புத்தகம் உருவாக்கியதும் அதன் UIC தானாக இங்கே நிரப்பப்படும் — அல்லது வேறு புத்தகத்தின் UIC-ஐ உள்ளிடுக.",
 vaultNoteSet:"இந்தப் புத்தகத்தின் UIC மேலே நிரப்பப்பட்டுள்ளது — 🔒 இறுதிப் பெட்டகத்தைப் பெற Preview அல்லது PDF-ஐ அழுத்துக.",
 guideBtn2:"📖 வழிகாட்டி HTML",
 guideNote:"வழிகாட்டி = விதிகள் + 10 தரம் 9 சூத்திரங்கள் (2 பக்கங்கள்). இது பணிப் புத்தகங்களில் சேர்க்கப்படவில்லை — தொடர்ந்து விளையாடுபவர்களுக்குத் தேவையில்லை.",
 preview:"📖 முன்னோட்டம்", noBook:"இன்னும் புத்தகம் இல்லை",
 empty:"இடதுபுறம் அமைப்புகளைத் தேர்வு செய்து,<br>பின்னர் <b>“புத்தகம் உருவாக்கு”</b>-ஐ அழுத்துங்கள்",
 missionsH:"🎯 பணிகள் + கடினத்தன்மை மதிப்பெண் (எளிது → நடுத்தரம் → கடினம்)",
 missionsEmpty:"புத்தகம் உருவாக்கிய பிறகு இங்கே தோன்றும்.",
 settingsTitle:"⚙️ அமைப்புகள்", uiLang:"பயன்பாட்டு மொழி",
 tabAi:"🤖 AI (கதை மட்டும்)", tabLib:"📚 நூலகம்", tabMl:"🧠 ML மாதிரி", tabHealth:"🩺 அமைப்பு ஆரோக்கியம்",
 backend:"பின்தளம்", aiLocal:"🏠 உள்ளூர் வார்ப்புருக்கள் (ஆஃப்லைன்)", aiOllama:"🦙 ஒல்லாமா (உள்ளூர் GGUF)",
 aiOpenai:"🔑 OpenAI-இணக்க API", aiGguf:"📦 llama-cpp-python (GGUF கோப்பு)",
 modelName:"மாதிரி பெயர்", baseUrl:"அடிப்படை URL", apiKey:"API விசை (ஒருபோதும் சேமிக்கப்படாது)", ggufPath:"GGUF கோப்பு பாதை",
 testConn:"🔌 இணைப்பைச் சோதி",
 aiNote:"⚠️ AI கதை வரிகளை மட்டுமே எழுதுகிறது. வரைபடங்கள் / கணிதம் / விடைகள் — அனைத்தும் நமது சொந்த அல்காரிதம். AI தோல்வியடைந்தால் உள்ளூர் வார்ப்புரு தானாகப் பயன்படும்.",
 weights:"எடைகள்", resetModel:"↺ மாதிரியை மீட்டமை", howWork:"இது எப்படி வேலை செய்கிறது?",
 howWorkText:"இது ஒரு <b>லாஜிஸ்டிக் பின்னடைவு</b> — தூய Python, நூலகங்கள் இல்லை, GPU இல்லை.<br><br><b>அம்சங்கள்:</b> சங்கிலி நீளம், கட்ட அளவு, * / % விகிதம், திசைதிருப்பிகள் அடர்த்தி, காவலர்கள், பார்வைக் கட்டங்கள், படி வரம்பு இறுக்கம், தடைகள், சாவி அளவு.<br><br><b>பயிற்சி:</b> ஒரு பணியை “எளிது / சரி / கடினம்” என மதிப்பிடும்போது எடைகள் SGD மூலம் புதுப்பிக்கப்படும்:<br><code>w ← w − η · 2(s−t) · s(1−s) · x</code><br><br>அடுத்த முறை புத்தகம் உருவாக்கும்போது, உங்கள் விருப்பத்திற்கேற்ற கடினத்தன்மையைத் தேர்வு செய்ய auto-tune இந்த மாதிரியைப் பயன்படுத்தும். எடைகள் SQLite-இல் சேமிக்கப்படும்.",
 system:"அமைப்பு",
 healthNote:"PDF: Playwright (headless Chromium) இருந்தால் தமிழ் முழுமையாக அச்சிடப்படும்; இல்லையேல் ReportLab ஆங்கில லேபிள்களுடன் அச்சிடும். HTML எப்போதும் தமிழைச் சரியாகக் காட்டும்.",
 footerA:"CHAIN BOOK FORGE v", footerB:" · உருவாக்கப்பட்டது ", footerC:" · CPU மட்டும் · உங்கள் தரவு உங்கள் கணினியிலேயே",
 pages:"பக்கங்கள்", missions:"பணிகள்", seed:"விதை", time:"நேரம்", uic:"UIC",
 pagesLc:"பக்கங்கள்", seedLc:"விதை",
 needMission:"குறைந்தது ஒரு பணி தேவை!", genWorking:"உருவாக்குகிறது…",
 genDone:"✔ {n} பக்கங்கள் உருவாக்கப்பட்டன!", aiNoteToast:"AI குறிப்பு: {m} (உள்ளூர் வார்ப்புரு பயன்படுத்தப்பட்டது)",
 rateEasy:"எளிதாக்கு", rateRight:"சரியானது", rateHard:"கடினமாக்கு",
 rateToast:"🧠 பயிற்சி #{n}: {b} → {a}",
 vaultUicBad:"UIC: 12 ஹெக்ஸ் எழுத்துகள் தேவை (எ.கா. A1B2-C3D4-E5F6)",
 vaultNotFound:"புத்தகம் கிடைக்கவில்லை",
 libEmpty:"இன்னும் புத்தகங்கள் இல்லை.", deleted:"நீக்கப்பட்டது", libOpen:"திற", libVault:"இறுதிப் பெட்டகம்",
 trainings:"பயிற்சிகள்", loss:"இழப்பு", bias:"சார்பு", ratings:"மதிப்பீடுகள்", modelReset:"மாதிரி மீட்டமைக்கப்பட்டது",
 ready:"தயார்", missing:"இல்லை",
 pdfPlaywright:"✔ Playwright (headless Chromium) உள்ளது — தமிழ் PDF முழுமையாக அச்சிடப்படும்.",
 pdfWeasyprint:"✔ WeasyPrint உள்ளது — தமிழ் PDF முழுமையாக அச்சிடப்படும்.",
 pdfReportlab:"ℹ ReportLab மட்டும் — PDF ஆங்கில லேபிள்களுடன் வரும். தமிழுக்கு HTML பயன்படுத்துக அல்லது Playwright + Chrome நிறுவுக.",
 pdfNone:"⚠ PDF இயந்திரம் இல்லை — pip install reportlab. HTML எப்போதும் வேலை செய்யும்.",
 hPdfEngine:"PDF இயந்திரம்", hPlaywright:"Playwright (Chromium PDF · தமிழ்)", hWeasyprint:"WeasyPrint (மாற்று PDF)",
 hReportlab:"ReportLab (விரைவு PDF)", hLlama:"llama-cpp-python (GGUF)", hWaitress:"Waitress (தயாரிப்பு)",
 hCpu:"CPU இழைகள்", hStorage:"சாவிப் புத்தகச் சேமிப்பு மட்டும்",
 f_chain:"சங்கிலி", f_grid:"கட்டம்", f_muldiv:"பெருக்/வகு", f_decoys:"திசைதிருப்பி", f_guards:"காவலர்",
 f_sight:"பார்வை", f_tight:"இறுக்கம்", f_blocks:"தடை", f_magnitude:"அளவு"
}
};
let LANG=localStorage.getItem('cbf_ui_lang')==='ta'?'ta':'en';
const T=k=>{const v=(I18N[LANG]&&I18N[LANG][k]!==undefined)?I18N[LANG][k]:I18N.en[k];return v!==undefined?v:k};
let BID=null,LAST=null,LASTLIB=null,LASTM=null,LASTH=null,mute=localStorage.getItem('cbf_mute')==='1',AC=null;
function curTheme(){return document.querySelector('#theme button.on')?.dataset.v||'light'}
function beep(f,d,t){if(mute)return;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();
const o=AC.createOscillator(),g=AC.createGain();o.type=t||'square';o.frequency.value=f;
g.gain.setValueAtTime(.09,AC.currentTime);g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+d);
o.connect(g);g.connect(AC.destination);o.start();o.stop(AC.currentTime+d)}catch(e){}}
function ok(){beep(660,.09);setTimeout(()=>beep(880,.12),90)}
function toast(m,t){const e=document.createElement('div');e.className='toast '+(t||'');e.textContent=m;
$('#toasts').appendChild(e);setTimeout(()=>{e.style.opacity=0;setTimeout(()=>e.remove(),300)},3200)}
function updateSound(){$('#snd').innerHTML=mute?T('muted'):T('sound')}
function applyLang(){
 document.documentElement.lang=LANG;document.title=T('docTitle');
 $$('[data-i18n]').forEach(el=>{el.innerHTML=T(el.dataset.i18n)});
 $$('[data-i18n-ph]').forEach(el=>{el.placeholder=T(el.dataset.i18nPh)});
 const ul=$('#uiLang');if(ul)ul.value=LANG;
 updateSound();
 $('#g_html').href='/api/guide/download/html?lang='+$('#lang').value+'&theme='+curTheme();
 if(LAST)renderResult(LAST);
 if(LASTLIB)renderLib(LASTLIB);
 if(LASTM)renderModel(LASTM);
 if(LASTH)renderHealth(LASTH);
}
$('#uiLang').onchange=()=>{LANG=$('#uiLang').value==='ta'?'ta':'en';localStorage.setItem('cbf_ui_lang',LANG);applyLang();beep(560,.04)};
$('#snd').onclick=()=>{mute=!mute;localStorage.setItem('cbf_mute',mute?'1':'0');updateSound();if(!mute)beep(700,.07)};
$$('.cnt button').forEach(b=>b.onclick=()=>{const i=$('#c_'+b.dataset.d);
i.value=Math.max(0,Math.min(30,(+i.value||0)+ +b.dataset.s));beep(520,.04)});
$$('#theme button').forEach(b=>b.onclick=()=>{$$('#theme button').forEach(x=>x.classList.remove('on'));
b.classList.add('on');beep(600,.04)});
$('#guideBtn').onclick=()=>{window.open('/api/guide/preview?lang='+$('#lang').value+'&theme='+curTheme(),'_blank')};
$('#g_html').onclick=function(){this.href='/api/guide/download/html?lang='+$('#lang').value+'&theme='+curTheme()};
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
function renderResult(d){
 $('#stats').innerHTML=`<div class="stat">${T('pages')}<b>${d.pages}</b></div>
  <div class="stat">${T('missions')}<b>${d.missions.length}</b></div>
  <div class="stat">${T('seed')}<b>${d.seed}</b></div>
  <div class="stat">${T('time')}<b>${d.build_ms}ms</b></div>
  <div class="stat">${T('uic')}<b class="uic">${d.uic||d.id}</b></div>`;
 $('#pinfo').textContent=`${d.pages} ${T('pagesLc')} · ${T('seedLc')} ${d.seed} · UIC ${d.uic||d.id}`;
 $('#vaultNote').textContent=T('vaultNoteSet');
 const lv=['easy','medium','hard'],ln={easy:T('easy'),medium:T('medium'),hard:T('hard')};
 const sorted=d.missions.map((m,i)=>({...m,i})).sort((a,b)=>lv.indexOf(a.band)-lv.indexOf(b.band));
 $('#missions').innerHTML=sorted.map(m=>`<div class="mi"><span class="no">${m.no}</span>
  <span class="bd ${m.band}">${ln[m.band]||m.band}</span>
  <span class="nm">${m.name}</span>
  <span style="color:var(--mut);font-size:10.5px">${m.n}×${m.n}·${m.links}</span>
  <span class="rate"><button data-i="${m.i}" data-r="easy" title="${T('rateEasy')}">😌</button>
  <button data-i="${m.i}" data-r="right" title="${T('rateRight')}">👍</button>
  <button data-i="${m.i}" data-r="hard" title="${T('rateHard')}">🔥</button></span></div>`).join('');
 $$('.rate button').forEach(b=>b.onclick=()=>rate(+b.dataset.i,b.dataset.r));
}
async function generate(){
 const counts={easy:+$('#c_easy').value||0,medium:+$('#c_medium').value||0,hard:+$('#c_hard').value||0};
 if(counts.easy+counts.medium+counts.hard===0)return toast(T('needMission'),'bad');
 const btn=$('#gen');btn.disabled=true;btn.innerHTML='<span class="spin"></span> '+T('genWorking');
 const payload={counts,lang:$('#lang').value,page_size:$('#page').value,
  theme:curTheme(),seed:$('#seed').value,title:$('#title').value,owner:$('#owner').value,
  grid:+$('#grid').value||0,autotune:$('#autotune').checked,ai:aiCfg()};
 try{
  const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const d=await r.json();if(!r.ok)throw new Error(d.error||'failed');
  BID=d.id;LAST=d;ok();
  renderResult(d);
  ['pdf','html'].forEach(f=>{const a=$('#d_'+f);a.classList.remove('off');
   a.href=`/api/book/${BID}/download/${f}`;a.download=''});
  $('#empty').style.display='none';$('#frame').style.display='';
  $('#frame').src=`/api/book/${BID}/preview`;
  $('#vaultId').value=d.uic||d.id||'';
  if(d.ai_note)toast(T('aiNoteToast').replace('{m}',d.ai_note),'warn');
  toast(T('genDone').replace('{n}',d.pages),'ok');
 }catch(e){toast('✖ '+e.message,'bad')}
 btn.disabled=false;btn.innerHTML=T('genBtn');
}
$('#gen').onclick=generate;$('#topGen').onclick=()=>{scrollTo({top:0,behavior:'smooth'});generate()};
async function vaultGo(kind){beep(600,.05);
 const raw=$('#vaultId').value.toUpperCase().replace(/[^0-9A-F]/g,'');
 if(raw.length!==12)return toast(T('vaultUicBad'),'bad');
 const id=raw.toLowerCase();
 try{
  if(kind==='preview'){
   const r=await fetch('/api/book/'+id+'/vault/preview');
   if(!r.ok){const e=await r.json().catch(()=>({}));return toast('✖ '+(e.error||T('vaultNotFound')),'bad')}
   const html=await r.text();
   window.open(URL.createObjectURL(new Blob([html],{type:'text/html'})),'_blank');
  }else{
   const r=await fetch('/api/book/'+id+'/vault/download/pdf');
   if(!r.ok){const e=await r.json().catch(()=>({}));return toast('✖ '+(e.error||T('vaultNotFound')),'bad')}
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
toast(T('rateToast').replace('{n}',d.trained).replace('{b}',d.before.toFixed(3)).replace('{a}',d.after.toFixed(3)),'ok');loadModel()}
function renderLib(d){
 $('#lib').innerHTML=d.length?d.map(b=>`<div class="bk"><b>${b.title}</b>
  <small>${new Date(b.created*1000).toLocaleString()}<br>😌${b.counts.easy} ⚔️${b.counts.medium} 🔥${b.counts.hard} · ${b.theme} · ${b.lang}<br><span style="font-family:Consolas,monospace;color:var(--amber)">UIC ${b.uic||b.id}</span></small>
  <div class="acts" style="flex-wrap:wrap"><a href="/api/book/${b.id}/preview" target="_blank">👁 ${T('libOpen')}</a>
  <a href="/api/book/${b.id}/download/pdf">📕</a><a href="/api/book/${b.id}/download/html">🌐</a>
  <a href="/api/book/${b.id}/vault/preview" target="_blank" title="🔒 ${T('libVault')}">🔒</a>
  <button data-del="${b.id}">🗑</button></div></div>`).join(''):`<p class="note">${T('libEmpty')}</p>`;
 $$('[data-del]').forEach(b=>b.onclick=async()=>{await fetch('/api/book/'+b.dataset.del,{method:'DELETE'});loadLib();toast(T('deleted'),'warn')});
}
async function loadLib(){const d=await (await fetch('/api/library')).json();LASTLIB=d;renderLib(d)}
function renderModel(d){
 const mx=Math.max(...d.state.w.map(Math.abs),1);
 const fl=f=>(I18N[LANG]&&I18N[LANG]['f_'+f])||I18N.en['f_'+f]||f;
 $('#bars').innerHTML=d.features.map((f,i)=>`<div class="bar"><span class="lb">${fl(f)}</span>
  <span class="tr"><span class="fl"></span></span><span class="vl">${d.state.w[i].toFixed(3)}</span></div>`).join('');
 $$('#bars .fl').forEach((e,i)=>e.style.width=Math.abs(d.state.w[i])/mx*100+'%');
 $('#mlstats').innerHTML=`<div class="stat">${T('trainings')}<b>${d.state.n}</b></div>
  <div class="stat">${T('loss')}<b>${d.state.loss.toFixed(4)}</b></div>
  <div class="stat">${T('bias')}<b>${d.state.b.toFixed(3)}</b></div>
  <div class="stat">${T('ratings')}<b>${d.ratings}</b></div>`;
}
async function loadModel(){const d=await (await fetch('/api/model')).json();LASTM=d;renderModel(d)}
$('#mlreset').onclick=async()=>{await fetch('/api/model/reset',{method:'POST'});loadModel();toast(T('modelReset'),'warn')};
function renderHealth(d){
 $('#ver').textContent=d.version;
 const st=d.storage?`${d.storage.books} · ${(d.storage.size_bytes/1024).toFixed(1)} KB`:'';
 const rows=[
  {l:T('hPdfEngine')+': '+d.pdf_engine,ok:d.pdf_engine!=='none',v:d.pdf_engine==='none'?T('missing'):T('ready')},
  {l:T('hPlaywright'),ok:d.playwright,v:d.playwright?T('ready'):T('missing')},
  {l:T('hWeasyprint'),ok:d.weasyprint,v:d.weasyprint?T('ready'):T('missing')},
  {l:T('hReportlab'),ok:d.reportlab,v:d.reportlab?T('ready'):T('missing')},
  {l:T('hLlama'),ok:d.llama_cpp,v:d.llama_cpp?T('ready'):T('missing')},
  {l:T('hWaitress'),ok:d.waitress,v:d.waitress?T('ready'):T('missing')},
  {l:T('hCpu'),ok:true,v:String(d.cpu_threads)},
  {l:T('hStorage'),ok:true,v:st}];
 $('#health').innerHTML=rows.map(r=>`<div class="hl"><span class="dot ${r.ok?'ok':'no'}"></span>${r.l}
  <small>${r.v}</small></div>`).join('');
 $('#pdfnote').textContent=d.pdf_engine==='playwright'?T('pdfPlaywright')
  :d.pdf_engine==='weasyprint'?T('pdfWeasyprint')
  :d.pdf_engine==='reportlab'?T('pdfReportlab'):T('pdfNone');
}
async function loadHealth(){const d=await (await fetch('/api/health')).json();LASTH=d;renderHealth(d)}
const io=new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('in');io.unobserve(x.target)}}),{threshold:.08});
$$('.rv').forEach(e=>io.observe(e));
applyLang();
loadHealth();
</script></body></html>
"""

# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    import argparse
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7860)
    a = ap.parse_args()
    print(f"\n  CHAIN BOOK FORGE v{VERSION}")
    print(f"  ->  http://{a.host}:{a.port}")
    print(f"  PDF engine: {pdf_engine()}   CPU threads: {max(1,(os.cpu_count() or 2)-1)}\n")
    uvicorn.run(app, host=a.host, port=a.port)
