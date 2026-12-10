# Worker 部署（5 步，约 10 分钟）

> 前提：`worker.js` + `schema.sql` 已就绪；站点仍由 nginx 提供，Worker 只做 API。

## 0. 登录

```bash
npx wrangler login
```

## 1. 建库

```bash
npx wrangler d1 create deadlab-db
```

把输出里的 `database_id` 填进 `wrangler.toml`，替换 `REPLACE_WITH_YOUR_D1_DATABASE_ID`。

## 2. 建表 + 灌卡密

```bash
npx wrangler d1 execute deadlab-db --remote --file=schema.sql
npx wrangler d1 execute deadlab-db --remote --file=seed-licenses.sql
```

`seed-licenses.sql` 含明文卡密，**已在 .gitignore 里，别提交**。

## 3. 设密钥

```bash
npx wrangler secret put JWT_SECRET        # 随便一串 32 位以上随机字符
npx wrangler secret put WEBHOOK_SECRET    # 支付回调校验用，同样随机
npx wrangler secret put CRON_SECRET       # 手动触发回访队列用
```

发邮件还需要（没有就先跳过，回访会走 dry run，不报错）：

```bash
npx wrangler secret put RESEND_API_KEY    # resend.com 的 key，免费 100 封/天
```

普通变量写在 `wrangler.toml` 的 `[vars]` 里：

```toml
[vars]
SITE_URL  = "https://pingguye.cn/deadlab"
API_URL   = "https://deadlab-sandbox.xxx.workers.dev"
MAIL_FROM = "DEADLAB <noreply@pingguye.cn>"
```

`MAIL_FROM` 的域名必须在 Resend 里验证过，否则发不出去。

## 4. 部署

```bash
npx wrangler deploy
```

输出类似：

```
https://deadlab-sandbox.<你的子域>.workers.dev
```

`wrangler.toml` 里已配 `[triggers] crons = ["0 1 * * *"]`，部署后每天 UTC 01:00（北京时间 09:00）
自动跑一次回访队列。

手动触发（可先 dry run 看有没有待发）：

```bash
curl "https://deadlab-sandbox.xxx.workers.dev/api/cron/reminders?secret=$CRON_SECRET&dry=1"
curl "https://deadlab-sandbox.xxx.workers.dev/api/cron/reminders?secret=$CRON_SECRET"
```

## 5. 接前端

打开 `index.html`，找到：

```html
<script>window.DL_API = '';</script>
```

填成：

```html
<script>window.DL_API = 'https://deadlab-sandbox.<你的子域>.workers.dev';</script>
```

重新上传 `index.html` 到服务器即可。临时验证也可以不改文件，用 `?api=` 参数：

```
https://pingguye.cn/deadlab/?api=https://deadlab-sandbox.xxx.workers.dev
```

## 验证

```bash
curl https://deadlab-sandbox.xxx.workers.dev/api/health
# {"ok":true,"service":"deadlab","ts":...}

curl -X POST https://deadlab-sandbox.xxx.workers.dev/api/verify \
  -H "Content-Type: application/json" \
  -d '{"code":"RPT-QGG9-QYXJ","device_id":"test-1"}'
# {"ok":true,"plan":"single","token":"...","remaining":0}
```

再跑一次同样的命令，`remaining` 应该还是 0 且不报错（同设备重复激活不扣次数）。
换一个 `device_id` 再跑，应该返回 `reason:"limit"`（单次卡只能一台设备）。

## 支付自动发码

在支付平台填 webhook 地址：

```
https://deadlab-sandbox.xxx.workers.dev/api/webhook/pay?secret=<WEBHOOK_SECRET>
```

也可以把 secret 放 header：`X-Webhook-Secret: <WEBHOOK_SECRET>`。

**支持三种形状**：

| 平台 | 订单号 | 邮箱 | 金额 |
|---|---|---|---|
| 面包多 / 通用 | `order_id` / `out_trade_no` / `id` | `email` / `buyer_email` | `amount` / `price` / `total_amount` |
| 爱发电 | `data.order.out_trade_no` | `remark` 里写的邮箱 | `data.order.total_amount` |
| Stripe（自定义） | `order_id` | `email` | `amount`（超过 5000 自动当分处理） |

**档位判定**（按顺序）：

1. 显式 `plan` 字段（`single` / `pro` / `team`）
2. 标题关键词：工作坊/团队 → team；年卡/会员 → pro；单次/报告 → single
3. 金额：≥1000 → team，≥50 → pro，>0 → single

**行为**：

- 同一 `order_id` 重复回调 → 返回同一张卡密，不重复发信
- 有邮箱且配了 `RESEND_API_KEY` → 直接发码（含一键激活链接）
- 没邮箱 → 响应里带 `code`，你手动转发给买家
- 爱发电会收到 `{"ec":200,"em":""}`

**自测**：

```bash
curl -X POST "https://deadlab-sandbox.xxx.workers.dev/api/webhook/pay?secret=$WEBHOOK_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"order_id":"test-001","email":"me@example.com","amount":9.9,"title":"单次报告"}'
```

**注意**：爱发电不提供买家邮箱，所以要在商品页写「付款备注填邮箱」。
`remark` 里是合法邮箱时会被自动识别。

回归测试（改 webhook 前后都跑一次）：

```bash
node test/webhook.test.mjs
```

## 埋点
前端已接四个事件：`cast` / `result` / `paywall_open` / `activate_success`。
查最近 7 天：

```bash
npx wrangler d1 execute deadlab-db --remote \
  --command="SELECT name, COUNT(*) c FROM events WHERE created_at > (strftime('%s','now')-7*86400)*1000 GROUP BY name ORDER BY c DESC"
```

## 前端行为

- `index.html` 和 `report.html` 都已接入同一套授权。
- 配了 API：先走后端校验；`not_found` 才回退本地哈希（过渡期兼容老卡密）。
- 没配 API：和以前一样，纯本地哈希校验。
- 后端返回 `limit` / `expired`：直接拒绝，不回退。
- 埋点：`cast` / `result` / `paywall_open` / `activate_success` / `report_open` / `report_print`。
- `report.html?code=XXX` 会在 600ms 后自动尝试解锁，适合把带码的链接直接发给买家。

## 业务接口（案例 / 诊断）

| 接口 | 作用 |
|---|---|
| POST /api/case/submit | 案例投稿，写 case_submissions，同设备 1 小时限一次 |
| GET /api/case/list?secret= | 查看待审投稿（secret 用 CRON_SECRET） |
| POST /api/diagnose/request | 诊断预约，写 diagnosis_requests |
| GET /api/diagnose/list?secret= | 查看预约（含联系方式） |

查预约：

```bash
curl "https://deadlab-sandbox.xxx.workers.dev/api/diagnose/list?secret="
```
