# -*- coding: utf-8 -*-
"""Read-only catalog Q&A for the chat workspace.

No SQL, no market DB, no LLM. It only searches the sanitized catalogs that the
gateway already serves. Unknown questions return candidates, never invented
numbers.
"""
from __future__ import annotations

import re
from typing import Any

from src.research import ui_kit

_ALIASES = {"观察2": "observing2_pilot", "观察3": "observing3_pilot",
            "obs2": "observing2_pilot", "obs3": "observing3_pilot",
            "observing2": "observing2_pilot",
            "observing3": "observing3_pilot"}
_NUM = re.compile(r"\d+(?:\.\d+)?")
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_HORIZON_RE = re.compile(r"(?<![a-z0-9])h(1|5|20)(?![0-9])|(1|5|20)\s*日")
def metric(name: str) -> str:
    """`中文（ABBR）` for zh answers; unknown abbreviations stay as-is."""
    return ui_kit.metric("zh", name)


def detect_lang(question: str, fallback: str) -> str:
    """Language of the *question*, not of the UI.

    Any CJK character ⇒ zh (mixed input answers in Chinese). ASCII letters or
    digits without CJK ⇒ en. Neither ⇒ the caller's fallback.
    """
    q = question or ""
    if _CJK.search(q):
        return "zh"
    if re.search(r"[A-Za-z0-9]", q):
        return "en"
    return fallback if fallback in ui_kit.LANGS else "zh"


def pick_horizon(question: str, default: int = 5) -> int:
    """h1/h5/h20 or 1日/5日/20日 from the question; default 5."""
    for match in _HORIZON_RE.finditer(question or ""):
        value = match.group(1) or match.group(2)
        if value:
            return int(value)
    return default


