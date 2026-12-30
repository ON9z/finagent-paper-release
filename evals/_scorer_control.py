# -*- coding: utf-8 -*-
"""**判据控制脚本** —— `exam_v5_teacher.py --control-script` 用它填
`positive_control` / `negative_control` 两个契约字段。

## 为什么需要它
`ml-program-root-cause-20261023.md §3` 的 11 个必填字段里，那两个对照**必须是实测的**。
本仓现状（`scripts/contract_scan.py` 实测）：**73/73 份产物两个对照全缺**。
⛔ 没有对照的读数，量不了的与量过的**长得一样**。

## 它测什么（⛔ 不测模型，只测**判据**）
对 `evals/run.py` 的 `SCORERS` 逐个喂**已知好**与**已知坏**样本：

| 判据 | 正控（必须绿） | 负控（必须红） |
|---|---|---|
| `tool_call` | 工具+参数都对 / `no_tool` 时 `tool=null` | 工具名错 · `no_tool` 却给了工具名 · `args_any` 一个都不中 |
| `extract` | 字段精确相等 | 值错 · 多出字段（default-deny）· 没有 fields 对象 |
| `classify` | 标签在集内且相等 | 标签不在允许集 · 标签不等 |
| `format` | 键与类型都对 | 缺键 · 类型错 |

## 判据自证（准则 10）
⭐ **每条负控都必须是"已知会红"的样本**；且本脚本的 rc 直接由它们决定 ——
只要有一条负控**没红**，rc≠0 ⇒ `contract_meta` 会把 `negative_control.status` 记成 `MEASURED` 但
把 rc 一起记下来（`status` 与 `rc` **同时**进产物，读的人能看见）。

用法：
  python -X utf8 evals/_scorer_control.py --selftest
"""
from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run import SCORERS  # noqa: E402

# (判据名, 标签, 样本, 期望 ok, 说明)
CASES = [
    # ---- tool_call ----
    ("tool_call", "正控·工具与参数都对",
     {"tool": "get_industry_stocks", "args": {"industry": "电子"}},
     {"tool": "get_industry_stocks", "args": {"industry": "电子"}}, True),
    ("tool_call", "正控·no_tool 且输出 null",
     {"tool": None}, {"no_tool": True}, True),
    ("tool_call", "负控·工具名错",
     {"tool": "query_iwencai_stocks", "args": {"industry": "电子"}},
     {"tool": "get_industry_stocks", "args": {"industry": "电子"}}, False),
    ("tool_call", "负控·no_tool 却给了工具名",
     {"tool": "get_industry_stocks", "args": {}}, {"no_tool": True}, False),
    ("tool_call", "负控·args_any 一个都不中",
     {"tool": "get_industry_stocks", "args": {"industry": "钢铁"}},
     {"tool": "get_industry_stocks", "args_any": [{"industry": "电子"}]}, False),
    # ---- extract ----
    ("extract", "正控·字段精确相等",
     {"fields": {"industry": "电子"}}, {"fields": {"industry": "电子"}}, True),
    ("extract", "负控·值错",
     {"fields": {"industry": "计算机"}}, {"fields": {"industry": "电子"}}, False),
    ("extract", "负控·多出字段（default-deny）",
     {"fields": {"industry": "电子", "confidence": "high"}},
     {"fields": {"industry": "电子"}}, False),
    ("extract", "负控·没有 fields 对象",
     {"industry": "电子"}, {"fields": {"industry": "电子"}}, False),
    # ---- classify ----
    ("classify", "正控·标签相等",
     {"label": "利空"}, {"labels": ["利好", "利空"], "expect": "利空"}, True),
    ("classify", "负控·标签不在允许集",
     {"label": "中性"}, {"labels": ["利好", "利空"], "expect": "利空"}, False),
    ("classify", "负控·标签不等",
     {"label": "利好"}, {"labels": ["利好", "利空"], "expect": "利空"}, False),
    # ---- format ----（⚠ 键名是 `schema`、类型名是 JSON 的 `string/number/...`，不是 Python 的 `str/int`）
    ("format", "正控·键与类型都对",
     {"a": 1, "b": "x"}, {"schema": {"a": "number", "b": "string"}}, True),
    ("format", "负控·缺键",
     {"a": 1}, {"schema": {"a": "number", "b": "string"}}, False),
    ("format", "负控·类型错",
     {"a": "1", "b": "x"}, {"schema": {"a": "number", "b": "string"}}, False),
    ("format", "负控·number 位置给了 bool",
     {"a": True, "b": "x"}, {"schema": {"a": "number", "b": "string"}}, False),
]


def main() -> int:
    print("=" * 72)
    print("判据控制脚本（SCORERS 正控/负控）—— 取自 evals/run.py 的**同一个** SCORERS")
    print("=" * 72)
    bad = 0
    for kind, label, resp, crit, want in CASES:
        try:
            got, why = SCORERS[kind](resp, crit)
        except Exception as e:                       # noqa: BLE001
            got, why = None, "%s: %s" % (type(e).__name__, e)
        ok = (got is want)
        bad += (not ok)
        print("  %s %-10s %-34s 实得=%-5s 期望=%-5s %s"
              % ("✅" if ok else "⛔", kind, label, got, want,
                 "" if ok else "← " + str(why)[:70]))
    # 双向计数：正控必须至少 1 条、负控必须至少 1 条（⛔ 防止"全是正控"这种恒真式）
    npos = sum(1 for c in CASES if c[4])
    nneg = len(CASES) - npos
    print("\n  正控 %d 条 · 负控 %d 条" % (npos, nneg))
    if npos == 0 or nneg == 0:
        print("⛔ 正控或负控为 0 ⇒ 这个控制脚本本身是恒真的，不许用")
        return 2
    print("\n%s" % ("✅ 控制脚本自证全绿（正控全绿、负控全红）" if not bad
                    else "⛔ %d 条与期望不符 ⇒ 判据被改动过，本次产物不可信" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
