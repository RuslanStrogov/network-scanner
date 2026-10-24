"""REST API + интерактивный дашборд network-scanner (FastAPI).

Запуск:
    uvicorn api.rest:app --host 0.0.0.0 --port 8090
    (или: python3 api/rest.py)
"""
import os, sys, json, subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional

import yaml
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse

PROJECT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(PROJECT))
from storage.file_storage import FileStorage          # noqa: E402
from storage.sqlite_storage import SqliteStorage      # noqa: E402

CFG = yaml.safe_load(open(PROJECT / "config.yaml", encoding="utf-8"))
STATE_PATH = str(PROJECT / CFG["storage"].get("state_path", "./data/state.json"))
DB_PATH = str(PROJECT / CFG["storage"].get("sqlite_path", "./data/scanner.db"))

app = FastAPI(title="network-scanner Network Scanner API", version="0.2.0")


def _state() -> dict:
    return FileStorage(os.path.dirname(STATE_PATH)).load_state(STATE_PATH)


@app.get("/api/health")
def health():
    st = _state()
    return {"status": "ok", "ts": st.get("ts"), "counts": st.get("counts", {})}


@app.get("/api/subnets")
def subnets():
    return {"subnets": CFG["network"]["subnets"]}


@app.get("/api/devices")
def devices(subnet: Optional[str] = None, status: Optional[str] = None,
            known: Optional[bool] = None,
            criticality: Optional[str] = None, q: Optional[str] = None):
    st = _state()
    out = st.get("devices", [])
    if subnet:
        out = [d for d in out if d.get("subnet") == subnet]
    if status:
        out = [d for d in out if d.get("status") == status]
    if known is not None:
        out = [d for d in out if bool(d.get("known")) is known]
    if criticality:
        out = [d for d in out if d.get("criticality") == criticality]
    if q:
        ql = q.lower()
        out = [d for d in out if ql in json.dumps(d, ensure_ascii=False).lower()]
    return {"ts": st.get("ts"), "count": len(out), "devices": out}


@app.get("/api/devices/{ip}")
def device(ip: str):
    st = _state()
    d = next((x for x in st.get("devices", []) if x["ip"] == ip), None)
    if not d:
        raise HTTPException(404, "device not found")
    return d


@app.get("/api/devices/{ip}/history")
def history(ip: str, limit: int = 200):
    if not os.path.exists(DB_PATH):
        return {"ip": ip, "history": []}
    db = SqliteStorage(DB_PATH)
    return {"ip": ip, "history": db.device_history(ip, limit)}


@app.get("/api/events")
def events(limit: int = Query(50, le=500)):
    if not os.path.exists(DB_PATH):
        return {"events": []}
    db = SqliteStorage(DB_PATH)
    return {"events": db.recent_events(limit)}


@app.post("/api/scan")
def trigger_scan():
    """Запустить синхронизацию (скан) вручную."""
    try:
        r = subprocess.run([sys.executable, str(PROJECT / "sync.py"), "--quiet"],
                           capture_output=True, text=True, timeout=300)
        return {"ok": r.returncode == 0, "stdout": r.stdout[-2000:], "stderr": r.stderr[-2000:]}
    except Exception as e:
        raise HTTPException(500, str(e))


