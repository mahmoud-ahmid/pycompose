"""pycompose v1.0.0 — Cross-platform declarative UI for Python.

Backends (auto-selected):
  - pystudio-native-compose : Real Material 3 Jetpack Compose inside PyStudio
  - live-web                : Zero-dependency interactive browser UI (Windows/macOS/Linux/Termux)
  - headless                : Clean text-tree output for tests/CI
"""

from __future__ import annotations

import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

__version__ = "1.0.0"

_COUNTER = 0


def _next_id(prefix: str = "n") -> str:
    global _COUNTER
    _COUNTER += 1
    return f"{prefix}_{_COUNTER}"


def _pystudio_available() -> bool:
    try:
        import pystudio_device as dev
        return bool(dev.ui_available())
    except Exception:
        return False


def engine_mode(backend: str = "auto") -> str:
    b = (backend or "auto").lower()
    if b == "auto":
        return "pystudio-native-compose" if _pystudio_available() else "live-web"
    if b in ("pystudio", "native"):
        return "pystudio-native-compose"
    if b in ("live", "web"):
        return "live-web"
    return "headless"


class State:
    """Reactive state holder."""

    def __init__(self, initial):
        self._value = initial

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, new_val):
        self._value = new_val

    def __call__(self, *args):
        if args:
            self._value = args[0]
        return self._value

    def __repr__(self) -> str:
        return f"State({self._value!r})"


class Node:
    def __init__(
        self,
        kind: str,
        *,
        props: dict | None = None,
        children: list | None = None,
        handlers: dict | None = None,
        node_id: str | None = None,
    ):
        self.kind = kind
        self.props = dict(props or {})
        self.children = [c for c in (children or []) if c is not None]
        self.handlers = dict(handlers or {})
        self.id = node_id or ""

    def to_dict(self, event_map: dict) -> dict:
        out: dict = {"type": self.kind}
        node_id = self.id
        if self.handlers and not node_id:
            node_id = _next_id(self.kind.lower())
        if node_id:
            out["id"] = node_id
        if self.handlers:
            event_map[node_id] = self.handlers
        if self.props:
            out.update(self.props)
        if self.children:
            out["children"] = [
                c.to_dict(event_map) if isinstance(c, Node) else {"type": "Text", "text": str(c)}
                for c in self.children
            ]
        return out


# ---------------------------------------------------------------------------
# Public Components (24 exports)
# ---------------------------------------------------------------------------
def Column(*children, gap: float = 10, padding: float = 0, **props) -> Node:
    return Node("Column", props={"gap": gap, "padding": padding, **props}, children=list(children))


def Row(*children, gap: float = 8, padding: float = 0, **props) -> Node:
    return Node("Row", props={"gap": gap, "padding": padding, **props}, children=list(children))


def ScrollRow(*children, gap: float = 8, padding: float = 0, **props) -> Node:
    return Node("ScrollRow", props={"gap": gap, "padding": padding, **props}, children=list(children))


def Card(*children, gap: float = 10, padding: float = 14, bg: str | None = None, **props) -> Node:
    p = {"gap": gap, "padding": padding, **props}
    if bg:
        p["bg"] = bg
    return Node("Card", props=p, children=list(children))


def ListTile(title: str, *, subtitle: str = "", trailing: str = "", on_click=None, id: str | None = None) -> Node:
    handlers = {"click": on_click} if callable(on_click) else {}
    return Node(
        "ListTile",
        props={"title": str(title), "subtitle": str(subtitle), "trailing": str(trailing)},
        handlers=handlers,
        node_id=id,
    )


def Tabs(tabs: list[str], selected=0, *, on_change=None, id: str | None = None) -> Node:
    idx = int(selected.value) if isinstance(selected, State) else int(selected)
    handlers = {"tab": on_change} if callable(on_change) else {}
    return Node("Tabs", props={"tabs": [str(t) for t in tabs], "selected": idx}, handlers=handlers, node_id=id)


