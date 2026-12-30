# -*- coding: utf-8 -*-
"""未收口项的**阻塞分类器**（K 规则口径）—— `docs/audit-20261005/blocker-taxonomy-20261005.md` 的唯一生成器。

## 它是什么 / ⛔ 不是什么

- ✅ **只读诊断器**：读审计 JSON + 切片定义 + 账本，**打印**一张分类表。
- ⛔ 它**不是闸**、**不是守卫**、**⛔ 不生成待办**、**⛔ 不写任何文件**
  （受 `docs/anchor/MECH-FROZEN.md`：⛔ 不新增闸/不改机制/⛔ 不生成待办）。
  ⇒ 与 `scripts/mechanism_self_service.py` / `scripts/audit_actions_queue.py` 同类：**量**，不**管**。

## 判据来源（⛔ 不自编尺子）

- K1–K14 的含义：`docs/audit-staleness-20260925/AUDIT_BRIEF.md` §3 那张表（逐字）。
- 每条命中了哪些 K：审计自己写在记录里的 `k_rules` 字段。
- 「未收口」：`scripts/backlog_status.py` 的 `parse()`（本仓权威，⛔ 不手搓正则）。
- 人口：`docs/anchor/slices.json`（⚠ 只读，⛔ 不写 —— 机制冻结输入）。

用法：
    python -X utf8 scripts/blocker_taxonomy.py            # 全表
    python -X utf8 scripts/blocker_taxonomy.py --k2-only  # 只看挂在 K2 的
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import backlog_status as bs  # noqa: E402

AUDIT_DIR = ROOT / "docs" / "audit-staleness-20260925"
SLICES = ROOT / "docs" / "anchor" / "slices.json"

# ⚠ 逐字抄自 AUDIT_BRIEF.md §3（⛔ 改这里前先改那个文件 —— 两份手打副本必然分叉）
LEGEND = {
    "K1": "设计已定但未部署/未实现",
    "K2": "有待用户点名/待裁的动作还没点名",
    "K3": "未核（判不了）",
    "K4": "有到期日/定时器",
    "K5": "半个修复（同类只修一处，还剩别的）",
    "K6": "依赖另一个未闭项",
    "K7": "判据是「不成立/未复现」而没排除判据本身有问题",
    "K8": "它自己声明要继续跟踪",
    "K9": "判据/文档本身已腐烂（D3 命中）",
    "K10": "已判「不成立」但没留底",
    "K11": "「零对象」类",
    "K12": "被一个默认值挡着的隐患",
    "K13": "已闭但守卫是单向的",
    "K14": "带有效期/复审条款的裁决",
    "-": "审计未给（多为新立、从没被这道审计看过）",
}


def load_audit() -> list[dict]:
    """审计记录（`AUDIT-S*.json` + `APPLY-G1.json`）。⛔ 只读。"""
    recs: list[dict] = []
    files = sorted(AUDIT_DIR.glob("AUDIT-S*.json"))
    g1 = AUDIT_DIR / "APPLY-G1.json"
    if g1.exists():
        files.append(g1)
    for f in files:
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:            # ⚠ 不静默吞：打印，⛔ 不落盘
            print("  ⚠ skip %s: %s" % (f.name, e), file=sys.stderr)
            continue
        if isinstance(j, dict):
            j = j.get("items") or j.get("records") or list(j.values())
        for r in j:
            if isinstance(r, dict) and r.get("id"):
                recs.append(r)
    return recs


def by_id(recs: list[dict]) -> dict[str, dict]:
    d: dict[str, dict] = {}
    for r in recs:
        d.setdefault(str(r["id"]).lstrip("#"), r)   # ⚠ 首个胜出（与 09-25 审计口径一致）
    return d


def slices() -> list[str]:
    j = json.loads(SLICES.read_text(encoding="utf-8"))
    # ⚠ 片集里的 id 可能带【节名@id】限定 —— 那是撞号的裸 id（见 `_ask_deepseek_recluster_*.py`
    #   的撞号处置）。⛔ 不剥掉 `@` 后段 ⇒ 那条与 `live_items()` 的键对不上 ⇒ **静默落选**
    #   （准则 10：「没跑」≠「通过」；准则 05：单向断言看不见这一类丢失）。
    return [str(i).split("@")[0] for s in j["slices"] for i in s["ids"]]


def live_items() -> dict[str, tuple[str, dict]]:
    """账本里【未收口】的 id → (节标题, item)。⚠ 权威 = `backlog_status.parse()`。"""
    out: dict[str, tuple[str, dict]] = {}
    for sec in bs.parse()["sections"]:
        for it in sec["items"]:
            if bs.is_open_item(it):
                out.setdefault(str(it["id"]).lstrip("#"), (sec["title"], it))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k2-only", action="store_true", help="只看命中 K2 的条目")
    a = ap.parse_args()

    recs = load_audit()
    D = by_id(recs)
    ids = slices()
    live = live_items()
    live_slice = [i for i in ids if str(i).lstrip("#") in live]

    print("# 未收口阻塞分类（人口：审计 %d 条 · 切片 %d 个 id · 在盘 %d 条）\n"
          % (len(recs), len(ids), len(live_slice)))

    # ── A. 全人口分布 ──
    cnt: collections.Counter = collections.Counter()
    for r in recs:
        for k in (r.get("k_rules") or ["-"]):
            cnt[k] += 1
    print("## A. 全审计人口的 K 分布\n")
    print("| K | 含义 | 次数 |")
    print("|---|---|---|")
    for k, n in cnt.most_common():
        print("| %s | %s | **%d** |" % (k, LEGEND.get(k, "?"), n))
    print()

    # ── B. 逐条 ──
    print("## B. 在盘的切片项（逐条）\n")
    print("| id | 首标记 | 审计 action | verdict | K | 摘要 |")
    print("|---|---|---|---|---|---|")
    for i in live_slice:
        k = str(i).lstrip("#")
        sec, it = live[k]
        r = D.get(k, {})
        kr = ",".join(r.get("k_rules") or ["-"])
        if a.k2_only and "K2" not in kr:
            continue
        print("| `%s` | %s | %s | %s | %s | %s |" % (
            i, bs._lead_mark(it["status"]) or "?", r.get("action", "?"),
            r.get("verdict", "?"), kr, it["desc"].replace("|", "/")[:52]))
    print()

    # ── C. 按 K 聚合 ──
    bk: dict[str, list[str]] = collections.defaultdict(list)
    for i in live_slice:
        k = str(i).lstrip("#")
        for kk in (D.get(k, {}).get("k_rules") or ["-"]):
            bk[kk].append(i)
    print("## C. 按 K 规则聚合\n")
    for kk in sorted(bk, key=lambda x: (-len(bk[x]), x)):
        print("- **%s**（%s）: %d 条 — %s" % (
            kk, LEGEND.get(kk, "?"), len(bk[kk]), " ".join("`%s`" % x for x in bk[kk])))
    print()

    # ── D. 无审计记录 ──
    print("## D. 无审计记录（需一手重读）\n")
    print(" ".join("`%s`" % x for x in bk["-"]) or "（无）")
    print()

    # ⚠ 下界断言：人口塌了要看得见（准则：数出来的闸必须断言下界）
    assert len(recs) > 100, "⛔ 审计记录塌到 %d ⇒ 解析坏了，上面的表不可信" % len(recs)
    assert len(live_slice) > 15, "⛔ 在盘切片项塌到 %d ⇒ 账本/切片读取坏了" % len(live_slice)
    return 0


if __name__ == "__main__":
    sys.exit(main())
