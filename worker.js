/* DEADLAB Commercial Backend — Cloudflare Worker + D1 */
export default {
  async scheduled(controller, env, ctx) {
    ctx.waitUntil(runReminders(env, false));
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    const cors = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-Webhook-Secret',
    };
    if (request.method === 'OPTIONS') return new Response(null, { headers: cors });

    const json = (data, status = 200) =>
      new Response(JSON.stringify(data), {
        status,
        headers: { ...cors, 'Content-Type': 'application/json;charset=UTF-8' },
      });

    try {
      // 0. Health check
      if (path === '/api/health') {
        return json({ ok: true, service: 'deadlab', ts: Date.now() });
      }

      // 0.1 Funnel event（不含个人信息）
      if (path === '/api/event' && request.method === 'POST') {
        const body = await request.json().catch(() => ({}));
        const name = String(body.name || '').slice(0, 40);
        if (!name) return json({ ok: false, error: 'Missing name' }, 400);
        await env.DB.prepare(
          'INSERT INTO events (name, device_id, path, meta_json, created_at) VALUES (?, ?, ?, ?, ?)'
        )
          .bind(
            name,
            String(body.device_id || '').slice(0, 64),
            String(body.path || '').slice(0, 120),
            JSON.stringify(body.meta || {}).slice(0, 800),
            Date.now()
          )
          .run();
        return json({ ok: true });
      }

      // 1. License Verification (Replaces public codes.json)
      if (path === '/api/verify' && request.method === 'POST') {
        const { code, device_id, email } = await request.json();
        const cleanCode = (code || '').trim().toUpperCase();
        if (!cleanCode) return json({ ok: false, error: '请输入兑换码 / Please enter license key', reason: 'bad_request' }, 400);

        const lic = await env.DB.prepare('SELECT * FROM licenses WHERE code = ?')
          .bind(cleanCode)
          .first();

        if (!lic) return json({ ok: false, error: '兑换码不存在 / Invalid license key', reason: 'not_found' }, 404);
        if (lic.expires_at && lic.expires_at < Date.now()) {
          return json({ ok: false, error: '兑换码已过期 / License expired', reason: 'expired' }, 403);
        }

        // 同一台设备重复激活，不重复消耗次数
        const did = (device_id || 'web').slice(0, 64);
        const seen = await env.DB.prepare('SELECT 1 AS x FROM license_uses WHERE code = ? AND device_id = ?')
          .bind(cleanCode, did)
          .first();

        if (!seen) {
          const res = await env.DB.prepare(
            'UPDATE licenses SET used_count = used_count + 1 WHERE code = ? AND used_count < max_uses'
          )
            .bind(cleanCode)
            .run();

          if (!res.meta.changes) {
            return json({ ok: false, error: '该兑换码激活次数已达上限 / Activation limit reached', reason: 'limit' }, 403);
          }
          await env.DB.prepare('INSERT OR IGNORE INTO license_uses (code, device_id, first_at) VALUES (?, ?, ?)')
            .bind(cleanCode, did, Date.now())
            .run();
        }

        // 记录激活 + 排回访（同一码同一设备只排一次）
        const buyer = String(email || lic.buyer_email || '').trim().slice(0, 120);
        try {
          await env.DB.prepare(
            'INSERT OR IGNORE INTO activations (code, device_id, email, plan, activated_at) VALUES (?, ?, ?, ?, ?)'
          ).bind(cleanCode, did, buyer, lic.plan, Date.now()).run();

          if (buyer && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(buyer)) {
            const now = Date.now();
            if (lic.plan === 'single') {
              await env.DB.prepare(
                "INSERT OR IGNORE INTO reminders (code, device_id, email, kind, due_at, status) VALUES (?, ?, ?, 'expiry', ?, 'pending')"
              ).bind(cleanCode, did, buyer, now + 6 * 864e5).run();
            }
            await env.DB.prepare(
              "INSERT OR IGNORE INTO reminders (code, device_id, email, kind, due_at, status) VALUES (?, ?, ?, 'calibration', ?, 'pending')"
            ).bind(cleanCode, did, buyer, now + 90 * 864e5).run();
          }
        } catch (e) { /* 回访排期失败不影响激活 */ }

        const token = await signToken(
          { code: lic.code, plan: lic.plan, did, exp: Date.now() + 30 * 86400 * 1000 },
          env.JWT_SECRET
        );

        return json({
          ok: true,
          plan: lic.plan,
          token,
          remaining: Math.max(0, lic.max_uses - lic.used_count - (seen ? 0 : 1)),
        });
      }

      // 2. Payment Webhook（面包多 / 爱发电 / Stripe / 通用）
      if (path === '/api/webhook/pay' && request.method === 'POST') {
        const secret = request.headers.get('X-Webhook-Secret') || url.searchParams.get('secret');
        if (!env.WEBHOOK_SECRET || secret !== env.WEBHOOK_SECRET) {
          return json({ ok: false, error: 'Unauthorized' }, 401);
        }

        const body = await request.json().catch(() => ({}));
        const order = normalizeOrder(body);

        // 爱发电要求返回 ec/em，且对无关事件一律 200
        if (order.provider === 'afdian' && !order.orderId) return json({ ec: 200, em: '' });

        if (!order.orderId) return json({ ok: false, error: 'Missing order_id' }, 400);

        const existing = await env.DB.prepare('SELECT code, plan FROM licenses WHERE order_id = ?')
          .bind(order.orderId)
          .first();
        if (existing) {
          return order.provider === 'afdian'
            ? json({ ec: 200, em: '' })
            : json({ ok: true, code: existing.code, plan: existing.plan, duplicated: true });
        }

        const plan = detectPlan(order);
        const maxUses = plan === 'team' ? 5 : plan === 'pro' ? 2 : 1;
        const prefix = plan === 'team' ? 'TEAM' : plan === 'pro' ? 'ANN' : 'RPT';
        const newCode = `${prefix}-${rand4()}-${rand4()}`;

        await env.DB.prepare(
          'INSERT INTO licenses (code, plan, max_uses, used_count, order_id, buyer_email, created_at) VALUES (?, ?, ?, 0, ?, ?, ?)'
        )
          .bind(newCode, plan, maxUses, order.orderId, order.email, Date.now())
          .run();

        let mailed = false;
        if (order.email && env.RESEND_API_KEY) {
          mailed = await sendEmail(env, order.email, codeMailSubject(plan), codeMailHtml(newCode, plan, env));
        }

        if (order.provider === 'afdian') return json({ ec: 200, em: '' });

        return json({
          ok: true,
          code: newCode,
          plan,
          max_uses: maxUses,
          email: order.email || null,
          mailed,
          activate_url: (env.SITE_URL || 'https://pingguye.cn/deadlab') + '/report.html?code=' + encodeURIComponent(newCode),
        });
      }

      // 3. Cloud Project Sync (Replaces localStorage-only storage)
      if (path === '/api/projects') {
        const auth = await verifyAuthHeader(request, env.JWT_SECRET);
        if (!auth) return json({ ok: false, error: '请先激活授权码 / License activation required' }, 401);

        if (request.method === 'GET') {
          const { results } = await env.DB.prepare(
            'SELECT id, title, payload_json, updated_at FROM projects WHERE license_code = ? ORDER BY updated_at DESC LIMIT 50'
          )
            .bind(auth.code)
            .all();
          return json({
            ok: true,
            projects: results.map((r) => ({ id: r.id, title: r.title, data: JSON.parse(r.payload_json), updated_at: r.updated_at })),
          });
        }

        if (request.method === 'POST') {
          const { id, title, data } = await request.json();
          const pid = id || `prj_${randomHex(8)}`;
          await env.DB.prepare(
            `INSERT INTO projects (id, license_code, title, payload_json, updated_at)
             VALUES (?, ?, ?, ?, ?)
             ON CONFLICT(id) DO UPDATE SET title=excluded.title, payload_json=excluded.payload_json, updated_at=excluded.updated_at`
          )
            .bind(pid, auth.code, title || 'Untitled Sandbox', JSON.stringify(data), Date.now())
            .run();
          return json({ ok: true, id: pid });
        }
      }

      // 4. Team Blind Assessment: Create Room
      if (path === '/api/team/create' && request.method === 'POST') {
        const { project_name } = await request.json();
        const roomId = `rm_${randomHex(6)}`;
        const adminToken = `adm_${randomHex(12)}`;

        await env.DB.prepare(
          'INSERT INTO team_rooms (room_id, admin_token, project_name, status, created_at) VALUES (?, ?, ?, ?, ?)'
        )
          .bind(roomId, adminToken, project_name || 'Team Audit', 'open', Date.now())
          .run();

        return json({
          ok: true,
          room_id: roomId,
          admin_token: adminToken,
          invite_path: `/team.html?room=${roomId}`,
        });
      }

      // 5. Team Blind Assessment: Submit Vote
      if (path === '/api/team/submit' && request.method === 'POST') {
        const { room_id, voter_alias, role, levels, veto, note } = await request.json();
        const room = await env.DB.prepare('SELECT status FROM team_rooms WHERE room_id = ?').bind(room_id).first();
        if (!room) return json({ ok: false, error: '协作房间不存在 / Room not found' }, 404);
        if (room.status !== 'open') return json({ ok: false, error: '该评估已封盘 / Room locked' }, 403);

        await env.DB.prepare(
          'INSERT INTO team_votes (room_id, voter_alias, role, levels_json, veto_json, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)'
        )
          .bind(
            room_id,
            (voter_alias || 'Member').slice(0, 20),
            role || 'member',
            JSON.stringify(levels),
            JSON.stringify(veto || {}),
            (note || '').slice(0, 200),
            Date.now()
          )
          .run();

        return json({ ok: true });
      }

      // 6. Team Blind Assessment: Real-time Aggregation & Divergence Radar
      if (path === '/api/team/result' && request.method === 'GET') {
        const roomId = url.searchParams.get('room');
        const room = await env.DB.prepare('SELECT room_id, project_name, status FROM team_rooms WHERE room_id = ?')
          .bind(roomId)
          .first();
        if (!room) return json({ ok: false, error: 'Room not found' }, 404);

        const { results } = await env.DB.prepare(
          'SELECT voter_alias, role, levels_json, veto_json, note, created_at FROM team_votes WHERE room_id = ? ORDER BY created_at ASC'
        )
          .bind(roomId)
          .all();

        const keys = ['need', 'cap', 'econ', 'dist', 'dep', 'stam'];
        const votes = results.map((r) => ({
          alias: r.voter_alias,
          role: r.role,
          levels: JSON.parse(r.levels_json),
          veto: JSON.parse(r.veto_json),
          note: r.note,
        }));

        const avgLevels = {};
        const divergences = [];
        if (votes.length > 0) {
          for (const k of keys) {
            const vals = votes.map((v) => Number(v.levels[k] ?? 1));
            const mean = vals.reduce((a, b) => a + b, 0) / vals.length;
            const min = Math.min(...vals);
            const max = Math.max(...vals);
            avgLevels[k] = Math.round(mean - 0.1);
            if (max - min >= 2) {
              divergences.push({ key: k, min, max, spread: max - min });
            }
          }
        }

        return json({
          ok: true,
          room,
          count: votes.length,
          avgLevels,
          divergences,
          votes,
        });
      }

      // 7. 回访：手动触发 / 定时触发共用；未配 RESEND_API_KEY 时只返回待发列表（dry run）
      if (path === '/api/cron/reminders') {
        const secret = url.searchParams.get('secret') || '';
        if (!env.CRON_SECRET || secret !== env.CRON_SECRET) {
          return json({ ok: false, error: 'Unauthorized' }, 401);
        }
        const dry = url.searchParams.get('dry') === '1';
        const result = await runReminders(env, dry);
        return json({ ok: true, ...result });
      }

      // 8. 退订
      if (path === '/api/unsubscribe') {
        const c = (url.searchParams.get('c') || '').toUpperCase();
        const d = url.searchParams.get('d') || '';
        if (!c || !d) return json({ ok: false, error: 'bad params' }, 400);
        await env.DB.prepare("UPDATE reminders SET status = 'cancelled' WHERE code = ? AND device_id = ?")
          .bind(c, d)
          .run();
        return new Response('已退订 / Unsubscribed', { headers: { ...cors, 'Content-Type': 'text/plain;charset=UTF-8' } });
      }

      // 9. 案例征集
      if (path === '/api/case/submit' && request.method === 'POST') {
        const b = await request.json().catch(() => ({}));
        const clean = (s, n) => String(s || '').trim().slice(0, n);

        const summary = clean(b.summary, 400);
        const lesson = clean(b.lesson, 600);
        if (summary.length < 10) return json({ ok: false, error: '先用一句话说清它是什么（至少 10 个字）' }, 400);
        if (!b.consent) return json({ ok: false, error: '需要同意我们使用这份复盘' }, 400);

        const did = clean(b.device_id, 64) || 'anon';
        const last = await env.DB.prepare(
          'SELECT created_at FROM case_submissions WHERE device_id = ? ORDER BY created_at DESC LIMIT 1'
        ).bind(did).first();
        if (last && Date.now() - last.created_at < 3600e3) {
          return json({ ok: false, error: '一小时只能提交一次，改好了再来' }, 429);
        }

        const id = 'c_' + randomHex(10);
        await env.DB.prepare(
          `INSERT INTO case_submissions
           (id, title, summary, started, ended, outcome, cause, weak_yao, lesson, visibility, contact, device_id, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)`
        ).bind(
          id,
          clean(b.title, 60),
          summary,
          clean(b.started, 20),
          clean(b.ended, 20),
          clean(b.outcome, 20),
          clean(b.cause, 20),
          clean(b.weak_yao, 20),
          lesson,
          clean(b.visibility, 20) || 'anon',
          clean(b.contact, 120),
          did,
          Date.now()
        ).run();

        return json({ ok: true, id });
      }

      // 10. 案例列表（管理员）
      if (path === '/api/case/list') {
        const secret = url.searchParams.get('secret') || '';
        if (!env.CRON_SECRET || secret !== env.CRON_SECRET) return json({ ok: false, error: 'Unauthorized' }, 401);
        const { results } = await env.DB.prepare(
          "SELECT id, title, summary, outcome, cause, visibility, contact, created_at FROM case_submissions WHERE status = 'pending' ORDER BY created_at DESC LIMIT 100"
        ).all();
        return json({ ok: true, count: results.length, items: results });
      }

      // 11. 单人深度诊断预约
      if (path === '/api/diagnose/request' && request.method === 'POST') {
        const b = await request.json().catch(() => ({}));
        const clean = (s, n) => String(s || '').trim().slice(0, n);

        const project = clean(b.project, 500);
        const contact = clean(b.contact, 120);
        if (project.length < 10) return json({ ok: false, error: '先用一句话说清你的项目（至少 10 个字）' }, 400);
        if (contact.length < 3) return json({ ok: false, error: '留一个能联系上的方式（邮箱或微信）' }, 400);

        const did = clean(b.device_id, 64) || 'anon';
        const last = await env.DB.prepare(
          'SELECT created_at FROM diagnosis_requests WHERE device_id = ? ORDER BY created_at DESC LIMIT 1'
        ).bind(did).first();
        if (last && Date.now() - last.created_at < 3600e3) {
          return json({ ok: false, error: '一小时只能提交一次' }, 429);
        }

        const id = 'd_' + randomHex(8);
        await env.DB.prepare(
          `INSERT INTO diagnosis_requests (id, name, contact, project, stage, goal, slot, source, device_id, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?)`
        ).bind(
          id,
          clean(b.name, 60),
          contact,
          project,
          clean(b.stage, 20),
          clean(b.goal, 300),
          clean(b.slot, 40),
          clean(b.source, 40),
          did,
          Date.now()
        ).run();

        return json({ ok: true, id });
      }

      // 12. 诊断预约列表（管理员）
      if (path === '/api/diagnose/list') {
        const secret = url.searchParams.get('secret') || '';
        if (!env.CRON_SECRET || secret !== env.CRON_SECRET) return json({ ok: false, error: 'Unauthorized' }, 401);
        const { results } = await env.DB.prepare(
          "SELECT id, name, contact, project, stage, slot, status, created_at FROM diagnosis_requests ORDER BY created_at DESC LIMIT 100"
        ).all();
        return json({ ok: true, count: results.length, items: results });
      }

      return json({ ok: false, error: 'Not Found' }, 404);
    } catch (err) {
      return json({ ok: false, error: err.message }, 500);
    }
  },
};

