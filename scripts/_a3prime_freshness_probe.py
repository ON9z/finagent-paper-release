# -*- coding: utf-8 -*-
"""A3′（账本行 2124）的可复跑判据 —— `days_old > 2` 那个「周一必报 −20」还在不在。

对象 = `src/web_server.py::data_freshness_stale`（⚠ 同一对象另有一份编号：账本
`79` / **行 2394**，那份已于 2026-09-27 收口）。

原文（账本行 2124 的描述，逐字）：
    「`days_old > 2` 压在周循环上 → **每周一 00:00~15:25 恒定 -20**，长假天天 -20」

**判据双向**（⛔ 单向断言对「放松」那个方向失明）：
  ① 已知坏样本 —— **旧口径**（裸 `(today - latest).days > 2`）在「普通周一」与
     「长假中」两处都**误报 True**；这条红了说明这一半的样本**没在自证**（见下）。
  ② 在用判据（`data_freshness_stale`）在上面的情形**都必须 False**；
     而在**真陈旧**（差一周 / 差一月）**必须仍 True** —— ⛔ 否则就是
     「把『每周一必报』换成了『永远不报』」，那更坏。

退出码：0 = 与期望一致（缺陷已不复发）；1 = 不符（⛔ 缺陷复发或实现被改回）。

Usage:
    python -X utf8 scripts/_a3prime_freshness_probe.py
"""
from __future__ import annotations

import datetime
import sys

sys.path.insert(0, ".")

from src.utils.calendar import get_calendar  # noqa: E402
from src.web_server import data_freshness_stale  # noqa: E402

D = datetime.date

# (名字, today, latest, 期望的在用判据, 旧口径是否误报)
CASES = [
    ("普通周一（旧口径必误报）", D(2026, 10, 12), D(2026, 10, 9), False, True),
    ("中秋后周一 09-28", D(2026, 9, 28), D(2026, 9, 24), False, True),
    ("国庆后首个交易日 10-07", D(2026, 10, 7), D(2026, 9, 30), False, True),
    ("长假中 10-03", D(2026, 10, 3), D(2026, 9, 30), False, True),
    ("长假中 10-06", D(2026, 10, 6), D(2026, 9, 30), False, True),
    ("真陈旧·差一周", D(2026, 10, 7), D(2026, 9, 18), True, True),
    ("真陈旧·差一月", D(2026, 10, 7), D(2026, 8, 28), True, True),
]


def main() -> int:
    cal = get_calendar()
    print("周历 is_fallback =", getattr(cal, "is_fallback", None))
    print("对象 = src/web_server.py::data_freshness_stale")
    print()
    bad = []
    for name, today, latest, want_new, want_old in CASES:
        got_new, why = data_freshness_stale(latest, today)
        got_old = (today - latest).days > 2
        if got_new != want_new:
            bad.append("%s: 在用判据 %s ≠ 期望 %s" % (name, got_new, want_new))
        if got_old != want_old:
            bad.append("%s: 旧口径 %s ≠ 已知坏样本 %s（喂靶失效）" % (name, got_old, want_old))
        print("  %-24s latest=%s  在用判据=%-5s  旧口径 days_old > 2 = %-5s   %s"
              % (name, latest, got_new, got_old, why))
    print()
    print("不符条数 =", len(bad))
    for b in bad:
        print("  ⛔", b)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
