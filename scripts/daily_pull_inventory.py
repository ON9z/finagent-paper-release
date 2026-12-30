# -*- coding: utf-8 -*-
"""`F` 第一版：把「每日数据源拉取」的**现状枚举**变成【可复跑】的（账本 `F` / 计划 §4.1.1）。

## 为什么先做这个（⛔ 不是先做统一入口）
2026-10-01 实测发现：`docs/daily-source-pull-plan.md` §4.1 里那句「散落在 `backup_task.bat`
（**3 个脚本**）、scheduler（**5 个事件**）」**两个数都腐烂了** —— 实测是 **约 12 / 14**。
⚠ 而**读它的人会拿它当现状去设计**（一个按「3 个脚本」设计的入口会漏掉 9 个）。
⇒ ⭐ 所以第一版先做**量具**：把这个枚举变成一条命令，⛔ 不让它再靠人记。

## 它做什么 / ⛔ 不做什么
- ✅ **只读**：解析三个载体（两个 `.bat` + `scheduler.SCHEDULE`）里"每天要跑什么"。
- ✅ **带下界断言**：数出来的东西少于下界就**报红**（⭐ 本仓规矩：一个"数出来"的闸必须断言下界，
  否则扫描器坏了它也会全绿）。
- ⛔ **不改任何调度**、⛔ 不跑任何采集器、⛔ 不写任何库、⛔ 不新增闸。
  ⇒ 这正是计划 §4.1.2 定的安全形态：**首版只出报告**，所以它**不依赖 `#136`**。

用法:
    python -X utf8 scripts/daily_pull_inventory.py
"""
from __future__ import annotations

import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
PY = re.compile(r"python\.exe\"?\s+(?:-X\s+utf8\s+)?\"?([^\s\"]+\.py)", re.I)
PY_M = re.compile(r"python\.exe\"?\s+(?:-X\s+utf8\s+)?-m\s+([\w\.]+)", re.I)
SCHED = re.compile(r'\(\s*"([a-z_0-9]+)"\s*,\s*time\(\s*(\d{1,2})\s*,\s*(\d{1,2})\s*\)')
SCHED_BLOCK = re.compile(r"^SCHEDULE\s*[:=]", re.M)

# ⚠ 下界（⛔ 不是估计值：它们是 2026-10-01 实测值向下留了余量；低于它 ⇒ 扫描器坏了）
MIN_BAT_BACKUP = 8
MIN_BAT_EVENING = 2
MIN_SCHED = 10


def _scripts_in_bat(name: str) -> list[str]:
    p = ROOT / name
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        s = ln.strip()
        if s.upper().startswith("REM") or not s:
            continue
        for rx in (PY, PY_M):
            m = rx.search(s)
            if m:
                out.append(m.group(1))
    return out


def _sched_events() -> list[tuple[str, str]]:
    p = ROOT / "src" / "agent" / "scheduler.py"
    if not p.exists():
        return []
    txt = p.read_text(encoding="utf-8", errors="replace")
    m = SCHED_BLOCK.search(txt)
    body = txt[m.start():] if m else txt
    seen, out = set(), []
    for name, hh, mm in SCHED.findall(body):
        if name not in seen:
            seen.add(name)
            out.append((name, "%02d:%02d" % (int(hh), int(mm))))
    return out


def main() -> int:
    backup = _scripts_in_bat("backup_task.bat")
    evening = _scripts_in_bat("evening_collect.bat")
    sched = _sched_events()

    print("=" * 74)
    print("📋 每日数据源拉取 —— 现状枚举（⚠ 只读；账本 `F` / 计划 §4.1.1）")
    print("=" * 74)
    print(f"\n[1] backup_task.bat（15:30）—— {len(backup)} 个脚本")
    for s in backup:
        print(f"      {s}")
    print(f"\n[2] evening_collect.bat（18:30）—— {len(evening)} 个脚本")
    for s in evening:
        print(f"      {s}")
    print(f"\n[3] scheduler.SCHEDULE（进程内）—— {len(sched)} 个事件")
    for n, t in sorted(sched, key=lambda x: x[1]):
        print(f"      {t}  {n}")

    bad = []
    if len(backup) < MIN_BAT_BACKUP:
        bad.append(f"backup_task.bat 只数到 {len(backup)} 个脚本（下界 {MIN_BAT_BACKUP}）")
    if len(evening) < MIN_BAT_EVENING:
        bad.append(f"evening_collect.bat 只数到 {len(evening)} 个（下界 {MIN_BAT_EVENING}）")
    if len(sched) < MIN_SCHED:
        bad.append(f"SCHEDULE 只数到 {len(sched)} 个事件（下界 {MIN_SCHED}）")

    print("\n" + "-" * 74)
    if bad:
        print("❌ 下界断言失败 ⇒ ⭐ 扫描器很可能坏了，⛔ 这个报告不能当现状用：")
        for b in bad:
            print("   - " + b)
        return 1
    print(f"✅ 合计：{len(backup)} 脚本（15:30）＋ {len(evening)} 脚本（18:30）＋ "
          f"{len(sched)} 事件（进程内）")
    print("⚠ 仍为「完全没有」的源（⚠ 需人工维护这张表，见计划 §4.1.1）："
          "etf_premium_nav_daily · dtgc/zbgc 的**日增量**已接 evening_collect.bat（§8.2.2）")
    print("ℹ️ 本器**只读**：⛔ 不跑采集器、⛔ 不写库、⛔ 不改调度 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
