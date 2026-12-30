# -*- coding: utf-8 -*-
"""轮 210 判据（仓内、可复跑）—— ai_select 候选（confidence 恒 0.5 兜底）能否进策略师推荐？

出处：`docs/decision-ai-agent-direction-20261004.md` §9.7。
⭐ 跑的是【权威路径】`Strategist.recommend()` 本身，⛔ **不是**我重写的打分循环
   （记忆 `work-style-authority-source-bypassed`：自编尺子与实测不可区分）。

只读、无副作用：
  · `Strategist(llm_client=None)` ⇒ `recommend()` 里 `if self._llm and ...` 短路，**不调 LLM**、不花钱；
  · `_save_weights()` 只在 `update_strategy_weights` 尾（`strategist.py:107` 附近），⛔ 不在 `recommend` 里 ⇒ 不写任何文件；
  · 仓内无 import 期库写（`read_only`）。

用法：  python -X utf8 scripts/_verify_ai_select_score_gate.py
预期（2026-10-04 实测，⚠ 时点量：若哪天改了门限表/权重，本脚本会给出新数）：
  STRONG_BULL ⇒ ai_select 0 条进入；STRONG_BEAR ⇒ 进入且 combined 恒 0.5；
  6 只常量 + 1 条真信号@0.75 ⇒ STRONG_BEAR 推荐 5 条里 **4 条是常量**。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # ⚠ scripts/ ⇒ parent.parent
print(f"[selfcheck] ROOT = {ROOT}")

# ⚠ 下界断言：本脚本曾住在 logs/tmp/（= parent.parent.parent）。换目录后 ROOT 会**静默**变成用户目录，
#   集合塌成 0 而**无报错**（记忆 `work-style-counting-guard-must-assert-its-floor`）。⇒ 先证明找到了仓根。
if not os.path.isfile(os.path.join(ROOT, "src", "agent", "strategist.py")):
    sys.exit(f"[FAIL] ROOT 下找不到 src/agent/strategist.py ⇒ ROOT 算错了：{ROOT}")
sys.path.insert(0, ROOT)

from src.agent.strategist import Strategist  # noqa: E402

FALLBACK = 0.5  # == orchestrator.AI_SELECT_FALLBACK_SCORE（:81）
TAG = "fallback_no_llm_score"  # == orchestrator.AI_SELECT_FALLBACK_TAG（:82）
REGIMES_AT_CALLSITE = ("STRONG_BULL", "STRONG_BEAR")  # == orchestrator.py:1359 的 regime 条件


def ai_sig(code, conf=FALLBACK):
    """照 `orchestrator._stage_ai_select` 实际构造的字段（`orchestrator.py:1209-1217`）。"""
    return {
        "symbol": code, "name": code, "direction": "BUY",
        "strategy_name": "ai_select",
        "confidence": conf, "source": "llm_tool",
        "score_source": TAG, "reason": "probe",
        "combined_score": conf,
    }


def ctrl_sig(strategy, conf, code="000001"):
    return {
        "symbol": code, "name": code, "direction": "BUY",
        "strategy_name": strategy, "confidence": conf,
        "source": "rule", "score_source": "engine",
        "reason": "control", "combined_score": conf,
    }


def _recs(s, regime, sigs, top_n=5):
    return (s.recommend({}, regime=regime, signals=sigs, top_n=top_n)
            .get("recommendations") or [])


s = Strategist(llm_client=None)
print(f"voting_method              = {s.voting_method!r}   (config/default.yaml:143)")
print(f"weights 含 'ai_select'?     = {'ai_select' in s._strategy_weights}")
print(f"weights.get('ai_select',1) = {s._strategy_weights.get('ai_select', 1.0)}")
print()

print("=== arm A：ai_select ×2（conf 0.5 兜底）—— 调用点只允许这两个 regime ===")
for regime in REGIMES_AT_CALLSITE:
    recs = _recs(s, regime, [ai_sig("600000"), ai_sig("600001")])
    hits = [x for x in recs if x.get("strategy_name") == "ai_select"]
    print(f"  {regime:12s} 推荐数={len(recs):d}  ai_select 进入={len(hits):d}  "
          f"combined={[x.get('combined_score') for x in hits]}")

print()
print("=== arm B：阳性对照（⚠ 若路径根本不收信号，arm A 的「不在」= 空满足）===")
for regime in REGIMES_AT_CALLSITE:
    recs = _recs(s, regime, [ctrl_sig("momentum", 0.90)])
    print(f"  {regime:12s} momentum@0.90  推荐数={len(recs):d}  "
          f"combined={[x.get('combined_score') for x in recs]}")

print()
print("=== arm C：以 ai_select 为形状扫 confidence，量准入边界 ===")
for regime in REGIMES_AT_CALLSITE:
    row = []
    for conf in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70):
        got = [x for x in _recs(s, regime, [ai_sig("600000", conf)])
               if x.get("strategy_name") == "ai_select"]
        row.append(f"{conf:.2f}:{'收' if got else '拒'}")
    print(f"  {regime:12s} " + "  ".join(row))

print()
print("=== arm D：6 只 ai_select（= 调用点上限 `candidates[:6]`, orchestrator.py:1205）挤 top_n=5 ===")
six = [ai_sig(f"60000{i}") for i in range(6)]
for regime in REGIMES_AT_CALLSITE:
    print(f"  {regime:12s} 纯 6 只: 推荐数={len(_recs(s, regime, list(six))):d}")
mix = six + [ctrl_sig("confidence_calibration", 0.75, code="000002")]
for regime in REGIMES_AT_CALLSITE:
    recs = _recs(s, regime, list(mix))
    n_ai = sum(1 for x in recs if x.get("strategy_name") == "ai_select")
    print(f"  {regime:12s} 6 只 + 真信号@0.75: 推荐数={len(recs):d} "
          f"其中 ai_select={n_ai:d} 真信号={len(recs) - n_ai:d}")

print()
print("=== arm E：conf=1.0 ⇒ combined 直接读作有效乘子（⛔ 不手算）===")
for regime in ("STRONG_BULL", "STRONG_BEAR", "RANGING"):
    for strat in ("momentum", "confidence_calibration", "risk_control", "ai_select"):
        recs = [x for x in _recs(s, regime, [ctrl_sig(strat, 1.0)])
                if x.get("strategy_name") == strat]
        shown = [x.get("combined_score") for x in recs] if recs else "被拒(乘子<门限)"
        print(f"  {regime:12s} {strat:22s} conf=1.0 -> combined={shown}")
