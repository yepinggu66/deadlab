#!/usr/bin/env python3
"""
DEADLAB · YouTube 上传脚本（零依赖，标准库实现 resumable upload）

用法：
    python publish/yt_publish.py --dry-run
    python publish/yt_publish.py

.publish.env 里需要：
    YT_CLIENT_ID=...
    YT_CLIENT_SECRET=...
    YT_REFRESH_TOKEN=...      # 用 publish/get_yt_token.py 生成
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO = os.path.join(ROOT, "video", "deadlab_vote.mp4")

TITLE = "We Predicted Our Own Startup's Death (28% Survival) — Rate This Product"

DESCRIPTION = """We built a pre-mortem tool: 6 variables, 5,000 Monte Carlo runs, 24 months. Then we ran it on itself.

Result: 28% survival at 12 months. Median death: month 7. Top cause: "nobody needs it" (37%).

So the question is simple, and public:

A) Someone will actually pay for this
B) Nobody needs it — it's a fun toy

Vote in the comments (A or B) and tell me why.

Try it free: https://pingguye.cn/deadlab/en.html
Paid 90-min diagnosis: https://pingguye.cn/deadlab/en.html#diagnosis
Ten dead products: https://pingguye.cn/deadlab/dead.html

0:00 We ran it on ourselves
0:06 28% — the number
0:17 Why we stopped selling a dashboard
0:25 The question: A or B
0:34 Your call

#buildinpublic #indiehackers #startup #premortem"""

TAGS = ["pre-mortem", "startup failure", "indie hacker", "build in public", "product validation"]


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


def need(name):
    v = os.environ.get(name, "").strip()
    if not v:
        raise SystemExit(f"[yt] 缺少环境变量 {name}")
    return v


def access_token():
    data = urllib.parse.urlencode(
        {
            "client_id": need("YT_CLIENT_ID"),
            "client_secret": need("YT_CLIENT_SECRET"),
            "refresh_token": need("YT_REFRESH_TOKEN"),
            "grant_type": "refresh_token",
        }
    ).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())["access_token"]
    except urllib.error.HTTPError as e:
        raise SystemExit("[yt] 换 token 失败：" + e.read().decode(errors="replace"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    args = ap.parse_args()

    load_env()
    if args.dry_run:
        print("[yt] dry-run")
        print("    video :", VIDEO, os.path.exists(VIDEO))
        print("    title :", TITLE)
        print("    privacy:", args.privacy)
        print("    desc  :", len(DESCRIPTION), "chars")
        return

    if not os.path.exists(VIDEO):
        raise SystemExit(f"[yt] 找不到视频：{VIDEO}")

    token = access_token()
    size = os.path.getsize(VIDEO)
    meta = {
        "snippet": {
            "title": TITLE,
            "description": DESCRIPTION,
            "tags": TAGS,
            "categoryId": "28",
            "defaultLanguage": "en",
        },
        "status": {"privacyStatus": args.privacy, "selfDeclaredMadeForKids": False},
    }

    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            location = r.headers["location"]
    except urllib.error.HTTPError as e:
        raise SystemExit("[yt] 初始化上传失败：" + e.read().decode(errors="replace"))

    print(f"[yt] upload url ok, size {size/1024/1024:.2f} MB")
    with open(VIDEO, "rb") as f:
        body = f.read()
    put = urllib.request.Request(
        location,
        data=body,
        headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(put, timeout=300) as r:
            res = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise SystemExit("[yt] 上传失败：" + e.read().decode(errors="replace"))

    vid = res.get("id")
    print(f"[yt] uploaded: https://youtu.be/{vid}")
    print(f"[yt] studio:   https://studio.youtube.com/video/{vid}/edit")


if __name__ == "__main__":
    main()
