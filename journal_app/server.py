"""学习日志窗口：本机小服务，只用 Python 标准库。

双击上一级的 start-journal.bat 启动。记录以 Markdown 追加到 ../journal/YYYY-MM-DD.md。
只监听 127.0.0.1，别的电脑访问不到。
"""
import json
import socket
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
LOG_DIR = APP_DIR.parent / "journal"
PAGE = APP_DIR / "index.html"
PREFERRED_PORT = 8765

GUIDED = [
    ("stuck", "卡在哪"),
    ("reading", "当时在读"),
    ("unlock", "什么让我懂了"),
    ("evidence", "凭什么觉得懂了"),
]


def clean(value):
    return str(value or "").strip()


def format_entry(data, now):
    title = [now.strftime("%H:%M")]
    for key in ("kind", "lesson"):
        if clean(data.get(key)):
            title.append(clean(data[key]))
    lines = ["## " + " · ".join(title), ""]
    if clean(data.get("mood")):
        lines += [f"**状态**：{clean(data['mood'])}", ""]
    if clean(data.get("journey")):
        lines += ["**心路历程**", "", clean(data["journey"]), ""]
    for key, label in GUIDED:
        if clean(data.get(key)):
            lines += [f"**{label}**：{clean(data[key])}", ""]
    return "\n".join(lines) + "\n"


def save_entry(data):
    has_content = any(clean(data.get(k)) for k in ["journey"] + [k for k, _ in GUIDED])
    if not has_content:
        raise ValueError("心路历程和四个问题至少写一项")
    now = datetime.now()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"{now:%Y-%m-%d}.md"
    if not path.exists():
        path.write_text(f"# {now:%Y-%m-%d} 学习日志\n\n", encoding="utf-8")
    with path.open("a", encoding="utf-8") as f:
        f.write(format_entry(data, now))
    return path.name


def list_entries():
    if not LOG_DIR.exists():
        return []
    files = sorted(LOG_DIR.glob("*.md"), reverse=True)
    return [{"name": p.name, "text": p.read_text(encoding="utf-8")} for p in files]


class Handler(BaseHTTPRequestHandler):
    def send_body(self, code, body, ctype):
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def send_json(self, code, obj):
        self.send_body(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_body(200, PAGE.read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/entries":
            self.send_json(200, list_entries())
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/entry":
            return self.send_json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            name = save_entry(data)
        except ValueError as e:
            return self.send_json(400, {"error": str(e)})
        except Exception as e:  # 让页面看到真实原因，而不是误报"连不上"
            return self.send_json(500, {"error": f"保存失败：{e}"})
        self.send_json(200, {"saved": name})

    def log_message(self, *args):
        pass


def pick_port():
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", PREFERRED_PORT))
            return PREFERRED_PORT
        except OSError:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]


def main():
    port = pick_port()
    url = f"http://127.0.0.1:{port}"
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"学习日志窗口已打开：{url}")
    print(f"记录保存在：{LOG_DIR}")
    print("用完关掉这个黑色窗口即可（或按 Ctrl+C）。")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
