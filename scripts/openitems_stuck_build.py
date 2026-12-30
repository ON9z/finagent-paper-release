# -*- coding: utf-8 -*-
"""未收口条目的「**各自卡在哪**」分布 —— 把 `backlog_status.parse()` 的未收口项
与**审计自己记的** `k_rules` / `action` / `verdict` 做连接。

⚠ 它存在的理由（与 `keepclass_build.py` / 账本 `A79` 同族）：
  用户 2026-10-04 点名要「剩下 134 条**各自卡在哪**（这是「**不可闭**」的分布，不是「没活」）」——
  ⚠ 而这个分布**若只活在 `logs/tmp/`（被 `.gitignore`）** ⇒ 产物在库里、生成器在库外 ⇒ **不可复现**
  （⭐ 本仓 09-28 为同一个病把 `keepclass_build.py` 搬进了仓）⇒ 故本脚本**住仓内**。

⛔ 只读：读账本 + `docs/audit-staleness-20260925/AUDIT-*.json`。⛔ 不碰生产库、⛔ 不写任何文件。

⚠⚠ **一个必须记住的口径陷阱（本脚本第一版踩过）**：`k_rules` 是**列表且未排序**
  ⇒ 若直接 `tuple(...)` 当 Counter 的键，`K1+K8`(3) 与 `K8+K1`(1) 会被算成**两个桶**。
  ⇒ 本脚本**先 `sorted()` 归一化**。⭐ 引用任何 k_rules 分布前，先确认对方归一化了没有。

⭐ 复跑：`python -X utf8 scripts/openitems_stuck_build.py`
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_backlog():
    spec = importlib.util.spec_from_file_location("_bs", ROOT / "scripts" / "backlog_status.py")
    mod = importlib.util.module_from_spec(spec)
    argv = sys.argv
    sys.argv = ["_bs"]                      # ⚠ 防它把本脚本的参数当自己的
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.argv = argv
    return mod


def _audit_records():
    """(sec,id) 与 id 两个键都建 —— ⚠ id 会重号，故 pair 优先。"""
    by_pair, by_id = {}, {}
    for p in sorted(glob.glob(str(ROOT / "docs" / "audit-staleness-20260925" / "AUDIT-*.json"))):
        try:
            d = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print("!! 读不动 %s: %s" % (pathlib.Path(p).name, e))
            continue
        if not isinstance(d, list):
            continue
        for e in d:
            if not isinstance(e, dict) or "id" not in e:
                continue
            by_pair[(e.get("sec", ""), e["id"])] = e
            by_id.setdefault(e["id"], e)
    return by_pair, by_id


def _kr(rec):
    """⚠ 归一化：排序后再当键（否则 K1+K8 与 K8+K1 会分成两桶）。"""
    if rec is None:
        return None
    return tuple(sorted(rec.get("k_rules") or []))


def main() -> int:
    BS = _load_backlog()
    by_pair, by_id = _audit_records()

    rows = []
    for s in BS.parse()["sections"]:
        for it in s["items"]:
            # ⭐ 2026-10-31（`A93` 裁决）：原来写 `if it["done"]: continue` —— 那会把
            #   **第三态（无状态格）132 条里的 12 条**（`done=False` ⇒ 旧判据兜成开）算进
            #   「未收口」，于是本脚本报 87 而权威 `parse()['open']` 报 75。
            #   ⇒ 改走唯一判据 `is_open_item`（= 不是第三态 且 不 done）。
            if not BS.is_open_item(it):
                continue
            rec = by_pair.get((s["title"], it["id"])) or by_id.get(it["id"])
            rows.append({"sec": s["title"], "id": it["id"], "uid": it["uid"],
                         "lead": BS._lead_mark(it["status"]), "rec": rec})

    have = [r for r in rows if r["rec"]]
    none = [r for r in rows if not r["rec"]]
    n = len(rows)

    print("未收口 = %d ｜ 有审计记录 = %d (%.1f%%) ｜ 无审计记录 = %d (%.1f%%)"
          % (n, len(have), 100.0 * len(have) / n, len(none), 100.0 * len(none) / n))

    # ① 含 K2 = 卡在「等用户点头」（账本 `CONSOLIDATED-20261003.md:448` 逐字：
    #    「有没有用户点名…那是【只有你知道】的事实 ⇒ K2 = 不可判」）
    k2 = [r for r in have if "K2" in (r["rec"].get("k_rules") or [])]
    free = [r for r in have if "K2" not in (r["rec"].get("k_rules") or [])]
    print("\n== ① 第一刀（审计记录内）==")
    print("  含 K2（等用户点头）      = %3d" % len(k2))
    print("  不含 K2（我方可能可动）  = %3d" % len(free))
    print("  无审计记录（审计够不着） = %3d" % len(none))

    # ② 不含 K2 的细分 action
    print("\n== ② 不含 K2 的按 action 分 ==")
    for a, c in collections.Counter((r["rec"].get("action") or "?") for r in free).most_common():
        print("  %-16s %3d" % (a, c))

    # ③ k_rules 组合分布（归一化后）
    print("\n== ③ k_rules 组合分布（已 sorted 归一化）==")
    cnt = collections.Counter(_kr(r["rec"]) for r in rows)
    for k, c in cnt.most_common():
        label = "∅无记录" if k is None else ("[]" if not k else "+".join(k))
        print("  %-24s %3d" % (label, c))

    # ④ 无审计记录的 41 条是谁（⚠ 这是审计的盲区，要人读）
    print("\n== ④ 无审计记录 %d 条（逐条列出 —— ⛔ 审计的 k_rules 覆盖不到它们）==" % len(none))
    for r in sorted(none, key=lambda x: (x["sec"], x["id"])):
        print("  %-26s %-6s %s" % (r["sec"][:26], r["id"], r["lead"]))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
