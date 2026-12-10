#!/usr/bin/env python3
"""等当前 X 发布框里的视频传完，然后点发布。"""
import json
import sys
import time

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
from x_web_post import CDP  # noqa: E402


def btn_state(c):
    raw = c.js(
        """(() => {
            const b = document.querySelector('[data-testid="tweetButtonInline"]')
                   || document.querySelector('[data-testid="tweetButton"]');
            if (!b) return null;
            const r = b.getBoundingClientRect();
            return JSON.stringify({x:r.x+r.width/2, y:r.y+r.height/2, dis:b.getAttribute('aria-disabled'), txt:b.innerText});
        })()"""
    )
    return json.loads(raw) if raw else None


def main():
    post = "--post" in sys.argv
    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")

    print("[wait] 等上传完成…")
    info = None
    for i in range(100):
        time.sleep(3)
        info = btn_state(c)
        if info and info.get("dis") != "true":
            print(f"[ok] 按钮可用（{i*3}s）: {info.get('txt')}")
            break
        if i % 5 == 0:
            print(f"[wait] {i*3}s still disabled")
    if not info or info.get("dis") == "true":
        c.shot("07-stuck.png")
        raise SystemExit("按钮一直不可用，看 publish/shots/07-stuck.png")

    c.shot("08-ready.png")
    if not post:
        print("[dry] 已就绪，未点击。加 --post 才会真的发。")
        return

    for t in ("mousePressed", "mouseReleased"):
        c.send("Input.dispatchMouseEvent", type=t, x=info["x"], y=info["y"], button="left", clickCount=1)
    print("[post] clicked")
    time.sleep(10)
    c.shot("09-after.png")
    print("[url]", c.js("location.href"))


if __name__ == "__main__":
    main()