def Dialog(
    *children,
    open=False,
    title: str = "",
    text: str = "",
    confirm_text: str = "OK",
    on_dismiss=None,
    id: str | None = None,
) -> Node:
    is_open = bool(open.value) if isinstance(open, State) else bool(open)
    handlers = {"dismiss": on_dismiss} if callable(on_dismiss) else {}
    return Node(
        "Dialog",
        props={"open": is_open, "title": str(title), "text": str(text), "confirm_text": str(confirm_text)},
        children=list(children),
        handlers=handlers,
        node_id=id,
    )


def Text(text="", *, size: float = 16, bold: bool = False, color: str | None = None, align: str = "start", **props) -> Node:
    p = {"text": str(text), "size": size, "bold": bold, "align": align, **props}
    if color:
        p["color"] = color
    return Node("Text", props=p)


def Badge(text="", *, bg: str | None = None, color: str | None = None, **props) -> Node:
    p = {"text": str(text), **props}
    if bg:
        p["bg"] = bg
    if color:
        p["color"] = color
    return Node("Badge", props=p)


def Button(
    text="",
    *,
    on_click=None,
    outlined: bool = False,
    enabled: bool = True,
    bg: str | None = None,
    color: str | None = None,
    id: str | None = None,
    **props,
) -> Node:
    p = {"text": str(text), "outlined": outlined, "enabled": enabled, **props}
    if bg:
        p["bg"] = bg
    if color:
        p["color"] = color
    handlers = {"click": on_click} if callable(on_click) else {}
    return Node("Button", props=p, handlers=handlers, node_id=id)


def Switch(checked=False, *, on_change=None, id: str | None = None, **props) -> Node:
    val = checked.value if isinstance(checked, State) else bool(checked)
    handlers = {"toggle": on_change} if callable(on_change) else {}
    return Node("Switch", props={"checked": bool(val), **props}, handlers=handlers, node_id=id)


def Checkbox(checked=False, *, label: str = "", on_change=None, id: str | None = None, **props) -> Node:
    val = checked.value if isinstance(checked, State) else bool(checked)
    handlers = {"toggle": on_change} if callable(on_change) else {}
    return Node("Checkbox", props={"checked": bool(val), "label": str(label), **props}, handlers=handlers, node_id=id)


def Slider(value=0.0, *, min: float = 0.0, max: float = 100.0, on_change=None, id: str | None = None, **props) -> Node:
    v = float(value.value) if isinstance(value, State) else float(value)
    handlers = {"slide": on_change} if callable(on_change) else {}
    return Node("Slider", props={"value": v, "min": float(min), "max": float(max), **props}, handlers=handlers, node_id=id)


def TextInput(
    value="",
    *,
    placeholder: str = "",
    on_change=None,
    single_line: bool = True,
    id: str | None = None,
    **props,
) -> Node:
    txt = value.value if isinstance(value, State) else str(value)
    handlers = {"input": on_change} if callable(on_change) else {}
    return Node(
        "TextInput",
        props={"text": txt, "placeholder": placeholder, "single_line": single_line, **props},
        handlers=handlers,
        node_id=id,
    )


def Canvas(shapes: list[dict], *, height: float = 180, bg: str | None = None) -> Node:
    p: dict = {"shapes": list(shapes), "height": float(height)}
    if bg:
        p["bg"] = bg
    return Node("Canvas", props=p)


def Divider() -> Node:
    return Node("Divider")


def Spacer(height: float = 8, width: float = 0) -> Node:
    return Node("Spacer", props={"height": height, "width": width})


def ProgressBar(value: float | None = None) -> Node:
    p = {} if value is None else {"value": max(0.0, min(1.0, float(value)))}
    return Node("ProgressBar", props=p)


def Image(path: str, alt: str = "") -> Node:
    return Node("Image", props={"path": str(path), "text": alt})


