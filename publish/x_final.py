#!/usr/bin/env python3
"""最终流程：挂视频 → 等附件就绪 → 填文字 → 等按钮可用 → （--post 才）点击发布。"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from x_web_post import CDP, TEXT  # noqa: E402

PATH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else os.path.join(
    os.environ.get("TEMP", ""), "dl_vote720.mp4"
)
POST = "--post" in sys.argv

BTN = (
    "(()=>{const b=document.querySelector('[data-testid=\"tweetButtonInline\"]')||"
    "document.querySelector('[data-testid=\"tweetButton\"]');if(!b)return null;"
    "const r=b.getBoundingClientRect();"
    "return JSON.stringify({x:r.x+r.width/2,y:r.y+r.height/2,dis:b.getAttribute('aria-disabled'),txt:(b.innerText||'').trim()})})()"
)
ATT = "!!document.querySelector('[data-testid=\"attachments\"]')"


def main():
    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")

    c.goto("https://x.com/compose/post")
    time.sleep(6)
    for _ in range(30):
        if c.js("!!document.querySelector('[data-testid=\"tweetTextarea_0\"]')"):
            break
        time.sleep(2)
    else:
        raise SystemExit("no editor")

    c.js("document.querySelector('[data-testid=\"tweetTextarea_0\"]').focus()")
    time.sleep(0.5)
    c.send("Input.insertText", text=TEXT)
    time.sleep(2)
    print("[text] inserted", len(TEXT))

    obj = c.send("Runtime.evaluate", expression="document.querySelector('[data-testid=\"fileInput\"]')")["result"]["objectId"]
    c.send("DOM.setFileInputFiles", files=[PATH], objectId=obj)
    print("[attach]", PATH)

    for i in range(30):
        time.sleep(5)
        if c.js(ATT):
            print(f"[att ok] {i*5+5}s")
            break
    else:
        c.shot("30-noatt.png")
        raise SystemExit("attachment never appeared")

    info = None
    for i in range(30):
        raw = c.js(BTN)
        info = json.loads(raw) if raw else None
        if info and info.get("dis") != "true":
            print(f"[ready] {i*5}s", info)
            break
        time.sleep(5)
    else:
        c.shot("31-stuck.png")
        print("[stuck]", info)
        raise SystemExit("button never enabled")

    c.shot("32-ready.png")
    if not POST:
        print("[dry] ready, not clicked")
        return

    for t in ("mousePressed", "mouseReleased"):
        c.send("Input.dispatchMouseEvent", type=t, x=info["x"], y=info["y"], button="left", clickCount=1)
    print("[post] clicked")
    time.sleep(12)
    c.shot("33-after.png")
    print("[url]", c.js("location.href"))


if __name__ == "__main__":
    main()
