# -*- coding: utf-8 -*-
"""账本 `#163` 逐处判定的**原料**：把每个 ≤999 位点前后各 26 行打出来（⛔ 只读）。

⚠ 本支**不**下判断 —— 只把「prompt 怎么造的」摊开给人/我读。
  ⭐ 它是 `_a163_maxtokens_census_20261006.py` 的配套件：前者给**位点清单**，
     本支给**每个位点的上下文**（判「硬限长 / 兜底」要读的就是这里的 prompt 尾部）。
⚠ 同前：本支**从 `logs/tmp/` 搬进 `scripts/`**（`logs/` 被 ignore ⇒ 那里的产物不在库里）
  ⇒ `ROOT` 已由 `parents[3]` 改成 `parents[1]`（⚠ 不改会静默指到用户目录）。

跑法：`python -X utf8 scripts/_a163_sites_dump_20261006.py`
      ⚠ 末尾那段探 `.env` 键名要用能 import `dotenv` 的解释器（本仓 = Python311）。
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]   # ⚠ 见 docstring：本文件住在 scripts/

SITES = [
    ("llm_event_reader_probe.py", 129, "probe"),
    ("llm_event_reader_v2.py", 125, "main"),
    ("src/agent/attribution.py", 883, "synthesize_review"),
    ("src/agent/briefing.py", 339, "generate_quick_briefing"),
    ("src/agent/deep_thinker.py", 235, "_generate_skeptic_arguments"),
    ("src/agent/memory.py", 979, "_reflect_with_llm"),
    ("src/agent/memory.py", 1575, "consolidate_weekly"),
    ("src/agent/orchestrator.py", 1055, "_stage_think"),
    ("src/agent/orchestrator.py", 1069, "_stage_think"),
    ("src/agent/orchestrator.py", 1129, "_run_tool_loop"),
    ("src/agent/orchestrator.py", 1162, "_run_tool_loop"),
    ("src/agent/orchestrator.py", 3042, "_generate_post_decision_analysis"),
    ("src/agent/reflector.py", 276, "_weekly_deep_reflection"),
    ("src/agent/review_system.py", 460, "weekly_review"),
    ("src/agent/strategist.py", 243, "_generate_reasoning"),
    ("src/data/news/sentiment.py", 199, "analyze_sentiment_llm"),
]

PAD = 26
for rel, row, who in SITES:
    p = ROOT / rel
    lines = p.read_text(encoding="utf-8").splitlines()
    lo = max(1, row - PAD)
    hi = min(len(lines), row + PAD)
    print("=" * 100)
    print("### %s:%d  (%s)   文件共 %d 行" % (rel, row, who, len(lines)))
    print("=" * 100)
    for i in range(lo, hi + 1):
        mark = ">>" if i == row else "  "
        print("%s %5d| %s" % (mark, i, lines[i - 1]))
    print()

# ── DASHSCOPE_API_KEY 是否配置（⛔ 只打布尔，⛔ 不打值）──
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
import os  # noqa: E402
try:
    # 2026-11-05（`W10`）：凭据已移出仓库 ⇒ 走唯一入口（⛔ 不再绑仓根 `.env`）
    from src.utils.env_boot import load_env_for  # noqa: E402
    load_env_for(__file__)
except Exception as e:  # noqa: BLE001
    print("⚠ load_dotenv 失败: %s（⚠ 下面的布尔值因此【不可信】，请换 Python311 重跑）"
          % type(e).__name__)
print("=" * 100)
for k in ("DASHSCOPE_API_KEY", "QWEN_API_KEY", "DEEPSEEK_API_KEY"):
    print("%-22s 已配置 = %s   （⛔ 值不打印）" % (k, bool(os.getenv(k))))
