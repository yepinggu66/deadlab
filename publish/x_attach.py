#!/usr/bin/env python3
"""挂视频到 X 发布框（ASCII 路径），等待处理，可选发布。"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from x_web_post import CDP, TEXT  # noqa: E402

PROBE = (
    "JSON.stringify({"
    "att:!!document.querySelector('[data-testid=\"attachments\"]'),"
    "dis:(document.querySelector('[data-testid=\"tweetButtonInline\"]')||{getAttribute:function(){return null}}).getAttribute('aria-disabled'),"
    "body:(document.body.innerText||'').slice(0,400)"
    "})"
)


def wait_editor(c, limit=40):
    for _ in range(limit):
        if c.js("!!document.querySelector('[data-testid=\"tweetTextarea_0\"]')"):
            return True
        time.sleep(2)
    return False


def main():
    path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else os.path.join(
        os.environ.get("TEMP", ""), "dl_vote.mp4"
    )
    post = "--post" in sys.argv
    print("[video]", path, os.path.exists(path))

    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")
    c.goto("https://x.com/compose/post")
    time.sleep(6)
    if not wait_editor(c):
        c.shot("20-noeditor.png")
        raise SystemExit("no editor")

    obj = c.send(
        "Runtime.evaluate", expression="document.querySelector('[data-testid=\"fileInput\"]')"
    )["result"]["objectId"]
    c.send("DOM.setFileInputFiles", files=[path], objectId=obj)
    print("[set] file attached, waiting")

    ready = False
    for i in range(24):
        time.sleep(5)
        s = json.loads(c.js(PROBE) or "{}")
        print(f"[{i*5+5}s] att={s.get('att')} dis={s.get('dis')}")
        if s.get("att") and s.get("dis") != "true":
            ready = True
            break

    c.shot("21-attach.png")
    if not ready:
        raise SystemExit("attachment not ready")

    c.js("document.querySelector('[data-testid=\"tweetTextarea_0\"]').focus()")
    time.sleep(0.4)
    c.send("Input.insertText", text=TEXT)
    time.sleep(1.5)
    c.shot("22-ready.png")

    info = json.loads(
        c.js(
            "(()=>{const b=document.querySelector('[data-testid=\"tweetButtonInline\"]')||"
            "document.querySelector('[data-testid=\"tweetButton\"]');"
            "const r=b.getBoundingClientRect();"
            "return JSON.stringify({x:r.x+r.width/2,y:r.y+r.height/2,dis:b.getAttribute('aria-disabled')})})()"
        )
    )
    print("[button]", info)

    if not post:
        print("[dry] ready, not clicked")
        return

    for t in ("mousePressed", "mouseReleased"):
        c.send("Input.dispatchMouseEvent", type=t, x=info["x"], y=info["y"], button="left", clickCount=1)
    print("[post] clicked")
    time.sleep(10)
    c.shot("23-after.png")
    print("[url]", c.js("location.href"))


if __name__ == "__main__":
    main()
