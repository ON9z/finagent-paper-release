# -*- coding: utf-8 -*-
"""研究翼 (research wing) 的数据地基。

R0a 只提供两件东西:

- :mod:`src.research.panel` — **窗口化 + 列裁剪**的面板加载器（口径与
  :mod:`src.agent.factor_backtester` 的 `_load_qfq` / `_data` 对齐，但只读窗口）。
- :mod:`src.research.guard` — fail-closed 的研究作业锁 + 内存地板。

⛔ 本包**不** import holdout/封存期模块：封存检查由调用方通过
`load_panel(..., assert_end=callable)` 注入。
"""

from __future__ import annotations

__all__ = ["panel", "guard"]
