# -*- coding: utf-8 -*-
"""最小「规则层 + 到期门」—— 把 DeepSeek 合成结论里**最该先做的那一件事**落成可跑的件。

## 依据（逐字）
外部合成（`docs/curriculum-and-verification-layer-20260928.md` §1）：
> **先做「最小规则层 + 到期门」，并挂上课表。⛔ 不要先做因子、模型、读论文。**
> **判据**：存在一个每日可跑的脚本，输出：今日课表格 · 到期检查 · 降级项 · 校验器状态 ·
>   重试状态 · **未处置报告数 / 触发数 / 分母**；且**放行与拦截【都记档】**。
> **为假条件**：连续 2 天无输出 · 到期未通知 · **日志无分母** · 换课表信号到期未触发 · 高块无产物。

## ⭐ 本件刻意做的三条（⚠ 每条都对应本仓一条已付代价的教训）
1. ⭐ **放行与拦截【都】记档** —— 因为「**误拦有痛感、漏放无痛感**」⇒ 闸会系统性只治误拦
   （`defect_claim_gate.py` 的 `_record_decision()` 是正面先例）。
2. ⭐ **凡报数必同时报【分母】** —— 因为「**零假阳性**」的检查其比率**恒为 0**（好坏输入上都 0）
   ⇒ ⭐ `触发数 = 0` 与 `比率 = 0` 是两件完全不同的事（**「没跑」≠「通过」**）。
3. ⭐ **断下界**：账本读不到 ⇒ **报「读不到」并 rc=1**，⛔ 绝不静默当成「今天没有到期项」。

⛔ 全程**只读**（不连库、不写生产、不重启任何进程）；⚠ 唯二写入都在 `logs/`（本件自己的档）。

用法:
    python -X utf8 scripts/curriculum_gate.py            # 输出今日课表 + 到期门 + 预算判定
    python -X utf8 scripts/curriculum_gate.py --json     # 同上，机器可读
"""
from __future__ import annotations

import datetime as dt
import io
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
ANCHOR = ROOT / "docs" / "AUTONOMOUS-BRIEF-20260926.md"
DAILY_LOG = ROOT / "logs" / "curriculum_log.jsonl"          # 每日 3 个数（§4 的恢复预算字段）
DECISIONS = ROOT / "logs" / "curriculum_gate_decisions.jsonl"  # ⭐ 本闸自己的判定（放行 + 拦截）

# ⭐ 下界：账本至少要有这么多行，否则判「仪器坏了」而不是「没有问题」
MIN_LEDGER_LINES = 1000

# §3 固定周形态（⚠ 单一主线、单一维护）
WEEK_PLAN = {
    0: ("低维护", 0, 0),          # 周一
    1: ("高块A：假设生成 + 批评者预注册", 1, 0),   # 周二
    2: ("低维护", 0, 0),          # 周三
    3: ("高块B：回测增量判定 + 杀/留", 1, 0),      # 周四
    4: ("低维护 + 探索（只产「外来方法前提清单」，⛔ 不进主线）", 0, 1),  # 周五
    5: ("恢复 / 复盘 / 换课表检查", 0, 0),        # 周六
    6: ("恢复 / 复盘 / 换课表检查", 0, 0),        # 周日
}
# §4 恢复预算阈值
MAX_HIGH_PER_DAY = 2
MAX_HIGH_PER_WEEK = 6
ERR_TAX_DAY = 2          # 同型错误 ≥2/日
ERR_TAX_WEEK = 5         # 周同型错误 ≥5 ⇒ 下周高块 −30%
LOG_STALE_DAYS = 3       # 日志连续缺失 ≥3 天 ⇒ 恢复预算不可用，退回固定上限

DATE_RE = re.compile(r"(20\d\d-\d\d-\d\d)")

# ⚠⚠ 2026-09-28 收紧（**有实测依据，⛔ 不是凭感觉**）：
#   第一版用 `到期[^\n。；]{0,30}?(20\d\d-\d\d-\d\d)` ⇒ 实测 8 条「已过期」里
#   **只 2.5 条是真到期**（其余是「起点日期」「裁决日期」「建立日期」「引述」）
#   ⇒ ⭐ `FP_eff ≈ 69%`，**远超 B-2 的 10% 门槛** ⇒ 按 B-2 该检查**不该留**。
#   ⇒ 收紧 = **要求日期与「到期」【紧邻】（≤6 字），或带显式标记 `= : ： @`**
#   ⚠ 并保留 §9 的处置：**它只配进「提示人工复核」通道，⛔ 不进自动决策**（OTS 教训）。
DUE_RE = re.compile(r"到期(?:日|点|时间)?\s*(?:[=:：@]\s*)?(20\d\d-\d\d-\d\d)")