# ---------------------------------------------------------------------------
# Cross-Platform Live Web Backend (zero dependencies)
# ---------------------------------------------------------------------------
_LIVE_HTML = """<!doctype html>
<html dir="auto"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PyCompose</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--bd:#30363d;--tx:#e6edf3;--mu:#8b949e;--ac:#2f81f7}
body.light{--bg:#f6f8fa;--card:#fff;--bd:#d0d7de;--tx:#1f2328;--mu:#57606a;--ac:#0969da}
*{box-sizing:border-box;font-family:system-ui,-apple-system,sans-serif}
body{margin:0;padding:16px;background:var(--bg);color:var(--tx)}
.col{display:flex;flex-direction:column}.row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.srow{display:flex;align-items:center;gap:8px;overflow-x:auto;padding-bottom:4px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:14px;display:flex;flex-direction:column}
.btn{background:var(--ac);color:#fff;border:none;border-radius:10px;padding:10px 14px;font-size:14px;cursor:pointer;flex:1}
.btn.out{background:transparent;color:var(--tx);border:1px solid var(--bd)}
.badge{background:rgba(47,129,247,.16);color:var(--ac);border:1px solid var(--bd);border-radius:999px;padding:3px 10px;font-size:12px}
input[type=text]{width:100%;padding:10px;border-radius:10px;border:1px solid var(--bd);background:transparent;color:var(--tx);font-size:14px}
hr{border:none;border-top:1px solid var(--bd);width:100%;margin:4px 0}
.prog{height:6px;background:var(--bd);border-radius:99px;overflow:hidden;width:100%}.prog>div{height:100%;background:var(--ac)}
.tabs{display:flex;gap:6px;overflow-x:auto;background:var(--card);padding:6px;border-radius:12px;border:1px solid var(--bd)}
.tab{padding:8px 12px;border-radius:8px;cursor:pointer;color:var(--mu);white-space:nowrap}.tab.on{color:var(--ac);background:rgba(47,129,247,.12);font-weight:600}
.tile{display:flex;justify-content:space-between;align-items:center;background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:12px;cursor:pointer}
.dlg-bg{position:fixed;inset:0;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;padding:16px}
.dlg{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:18px;max-width:380px;width:100%}
</style></head><body><div id="root"></div>
<script>
async function send(id,kind,value){
  const r=await fetch('/event',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,kind,value:String(value)})});
  if(r.ok){const d=await r.json();if(d.tree)render(d);}
}
function el(t,c,css){const e=document.createElement(t);if(c)e.className=c;if(css)e.style.cssText=css;return e;}
function drawCanvas(cv,shapes){
  const ctx=cv.getContext('2d');
  for(const s of shapes||[]){
    ctx.fillStyle=s.color||'#58a6ff';ctx.strokeStyle=s.color||'#58a6ff';ctx.lineWidth=s.stroke||2;
    const stroke=(s.stroke>0)&&!s.filled;
    if(s.kind==='rect'){stroke?ctx.strokeRect(s.x||0,s.y||0,s.w||40,s.h||40):ctx.fillRect(s.x||0,s.y||0,s.w||40,s.h||40);}
    else if(s.kind==='circle'){ctx.beginPath();ctx.arc(s.x||20,s.y||20,s.r||20,0,Math.PI*2);stroke?ctx.stroke():ctx.fill();}
    else if(s.kind==='line'){ctx.beginPath();ctx.moveTo(s.x||0,s.y||0);ctx.lineTo(s.x2||40,s.y2||40);ctx.stroke();}
  }
}
function build(n){
  const t=(n.type||'').toLowerCase(), g=(n.gap??10)+'px';
  if(t==='column'){const d=el('div','col',`gap:${g};padding:${n.padding||0}px`);(n.children||[]).forEach(c=>d.appendChild(build(c)));return d;}
  if(t==='row'){const d=el('div','row',`gap:${g}`);(n.children||[]).forEach(c=>d.appendChild(build(c)));return d;}
  if(t==='scrollrow'){const d=el('div','srow',`gap:${g}`);(n.children||[]).forEach(c=>d.appendChild(build(c)));return d;}
  if(t==='card'){const d=el('div','card',`gap:${g};padding:${n.padding??14}px`);if(n.bg)d.style.background=n.bg;(n.children||[]).forEach(c=>d.appendChild(build(c)));return d;}
  if(t==='text'){const d=el('div','',`font-size:${n.size||16}px;font-weight:${n.bold?600:400};text-align:${n.align||'start'}`);if(n.color)d.style.color=n.color;d.textContent=n.text||'';return d;}
  if(t==='badge'){const d=el('span','badge');d.textContent=n.text||'';return d;}
  if(t==='button'){const b=el('button',n.outlined?'btn out':'btn');b.textContent=n.text||'';b.disabled=n.enabled===false;if(n.bg)b.style.background=n.bg;if(n.color)b.style.color=n.color;b.onclick=()=>n.id&&send(n.id,'click',n.text||'');return b;}
  if(t==='switch'){const i=el('input');i.type='checkbox';i.checked=!!n.checked;i.onchange=()=>n.id&&send(n.id,'toggle',i.checked?'1':'0');return i;}
  if(t==='checkbox'){const l=el('label','row');const i=el('input');i.type='checkbox';i.checked=!!n.checked;i.onchange=()=>n.id&&send(n.id,'toggle',i.checked?'1':'0');l.appendChild(i);l.appendChild(document.createTextNode(n.label||''));return l;}
  if(t==='slider'){const i=el('input');i.type='range';i.min=n.min??0;i.max=n.max??100;i.value=n.value??0;i.style.width='100%';i.onchange=()=>n.id&&send(n.id,'slide',i.value);return i;}
  if(t==='textinput'){const i=el('input');i.type='text';i.value=n.text||'';i.placeholder=n.placeholder||'';i.oninput=()=>n.id&&send(n.id,'input',i.value);return i;}
  if(t==='tabs'){const d=el('div','tabs');(n.tabs||[]).forEach((lbl,idx)=>{const s=el('div',idx===(n.selected||0)?'tab on':'tab');s.textContent=lbl;s.onclick=()=>n.id&&send(n.id,'tab',idx);d.appendChild(s);});return d;}
  if(t==='listtile'){const d=el('div','tile');const l=el('div');const ti=el('div','','font-weight:600');ti.textContent=n.title||'';l.appendChild(ti);if(n.subtitle){const su=el('div','','font-size:12px;color:var(--mu)');su.textContent=n.subtitle;l.appendChild(su);}d.appendChild(l);if(n.trailing){const tr=el('span','badge');tr.textContent=n.trailing;d.appendChild(tr);}d.onclick=()=>n.id&&send(n.id,'click',n.title||'');return d;}
  if(t==='divider')return el('hr');
  if(t==='spacer')return el('div','',`height:${n.height||8}px;width:${n.width||0}px`);
  if(t==='progressbar'){const p=el('div','prog');const bar=el('div','',`width:${Math.round((n.value??0.5)*100)}%`);p.appendChild(bar);return p;}
  if(t==='canvas'){const cv=el('canvas','',`width:100%;height:${n.height||180}px;border-radius:12px;background:${n.bg||'var(--card)'}`);cv.width=600;cv.height=(n.height||180)*2;setTimeout(()=>drawCanvas(cv,n.shapes),0);return cv;}
  if(t==='dialog'&&n.open){const bg=el('div','dlg-bg');const d=el('div','dlg');if(n.title){const h=el('h3','','margin:0 0 8px');h.textContent=n.title;d.appendChild(h);}if(n.text){const p=el('p','','margin:0 0 12px');p.textContent=n.text;d.appendChild(p);}(n.children||[]).forEach(c=>d.appendChild(build(c)));const b=el('button','btn','margin-top:12px;width:100%');b.textContent=n.confirm_text||'OK';b.onclick=()=>n.id&&send(n.id,'dismiss','confirm');d.appendChild(b);bg.appendChild(d);return bg;}
  return el('div');
}
function render(d){
  document.title=d.title||'PyCompose';
  document.body.className=d.dark?'':'light';
  const r=document.getElementById('root');r.innerHTML='';r.appendChild(build(d.tree));
}
fetch('/state').then(r=>r.json()).then(render);
</script></body></html>"""


