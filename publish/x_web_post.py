#!/usr/bin/env python3
"""极简 CDP 驱动：打开 X 的发布框、挂视频、填文字、截图、可选点击发布。"""
import base64
import json
import os
import sys
import time
import urllib.request

try:
    import websocket
except ImportError:
    raise SystemExit("需要 websocket-client：pip install websocket-client")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "publish", "shots")
VIDEO = (
    os.path.join(ROOT, "video", "deadlab_vote_x.mp4")
    if os.path.exists(os.path.join(ROOT, "video", "deadlab_vote_x.mp4"))
    else os.path.join(ROOT, "video", "deadlab_vote.mp4")
)
TEXT = """We built a tool that predicts how your project will die.

Then we ran it on ourselves: 28% survival at 12 months. Median death, month 7. Cause: "nobody needs it" — 37%.

So I'm asking in public, no spin:

A) Someone will actually pay for this
B) Nobody needs it. It's just fun to click.

40s video. Be brutal."""


class CDP:
    def __init__(self, port=9222):
        for _ in range(30):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2) as r:
                    tabs = json.loads(r.read())
                pages = [t for t in tabs if t.get("type") == "page"]
                if not pages:
                    raise RuntimeError("no page")
                pages.sort(key=lambda t: 0 if t.get("url") in ("about:blank", "chrome://newtab/") else 1)
                page = pages[0]
                self.ws = websocket.create_connection(
                    page["webSocketDebuggerUrl"], timeout=180, suppress_origin=True
                )
                self.i = 0
                return
            except Exception:
                time.sleep(1)
        raise SystemExit("连不上 Chrome 的调试端口 9222")

    def send(self, method, **params):
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.i:
                if "error" in msg:
                    raise SystemExit(f"CDP {method} 失败: {msg['error']}")
                return msg.get("result", {})

    def js(self, expr):
        r = self.send(
            "Runtime.evaluate",
            expression=expr,
            returnByValue=True,
            awaitPromise=True,
        )
        return r.get("result", {}).get("value")

    def shot(self, name):
        os.makedirs(SHOTS, exist_ok=True)
        r = self.send("Page.captureScreenshot", format="png")
        path = os.path.join(SHOTS, name)
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))
        print("[shot]", path)

    def goto(self, url):
        self.send("Page.navigate", url=url)


def main():
    post = "--post" in sys.argv
    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")

    c.goto("https://x.com/compose/post")
    print("[nav] waiting for composer…")
    ok = False
    for i in range(50):
        time.sleep(2)
        href = c.js("location.href") or ""
        if "/i/flow/login" in href:
            c.shot("00-login.png")
            raise SystemExit("没有登录态：X 把页面跳到了登录页。")
        if c.js("!!document.querySelector('[data-testid=\"tweetTextarea_0\"]')"):
            ok = True
            break
        if i % 5 == 0:
            print(f"[wait] {i*2}s")
    if not ok:
        c.shot("01-timeout.png")
        raise SystemExit("等不到发布框，看 publish/shots/01-timeout.png")
    print("[url]", c.js("location.href"))

    c.shot("01-composer.png")

    has_editor = c.js(
        "!!document.querySelector('[data-testid=\"tweetTextarea_0\"]')"
    )
    print("[editor]", has_editor)

    # 挂视频
    r = c.js("window.__f = document.querySelector('input[type=file]'); !!window.__f")
    if not r:
        raise SystemExit("找不到文件输入框")
    obj = c.send(
        "Runtime.evaluate",
        expression="document.querySelector('input[type=file]')",
    )["result"]["objectId"]
    c.send("DOM.setFileInputFiles", files=[VIDEO], objectId=obj)
    print("[upload] file set, waiting…")
    time.sleep(8)
    c.shot("02-uploading.png")

    # 等上传完成：X 会显示进度条，完成后 textarea 出现
    for _ in range(30):
        time.sleep(3)
        done = c.js(
            "!document.querySelector('[data-testid=\"progressBar\"]') && "
            "!document.querySelector('[role=\"progressbar\"]')"
        )
        if done:
            break
    c.shot("03-uploaded.png")

    # 填文字
    c.js("document.querySelector('[data-testid=\"tweetTextarea_0\"]').focus()")
    time.sleep(0.5)
    c.send("Input.insertText", text=TEXT)
    time.sleep(1.5)
    c.shot("04-text.png")

    btn = c.js(
        """(() => {
            const b = document.querySelector('[data-testid="tweetButtonInline"]')
                   || document.querySelector('[data-testid="tweetButton"]');
            if (!b) return null;
            const r = b.getBoundingClientRect();
            return JSON.stringify({x: r.x + r.width/2, y: r.y + r.height/2, disabled: b.getAttribute('aria-disabled')});
        })()"""
    )
    print("[button]", btn)
    if not btn:
        raise SystemExit("找不到发布按钮")

    info = json.loads(btn)
    if not post:
        c.shot("05-ready.png")
        print("[dry] 已就绪，未点击。加 --post 才会真的发。")
        return

    c.send(
        "Input.dispatchMouseEvent",
        type="mousePressed",
        x=info["x"],
        y=info["y"],
        button="left",
        clickCount=1,
    )
    c.send(
        "Input.dispatchMouseEvent",
        type="mouseReleased",
        x=info["x"],
        y=info["y"],
        button="left",
        clickCount=1,
    )
    print("[post] clicked")
    time.sleep(8)
    c.shot("06-after.png")
    print("[url]", c.js("location.href"))


if __name__ == "__main__":
    main()
