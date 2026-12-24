"""Agent router: /agent UI + SSE trace + exports. Mount on any FastAPI app."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, Response, StreamingResponse

from agent import (EXPORT_DIR, SPEC_PATH, TOOLS, Agent, history)

agent_bp = APIRouter(prefix="/agent", tags=["agent"])


@agent_bp.get("", response_class=HTMLResponse)
@agent_bp.get("/", response_class=HTMLResponse)
def ui():
    return AGENT_HTML


@agent_bp.get("/api/tools")
def tools():
    return [{"name": t.name, "desc": t.desc, "params": t.params} for t in TOOLS.values()]


@agent_bp.get("/api/docs")
def docs():
    txt = SPEC_PATH.read_text(encoding="utf-8") if SPEC_PATH.exists() else "# GAME_SPEC.md not found"
    return Response(txt, media_type="text/plain; charset=utf-8")


@agent_bp.get("/api/history")
def hist():
    return history(25)


@agent_bp.get("/exports/{rel:path}")
def exports(rel: str):
    root = EXPORT_DIR.resolve()
    target = (root / rel).resolve()
    if not str(target).startswith(str(root)) or not target.is_file():
        raise HTTPException(404, "not found")
    return Response(target.read_bytes(), headers={"Content-Disposition": f"attachment; filename={target.name}"})


def _cfg(d):
    return dict(cfg=d.get("ai", {}) or {}, use_llm=bool(d.get("use_llm")),
                autofix=bool(d.get("autofix", True)), reveal=bool(d.get("reveal", False)))


@agent_bp.post("/api/run")
async def run(request: Request):
    try:
        d = await request.json()
    except Exception:                                       # noqa: BLE001
        d = {}
    text = ((d.get("text") or "").strip())[:600]
    if not text and not d.get("plan"):
        raise HTTPException(400, "text required")
    ag = Agent(**_cfg(d))
    # Run in a worker thread: PDF engines (Playwright sync API) need a thread without a running event loop.
    return await run_in_threadpool(lambda: list(ag.run(text, d.get("plan"))))


@agent_bp.post("/api/stream")
async def stream(request: Request):
    try:
        d = await request.json()
    except Exception:                                       # noqa: BLE001
        d = {}
    text = ((d.get("text") or "").strip())[:600]
    ag = Agent(**_cfg(d))

    def gen():
        try:
            for ev in ag.run(text, d.get("plan")):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception as exc:                        # noqa: BLE001
            yield f"data: {json.dumps({'type':'done','ok':False,'error':str(exc)})}\n\n"
        yield "data: {\"type\":\"close\"}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


AGENT_HTML = r"""<!DOCTYPE html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>🤖 Chain Book Agent</title>
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Black+Ops+One&family=Noto+Sans+Tamil:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>
:root{--bg:#0c1109;--bg2:#131a0f;--pan:#1b2415;--pan2:#26331b;--line:#33421f;
--ink:#e9ddc2;--dim:#c8b78a;--mut:#8b8f74;--amber:#f0a91f;--fire:#ff8330;
--red:#cf3b32;--grn:#93e88a;--steel:#4d84c4;--gold:#dfb03f;
--disp:'Black Ops One','Segoe UI',system-ui,sans-serif;--tam:'Segoe UI',system-ui,'Noto Sans Tamil','Nirmala UI',sans-serif}
*{margin:0;padding:0;box-sizing:border-box}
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
padding:0 16px;background:rgba(12,17,9,.93);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:9px;margin-right:auto}
.logo{width:30px;height:30px;border-radius:8px;background:linear-gradient(135deg,var(--grn),var(--steel));
display:grid;place-items:center;font-size:16px}
.brand b{font-family:var(--disp);font-size:15px;display:block;line-height:1.1}
.brand small{font-size:9.5px;color:var(--dim)}
.nb{padding:8px 13px;border-radius:9px;font-weight:800;font-size:13px;border:1.5px solid var(--line);color:var(--dim);text-decoration:none;transition:.18s}
.nb:hover{border-color:var(--amber);color:var(--amber)}
.nb.p{background:linear-gradient(135deg,var(--amber),var(--fire));color:#0c1109;border:none}
main{max-width:1440px;margin:0 auto;padding:78px 20px 50px}
h1{font-size:clamp(26px,4.4vw,44px);font-weight:900;line-height:1.15;margin-bottom:6px}
h1 span{color:var(--grn)}
.lead{color:var(--dim);font-size:14.5px;max-width:900px}
.grid{display:grid;grid-template-columns:420px minmax(0,1fr);gap:20px;margin-top:22px}
@media(max-width:1100px){.grid{grid-template-columns:1fr}}
.pan{background:linear-gradient(165deg,var(--pan2),var(--pan));border:1px solid var(--line);border-radius:16px;padding:17px}
.pan h3{font-family:var(--disp);font-size:11.5px;letter-spacing:.2em;color:var(--grn);margin-bottom:11px}
textarea{width:100%;min-height:96px;background:var(--bg);border:1.5px solid var(--line);color:var(--ink);
padding:11px;border-radius:11px;font-weight:600;resize:vertical}
textarea:focus{border-color:var(--amber)}
.presets{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
.presets button{background:var(--bg);border:1px solid var(--line);border-radius:99px;padding:6px 12px;font-size:11.5px;font-weight:700;color:var(--dim)}
.presets button:hover{border-color:var(--grn);color:var(--grn)}
.f{margin-bottom:11px}
.f label{display:block;font-size:11.5px;font-weight:800;color:var(--dim);margin-bottom:4px}
.f input,.f select{width:100%;background:var(--bg);border:1.5px solid var(--line);color:var(--ink);padding:8px 10px;border-radius:9px;font-weight:600}
.tg{display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:700;color:var(--dim);margin-bottom:8px;cursor:pointer}
.tg input{width:16px;height:16px;accent-color:var(--amber)}
.go{width:100%;padding:13px;border-radius:12px;background:linear-gradient(135deg,var(--grn),#4c9c3a);
color:#0c1109;font-weight:900;font-size:15.5px;margin-top:6px;transition:.2s;box-shadow:0 8px 22px rgba(147,232,138,.25)}
.go:hover:not(:disabled){transform:translateY(-2px)}
.go:disabled{opacity:.5}
.trace{display:flex;flex-direction:column;gap:9px;max-height:420px;overflow-y:auto;padding-right:5px}
.ev{background:var(--bg);border:1px solid var(--line);border-left:4px solid var(--steel);border-radius:10px;padding:10px 13px;animation:in .25s both}
@keyframes in{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.ev.ok{border-left-color:var(--grn)}.ev.error{border-left-color:var(--red)}
.ev.running{border-left-color:var(--amber)}.ev.plan{border-left-color:var(--gold)}
.ev.heal{border-left-color:var(--fire)}.ev.done{border-left-color:var(--grn);background:var(--pan2)}
.ev .hd{display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:800}
.ev .tool{font-family:var(--disp);color:var(--amber);font-size:12px}
.ev .st{margin-left:auto;font-size:10px;font-weight:900;padding:2px 8px;border-radius:99px;background:var(--pan2)}
.ev .st.ok{color:var(--grn)}.ev .st.error{color:#ff9e97}.ev .st.running{color:var(--amber)}
.ev pre{margin-top:6px;font-size:11px;color:var(--dim);white-space:pre-wrap;word-break:break-word;
max-height:150px;overflow:auto;font-family:ui-monospace,Menlo,Consolas,monospace}
.files{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.files a{background:var(--bg);border:1.5px solid var(--line);border-radius:10px;padding:9px 15px;
font-size:12.5px;font-weight:800;color:var(--dim);text-decoration:none}
.files a:hover{border-color:var(--grn);color:var(--grn);transform:translateY(-2px)}
iframe{width:100%;height:520px;border:1px solid var(--line);border-radius:12px;background:#2b2f26;margin-top:12px}
.tabs{display:flex;gap:6px;margin:22px 0 12px;flex-wrap:wrap}
.tabs button{padding:9px 15px;border-radius:10px;border:1.5px solid var(--line);font-weight:800;font-size:12.5px;color:var(--dim)}
.tabs button.on{background:var(--pan2);border-color:var(--amber);color:var(--amber)}
.doc{background:var(--pan);border:1px solid var(--line);border-radius:14px;padding:22px;font-size:13.5px;max-height:640px;overflow:auto}
.doc h1{font-size:26px;margin:14px 0 8px}.doc h2{font-size:20px;margin:18px 0 8px;color:var(--amber);border-bottom:1px solid var(--line);padding-bottom:5px}
.doc h3{font-size:16px;margin:14px 0 6px;color:var(--grn)}
.doc p{margin:8px 0;color:var(--dim)}.doc li{margin:4px 0 4px 20px;color:var(--dim)}
.doc code{background:var(--bg);padding:1px 6px;border-radius:5px;font-size:12px;color:var(--grn)}
.doc pre{background:var(--bg);border:1px solid var(--line);border-radius:9px;padding:12px;overflow-x:auto;margin:10px 0}
.doc pre code{background:none;color:var(--dim)}
.doc table{width:100%;border-collapse:collapse;margin:10px 0;font-size:12px}
.doc th{background:var(--pan2);padding:6px;text-align:left;border:1px solid var(--line)}
.doc td{padding:6px;border:1px solid var(--line);color:var(--dim)}
.doc hr{border:none;border-top:1px solid var(--line);margin:16px 0}
.tools{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:11px}
.tc{background:var(--pan);border:1px solid var(--line);border-radius:12px;padding:13px}
.tc b{font-family:var(--disp);font-size:12.5px;color:var(--amber);display:block;margin-bottom:4px}
.tc p{font-size:12px;color:var(--dim)}
.tc code{display:block;margin-top:6px;font-size:10.5px;color:var(--mut);word-break:break-word}
.hist{display:flex;flex-direction:column;gap:8px}
.hi{background:var(--pan);border:1px solid var(--line);border-radius:11px;padding:11px 14px;font-size:12.5px;display:flex;gap:10px;align-items:center}
.hi .ok{color:var(--grn)}.hi .no{color:#ff9e97}
.hi small{margin-left:auto;color:var(--mut);font-size:11px}
#toasts{position:fixed;bottom:18px;left:18px;z-index:200;display:flex;flex-direction:column;gap:8px;max-width:min(340px,86vw)}
.toast{background:var(--pan2);border:1px solid var(--line);border-left:4px solid var(--steel);padding:11px 15px;
border-radius:10px;font-size:12.5px;font-weight:700;box-shadow:0 10px 26px rgba(0,0,0,.5);animation:in .25s both}
.toast.ok{border-left-color:var(--grn)}.toast.bad{border-left-color:var(--red)}
.spin{display:inline-block;width:14px;height:14px;border:2.5px solid rgba(0,0,0,.25);border-top-color:#0c1109;border-radius:50%;animation:sp .7s linear infinite;vertical-align:-2px}
@keyframes sp{to{transform:rotate(360deg)}}
.note{font-size:11.5px;color:var(--mut);margin-top:8px;line-height:1.5}
footer{text-align:center;padding:26px;color:var(--mut);font-size:12px;border-top:1px solid var(--line);margin-top:34px}
footer b{font-family:var(--disp);color:var(--gold)}
.modal{display:none;position:fixed;inset:0;z-index:300;background:rgba(6,9,5,.75);backdrop-filter:blur(4px)}
.modalbox{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:min(520px,94vw);max-height:86vh;overflow:auto;
background:linear-gradient(165deg,var(--pan2),var(--pan));border:1.5px solid var(--line);border-radius:16px;padding:16px}
.mhead{display:flex;align-items:center;margin-bottom:12px}
.mhead b{font-family:var(--disp);font-size:14px;letter-spacing:.1em;color:var(--grn)}
.mhead button{margin-left:auto;padding:6px 12px;border-radius:9px;border:1.5px solid var(--line);color:var(--dim);font-weight:800}
.mhead button:hover{border-color:var(--red);color:#ff9e97}
.langrow{background:var(--bg);border:1.5px solid var(--line);border-radius:11px;padding:10px 12px;display:flex;align-items:center;gap:12px}
.langrow label{font-size:12px;font-weight:800;color:var(--dim);white-space:nowrap}
.langrow select{flex:1;max-width:260px;margin-left:auto;background:var(--pan);border:1.5px solid var(--line);color:var(--ink);padding:8px 10px;border-radius:9px;font-weight:700}
</style></head><body>
<nav>
  <div class="brand"><div class="logo">🤖</div><div><b>CHAIN BOOK AGENT</b><small data-i18n="brandSub">Autonomous book assistant</small></div></div>
  <a class="nb" href="/" data-i18n="mainApp">🏠 Main App</a>
  <button class="nb" id="snd">🔊 Sound</button>
  <button class="nb" id="setbtn" data-i18n="settings">⚙️ Settings</button>
  <button class="nb p" id="runTop" data-i18n="run">⚡ Run</button>
</nav>
<main>
  <h1 data-i18n="heroTitle">Say the word — <span>the Agent does the work</span></h1>
  <p class="lead" data-i18n="lead">Describe the book you want in plain language. The Agent plans → generates → <b>validates (V1–V15)</b> → exports → hands you the links. If something fails it self-heals automatically. Works offline too.</p>

  <div class="grid">
    <div>
      <div class="pan">
        <h3 data-i18n="yourReq">💬 Your request</h3>
        <textarea id="req" data-i18n-ph="reqPh" placeholder="3 easy 5 medium 2 hard, light mode, english, pdf and html"></textarea>
        <div class="presets">
          <button data-i18n="p1" data-pen="3 easy 5 medium 2 hard, light mode, english, pdf and html" data-pta="3 எளிது 5 நடுத்தரம் 2 கடினம், வெளிர், தமிழ், pdf மற்றும் html">📗 3·5·2 Light PDF</button>
          <button data-i18n="p2" data-pen="4 easy 4 medium 2 hard, ink-saver, english, pdf and html" data-pta="4 எளிது 4 நடுத்தரம் 2 கடினம், மை சேமிப்பு, தமிழ், pdf மற்றும் html">🖨 Ink-saver PDF+HTML</button>
          <button data-i18n="p3" data-pen="5 medium 2 hard, dark mode, english, pdf" data-pta="5 நடுத்தரம் 2 கடினம், இருள், தமிழ், pdf">🌙 Dark EN</button>
          <button data-i18n="p4" data-pen="show library and model state" data-pta="நூலகம் மற்றும் மாடல் நிலை">📚 Library + ML</button>
          <button data-i18n="p5" data-pen="explain the rules" data-pta="விதிகள் விளக்கு">📖 Rules</button>
          <button data-i18n="p6" data-pen="system health" data-pta="அமைப்பு நிலை">🩺 Health</button>
        </div>
        <label class="tg"><input type="checkbox" id="autofix" checked><span data-i18n="autofix">🔧 Auto self-heal</span></label>
        <label class="tg"><input type="checkbox" id="llm"><span data-i18n="llm">🧠 LLM planner (offline regex fallback)</span></label>
        <label class="tg"><input type="checkbox" id="reveal"><span data-i18n="reveal">🔓 Reveal answers (inspect tool only)</span></label>
        <button class="go" id="run" data-i18n="runAgent">🤖 Run Agent</button>
        <p class="note" data-i18n="safetyNote">🔒 The Agent never runs shell commands and never modifies your files — it only writes inside <code>exports/</code>. The database stores only the compact key book; the secret word stays hidden here.</p>
      </div>
      <div class="pan" style="margin-top:14px">
        <h3 data-i18n="aiSetup">🧠 AI setup (optional)</h3>
        <div class="f"><label data-i18n="backend">Backend</label><select id="ab">
          <option value="local" data-i18n="aiLocal">🏠 Local (offline)</option>
          <option value="ollama" data-i18n="aiOllama">🦙 Ollama</option>
          <option value="openai" data-i18n="aiOpenai">🔑 OpenAI-compatible</option>
          <option value="gguf" data-i18n="aiGguf">📦 GGUF (llama-cpp)</option></select></div>
        <div class="f"><label data-i18n="modelName">Model</label><input id="am" placeholder="qwen2.5:1.5b-instruct"></div>
        <div class="f" id="fu" style="display:none"><label data-i18n="baseUrl">Base URL</label><input id="au" placeholder="http://127.0.0.1:11434"></div>
        <div class="f" id="fk" style="display:none"><label data-i18n="apiKey">API key (never saved)</label><input id="ak" type="password"></div>
        <div class="f" id="fg" style="display:none"><label data-i18n="ggufPath">GGUF path</label><input id="ag" placeholder="/models/qwen2.5-1.5b-q4_k_m.gguf"></div>
        <p class="note" data-i18n="aiNote">AI writes only the plan + story. Math / maps / answers — our own algorithm only.</p>
      </div>
    </div>

    <div>
      <div class="pan">
        <h3 data-i18n="traceH">📡 Live trace</h3>
        <div class="trace" id="trace"><p class="note" data-i18n="traceEmpty">Not running yet. Write a request above and press ▶.</p></div>
        <div class="files" id="files"></div>
        <iframe id="frame" style="display:none" title="preview"></iframe>
      </div>
    </div>
  </div>

  <div class="tabs">
    <button class="on" data-t="doc">📘 GAME_SPEC.md</button>
    <button data-t="tools" data-i18n="tabTools">🧰 Tools</button>
    <button data-t="hist" data-i18n="tabHist">🕘 History</button>
  </div>
  <div id="t_doc"><div class="doc" id="doc"></div></div>
  <div id="t_tools" style="display:none"><div class="tools" id="tools"></div></div>
  <div id="t_hist" style="display:none"><div class="hist" id="hist"></div></div>
</main>
<footer><span data-i18n="footerA">CHAIN BOOK AGENT</span> · <span data-i18n="footerB">made for </span><b>SHAYARU</b><span data-i18n="footerC"> · CPU only · your data stays on your machine</span></footer>
<div id="settings" class="modal"><div class="modalbox">
  <div class="mhead"><b data-i18n="settings">⚙️ Settings</b><button id="setx">✕</button></div>
  <div class="langrow"><label data-i18n="uiLang">App language</label><select id="uiLang"><option value="en">English</option><option value="ta">தமிழ் (Tamil)</option></select></div>
  <p class="note" data-i18n="langNote">This changes the Agent interface language. The book language is chosen per request (english / tamil).</p>
</div></div>
<div id="toasts"></div>
<script>
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const I18N={
en:{
 docTitle:"🤖 Chain Book Agent",
 brandSub:"Autonomous book assistant", mainApp:"🏠 Main App", sound:"🔊 Sound", muted:"🔇 Muted",
 settings:"⚙️ Settings", run:"⚡ Run",
 heroTitle:"Say the word — <span>the Agent does the work</span>",
 lead:"Describe the book you want in plain language. The Agent plans → generates → <b>validates (V1–V15)</b> → exports → hands you the links. If something fails it self-heals automatically. Works offline too.",
 yourReq:"💬 Your request",
 reqPh:"3 easy 5 medium 2 hard, light mode, english, pdf and html",
 p1:"📗 3·5·2 Light PDF", p2:"🖨 Ink-saver PDF+HTML", p3:"🌙 Dark EN",
 p4:"📚 Library + ML", p5:"📖 Rules", p6:"🩺 Health",
 autofix:"🔧 Auto self-heal", llm:"🧠 LLM planner (offline regex fallback)",
 reveal:"🔓 Reveal answers (inspect tool only)", runAgent:"🤖 Run Agent",
 safetyNote:"🔒 The Agent never runs shell commands and never modifies your files — it only writes inside <code>exports/</code>. The database stores only the compact key book; the secret word stays hidden here.",
 aiSetup:"🧠 AI setup (optional)", backend:"Backend",
 aiLocal:"🏠 Local (offline)", aiOllama:"🦙 Ollama", aiOpenai:"🔑 OpenAI-compatible", aiGguf:"📦 GGUF (llama-cpp)",
 modelName:"Model", baseUrl:"Base URL", apiKey:"API key (never saved)", ggufPath:"GGUF path",
 aiNote:"AI writes only the plan + story. Math / maps / answers — our own algorithm only.",
 traceH:"📡 Live trace",
 traceEmpty:"Not running yet. Write a request above and press ▶.",
 tabTools:"🧰 Tools", tabHist:"🕘 History", loading:"Loading…",
 uiLang:"App language",
 langNote:"This changes the Agent interface language. The book language is chosen per request (english / tamil).",
 footerA:"CHAIN BOOK AGENT", footerB:"made for ", footerC:" · CPU only · your data stays on your machine",
 working:"Agent is working…", reqFirst:"Write a request first!", plan:"📋 Plan",
 running:"⏳ running", done:"✔ done", error:"✖ error",
 pages:"pages", seed:"seed", passed:"missions passed", failed:"failed",
 selfHeal:"🔧 Self-heal", success:"🎉 Success", finishedErr:"⚠ Finished (with errors)",
 finishedToast:"✔ Agent finished!", failToast:"Some steps failed", histEmpty:"History is empty."
},
ta:{
 docTitle:"🤖 Chain Book Agent",
 brandSub:"தன்னாட்சி புத்தக உதவியாளர்", mainApp:"🏠 முதன்மை செயலி", sound:"🔊 ஒலி", muted:"🔇 ஒலி அணைப்பு",
 settings:"⚙️ அமைப்புகள்", run:"⚡ இயக்கு",
 heroTitle:"சொல்லுங்கள் — <span>Agent வேலையைச் செய்யும்</span>",
 lead:"உங்களுக்கு வேண்டிய புத்தகத்தை எளிய மொழியில் விவரியுங்கள். Agent திட்டமிடும் → உருவாக்கும் → <b>சரிபார்க்கும் (V1–V15)</b> → ஏற்றுமதி செய்து → இணைப்புகளைத் தரும். ஏதேனும் தோல்வியடைந்தால் தானாகவே சரிசெய்யும். ஆஃப்லைனிலும் வேலை செய்யும்.",
 yourReq:"💬 உங்கள் கோரிக்கை",
 reqPh:"3 எளிது 5 நடுத்தரம் 2 கடினம், வெளிர், தமிழ், pdf மற்றும் html",
 p1:"📗 3·5·2 வெளிர் PDF", p2:"🖨 மை சேமிப்பு PDF+HTML", p3:"🌙 இருள் தமிழ்",
 p4:"📚 நூலகம் + ML", p5:"📖 விதிகள்", p6:"🩺 அமைப்பு நிலை",
 autofix:"🔧 தானாகச் சரிசெய்தல்", llm:"🧠 LLM திட்டமிடல் (ஆஃப்லைன் regex மாற்று)",
 reveal:"🔓 விடைகளைக் காட்டு (inspect கருவி மட்டும்)", runAgent:"🤖 Agent-ஐ இயக்கு",
 safetyNote:"🔒 Agent ஒருபோதும் ஷெல் கட்டளைகளை இயக்குவதில்லை, உங்கள் கோப்புகளை மாற்றுவதில்லை — <code>exports/</code> உள்ளே மட்டுமே எழுதும். தரவுத்தளம் சுருக்கச் சாவிப் புத்தகத்தை மட்டுமே சேமிக்கிறது; ரகசியச் சொல் இங்கே காட்டப்படாது.",
 aiSetup:"🧠 AI அமைப்பு (விருப்பம்)", backend:"பின்தளம்",
 aiLocal:"🏠 உள்ளூர் (ஆஃப்லைன்)", aiOllama:"🦙 ஒல்லாமா", aiOpenai:"🔑 OpenAI-இணக்க", aiGguf:"📦 GGUF (llama-cpp)",
 modelName:"மாதிரி", baseUrl:"அடிப்படை URL", apiKey:"API விசை (ஒருபோதும் சேமிக்கப்படாது)", ggufPath:"GGUF பாதை",
 aiNote:"AI திட்டம் + கதையை மட்டுமே எழுதும். கணிதம் / வரைபடங்கள் / விடைகள் — நமது சொந்த அல்காரிதம் மட்டும்.",
 traceH:"📡 நேரடி தடம்",
 traceEmpty:"இன்னும் இயங்கவில்லை. மேலே கோரிக்கை எழுதி ▶ அழுத்துங்கள்.",
 tabTools:"🧰 கருவிகள்", tabHist:"🕘 வரலாறு", loading:"ஏற்றுகிறது…",
 uiLang:"பயன்பாட்டு மொழி",
 langNote:"இது Agent இடைமுக மொழியை மாற்றும். புத்தகத்தின் மொழி ஒவ்வொரு கோரிக்கையிலும் தேர்வு செய்யப்படும் (english / tamil).",
 footerA:"CHAIN BOOK AGENT", footerB:"உருவாக்கப்பட்டது ", footerC:" · CPU மட்டும் · உங்கள் தரவு உங்கள் கணினியிலேயே",
 working:"Agent வேலையில்…", reqFirst:"முதலில் ஒரு கோரிக்கை எழுதுங்கள்!", plan:"📋 திட்டம்",
 running:"⏳ இயங்குகிறது", done:"✔ முடிந்தது", error:"✖ பிழை",
 pages:"பக்கங்கள்", seed:"விதை", passed:"பணிகள் வெற்றி", failed:"தோல்வி",
 selfHeal:"🔧 தானாகச் சரிசெய்தல்", success:"🎉 வெற்றி", finishedErr:"⚠ முடிந்தது (பிழைகளுடன்)",
 finishedToast:"✔ Agent முடிந்தது!", failToast:"சில படிகள் தோல்வியடைந்தன", histEmpty:"வரலாறு காலியாக உள்ளது."
}
};
let LANG=localStorage.getItem('cbf_ui_lang')==='ta'?'ta':'en';
const T=k=>{const v=(I18N[LANG]&&I18N[LANG][k]!==undefined)?I18N[LANG][k]:I18N.en[k];return v!==undefined?v:k};
let mute=localStorage.getItem('cba_mute')==='1',AC=null,busy=false,DOC_LOADED=false,LASTTOOLS=null,LASTHIST=null;
function beep(f,d){if(mute)return;try{AC=AC||new(window.AudioContext||window.webkitAudioContext)();
const o=AC.createOscillator(),g=AC.createGain();o.type='square';o.frequency.value=f;
g.gain.setValueAtTime(.08,AC.currentTime);g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+d);
o.connect(g);g.connect(AC.destination);o.start();o.stop(AC.currentTime+d)}catch(e){}}
function ok(){beep(660,.08);setTimeout(()=>beep(920,.12),85)}
function toast(m,t){const e=document.createElement('div');e.className='toast '+(t||'');e.textContent=m;
$('#toasts').appendChild(e);setTimeout(()=>{e.style.opacity=0;setTimeout(()=>e.remove(),300)},3200)}
function updateSound(){$('#snd').textContent=mute?T('muted'):T('sound')}
function applyLang(){
 document.documentElement.lang=LANG;document.title=T('docTitle');
 $$('[data-i18n]').forEach(el=>{el.innerHTML=T(el.dataset.i18n)});
 $$('[data-i18n-ph]').forEach(el=>{el.placeholder=T(el.dataset.i18nPh)});
 const ul=$('#uiLang');if(ul)ul.value=LANG;
 updateSound();
 if(!DOC_LOADED)$('#doc').textContent=T('loading');
 if(LASTTOOLS)renderTools(LASTTOOLS);
 if(LASTHIST)renderHist(LASTHIST);
 if(busy)$('#run').innerHTML='<span class="spin"></span> '+T('working');
}
$('#uiLang').onchange=()=>{LANG=$('#uiLang').value==='ta'?'ta':'en';localStorage.setItem('cbf_ui_lang',LANG);applyLang();beep(560,.04)};
$('#snd').onclick=()=>{mute=!mute;localStorage.setItem('cba_mute',mute?'1':'0');updateSound();if(!mute)beep(700,.06)};
$('#setbtn').onclick=()=>{$('#settings').style.display='block'};
$('#setx').onclick=()=>$('#settings').style.display='none';
$('#settings').onclick=e=>{if(e.target.id==='settings')$('#settings').style.display='none'};
$$('.presets button').forEach(b=>b.onclick=()=>{$('#req').value=LANG==='ta'?b.dataset.pta:b.dataset.pen;beep(560,.04)});
$('#ab').onchange=()=>{const v=$('#ab').value;
$('#fu').style.display=(v==='ollama'||v==='openai')?'':'none';
$('#fk').style.display=v==='openai'?'':'none';$('#fg').style.display=v==='gguf'?'':'none';
$('#au').placeholder=v==='ollama'?'http://127.0.0.1:11434':'https://api.openai.com/v1'};
$$('.tabs button').forEach(b=>b.onclick=()=>{$$('.tabs button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
['doc','tools','hist'].forEach(t=>$('#t_'+t).style.display=t===b.dataset.t?'':'none');beep(540,.04);
if(b.dataset.t==='tools')loadTools();if(b.dataset.t==='hist')loadHist()});
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function addEv(cls,html){const e=document.createElement('div');e.className='ev '+cls;e.innerHTML=html;
$('#trace').appendChild(e);$('#trace').scrollTop=$('#trace').scrollHeight;return e}
async function run(){
 if(busy)return;const text=$('#req').value.trim();
 if(!text)return toast(T('reqFirst'),'bad');
 busy=true;$('#run').disabled=true;$('#run').innerHTML='<span class="spin"></span> '+T('working');
 $('#trace').innerHTML='';$('#files').innerHTML='';$('#frame').style.display='none';beep(620,.06);
 const payload={text,autofix:$('#autofix').checked,use_llm:$('#llm').checked,reveal:$('#reveal').checked,
  ai:{backend:$('#ab').value,model:$('#am').value.trim(),base_url:$('#au').value.trim(),
      api_key:$('#ak').value,gguf_path:$('#ag').value.trim()}};
 try{
  const r=await fetch('/agent/api/stream',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const rd=r.body.getReader(),dec=new TextDecoder();let buf='';
  while(true){const{done,value}=await rd.read();if(done)break;
   buf+=dec.decode(value,{stream:true});const parts=buf.split('\n\n');buf=parts.pop();
   for(const p of parts){const line=p.split('\n').find(l=>l.startsWith('data: '));if(!line)continue;
    let ev;try{ev=JSON.parse(line.slice(6))}catch(e){continue}handle(ev)}}
 }catch(e){toast('✖ '+e.message,'bad');addEv('error','<div class="hd">⚠ '+T('error')+'</div><pre>'+esc(e.message)+'</pre>')}
 busy=false;$('#run').disabled=false;$('#run').innerHTML=T('runAgent');
}
function handle(ev){
 if(ev.type==='plan'){
  addEv('plan',`<div class="hd">${T('plan')} <span class="st">${esc(ev.planner)}</span></div>
   <pre>${esc(ev.say||'')}\n${ev.steps.map((s,i)=>`${i+1}. ${s.tool}  ${JSON.stringify(s.args)}`).join('\n')}</pre>`);
 }else if(ev.type==='step'){
  if(ev.status==='running'){addEv('running',`<div class="hd"><span class="tool">${esc(ev.tool)}</span>
   <span class="st running">${T('running')}</span></div>`);return}
  const cls=ev.status==='ok'?'ok':'error';
  const r=ev.result||{};let extra='';
  if(r.pages)extra=`\n📄 ${r.pages} ${T('pages')} · ${T('seed')} ${r.seed}`;
  if(r.checked!==undefined)extra=`\n✔ ${r.checked-r.failed}/${r.checked} ${T('passed')}`+(r.failed?`\n✖ ${r.failed} ${T('failed')}`:'');
  if(r.files)extra='\n'+r.files.map(f=>`📦 ${f.fmt.toUpperCase()} (${(f.bytes/1024).toFixed(1)} KB)`).join('\n');
  if(r.notes&&r.notes.length)extra+='\nℹ '+r.notes.join(' | ');
  if(r.error)extra='\n⚠ '+r.error;
  addEv(cls,`<div class="hd"><span class="tool">${esc(ev.tool)}</span>
   <span class="st ${cls}">${ev.status==='ok'?T('done'):T('error')} · ${ev.ms||0}ms</span></div>
   <pre>${esc(JSON.stringify(ev.args))}${esc(extra)}</pre>`);
  if(r.files&&r.files.length){
   $('#files').innerHTML=r.files.map(f=>`<a href="${f.file}" download>⬇ ${f.fmt.toUpperCase()}</a>`).join('')
    +(ev.args.id?`<a href="/api/book/${ev.args.id}/preview" target="_blank">👁 Preview</a>`:'');
  }
 }else if(ev.type==='heal'){
  addEv('heal',`<div class="hd">${T('selfHeal')} <span class="st">${esc(ev.action)}</span></div>`);
 }else if(ev.type==='done'){
  if(ev.ok){ok();toast(T('finishedToast'),'ok')}else{beep(200,.2);toast(T('failToast'),'bad')}
  addEv('done',`<div class="hd">${ev.ok?T('success'):T('finishedErr')}
   <span class="st ${ev.ok?'ok':'error'}">${ev.ms}ms</span></div>
   <pre>${ev.pages?`📄 ${ev.pages} ${T('pages')}\n`:''}${ev.id?`🆔 ${ev.id}`:''}</pre>`);
  if(ev.id){$('#frame').style.display='';$('#frame').src=`/api/book/${ev.id}/preview`}
  loadHist();
 }
}
$('#run').onclick=run;$('#runTop').onclick=run;
$('#req').addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey))run()});
function md(src){
 const lines=src.split('\n');let out=[],inCode=false,inTable=false;
 for(let i=0;i<lines.length;i++){let l=lines[i];
  if(l.startsWith('```')){if(inCode){out.push('</code></pre>');inCode=false}else{out.push('<pre><code>');inCode=true}continue}
  if(inCode){out.push(esc(l));continue}
  if(/^\|/.test(l)){const cells=l.split('|').slice(1,-1).map(c=>c.trim());
   if(/^[\s|:-]+$/.test(l))continue;
   if(!inTable){out.push('<table>');inTable=true;out.push('<tr>'+cells.map(c=>'<th>'+inline(c)+'</th>').join('')+'</tr>')}
   else out.push('<tr>'+cells.map(c=>'<td>'+inline(c)+'</td>').join('')+'</tr>');continue}
  if(inTable){out.push('</table>');inTable=false}
  if(/^####\s/.test(l))out.push('<h3>'+inline(l.slice(5))+'</h3>');
  else if(/^###\s/.test(l))out.push('<h3>'+inline(l.slice(4))+'</h3>');
  else if(/^##\s/.test(l))out.push('<h2>'+inline(l.slice(3))+'</h2>');
  else if(/^#\s/.test(l))out.push('<h1>'+inline(l.slice(2))+'</h1>');
  else if(/^---+$/.test(l))out.push('<hr>');
  else if(/^>\s/.test(l))out.push('<p style="border-left:3px solid var(--amber);padding-left:10px">'+inline(l.slice(2))+'</p>');
  else if(/^\s*[-*]\s/.test(l))out.push('<li>'+inline(l.replace(/^\s*[-*]\s/,''))+'</li>');
  else if(/^\s*\d+\.\s/.test(l))out.push('<li>'+inline(l.replace(/^\s*\d+\.\s/,''))+'</li>');
  else if(l.trim())out.push('<p>'+inline(l)+'</p>')}
 if(inTable)out.push('</table>');if(inCode)out.push('</code></pre>');
 return out.join('\n');
 function inline(s){return esc(s).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/`([^`]+)`/g,'<code>$1</code>')}
}
async function loadDoc(){const t=await(await fetch('/agent/api/docs')).text();DOC_LOADED=true;$('#doc').innerHTML=md(t)}
function renderTools(d){$('#tools').innerHTML=d.map(t=>`<div class="tc"><b>${t.name}</b><p>${t.desc}</p>
 <code>${esc(JSON.stringify(t.params))}</code></div>`).join('')}
async function loadTools(){const d=await(await fetch('/agent/api/tools')).json();LASTTOOLS=d;renderTools(d)}
function renderHist(d){$('#hist').innerHTML=d.length?d.map(h=>`<div class="hi"><span class="${h.ok?'ok':'no'}">${h.ok?'✔':'✖'}</span>
 <span>${esc(h.request).slice(0,90)}</span><small>${new Date(h.ts*1000).toLocaleString()}${h.result.pages?' · '+h.result.pages+'p':''}</small></div>`).join(''):`<p class="note">${T('histEmpty')}</p>`}
async function loadHist(){const d=await(await fetch('/agent/api/history')).json();LASTHIST=d;renderHist(d)}
applyLang();
loadDoc();
</script></body></html>
"""