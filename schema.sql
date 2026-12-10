-- DEADLAB Commercial Database Schema (Cloudflare D1 / SQLite)

CREATE TABLE IF NOT EXISTS licenses (
  code TEXT PRIMARY KEY,
  plan TEXT NOT NULL DEFAULT 'pro',     -- 'single' | 'pro' | 'team'
  max_uses INTEGER NOT NULL DEFAULT 1,
  used_count INTEGER NOT NULL DEFAULT 0,
  order_id TEXT UNIQUE,
  buyer_email TEXT,
  created_at INTEGER NOT NULL,
  expires_at INTEGER
);

CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  license_code TEXT NOT NULL,
  title TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_license ON projects(license_code);

CREATE TABLE IF NOT EXISTS team_rooms (
  room_id TEXT PRIMARY KEY,
  admin_token TEXT NOT NULL,
  project_name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',  -- 'open' | 'locked'
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS team_votes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  room_id TEXT NOT NULL,
  voter_alias TEXT NOT NULL,
  role TEXT DEFAULT 'member',
  levels_json TEXT NOT NULL,
  veto_json TEXT DEFAULT '{}',
  note TEXT,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_votes_room ON team_votes(room_id);

-- 同一台设备重复激活不消耗次数
CREATE TABLE IF NOT EXISTS license_uses (
  code TEXT NOT NULL,
  device_id TEXT NOT NULL,
  first_at INTEGER NOT NULL,
  PRIMARY KEY (code, device_id)
);

-- 漏斗埋点：cast / result / paywall_open / activate_success
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  device_id TEXT,
  path TEXT,
  meta_json TEXT,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_name_time ON events(name, created_at);

-- 激活记录（用于回访）
CREATE TABLE IF NOT EXISTS activations (
  code TEXT NOT NULL,
  device_id TEXT NOT NULL,
  email TEXT DEFAULT '',
  plan TEXT,
  activated_at INTEGER NOT NULL,
  PRIMARY KEY (code, device_id)
);

-- 回访队列：单次报告 6 天后提醒到期，所有档位 90 天后回访问校准
CREATE TABLE IF NOT EXISTS reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL,
  device_id TEXT NOT NULL,
  email TEXT NOT NULL,
  kind TEXT NOT NULL,              -- 'expiry' | 'calibration'
  due_at INTEGER NOT NULL,
  sent_at INTEGER,
  status TEXT DEFAULT 'pending',   -- pending | sent | failed | skipped | cancelled
  UNIQUE (code, device_id, kind)
);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(sent_at, due_at);

-- 案例征集（用户投稿的复盘）
CREATE TABLE IF NOT EXISTS case_submissions (
  id TEXT PRIMARY KEY,
  title TEXT,
  summary TEXT,
  started TEXT,
  ended TEXT,
  outcome TEXT,          -- alive | dead | half | running
  cause TEXT,            -- demo | trust | cost | dist | dep | burn
  weak_yao TEXT,
  lesson TEXT,
  visibility TEXT DEFAULT 'anon',   -- named | anon | private
  contact TEXT,
  device_id TEXT,
  status TEXT DEFAULT 'pending',    -- pending | published | rejected
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_case_status ON case_submissions(status, created_at);

-- 单人深度诊断（¥199）预约
CREATE TABLE IF NOT EXISTS diagnosis_requests (
  id TEXT PRIMARY KEY,
  name TEXT,
  contact TEXT,
  project TEXT,
  stage TEXT,          -- idea | building | launched | failing
  goal TEXT,
  slot TEXT,           -- 期望时间
  source TEXT,
  device_id TEXT,
  status TEXT DEFAULT 'new',   -- new | paid | done | cancelled
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_diag_status ON diagnosis_requests(status, created_at);