def _dispatch(ev: dict, event_map: dict) -> bool:
    kind = ev.get("kind", "")
    eid = ev.get("id", "")
    val = ev.get("value", "")
    handlers = event_map.get(eid)
    if not handlers:
        return False
    fn = handlers.get(kind)
    if not callable(fn):
        return False
    if kind == "click":
        fn()
        return True
    if kind == "toggle":
        fn(val == "1")
        return True
    if kind == "tab":
        try:
            fn(int(val))
        except ValueError:
            fn(0)
        return True
    if kind == "slide":
        try:
            fn(float(val))
        except ValueError:
            pass
        return True
    if kind == "dismiss":
        fn()
        return True
    if kind == "input":
        fn(val)
        return False
    return False


def _run_live_web(build, is_dark, title: str, port: int = 0, open_browser: bool = True):
    lock = threading.Lock()
    current = {"tree": None, "events": {}}
    with lock:
        current["tree"], current["events"] = build()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def _json(self, obj: dict):
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/state":
                with lock:
                    self._json({"title": title, "dark": is_dark(), "tree": current["tree"]})
                return
            raw = _LIVE_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if urlparse(self.path).path != "/event":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            ev = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            with lock:
                changed = _dispatch(ev, current["events"])
                if changed:
                    current["tree"], current["events"] = build()
                payload = {"ok": True, "title": title, "dark": is_dark(), "tree": current["tree"] if changed else None}
            self._json(payload)

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    print(f"[PyCompose {__version__}] Live Web UI running at {url} (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.25, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def run(
    app_fn,
    *,
    title: str = "PyCompose App",
    dark: bool | State = True,
    backend: str = "auto",
    port: int = 0,
    open_browser: bool = True,
):
    def is_dark() -> bool:
        return bool(dark.value) if isinstance(dark, State) else bool(dark)

    def build():
        global _COUNTER
        _COUNTER = 0
        event_map: dict = {}
        root = app_fn()
        tree = root.to_dict(event_map) if isinstance(root, Node) else {"type": "Text", "text": str(root)}
        return tree, event_map

    mode = engine_mode(backend)

    if mode == "headless":
        tree, _ = build()
        print(f"[PyCompose {__version__}] headless | Title: {title} | Root: {tree.get('type')}")
        return

    if mode == "live-web":
        _run_live_web(build, is_dark, title, port=port, open_browser=open_browser)
        return

    import pystudio_device as dev

    tree, event_map = build()
    dev.ui_render(tree, title=title, dark=is_dark())

    while True:
        events = dev.ui_poll_events(wait_ms=1000)
        needs_render = False
        for ev in events:
            if ev.get("kind") == "close":
                return
            if _dispatch(ev, event_map):
                needs_render = True
        if needs_render:
            tree, event_map = build()
            dev.ui_render(tree, title=title, dark=is_dark())


__all__ = [
    "__version__",
    "engine_mode",
    "State",
    "Node",
    "Column",
    "Row",
    "ScrollRow",
    "Card",
    "ListTile",
    "Tabs",
    "Dialog",
    "Text",
    "Badge",
    "Button",
    "Switch",
    "Checkbox",
    "Slider",
    "TextInput",
    "Canvas",
    "Divider",
    "Spacer",
    "ProgressBar",
    "Image",
    "run",
]
