"""Agent router: /agent UI + SSE trace + exports. Mount on any FastAPI app."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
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
    return list(ag.run(text, d.get("plan")))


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
</style></head><body>
<nav>
  <div class="brand"><div class="logo">🤖</div><div><b>CHAIN BOOK AGENT</b><small>Autonomous book assistant</small></div></div>
  <a class="nb" href="/">🏠 Main App</a>
  <button class="nb" id="snd">🔊 Sound</button>
  <button class="nb p" id="runTop">⚡ Run</button>
</nav>
<main>
  <h1>Say the word — <span>the Agent does the work</span></h1>
  <p class="lead">Describe the book you want in plain language. The Agent plans → generates → <b>validates (V1–V15)</b> → exports → hands you the links. If something fails it self-heals automatically. Works offline too.</p>

  <div class="grid">
    <div>
      <div class="pan">
        <h3>💬 Your request</h3>
        <textarea id="req" placeholder="3 easy 5 medium 2 hard, light mode, english, pdf and html"></textarea>
        <div class="presets">
          <button data-p="3 easy 5 medium 2 hard, light mode, english, pdf and html">📗 3·5·2 Light PDF</button>
          <button data-p="4 easy 4 medium 2 hard, ink-saver, english, all formats">🖨 Ink-saver ALL</button>
          <button data-p="5 medium 2 hard, dark mode, english, pdf">🌙 Dark EN</button>
          <button data-p="show library and model state">📚 Library + ML</button>
          <button data-p="explain the rules">📖 Rules</button>
          <button data-p="system health">🩺 Health</button>
        </div>
        <label class="tg"><input type="checkbox" id="autofix" checked>🔧 Auto self-heal</label>
        <label class="tg"><input type="checkbox" id="llm">🧠 LLM planner (offline regex fallback)</label>
        <label class="tg"><input type="checkbox" id="reveal">🔓 Reveal answers (inspect tool only)</label>
        <button class="go" id="run">🤖 Run Agent</button>
        <p class="note">🔒 The Agent never runs shell commands and never modifies your files — it only writes inside <code>exports/</code>.</p>
      </div>
      <div class="pan" style="margin-top:14px">
        <h3>🧠 AI setup (optional)</h3>
        <div class="f"><label>Backend</label><select id="ab">
          <option value="local">🏠 Local (offline)</option>
          <option value="ollama">🦙 Ollama</option>
          <option value="openai">🔑 OpenAI-compatible</option>
          <option value="gguf">📦 GGUF (llama-cpp)</option></select></div>
        <div class="f"><label>Model</label><input id="am" placeholder="qwen2.5:1.5b-instruct"></div>
        <div class="f" id="fu" style="display:none"><label>Base URL</label><input id="au" placeholder="http://127.0.0.1:11434"></div>
        <div class="f" id="fk" style="display:none"><label>API key (never saved)</label><input id="ak" type="password"></div>
        <div class="f" id="fg" style="display:none"><label>GGUF path</label><input id="ag" placeholder="/models/qwen2.5-1.5b-q4_k_m.gguf"></div>
        <p class="note">AI writes only the plan + story. Math / maps / answers — our own algorithm only.</p>
      </div>
    </div>

    <div>
      <div class="pan">
        <h3>📡 Live trace</h3>
        <div class="trace" id="trace"><p class="note">Not running yet. Write a request above and press ▶.</p></div>
        <div class="files" id="files"></div>
        <iframe id="frame" style="display:none" title="preview"></iframe>
      </div>
    </div>
  </div>

  <div class="tabs">
    <button class="on" data-t="doc">📘 GAME_SPEC.md</button>
    <button data-t="tools">🧰 Tools</button>
    <button data-t="hist">🕘 History</button>
  </div>
  <div id="t_doc"><div class="doc" id="doc">Loading…</div></div>
  <div id="t_tools" style="display:none"><div class="tools" id="tools"></div></div>
  <div id="t_hist" style="display:none"><div class="hist" id="hist"></div></div>
</main>
<footer>CHAIN BOOK AGENT · made for <b>SHAYARU</b> · CPU only · your data stays on your machine</footer>
<div id="toasts"></div>

<script>
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
let mute=localStorage.getItem('cba_mute')==='1',AC=null,busy=false;
function beep(f,d){if(mute)return;try{AC=AC||new(window.AudioContext||window.webkitAudioContext)();
const o=AC.createOscillator(),g=AC.createGain();o.type='square';o.frequency.value=f;
g.gain.setValueAtTime(.08,AC.currentTime);g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+d);
o.connect(g);g.connect(AC.destination);o.start();o.stop(AC.currentTime+d)}catch(e){}}
function ok(){beep(660,.08);setTimeout(()=>beep(920,.12),85)}
function toast(m,t){const e=document.createElement('div');e.className='toast '+(t||'');e.textContent=m;
$('#toasts').appendChild(e);setTimeout(()=>{e.style.opacity=0;setTimeout(()=>e.remove(),300)},3200)}
$('#snd').onclick=()=>{mute=!mute;localStorage.setItem('cba_mute',mute?'1':'0');
$('#snd').textContent=mute?'🔇 Muted':'🔊 Sound';if(!mute)beep(700,.06)};
if(mute)$('#snd').textContent='🔇 Muted';
$$('.presets button').forEach(b=>b.onclick=()=>{$('#req').value=b.dataset.p;beep(560,.04)});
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
 if(!text)return toast('Write a request first!','bad');
 busy=true;$('#run').disabled=true;$('#run').innerHTML='<span class="spin"></span> Agent is working…';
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
 }catch(e){toast('✖ '+e.message,'bad');addEv('error','<div class="hd">⚠ Error</div><pre>'+esc(e.message)+'</pre>')}
 busy=false;$('#run').disabled=false;$('#run').innerHTML='🤖 Run Agent';
}
function handle(ev){
 if(ev.type==='plan'){
  addEv('plan',`<div class="hd">📋 Plan <span class="st">${esc(ev.planner)}</span></div>
   <pre>${esc(ev.say||'')}\n${ev.steps.map((s,i)=>`${i+1}. ${s.tool}  ${JSON.stringify(s.args)}`).join('\n')}</pre>`);
 }else if(ev.type==='step'){
  if(ev.status==='running'){addEv('running',`<div class="hd"><span class="tool">${esc(ev.tool)}</span>
   <span class="st running">⏳ running</span></div>`);return}
  const cls=ev.status==='ok'?'ok':'error';
  const r=ev.result||{};let extra='';
  if(r.pages)extra=`\n📄 ${r.pages} pages · 🔑 ${r.code} · seed ${r.seed}`;
  if(r.checked!==undefined)extra=`\n✔ ${r.checked-r.failed}/${r.checked} missions passed`+(r.failed?`\n✖ ${r.failed} failed`:'');
  if(r.files)extra='\n'+r.files.map(f=>`📦 ${f.fmt.toUpperCase()} (${(f.bytes/1024).toFixed(1)} KB)`).join('\n');
  if(r.notes&&r.notes.length)extra+='\nℹ '+r.notes.join(' | ');
  if(r.error)extra='\n⚠ '+r.error;
  addEv(cls,`<div class="hd"><span class="tool">${esc(ev.tool)}</span>
   <span class="st ${cls}">${ev.status==='ok'?'✔ done':'✖ error'} · ${ev.ms||0}ms</span></div>
   <pre>${esc(JSON.stringify(ev.args))}${esc(extra)}</pre>`);
  if(r.files&&r.files.length){
   $('#files').innerHTML=r.files.map(f=>`<a href="${f.file}" download>⬇ ${f.fmt.toUpperCase()}</a>`).join('')
    +(ev.args.id?`<a href="/api/book/${ev.args.id}/preview" target="_blank">👁 Preview</a>`:'');
  }
 }else if(ev.type==='heal'){
  addEv('heal',`<div class="hd">🔧 Self-heal <span class="st">${esc(ev.action)}</span></div>`);
 }else if(ev.type==='done'){
  if(ev.ok){ok();toast('✔ Agent finished!','ok')}else{beep(200,.2);toast('Some steps failed','bad')}
  addEv('done',`<div class="hd">${ev.ok?'🎉 Success':'⚠ Finished (with errors)'}
   <span class="st ${ev.ok?'ok':'error'}">${ev.ms}ms</span></div>
   <pre>${ev.pages?`📄 ${ev.pages} pages\n`:''}${ev.code?`🔑 Secret word: ${ev.code}\n`:''}${ev.id?`🆔 ${ev.id}`:''}</pre>`);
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
async function loadDoc(){const t=await(await fetch('/agent/api/docs')).text();$('#doc').innerHTML=md(t)}
async function loadTools(){const d=await(await fetch('/agent/api/tools')).json();
$('#tools').innerHTML=d.map(t=>`<div class="tc"><b>${t.name}</b><p>${t.desc}</p>
<code>${esc(JSON.stringify(t.params))}</code></div>`).join('')}
async function loadHist(){const d=await(await fetch('/agent/api/history')).json();
$('#hist').innerHTML=d.length?d.map(h=>`<div class="hi"><span class="${h.ok?'ok':'no'}">${h.ok?'✔':'✖'}</span>
<span>${esc(h.request).slice(0,90)}</span><small>${new Date(h.ts*1000).toLocaleString()}${h.result.pages?' · '+h.result.pages+'p':''}</small></div>`).join(''):'<p class="note">History is empty.</p>'}
loadDoc();
</script></body></html>"""