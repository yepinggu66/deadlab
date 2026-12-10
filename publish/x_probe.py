#!/usr/bin/env python3
"""诊断：发布框里视频为什么一直传不完。"""
import json
import sys
import time

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
from x_web_post import CDP  # noqa: E402


def main():
    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")

    print("[net]", c.js("navigator.onLine"))
    print("[ua]", (c.js("navigator.userAgent") or "")[:60])

    # 页面上下文里探测上传域名可达性
    probe = c.js(
        """(async () => {
            const urls = ['https://upload.twitter.com/1.1/media/upload.json',
                          'https://api.x.com/2/tweets'];
            const out = [];
            for (const u of urls) {
                const t0 = performance.now();
                try {
                    const r = await fetch(u, {method:'HEAD', mode:'no-cors', cache:'no-store'});
                    out.push(u + ' -> ' + r.type + ' ' + Math.round(performance.now()-t0) + 'ms');
                } catch (e) {
                    out.push(u + ' -> ERR ' + e.message);
                }
            }
            return out.join(' | ');
        })()"""
    )
    print("[probe]", probe)

    for i in range(12):
        txt = c.js(
            """(() => {
                const d = document.querySelector('[data-testid="attachments"]');
                const p = document.querySelector('[role="progressbar"]');
                const t = document.querySelector('[data-testid="tweetTextarea_0"]');
                return JSON.stringify({att: d ? d.innerText.slice(0,120) : null,
                                       prog: p ? p.getAttribute('aria-valuenow') : null,
                                       text: t ? t.innerText.length : 0});
            })()"""
        )
        print(f"[{i*15}s]", txt)
        time.sleep(15)

    c.shot("10-probe.png")


if __name__ == "__main__":
    main()
