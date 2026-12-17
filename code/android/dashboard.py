"""Local single-user dashboard. Open the URL printed at startup."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import webbrowser

from runner import test

TOKEN = secrets.token_hex(20)
STATE = {"running": False, "lines": [], "folder": None}
LOCK = threading.Lock()
PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>CrashLens Android</title>
<style>
body{margin:6vh auto;padding:0 5%;max-width:940px;background:#edf5f3;color:#10383b;font:16px/1.7 system-ui}
b,a{color:#006c61}h1{font-size:34px;line-height:1.25}main{background:white;padding:28px;border-radius:18px}
input,button{box-sizing:border-box;padding:13px;border:1px solid #acc6c4;border-radius:8px;font:inherit}
input{width:100%;margin:6px 0 18px}button{cursor:pointer;background:#006c61;color:white;border:none;padding:12px 26px}
button:disabled{opacity:.6}pre{padding:24px;white-space:pre-wrap;overflow-wrap:anywhere;background:#10252b;color:#c7f4ea;border-radius:15px;min-height:140px}
a{margin-left:20px}</style><b>CRASHLENS　 /　ANDROID</b><h1>应用自动化测试</h1>
<main><label>待测目录<input id="folder" value="code/android/sample"></label>
<label>模拟器序列号<input id="device" placeholder="仅连接一台模拟器时自动选择"></label>
<p>请使用专用测试模拟器。将安装或更新目录中的 APK，重启应用并执行 steps.json 中的操作。没有脚本时只测试启动。</p>
<button id="run">开始测试</button><a id="result" hidden target="_blank">打开图文报告 ↗</a></main>
<h2>运行日志</h2><pre id="log">等待开始</pre>
<script>
const el=id=>document.getElementById(id);
async function refresh(){
 const data=await (await fetch('state')).json();
 el('run').disabled=data.running;
 el('run').textContent=data.running?'测试中…':'开始测试';
 el('log').textContent=data.lines.join('\\n')||'等待开始';
 el('result').hidden=!data.folder;
 if(data.folder) el('result').href='report/'+data.folder+'/index.html';
}
el('run').onclick=async()=>{
 el('run').disabled=true;
 await fetch('run',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify([el('folder').value,el('device').value])});
 await refresh();
};
setInterval(refresh,700);refresh();
</script></html>"""


def run(path, serial):
    try:
        _, folder = test(Path(path).expanduser(), Path("reports"), serial or None, STATE["lines"].append)
        STATE["folder"] = folder.name
    except Exception as error:
        STATE["lines"].append(str(error))
    finally:
        STATE["running"] = False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, content, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        path = self.path.split("/")
        if path[:2] != ["", TOKEN]:
            return self.send_error(404)
        if path[2:] == [""]:
            return self.send(PAGE.encode(), "text/html; charset=utf-8")
        if path[2:] == ["state"]:
            return self.send(json.dumps(STATE).encode(), "application/json")
        if len(path) == 5 and path[2] == "report" and path[3] == STATE["folder"]:
            file = Path("reports") / path[3] / path[4]
            if file.is_file() and (file.name == "index.html" or file.suffix == ".png"):
                return self.send(file.read_bytes(), "image/png" if file.suffix == ".png" else "text/html; charset=utf-8")
        self.send_error(404)

    def do_POST(self):
        if self.path != f"/{TOKEN}/run" or self.headers.get("Origin") != ORIGIN:
            return self.send_error(403)
        with LOCK:
            if STATE["running"]:
                return self.send_error(409)
            args = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            STATE.update(running=True, lines=[], folder=None)
            threading.Thread(target=run, args=args, daemon=True).start()
        self.send(b"{}", "application/json")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ORIGIN = f"http://127.0.0.1:{server.server_port}"
    url = f"{ORIGIN}/{TOKEN}/"
    print(url, flush=True)
    webbrowser.open(url)
    server.serve_forever()
