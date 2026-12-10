# 不再手动点发布：X + YouTube 自动发布

三个脚本，零第三方依赖（只用 Python 标准库）。

| 文件 | 作用 |
|---|---|
| `x_publish.py` | 传视频到 X，发推文；`--reply` 发带链接的回复 |
| `yt_publish.py` | 上传到 YouTube（resumable，断点续传） |
| `get_yt_token.py` | 一次性拿 YouTube 的 refresh_token |

密钥统一放在项目根目录 `.publish.env`（已 gitignore）。

---

## 一、X（约 10 分钟，一次性）

1. 打开 https://developer.x.com/en/portal/dashboard
2. 建一个 Project → 建一个 App
3. App 的 **User authentication settings** 里：
   - Permissions：**Read and write**
   - Type of App：**Web App / Automated App**
   - Callback URL：随便填 `https://localhost/`
4. 到 **Keys and tokens**：
   - `API Key` / `API Key Secret` → `X_API_KEY` / `X_API_SECRET`
   - `Access Token` / `Access Token Secret` → `X_ACCESS_TOKEN` / `X_ACCESS_SECRET`
     （**必须在这一步生成，且权限已经是 Read and write**；如果先生成了再改权限，要重新生成）

填进 `.publish.env` 后：

```bash
python publish/x_publish.py --dry-run
python publish/x_publish.py
```

成功后终端会打印 `https://x.com/i/status/...`。

---

## 二、YouTube（约 15 分钟，一次性）

1. https://console.cloud.google.com/ → 新建项目
2. 「API 和服务」→ 启用 **YouTube Data API v3**
3. 「OAuth 同意屏幕」→ 外部 → 填应用名，测试用户里加上你自己的邮箱
4. 「凭据」→ 创建 OAuth 客户端 ID → 类型 **桌面应用**
   - 把 `http://127.0.0.1:8765/` 加进「已获授权的重定向 URI」
5. 填 `.publish.env` 里的 `YT_CLIENT_ID` / `YT_CLIENT_SECRET`
6. 跑一次拿 token：

```bash
python publish/get_yt_token.py
```

浏览器授权后，终端会打印 `YT_REFRESH_TOKEN=...`，粘进 `.publish.env`。

7. 上传：

```bash
python publish/yt_publish.py --dry-run
python publish/yt_publish.py
# 想先传成不公开：python publish/yt_publish.py --privacy unlisted
```

---

## 三、一个必须知道的上限

**X 的 API 不支持创建投票（poll）。** 官方接口从来没有这个字段，第三方工具也做不了。

所以流程是：

1. 脚本发**视频推文**（正文里已经有 A / B 两个选项）
2. 你手动用网页版回一条**投票**，20 秒：复制 `A: Someone will actually pay for this` / `B: Nobody needs it`

或者干脆不要原生投票，让评论区回复 A/B —— 回复量对推文权重更有利。

---

## 四、检查清单

```bash
python publish/x_publish.py --dry-run
python publish/yt_publish.py --dry-run
```

两个 dry-run 都通过，再去掉 `--dry-run`。
