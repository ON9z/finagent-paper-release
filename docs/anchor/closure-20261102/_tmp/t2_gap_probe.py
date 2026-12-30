"""T2 两个缺口的【分别】反事实重算 —— ⛔ 不给合并数（team-lead 2026-11-02 裁决 ①）。

⚠ 本文件【不是】第二份实现：它 import `scripts/_auto_path_census.py`，
  用同一个 `scheduled_tasks()` / `task_targets()` 取数，只对**已取到的 35 项**做两次过滤。
  过滤的两个形状来自「上一版的已知缺陷」，⛔ 不是从旧代码跑的（旧代码已不在盘上）。

可复跑：python -X utf8 docs/anchor/closure-20261102/_tmp/t2_gap_probe.py
"""
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

import importlib.util

_spec = importlib.util.spec_from_file_location(
    "_auto_path_census", REPO / "scripts" / "_auto_path_census.py")
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)

_all_count, tasks = A.scheduled_tasks()
items, missing = A.task_targets(tasks)
paths = [p for p, _ in items]
new = set(paths)

print(f"全机任务 {_all_count} · 本域任务 {len(tasks)} · T2 项 {len(paths)} · 缺失路径 {len(missing)}")

# ---- 缺口① 扩展名白名单缺 .ps1
ps1 = [p for p in paths if p.lower().endswith(".ps1")]
print(f"\n缺口① 扩展名白名单缺 .ps1 ⇒ 今天会漏 {len(ps1)} 项（35 → {len(paths) - len(ps1)}）")
for p in ps1:
    print("   ", pathlib.Path(p).name)

# ---- 缺口② 只读 Actions[0]
multi = [t for t in tasks
         if " ;; " in (t.get("Exec") or "") or " ;; " in (t.get("Args") or "")]
first_only = []
for t in tasks:
    t2 = dict(t)
    t2["Exec"] = (t.get("Exec") or "").split(" ;; ")[0]
    t2["Args"] = (t.get("Args") or "").split(" ;; ")[0]
    first_only.append(t2)
first_items, _ = A.task_targets(first_only)   # 若真空会抛 Unreadable ⇒ 不静默成 0
first = {p for p, _ in first_items}
lost_by_action = new - first
print(f"\n缺口② 只读 Actions[0] ⇒ 多 action 任务 {len(multi)} 个；"
      f"今天会漏 {len(lost_by_action)} 项（35 → {len(first)}）")
for t in multi:
    print("   任务:", t.get("Name"))
for p in sorted(lost_by_action):
    print("   漏掉:", pathlib.Path(p).name)

# ---- 两个集合是否真的不相交（若相交，「只修一个仍漏」要按并集算）
print(f"\n两个缺口漏掉的集合 交集 = {len(set(ps1) & lost_by_action)} "
      f"⇒ {'互不相交，可分别报' if not (set(ps1) & lost_by_action) else '⚠ 相交：只修一个仍漏的项要按并集算'}")
print(f"只修①（补 .ps1、仍只读 Actions[0]）⇒ {len(paths) - len(lost_by_action)} 项，仍漏 {len(lost_by_action)}")
print(f"只修②（读全部 action、仍没有 .ps1）⇒ {len(paths) - len(ps1)} 项，仍漏 {len(ps1)}")
print("⛔ 合并数（35 − 6 = 29）本文件【不输出到正文】—— 合并会把两条修法读成一条。")