function randomHex(len) {
  const arr = new Uint8Array(Math.ceil(len / 2));
  crypto.getRandomValues(arr);
  return Array.from(arr, (b) => b.toString(16).padStart(2, '0')).join('').slice(0, len).toUpperCase();
}

async function signToken(payload, secret) {
  const enc = new TextEncoder();
  const data = btoa(unescape(encodeURIComponent(JSON.stringify(payload))));
  if (!secret) throw new Error('JWT_SECRET is not configured');
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const sigBuf = await crypto.subtle.sign('HMAC', key, enc.encode(data));
  const sig = btoa(String.fromCharCode(...new Uint8Array(sigBuf)));
  return `${data}.${sig}`;
}

function maskEmail(e) {
  const s = String(e || '');
  const at = s.indexOf('@');
  if (at < 1) return '***';
  return s.slice(0, 1) + '***' + s.slice(at);
}

function buildMail(r, env) {
  const site = env.SITE_URL || 'https://pingguye.cn/deadlab';
  const unsub = (env.API_URL || '') + '/api/unsubscribe?c=' + encodeURIComponent(r.code) + '&d=' + encodeURIComponent(r.device_id);
  const footer = `<p style="color:#8A8F9E;font-size:12px;margin-top:28px">不想再收到？<a href="${unsub}" style="color:#8A8F9E">点这里退订</a></p>`;

  if (r.kind === 'expiry') {
    return {
      subject: '你的单次报告明天到期',
      html: `<div style="font-family:-apple-system,'PingFang SC',sans-serif;max-width:560px;color:#1A1C21;line-height:1.8">
        <p>你 6 天前解锁的那份推演，明天到期。</p>
        <p>如果还没导出，现在去存一份 PDF：</p>
        <p><a href="${site}/report.html" style="background:#1A1C21;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">打开报告并导出 →</a></p>
        <p style="color:#6B6459;font-size:13px">到期后仍可继续推演，只是这份报告的导出权限会收回。</p>
        <p style="color:#6B6459;font-size:13px">如果你会反复用，年费（¥99）比一次次买更划算。</p>
        ${footer}</div>`,
    };
  }

  return {
    subject: '90 天了，当初那条存证对了吗？',
    html: `<div style="font-family:-apple-system,'PingFang SC',sans-serif;max-width:560px;color:#1A1C21;line-height:1.8">
      <p>90 天前，你在逆天卦沙盘里推演过一个项目。</p>
      <p>现在它大概率已经有结果了——成了、黄了、或者半死不活。</p>
      <p>回来点一下「活着 / 已死」，我们会把它算进校准分：<b>我们说 70% 的事，实际发生了多少次。</b></p>
      <p><a href="${site}/ledger.html" style="background:#C3272B;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">回去对账 →</a></p>
      <p style="color:#6B6459;font-size:13px">这一步对你没有成本，但它决定了这个工具以后还敢不敢说真话。</p>
      ${footer}</div>`,
  };
}

