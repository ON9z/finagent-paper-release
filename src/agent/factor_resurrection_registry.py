"""死因子复活登记簿 (factor_resurrection_registry)。

问题 (L11/L4 缺陷): 30+ 轮因子证伪后, 记忆层存的是「结论快照」(因子X死), 不存
「推理链+条件」(怎么死的 / 依赖什么假设 / 假设变了会不会活)。后果是 LLM 研究员
(factor_researcher) 反复重排同一批已死因子——「作用对象不存在」的空转。

本登记簿把每个死因子显式记录为:
  - death_category:   死因分类 (6 类, 见 DEATH_CATEGORIES)
  - death_detail:     一句话死因 (可追溯)
  - revive_condition: 复活条件 (可测试、可人审)
  - review_cadence:   复查节奏 (never / quarterly / oos_2mo / data_fixed / cost_sensitivity)
  - revived:          是否已复活 (默认 false, 人审改)

CLI:
  python -m src.agent.factor_resurrection_registry list [--category X] [--revivable]
  python -m src.agent.factor_resurrection_registry check
  python -m src.agent.factor_resurrection_registry register --name X --category Y \
      --detail "..." --revive "..." [--cadence quarterly]

record-only: 只写 docs/factor-resurrection-registry.json, 不碰任何执行账本。
目标函数对齐: docs/objective-function.md — L3 搜索真 alpha 不该重排已死因子,
本登记簿是「死因子既不死灰复燃、也不被遗忘」的机制。
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date
from typing import Optional

REGISTRY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "docs", "factor-resurrection-registry.json",
)

DEATH_CATEGORIES = {
    "data_defect": "数据本体错(前视泄漏/幸存者/量纲/复权口径), 修数据后因子本身可能有效 → 最高优先级复查",
    "data_wall": "数据不可得无法回测(不是证伪), 数据源修复后应重测",
    "cost_kill": "毛超额被(可能过高估计的)成本吃掉, 成本敏感性重判后可能复活 → 假阴性嫌疑",
    "regime_tailwind": "全样本正但 DSR fail / regime 顺风, 条件化后可能有效 → 走 NARROW/条件化",
    "beta_disguise": "有超额但是风险补偿(小盘/低波/动量β)不是 alpha, 应降级为 β 暴露而非选股信号",
    "truly_dead": "免费公开信息已定价, 真无 alpha, 除非换另类数据/范式否则不复测",
}

# 可复活类别 (check 命令优先列出, 供人审判断复活条件是否已满足)
REVIVABLE = {"data_defect", "data_wall", "cost_kill", "regime_tailwind"}


def _load() -> dict:
    if not os.path.exists(REGISTRY_PATH):
        return {"factors": {}, "updated": None}
    try:
        with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        print(f"[warn] 登记簿读取失败, 返回空: {e}")
        return {"factors": {}, "updated": None}


def _save(data: dict) -> None:
    data["updated"] = date.today().isoformat()
    os.makedirs(os.path.dirname(REGISTRY_PATH), exist_ok=True)
    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def register(name: str, category: str, detail: str, revive: str,
             cadence: str = "quarterly") -> None:
    """登记/更新一个死因子。category 必须是 DEATH_CATEGORIES 之一。"""
    if category not in DEATH_CATEGORIES:
        raise ValueError(f"unknown category {category!r}, 可选 {sorted(DEATH_CATEGORIES)}")
    data = _load()
    factors = data.setdefault("factors", {})
    factors[name] = {
        "name": name,
        "death_category": category,
        "death_detail": detail,
        "revive_condition": revive,
        "review_cadence": cadence,
        "revived": False,
        "last_review": date.today().isoformat(),
    }
    _save(data)
    print(f"[ok] 登记 {name} (死因={category})")


def list_factors(category: Optional[str] = None, revivable_only: bool = False) -> list[dict]:
    data = _load()
    out = list(data.get("factors", {}).values())
    if category:
        out = [f for f in out if f["death_category"] == category]
    if revivable_only:
        out = [f for f in out if f["death_category"] in REVIVABLE]
    return sorted(out, key=lambda f: f["name"])


def check() -> dict:
    """找出「可能值得复查」的因子, 按可复活优先级分组。

    返回 {category: [(name, revive_condition, death_detail), ...]}
    — 供人审判断哪个复活条件已满足, 把人审从「重证死因子」变成「查复活条件」。
    """
    data = _load()
    factors = list(data.get("factors", {}).values())
    grouped: dict[str, list] = {}
    for f in factors:
        cat = f["death_category"]
        grouped.setdefault(cat, []).append(f)
    return grouped


def _print_list(category: Optional[str], revivable_only: bool) -> None:
    rows = list_factors(category, revivable_only)
    if not rows:
        print("(空) 无匹配因子。")
        return
    print(f"{'因子':<20} {'死因':<18} {'复活':<6} 死因一句话")
    print("-" * 90)
    for f in rows:
        print(f"{f['name']:<20} {f['death_category']:<18} {'✓' if f.get('revived') else '':<6} "
              f"{f['death_detail']}")


def drift_stats() -> dict:
    """结论漂移/校准指标 (L5 元学习): 我们的「死结论」有多少后来被推翻(revived)。

    revived/total = 假阴性率下界: 越高说明「判死」越不可靠(校准差), 需要收紧死结论口径。
    revivable/total = 仍在等待复活条件满足的比例(前瞻压力)。
    """
    data = _load()
    factors = list(data.get("factors", {}).values())
    total = len(factors)
    revived = sum(1 for f in factors if f.get("revived"))
    revivable = sum(1 for f in factors if f["death_category"] in REVIVABLE)
    by_cat: dict[str, int] = {}
    for f in factors:
        by_cat[f["death_category"]] = by_cat.get(f["death_category"], 0) + 1
    return {"total": total, "revived": revived, "revivable": revivable,
            "revive_rate": round(revived / total, 3) if total else 0.0,
            "by_category": by_cat}


def _print_check() -> None:
    st = drift_stats()
    print(f"== 结论校准 (L5): 共 {st['total']} 死结论, 已复活 {st['revived']}, "
          f"漂移率 {st['revive_rate']:.1%} (越高=判死越不可靠), 可复活候选 {st['revivable']} ==\n")
    grouped = check()
    print("== 可复活优先 (data_defect / data_wall / cost_kill / regime_tailwind) ==\n")
    for cat in REVIVABLE:
        for f in grouped.get(cat, []):
            print(f"■ {f['name']}  [{cat}]")
            print(f"    死因: {f['death_detail']}")
            print(f"    复活条件: {f['revive_condition']}")
            print(f"    复查节奏: {f['review_cadence']} | 上次复查 {f.get('last_review', '-')}\n")
    print("== 保持死亡 / 降级 β (truly_dead / beta_disguise) ==\n")
    for cat in ("beta_disguise", "truly_dead"):
        for f in grouped.get(cat, []):
            print(f"□ {f['name']}  [{cat}] {f['revive_condition']}")
    print()


def main() -> None:
    p = argparse.ArgumentParser(description="死因子复活登记簿")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_list = sub.add_parser("list", help="列出死因子")
    s_list.add_argument("--category", choices=sorted(DEATH_CATEGORIES), default=None)
    s_list.add_argument("--revivable", action="store_true", help="只列可复活类别")

    sub.add_parser("check", help="按可复活优先级分组列出, 供人审判断复活条件")

    s_reg = sub.add_parser("register", help="登记/更新一条")
    s_reg.add_argument("--name", required=True)
    s_reg.add_argument("--category", required=True, choices=sorted(DEATH_CATEGORIES))
    s_reg.add_argument("--detail", required=True)
    s_reg.add_argument("--revive", required=True)
    s_reg.add_argument("--cadence", default="quarterly")

    a = p.parse_args()
    if a.cmd == "list":
        _print_list(a.category, a.revivable)
    elif a.cmd == "check":
        _print_check()
    elif a.cmd == "register":
        register(a.name, a.category, a.detail, a.revive, a.cadence)


if __name__ == "__main__":
    main()
