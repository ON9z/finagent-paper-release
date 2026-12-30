# -*- coding: utf-8 -*-
"""`A52` Step 1 —— **喂真样本**：`FactChecker.check()` 对几种输入到底会不会变红。

## ⚠ 为什么必须先喂（⚠ 准则 10：拿已知坏样本喂一遍）
⭐ 判据写死了：「喂一个编造的代码 ⇒ 必须在 LLM 路径变红」✓
⚠ 但 ⚠ **`_stage_ai_select` 的 LLM 输出是【结构化的**（`out["tool_calls"][].result[].code`）
  ⇒ ⚠ **而 `check()` 是靠一个正则 + 查 DB 判的** ⇒ ⭐ **它在 JSON 字符串上会不会命中，我不知道** ✓
⇒ ⭐ **本脚本喂 4 种输入，⛔ 不下结论、只报事实** ✓

⚠ 只读；⚠ 若 DB 不可读 ⇒ **照实说「没跑」，⛔ 不假装通过**（本仓已记）。
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None

SAMPLES = [
    ("散文·编造代码", "推荐买入 688999 这只股票，理由如下。"),
    ("散文·真代码", "推荐买入 600519 这只股票，理由如下。"),
    ("⭐ 结构化·编造代码（⭐ 真实形状）",
     json.dumps({"tool_calls": [{"name": "query_iwencai_stocks",
                                 "result": [{"code": "688999", "name": "编造股"}]}]},
                ensure_ascii=False)),
    ("⭐ 结构化·真代码", json.dumps({"tool_calls": [{"name": "query_iwencai_stocks",
                                        "result": [{"code": "600519", "name": "贵州茅台"}]}]},
                                    ensure_ascii=False)),
]


def main() -> int:
    try:
        from src.agent.fact_checker import FactChecker
    except Exception as e:
        print("⛔ 导入 FactChecker 失败（%s）⇒ ⛔ 本探针【没跑】，⛔ 不假装通过" % type(e).__name__)
        return 2
    fc = FactChecker()
    print("=" * 74)
    print("⭐ Step 1 喂靶：`FactChecker.check()` 对 4 种输入的反应")
    print("=" * 74)
    for name, text in SAMPLES:
        try:
            _v, warnings = fc.check(text)
        except Exception as e:
            print("  %-30s ⛔ 抛 %s（⚠ 那本身是一个发现）" % (name, type(e).__name__))
            continue
        mark = "🔴 红" if warnings else "✅ 无警告"
        print("  %-30s %s   %s" % (name, mark, (warnings[:2] if warnings else "")))
    print()
    print("⭐ 判据（⚠ 本脚本只报事实，⛔ 不判「够不够」）：")
    print("  · ⭐ 若【结构化·编造代码】**无警告** ⇒ ⚠ **Step 1 的判据在真实形状上【不成立】**：")
    print("    ⚠ 必须先把 `tool_calls[].result[].code` **拉成文本**再送检，⛔ 不能直接送 JSON ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