# ⚠ 宽规则**只用来报分母**，⛔ 不用它下判断：
#   ⭐ 实测（2026-09-28）：宽 24 命中/8 过期，其中**只 ~2.5 条是真到期**（FP_eff ≈ 69%）；
#   紧 5 命中/0 过期，⚠ 但**会漏掉**「将到期 **50.0 @ 2026-09-25**」这种中间夹着东西的真到期（FN ≥ 2）
#   ⇒ ⭐ **两难**：宽则误报、紧则漏报 ⇒ ⛔ **不猜正则**；按 B-2 同时报两个数，
#      并把它整体定为【提示人工复核】通道（OTS 教训：无诊断阈值 ⇒ ⛔ 不进自动决策）。
WIDE_DUE_RE = re.compile(r"到期[^\n。；]{0,30}?(20\d\d-\d\d-\d\d)")


def _due_items(text: str, today: dt.date) -> tuple[list, int]:
    """返回 (到期项[(日期, 出处, 摘要)], 扫过的命中数)。⚠ 只认【紧邻或带显式标记】的日期。"""
    out, seen = [], 0
    for n, line in enumerate(text.split("\n"), 1):
        for m in DUE_RE.finditer(line):
            seen += 1
            try:
                d = dt.date.fromisoformat(m.group(1))
            except ValueError:
                continue
            out.append((d, n, line.strip()[:90]))
    return out, seen


