# -*- coding: utf-8 -*-
"""第 12 课调用链页面 · 本地助手。

作用：
1. 用 http://127.0.0.1:8765 提供 index.html（http 源不会被浏览器拦截自定义协议）；
2. 提供 /open?file=<仓库相对路径>&line=<行号>&editor=vscode|trae|cursor
   由本机 Python 直接调用编辑器 CLI（--goto）打开文件并定位到行，
   彻底绕开浏览器对 file:// 页面跳转 vscode:// 的静默拦截。

用法：
    python serve.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
REPO = Path(r"D:\小哲agent\Course\xiaozhe-E-commerce")

EDITORS = {
    "vscode": [r"D:\Microsoft VS Code\Code.exe"],
    "trae": [r"D:\Trae\Trae.exe"],
    "cursor": [r"D:\cursor\Cursor.exe"],
}
DEFAULT_EDITOR = "vscode"
PORT = 8765


class Handler(BaseHTTPRequestHandler):
    server_version = "Lesson12Chain/1.0"

    def log_message(self, fmt, *args):  # 安静模式，避免刷屏
        pass

    # ---------- 工具 ----------
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---------- 路由 ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/open":
            return self._handle_open(parse_qs(parsed.query))
        if parsed.path == "/health":
            return self._json({"ok": True, "service": "lesson12-callchain-helper", "repo": str(REPO)})
        return self._serve_static(parsed.path)

    def _handle_open(self, query):
        rel = (query.get("file") or [""])[0]
        line_raw = (query.get("line") or ["1"])[0]
        editor = (query.get("editor") or [DEFAULT_EDITOR])[0]
        try:
            line = max(1, int(line_raw))
        except ValueError:
            line = 1

        target = (REPO / rel).resolve()
        try:
            target.relative_to(REPO.resolve())
        except ValueError:
            return self._json({"ok": False, "message": "路径越界，拒绝打开：" + rel}, 403)
        if not target.is_file():
            return self._json({"ok": False, "message": "文件不存在：" + rel}, 404)

        spec = EDITORS.get(editor) or EDITORS[DEFAULT_EDITOR]
        exe = Path(spec[0])
        if not exe.exists():
            return self._json({"ok": False, "message": f"未找到编辑器：{exe}"}, 500)

        try:
            subprocess.Popen(
                [str(exe), "--goto", f"{target}:{line}:1"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
        except Exception as exc:  # noqa: BLE001 - 回传给页面显示
            return self._json({"ok": False, "message": f"{type(exc).__name__}: {exc}"}, 500)
        return self._json({"ok": True, "message": f"已用 {editor} 打开 {rel}:{line}", "editor": editor, "line": line})

    def _serve_static(self, path):
        rel = path.lstrip("/") or "index.html"
        target = (BASE / rel).resolve()
        try:
            target.relative_to(BASE)
        except ValueError:
            self.send_error(404)
            return
        if not target.is_file():
            self.send_error(404)
            return
        data = target.read_bytes()
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
        }.get(target.suffix, "application/octet-stream")
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def make_server() -> tuple[ThreadingHTTPServer, int]:
    last_exc: Exception | None = None
    for port in range(PORT, PORT + 8):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), Handler), port
        except OSError as exc:
            last_exc = exc
    raise SystemExit(f"端口 {PORT}-{PORT + 7} 都被占用：{last_exc}")


def main() -> int:
    server, port = make_server()
    url = f"http://127.0.0.1:{port}/"
    print(f"本地助手已启动: {url}")
    print("页面按钮将通过 /open 直接调用编辑器 --goto；Ctrl+C 停止。")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
