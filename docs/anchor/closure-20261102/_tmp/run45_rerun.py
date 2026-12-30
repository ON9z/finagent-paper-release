# -*- coding: utf-8 -*-
r"""账本 `45` 换通路重跑：**只把 `OUT` 常量改道**，其余一字未动（2026-11-02 · 只读以外只写仓内 scratch）

为什么要有这个文件：`scripts/pead_check_closure.py:248` 是**无条件** `OUT.write_text(...)`
⇒ 直接跑会覆盖被跟踪的 `docs/pead-residual-20261004/check_closure_audit.json`。
⛔ 不改那个脚本本体（被跟踪文件，改了就违反「不原地改被跟踪文件」）；
⭐ 改成：import 之后**只替换模块常量 `OUT`** ⇒ 同一份代码、同一条通路、不同的落点。

⚠ 前置：必须先跑 `--selftest` 且绿（否则 verdict 可能是恒真函数，重跑相同不值钱）。
⚠ 落点在**仓内** `logs/tmp/_closure/`，⛔ 不用 %TEMP%（产出件住在临时目录 = 对读者等于不存在）。
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[4]   # docs/anchor/closure-20261102/_tmp → 仓根
sys.path.insert(0, str(ROOT / "scripts"))

import pead_check_closure as m  # noqa: E402

_PROD = m.OUT
m.OUT = ROOT / "logs" / "tmp" / "_closure" / "check_closure_audit_rerun.json"
m.OUT.parent.mkdir(parents=True, exist_ok=True)

print("[换的通路] 只把 m.OUT 从 %s 改到 %s" % (_PROD, m.OUT))
print("[未改的] %d 个模块属性中，除 OUT 外全部沿用 import 时的值" % len(vars(m)))
raise SystemExit(m.main())