async function sendEmail(env, to, subject, html) {
  try {
    const res = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: {
        Authorization: 'Bearer ' + env.RESEND_API_KEY,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        from: env.MAIL_FROM || 'DEADLAB <noreply@pingguye.cn>',
        to: [to],
        subject,
        html,
      }),
    });
    return res.ok;
  } catch (e) {
    return false;
  }
}

async function runReminders(env, dry) {
  const { results } = await env.DB.prepare(
    "SELECT id, code, device_id, email, kind FROM reminders WHERE status = 'pending' AND due_at <= ? AND email <> '' ORDER BY due_at ASC LIMIT 50"
  )
    .bind(Date.now())
    .all();

  const pending = results || [];

  if (dry || !env.RESEND_API_KEY) {
    return {
      dry: true,
      reason: dry ? 'dry_run' : 'no_resend_key',
      pending: pending.length,
      items: pending.map((r) => ({ to: maskEmail(r.email), kind: r.kind })),
    };
  }

  let sent = 0;
  let failed = 0;
  for (const r of pending) {
    const mail = buildMail(r, env);
    const ok = await sendEmail(env, r.email, mail.subject, mail.html);
    await env.DB.prepare('UPDATE reminders SET sent_at = ?, status = ? WHERE id = ?')
      .bind(Date.now(), ok ? 'sent' : 'failed', r.id)
      .run();
    if (ok) sent++;
    else failed++;
  }
  return { dry: false, sent, failed, pending: pending.length };
}

