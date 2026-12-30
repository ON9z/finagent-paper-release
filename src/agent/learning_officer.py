"""盘后学习官(阶段A)——自我审查前置 → 问AI师傅 → 量化评分 → 存 memory.

这是学习闭环 L2 反思层(见 docs/learning-loop.md)。区别于 Reflector(记录器:
把交易变成 lesson 落库), LearningOfficer 是"思考器": 盘后低频地把今日记录
拿去让 LLM 深度反思——先"自我批判"(快思考, 角色=今天的交易员), 再"问师傅"
(慢思考, 角色=资深交易员), 师傅给建议 + 置信度分(0-100), 存回 memory。

设计约束:
- 盘中零 LLM(本模块只在 evening 20:00 盘后触发)。
- 触发才调 LLM(省钱): 大亏 / 有亏损教训 / 周五。盈利日不额外调(Reflector 已记录),
  阈值常量可调。
- 降级安全: LLM 失败/无 client/无 memory 都静默跳过, 不拖垮 evening 分支其它环节。
"""

import json
import re
from datetime import date
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class LearningOfficer:
    """盘后学习官: 把今日反思记录拿去让 LLM 做两轮深度思考并回存 memory."""

    # 触发阈值
    BIG_LOSS_PCT = -1.0  # 当日收益 < -1% 视为大亏
    # 学习相关类别(读今日记录时只取这些, 忽略 market_observation/general 等背景)
    LEARNING_CATEGORIES = frozenset({"lesson_learned", "reflection", "trade_decision"})

    _SCORE_RE = re.compile(r"置信度分[:：]\s*(\d{1,3})")

    def __init__(self, llm_client=None, memory_system=None):
        self._llm = llm_client
        self._memory = memory_system

    # ── 主入口 ────────────────────────────────────────────────────────────
    def run_evening_session(self, target_date: Optional[date] = None) -> dict:
        """盘后学习会话。返回 {triggered, reason, stored_id, score} 供日志打印。"""
        target_date = target_date or date.today()
        lessons = self._collect_today_lessons(target_date)
        performance = self._collect_performance(target_date)

        result = {"triggered": False, "reason": "", "stored_id": None, "score": None}
        trigger = self._should_trigger(target_date, lessons, performance)
        if not trigger:
            result["reason"] = "无大亏/无亏损教训/非周五, 跳过(省钱)"
            return result
        result["triggered"] = True
        result["reason"] = trigger

        if not self._llm:
            result["reason"] = "无 LLM client, 跳过"
            return result

        try:
            # 1. 自我审查(快思考): 角色1 = 今天的交易员自我批判
            critique = self._self_critique(target_date, lessons, performance)
            # 2. 问师傅(慢思考): 角色2 = 资深交易员评点 + 置信度分
            mentor = self._ask_mentor(target_date, critique, lessons, performance)
            # ★ #206（2026-10-14，静默失败片）: LLM 空响应 ⇒ ⛔ 不落库。
            #   `_self_critique`/`_ask_mentor` 的 `return self._llm.chat(...)` 无空值兜底,
            #   而 `chat()` 可能**合法地**返回空串(见 `llm_client.py:238`) ⇒ 原实现会把
            #   只有标题的 `content = f"盘后学习官({date}):\n"` 交给 `_store` —— ⚠ 而
            #   `_store` 走 `upsert_reflection`(其自身注释逐字「**原地替换**同日…反思的内容」)
            #   ⇒ ⭐ 空响应会**覆盖掉同日已落库的良好反思**(数据丢失), ⛔ 非「多一条垃圾」。
            #   修: 任一为空 ⇒ 跳过 `_store`(沿用本 try 的 result 形状, ⛔ 不新增机制)。
            if not (critique or "").strip() or not (mentor.get("advice") or "").strip():
                result["reason"] = ("LLM 空响应(自我批判/师傅点评为空) ⇒ 本次不落库, "
                                    "⛔ 不用空内容覆盖同日已有反思 (#206)")
                logger.warning("LearningOfficer: LLM 空响应 ⇒ 跳过 _store (#206)")
                return result
            # 3. 存 memory
            result["stored_id"] = self._store(target_date, critique, mentor, trigger)
            result["score"] = mentor.get("score")
        except Exception as e:
            logger.warning("LearningOfficer session failed", error=str(e))
            result["reason"] = f"会话失败: {e}"

        return result

    # ── 触发判断 ──────────────────────────────────────────────────────────
    def _should_trigger(
        self, target_date: date, lessons: list, performance: dict
    ) -> Optional[str]:
        daily_return = performance.get("daily_return_pct", 0) or 0
        if daily_return < self.BIG_LOSS_PCT:
            return f"大亏(当日{daily_return:+.2f}%)"
        if any(l.get("outcome") == "loss" for l in lessons):
            return "有亏损教训"
        if target_date.weekday() == 4:
            return "周五深度复盘"
        return None

    # ── 数据采集 ──────────────────────────────────────────────────────────
    def _collect_today_lessons(self, target_date: date) -> list:
        if not self._memory:
            return []
        try:
            # 修 bug: 原 get_recent(limit=100, days=0) 只取「今天」的记录, 完全忽略 target_date,
            # 导致重跑历史日期时用错数据。改拉近 30 天窗口再按 date==target_date 精确过滤。
            rows = self._memory.get_recent(limit=500, days=30)
        except Exception as e:
            logger.warning("collect today lessons failed", error=str(e))
            return []
        target = target_date.isoformat()
        return [
            r for r in rows
            if (r.get("date") or "").startswith(target)
            and r.get("category") in self.LEARNING_CATEGORIES
        ]

    def _collect_performance(self, target_date: date) -> dict:
        try:
            from src.simulation.portfolio import PaperPortfolio
            with PaperPortfolio(name="portfolio_2") as p:
                # 修 bug: 原只读「今天」的 get_performance_metrics(), 重跑历史日期时 performance
                # 是今天的累计收益而非 target_date 的当日收益。改读 target_date 当天的日快照
                # (daily_return/cumulative_return 为比值, 转百分比), 无快照则回退当前指标。
                snaps = p.get_snapshots(target_date, target_date)
                if snaps:
                    s = snaps[-1]
                    dr = s.daily_return
                    cr = s.cumulative_return
                    if dr is not None or cr is not None:
                        return {
                            "daily_return_pct": round((dr or 0.0) * 100, 4),
                            "return_pct": round((cr or 0.0) * 100, 4),
                        }
                return p.get_performance_metrics() or {}
        except Exception as e:
            logger.warning("collect performance failed", error=str(e))
            return {}

    # ── 自我审查(快思考) ──────────────────────────────────────────────────
    def _self_critique(
        self, target_date: date, lessons: list, performance: dict
    ) -> str:
        lessons_text = self._lessons_text(lessons)
        daily = performance.get("daily_return_pct", 0) or 0
        total = performance.get("return_pct", 0) or 0
        prompt = (
            f"你是今天执行了这些A股交易决策的交易员。请诚实自我批判。\n\n"
            f"今日({target_date})交易记录：\n{lessons_text or '（无记录）'}\n\n"
            f"账户表现：当日收益 {daily:+.2f}%，累计 {total:+.2f}%。\n\n"
            f"用第一人称回答三点（简洁）：\n"
            f"1. 我做这些判断时，隐含的假设是什么？\n"
            f"2. 这些判断的漏洞在哪里？\n"
            f"3. 如果重来，我会注意什么？"
        )
        return self._llm.chat(
            prompt=prompt,
            system="你是一位A股交易员，正在做每日交易复盘。诚实、具体，不空谈。",
            temperature=0.3,
            max_tokens=1000,
            task="learning_officer",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
        )

    # ── 问师傅(慢思考) ────────────────────────────────────────────────────
    def _ask_mentor(
        self, target_date: date, critique: str, lessons: list, performance: dict
    ) -> dict:
        lessons_text = self._lessons_text(lessons)
        daily = performance.get("daily_return_pct", 0) or 0
        total = performance.get("return_pct", 0) or 0
        prompt = (
            f"你是带学徒的资深A股交易员。学徒今天做完交易后，自我批判如下：\n\n"
            f"{critique}\n\n"
            f"他今日({target_date})的交易记录：\n{lessons_text or '（无记录）'}\n\n"
            f"账户表现：当日收益 {daily:+.2f}%，累计 {total:+.2f}%。\n\n"
            f"请：\n"
            f"1. 点评他的自我批判——有没有看到问题的本质？\n"
            f"2. 给出1-3条他最该学的东西（具体金融知识/交易纪律/认知盲区）。\n"
            f"3. 最后单独一行给置信度分，格式严格为：置信度分：XX/100（XX是0-100整数）。"
        )
        text = self._llm.chat(
            prompt=prompt,
            system="你是一位有20年经验的A股资深交易员，带一个会自我反思的学徒。点评要具体、可落地。",
            temperature=0.3,
            max_tokens=3000,
            task="learning_officer",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
        )
        return {"advice": text, "score": self._parse_score(text)}

    # ── 评分解析 ──────────────────────────────────────────────────────────
    def _parse_score(self, text: str) -> int:
        m = self._SCORE_RE.search(text or "")
        if m:
            try:
                return max(0, min(100, int(m.group(1))))
            except ValueError:
                pass
        return 60  # 解析失败默认中位

    # ── 存储 ──────────────────────────────────────────────────────────────
    def _store(
        self, target_date: date, critique: str, mentor: dict, trigger: str
    ) -> Optional[int]:
        if not self._memory:
            return None
        advice = mentor.get("advice", "")
        score = mentor.get("score", 60)
        if score >= 80:
            importance = 0.8
        elif score >= 60:
            importance = 0.6
        elif score >= 40:
            importance = 0.5
        else:
            importance = 0.4
        content = f"盘后学习官({target_date}):\n{advice}"
        context = json.dumps({
            "self_critique": critique,
            "score": score,
            "trigger": trigger,
        }, ensure_ascii=False)
        try:
            # 用 upsert_reflection 而非 smart_remember: 后者指纹(md5 前80字)+语义去重
            # 会在重跑时静默保留第一次(可能被 max_tokens 截断)的内容, 只抬 importance,
            # 新全文永不落库。upsert_reflection 会原地替换同日「盘后学习官」反思的内容。
            return self._memory.upsert_reflection(
                content=content,
                context=context,
                importance=importance,
                date=target_date.isoformat(),
                prefix="盘后学习官",
            )
        except Exception as e:
            logger.warning("store learning-officer result failed", error=str(e))
            return None

    # ── 工具 ──────────────────────────────────────────────────────────────
    @staticmethod
    def _lessons_text(lessons: list) -> str:
        if not lessons:
            return ""
        lines = []
        for l in lessons[:15]:
            cat = l.get("category", "?")
            content = (l.get("content") or "").strip()
            if content:
                lines.append(f"- [{cat}] {content[:120]}")
        return "\n".join(lines)
