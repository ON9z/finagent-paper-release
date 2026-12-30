# -*- coding: utf-8 -*-
"""⭐ 普查（⛔ 不是闸） · 候选#10：`longrun_sentinel.JOBS` 里 **谁带 `done=` 完成标记**。

**只读**：只读 `scripts/longrun_sentinel.py` **自己的 `JOBS = [...]` 字面量**（用 `ast` 取，
⛔ 不复用正则猜，⛔ 不 import 该模块以免触发副作用），不写文件、不改任何判据。

为什么查这个（记忆 `work-style-done-marker-only-for-terminal-jobs` 的原句）：
  「『完成标记』短路滞后检查只对**终态** job 成立；用在**周期性** job 上 = 假阴性」。
⚠ 但**该文件自己声明的边界不是「终态/周期」**，而是 `kind`：
  `elif done and j["kind"] == "cal":`  ⇒ DONE 短路**只对 `cal` 可达**；
  `definite = (bool(j.get("done")) or pending_n is not None or regular_producer)`
                                          ⇒ `done` 的**第二个【判定】**消费者也在 `cal` 分支内。
  ⇒ 对 `td`(每日生产者) 的 `done=`：**两个【判定】消费者都到不了它** ⇒ 对 **`severity`** 是**死配置**
    （⛔ 不是缺陷、也不会致假阴性 —— 但它看起来像在保护你）。
  ⚠ **2026-10-16 补正 —— 本普查原写「两个消费者都到不了」= 枚举不全**：`done` 还有**第三个**
    消费者 = **报告行** `↳ 完成标记命中`，它对**所有** job 可达 ⇒ `td` 的 `done=` ⛔ **不是全无效果**：
    它唯一的效果 = 在报告里**印一行**，而那行**不代表收尾**（曾是假警报来源：
    `docs/AUTONOMOUS-BRIEF-20260926.md:2497` 引它当证据、须当场解释掉）⇒ ⭐「死配置」只对
    **判定面**成立，⛔ 不可推广成「它什么都不做」。
    ⭐ 同日已删该两处（`mairui_ztgc` / `futures_daily`）· 删后实测 `完成标记命中` **3 行 → 1 行**
    （只剩活配置 `futures_minute`）。
  ⚠ **行号会漂**：本行原引 `:312`/`:359` —— 而 `:359` 在本次改动【之前】**就已偏离 5 行**
    ⇒ 只引**符号**，行号最多作附注。

⭐ 判据（可复跑，双向）：
  · 必须存在 ≥1 个 `cal` 且带 `done` 的 job（否则「`done` 是活配置」这一半不成立）；
  · 且 `td` 带 `done` 的个数必须被**列名点出**（死配置，⛔ 不静默吞掉）。

用法：`python -X utf8 scripts/_census_sentinel_done_markers_20261016.py`
"""
from __future__ import annotations

import ast
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "scripts", "longrun_sentinel.py")


def jobs_from_source(path: str) -> list[dict]:
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in tree.body:                      # 只找模块级 `JOBS = [...]`
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", None) == "JOBS" for t in node.targets):
            out = []
            for el in node.value.elts:
                if not isinstance(el, ast.Call):
                    continue
                d = {"name": None, "kind": None, "done": []}
                for kw in el.keywords:
                    if kw.arg in ("name", "kind") and isinstance(kw.value, ast.Constant):
                        d[kw.arg] = kw.value.value
                    if kw.arg == "done" and isinstance(kw.value, ast.List):
                        d["done"] = [ast.unparse(x) for x in kw.value.elts]
                out.append(d)
            return out
    raise SystemExit("⛔ 没找到模块级 JOBS 列表 —— 先读该文件结构，⛔ 别改用正则猜")


def main() -> int:
    jobs = jobs_from_source(SRC)
    print("=" * 78)
    print("⭐ 普查 #10：JOBS 的 kind × done 标记（读自 %s）" % os.path.basename(SRC))
    print("=" * 78)
    print("%-22s %-9s %-6s %s" % ("job", "kind", "done", "样例"))
    for j in jobs:
        print("%-22s %-9s %-6s %s" % (j["name"], j["kind"], len(j["done"]),
                                      (j["done"][0][:56] if j["done"] else "")))
    cal_done = [j["name"] for j in jobs if j["kind"] == "cal" and j["done"]]
    td_done = [j["name"] for j in jobs if j["kind"] == "td" and j["done"]]
    print("\n总 job = %d · 带 done 标记 = %d" % (len(jobs), sum(1 for j in jobs if j["done"])))
    print("⭐ cal 且带 done（**DONE 短路可达** = 活配置）: %s" % (cal_done or "无"))
    print("⚠ td 且带 done（**两个【判定】消费者都到不了** ⇒ 对 severity 是死配置；"
          "⚠ 但报告行仍会印 ⇒ 见 docstring 2026-10-16 补正）: %s" % (td_done or "无"))
    print("\n⚠ 死配置**不致假阴性**，但它读起来像在保护你 —— 注释会持续说谎（同族：零消费者=死代码）")
    if not cal_done:
        print("⛔ 断言失败：没有任何 cal+done ⇒ 「done 是活配置」这一半不成立（rc=2）")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
