# -*- coding: utf-8 -*-
"""#357 桥接迁移: generation_audit.jsonl(11条) → factor_hypotheses 表。

背景: factor_generator 的候选落 `generated_factors/generation_audit.jsonl`(11条),
factor_researcher 的假设落 `factor_hypotheses` 表(6条), 两者 disjoint —— generator 候选
从未进表, researcher 的 A1-A5 闸门从未作用于 generator 候选。本脚本把 jsonl 候选迁入表,
使表成为唯一登记簿。

字段映射(见 docs/factor-357-migration-plan.md §3):
  jsonl.name          → 表.name + 表.factor(同值, jsonl 无独立 factor 字段)
  jsonl.rationale     → 表.rationale
  jsonl.reject_stage  → 表.status = f"rejected@{stage}"
  jsonl.reject_reason → 表.reject_reason = f"[{stage}] {reason}"
  jsonl.verdict/test_*/coverage/failed_gates/novelty_* → 表.metrics(JSON)
  jsonl.ts            → 表.created_at
  补空(表 NOT NULL 但 jsonl 无): params="{}"  direction=推断(见 DIRECTION_INFER)
                                  selection=0.1  horizon_days=5

幂等: 按 code_sha256 判重(已迁过则跳过)。可 --dry-run 预览。

用法:
    python -m scripts.migrate_357_bridge --dry-run
    python -m scripts.migrate_357_bridge
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

JSONL = Path(r"C:/Users/<USER>\finagent\generated_factors\generation_audit.jsonl")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# direction 从 rationale 语义推断(见脚本头 docstring 说明, 非实测)。genuine 判断:
#   "低X→好" = low(做多低X); "高X/净增/上调→好" = high(做多高X)。
DIRECTION_INFER = {
    "accrual_quality": "high",                # 低应计=高盈利质量 → 做多高质量
    "asset_growth_neg": "low",                # 低资产增长 → 做多低增长
    "peg_ratio": "low",                       # 低PEG → 做多低估值成长
    "analyst_net_upgrade_momentum": "high",   # 净上调 → 做多上调
    "insider_net_persistence": "high",        # 连续净增持 → 做多
    "profit_revenue_gap": "high",             # 增收更增利 → 做多
    "inventory_buildup": "low",               # 库存堆积=负向 → 做空(低库存)
    "flow_price_divergence": "high",          # 吸筹背离 → 做多
    "session_return_split": "high",           # 日内占比=建仓 → 做多
    "insider_accumulation": "high",           # 内部人吸筹 → 做多
}


def _load_jsonl() -> list[dict]:
    rows = []
    for line in JSONL.open(encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    # ⚠ 09-17 修 #125 配套: **输入形状校验**。本脚本是 jsonl(生成器词汇) → 表(researcher 词汇)
    # 的**适配器**, 归一化是它的职责; 但若上游哪天换了形状而适配器没跟上, 必须**响亮失败**
    # 而不是静默写出畸形数据(8 条 str verdict 就是这么进的库, 最后把 `--report` 打成必崩)。
    # jsonl 本体不改: 它是 factor_generator 的产物格式(顶层 verdict 本就是字符串)。
    import collections as _c
    shapes = _c.Counter(type(r.get("verdict")).__name__ for r in rows)
    print(f"[输入] {JSONL.name}: {len(rows)} 行, verdict 形状 {dict(shapes)}", flush=True)
    unknown = {k for k in shapes if k not in {"str", "dict", "NoneType"}}
    if unknown:
        raise SystemExit(
            f"[输入] ⚠ 出现未预期的 verdict 类型 {unknown} —— 适配器只认识 str/dict/None, "
            f"请先扩 _metrics_of 的归一化再跑(拒绝静默写出畸形 metrics)")
    return rows


def _metrics_of(r: dict) -> dict:
    keys = ["code_sha256", "verdict", "test_excess", "test_t", "coverage",
            "failed_gates", "novelty_max_corr", "novelty_most_similar",
            "redundant_risk", "note"]
    m = {k: r[k] for k in keys if k in r and r[k] not in (None, "")}
    # ⚠ 09-17 修 #125(写入端): jsonl 的顶层 `verdict` 是**字符串**('FAIL'), 而原生回测器
    # `factor_backtester._verdict()` 产出的是**字典**({verdict, failed_gates, dsr, ...})。
    # 原来这里逐字照搬 → `metrics["verdict"]` 出现两种形状, 消费方
    # `(m.get("verdict") or {}).get("verdict")` 在字符串上抛 AttributeError
    # (实测把 `--report` 打成必崩)。此处**归一成与原生一致的字典形状**, 兄弟字段同时保留。
    if isinstance(m.get("verdict"), str):
        _v = m["verdict"]
        m["verdict"] = {"verdict": _v,
                        "failed_gates": m.get("failed_gates") or [],
                        "_migrated_flat": True}
    m["_migration"] = {"direction_inferred": True, "params_defaulted": True,
                       "selection_defaulted": True, "horizon_defaulted": True}
    return m


def _row_of(r: dict) -> tuple:
    # ⭐⭐ 2026-09-30（账本 `A10`，用户授权裁；取决策页 `docs/decision-row-of-survived.md` 的**方案 B**）：
    #   存活候选**不该走这座桥**。⚠ 两条路都是错的（⭐ 决策页 §3 给的是【决定性】理由）：
    #     (a) 表的 `survived` 语义 = **人审通过**，而 generator 的 `status="survived"`
    #         = 回测 PASS/NARROW（**机器判**）⇒ ⭐ **同名异义** ⇒ 写进去 = **冒充「已过人审」**；
    #     (b) 写 `rejected@gen:unknown` 则把**活因子记成死因子** ✓
    #   ⇒ ⭐ 按本文件 `_load_jsonl()`（`:57-68`）的**既有惯例**（上游形状变了要**响亮失败**、
    #     ⛔ 不静默写畸形数据），同样**响亮失败** ✓
    #   ⚠ 代价可接受：存活因子暂不进表 —— ⭐ 而今天 **0 存活** ⇒ **零损失**；
    #     且这条 fail-loud 会**在第一次出现存活因子时立刻点名要「专用摄取路径」** ✓
    if "reject_stage" not in r:
        raise SystemExit(
            f"[输入] ⚠ 候选 {r.get('name')!r} 无 reject_stage (status={r.get('status')!r}) —— "
            f"这是**存活**候选, 桥的拒绝语义不适用于它。请为存活候选建专用摄取路径, "
            f"不要用本桥。详见 docs/decision-row-of-survived.md")
    stage = r.get("reject_stage", "unknown")
    name = r["name"]
    return (
        name,                                  # name
        name,                                  # factor(同值)
        "{}",                                  # params(补空)
        DIRECTION_INFER.get(name, "high"),     # direction(推断)
        0.1,                                   # selection(补空默认)
        5,                                     # horizon_days(补空默认)
        r.get("rationale", ""),                # rationale
        f"rejected@gen:{stage}",               # status(generator 来源)
        f"[{stage}] {r.get('reject_reason', '')}",  # reject_reason
        json.dumps(_metrics_of(r), ensure_ascii=False),  # metrics
        r.get("ts", ""),                       # created_at
        None,                                  # components
        None,                                  # logic_score
        None,                                  # semantic
    )


def _existing_sha256(conn) -> set[str]:
    out = set()
    for (m,) in conn.execute("SELECT metrics FROM factor_hypotheses WHERE metrics IS NOT NULL"):
        try:
            d = json.loads(m or "{}")
            if "code_sha256" in d:
                out.add(d["code_sha256"])
        except Exception:
            pass
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    dry = "--dry-run" in sys.argv[1:]

    rows = _load_jsonl()
    print(f"[读] jsonl {len(rows)} 条, 唯一 name {len({r['name'] for r in rows})} 个", flush=True)

    conn = sqlite3.connect(DB, timeout=30)
    try:
        existing = _existing_sha256(conn)
        n_new, n_skip = 0, 0
        inserts = []
        for r in rows:
            sha = r.get("code_sha256", "")
            if sha and sha in existing:
                n_skip += 1
                continue
            inserts.append(_row_of(r))
            n_new += 1

        print(f"[判] 新增 {n_new} 条, 已存在跳过 {n_skip} 条", flush=True)

        if dry:
            for row in inserts:
                print(f"  [dry] {row[0]:28s} status={row[7]:28s} {row[8][:40]}", flush=True)
            print("[完成] dry-run, 未落库", flush=True)
            return 0

        if inserts:
            conn.executemany(
                """INSERT INTO factor_hypotheses
                   (name, factor, params, direction, selection, horizon_days,
                    rationale, status, reject_reason, metrics, created_at,
                    components, logic_score, semantic)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                inserts,
            )
            conn.commit()
        print(f"[写] 落库 {len(inserts)} 条", flush=True)

        # 归一化历史裸 rejected → 按**来源**三分(修 09-17 #9: 原实现是单条盲 UPDATE
        # `WHERE status='rejected'`，不看 metrics 也不看 reason，会把 A4 作弊拦截与
        # schema/崩溃行一并误标成 A1，永久摧毁溯源)。
        #
        # 三分依据 = 写入方的实际来源(factor_researcher.py):
        #   _screening 拦截   → reject_reason 带「作弊/冗余拦截」前缀, metrics 为 NULL → A4
        #   _record_failed    → schema 非法 / 回测崩溃,   metrics 为 NULL         → legacy
        #                       ⭐ 2026-09-30（账本 A9，取方案①）—— ⚠ 这一行的标签
        #                       **不是「真正无法追溯」**，而是「**迁移期【推断】为 schema 类、
        #                       来源未被直接记录**」（⭐ 本注释上方自己就承认知道它的来源）✓
        #                       ⇒ 想聚「所有 schema 失败」要 `status IN ('rejected@res:schema',
        #                       'rejected@legacy')`，⛔ 单值 `=` 会漏 ✓
        #   其余(有 metrics)  → metrics.verdict.failed_gates 是 A1 多闸门闸名    → A1
        # 判据顺序不可换: 先排 A4(带作弊前缀), 再排无 metrics, 剩下才是可追溯的 A1。
        if not dry:
            n_a4 = conn.execute(
                "UPDATE factor_hypotheses SET status='rejected@res:A4' "
                "WHERE status='rejected' AND COALESCE(reject_reason,'') LIKE '%作弊%'"
            ).rowcount
            n_legacy = conn.execute(
                "UPDATE factor_hypotheses SET status='rejected@legacy' "
                "WHERE status='rejected' AND metrics IS NULL"
            ).rowcount
            n_a1 = conn.execute(
                "UPDATE factor_hypotheses SET status='rejected@res:A1' "
                "WHERE status='rejected' AND metrics IS NOT NULL"
            ).rowcount
            if n_a4 or n_legacy or n_a1:
                conn.commit()
                print(f"[归] 裸 rejected → A4={n_a4} / legacy={n_legacy} / A1={n_a1}", flush=True)
            # 兜底: 跑完仍剩裸 rejected 说明出现第四类来源, 必须 fail-loud 而不是静默吞掉
            leftover = conn.execute(
                "SELECT COUNT(*) FROM factor_hypotheses WHERE status='rejected'"
            ).fetchone()[0]
            if leftover:
                print(f"[归] ⚠ 仍有 {leftover} 条裸 rejected 无法归类 —— 新增了第 4 类拒绝来源, "
                      f"请先补进本三分映射再重跑", flush=True)

        # 验证
        total = conn.execute("SELECT COUNT(*) FROM factor_hypotheses").fetchone()[0]
        by_status = conn.execute(
            "SELECT status, COUNT(*) FROM factor_hypotheses GROUP BY status ORDER BY status"
        ).fetchall()
        print(f"[验] factor_hypotheses 总数 = {total}(期望 17 = 11 jsonl + 6 原有, 重叠0)", flush=True)
        for st, cnt in by_status:
            print(f"     {st:24s} {cnt}", flush=True)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
