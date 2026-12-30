"""重跑盘后学习官(LearningOfficer)指定日期 —— 用于补齐被 max_tokens 截断的历史反思。

用法:
    python -m scripts.rerun_learning_officer 2026-09-04
或直接:
    python scripts/rerun_learning_officer.py 2026-09-04

修 bug 后(见 learning_officer.py), run_evening_session(target_date=...) 会:
  - 精确取 target_date 当日的 lessons(而非「今天」),
  - 读 target_date 当日的 portfolio_2 日快照算当日收益(而非「今天」的累计)。
"""
import os
import sys
from datetime import date

# 保证从任意 cwd 都能 import src(仓库根加入 sys.path)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.learning_officer import LearningOfficer
from src.agent.llm_client import LLMClient
from src.agent.memory import AgentMemory


def main() -> int:
    target = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 9, 4)
    print(f"== 重跑学习官 target_date={target} ({'周五' if target.weekday()==4 else '非周五'}) ==", flush=True)

    llm = LLMClient(provider="deepseek")
    mem = AgentMemory()
    officer = LearningOfficer(llm_client=llm, memory_system=mem)

    res = officer.run_evening_session(target_date=target)
    print("== session 结果 ==", flush=True)
    print(res, flush=True)

    # 拉取刚存的完整反思并打印
    if res.get("triggered"):
        rows = mem.get_recent(limit=20, category="reflection")
        hit = None
        for r in rows:
            if (r.get("date") or "").startswith(target.isoformat()) and "盘后学习官" in (r.get("content") or ""):
                hit = r
                break
        if hit:
            print("\n================ 完整反思内容 ================", flush=True)
            print(hit["content"], flush=True)
            print("================================================", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