function normalizeOrder(body) {
  const b = body || {};
  const isAfdian = !!(b.data && b.data.order);
  const d = isAfdian ? b.data.order : (b.data && typeof b.data === 'object' ? b.data : b);

  const pick = (...keys) => {
    for (const k of keys) {
      const v = d[k];
      if (v !== undefined && v !== null && String(v).trim() !== '') return String(v).trim();
    }
    return '';
  };

  const isMail = (s) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(s || '').trim());
  const rawEmail = pick('email', 'buyer_email', 'payer_email', 'customer_email');
  const remark = pick('remark', 'note', 'message');
  const email = isMail(rawEmail) ? rawEmail.trim() : (isMail(remark) ? remark.trim() : '');

  const amountRaw = pick('amount', 'price', 'total_amount', 'total', 'money');
  let amount = parseFloat(String(amountRaw).replace(/[^\d.]/g, '')) || 0;
  if (amount > 5000) amount = amount / 100;

  return {
    provider: String(b.provider || (isAfdian ? 'afdian' : 'generic')).toLowerCase(),
    orderId: pick('out_trade_no', 'order_id', 'orderId', 'trade_no', 'id'),
    email,
    amount,
    title: pick('product_name', 'title', 'product', 'goods_name', 'plan_name'),
    planRaw: pick('plan', 'tier'),
  };
}

