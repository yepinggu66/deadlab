#!/usr/bin/env python3
"""
DEADLAB · X (Twitter) 发布脚本
零依赖：只用标准库（urllib + hmac）。

用法：
    python publish/x_publish.py --dry-run
    python publish/x_publish.py                 # 发视频推文
    python publish/x_publish.py --reply         # 再发一条带链接的回复

密钥放在项目根目录 .publish.env：
    X_API_KEY=...
    X_API_SECRET=...
    X_ACCESS_TOKEN=...
    X_ACCESS_SECRET=...
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import random
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO = os.path.join(ROOT, "video", "deadlab_vote.mp4")

TEXT = (
    "We built a tool that predicts how your project will die.\n\n"
    "Then we ran it on ourselves: 28% survival at 12 months. "
    "Median death, month 7. Cause: \"nobody needs it\" — 37%.\n\n"
    "So I'm asking in public, no spin:\n\n"
    "A) Someone will actually pay for this\n"
    "B) Nobody needs it. It's just fun to click.\n\n"
    "40s video. Be brutal."
)

REPLY = (
    "Try it free (no signup): https://pingguye.cn/deadlab/en.html\n"
    "Ten dead products: https://pingguye.cn/deadlab/dead.html\n\n"
    "If you voted B, tell me why in a reply — I'd rather hear it now than after six months."
)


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
        raise SystemExit(f"[x] 缺少环境变量 {name}，请在 .publish.env 里配置")
    return v


def pct(s):
    return urllib.parse.quote(str(s), safe="~")


def oauth_header(method, url, params, keys):
    oauth = {
        "oauth_consumer_key": keys["key"],
        "oauth_nonce": base64.b16encode(os.urandom(8)).decode().lower(),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": keys["token"],
        "oauth_version": "1.0",
    }
    all_params = dict(params)
    all_params.update(oauth)
    pairs = sorted((pct(k), pct(v)) for k, v in all_params.items())
    param_str = "&".join(f"{k}={v}" for k, v in pairs)
    base = "&".join([method.upper(), pct(url), pct(param_str)])
    signing_key = f"{pct(keys['secret'])}&{pct(keys['token_secret'])}"
    sig = base64.b64encode(
        hmac.new(signing_key.encode(), base.encode(), hashlib.sha1).digest()
    ).decode()
    oauth["oauth_signature"] = sig
    return "OAuth " + ", ".join(f'{pct(k)}="{pct(v)}"' for k, v in sorted(oauth.items()))


def request(method, url, keys, body=None, headers=None, form=None, timeout=120):
    headers = dict(headers or {})
    params = {}
    data = None

    if form is not None:
        boundary = "----deadlab" + base64.b16encode(os.urandom(8)).decode()
        parts = []
        for name, value in form:
            parts.append(f"--{boundary}\r\n".encode())
            if isinstance(value, tuple):
                fn, content, ctype = value
                parts.append(
                    f'Content-Disposition: form-data; name="{name}"; filename="{fn}"\r\n'.encode()
                )
                parts.append(f"Content-Type: {ctype}\r\n\r\n".encode())
                parts.append(content + b"\r\n")
            else:
                parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
                parts.append(str(value).encode() + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"

    headers["Authorization"] = oauth_header(method, url, params, keys)

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise SystemExit(f"[x] HTTP {e.code} {url}\n{detail}")


def upload_media(keys, path):
    size = os.path.getsize(path)
    print(f"[x] uploading {os.path.basename(path)} ({size/1024/1024:.2f} MB)")
    with open(path, "rb") as f:
        content = f.read()
    if size <= 5 * 1024 * 1024:
        res = request(
            "POST",
            "https://upload.twitter.com/1.1/media/upload.json",
            keys,
            form=[("media", (os.path.basename(path), content, "video/mp4"))],
        )
        return str(res.get("media_id_string") or res.get("media_id"))

    # 大文件走分块
    init = request(
        "POST",
        "https://upload.twitter.com/1.1/media/upload.json",
        keys,
        form=[
            ("command", "INIT"),
            ("media_type", "video/mp4"),
            ("total_bytes", str(size)),
            ("media_category", "tweet_video"),
        ],
    )
    media_id = str(init["media_id_string"])
    chunk = 4 * 1024 * 1024
    for i, start in enumerate(range(0, size, chunk)):
        part = content[start:start + chunk]
        request(
            "POST",
            "https://upload.twitter.com/1.1/media/upload.json",
            keys,
            form=[
                ("command", "APPEND"),
                ("media_id", media_id),
                ("segment_index", str(i)),
                ("media", (f"blob{i}", part, "application/octet-stream")),
            ],
        )
        print(f"[x]   chunk {i+1} ok")
    request(
        "POST",
        "https://upload.twitter.com/1.1/media/upload.json",
        keys,
        form=[("command", "FINALIZE"), ("media_id", media_id)],
    )
    for _ in range(30):
        st = request(
            "GET",
            "https://upload.twitter.com/1.1/media/upload.json?command=STATUS&media_id=" + media_id,
            keys,
        )
        state = (st.get("processing_info") or {}).get("state")
        if state in (None, "succeeded"):
            break
        if state == "failed":
            raise SystemExit("[x] 视频处理失败：" + json.dumps(st)[:300])
        time.sleep(3)
    return media_id


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reply", action="store_true", help="发带链接的回复")
    ap.add_argument("--reply-to", default="", help="回复哪条推文")
    args = ap.parse_args()

    load_env()

    if args.dry_run:
        print("[x] dry-run")
        print("    video:", VIDEO, os.path.exists(VIDEO))
        for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET"):
            v = os.environ.get(k, "")
            print(f"    {k}: {'set (' + v[:6] + '…)' if v else 'MISSING'}")
        print("    text :\n" + TEXT)
        if args.reply:
            print("    reply:\n" + REPLY)
        return

    keys = {
        "key": need("X_API_KEY"),
        "secret": need("X_API_SECRET"),
        "token": need("X_ACCESS_TOKEN"),
        "token_secret": need("X_ACCESS_SECRET"),
    }

    if args.reply:
        body = {"text": REPLY}
        if args.reply_to:
            body["reply"] = {"in_reply_to_tweet_id": args.reply_to}
        res = request("POST", "https://api.twitter.com/2/tweets", keys, body=body)
        tid = res["data"]["id"]
        print(f"[x] reply posted: https://x.com/i/status/{tid}")
        return

    if not os.path.exists(VIDEO):
        raise SystemExit(f"[x] 找不到视频：{VIDEO}")

    media_id = upload_media(keys, VIDEO)
    print(f"[x] media_id={media_id}")
    res = request(
        "POST",
        "https://api.twitter.com/2/tweets",
        keys,
        body={"text": TEXT, "media": {"media_ids": [media_id]}},
    )
    tid = res["data"]["id"]
    print(f"[x] posted: https://x.com/i/status/{tid}")
    print(f"[x] 回复用：python publish/x_publish.py --reply --reply-to {tid}")


if __name__ == "__main__":
    main()
