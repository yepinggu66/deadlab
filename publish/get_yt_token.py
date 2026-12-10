#!/usr/bin/env python3
"""
一次性工具：拿 YouTube 的 refresh_token。

前提：Google Cloud 里建了 OAuth 客户端（类型选「桌面应用」），
并把 http://127.0.0.1:8765/ 加进「已获授权的重定向 URI」。

运行：
    python publish/get_yt_token.py
然后浏览器授权，终端会打印 YT_REFRESH_TOKEN，粘进 .publish.env。
"""
import http.server
import json
import os
import socketserver
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
REDIRECT = "http://127.0.0.1:8765/"
PORT = 8765

code_holder = {}


def load_env():
    path = os.path.join(ROOT, ".publish.env")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        code_holder.update({k: v[0] for k, v in q.items()})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<h2>OK，可以关掉这个页面了。</h2>".encode())
        threading.Timer(0.5, self.server.shutdown).start()

    def log_message(self, *a):
        pass


def main():
    load_env()
    cid = os.environ.get("YT_CLIENT_ID", "").strip()
    csec = os.environ.get("YT_CLIENT_SECRET", "").strip()
    if not cid or not csec:
        raise SystemExit("先在 .publish.env 里填 YT_CLIENT_ID 和 YT_CLIENT_SECRET")

    auth = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        {
            "client_id": cid,
            "redirect_uri": REDIRECT,
            "response_type": "code",
            "scope": SCOPE,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    print("打开这个地址授权：\n" + auth + "\n")
    try:
        webbrowser.open(auth)
    except Exception:
        pass

    with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
        httpd.serve_forever()

    code = code_holder.get("code")
    if not code:
        raise SystemExit("没拿到 code，重试一次")

    data = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": REDIRECT,
            "grant_type": "authorization_code",
        }
    ).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        tok = json.loads(r.read())

    rt = tok.get("refresh_token")
    if not rt:
        raise SystemExit("没有 refresh_token（可能之前授权过）。去 Google 账号里撤销授权后重试。")
    print("\n把这一行粘进 .publish.env：\n")
    print("YT_REFRESH_TOKEN=" + rt)


if __name__ == "__main__":
    main()