function detectPlan(o) {
  const p = String(o.planRaw || '').toLowerCase();
  if (p === 'single' || p === 'report') return 'single';
  if (p === 'pro' || p === 'annual' || p === 'lifetime') return 'pro';
  if (p === 'team') return 'team';

  const t = String(o.title || '');
  if (/工作坊|团队|team/i.test(t)) return 'team';
  if (/年卡|年度|会员|annual|pro/i.test(t)) return 'pro';
  if (/单次|报告|report/i.test(t)) return 'single';

  if (o.amount >= 1000) return 'team';
  if (o.amount >= 50) return 'pro';
  if (o.amount > 0) return 'single';
  return 'pro';
}

function rand4() {
  return randomHex(4).toUpperCase();
}

function planLabel(plan) {
  return plan === 'single' ? '单次报告（7 天）' : plan === 'team' ? '团队工作坊' : '年度会员（365 天）';
}

function codeMailSubject(plan) {
  return '你的' + planLabel(plan) + '激活码';
}

function codeMailHtml(code, plan, env) {
  const site = env.SITE_URL || 'https://pingguye.cn/deadlab';
  const url = site + '/report.html?code=' + encodeURIComponent(code);
  return `<div style="font-family:-apple-system,'PingFang SC',sans-serif;max-width:560px;color:#1A1C21;line-height:1.8">
    <p>付款已收到。这是你的激活码：</p>
    <p style="font-family:ui-monospace,Menlo,monospace;font-size:22px;letter-spacing:2px;background:#F6F4ED;border:1px solid #E4E6EB;padding:14px 18px;border-radius:10px;display:inline-block">${code}</p>
    <p>档位：<b>${planLabel(plan)}</b></p>
    <p><a href="${url}" style="background:#1A1C21;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">点这里自动激活 →</a></p>
    <p style="color:#6B6459;font-size:13px">也可以把激活码粘到沙盘的解锁框里。每个码绑定一台设备；换电脑请回信，我们帮你解绑。</p>
  </div>`;
}

async function verifyAuthHeader(request, secret) {  const auth = request.headers.get('Authorization') || '';
  const token = auth.replace(/^Bearer\s+/i, '').trim();
  const [data, sig] = token.split('.');
  if (!data || !sig) return null;
  const enc = new TextEncoder();
  if (!secret) return null;
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['verify']);
  const sigBytes = Uint8Array.from(atob(sig), (c) => c.charCodeAt(0));
  const valid = await crypto.subtle.verify('HMAC', key, sigBytes, enc.encode(data));
  if (!valid) return null;
  const payload = JSON.parse(decodeURIComponent(escape(atob(data))));
  if (payload.exp && payload.exp < Date.now()) return null;
  return payload;
}
