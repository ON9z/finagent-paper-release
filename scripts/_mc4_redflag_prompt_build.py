# -*- coding: utf-8 -*-
"""把 2.16 风险事件面板转成给 LLM 的分析/预测 prompts（内容判断，不考格式）。

任务：给定 as_of 财务摘要 + 过去 365 天历史风险公告统计，判断未来 180 天发生重大风险事件
（立案/处罚或监管措施/风险警示或退市/审计意见异常）的风险等级（高/中/低）并给出依据。
标签只在评测时用；prompt 不含未来信息与标签。
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"

FIELDS = [
    ("revenue", "营业收入", "元"),
    ("net_profit", "净利润", "元"),
    ("ocf", "经营现金流净额", "元"),
    ("roe", "ROE", "%"),
    ("net_margin", "净利率", "%"),
    ("gross_margin", "毛利率", "%"),
    ("rev_yoy", "营收同比", "%"),
    ("np_yoy", "净利同比", "%"),
    ("total_assets", "总资产", "元"),
    ("total_liability", "总负债", "元"),
    ("equity", "净资产", "元"),
    ("debt_ratio", "资产负债率", "比例"),
    ("ocf_to_np", "经营现金流/净利润", "比例"),
    ("ar_to_rev", "应收账款/营收", "比例"),
    ("inv_to_rev", "存货/营收", "比例"),
    ("goodwill_to_equity", "商誉/净资产", "比例"),
    ("cash_to_assets", "货币资金/总资产", "比例"),
    ("current_ratio", "流动比率", "比例"),
]


def fmt(v):
    if v is None:
        return "unknown"
    try:
        x = float(v)
        if abs(x) >= 1e8:
            return f"{x/1e8:.3f}亿"
        if abs(x) >= 1e4:
            return f"{x/1e4:.2f}万"
        return f"{x:.4g}"
    except Exception:
        return str(v)


def build_prompt(r: dict, style: str = "direct") -> str:
    f = r.get("features") or {}
    lines = [f"决策日：{r['as_of']}；标的代码：{r['symbol']}。",
             "请仅根据以下截至决策日已可见的信息，判断该股票在未来180天内是否会出现下列重大风险事件：立案调查、行政处罚或监管措施、风险警示/退市/终止上市、审计意见异常。"]
    if style == "cot":
        lines.append("请按以下步骤逐步分析（每一步都必须基于给定数字/字段，不得编造；不要使用未来信息）：")
        lines.append("步骤1 信息核对：概括关键财务数字与历史公告统计；")
        lines.append("步骤2 风险信号：逐项评估盈利能力/现金流/杠杆/应收与存货/商誉/历史风险事件；")
        lines.append("步骤3 反证与不确定性：指出可能推翻判断的因素或缺失数据；")
        lines.append("步骤4 最终判断：明确回答「是」或「否」，并给出0-100置信度。")
    else:
        lines.append("请明确回答「是」或「否」，给出0-100的置信度，并用2–4句话说明判断依据（必须基于给定数字/字段，不得编造）；不要使用未来信息。")
    lines.append("")
    lines.append("财务摘要（最近一期在决策日前已披露的财报）：")
    for k, name, unit in FIELDS:
        if k in f:
            v = f[k]
            if unit == "元":
                s = fmt(v) + "元"
            elif unit == "%":
                s = f"{float(v):.2f}%"
            else:
                s = f"{float(v):.3f}"
            lines.append(f"- {name}：{s}")
    lines.append(f"- 过去365天重大风险公告次数：{r.get('prior_major_365d', 0)}"
                 f"（类别：{','.join(r.get('prior_major_categories_365d') or []) or '无'}）")
    lines.append(f"- 过去365天全部严格事件公告次数：{r.get('prior_any_365d', 0)}")
    return "\n".join(lines)


def _sample(rows, n, seed, label_field="label_major_180d"):
    """分层抽样：先纳入高危正例（最多 n/2 或全部），其余用负例补齐；避免稀有正例被随机采样淹没。"""
    rng = random.Random(seed)
    if n <= 0 or len(rows) <= n:
        return list(rows)
    pos = [r for r in rows if r.get(label_field)]
    neg = [r for r in rows if not r.get(label_field)]
    n_pos = min(len(pos), max(1, n // 2))
    n_neg = min(len(neg), n - n_pos)
    out = rng.sample(pos, n_pos) + rng.sample(neg, n_neg)
    rng.shuffle(out)
    return out


def _sample_balanced(rows, n_pos, n_neg, seed):
    rng = random.Random(seed)
    pos = [r for r in rows if r.get("label_major_180d")]
    neg = [r for r in rows if not r.get("label_major_180d")]
    ps = rng.sample(pos, min(n_pos, len(pos)))
    ns = rng.sample(neg, min(n_neg, len(neg)))
    out = ps + ns
    rng.shuffle(out)
    return out


def selftest() -> int:
    r = {"id": "x", "symbol": "000001", "as_of": "2020-06-30", "features": {"revenue": 1e9, "roe": 15.0, "debt_ratio": 0.5}, "prior_major_365d": 1,
         "prior_major_categories_365d": ["investigation"], "prior_any_365d": 2}
    p = build_prompt(r)
    assert "决策日" in p and "2020-06-30" in p and "过去365天重大风险公告次数：1" in p and "营业收入" in p
    print("REDFLAG_PROMPT_SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--panel", default=str(TMP / "_redflag_panel_grouped.jsonl"))
    ap.add_argument("--out-dir", default=str(TMP / "redflag_llm_grouped_direct"))
    ap.add_argument("--train-n", type=int, default=400)
    ap.add_argument("--test-n", type=int, default=300)
    ap.add_argument("--calib-n", type=int, default=200)
    ap.add_argument("--label", default="label_first_180d")
    ap.add_argument("--style", choices=["direct", "cot"], default="direct")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    rows = [json.loads(l) for l in pathlib.Path(a.panel).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = pathlib.Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    by_split = collections.defaultdict(list)
    for r in rows:
        r["prompt"] = build_prompt(r, style=a.style)
        by_split[r["split"]].append(r)
    # train/calib/test: stratified sampling for LLM samples (explicitly case-control; full panel used for rules/ML)
    tr = _sample(by_split.get("train", []), a.train_n, 20261218, a.label)
    te = _sample(by_split.get("test", []), a.test_n, 20261219, a.label)
    ca = _sample(by_split.get("calib", []), a.calib_n, 20261220, a.label)
    for name, rs in (("train", tr), ("calib", ca), ("test", te)):
        with (out / f"{name}_prompts.jsonl").open("w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps({"id": r["id"], "symbol": r["symbol"], "as_of": r["as_of"],
                                     "prompt": r["prompt"], "label_major_180d": r["label_major_180d"],
                                     "label_first_180d": r.get("label_first_180d", 0),
                                     "label": r.get(a.label, 0),
                                     "future_major_categories": r.get("future_major_categories", [])},
                                    ensure_ascii=False) + "\n")
    man = {"ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"), "panel": a.panel,
           "label": a.label, "style": a.style,
           "counts": {k: len(v) for k, v in (("train", tr), ("calib", ca), ("test", te))},
           "pos": {k: sum(x.get(a.label, 0) for x in v) for k, v in (("train", tr), ("calib", ca), ("test", te))}}
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("PROMPTS_BUILT", json.dumps(man, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
