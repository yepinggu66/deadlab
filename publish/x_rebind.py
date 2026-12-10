#!/usr/bin/env python3
"""在现有发布框上重新挂文件，并补发 change 事件（React 有时收不到）。"""
import sys
import time

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
from x_web_post import CDP, VIDEO  # noqa: E402


def state(c):
    return c.js(
        """(() => {
            const p = document.querySelector('[role="progressbar"]');
            const b = document.querySelector('[data-testid="tweetButtonInline"]') ||
                      document.querySelector('[data-testid="tweetButton"]');
            const v = document.querySelector('[data-testid="attachments"] video');
            return JSON.stringify({
                prog: p ? p.getAttribute('aria-valuenow') : null,
                dis: b ? b.getAttribute('aria-disabled') : null,
                hasVideo: !!v,
                att: !!document.querySelector('[data-testid="attachments"]')
            });
        })()"""
    )


def main():
    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")
    print("[before]", state(c))

    obj = c.send("Runtime.evaluate", expression="document.querySelector('input[type=file]')")["result"]["objectId"]
    c.send("DOM.setFileInputFiles", files=[VIDEO], objectId=obj)
    time.sleep(1)
    c.js(
        """(() => {
            const i = document.querySelector('input[type=file]');
            i.dispatchEvent(new Event('input', {bubbles:true}));
            i.dispatchEvent(new Event('change', {bubbles:true}));
            return true;
        })()"""
    )
    print("[file]", VIDEO)

    for i in range(12):
        time.sleep(10)
        print(f"[{i*10+10}s]", state(c))
        if '"dis":"false"' in (state(c) or ""):
            print("[ok] ready")
            break

    c.shot("11-after-change.png")


if __name__ == "__main__":
    main()
