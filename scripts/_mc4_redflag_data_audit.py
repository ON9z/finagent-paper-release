# -*- coding: utf-8 -*-
"""2.16 财报/公告审计红旗 — 数据/标签可行性只读审计。

用法:
  python -X utf8 scripts/_mc4_redflag_data_audit.py --out logs/tmp/_mc4/_redflag_data_audit.json
  python -X utf8 scripts/_mc4_redflag_data_audit.py --selftest

只读 DB；不写训练数据、不调 API、不碰 GPU。输出数据覆盖、事件标签粗筛、时间对齐约束与 go/no-go 数据闸。
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import json
import pathlib
import re
import sqlite3
import time

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT_DEFAULT = "logs/tmp/_mc4/_redflag_data_audit.json"

# 事件标签字典（v1 草案）：按标题规则粗筛，仅作可行性统计；正式标签需人工复核 + 时间对齐。
# 注意：问询/诉讼/质押/减值/关联交易/资金占用大量为日常公告，不能直接当严格正例。
EVENT_RULES = [
    {"key": "investigation", "name": "立案调查", "strict": True,
     "include": [r"立案告知书", r"立案通知书", r"立案调查", r"收到.*立案"],
     "exclude": [r"结案", r"公安机关", r"进展", r"风险提示", r"延期", r"说明", r"更正", r"撤销", r"配合调查", r"约谈", r"问询"]},
    {"key": "penalty", "name": "行政处罚/监管措施", "strict": True,
     "include": [r"行政处罚", r"行政监管措施", r"监管措施", r"警示函", r"监管函", r"公开谴责"],
     "exclude": [r"最近五年", r"未被.*(处罚|监管)", r"不存在.*(处罚|监管)", r"没有.*(处罚|监管)", r"整改情况", r"历史.*(处罚|监管)"]},
    {"key": "risk_warning", "name": "风险警示/退市风险", "strict": True,
     "include": [r"风险警示", r"退市风险", r"暂停上市", r"重大违法强制退市", r"可能.*退市"],
     "exclude": [r"进展", r"继续实施", r"第[二三四五六七八九十0-9]+次", r"撤销", r"申请撤销"]},
    {"key": "delisting", "name": "退市/终止上市", "strict": True,
     "include": [r"进入退市整理期", r"退市整理期", r"终止上市", r"摘牌"],
     "exclude": [r"风险提示", r"可能", r"第[二三四五六七八九十0-9]+次", r"撤销", r"退市风险警示"]},
    {"key": "correction", "name": "更正/业绩修正", "strict": True,
     "include": [r"业绩预告.*(修正|更正)", r"业绩快报.*(修正|更正)", r"前期会计差错更正", r"会计差错更正", r"追溯调整", r"追溯重述"],
     "exclude": [r"权益分派", r"利润分配", r"分红", r"上市公告书", r"招股", r"关联交易", r"补充更正", r"会议", r"法律意见"]},
    {"key": "audit_opinion", "name": "审计意见异常", "strict": True,
     "include": [r"保留意见", r"无法表示意见", r"否定意见"],
     "exclude": [r"无保留", r"已消除", r"审核报告", r"内部控制", r"内控", r"修订版", r"监事会", r"强调事项段.*无保留"]},
    {"key": "inquiry", "name": "问询函（含再融资问询）", "strict": False,
     "include": [r"问询函", r"问询"],
     "exclude": []},
    {"key": "fund_occupation", "name": "资金占用（含汇总表/日常）", "strict": False,
     "include": [r"资金占用"],
     "exclude": []},
    {"key": "litigation", "name": "诉讼/仲裁", "strict": False,
     "include": [r"重大诉讼", r"仲裁", r"诉讼"],
     "exclude": []},
    {"key": "freeze", "name": "冻结", "strict": False,
     "include": [r"冻结"],
     "exclude": []},
    {"key": "pledge", "name": "质押", "strict": False,
     "include": [r"质押"],
     "exclude": []},
    {"key": "impairment", "name": "减值", "strict": False,
     "include": [r"减值"],
     "exclude": []},
    {"key": "related_party", "name": "关联交易", "strict": False,
     "include": [r"关联交易"],
     "exclude": []},
]


def classify_title(title: str) -> list[str]:
    """返回命中的事件 key 列表（按规则 include/exclude）。"""
    t = title or ""
    hits = []
    for rule in EVENT_RULES:
        inc = any(re.search(p, t) for p in rule["include"])
        exc = any(re.search(p, t) for p in rule["exclude"])
        if inc and not exc:
            hits.append(rule["key"])
    return hits


def summarize_announcements(rows):
    """rows: list of dict(symbol, ann_date, title, content_chars)."""
    dates = sorted({r["ann_date"] for r in rows if r.get("ann_date")})
    cats = collections.Counter()
    strict_events_by_cat = collections.Counter()
    broad_events_by_cat = collections.Counter()
    strict_symbols = collections.defaultdict(set)
    strict_pairs = collections.defaultdict(set)  # (symbol, ann_date) 去重
    broad_symbols = collections.defaultdict(set)
    monthly = collections.Counter()
    for r in rows:
        d = r.get("ann_date") or ""
        monthly[d[:7]] += 1
        hits = classify_title(r.get("title", ""))
        for k in hits:
            rule = next(x for x in EVENT_RULES if x["key"] == k)
            cats[k] += 1
            if rule["strict"]:
                strict_events_by_cat[k] += 1
                strict_symbols[k].add(r.get("symbol"))
                strict_pairs[k].add((r.get("symbol"), d))
            else:
                broad_events_by_cat[k] += 1
                broad_symbols[k].add(r.get("symbol"))
    strict_rule_keys = [x["key"] for x in EVENT_RULES if x["strict"]]
    strict_union_symbols = set().union(*[strict_symbols[k] for k in strict_rule_keys]) if strict_rule_keys else set()
    strict_union_pairs = set().union(*[strict_pairs[k] for k in strict_rule_keys]) if strict_rule_keys else set()
    broad_union_pairs = set()
    for k in strict_rule_keys:
        broad_union_pairs |= strict_pairs[k]
    for k in [x["key"] for x in EVENT_RULES if not x["strict"]]:
        broad_union_pairs |= set()
    # broad union: include non-strict title matches keyed by (symbol, ann_date, key) as loose count
    broad_loose = set()
    for r in rows:
        for k in classify_title(r.get("title", "")):
            broad_loose.add((r.get("symbol"), r.get("ann_date"), k))
    per_rule = {}
    for rule in EVENT_RULES:
        k = rule["key"]
        per_rule[k] = {"name": rule["name"], "strict": bool(rule["strict"]),
                       "title_hits": cats.get(k, 0),
                       "unique_symbols": len(strict_symbols[k] if rule["strict"] else broad_symbols[k]),
                       "unique_company_dates": len(strict_pairs[k]) if rule["strict"] else None}
    return {
        "n_rows": len(rows),
        "n_symbols": len({r.get("symbol") for r in rows if r.get("symbol")}),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "n_days_span": ((_dt.date.fromisoformat(dates[-1]) - _dt.date.fromisoformat(dates[0])).days + 1) if len(dates) >= 2 else 0,
        "months": dict(sorted(monthly.items())),
        "per_rule": per_rule,
        "strict_rule_keys": strict_rule_keys,
        "strict_union_unique_symbols": len(strict_union_symbols),
        "strict_union_company_dates": len(strict_union_pairs),
        "broad_loose_events": len(broad_loose),
    }


def audit_db(db=DB):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    out = {"audited_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "db": db, "tables": {}}
    # 1) finance_pit coverage
    fp = {}
    for r in cur.execute(
        "SELECT table_name, COUNT(*) AS n, COUNT(DISTINCT code) AS codes, "
        "MIN(pubDate) AS min_pub, MAX(pubDate) AS max_pub, "
        "MIN(statDate) AS min_stat, MAX(statDate) AS max_stat, "
        "SUM(CASE WHEN payload_json IS NULL OR payload_json='' THEN 1 ELSE 0 END) AS empty_payload "
        "FROM finance_pit GROUP BY table_name"):
        fp[r["table_name"]] = dict(r)
    out["tables"]["finance_pit"] = fp
    # 2) ths tables
    ths = {}
    for t in ["ths_income_statements", "ths_balance_sheets", "ths_cash_flow_statements"]:
        r = cur.execute(
            f"SELECT COUNT(*) AS n, COUNT(DISTINCT ticker) AS codes, "
            f"MIN(report_date_ms) AS min_report_ms, MAX(report_date_ms) AS max_report_ms, "
            f"MIN(period_end_ms) AS min_period_ms, MAX(period_end_ms) AS max_period_ms FROM {t}").fetchone()
        ths[t] = dict(r)
    out["tables"]["ths"] = ths
    # 3) announcements
    rows = []
    for r in cur.execute("SELECT symbol, ann_date, publish_time, category, title, length(content) AS content_chars FROM apocdata_announcements"):
        rows.append({"symbol": r["symbol"], "ann_date": r["ann_date"], "publish_time": r["publish_time"],
                     "category": r["category"], "title": r["title"], "content_chars": r["content_chars"]})
    ann = summarize_announcements(rows)
    ann["categories"] = dict(collections.Counter(r["category"] for r in rows))
    ann["unique_titles"] = len({r["title"] for r in rows})
    ann["rows_with_content"] = sum(1 for r in rows if (r.get("content_chars") or 0) > 0)
    out["tables"]["apocdata_announcements"] = ann
    # 4) schema comparisons / caveats
    try:
        out["schema_notes"] = {
            "finance_pit_canonical_choice": "finance_pit (as_of/statDate/pubDate 齐全；覆盖 5522 只；2005-2026)",
            "ths_limitations": "ths 表 report_date_ms 与 period_end_ms 存在异常（示例 000001 2025Q2 report_date 为 2026-08-14、period_end 为 2025-06-29）；只能作辅助/对照，先不混主源",
            "announcements_only_2026": "apocdata_announcements 仅覆盖 2026-05-18..2026-12-02（约 6.5 个月），无 2024/2025 历史公告；不能支撑跨年份时间切分监督训练",
        }
    except Exception:
        pass
    con.close()
    # 5) go/no-go data gate
    n_strict = ann["strict_union_company_dates"]
    n_symbols = ann["strict_union_unique_symbols"]
    span_days = ann["n_days_span"]
    gates = {
        "strict_positive_company_dates": n_strict,
        "strict_positive_symbols": n_symbols,
        "announcement_span_days": span_days,
        "need_positive_ge_100": n_strict >= 100,
        "need_positive_ge_150": n_strict >= 150,
        "need_span_for_train_calib_test": span_days >= 365,
    }
    reasons = []
    if n_strict < 100:
        reasons.append(f"严格事件正例(公司-日期) {n_strict} < 100（顾问门槛：<100 停训，目标≥150）")
    elif n_strict < 150:
        reasons.append(f"严格事件正例(公司-日期) {n_strict} 未达目标≥150（仅超100硬停线）")
    if span_days < 365:
        reasons.append(f"公告历史仅 {span_days} 天（{ann['date_min']}..{ann['date_max']}），无法做跨年度 train/calib/test 时间切分")
    if not gates["need_span_for_train_calib_test"]:
        pass
    out["go_no_go_data"] = {
        "gates": gates,
        "feasible_for_supervised_training": bool(gates["need_positive_ge_150"] and gates["need_span_for_train_calib_test"]),
        "stop_reasons": reasons,
        "next_required": [
            "若继续 2.16 监督路线：先获用户授权后合法补充历史公告/事件标签（CNINFO/交易所公开历史；至少跨多年；不碰无授权/凭据）",
            "或先做系统+规则/工具链红旗证据链（不训练），用 15k 条 2026 公告做当前监测点",
            "补齐 PIT ST/历史行业/审计意见/重述标签前，不得把当前 stocks 快照回填历史",
        ],
    }
    return out


def selftest():
    rows = [
        {"symbol": "000001", "ann_date": "2026-06-01", "title": "关于收到中国证监会立案告知书的公告", "content_chars": 10},
        {"symbol": "000001", "ann_date": "2026-06-02", "title": "关于收到中国证监会立案告知书的公告", "content_chars": 10},
        {"symbol": "000002", "ann_date": "2026-06-03", "title": "2026年半年度业绩预告修正公告", "content_chars": 10},
        {"symbol": "000003", "ann_date": "2026-06-04", "title": "关于撤销其他风险警示的公告", "content_chars": 10},
        {"symbol": "000004", "ann_date": "2026-06-05", "title": "关于向特定对象发行股票的审核问询函回复", "content_chars": 10},
    ]
    s = summarize_announcements(rows)
    assert s["n_rows"] == 5
    assert s["per_rule"]["investigation"]["unique_company_dates"] == 2, s["per_rule"]["investigation"]
    assert s["per_rule"]["investigation"]["unique_symbols"] == 1
    assert s["per_rule"]["correction"]["title_hits"] == 1
    assert s["per_rule"]["risk_warning"]["title_hits"] == 0, "撤销风险警示不应算正例"
    assert s["per_rule"]["inquiry"]["strict"] is False
    # 分类器反例：泛词不能进 strict
    assert classify_title("关于召开股东大会的通知") == []
    assert classify_title("关于最近五年被证券监管部门和交易所采取处罚或监管措施的公告") == []
    print("REDFLAG_AUDIT_SELFTEST PASS", {"strict_company_dates": s["strict_union_company_dates"]})
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    res = audit_db()
    p = pathlib.Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    ann = res["tables"]["apocdata_announcements"]
    print("REDFLAG_AUDIT", json.dumps({
        "out": str(p),
        "ann_n": ann["n_rows"], "ann_symbols": ann["n_symbols"],
        "ann_dates": [ann["date_min"], ann["date_max"]], "span_days": ann["n_days_span"],
        "strict_company_dates": ann["strict_union_company_dates"],
        "strict_symbols": ann["strict_union_unique_symbols"],
        "strict_per_rule": {k: v["unique_company_dates"] for k, v in ann["per_rule"].items() if v["strict"]},
        "broad_per_rule": {k: v["title_hits"] for k, v in ann["per_rule"].items() if not v["strict"]},
        "go_no_go_data": res["go_no_go_data"],
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