DASHBOARD = """<!doctype html><html lang=ru><head><meta charset=utf-8>
<title>network-scanner — Состояние сети</title>
<style>
:root{--bg:#f7f8fa;--fg:#1c2430;--mut:#6b7785;--card:#fff;--line:#e3e7ee}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
header{padding:14px 20px;background:var(--card);border-bottom:1px solid var(--line);display:flex;gap:16px;align-items:center;flex-wrap:wrap}
h1{font-size:16px;margin:0}
.stats{display:flex;gap:10px;flex-wrap:wrap}
.stat{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:6px 12px;font-size:13px}
.stat b{font-size:18px;display:block}
main{padding:16px 20px}
.filters{display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap}
select,input,button{padding:6px 10px;border:1px solid var(--line);border-radius:6px;background:#fff;font-size:13px}
button{cursor:pointer}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;font-size:13px;vertical-align:top}
th{background:#f0f2f6;font-weight:600;position:sticky;top:0}
tr:hover td{background:#fafbfd}
.up{color:#137a2e;font-weight:600}.down{color:#b3261e;font-weight:600}
.crit-c{color:#b3261e;font-weight:700}.crit-h{color:#c25a00;font-weight:600}
.tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;border:1px solid var(--line);background:var(--bg)}
.new{background:#fff3d6;border-color:#e0b34a}
.muted{color:var(--mut)}
#q{min-width:220px}
footer{padding:10px 20px;color:var(--mut);font-size:12px}
</style></head><body>
<header><h1>🛰️ network-scanner — состояние сети</h1><div class=stats id=stats></div>
<div style="margin-left:auto"><button onclick=rescan()>🔄 Скан</button></div></header>
<main>
<div class=filters>
<select id=subnet onchange=render()><option value="">Все подсети</option></select>
<select id=status onchange=render()><option value="">Все статусы</option><option value=up>up</option><option value=down>down</option></select>
<select id=crit onchange=render()><option value="">Любая критичность</option><option>critical</option><option>high</option><option>medium</option><option>low</option></select>
<select id=known onchange=render()><option value="">Все</option><option value=1>В реестре</option><option value=0>Вне реестра</option></select>
<input id=q placeholder="поиск (ip, mac, вендор, роль)…" oninput=render()>
</div>
<div id=table></div></main>
<footer id=foot></footer>
<script>
let STATE={};
const esc=s=>String(s==null?'':s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function load(){const r=await fetch('/api/state');STATE=await r.json();populate();render();}
function populate(){const s=document.getElementById('subnet');if(s.options.length<=1){[...new Set((STATE.devices||[]).map(d=>d.subnet))].filter(Boolean).forEach(x=>{const o=document.createElement('option');o.value=o.textContent=x;s.appendChild(o);});}
const c=STATE.counts||{};document.getElementById('stats').innerHTML=
`<div class=stat>Всего<b>${c.total||0}</b></div><div class=stat>Online<b>${c.up||0}</b></div><div class=stat>В реестре<b>${c.known||0}</b></div><div class=stat>Вне реестра<b>${c.unknown||0}</b></div><div class=stat>Критичных online<b>${c.critical_up||0}</b></div>`;
document.getElementById('foot').textContent='Обновлено: '+(STATE.ts||'—')+' · реестр: '+(STATE.registry||'');}
function render(){const f={subnet:subnet.value,status:status.value,crit:crit.value,known:known.value,q:q.value.toLowerCase()};
let d=(STATE.devices||[]).filter(x=>(!f.subnet||x.subnet===f.subnet)&&(!f.status||x.status===f.status)&&(!f.crit||x.criticality===f.crit)&&(f.known===''||String(x.known?1:0)===f.known)&&(!f.q||JSON.stringify(x).toLowerCase().includes(f.q)));
const rank={critical:0,high:1,medium:2,low:3};d.sort((a,b)=>(a.status===b.status?0:a.status==='up'?-1:1)||((rank[a.criticality]??9)-(rank[b.criticality]??9))||ipnum(a.ip)-ipnum(b.ip));
const ipnum=i=>i.split('.').reduce((a,o)=>a*256+ +o,0);
let h='<table><thead><tr><th>IP</th><th>Статус</th><th>Подсеть</th><th>MAC</th><th>Производитель</th><th>Тип</th><th>Роль</th><th>Порты</th><th>Крит.</th><th>Реестр</th></tr></thead><tbody>';
for(const x of d){h+=`<tr><td><b>${esc(x.ip)}</b></td><td class=${x.status}>${x.status==='up'?'● online':'○ offline'}</td><td class=muted>${esc(x.subnet)}</td><td class=muted>${esc(x.mac||'—')}</td><td>${esc(x.vendor||'—')}</td><td>${esc(x.type||'—')}</td><td>${esc(x.role||'')}</td><td class=muted>${(x.ports||[]).join(', ')||'—'}</td><td class="crit-${(x.criticality||'')[0]||''}">${esc(x.criticality||'')}</td><td>${x.known?'<span class=tag>✔</span>':'<span class="tag new">новое</span>'}</td></tr>`;}
h+='</tbody></table>';document.getElementById('table').innerHTML=d.length?h:'<p class=muted>Нет данных — запустите скан.</p>';}
async function rescan(){document.getElementById('foot').textContent='Сканирую…';await fetch('/api/scan',{method:'POST'});await load();}
load();setInterval(load,30000);
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return DASHBOARD


@app.get("/api/state")
def state():
    return JSONResponse(_state())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=CFG["api"]["host"], port=CFG["api"]["port"])