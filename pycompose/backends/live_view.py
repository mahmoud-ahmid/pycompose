import http.server
import json
import shutil
import socketserver
import subprocess
import webbrowser

_HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>PyCompose UI</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
  html, body { width: 100%; height: 100%; background: #020617; font-family: system-ui, -apple-system, sans-serif; overflow: hidden; }
  #stage { position: relative; width: 100vw; height: 100vh; display: flex; align-items: center; justify-content: center; }
  #viewport { position: relative; width: 360px; height: 800px; max-width: 100vw; max-height: 100vh; overflow: hidden; box-shadow: 0 20px 60px rgba(0,0,0,.6); }
  .pc-node { position: absolute; transition: background .15s, transform .08s; }
  .pc-Text, .pc-Badge { display: flex; align-items: center; }
  .pc-Badge { justify-content: center; font-weight: 600; }
  .pc-Button { display: flex; align-items: center; justify-content: center; cursor: pointer; font-weight: 600; border: none; }
  .pc-Button:active { transform: scale(0.96); filter: brightness(1.1); }
  .pc-TextInput { border: 1px solid #334155; padding: 0 12px; outline: none; }
  .pc-TextInput:focus { border-color: #6366f1; }
  .pc-Switch { cursor: pointer; border: none; }
  .pc-Switch::after { content: ''; position: absolute; top: 4px; width: 24px; height: 24px; background: #fff; border-radius: 50%; transition: left .15s, right .15s; }
  .pc-Switch[data-on="1"]::after { left: 4px; }
  .pc-Switch[data-on="0"]::after { right: 4px; }
  #badge { position: fixed; bottom: 10px; left: 10px; background: rgba(15,23,42,.88); color: #94a3b8; font-size: 11px; padding: 4px 10px; border-radius: 999px; border: 1px solid #334155; direction: ltr; z-index: 999; }
</style>
</head>
<body>
<div id="stage"><div id="viewport"></div></div>
<div id="badge">PyCompose</div>
<script>
const vp = document.getElementById('viewport');
const badge = document.getElementById('badge');
const els = new Map();

function applyNode(n) {
  let el = els.get(n.id);
  if (!el) {
    if (n.kind === 'Button' || n.kind === 'Switch') el = document.createElement('button');
    else if (n.kind === 'TextInput') el = document.createElement('input');
    else el = document.createElement('div');
    el.className = 'pc-node pc-' + n.kind;
    el.dataset.id = n.id;
    if (n.kind === 'Button' || n.kind === 'Switch') {
      el.addEventListener('click', () => sendClick(n.id));
    } else if (n.kind === 'TextInput') {
      el.addEventListener('input', (e) => sendInput(n.id, e.target.value));
    }
    els.set(n.id, el);
    vp.appendChild(el);
  }
  el.style.left = n.rect.x + 'px';
  el.style.top = n.rect.y + 'px';
  el.style.width = n.rect.width + 'px';
  el.style.height = n.rect.height + 'px';
  el.style.backgroundColor = n.style.bg_color;
  el.style.color = n.style.text_color;
  el.style.borderRadius = n.style.corner_radius + 'px';
  el.style.fontSize = n.style.font_size + 'px';
  if (n.kind === 'Text' || n.kind === 'Button' || n.kind === 'Badge') {
    el.textContent = n.text;
  } else if (n.kind === 'TextInput' && document.activeElement !== el) {
    el.value = n.text;
  } else if (n.kind === 'Switch') {
    el.dataset.on = n.text;
  }
}

function applyFrame(frame, isFull) {
  if (isFull) {
    vp.innerHTML = '';
    els.clear();
    for (const n of frame.nodes) applyNode(n);
  } else {
    for (const p of frame.patches) {
      if (p.op === 'remove') {
        const el = els.get(p.id);
        if (el) { el.remove(); els.delete(p.id); }
      } else if (p.node) {
        applyNode(p.node);
      }
    }
  }
  badge.textContent = `PyCompose v${frame.version} | patches: ${frame.patches.length}`;
}

async function boot() {
  const r = await fetch('/frame');
  applyFrame(await r.json(), true);
}
async function sendClick(id) {
  const r = await fetch('/click?id=' + id, { method: 'POST' });
  applyFrame(await r.json(), false);
}
async function sendInput(id, value) {
  const r = await fetch('/input', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, value }),
  });
  applyFrame(await r.json(), false);
}
boot();
</script>
</body>
</html>
"""


class LiveViewBackend:
    name = "live"

    def run(self, render_fn, click_fn, width=360, height=800, port=0, input_fn=None):
        state = {"frame": render_fn(width, height)}

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_GET(self):
                if self.path == "/" or self.path.startswith("/?"):
                    body = _HTML.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/frame":
                    body = json.dumps(state["frame"]).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                if self.path.startswith("/click?id="):
                    nid = int(self.path.split("=", 1)[1])
                    click_fn(nid)
                    state["frame"] = render_fn(width, height)
                    body = json.dumps(state["frame"]).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/input":
                    length = int(self.headers.get("Content-Length", 0))
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                    if input_fn:
                        input_fn(int(payload["id"]), payload.get("value", ""))
                    state["frame"] = render_fn(width, height)
                    body = json.dumps(state["frame"]).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

        class ReusableTCPServer(socketserver.TCPServer):
            allow_reuse_address = True

        with ReusableTCPServer(("127.0.0.1", port), Handler) as httpd:
            actual_port = httpd.server_address[1]
            url = f"http://127.0.0.1:{actual_port}/"
            print(f"[PyCompose:live] Running at {url} (Ctrl+C to stop)")
            if shutil.which("termux-open-url"):
                subprocess.Popen(["termux-open-url", url])
            else:
                webbrowser.open(url)
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                print("\n[PyCompose:live] Stopped.")
