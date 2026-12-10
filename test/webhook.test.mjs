/**
 * Webhook 回归测试（不需要 Cloudflare，不需要联网）
 * 运行：node test/webhook.test.mjs
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, '..', 'worker.js');
const tmp = path.join(os.tmpdir(), `deadlab-worker-${process.pid}.mjs`);
fs.copyFileSync(src, tmp);
const { default: worker } = await import(pathToFileURL(tmp).href);

const licenses = [];
let lastMail = null;
globalThis.fetch = async (url, opts) => {
  lastMail = { url: String(url), body: JSON.parse(opts.body) };
  return { ok: true, json: async () => ({ id: 'mail_1' }) };
};

function db() {
  return {
    prepare(sql) {
      return {
        bind(...a) {
          return {
            async first() {
              if (/FROM licenses WHERE order_id/.test(sql)) {
                const row = licenses.find((l) => l.order_id === a[0]);
                return row ? { code: row.code, plan: row.plan } : null;
              }
              return null;
            },
            async run() {
              if (/INSERT INTO licenses/.test(sql)) {
                licenses.push({ code: a[0], plan: a[1], max_uses: a[2], order_id: a[3], buyer_email: a[4] });
              }
              return { meta: { changes: 1 } };
            },
            async all() {
              return { results: [] };
            },
          };
        },
      };
    },
  };
}

const baseEnv = (extra = {}) => ({
  DB: db(),
  WEBHOOK_SECRET: 's3cret',
  SITE_URL: 'https://pingguye.cn/deadlab',
  ...extra,
});

async function post(body, secret = 's3cret', e = baseEnv()) {
  const req = new Request('https://w.dev/api/webhook/pay', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Webhook-Secret': secret },
    body: JSON.stringify(body),
  });
  const res = await worker.fetch(req, e);
  return { status: res.status, json: await res.json() };
}

const out = [];
const t = (name, cond, extra = '') => out.push(`${cond ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);

let r = await post({ order_id: 'o1', email: 'buyer@example.com', amount: 9.9, title: '单次报告' });
t('generic 9.9 → RPT/single', r.json.ok && /^RPT-/.test(r.json.code) && r.json.plan === 'single');

r = await post({ order_id: 'o1', email: 'buyer@example.com', amount: 9.9 });
t('duplicate order → same code', r.json.duplicated === true && r.json.code === licenses[0].code);

r = await post({ order_id: 'o2', amount: 99 });
t('99 → ANN/pro', r.json.plan === 'pro' && /^ANN-/.test(r.json.code));

r = await post({ order_id: 'o3', amount: 1999 });
t('1999 → TEAM/team', r.json.plan === 'team' && /^TEAM-/.test(r.json.code));

r = await post({ data: { order: { out_trade_no: 'o4', remark: 'buyer2@example.com', total_amount: '9.90' } } });
t('afdian shape → ec 200', r.json.ec === 200 && r.json.em === '');
t('afdian code stored with email', licenses.some((l) => l.order_id === 'o4' && l.buyer_email === 'buyer2@example.com'));

r = await post({ order_id: 'o5', amount: 9.9 }, 'wrong');
t('wrong secret → 401', r.status === 401);

lastMail = null;
r = await post({ order_id: 'o6', email: 'buyer3@example.com', amount: 99 }, 's3cret', baseEnv({ RESEND_API_KEY: 'k' }));
t(
  'email sent with code',
  !!lastMail && lastMail.url.includes('resend.com') && lastMail.body.to[0] === 'buyer3@example.com' && lastMail.body.html.includes(r.json.code)
);
t('mailed flag true', r.json.mailed === true);

lastMail = null;
r = await post({ order_id: 'o7', amount: 9.9 }, 's3cret', baseEnv({ RESEND_API_KEY: 'k' }));
t('no email → no mail, code returned', lastMail === null && !!r.json.code && r.json.mailed === false);

console.log(out.join('\n'));
const passed = out.filter((x) => x.startsWith('PASS')).length;
console.log(`\n${passed}/${out.length} passed`);
fs.rmSync(tmp, { force: true });
process.exit(passed === out.length ? 0 : 1);
