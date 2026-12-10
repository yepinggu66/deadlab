#!/usr/bin/env python3
"""YouTube Studio 上传：挂文件 → 填标题描述 → 走完向导（--post 才发布）。"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from x_web_post import CDP  # noqa: E402

VIDEO = os.path.join(os.environ.get("TEMP", ""), "dl_vote720.mp4")
CHANNEL = "UCiCTgDuw6giBdoYZJ2Y9PsQ"

TITLE = "We Predicted Our Own Startup's Death (28% Survival) — Rate This Product"
DESC = (
    "We built a pre-mortem tool: 6 variables, 5,000 Monte Carlo runs, 24 months. "
    "Then we ran it on itself.\n\n"
    "Result: 28% survival at 12 months. Median death: month 7. Top cause: nobody needs it (37%).\n\n"
    "A) Someone will actually pay for this\nB) Nobody needs it — it's a fun toy\n\n"
    "Vote in the comments (A or B) and tell me why.\n\n"
    "Try it free: https://pingguye.cn/deadlab/en.html\n"
    "Ten dead products: https://pingguye.cn/deadlab/dead.html\n\n"
    "#buildinpublic #indiehackers #startup"
)


def wait_for(c, expr, limit=40, step=2):
    for i in range(limit):
        if c.js(expr):
            return True
        time.sleep(step)
    return False


def main():
    post = "--post" in sys.argv
    print("[video]", VIDEO, os.path.exists(VIDEO))

    c = CDP()
    c.send("Page.enable")
    c.send("Runtime.enable")

    c.goto(f"https://studio.youtube.com/channel/{CHANNEL}/videos")
    time.sleep(10)

    # 打开「创建 → 上传视频」菜单
    clicked = c.js(
        "(()=>{const bs=[...document.querySelectorAll('ytcp-button,button')];"
        "const b=bs.find(x=>/创建|Create/.test(x.innerText||''));"
        "if(!b)return false;b.click();return true})()"
    )
    print("[create]", clicked)
    time.sleep(3)
    c.shot("51-menu.png")

    clicked = c.js(
        "(()=>{const it=[...document.querySelectorAll('tp-yt-paper-item,ytcp-ve')];"
        "const t=it.find(x=>/上传视频|Upload video/.test(x.innerText||''));"
        "if(!t)return false;t.click();return true})()"
    )
    print("[upload item]", clicked)
    time.sleep(8)
    c.shot("52-dialog.png")

    if not wait_for(c, "!!document.querySelector('input[type=file]')", 30):
        c.shot("53-nofile.png")
        raise SystemExit("找不到上传入口")

    obj = c.send("Runtime.evaluate", expression="document.querySelector('input[type=file]')")["result"]["objectId"]
    c.send("DOM.setFileInputFiles", files=[VIDEO], objectId=obj)
    print("[attach] set, waiting for details dialog")
    time.sleep(20)
    c.shot("52-details.png")

    # 标题
    ok = wait_for(c, "!!document.querySelector('#textbox')", 30)
    print("[dialog]", ok)
    if not ok:
        c.shot("53-nodialog.png")
        raise SystemExit("详情对话框没出现")

    # 标题输入：第一个 #textbox
    c.js("document.querySelector('#textbox').click()")
    time.sleep(0.5)
    c.js("document.querySelector('#textbox').innerText = ''")
    c.send("Input.insertText", text=TITLE)
    time.sleep(1)

    # 描述：通常是第二个 #textbox
    c.js(
        "(()=>{const t=document.querySelectorAll('#textbox');"
        "if(t[1]){t[1].click();t[1].innerText='';}return t.length})()"
    )
    time.sleep(0.5)
    c.send("Input.insertText", text=DESC)
    time.sleep(1.5)
    c.shot("54-filled.png")

    # 受众：不是面向儿童（必填，否则下一步被卡住）
    kids = c.js(
        "(()=>{const r=document.querySelector('tp-yt-paper-radio-button[name=\"VIDEO_MADE_FOR_KIDS_NOT_MFK\"]');"
        "if(r){r.click();return 'by-name'}"
        "const all=[...document.querySelectorAll('tp-yt-paper-radio-button')];"
        "const t=all.find(x=>/不是面向儿童|not made for kids/i.test(x.innerText||''));"
        "if(t){t.click();return 'by-text'}return false})()"
    )
    print("[kids]", kids)
    time.sleep(2)
    c.shot("545-kids.png")

    # 走 Next ×3
    for i in range(3):
        clicked = c.js(
            "(()=>{const b=document.querySelector('#next-button');"
            "if(!b)return false;b.click();return true})()"
        )
        print(f"[next {i+1}]", clicked)
        time.sleep(4)
        c.shot(f"55-step{i+1}.png")

    # 公开
    c.js(
        "(()=>{const r=document.querySelector('tp-yt-paper-radio-button[name=\"PUBLIC\"]');"
        "if(r){r.click();return true}return false})()"
    )
    time.sleep(2)
    c.shot("56-public.png")

    if not post:
        print("[dry] ready, not published")
        return

    done = c.js(
        "(()=>{const b=document.querySelector('#done-button');if(!b)return false;b.click();return true})()"
    )
    print("[publish]", done)
    time.sleep(20)
    c.shot("57-after.png")
    print("[url]", c.js("location.href"))


if __name__ == "__main__":
    main()
