# DEADLAB · Worker 一键部署
# 用法：双击 deploy-worker.cmd，或在 PowerShell 里运行本文件
# 前置：已注册 Cloudflare 账号，并执行过 npx wrangler@4 login

$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot

function Say($t, $c = 'White') { Write-Host $t -ForegroundColor $c }
function Step($n, $t) { Write-Host ""; Say "== $n. $t" 'Cyan' }

function W {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$a)
    & npx --yes wrangler@4 @a 2>&1
}

Say '=========================================='  'DarkCyan'
Say ' DEADLAB Worker 部署向导'                'DarkCyan'
Say '=========================================='  'DarkCyan'

# ---------- 0. 登录检查 ----------
Step 0 '检查 Cloudflare 登录状态'
$who = (W whoami | Out-String)
if ($who -match 'not authenticated|not logged in|You are not') {
    Say '尚未登录。请先运行下面这条命令（会打开浏览器）：' 'Yellow'
    Say ''
    Say '    npx wrangler@4 login' 'White'
    Say ''
    Say '登录完再重新运行本脚本。' 'Yellow'
    exit 1
}
Say '已登录。' 'Green'

# ---------- 1. 数据库 ----------
Step 1 '确保 D1 数据库 deadlab-db 存在'
$dbId = $null
$listJson = (W d1 list --json | Out-String)
try {
    $dbs = $listJson | ConvertFrom-Json
    $hit = $dbs | Where-Object { $_.name -eq 'deadlab-db' } | Select-Object -First 1
    if ($hit) { $dbId = $hit.uuid }
} catch {
    if ($listJson -match '(?i)deadlab-db[^\n]*?([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})') {
        $dbId = $Matches[1]
    }
}

if (-not $dbId) {
    Say '没有找到 deadlab-db，正在创建（按提示输入 y 确认）...' 'Yellow'
    W d1 create deadlab-db | Out-Host
    $listJson = (W d1 list --json | Out-String)
    try {
        $dbs = $listJson | ConvertFrom-Json
        $hit = $dbs | Where-Object { $_.name -eq 'deadlab-db' } | Select-Object -First 1
        if ($hit) { $dbId = $hit.uuid }
    } catch {
        if ($listJson -match '([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})') {
            $dbId = $Matches[1]
        }
    }
}

if (-not $dbId) {
    Say '没能自动拿到 database_id。请手动执行 npx wrangler@4 d1 create deadlab-db，' 'Red'
    Say '把输出里的 database_id 填进 wrangler.toml，再重新运行本脚本。' 'Red'
    exit 1
}
Say "database_id = $dbId" 'Green'

$toml = Get-Content 'wrangler.toml' -Raw
$toml = $toml -replace 'database_id\s*=\s*".*?"', "database_id = ""$dbId"""
Set-Content 'wrangler.toml' $toml -Encoding UTF8 -NoNewline
Say 'wrangler.toml 已更新。' 'Green'

# ---------- 2. 建表 ----------
Step 2 '建表（schema.sql）'
W d1 execute deadlab-db --remote --file=schema.sql | Out-Host

# ---------- 3. 灌卡密 ----------
Step 3 '灌入卡密（seed-licenses.sql）'
if (Test-Path 'seed-licenses.sql') {
    W d1 execute deadlab-db --remote --file=seed-licenses.sql | Out-Host
} else {
    Say '没有 seed-licenses.sql，跳过（可以之后手动灌）。' 'Yellow'
}

# ---------- 4. 密钥 ----------
Step 4 '生成并上传密钥'
if (-not (Test-Path '.secrets.json')) {
    function Rand([int]$n) {
        $chars = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
        $s = ''
        for ($i = 0; $i -lt $n; $i++) { $s += $chars[(Get-Random -Maximum $chars.Length)] }
        $s
    }
    $obj = [ordered]@{
        JWT_SECRET     = (Rand 48)
        WEBHOOK_SECRET = (Rand 32)
        CRON_SECRET    = (Rand 32)
    }
    ($obj | ConvertTo-Json) | Set-Content '.secrets.json' -Encoding UTF8
    Say '已生成 .secrets.json' 'Green'
} else {
    Say '复用已有的 .secrets.json' 'Green'
}
W secret bulk .secrets.json | Out-Host

$sec = Get-Content '.secrets.json' -Raw | ConvertFrom-Json
@"
WEBHOOK_SECRET = $($sec.WEBHOOK_SECRET)
CRON_SECRET    = $($sec.CRON_SECRET)
"@ | Set-Content '.secrets.local.txt' -Encoding UTF8

# ---------- 5. 部署 ----------
Step 5 '部署 Worker'
$deployOut = (W deploy | Out-String)
$deployOut | Out-Host
$m = [regex]::Match($deployOut, 'https://[a-z0-9\-\.]+\.workers\.dev')
if (-not $m.Success) {
    Say '没有从输出里找到 workers.dev 地址，请把上面输出的地址手动填进 index.html / report.html。' 'Yellow'
    exit 1
}
$apiUrl = $m.Value.TrimEnd('/')
Say "Worker 地址：$apiUrl" 'Green'

# ---------- 6. 回填前端 ----------
Step 6 '把地址写回 index.html / report.html'
foreach ($f in @('index.html', 'report.html')) {
    if (Test-Path $f) {
        $c = Get-Content $f -Raw
        $c = $c -replace "window\.DL_API\s*=\s*'[^']*'", "window.DL_API = '$apiUrl'"
        Set-Content $f $c -Encoding UTF8 -NoNewline
        Say "$f 已更新" 'Green'
    }
}

Say ''
Say '==========================================' 'DarkCyan'
Say ' 完成。接下来：' 'DarkCyan'
Say '==========================================' 'DarkCyan'
Say "1) 把 index.html / report.html 传到服务器"
Say "   scp -i `$HOME\.ssh\pingguye_lighthouse.pem index.html report.html ubuntu@154.8.153.201:/tmp/"
Say "2) 支付平台填 webhook："
Say "   $apiUrl/api/webhook/pay?secret=$($sec.WEBHOOK_SECRET)" 'Yellow'
Say "3) 自测："
Say "   curl `"$apiUrl/api/health`"" 'Gray'
Say ''
Say "密钥已存到 .secrets.local.txt（不要提交）。" 'Gray'
