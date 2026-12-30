# -*- coding: utf-8 -*-
"""closure-20261102 证据采集（只读）。每条 evidence/<id>.txt = 命令 + 原始输出。"""
import json, os, sqlite3, subprocess, sys

EV = r"C:/Users/<USER>\finagent\docs\anchor\closure-20261102\evidence"
MARKET = "file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
MINUTE = "file:/<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro"
out = {}

def rec(iid, cmd, body):
    out[iid] = "COMMAND:\n%s\n\nOUTPUT:\n%s\n" % (cmd, body)

def ro(uri):
    return sqlite3.connect(uri, uri=True)

def q(uri, sql, params=()):
    con = ro(uri); cur = con.cursor()
    r = cur.execute(sql, params).fetchall(); con.close(); return r

# --- A131 ---
try:
    tot = q(MARKET, "SELECT COUNT(*) FROM llm_calls")[0][0]
    nul = q(MARKET, "SELECT COUNT(*) FROM llm_calls WHERE task IS NULL OR task=''")[0][0]
    mn, mx = q(MARKET, "SELECT MIN(ts),MAX(ts) FROM llm_calls")[0]
    by = q(MARKET, "SELECT substr(ts,1,7),COUNT(*),SUM(CASE WHEN task IS NULL OR task='' THEN 1 ELSE 0 END) FROM llm_calls GROUP BY 1 ORDER BY 1")
    body = "total=%d  task NULL/''=%d (%.2f%%)\nts range=%s .. %s\nby month (month, rows, missing): %s" % (
        tot, nul, 100.0*nul/tot, mn, mx, by)
except Exception as e:
    body = "ERR %r" % (e,)
rec("A131", "sqlite3 (mode=ro) SELECT COUNT(*) FROM llm_calls; task NULL 占比", body)

# --- 60 ---
try:
    p = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=30)
    body = "rc=%s\nstdout+stderr:\n%s" % (p.returncode, (p.stdout + p.stderr).strip())
except Exception as e:
    body = "ERR %r" % (e,)
rec("60", "gh auth status", body)

# --- W72 ---
try:
    p = subprocess.run(["curl", "-s", "-m", "3", "-o", "NUL", "-w", "%{http_code}",
                        "http://127.0.0.1:11434/api/tags"], capture_output=True, text=True, timeout=20)
    ps = subprocess.run(["powershell", "-NoProfile", "-Command",
                         "Get-Process -Name ollama -ErrorAction SilentlyContinue | Measure-Object | Select-Object -ExpandProperty Count"],
                        capture_output=True, text=True, timeout=30)
    body = "curl http://127.0.0.1:11434/api/tags -> http_code=%s\nollama process count=%s" % (
        p.stdout.strip(), ps.stdout.strip())
except Exception as e:
    body = "ERR %r" % (e,)
rec("W72", "curl -s -m 3 -o NUL -w %{http_code} http://127.0.0.1:11434/api/tags ; powershell Get-Process ollama", body)

# --- 53 ---
try:
    a = q(MARKET, "SELECT COUNT(*) FROM sim_trades")[0][0]
    b = q(MARKET, "SELECT COUNT(*) FROM sim_positions")[0][0]
    c = q(MARKET, "SELECT COUNT(DISTINCT symbol) FROM sim_trades")[0][0]
    body = "sim_trades rows=%d  distinct symbols=%d  sim_positions rows=%d" % (a, c, b)
except Exception as e:
    body = "ERR %r" % (e,)
rec("53", "sqlite3 mode=ro: COUNT(*) sim_trades / sim_positions", body)

# --- 14 ---
try:
    total = q(MINUTE, "SELECT COUNT(*) FROM futures_minute")[0][0]
    n_sym = q(MINUTE, "SELECT COUNT(DISTINCT symbol) FROM futures_minute")[0][0]
    rng = q(MINUTE, "SELECT MIN(ts),MAX(ts) FROM futures_minute")[0]
    body = "futures_minute rows=%d  symbols=%d  ts=%s .. %s" % (total, n_sym, rng[0], rng[1])
except Exception as e:
    body = "ERR %r" % (e,)
rec("14", "sqlite3 mode=ro minute_bars.db: COUNT(*) futures_minute", body)

# --- 16 ---
try:
    edge = q(MARKET, "SELECT MAX(date) FROM stock_daily WHERE close>0")[0][0]
    tabs = ["observation_plate_boom", "observation_daban_opportunity",
            "observation_sentiment", "observation_overseas_macro"]
    lines = ["edge(stock_daily close>0) = %s" % edge]
    for t in tabs:
        lines.append("%s: MAX(date)=%s COUNT(*)=%s" % ((t,) + tuple(q(MARKET, "SELECT MAX(date),COUNT(*) FROM %s" % t)[0])))
    body = "\n".join(lines)
