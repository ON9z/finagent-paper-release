# -*- coding: utf-8 -*-
"""天启至数 ApocData `/announcements` —— 公告**原料**采集（盘后，逐股）。

═══════════════════════════════════════════════════════════════════════════
⚠ 这**只是第一步**：本模块采的是**原料（公告全文）**，**不含 AI 解析**。
   解析层是第二步（用户 2026-09-22 定调：原料=ApocData free `content` /
   语义主体=**DeepSeek** / 机械辅助=本地小模型 / 旁证=**妙想 MCP**）。
   ⚠ **免费档没有 AI 字段**（实测只有 `sentiment_corrected` 一个标记）。
   ⇒ 别把这张表当成「已解析的公告」。
═══════════════════════════════════════════════════════════════════════════

设计依据全部来自 2026-09-22 晚的**实测**（见 docs/apocdata-wiring-plan-20260922.md §九）：

1. **`/announcements` 没有全市场模式** —— `ann_date` / `date` / `start_date+end_date` /
   `trade_date` 四种写法**全部 HTTP 400**（缺必填参数 `symbol`）⇒ **只能逐股，1 股 1 次**。
   ⇒ 池子大小 = 配额消耗，**必须封顶**。
2. **正文参数的驼峰拼写是硬要求**：`include_content=true` **静默忽略、不给 `content`**；
   只有 **`includeContent=true`** 才返回 `content`（公告全文）。
   ⚠⚠ **而正文走的是独立配额**：`includeContent` 实测报
   **「公告PDF日配额已用尽（免费版 2 篇/天）」** —— 与通用的 **200 次/日** 是两回事。
   全量池子 86 只开正文 ⇒ **86 只全部 429**（2026-09-22 实测）。
   ⇒ **默认只取元数据**（title/url/category…），正文另想办法（见下）。

## 正文从哪来（三条路，**待用户裁决**；本模块默认走「只要元数据」）
| 方案 | 正文来源 | 每日覆盖 | 代价 |
|---|---|---|---|
| A | ApocData `includeContent` | **2 篇/天** | 无新依赖，但覆盖极小 |
| B | **自己抓 `url`**（实测 `static.cninfo.com.cn` 直接 200，是真 PDF，832KB/96KB/…） | 池子全覆盖 | ⚠ **要装 PDF 库**（本机 pypdf/PyPDF2/pdfplumber/fitz **全未装**）+ 中文 PDF 抽取质量风险 |
| C | 只要元数据（title/url/category），正文按需再说 | 池子全覆盖 | 无 |
⚠ ApocData 那 2 篇/天的价值正是**它替我们做了 PDF→文本**（拿到的 `content` 是已抽好的 13 万字符文本）。
3. **池子只能用「有表的」源**：猎豹候选池是**内存态**（`/hunter-pool` skill 自述「没有
   `hunter_cand...` 表」）⇒ 独立盘后进程**取不到**。故池子取
   **`pre_gate_signals` ∪ `limitup_pool_daily`**（当日）—— 即「系统当天真正关注过的股票」。
4. **配额 200/日、2 QPS、00:00 重置**；本模块每次调用都 `source_quota.bump("tianqi_zhishu")`
   （保守：宁可多记）。

用法:
    python -m src.data.market.announcements_apocdata                 # 当日池子
    python -m src.data.market.announcements_apocdata --date 2026-09-22
    python -m src.data.market.announcements_apocdata --symbols 600519,000001   # 指定
    python -m src.data.market.announcements_apocdata --dry-run       # 只列池子不发请求
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BASE = "https://www.apocdata.com/api/blade-dataplatform/open/data"
ENDPOINT = "/announcements"
HEADERS = {"User-Agent": "Mozilla/5.0"}

# ⚠ 每日调用硬上限。200/日 是总配额，本模块只占其中一部分（limit_board 还要 1 次/日）。
#   触顶必须**响亮报数**，不许静默截断（本项目已命名的反模式）。
DAILY_CAP = 150
# ⚠⚠ 正文走**独立配额**：实测「公告PDF日配额 免费版 **2 篇/天**」（与 200 次/日 无关）。
#   全量池子开正文 ⇒ 86 只全 429（2026-09-22 实测）。⇒ 硬闸在 collect() 里。
CONTENT_DAILY_MAX = 2
# 方案 B：自己抓 cninfo PDF 抽正文。**不消耗 ApocData 配额**，但耗带宽/时间 ⇒ 也要封顶。
# 实测单篇 96KB~832KB；60 篇约 10~50MB。触顶**响亮报数**。
CONTENT_FETCH_MAX = 60
QPS_SLEEP = 0.6          # 2 QPS 上限 ⇒ 每次调用后至少停 0.5s，取 0.6 留余量

DDL = """
CREATE TABLE IF NOT EXISTS apocdata_announcements (
    symbol       TEXT NOT NULL,   -- 6 位代码
    ann_date     TEXT NOT NULL,   -- YYYY-MM-DD(**已归一**；源返回 20260815 这种紧凑串)
    publish_time TEXT,
    category     TEXT,
    source       TEXT,
    title        TEXT NOT NULL,
    url          TEXT,
    content      TEXT,            -- 公告全文(仅 includeContent=true 时返回)
    sentiment    TEXT,            -- sentiment_corrected 原文, 不是我们的判断
    fetched_at   TEXT,
    PRIMARY KEY (symbol, ann_date, title)
);
CREATE INDEX IF NOT EXISTS idx_apoc_ann_date ON apocdata_announcements(ann_date);
"""


def _norm_date(v) -> str:
    """源返回 `20260815` 这种紧凑串 ⇒ 归一成 `2026-08-15`。

    ⚠ 不归一的话，DDL 注释与消费者都会以为它是 ISO 日期，而实际是个数字串
      （教训：**注释不能说谎** —— 本模块初版注释写「已归一」而代码没归一）。
    """
    s = "".join(ch for ch in str(v or "") if ch.isdigit())
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) >= 8 else str(v or "")


# ── 正文：自己抓 cninfo PDF + 用 pdftotext 抽文本（方案 B，2026-09-22 用户选）────
# ⚠⚠ **`pdftotext` 不在系统 PATH 上**（实测：干净环境 `shutil.which` 返回 None）——
#   它来自 **Git for Windows 附带的 mingw64**，只有 Git Bash 会注入那条 PATH。
#   ⇒ 若按常规写法调它：**我在 Bash 里测通过、19:10 调度里必然失败**。
#   ⇒ **硬编码绝对路径 + 找不到就响亮失败**（同 `watchdog.bat` 对 `py-spy` 的做法）。
#   ⚠ 这个依赖是脆的（Git 升级/重装可能带走它）—— 真丢了就装 `pypdf` 兜底，别静默降级。
PDFTOTEXT_CANDIDATES = [
    r"D:\Git\mingw64\bin\pdftotext.exe",
    r"C:\Program Files\Git\mingw64\bin\pdftotext.exe",
]


def _pdftotext() -> str | None:
    import shutil
    for p in PDFTOTEXT_CANDIDATES:
        if os.path.exists(p):
            return p
    return shutil.which("pdftotext")          # 兜底：万一将来进了 PATH


def _fetch_pdf_text(url: str, max_bytes: int = 8_000_000) -> str | None:
    """下载 cninfo 的 PDF 并用 pdftotext 抽文本。**不消耗 ApocData 配额**（实测直连 200）。"""
    import subprocess
    import tempfile
    tool = _pdftotext()
    if not tool:
        raise RuntimeError("找不到 pdftotext（不在系统 PATH；候选中也没有）—— "
                           "方案 B 无法工作，请装 pypdf 或修 PATH")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read(max_bytes + 1)
    if len(raw) > max_bytes:
        return None                       # 太大，跳过（不静默：调用方会计数）
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "a.pdf")
        op = os.path.join(td, "a.txt")
        with open(fp, "wb") as f:
            f.write(raw)
        subprocess.run([tool, "-enc", "UTF-8", fp, op],
                       capture_output=True, timeout=120, check=False)
        if not os.path.exists(op):
            return None
        with open(op, encoding="utf-8", errors="replace") as f:
            return f.read()


# 正文抓取优先级：**高价值公告先抓**（配额/带宽有限，不可能全抓）
_PRIORITY_KW = ("年度报告", "半年度报告", "季度报告", "业绩", "利润分配", "分红", "重大",
                "收购", "重组", "诉讼", "仲裁", "问询", "处罚", "退市", "风险提示", "减持", "增持")


def _priority(title: str) -> int:
    return sum(1 for k in _PRIORITY_KW if k in title)


def _norm_code(c: str) -> str:
    """归一成 6 位数字代码（池子里的 code 可能带 .SH/.SZ 后缀）。"""
    s = "".join(ch for ch in str(c) if ch.isdigit())
    return s[:6] if len(s) >= 6 else ""


def _is_stock(code: str) -> bool:
    """只留股票代码。⚠ ETF(**5**)/LOF/基金在 `/announcements` 上**恒 HTTP 400**
    （2026-09-22 实测：513120/515880/588170 全部 400）—— 它们没有这种公告。
    池子来自 `pre_gate_signals` ∪ `limitup_pool_daily`，两者都可能含 ETF。
    """
    return len(code) == 6 and code[0] in ("0", "3", "6")


def pool(day: str) -> list[str]:
    """当日「系统真正关注过」的股票池 = pre_gate_signals ∪ limitup_pool_daily。

    ⚠ 为什么不用猎豹候选池：那是**内存态**，盘后独立进程取不到（见模块 docstring 第 3 条）。
    """
    out: list[str] = []
    seen: set[str] = set()
    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        for sql, args in (
            ("SELECT DISTINCT symbol FROM pre_gate_signals WHERE date LIKE ?", (day + "%",)),
            ("SELECT DISTINCT code   FROM limitup_pool_daily WHERE trade_date = ?", (day,)),
        ):
            try:
                for (raw,) in conn.execute(sql, args):
                    c = _norm_code(raw)
                    if c and c not in seen:
                        seen.add(c)
                        out.append(c)
            except Exception as e:
                print("  [warn] 池源查询失败(跳过该源): %s" % str(e)[:80], flush=True)
    finally:
        conn.close()
    out.sort()
    return out


def _get(symbol: str, with_content: bool = False) -> list[dict]:
    """调一次 `/announcements`（**逐股**）。

    ⚠⚠ **`with_content` 默认 False，别随便开**（2026-09-22 实测）：
       `includeContent=true` 拿正文走的是**独立配额**「公告PDF日配额 **免费版 2 篇/天**」，
       与通用的 200 次/日 **是两回事**。实测：全量池子 86 只开正文 ⇒ **86 只全部 429**。
       ⇒ 正文路线见模块 docstring「正文从哪来」；默认只取**元数据**（走 200/日 配额）。
    """
    from urllib.parse import urlencode
    p = {"symbol": symbol}
    if with_content:
        p["includeContent"] = "true"      # ⚠ 驼峰，写错会被**静默忽略**
    url = BASE + ENDPOINT + "?" + urlencode(p)
    try:
        from src.utils.source_quota import bump
        bump("tianqi_zhishu")            # 保守：宁可多记
    except Exception:
        pass
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        j = json.loads(resp.read().decode("utf-8", "replace"))
    code = j.get("code")
    if code != 200:
        # ⚠ 被挡的端点返回 **HTTP 200 + body code:403**（实测）⇒ 必须读 body, 不能只看 HTTP 状态
        raise RuntimeError("apocdata code=%s msg=%s" % (code, str(j.get("msg"))[:120]))
    d = j.get("data")
    if isinstance(d, dict):
        for k in ("records", "list", "items", "rows"):
            if k in d:
                d = d[k]
                break
    return d if isinstance(d, list) else []


def collect(day: str | None = None, symbols: list[str] | None = None,
            cap: int = DAILY_CAP, dry_run: bool = False,
            with_content: bool = False) -> int:
    day = day or datetime.now().strftime("%Y-%m-%d")
    syms = symbols if symbols else pool(day)

    # ★ 正文硬闸：正文走独立配额（免费版 **2 篇/天**），开在整池上必然全 429。
    #   宁可**响亮拒绝**也不静默烧配额（2026-09-22 实测：86 只全 429）。
    if with_content and len(syms) > CONTENT_DAILY_MAX:
        print("  ⚠⚠ 拒绝：with_content=True 但池子 %d 只 > 正文日配额 %d 篇/天（免费版）。"
              % (len(syms), CONTENT_DAILY_MAX), flush=True)
        print("     ⇒ 请显式用 --symbols 指定 ≤%d 只，或改用元数据模式（默认）。"
              % CONTENT_DAILY_MAX, flush=True)
        return 0

    # ── 只留股票：ETF 在 /announcements 上恒 400（实测），剔掉省配额 ──
    _before = len(syms)
    syms = [s for s in syms if _is_stock(s)]
    if len(syms) < _before:
        print("  剔除 %d 只非股票代码（ETF/LOF：/announcements 对它们恒 400）"
              % (_before - len(syms)), flush=True)

    truncated = len(syms) > cap
    if truncated:
        # ★ 响亮报数（不许静默截断）
        print("  ⚠⚠ 池子 %d 只 > 上限 %d ⇒ **截断**，只采前 %d 只；"
              "剩余 %d 只本次未采（配额约束，非故障）"
              % (len(syms), cap, cap, len(syms) - cap), flush=True)
        syms = syms[:cap]

    print("  池子 %d 只（%s）  上限 %d  预计消耗 %d 次配额"
          % (len(syms), day, cap, len(syms)), flush=True)
    if dry_run:
        print("  [dry-run] 前 10 只: %s" % syms[:10], flush=True)
        return 0
    if not syms:
        print("  池子为空 ⇒ 不发请求", flush=True)
        return 0

    conn = sqlite3.connect(DB)
    try:
        conn.execute("PRAGMA busy_timeout=120000")
        conn.executescript(DDL)
        conn.commit()
        # ⚠ 格式与项目既有 `collected_at` 一致（空格分隔，不是 isoformat 的 'T'）——
        #   哨兵/其它消费者按前者解析（教训：`isoformat()` 的 'T' 会让日期解析失败）。
        total, failed = 0, 0
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for i, sym in enumerate(syms, 1):
            try:
                rows = _get(sym, with_content=with_content)
            except Exception as e:
                failed += 1
                print("  [%d/%d] %s 失败: %s" % (i, len(syms), sym, str(e)[:90]), flush=True)
                time.sleep(QPS_SLEEP)
                continue
            for r in rows:
                try:
                    # ⚠ 2026-10-27 修：这里原来是 `INSERT OR REPLACE`。
                    #   REPLACE = **先删后插** ⇒ 本条 SQL 没带到的列（`content`、`summary`、
                    #   `importance`、`sentiment_ai`、`parsed_*`）一律回到 NULL。
                    #   而默认 `with_content=False` 时 `r.get("content")` 恒为 None ⇒
                    #   **每重采一次，就把已回补的正文、已解析的摘要清空一次**。
                    #   实伤（2026-10-27 19:10:25 一次重采）：清掉 203 篇刚回补的正文，
                    #   其中 12 篇是抽取评测集 `EVAL_DOMAIN_PINS_20261027.json` 的锚定文档。
                    #   ⇒ 改成 UPSERT：只更新本轮真带了的元数据，其余列**保持原值**。
                    #   `content` 只在**同一 URL** 时才沿用旧值 —— URL 变了说明是另一份文档，
                    #   旧正文挂到新 URL 上就是错归属；清成 NULL 后 `fetch_contents()` 会按
                    #   `content IS NULL` 自动重抓（自愈）。
                    conn.execute(
                        "INSERT INTO apocdata_announcements "
                        "(symbol,ann_date,publish_time,category,source,title,url,content,"
                        " sentiment,fetched_at) VALUES (?,?,?,?,?,?,?,?,?,?) "
                        "ON CONFLICT(symbol,ann_date,title) DO UPDATE SET "
                        " publish_time=excluded.publish_time,"
                        " category=excluded.category,"
                        " source=excluded.source,"
                        " sentiment=excluded.sentiment,"
                        " fetched_at=excluded.fetched_at,"
                        " url=excluded.url,"
                        " content=CASE"
                        "   WHEN excluded.content IS NOT NULL THEN excluded.content"
                        "   WHEN apocdata_announcements.url = excluded.url"
                        "     THEN apocdata_announcements.content"
                        "   ELSE NULL END",
                        (sym,
                         _norm_date(r.get("ann_date")),
                         str(r.get("publish_time") or ""),
                         str(r.get("category") or ""),
                         str(r.get("source") or ""),
                         str(r.get("title") or ""),
                         str(r.get("url") or ""),
                         r.get("content"),
                         str(r.get("sentiment_corrected") or ""),
                         now))
                    total += 1
                except Exception:
                    pass
            # ★ 每次写入后立刻提交，绝不让写事务跨网络 I/O 存活
            conn.commit()
            if i % 20 == 0 or i == len(syms):
                print("  [%d/%d] 累计 %d 行" % (i, len(syms), total), flush=True)
            time.sleep(QPS_SLEEP)
        print("  完成：%d 只成功 / %d 只失败 / 写入 %d 行" % (len(syms) - failed, failed, total), flush=True)
        return total
    finally:
        conn.close()


def fetch_contents(days_back: int = 2, cap: int = CONTENT_FETCH_MAX,
                   dry_run: bool = False) -> int:
    """给**近期**且**尚未取正文**的公告，自己抓 PDF 并用 pdftotext 抽文本（方案 B）。

    ⚠ 三条硬约束（都有实测依据）：
      1. **只抓 `ann_date >= 今天-days_back`** —— `/announcements` 返回的是「该股最新 5 篇」，
         不是「今天发的」（实测 09-22 只 29 条、09-19 有 30 条混在一起）；
         不筛时间就会把历史公告全抓一遍。
      2. **按标题关键词排序**（`_priority`）—— 带宽/时间有限，高价值的先抓。
      3. **上限 `cap`**，触顶**响亮报数**（不许静默截断）。
    """
    import datetime as _dt
    cutoff = (_dt.date.today() - _dt.timedelta(days=days_back)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB)
    try:
        conn.execute("PRAGMA busy_timeout=120000")
        rows = conn.execute(
            "SELECT symbol, ann_date, title, url FROM apocdata_announcements "
            "WHERE ann_date >= ? AND url LIKE '%.PDF%' AND content IS NULL",
            (cutoff,)).fetchall()
        if not rows:
            print("  近期(%s 起)没有待取正文的公告" % cutoff, flush=True)
            return 0
        rows.sort(key=lambda r: (-_priority(r[2]), r[1]), reverse=False)
        truncated = len(rows) > cap
        if truncated:
            print("  ⚠⚠ 待抓 %d 篇 > 上限 %d ⇒ **截断**（按标题关键词优先），本次只抓 %d 篇"
                  % (len(rows), cap, cap), flush=True)
            rows = rows[:cap]
        print("  待抓 %d 篇（ann_date >= %s）" % (len(rows), cutoff), flush=True)
        if dry_run:
            for r in rows[:6]:
                print("    [dry] %s %s %s" % (r[0], r[1], r[2][:40]), flush=True)
            return 0
        ok, fail, total_chars = 0, 0, 0
        for i, (sym, adate, title, url) in enumerate(rows, 1):
            try:
                txt = _fetch_pdf_text(url)
                if not txt or len(txt) < 200:
                    fail += 1
                    print("  [%d/%d] %s 抽不出文本(或过短)" % (i, len(rows), sym), flush=True)
                else:
                    conn.execute("UPDATE apocdata_announcements SET content=? "
                                 "WHERE symbol=? AND ann_date=? AND title=?",
                                 (txt, sym, adate, title))
                    conn.commit()            # ★ 每次写完立刻提交，别让写事务跨网络
                    ok += 1
                    total_chars += len(txt)
            except Exception as e:
                fail += 1
                print("  [%d/%d] %s 失败: %s" % (i, len(rows), sym, str(e)[:80]), flush=True)
            if i % 20 == 0 or i == len(rows):
                print("  [%d/%d] 成功 %d / 失败 %d / 累计 %d 字"
                      % (i, len(rows), ok, fail, total_chars), flush=True)
            time.sleep(0.3)                  # 对 cninfo 客气一点
        print("  完成：成功 %d / 失败 %d / 共 %d 字" % (ok, fail, total_chars), flush=True)
        return ok
    finally:
        conn.close()


def digest(days_back: int = 1, limit: int = 12) -> list:
    """**消费者入口**：给晨报用的「关注池近期公告」摘要列表。

    ⚠ 为什么必须有它：本模块只采不消费 = 「**买菜不做饭**」（用户 2026-09-22 点破）——
    没有消费者的产出**没有理由被记住**，也就必然滑出视野。所以消费者与采集器同时建。
    """
    import datetime as _dt
    cutoff = (_dt.date.today() - _dt.timedelta(days=days_back)).strftime("%Y-%m-%d")
    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        # ⚠ 用 `SELECT *` + 按列名取值：解析层是**后加**的（ALTER TABLE 补列），
        #   写死列名会让「解析器还没跑过」时整条 digest 挂掉。
        cur = conn.execute("SELECT * FROM apocdata_announcements WHERE ann_date >= ?", (cutoff,))
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()
    rows.sort(key=lambda d: (-(d.get("importance") or 0),
                             -_priority(d.get("title") or ""),
                             d.get("ann_date") or "", d.get("symbol") or ""))
    return [{"symbol": d.get("symbol"), "ann_date": d.get("ann_date"),
             "title": d.get("title") or "", "category": d.get("category"),
             "url": d.get("url"), "has_content": d.get("content") is not None,
             "summary": d.get("summary"), "importance": d.get("importance"),
             "sentiment_ai": d.get("sentiment_ai"), "truncated": d.get("truncated")}
            for d in rows[:limit]]


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD；缺省=今天")
    ap.add_argument("--symbols", default=None, help="逗号分隔；给了就忽略池子")
    ap.add_argument("--cap", type=int, default=DAILY_CAP)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--with-content", action="store_true",
                    help="取公告正文（ApocData）；⚠ 走独立配额（免费版 2 篇/天）⇒ 最多 2 只")
    ap.add_argument("--fetch-content", action="store_true",
                    help="方案 B：自己抓 cninfo PDF 抽正文（不耗 ApocData 配额）")
    ap.add_argument("--digest", action="store_true",
                    help="只打印关注池近期公告摘要（消费者入口，供晨报）")
    a = ap.parse_args()
    print("=== 天启至数 公告原料采集（逐股）===")
    if a.digest:
        for d in digest():
            imp = d.get("importance")
            print("  %s %s %s%s %s" % (
                d["ann_date"], d["symbol"], "★" * int(imp) if imp else "",
                ("[%s]" % d["sentiment_ai"]) if d.get("sentiment_ai") else "",
                (d.get("summary") or d["title"])[:60]))
        return 0
    if a.fetch_content:
        try:
            n = fetch_contents(dry_run=a.dry_run)
        except Exception as e:
            print("  ❌ 抓正文失败: %s: %s" % (type(e).__name__, str(e)[:160]))
            return 1
        print("  完成，取到 %d 篇正文" % n)
        return 0
    syms = [s.strip() for s in a.symbols.split(",")] if a.symbols else None
    try:
        n = collect(a.date, syms, cap=a.cap, dry_run=a.dry_run, with_content=a.with_content)
    except Exception as e:
        print("  ❌ 失败: %s: %s" % (type(e).__name__, str(e)[:160]))
        return 1
    print("  完成，写入 %d 行" % n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
