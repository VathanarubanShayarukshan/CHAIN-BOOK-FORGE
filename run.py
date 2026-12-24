"""
CHAIN BOOK FORGE + AGENT — single entry point.

    python run.py                      → http://127.0.0.1:7860
    python run.py --host 0.0.0.0 --prod

Main app : /            Agent : /agent
"""
from __future__ import annotations

import argparse
import os
import sys

from agent_web import agent_bp

FAB = """
<a href="/agent" id="agent-fab" style="position:fixed;right:18px;bottom:18px;z-index:9999;
display:flex;align-items:center;gap:9px;padding:13px 20px;border-radius:99px;
background:linear-gradient(135deg,#93e88a,#4c9c3a);color:#0c1109;font:900 14px system-ui,'Noto Sans Tamil',sans-serif;
text-decoration:none;box-shadow:0 10px 30px rgba(147,232,138,.4)">&#129302; Agent</a>
"""


def build_app():
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse

    try:
        import storage
        storage.ensure_migrated()
    except Exception as exc:                                 # noqa: BLE001
        print(f"  [warn] storage migration: {exc}")

    try:
        from app import app                                  # main FastAPI app
        print("  [ok] main app loaded (app.py)")
    except Exception as exc:                                 # noqa: BLE001
        app = FastAPI(title="Chain Book Forge")
        print(f"  [warn] app.py not usable ({exc}) -> agent-only mode")

    app.include_router(agent_bp)

    from fastapi.responses import Response

    @app.middleware("http")
    async def _inject(request, call_next):
        resp = await call_next(request)
        ctype = resp.headers.get("content-type", "")
        if "text/html" in ctype and resp.status_code == 200:
            chunks = [c async for c in resp.body_iterator]
            body = b"".join(chunks).decode("utf-8")
            if "</body>" in body and "agent-fab" not in body:
                body = body.replace("</body>", FAB + "</body>")
            hdrs = {k: v for k, v in resp.headers.items() if k.lower() != "content-length"}
            return Response(
                content=body.encode("utf-8"),
                status_code=resp.status_code,
                headers=hdrs,
                media_type=resp.media_type)
        return resp

    return app


app = build_app()

if __name__ == "__main__":
    from bookgen import VERSION
    from exporters import pdf_engine

    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7860)
    a = ap.parse_args()

    print(f"\n  CHAIN BOOK FORGE v{VERSION}  +  AGENT")
    print(f"  main   http://{a.host}:{a.port}/")
    print(f"  agent  http://{a.host}:{a.port}/agent")
    print(f"  PDF engine: {pdf_engine()}   CPU threads: {max(1,(os.cpu_count() or 2)-1)}\n")

    import uvicorn
    uvicorn.run(app, host=a.host, port=a.port)