def zh_term(value: Any) -> str:
    """`中文（original）` for known values; unknown values stay verbatim."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "是（True）" if value else "否（False）"
    raw = str(value)
    label = ui_kit.status_label("zh", raw)
    if label != raw and label != ui_kit.tr("zh", "status.unknown"):
        return f"{label}（{raw}）"
    extra = ui_kit.TERM_ZH.get(raw) or ui_kit.TERM_ZH.get(raw.lower())
    if extra:
        return f"{extra}（{raw}）"
    return raw


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None or isinstance(value, bool):
        return "—"
    if isinstance(value, (int, float)):
        text = f"{float(value):.{digits}f}".rstrip("0").rstrip(".")
        return text or "0"
    return str(value)


def _short(text: Any, limit: int = 220) -> str:
    value = "" if text is None else str(text)
    return value if len(value) <= limit else value[:limit - 1] + "…"


def _tr(lang: str, zh: str, en: str) -> str:
    return en if lang == "en" else zh


def _cite(type_: str, label: str, href: str) -> dict:
    return {"type": type_, "label": label, "href": href}


def _name_hit(name: str, q: str) -> bool:
    if not name:
        return False
    return re.search(r"(?<![a-z0-9_])" + re.escape(name.lower()) +
                     r"(?![a-z0-9_])", q) is not None


_DRAFT_WORDS = ("生成", "草稿", "构造", "build", "draft", "generate")
_NEW_FACTOR_RE = re.compile(r"新因子|因子公式|设计.{0,6}因子|factor idea", re.I)
_NEW_STRATEGY_RE = re.compile(r"新策略|规则策略|strategy rules|交易规则", re.I)
_GEN_STRATEGY_RE = re.compile(
    r"(生成|设计|做|写|build|draft|create).{0,12}(策略|strategy)", re.I)
_QUESTION_RE = re.compile(r"怎么|如何|为什么|what|how", re.I)


def route_question(question: str, factors: dict) -> str:
    """Deterministic intent routing shared by /ask and /route.

    Returns "terms" | "factor" | "strategy" | "qa". Generation needs an
    explicit verb + object; plain questions stay on the catalog path.
    """
    q = (question or "").strip()
    if not q:
        return "qa"
    if _NEW_FACTOR_RE.search(q):
        return "factor"
    if _NEW_STRATEGY_RE.search(q):
        return "strategy"
    if _GEN_STRATEGY_RE.search(q) and not _QUESTION_RE.search(q):
        return "terms"
    return "qa"


def _draft(factors: dict, q: str, lang: str) -> dict | None:
    if not any(word in q for word in _DRAFT_WORDS):
        return None
    picked = []
    for item in factors.get("factors") or []:
        name = str(item.get("name") or "")
        if name and _name_hit(name, q) and name not in picked:
            picked.append(name)
        if len(picked) >= 5:
            break
    if not picked:
        return None
    signs = []
    for name in picked:
        item = next((f for f in factors.get("factors") or []
                     if str(f.get("name")) == name), {})
        sign = -1 if str(item.get("direction")) == "low" else 1
        signs.append(f"{name}（{sign:+d}）")
    href = "/builder?factors=" + ",".join(picked)
    text = _tr(
        lang,
        "策略草稿（未校验、未回测）：" + "、".join(signs) + "。"
        f"打开 {href} 可调参数并下载 JSON。这不是 alpha 主张。",
        "Strategy draft (not validated, not backtested): "
        + ", ".join(signs) + ". "
        f"Open {href} to tune parameters and download the JSON. "
        "This is not an alpha claim.")
    return {"answer": text,
            "citations": [_cite("builder", "策略草稿", href)],
            "as_of": factors.get("as_of")}


def _backtest(backtests: dict | None, q: str, lang: str) -> dict | None:
    runs = (backtests or {}).get("runs") or []
    if not runs or not any(k in q for k in ("回测", "backtest")):
        return None
    picked = None
    for run in runs:
        names = [str(run.get("id")), str(run.get("name"))]
        names += [str(a) for a in run.get("aliases") or []]
        bases = [re.sub(r"_v\d+$", "", n) for n in names if n]
        bases += [b.split("_")[0] for b in bases if b]
        names += bases
        if any(name.lower() in q for name in names if name):
            picked = run
            break
    if picked is None:
        names = ", ".join(str(r.get("name") or r.get("id")) for r in runs)
        text = _tr(lang, "没有匹配的回测。可查看：" + names,
                   "No matching backtest. Available: " + names)
        return {"answer": text, "citations": [_cite("backtest", "回测", "/backtests")],
                "as_of": (backtests or {}).get("generated_at")}
    m = picked.get("metrics") or {}
    text = _tr(
        lang,
        f"回测 {picked.get('name')}（{picked.get('start')} → {picked.get('end')}）："
        f"总收益={_fmt(m.get('total_return_pct'), 2)}%；"
        f"年化={_fmt(m.get('annual_return_pct'), 2)}%；"
        f"夏普={_fmt(m.get('sharpe_ratio'), 3)}；"
        f"最大回撤={_fmt(m.get('max_drawdown_pct'), 2)}%；"
        f"交易={m.get('total_trades')}。展示性回测，判决以预注册 DSR/PBO 为准。",
        f"Backtest {picked.get('name')} ({picked.get('start')} -> "
        f"{picked.get('end')}): total={_fmt(m.get('total_return_pct'), 2)}%; "
        f"annual={_fmt(m.get('annual_return_pct'), 2)}%; "
        f"sharpe={_fmt(m.get('sharpe_ratio'), 3)}; "
        f"max drawdown={_fmt(m.get('max_drawdown_pct'), 2)}%; "
        f"trades={m.get('total_trades')}. Showcase only; verdicts use the "
        f"pre-registered DSR/PBO.")
    return {"answer": text, "citations": [
        _cite("backtest", str(picked.get("name")), f"/backtests/{picked.get('id')}")],
        "as_of": picked.get("end")}


def _method(q: str, lang: str) -> dict | None:
    asks = any(k in q for k in ("怎么选", "怎么预测", "方法论", "公式", "method"))
    if not asks:
        return None
    if any(k in q for k in ("选股", "selection", "筛股")):
        text = _tr(
            lang,
            "选股口径：最近120个交易日、主板（60/00）；成交额≥5000万、价格≤200、"
            "剔除ST与涨停、上市≥60日；ret20 的截面 z ×1.0 + idio_vol 的截面 z ×(-1.0)，"
            "winsor 1%/99%，取 top20。盘前用上一交易日收盘，盘中用分钟线临时日线，"
            "收盘后为最终名单。",
            "Selection: last 120 trading days, main board; amount>=50m, price<=200, "
            "drop ST/limit-up, listed>=60 sessions; z(ret20) x1.0 + z(idio_vol) x(-1.0), "
            "winsor 1/99, top 20. Pre-market uses previous close, intraday uses a partial "
            "day from minute bars, after-close is final.")
        return {"answer": text,
                "citations": [_cite("method", "计算口径", "/method")],
                "as_of": None}
    if any(k in q for k in ("预测", "forecast", "概率")):
        text = _tr(
            lang,
            "预测口径：特征 ret5/ret20/ret60、vol20、amount20；标签为 t+1 开盘到 "
            "t+1+h 收盘；raw=0.5·z(ret20)-0.3·z(vol20)+0.2·(-z(ret5))，方向经 Platt 校准；"
            "top20 按 |raw| 取极端；每日 21:25 收盘后生成。BSS=-6.928，概率饱和只显示 "
            ">99.9%/<0.1%，不是确定性。",
            "Forecast: features ret5/ret20/ret60, vol20, amount20; label = next open to "
            "t+1+h close; raw=0.5*z(ret20)-0.3*z(vol20)+0.2*(-z(ret5)); direction is "
            "Platt-calibrated; top20 by |raw|; generated 21:25 after close. BSS=-6.928; "
            "saturated probabilities show >99.9%/<0.1%, not certainty.")
        return {"answer": text,
                "citations": [_cite("method", "计算口径", "/method")],
                "as_of": None}
    return None


_AGENT_RE = re.compile(
    r"多\s*agent|智能体|决策委|agent\s*org|multi-?agent|agent\s*团队|"
    r"agent\s*team|否决|veto|为什么买", re.I)


def _agents(agents: dict | None, q: str, lang: str) -> dict | None:
    if not agents or not _AGENT_RE.search(q or ""):
        return None
    teams = agents.get("teams") or []
    sync = agents.get("sync") or []
    trail = agents.get("trail") or {}
    steps = trail.get("steps") or []
    latest = sync[0] if sync else {}
    orders = (agents.get("orders") or {}).get("status_counts") or {}
    chain = " → ".join(
        f"{ui_kit.agent_name(lang, 'role', s.get('agent'))}"
        f"({ui_kit.status_label(lang, s.get('status'))})" for s in steps) or "—"
    order_text = ", ".join(
        f"{ui_kit.agent_label(lang, 'status', k)}={v}"
        for k, v in sorted(orders.items())) or "—"
    order_note = ("已拒绝不是成交" if lang == "zh"
                  else "rejected is not a fill")
    detail = ""
    if any(k in q for k in ("否决", "veto", "为什么买", "why buy")) and steps:
        lines = [f"{s.get('step')}. "
                 f"{ui_kit.agent_name(lang, 'role', s.get('agent'))} "
                 f"[{ui_kit.agent_name(lang, 'artifact', s.get('type'))}] "
                 f"{ui_kit.agent_summary(lang, s.get('summary_parts'), s.get('summary'))} "
                 f"({ui_kit.status_label(lang, s.get('status'))})"
                 for s in steps]
        detail = "\n" + "\n".join(lines)
    if lang == "zh":
        text = (f"多智能体组织（影子/纸面，公网只读）：{len(teams)} 个角色；"
                f"最近同步={latest.get('trade_date')} "
                f"{ui_kit.agent_name(lang, 'sync', latest.get('sync'))} "
                f"已完成={latest.get('done')}/{latest.get('total')}；"
                f"最新决策链：{chain}；订单状态：{order_text}"
                f"（{order_note}）。公网只展示分工与审计，不下单。{detail}")
    else:
        text = (f"Agent org (shadow/paper, read-only): {len(teams)} roles; "
                f"latest sync={latest.get('trade_date')} "
                f"{ui_kit.agent_name(lang, 'sync', latest.get('sync'))} "
                f"done={latest.get('done')}/{latest.get('total')}; "
                f"decision trail: {chain}; orders: {order_text} "
                f"({order_note}). Public site is read-only; no orders. "
                f"{detail}")
    return {"answer": text,
            "citations": [_cite("agents", "多智能体", "/agents")],
            "as_of": agents.get("as_of")}


def _factor(factors: dict, q: str, lang: str) -> dict | None:
    items = factors.get("factors") or []
    for item in items:
        name = str(item.get("name") or "")
        if name and _name_hit(name, q):
            state = item.get("state")
            text = _tr(
                lang,
                f"因子 {name}：状态={zh_term(state)}；"
                f"方向={zh_term(item.get('direction'))}；"
                f"单位={item.get('unit') or '—'}；"
                f"起始={item.get('available_since') or '—'}；"
                f"原子库={zh_term(bool(item.get('in_library')))}；"
                f"登记簿={zh_term(bool(item.get('in_registry')))}。\n"
                f"描述（原文）：{_short(item.get('description'))}",
                f"Factor {name}: state={state}; direction={item.get('direction') or '—'}; "
                f"unit={item.get('unit') or '—'}; since={item.get('available_since') or '—'}; "
                f"library={'yes' if item.get('in_library') else 'no'}; "
                f"registry={'yes' if item.get('in_registry') else 'no'}.\n"
                f"Source text: {_short(item.get('description'))}")
            return {"answer": text, "citations": [
                _cite("factor", name, f"/factors?q={name}")],
                "as_of": factors.get("as_of")}
    return None


def _strategy(strategies: dict, q: str, lang: str) -> dict | None:
    groups = strategies.get("strategies") or []
    for alias, real in _ALIASES.items():
        if alias in q:
            q = q + " " + real
    for group in groups:
        name = str(group.get("name") or "")
        if not _name_hit(name, q):
            continue
        versions = group.get("versions") or []
        requested = None
        for token in _NUM.findall(q):
            try:
                candidate = int(float(token))
            except ValueError:
                continue
            if any(int(v.get("version") or 0) == candidate for v in versions):
                requested = candidate
                break
        picked = None
        for version in versions:
            if requested is not None and int(version.get("version") or 0) == requested:
                picked = version
                break
        if picked is None:
            picked = next((v for v in versions if v.get("latest")), versions[-1] if versions else None)
        if picked is None:
            continue
        metrics = picked.get("metrics") or {}
        text = _tr(
            lang,
            f"策略 {name} v{picked.get('version')}："
            f"状态={zh_term(picked.get('state'))}；"
            f"判决={zh_term(picked.get('verdict'))}；"
            f"{metric('DSR')}={_fmt(metrics.get('dsr'), 3)}；"
            f"{metric('PBO')}={_fmt(metrics.get('pbo'), 3)}；"
            f"{metric('Rank IC')}={_fmt(metrics.get('rank_ic'), 4)}；"
            f"可纸面={zh_term(picked.get('paper_ready'))}；"
            f"阻塞={zh_term(picked.get('paper_block_reason')) if picked.get('paper_block_reason') else '无'}。",
            f"Strategy {name} v{picked.get('version')}: state={picked.get('state')}; "
            f"verdict={picked.get('verdict')}; DSR={_fmt(metrics.get('dsr'), 3)}; "
            f"PBO={_fmt(metrics.get('pbo'), 3)}; Rank IC={_fmt(metrics.get('rank_ic'), 4)}; "
            f"paper_ready={picked.get('paper_ready')}; "
            f"block={picked.get('paper_block_reason') or 'none'}.")
        return {"answer": text, "citations": [
            _cite("strategy", f"{name} v{picked.get('version')}",
                  f"/strategies/{name}/{picked.get('version')}")],
            "as_of": strategies.get("as_of")}
    return None


def _account(paper: dict, q: str, lang: str) -> dict | None:
    accounts = paper.get("accounts") or {}
    for name, account in sorted(accounts.items()):
        if name.lower() not in q:
            continue
        risk = account.get("risk") or {}
        text = _tr(
            lang,
            f"纸面账户 {name}：截至（as_of）={account.get('as_of')}；"
            f"净值（NAV）={_fmt(account.get('nav'), 2)}；"
            f"现金（cash）={_fmt(account.get('cash'), 2)}；"
            f"持仓（positions）={risk.get('positions')}；"
            f"总暴露（gross）={_fmt(risk.get('gross_exposure'), 3)}；"
            f"{metric('HHI')}={_fmt(risk.get('hhi_nav'), 3)}；"
            f"标记（flags）="
            f"{'、'.join(zh_term(f) for f in (risk.get('flags') or [])) or '无'}。",
            f"Paper account {name}: as_of={account.get('as_of')}; NAV={_fmt(account.get('nav'), 2)}; "
            f"cash={_fmt(account.get('cash'), 2)}; positions={risk.get('positions')}; "
            f"gross={_fmt(risk.get('gross_exposure'), 3)}; HHI={_fmt(risk.get('hhi_nav'), 3)}; "
            f"flags={', '.join(risk.get('flags') or []) or 'none'}.")
        return {"answer": text, "citations": [
            _cite("paper", name, f"/paper/{name}")],
            "as_of": paper.get("as_of")}
    return None


def _forecast(forecast: dict, scores: dict, lang: str, *,
              horizon: int | None = None,
              scorecard: dict | None = None) -> dict | None:
    found = forecast.get("horizon")
    if found is None and isinstance(forecast.get("meta"), dict):
        found = forecast["meta"].get("horizon")
    horizon = horizon or found
    if horizon is None:
        return None
    entry = ((scorecard or {}).get("horizons") or {}).get(str(horizon)) or {}
    bss = entry.get("bss_min_of_dates")
    if scorecard and bss is None:
        rows = entry.get("rows") or [{}]
        reason = rows[0].get("reason") if rows else None
        if lang == "zh":
            text = (f"预测：预测期（horizon）=h{horizon}；"
                    f"截至（as_of）={forecast.get('as_of')}；"
                    f"未成熟（pending）：原因="
                    f"{zh_term(reason) or '未记录'}。"
                    f"未成熟 horizon 不显示分数。")
        else:
            text = (f"Forecast: horizon=h{horizon}; "
                    f"as_of={forecast.get('as_of')}; "
                    f"not matured (pending): reason={reason or 'unrecorded'}. "
                    f"No score is shown for an immature horizon.")
        return {"answer": text, "citations": [
            _cite("forecast", f"h{horizon}", f"/forecast?h={horizon}")],
            "as_of": forecast.get("as_of")}
    if scorecard:
        pooled = entry.get("pooled") or {}
        bss_text = f"{metric('BSS')}={_fmt(bss, 4)}"
        cover_text = f"覆盖（coverage）={_fmt(entry.get('coverage_pooled'), 3)}"
        n_text = f"样本数（n）={pooled.get('n')}"
        text_zh = (f"预测：预测期（horizon）=h{horizon}；"
                   f"截至（as_of）={forecast.get('as_of')}；"
                   f"{bss_text}；{cover_text}；{n_text}。"
                   f"负技能按记录展示，不是推荐。")
        text_en = (f"Forecast: horizon=h{horizon}; "
                   f"as_of={forecast.get('as_of')}; BSS={_fmt(bss, 4)}; "
                   f"coverage={_fmt(entry.get('coverage_pooled'), 3)}; "
                   f"n={pooled.get('n')}. "
                   f"Negative skill is recorded, not a recommendation.")
    else:
        metrics = scores.get("metrics") or {}
        text_zh = (f"预测：预测期（horizon）=h{horizon}；"
                   f"截至（as_of）={forecast.get('as_of')}；"
                   f"{metric('BSS')}={_fmt(metrics.get('brier_skill'), 4)}；"
                   f"方向命中率（direction_hit_rate）="
                   f"{_fmt(metrics.get('direction_hit_rate'), 3)}；"
                   f"样本数（n）={metrics.get('n')}。"
                   f"负技能按记录展示，不是推荐。")
        text_en = (f"Forecast: horizon=h{horizon}; "
                   f"as_of={forecast.get('as_of')}; "
                   f"BSS={_fmt(metrics.get('brier_skill'), 4)}; "
                   f"direction_hit_rate="
                   f"{_fmt(metrics.get('direction_hit_rate'), 3)}; "
                   f"n={metrics.get('n')}. "
                   f"Negative skill is recorded, not a recommendation.")
    return {"answer": _tr(lang, text_zh, text_en), "citations": [
        _cite("forecast", f"h{horizon}", f"/forecast?h={horizon}")],
        "as_of": forecast.get("as_of") or scores.get("as_of")}


def _selection(selection: dict, lang: str) -> dict | None:
    rows = selection.get("rows") or []
    if not rows:
        return None
    top = []
    for row in rows[:10]:
        symbol = str(row.get("symbol"))
        name = str(row.get("name") or "").strip()
        top.append(f"{symbol} {name}".strip() if name else symbol)
    text = _tr(
        lang,
        f"选股 Top 10（截至={selection.get('as_of')}，"
        f"覆盖率（coverage）={_fmt(selection.get('coverage'), 3)}）："
        f"{', '.join(top)}。默认研究盘，不是投资建议。",
        f"Selection top 10 (as_of={selection.get('as_of')}, coverage={_fmt(selection.get('coverage'), 3)}): "
        f"{', '.join(top)}. Default research rail, not investment advice.")
    return {"answer": text, "citations": [
        _cite("selection", "top10", "/overview")],
        "as_of": selection.get("as_of")}


def answer(question: str, lang: str, *,
           factors: dict, strategies: dict, paper: dict,
           selection: dict, forecast: dict, scores: dict,
           experiments: dict | None = None,
           realtime: dict | None = None,
           forecasts: dict | None = None,
           scorecard: dict | None = None,
           backtests: dict | None = None,
           agents: dict | None = None) -> dict:
    q = (question or "").strip()
    lang = detect_lang(q, lang if lang in ui_kit.LANGS else "zh")
    if not q:
        return {"ok": False, "error": "empty_question"}
    if len(q) > 200:
        return {"ok": False, "error": "question_too_long"}
    ql = q.lower()
    hit = _method(ql, lang)
    if hit:
        return {"ok": True, **hit,
                "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                                  "Research only; not investment advice.")}
    hit = _backtest(backtests, ql, lang)
    if hit:
        return {"ok": True, **hit,
                "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                                  "Research only; not investment advice.")}
    hit = _agents(agents, ql, lang)
    if hit:
        return {"ok": True, **hit,
                "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                                  "Research only; not investment advice.")}
    draft = _draft(factors, ql, lang)
    if draft:
        return {"ok": True, **draft,
                "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                                  "Research only; not investment advice.")}
    # Account names contain strategy names ("strategy_paper_observing2_..."),
    # so the more specific account match is tried before the strategy match.
    for handler in (
        lambda: _factor(factors, ql, lang),
        lambda: _account(paper, ql, lang),
        lambda: _strategy(strategies, ql, lang),
    ):
        hit = handler()
        if hit:
            return {"ok": True, **hit,
                    "disclaimer": _tr(lang,
                                      "仅供研究，不构成投资建议。",
                                      "Research only; not investment advice.")}
    if any(k in ql for k in ("账户", "paper", "nav", "风险", "持仓")):
        accounts = paper.get("accounts") or {}
        if accounts:
            lines = []
            for name, account in sorted(accounts.items()):
                risk = account.get("risk") or {}
                if lang == "zh":
                    lines.append(
                        f"{name}：净值（NAV）={_fmt(account.get('nav'), 2)}，"
                        f"持仓（positions）={risk.get('positions')}，"
                        f"标记（flags）="
                        f"{'、'.join(zh_term(f) for f in (risk.get('flags') or [])) or '—'}")
                else:
                    lines.append(f"{name}: NAV={_fmt(account.get('nav'), 2)}, "
                                 f"positions={risk.get('positions')}, "
                                 f"flags={', '.join(risk.get('flags') or []) or '—'}")
            text = _tr(lang, "纸面账户：\n" + "\n".join(lines),
                       "Paper accounts:\n" + "\n".join(lines))
            return {"ok": True, "answer": text,
                    "citations": [_cite("paper", n, f"/paper/{n}")
                                  for n in sorted(accounts)],
                    "as_of": paper.get("as_of"),
                    "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                                      "Research only; not investment advice.")}
    if any(k in ql for k in ("预测", "forecast", "bss", "h1", "h5", "h20",
                             "5日", "5 日", "1日", "1 日", "20日", "20 日")):
        horizon = pick_horizon(ql)
        data = (forecasts or {}).get(horizon) or forecast
        hit = _forecast(data, scores, lang, horizon=horizon,
                        scorecard=scorecard)
        if hit:
            return {"ok": True, **hit,
                    "disclaimer": _tr(lang,
                                      "仅供研究，不构成投资建议。",
                                      "Research only; not investment advice.")}
    if any(k in ql for k in ("选股", "top", "today", "今日", "selection")):
        hit = _selection(selection, lang)
        if hit:
            return {"ok": True, **hit,
                    "disclaimer": _tr(lang,
                                      "仅供研究，不构成投资建议。",
                                      "Research only; not investment advice.")}
    if any(k in ql for k in ("实验", "experiment", "台账")):
        rows = (experiments or {}).get("experiments") or []
        counts: dict[str, int] = {}
        for row in rows:
            verdict = str(row.get("verdict") or "unknown")
            counts[verdict] = counts.get(verdict, 0) + 1
        text = _tr(
            lang,
            "实验台账共 " + str(len(rows)) + " 条；判决分布："
            + "、".join(f"{zh_term(k)}={v}" for k, v in sorted(counts.items()))
            + "。",
            f"Experiment ledger has {len(rows)} rows; verdicts: {counts}.")
        return {"ok": True, "answer": text, "citations": [],
                "as_of": (experiments or {}).get("as_of"),
                "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                                  "Research only; not investment advice.")}
    names = [str(f.get("name")) for f in (factors.get("factors") or [])[:8]]
    names += [str(g.get("name")) for g in (strategies.get("strategies") or [])[:4]]
    names += sorted((paper.get("accounts") or {}).keys())[:4]
    text = _tr(
        lang,
        "没有命中可回答的因子、策略、账户、预测或选股。可以试试："
        + "、".join(names[:8]),
        "No matching factor, strategy, account, forecast or selection. Try: "
        + ", ".join(names[:8]))
    return {"ok": True, "answer": text, "citations": [],
            "as_of": None,
            "disclaimer": _tr(lang, "仅供研究，不构成投资建议。",
                              "Research only; not investment advice.")}