except Exception as e:
    body = "ERR %r" % (e,)
rec("16", "sqlite3 mode=ro: stock_daily 前沿 + 四张 observation_* 的 MAX(date),COUNT(*)", body)

# --- A26 ---
try:
    lines = []
    for fn in (r"C:/Users/<USER>\finagent\src\agent\orchestrator.py",):
        for n, ln in enumerate(open(fn, encoding="utf-8"), 1):
            if ln.startswith("AI_SELECT_ENABLED"):
                lines.append("%s:%d: %s" % (os.path.basename(fn), n, ln.rstrip()))
    envp = r"C:/Users/<USER>\finagent\.env"
    names = []
    if os.path.exists(envp):
        for ln in open(envp, encoding="utf-8", errors="replace"):
            if "=" in ln and not ln.strip().startswith("#"):
                names.append(ln.split("=", 1)[0].strip())
    lines.append(".env key NAMES only (%d): %s" % (len(names), sorted(names)))
    lines.append("IWENCAI_API_KEY in .env key names? %s" % ("IWENCAI_API_KEY" in names))
    body = "\n".join(lines)
except Exception as e:
    body = "ERR %r" % (e,)
rec("A26", "grep ^AI_SELECT_ENABLED src/agent/orchestrator.py ; .env 只列键名（⛔ 不读值）", body)

# --- T4 ---
try:
    lines = []
    for fn in (r"C:/Users/<USER>\finagent\src\simulation\paper_broker.py",
               r"C:/Users/<USER>\finagent\src\simulation\portfolio.py"):
        for n, ln in enumerate(open(fn, encoding="utf-8"), 1):
            s = ln.rstrip()
            if "FAST_TRACK_READ_ONLY" in s and "=" in s and "==" not in s:
                lines.append("%s:%d: %s" % (os.path.basename(fn), n, s))
            if "self._session: Session = get_session()" in s or (s.strip() == "return" and n < 200):
                lines.append("%s:%d: %s" % (os.path.basename(fn), n, s))
    body = "\n".join(lines)
except Exception as e:
    body = "ERR %r" % (e,)
rec("T4", "grep FAST_TRACK_READ_ONLY / self._session 赋值 / return（portfolio.py 前 200 行）", body)

# --- W9 ---
try:
    n_all = q(MARKET, "SELECT COUNT(*) FROM news_articles")[0][0]
    n_pos = q(MARKET, "SELECT COUNT(*) FROM news_articles WHERE is_analyzed=1 AND date(publish_time)>='2026-09-11'")[0][0]
    n_one = q(MARKET, "SELECT COUNT(*) FROM news_articles WHERE is_analyzed=1")[0][0]
    body = "news_articles total=%d ; is_analyzed=1 AND publish>=2026-09-11 => %d (判据要求 0) ; is_analyzed=1 全表=%d" % (n_all, n_pos, n_one)
except Exception as e:
    body = "ERR %r" % (e,)
rec("W9", "sqlite3 mode=ro: SELECT COUNT(*) FROM news_articles WHERE is_analyzed=1 AND date(publish_time)>='2026-09-11'", body)

# --- 52 ---
try:
    p = subprocess.run(["grep", "-rniE", "expire|expiry|ttl|过期|作废",
                        "src/simulation/paper_broker.py"], capture_output=True, text=True, timeout=30)
    body = "grep -rniE 'expire|expiry|ttl|过期|作废' src/simulation/paper_broker.py\nrc=%s\n%s" % (
        p.returncode, p.stdout.strip() or "(no match)")
except Exception as e:
    body = "ERR %r" % (e,)
rec("52", "grep -rniE 'expire|expiry|ttl|过期|作废' src/simulation/paper_broker.py", body)

# --- A80 / A87 ---
rec("A80", "读账本格（转述）", "到期核查 = 2027-03-31 或先到条件；今日 2026-11-02 未到期。")
rec("A87", "读账本格（转述）", "到期核查 = 466 交易日（≈2028-08）；今日 2026-11-02 未到期。")

# 写盘
os.makedirs(EV, exist_ok=True)
for iid, text in out.items():
    safe = iid.replace("/", "_")
    open(os.path.join(EV, safe + ".txt"), "w", encoding="utf-8").write(text)
print("wrote", len(out), "evidence files")
for iid, text in out.items():
    print("=" * 60); print("##", iid); print(text)
