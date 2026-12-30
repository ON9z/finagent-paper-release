# -*- coding: utf-8 -*-
"""自证：`collect()` 的写入由 `INSERT OR REPLACE` 改成 UPSERT，**真的**不再清正文。

为什么必须喂靶（准则 10）：改的是 SQL 文本，而“改好了”这句话只有在
**拿已知会坏的样本跑一遍、它真变红**之后才算数。

做法：不重写一份 SQL 去测 SQL（那测的是我抄的那份），而是
  **加载真正的生产模块**（两份：修订前快照 + 现行），把它的 `DB` 指向临时库、
  把 `_get()` 换成本地固定返回值，然后**调用真正的 `collect()`**。

四种输入（双向夹逼，准则 05）：
  A 同 URL · 本轮 content=None        → 修订前应【清空正文】(已知坏样本)；修订后应【保留】
  B 同 URL · 本轮 content="新正文"     → 两边都应变新正文（证明不是“干脆不写”）
  C 异 URL · 本轮 content=None        → 两边都应【清空】（守卫不是无条件的；旧正文不能挂到新 URL）
  D 同 URL · 本轮 content=None        → summary/parsed_at 必须保留（REPLACE 会一起清）

用法：python -X utf8 scripts/_announce_upsert_selftest_20261027.py
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import sqlite3
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
PREFIX = REPO / "logs/tmp/_mc4/announce_collector_20261027/announcements_apocdata_PREFIX.py"
LIVE = REPO / "src/data/market/announcements_apocdata.py"

SYM = "000001"
ADATE = "2026-09-01"
TITLE = "关于测试的公告"
U_OLD = "https://static.cninfo.com.cn/finalpage/2026-09-01/1.PDF"
U_NEW = "https://static.cninfo.com.cn/finalpage/2026-09-01/2.PDF"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def _run(mod, scenario, url_feed, content_feed):
    """在临时库上跑一次真正的 collect()，返回写入后该行的 (content, summary, parsed_at, url)。"""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="annselftest_")) / "t.db"
    mod.DB = str(tmp)
    mod.QPS_SLEEP = 0
    c = sqlite3.connect(str(tmp))
    c.executescript(mod.DDL)
    # 生产库里 summary/parsed_at 等列是**解析器后来 ALTER 加的**，不在模块自带的 DDL 里
    # ⇒ 这里补上，让自测库与生产库同形（否则测的是另一个表）。
    have = {r[1] for r in c.execute("PRAGMA table_info('apocdata_announcements')")}
    for col, typ in (("summary", "TEXT"), ("importance", "INTEGER"),
                     ("sentiment_ai", "TEXT"), ("parsed_at", "TEXT"),
                     ("parsed_chars", "INTEGER"), ("truncated", "INTEGER"),
                     ("parse_model", "TEXT")):
        if col not in have:
            c.execute("ALTER TABLE apocdata_announcements ADD COLUMN %s %s" % (col, typ))
    c.execute("INSERT INTO apocdata_announcements "
              "(symbol,ann_date,publish_time,category,source,title,url,content,"
              " sentiment,fetched_at,summary,parsed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
              (SYM, ADATE, "", "", "", TITLE, U_OLD, "旧正文A", "", "2026-10-01 00:00:00",
               "旧摘要S", "2026-10-01 00:00:00"))
    c.commit()
    c.close()

    mod._get = lambda sym, with_content=False: [{
        "ann_date": ADATE, "publish_time": "", "category": "", "source": "",
        "title": TITLE, "url": url_feed, "content": content_feed,
        "sentiment_corrected": "",
    }]
    mod.collect(day="2026-09-01", symbols=[SYM], cap=10, dry_run=False, with_content=False)

    c = sqlite3.connect(str(tmp))
    row = c.execute("SELECT content,summary,parsed_at,url FROM apocdata_announcements "
                    "WHERE symbol=? AND ann_date=? AND title=?", (SYM, ADATE, TITLE)).fetchone()
    c.close()
    return row


def main() -> int:
    old = _load("_ann_prefix", PREFIX)
    new = _load("_ann_live", LIVE)

    cases = [
        # (代号, 说明, 喂的 url, 喂的 content, 期望 old, 期望 new)
        ("A", "同 URL · 本轮无正文", U_OLD, None, "WIPE", "KEEP"),
        ("B", "同 URL · 本轮带新正文", U_OLD, "新正文B", "新正文B", "新正文B"),
        ("C", "异 URL · 本轮无正文", U_NEW, None, "WIPE", "WIPE"),
        ("D", "同 URL · 解析列",      U_OLD, None, "WIPE_SUMMARY", "KEEP_SUMMARY"),
    ]
    print("%-2s %-22s | %-14s | %-14s" % ("#", "场景", "修订前(REPLACE)", "修订后(UPSERT)"))
    print("-" * 78)
    bad = 0
    for code, desc, url, content, exp_old, exp_new in cases:
        ro = _run(old, code, url, content)
        rn = _run(new, code, url, content)
        def lab(row, which):
            c, s, p, u = row
            if which == "WIPE_SUMMARY":
                return "正文=%s 摘要=%s" % ("None" if c is None else "有", "None" if s is None else "有")
            if which == "KEEP_SUMMARY":
                return "正文=%s 摘要=%s" % ("None" if c is None else "有", "None" if s is None else "有")
            if c is None:
                return "正文=None"
            return "正文=%s" % c
        def ok(row, exp):
            c, s, p, u = row
            if exp == "WIPE":
                return c is None
            if exp == "KEEP":
                return c == "旧正文A"
            if exp == "WIPE_SUMMARY":
                return c is None and s is None
            if exp == "KEEP_SUMMARY":
                return c == "旧正文A" and s == "旧摘要S" and p == "2026-10-01 00:00:00"
            return c == exp
        presc = "" if (ok(ro, exp_old) and ok(rn, exp_new)) else "  ⛔ 不符合预期"
        if presc:
            bad += 1
        print("%-2s %-22s | %-14s | %-14s%s"
              % (code, desc, lab(ro, exp_old), lab(rn, exp_new), presc))

    print()
    print("判据：A 行修订前必须是「正文=None」（否则这个自证是恒真的 —— 它没证明任何事）")
    print("      且 A/D 行修订后必须保留；C 行修订后仍清空（守卫要有边界，不能一律保留）")
    print("结论：%s" % ("✅ 四项全部符合" if bad == 0 else "⛔ %d 项不符合" % bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
