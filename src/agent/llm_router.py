"""LLM 路由决策层 (Track E) — 任务 → provider 档位 + 错峰守卫。

动机: 不是换更贵的模型(见 docs/what-to-learn-avoid.md「别学 #4」), 而是把 token 花在刀刃上。
三档:

  T2 旗舰 deepseek-flash (1.0/2.0): 真综合推理 —— factor_researcher 假设生成 / deep_thinker 质疑。
  T1 便宜 qwen-turbo (0.8/2.0, 输入省 ~20%): 简报正文 / 复盘合成 / 学习官 / 反思 / 周总结。
  T0 规则/本地 (0 成本): 分类 / 提取 / fact_checker —— 已用规则, 本轮不审计。

诚实边界: qwen-turbo 只便宜 ~20%, 真正的大头是错峰(高峰 ×2 省一半) + T0 规则; 模型互换是
末位杠杆, 不夸大。key 条件化: 无 DASHSCOPE_API_KEY 时 T1 回退 deepseek(回退安全, 不静默失败)。

用法:
  python -m src.agent.llm_router                       # 打印任务→档位映射表 + key 状态
  from src.agent.llm_router import route_model, require_off_peak
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Optional

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.llm_client import is_deepseek_peak, _ensure_dotenv_loaded
from src.utils.logging_config import get_logger

logger = get_logger(__name__)
_ensure_dotenv_loaded()  # 确保 .env 已加载一次, 否则 os.getenv(DASHSCOPE_API_KEY) 读不到

# ── 任务 → 档位表 ─────────────────────────────────────────────────────────────
# tier: T0 规则 / T1 qwen-turbo / T2 deepseek-flash。task 名对应真实调用点(见 doc)。
TASK_TIERS: dict[str, dict] = {
    # T2 旗舰 —— 真综合推理, 质量优先
    "factor_researcher": {"tier": "T2", "provider": "deepseek", "reason": "假设生成/证伪推理, 质量优先"},
    "deep_thinker":      {"tier": "T2", "provider": "deepseek", "reason": "交易质疑, 需严格逻辑"},
    "strategist":        {"tier": "T2", "provider": "deepseek", "reason": "策略投票/综合推理, 决策核心"},
    # T1 便宜 —— 综合/合成, 输入省 20%, 不损质量
    "briefing":          {"tier": "T1", "provider": "qwen",     "reason": "简报正文合成, 模板化"},
    "attribution":       {"tier": "T1", "provider": "qwen",     "reason": "复盘归因合成"},
    "review_system":     {"tier": "T1", "provider": "qwen",     "reason": "复盘教练点评"},
    "learning_officer":  {"tier": "T1", "provider": "qwen",     "reason": "学习官日复盘, 量大"},
    "reflector":         {"tier": "T1", "provider": "qwen",     "reason": "经验教训总结, 盘后"},
    "weekly_summary":    {"tier": "T1", "provider": "qwen",     "reason": "周总结 consolidate_weekly"},
    # T0 规则 —— 0 成本(仅登记, 不改动)
    "fact_checker":      {"tier": "T0", "provider": "rule",     "reason": "已规则实现, 无 LLM"},
    "classify_extract":  {"tier": "T0", "provider": "rule",     "reason": "分类/提取, 已规则"},
    # 公告语义解析（摘要/重要性/情感）。⚠ **必须显式登记**，否则落 DEFAULT_TIER ——
    # 虽然 DEFAULT 恰好也是 deepseek，但「靠默认值得到正确行为」是本项目记过的一类病
    # （值对了、但没有任何东西保证它继续对）。显式登记才自带理由、才能在改 DEFAULT 时被想到。
    # 用户 2026-09-22 定调：原料=ApocData 元数据 + 巨潮 PDF；语义主体=**DeepSeek**；
    # 本地小模型只做格式层（L2 实测：格式类胜任、语义类掉）。
    "announcement_parser": {"tier": "T2", "provider": "deepseek",
                            "reason": "公告语义解析(摘要/重要性/情感)=语义判断, 非格式层"},
    # ⚠ 2026-09-24 补登（总账 U13 的上界一半）：`factor_generator.py:323` 一直在调
    # `route_model("factor_generator")` 而**本表没有它** ⇒ 落 `DEFAULT_TIER`。
    # ⚠ 而 `DEFAULT_TIER` 恰好也是 T2/deepseek ⇒ **行为没变**（这正是上面 :52-54 记的那类病：
    # 「值对了、但没有任何东西保证它继续对」）。按本文件自己声明的标准**显式登记**。
    # 语义侧（因子表达式生成=语义判断，非格式层）故与 `factor_researcher` 同档 T2。
    "factor_generator":  {"tier": "T2", "provider": "deepseek",
                          "reason": "因子表达式生成=语义判断, 质量优先(同 factor_researcher)"},
}

DEFAULT_TIER = {"tier": "T2", "provider": "deepseek", "reason": "未登记任务, 安全回退旗舰"}


def route_model(task: str) -> str:
    """返回 task 应使用的 provider 名(字符串, 可直接喂 LLMClient(provider=...))。

    key 条件化: 若解析到 qwen 但无 DASHSCOPE_API_KEY, 回退 "deepseek"(不静默失败)。
    """
    entry = TASK_TIERS.get(task, DEFAULT_TIER)
    provider = entry["provider"]
    if provider == "qwen" and not os.getenv("DASHSCOPE_API_KEY"):
        return "deepseek"
    return provider


def require_off_peak(task: str, dt: Optional[datetime] = None) -> bool:
    """非实时 LLM 任务错峰守卫: 高峰时段调用则 warn(成本 ×2), 返回是否错峰。

    观察优先: 只 warn 不硬阻断(硬阻断会打断流水线); 真正的「延迟到 18:00 后」由调度器保证
    (evening 20:00 / 周总结天然离峰)。实时任务(盘中排雷)无法错峰, 不套此守卫。
    """
    peak = is_deepseek_peak(dt)
    if peak:
        logger.warning(
            "非实时 LLM 任务 '%s' 在 DeepSeek 高峰时段调用(成本 ×2), 建议延迟到 18:00 后", task)
    return not peak


def list_routes() -> list[dict]:
    """导出路由表(供 CLI 打印 / 文档对照)。"""
    out = []
    for task, e in TASK_TIERS.items():
        out.append({"task": task, **e,
                    "resolved_provider": route_model(task)})
    return out


def main() -> None:
    peak = is_deepseek_peak()
    qwen_ok = bool(os.getenv("DASHSCOPE_API_KEY"))
    print("任务 → 档位映射表 (Track E)")
    print(f"当前 {'高峰' if peak else '离峰'}时段 | DASHSCOPE_API_KEY {'已配' if qwen_ok else '未配(T1 回退 deepseek)'}")
    print("-" * 78)
    print(f"{'task':<20}{'tier':<5}{'provider':<12}{'resolved':<12}{'reason'}")
    for r in list_routes():
        print(f"{r['task']:<20}{r['tier']:<5}{r['provider']:<12}"
              f"{r['resolved_provider']:<12}{r['reason']}")
    print("-" * 78)
    print("诚实边界: qwen-turbo 仅省 ~20% 输入; 真正杠杆 = 错峰(高峰×2 省一半) + T0 规则。")


if __name__ == "__main__":
    main()
