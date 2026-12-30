# -*- coding: utf-8 -*-
"""**财报数字面（F-fin）的构建件**：任务 = 从半年报正文里读出四个数；金标 = **文档之外**的结构化财报。

⭐⭐ 为什么必须有这个面（台账 §200 的结论）：
   旧的抽取面（`_extract_ruler_20261027.py`）的**金标是一个纯函数** `gold_of(标题, 正文)`
   ⇒ 不可约不确定性 = 0 ⇒ 任何忠实实现 96/96 ⇒ 它量的是**保真度**，⛔ 不能承载「超越老师」。
   本面的金标来自 `finance_pit`（**另一个数据源喂进来的**结构化财报），
   ⛔ 不是本文档的函数 ⇒ 天花板是**事实**，不是一条正则。

## 金标口径（全部**实测核对过**，⛔ 不是假设）
`finance_pit` 的 income / cash_flow 存的是**单季值**（2026-06-30 那一行 = Q2 单季），
`balance` 是**时点值**。实测（000011 / 000014 / 000007，三家逐分不差）：
  · 营业收入 H1      = Q1.operating_revenue + Q2.operating_revenue        == 报告「营业收入（元）」
  · 归母净利润 H1    = Q1.np_parent_company_owners + Q2.np_parent_company_owners
  · 经营现金流净额 H1 = Q1.net_operate_cash_flow + Q2.net_operate_cash_flow
  · 总资产           = balance.total_assets（时点，⛔ 不求和）

## 四道硬自证（任何一道不过 ⇒ rc=2，⛔ 不落盘）
① **双源**：`finance_pit` 的 `total_assets` vs `fundamental_indicators`（另一张表）逐家相等率 ≥ 99%
② **可解性**：金标的**格式化写法**必须真的出现在喂给模型的文本里（否则这题无解，剔除并计数）
③ **算术**：Q1/Q2 两行必须都在（缺一行 ⇒ 这题不参与，⛔ 不许拿 Q1 顶 H1）
④ **负控**：把一题的金标改一个数，可解性检查必须变**假**（证明 ② 不是恒真）

用法：python -X utf8 scripts/_finface_build_20261030.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sqlite3
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "logs/tmp/_mc4/finface_20261030"
DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
PERIOD = "2026-06-30"
YEAR = 2026
HEAD_CHARS = 12000          # ⚠ 实测：456/456 篇的「主要会计数据」都出现在 8356 字符以内
# ⚠⚠ **题面 = 从「主要会计数据」起切 2000 字符**，⛔ 不是整篇 12k ——
#   原因（硬约束，不是我偏好）：学生 7B 的上下文装不下 12k 字符（≈8k token）。
#   若两臂吃不同长度的上下文，比的就不是模型。⇒ 用**确定性路由**切同一片，两臂逐字相同。
#   ⛔ 这不是给谁开小灶：路由只用「主要会计数据」这个标题串，两臂同一份；而且它把难处从
#   「在 15 万字里找表」降成了「读一张表」——所以**规则天花板 B2 会在同一切片上重测**。
SLICE_CHARS = 2000
# ⚠ 2026-10-30：`--slice N` 可建**另一个面**（不同切片长度 = 不同面，各自独立预注册/sha）。
#   默认 2000 逐字保持旧行为 ⇒ §201 的 350 题与它们的 sha 不受影响。
#   为什么要 900：实测训练器 `full.seq=1024`，2000 字切片的题面中位 **1440 token** ⇒
#   `encode()` 从左边砍题面 ⇒ **120/120 行被砍、100% 砍掉了「主要会计数据」标签**（台账 §202.2）。
#   而 900 字切片的题面中位 **829 token**、四格**仍 350/350 可解** ⇒ 装得进 1024。
FIELDS = ("营业收入_元", "归母净利润_元", "经营现金流净额_元", "总资产_元")

LABELS = {
    "营业收入_元": ("营业收入（元）", "营业收入(元)", "营业收入 （元）"),
    "归母净利润_元": ("归属于上市公司股东的净利润（元）", "归属于上市公司股东的净利 润（元）",
                    "归属于上市公司股东的净利润(元)"),
    "经营现金流净额_元": ("经营活动产生的现金流量净额（元）", "经营活动产生的现金流量净 额（元）",
                       "经营活动产生的现金流量净额(元)"),
    "总资产_元": ("总资产（元）", "总资产(元)"),
}


def fmt_forms(v: float) -> list[str]:
    """金标在正文里可能的写法（⚠ 只认这几种，⛔ 不靠「像不像数」）。"""
    if v is None:
        return []
    out = {"{:,.2f}".format(v), "{:.2f}".format(v)}
    if abs(v - round(v)) < 1e-6:
        out |= {"{:,.0f}".format(v), "{:.0f}".format(v)}
    out |= {"{:,.2f}".format(v).replace(",", ""), "{:.2f}".format(v).replace(",", "")}
    return sorted(out)


def build(slice_chars: int = SLICE_CHARS, tag: str = ""):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = c.execute(
        "select symbol, ann_date, title, content from apocdata_announcements "
        "where title like '%半年度报告%' and content is not null").fetchall()
    # 同一 (symbol, ann_date) 可能同时有「全文」和「摘要」⇒ 留最长的那一篇
    best = {}
    for s, d, t, txt in rows:
        k = (s, d)
        if k not in best or len(txt) > len(best[k][2]):
            best[k] = (t, d, txt)
    print("[源] 半年报类公告 %d 条 ⇒ 去重 (symbol, ann_date) 后 %d 题候选" % (len(rows), len(best)))

    tasks, drop = [], {"无主要会计数据块": 0, "PIT缺行": 0, "金标不可解": 0, "无现金流行": 0}
    for (s, d), (title, _, txt) in sorted(best.items()):
        head = txt[:HEAD_CHARS]
        pos = txt.find("主要会计数据")
        if pos < 0 or pos >= HEAD_CHARS:
            drop["无主要会计数据块"] += 1
            continue
        slice_txt = txt[max(0, pos - 100): pos - 100 + slice_chars]
        code = s + (".SZ" if s[0] in "03" else ".SH")
        pay = {}
        for per in ("2026-03-31", PERIOD):
            for tb in ("income", "cash_flow", "balance"):
                r = c.execute("select payload_json from finance_pit where code=? and statDate=? and table_name=?",
                              (code, per, tb)).fetchone()
                if r:
                    pay[(per, tb)] = json.loads(r[0].replace("NaN", "null"))
        q1i, q2i = pay.get(("2026-03-31", "income")), pay.get((PERIOD, "income"))
        q1c, q2c = pay.get(("2026-03-31", "cash_flow")), pay.get((PERIOD, "cash_flow"))
        bal = pay.get((PERIOD, "balance"))
        if not (q1i and q2i and bal):
            drop["PIT缺行"] += 1
            continue
        if not (q1c and q2c):
            drop["无现金流行"] += 1
            continue
        try:
            gold = {
                "营业收入_元": round(float(q1i["operating_revenue"]) + float(q2i["operating_revenue"]), 2),
                "归母净利润_元": round(float(q1i["np_parent_company_owners"]) + float(q2i["np_parent_company_owners"]), 2),
                "经营现金流净额_元": round(float(q1c["net_operate_cash_flow"]) + float(q2c["net_operate_cash_flow"]), 2),
                "总资产_元": round(float(bal["total_assets"]), 2),
            }
        except (KeyError, TypeError):
            drop["PIT缺行"] += 1
            continue
        # ② 可解性：四格的金标写法都要在**喂给模型的这一片**里（⛔ 不是整篇）
        solve = {f: any(x in slice_txt for x in fmt_forms(gold[f])) for f in FIELDS}
        if not all(solve.values()):
            drop["金标不可解"] += 1
            continue
        tasks.append({
            "id": "fin_%s_%s" % (s, d),
            "symbol": s, "ann_date": d, "title": title,
            "input": "=== 公告标题 ===\n%s\n=== 财报节选 ===\n%s" % (title, slice_txt),
            "criteria": {"fields": gold, "period": PERIOD},
            "_pub": (q2i or {}).get("pubDate"),
        })

    print("[剔除] %r" % drop)

    # ⚠ **同文去重**：同一家可能同时有「全文」和「摘要」，正文前 400 字去空白后**一模一样**
    #    ⇒ 那是**同一个样本的两种排版**，⛔ 不是两道独立题（重复样本会虚高有效 n）。
    seen, dedup = {}, []
    for t in tasks:
        key = re.sub(r"\s+", "", t["input"].split("=== 财报节选 ===\n", 1)[1])[:400]
        if key in seen:
            continue
        seen[key] = t["id"]
        dedup.append(t)
    n_dupe = len(tasks) - len(dedup)
    tasks = dedup
    print("[同文去重] 去掉 %d 道（同一正文的另一份排版）" % n_dupe)
    print("[域] 可用题 %d" % len(tasks))
    if not tasks:
        print("⛔ 零题 ⇒ 停")
        return 2

    # ① 双源核对：PIT.total_assets vs fundamental_indicators.total_assets（另一张表、另一条喂数通路）
    n = ok = 0
    for t in tasks:
        r = c.execute("select total_assets from fundamental_indicators where code=? and report_date=?",
                      (t["symbol"], PERIOD)).fetchone()
        if not r or r[0] is None:
            continue
        n += 1
        if abs(float(r[0]) - t["criteria"]["fields"]["总资产_元"]) <= max(1.0, abs(r[0]) * 1e-6):
            ok += 1
    print("[自证①双源] fundamental_indicators 可比 %d 家 · 与 PIT 总资产一致 %d（%.1f%%）"
          % (n, ok, 100.0 * ok / n if n else 0))
    if n and ok / n < 0.99:
        print("⛔ 双源一致率 < 99% ⇒ 金标来源本身可疑 ⇒ 停")
        return 2

    # ④ 负控：把一题的金标 +1 元 ⇒ 可解性必须变假（证明②不是恒真）
    t0 = tasks[0]
    head0 = t0["input"].split("=== 财报节选 ===\n", 1)[1]
    falsified = 0
    for f in FIELDS:
        v = t0["criteria"]["fields"][f]
        bumped = dict(t0["criteria"]["fields"]); bumped[f] = v + 1.0
        if not any(x in head0 for x in fmt_forms(bumped[f])):
            falsified += 1
    print("[自证④负控] 金标 +1 元后「仍在文本里」的格数 = %d/%d（要 0，否则②是恒真）"
          % (len(FIELDS) - falsified, len(FIELDS)))
    if falsified != len(FIELDS):
        print("⛔ 负控不过：至少一格改坏后仍能在文本里找到 ⇒ 可解性检查恒真 ⇒ 停")
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / ("tasks_finface%s_20261030.jsonl" % tag)
    p.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks), encoding="utf-8")
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    (OUT / ("FINFACE_META%s.json" % tag)).write_text(json.dumps({
        "_what": "财报数字面：从半年报正文读出四个数；金标 = finance_pit 结构化财报（文档之外）",
        "_period": PERIOD, "_head_chars": HEAD_CHARS,
        "_gold_rule": "income/cash_flow 的 statDate 行是单季 ⇒ H1 = Q1+Q2；balance 是时点 ⇒ 直接取",
        "_n": len(tasks), "_drop": drop,
        "_sha256": sha, "_db": DB,
        "_double_source": {"comparable": n, "agree": ok},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[落盘] %s · %d 行 · sha256 %s" % (p.name, len(tasks), sha[:16]))
    c.close()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", type=int, default=SLICE_CHARS,
                    help="切片字符数；默认 2000 逐字保持旧面（⛔ 别静默改默认）")
    _a = ap.parse_args()
    sys.exit(build(slice_chars=_a.slice, tag="" if _a.slice == SLICE_CHARS else "_s%d" % _a.slice))
