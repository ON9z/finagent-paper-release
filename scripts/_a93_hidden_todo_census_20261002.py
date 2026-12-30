# -*- coding: utf-8 -*-
"""账本 `A93` 的普查：**被规则 3 默认兜成「已收口」的行，有多少是账本自己写成待办的**

⚠ 存在理由（`A93` 状态格 ⑥㈡ 逐字）：「**本笔【未核】**`unknown = 132` 里**有多少是真待办**
（⚠ 本仓注释逐字说 `unknown` 状态格共 520 个、其中 451 条根本不是状态列 ⇒ ⭐ 故『132』里
**绝大部分可能是噪声**）」—— 本脚本就是**把那个猜测换成一个可复跑的数**。

⛔ 只读：不写生产库、不改账本、不改任何判决；唯一写入 = 它自己的两个产物。
⛔ 复用 `backlog_status` 自己的 `parse()` / `_is_done()` / `_lead_mark()` / 四个常量，
   ⛔ **不另写一份解析器副本**（本仓 `A93` 自己记过「我重复造了一个本仓早已有的东西」）。

用法：`python -X utf8 scripts/_a93_hidden_todo_census_20261002.py`
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as bs  # noqa: E402

OUT_JSON = ROOT / "docs" / "audit-staleness-20260925" / "a93-census-20261002.json"

# ⚠ 三条谓词都是【代理量】，⛔ 不是缺陷判据 —— 命中 = 「账本自己的文字把它写成待办/动作」。
SEC_TODO = re.compile(r"待办|必做|待裁|待用户|待清理|待派|孤儿|待排期|下一步|待核|计划")
LEAD_ACT = re.compile(r"^(待|须|必|需|建议|跑|查|修|补|重跑|未|观察|设计·|核对|核|看|应该|要)")
CELL_TODO = re.compile(r"待办|待做|待派|待裁|未修|未做|须|必须|下一步|未完成")


def main() -> int:
    d = bs.parse()
    done_real, hidden = 0, []
    for s in d.get("sections", []):
        title = s.get("title", "")
        for it in s.get("items", []):
            st = str(it.get("status", ""))
            lead = bs._lead_mark(st)
            if not bs._is_done(st):
                continue
            if lead in bs.DONE_MARKS:
                done_real += 1
                continue
            hidden.append({"id": it.get("id"), "uid": it.get("uid", ""),
                           "section": title, "lead": lead,
                           "cell": " ".join(st.split()),
                           "not_todo": lead in bs.NOT_TODO_MARKS})

    rest = [h for h in hidden if not h["not_todo"]]
    for h in rest:
        txt = h["cell"]
        h["hit"] = {
            "sec_todo": bool(SEC_TODO.search(h["section"])),
            "lead_act": bool(LEAD_ACT.match(txt[:3])),
            "cell_todo": bool(CELL_TODO.search(txt)),
        }
        h["any"] = any(h["hit"].values())

    un = [h for h in rest if h["any"]]
    res = {
        "generated_by": "scripts/_a93_hidden_todo_census_20261002.py",
        "total_items": d.get("total"),
        "open_items": d.get("open"),
        "done_with_explicit_DONE_mark": done_real,
        "hidden_default_done": len(hidden),
        "hidden_not_todo_marks": len(hidden) - len(rest),
        "hidden_rest": len(rest),
        "rest_hit_any_predicate": len(un),
        "predicate_share": (len(un) / len(rest)) if rest else None,
        "by_predicate": {
            "sec_todo": sum(1 for h in rest if h["hit"]["sec_todo"]),
            "lead_act": sum(1 for h in rest if h["hit"]["lead_act"]),
            "cell_todo": sum(1 for h in rest if h["hit"]["cell_todo"]),
        },
        "hits": [{"id": h["id"], "section": h["section"][:40],
                  "cell": h["cell"][:90]} for h in un],
    }
    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ 已写 %s" % OUT_JSON.relative_to(ROOT))
    for k in ("total_items", "open_items", "done_with_explicit_DONE_mark",
              "hidden_default_done", "hidden_not_todo_marks", "hidden_rest",
              "rest_hit_any_predicate"):
        print("   %-32s %s" % (k, res[k]))
    print("   by_predicate = %s" % res["by_predicate"])
    print("   ⚠ 命中这些 id：%s" % ", ".join(sorted({h["id"] for h in un})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