def _budget(today: dt.date) -> tuple[dict, str]:
    """读 logs/curriculum_log.jsonl，算 §4 的预算判定。⚠ 读不到就直说，⛔ 不假装通过。"""
    if not DAILY_LOG.exists():
        return {"available": False, "why": "日志不存在（%s）" % DAILY_LOG.name}, "unavailable"
    rows = []
    for ln in io.open(DAILY_LOG, encoding="utf-8", errors="replace").read().splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rows.append(json.loads(ln))
        except Exception:
            continue
    if not rows:
        return {"available": False, "why": "日志存在但一行都解析不出"}, "unavailable"
    rows.sort(key=lambda r: str(r.get("date", "")))
    last = str(rows[-1].get("date", ""))
    try:
        age = (today - dt.date.fromisoformat(last)).days
    except ValueError:
        age = 999
    if age >= LOG_STALE_DAYS:
        return {"available": False, "why": "最新一条是 %s（%d 天前 ≥ %d）⇒ 退回固定上限"
                % (last, age, LOG_STALE_DAYS)}, "unavailable"
    today_row = next((r for r in reversed(rows) if str(r.get("date", "")) == today.isoformat()), None)
    high = int((today_row or {}).get("high_blocks", 0) or 0)
    errs = int((today_row or {}).get("same_type_errors", 0) or 0)
    switches = int((today_row or {}).get("switches", 0) or 0)
    verdict, reason = "ok", "在预算内"
    if high > MAX_HIGH_PER_DAY:
        verdict, reason = "block", "今日高块 %d > %d" % (high, MAX_HIGH_PER_DAY)
    elif errs >= ERR_TAX_DAY:
        verdict, reason = "degrade", "今日同型错误 %d ≥ %d ⇒ 次日高块 ≤ 1" % (errs, ERR_TAX_DAY)
    return {"available": True, "date": today.isoformat(), "high_blocks": high,
            "same_type_errors": errs, "switches": switches,
            "MAX_HIGH_PER_DAY": MAX_HIGH_PER_DAY, "MAX_HIGH_PER_WEEK": MAX_HIGH_PER_WEEK}, verdict


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    as_json = "--json" in sys.argv
    today = dt.date.today()
    plan, want_high, want_explore = WEEK_PLAN[today.weekday()]

    # ---- 到期门（⚠ 先断下界，再报数）----
    ledger_ok = LEDGER.exists()
    ledger_lines = 0
    due, seen = [], 0
    wide_n = 0
    if ledger_ok:
        ltxt = io.open(LEDGER, encoding="utf-8", errors="replace").read()
        ledger_lines = len(ltxt.split("\n"))
        if ledger_lines >= MIN_LEDGER_LINES:
            due, seen = _due_items(ltxt, today)
            wide_n += len(WIDE_DUE_RE.findall(ltxt))
    if ANCHOR.exists():
        atxt = io.open(ANCHOR, encoding="utf-8", errors="replace").read()
        d2, s2 = _due_items(atxt, today)
        due, seen = due + d2, seen + s2
        wide_n += len(WIDE_DUE_RE.findall(atxt))

    instrument_ok = ledger_ok and ledger_lines >= MIN_LEDGER_LINES
    overdue = sorted([x for x in due if x[0] < today])
    soon = sorted([x for x in due if today <= x[0] <= today + dt.timedelta(days=7)])

    budget, bverdict = _budget(today)

    verdict = "ok"
    reasons = []
    if not instrument_ok:
        verdict = "cannot_read"          # ⭐ 「读不到」≠「没有」
        reasons.append("账本行数 %d < 下界 %d（或文件不存在）⇒ 本闸**读不到**，"
                       "⛔ 不把它当成「今天没有到期项」" % (ledger_lines, MIN_LEDGER_LINES))
    if budget.get("available") is False:
        reasons.append("恢复预算不可用：%s ⇒ 课表退回固定上限" % budget.get("why"))
        if verdict == "ok":
            verdict = "degrade"
    if bverdict == "block":
        verdict = "block"
        reasons.append(budget["MAX_HIGH_PER_DAY"] and
                       "高块超预算：%d > %d" % (budget["high_blocks"], MAX_HIGH_PER_DAY))
    if overdue:
        if verdict in ("ok", "degrade"):
            verdict = "overdue"
        reasons.append("有 %d 项已到期未处置" % len(overdue))

    payload = {
        "ts": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "today": today.isoformat(),
        "weekday_plan": plan,
        "want_high_blocks": want_high,
        "want_explore": want_explore,
        "instrument": {"ledger_lines": ledger_lines, "min_required": MIN_LEDGER_LINES,
                       "ok": instrument_ok},
        "due": {"overdue": len(overdue), "due_within_7d": len(soon), "scanned_hits": seen},
        "budget": budget,
        "verdict": verdict,
        "reasons": reasons,
    }

    # ⭐ 放行与拦截【都】记档（误拦有痛感、漏放无痛感）
    try:
        DECISIONS.parent.mkdir(parents=True, exist_ok=True)
        with io.open(DECISIONS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": payload["ts"], "verdict": verdict,
                                "overdue": len(overdue), "due_7d": len(soon),
                                "scanned_hits": seen, "budget_available": budget.get("available"),
                                "reasons": reasons[:3]}, ensure_ascii=False) + "\n")
    except OSError:
        pass

    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("=" * 74)
        print("📅 今日课表 + 到期门 —— %s（%s）" % (today.isoformat(),
              "一二三四五六日"[today.weekday()]))
        print("=" * 74)
        print("  今日形态 : %s" % plan)
        print("  高块预算 : %d 块 / 日（上限 %d）· 每周上限 %d"
              % (want_high, MAX_HIGH_PER_DAY, MAX_HIGH_PER_WEEK))
        print("  ⛔ 禁止中 : 无产物读论文 / 无预注册想因子 / 无判据调参 ⇒ 不排课")
        print()
        print("  【仪器】账本 %d 行（下界 %d）⇒ %s"
              % (ledger_lines, MIN_LEDGER_LINES, "✅ 可读" if instrument_ok else "⛔ 读不到"))
        print("  【到期门】⚠ **提示人工复核通道**（⛔ 不进自动决策 —— OTS 教训）：")
        print("      紧规则(带显式标记/紧邻) 命中 %d · 已过期 %d · 7 天内 %d"
              % (seen, len(overdue), len(soon)))
        print("      宽规则(仅供分母)        命中 %d  ⚠ 实测 FP_eff≈69%% (2026-09-28 抽样 8 条)"
              % wide_n)
        print("      ⚠ 两难：宽则误报、紧则漏报（🌰「将到期 50.0 @ 2026-09-25」紧规则抓不到）")
        for d, n, s in overdue[:8]:
            print("     ⛔ %s  :%d  %s" % (d.isoformat(), n, s))
        for d, n, s in soon[:8]:
            print("     ⚠ %s  :%d  %s" % (d.isoformat(), n, s))
        print("  【恢复预算】%s" % ("不可用：" + str(budget.get("why"))
              if budget.get("available") is False else json.dumps(budget, ensure_ascii=False)))
        print()
        print("  【判定】%s" % verdict)
        for r in reasons:
            print("     · %s" % r)
        print()
        print("  ⭐ 判定已记档（放行与拦截都记）：%s" % DECISIONS.name)

    # rc: 0 = ok/degrade/overdue；1 = 读不到（⚠ 「没跑」不等于「通过」）；2 = 违反预算
    if verdict == "cannot_read":
        return 1
    if verdict == "block":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
