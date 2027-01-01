# -*- coding: utf-8 -*-
"""Generate docs/mc4-conclusion-ledger-20261214.md from the JSONL ledger (stdlib only).

Run after editing docs/mc4-conclusion-ledger-20261214.jsonl:
    python -X utf8 scripts/build_ledger_md.py
"""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
JSONL = ROOT / "docs" / "mc4-conclusion-ledger-20261214.jsonl"
OUT = ROOT / "docs" / "mc4-conclusion-ledger-20261214.md"
DEFECTS = {
 "D1": "vol 口径（简单/对数；证据21根 vs 20根窗口）",
 "D2": "prem_peg 题面缺行业名",
 "D3": "diff 符号/顺序歧义",
 "D4": "ROE 期间错配（日频日期 vs 报告期）",
 "D5": "calc 子族轮换 i%3 恒为 2",
 "D6": "P2 训练答案过长被 seq 截掉事实",
 "D7": "CERT 正则误吃事实性 100%",
 "D8": "facts 与答案长度混杂",
 "D9": "dev 饱和（v4 0.99）",
 "D10": "由缺陷族贡献的假 GATE PASS",
 "D11": "程序写死训练题代码（模型记忆）",
 "D12": "A 面跨 schema 比较",
 "D13": "n=40 功效不足",
 "D14": "自建因子库（用户否决）",
 "D15": "单次/单 checkpoint 的解剖读数",
 "D16": "执行验证 ≠ 泛化（弱测试放过写死程序：v9 159/164 复测命中）",
 "D17": "题面 5-gram 泄漏判据被同模板占满（不同股票 0.912 假阳）⇒ 改行三元组重叠",
 "D18": "记号混用：C07「corrupt 66」是率 53/80=66% 却被写成计数（同列 clean 60/100、rebind 57/100 是计数）",
 "D24": "venv 壳崩(0xC0000005)≠真进程死 ⇒ chain 误判并并发起下一 GPU 阶段（23:23 事故）；修=`_mc4_run_guard.py`+nightwatch marker/child-wait/gpu-wait",
}
LABEL = {"retained": "保留", "instrument_confounded": "仪器混淆", "retracted": "撤回", "unverified": "未核"}
RULES = """## 规则
- 保留：≥E3 且缺陷不命中/已校正；必须带范围限定。
- 仪器混淆：命中缺陷且不可分离。
- 撤回：硬错误/直接反证。
- 未核：缺产物/需重训；不得当保留也不得当撤回。
- 无 claim_id 的新结论不入账；全局断言禁止。
"""

def esc(s):
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ").strip()

def main():
    rows = [json.loads(l) for l in JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]
    claims = [r for r in rows if not (r.get("verdict_norm") == "defect" or str(r.get("id", "")).startswith("D"))]
    defects = [r for r in rows if r not in claims]
    by = {k: [] for k in LABEL}
    for r in claims:
        for c in r.get("counts_as") or [r.get("verdict_norm")]:
            if c in by: by[c].append(r["id"])
    dd = dict(DEFECTS)
    for r in rows:
        for k, v in (r.get("defect_desc") or {}).items():
            dd[k] = v
    lines = ["# 结论台账（CLEL）2026-12-14", "",
             "> 本文件由 `scripts/build_ledger_md.py` 从 `docs/mc4-conclusion-ledger-20261214.jsonl` 生成；请改 JSONL 后重跑。",
             "> 状态计数可用 `python -X utf8 scripts/count_ledger.py` 复核（JSONL 29 行 = 28 条主张 + 1 条缺陷登记 + 1 条缺陷登记 D24）。", "",
             "## 状态汇总", "", "| 统一状态 | 条数 | ID |", "|---|---:|---|"]
    for k in ("retained", "instrument_confounded", "retracted", "unverified"):
        lines.append(f"| {LABEL[k]}（{k}） | {len(by[k])} | {', '.join(sorted(by[k]))} |")
    lines += [f"| 缺陷登记（不计入 28 条主张） | {len(defects)} | {', '.join(d['id'] for d in defects)} |", "",
              "## 缺陷登记", ""]
    for k in sorted(dd, key=lambda x: int(x[1:])):
        lines.append(f"- **{k}** {dd[k]}")
    lines += ["", "## 主张判定", "",
              "| id | 主张 | 缺陷 | 等级 | 统一状态 | 原始 status / judgment | 限定/理由 |",
              "|---|---|---|---|---|---|---|"]
    for r in claims:
        norm = r.get("verdict_norm", "")
        lines.append("| {id} | {claim} | {df} | {lvl} | {norm} | {st} / {ju} | {lim}; {why} |".format(
            id=r.get("id", ""), claim=esc(r.get("claim")), df=",".join(r.get("defects") or []) or "—",
            lvl=r.get("level", ""), norm=norm, st=esc(r.get("status")), ju=esc(r.get("judgment")),
            lim=esc(r.get("limits")), why=esc(r.get("reason"))))
    extra = [r for r in rows if r.get("audit")]
    if extra:
        lines += ["", "## 审计块（JSONL audit）", ""]
        for r in extra:
            lines.append(f"- **{r.get('id')}** " + esc(json.dumps(r["audit"], ensure_ascii=False)))
    lines += ["", RULES]
    OUT.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT} ({len(claims)} claims, {len(defects)} defects)")

if __name__ == "__main__":
    main()
