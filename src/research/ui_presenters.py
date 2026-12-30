# -*- coding: utf-8 -*-
"""Pure view-model presenters shared by the gateway and the static builder.

No file access, no data fetching, no HTML page shell. Inputs are already
sanitized catalog/view-model dicts. Outputs are plain values or ui_kit.Html
fragments.
"""
from __future__ import annotations

import html
import re
from typing import Any, Iterable
from urllib.parse import quote

from src.research import ui_kit
from src.research.ui_kit import Html, badge, bool_badge, tr


def short(text: Any, limit: int = 160) -> str:
    value = "" if text is None else str(text)
    return value if len(value) <= limit else value[:limit - 1] + "…"


def flag_names(flags: Any) -> list[str]:
    out = []
    for flag in flags or []:
        name = str(flag).split(":", 1)[0]
        if name not in out:
            out.append(name)
    return out


def fmt_num(value: Any, digits: int = 4) -> Any:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        text = f"{float(value):.{digits}f}".rstrip("0").rstrip(".")
        return text or "0"
    return value


def fmt_money(value: Any) -> Any:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return f"{float(value):,.2f}"
    return value


def fmt_prob(value: Any, digits: int = 1) -> Any:
    """Probability with open bounds instead of a misleading 100%/0%."""
    if value is None or isinstance(value, bool):
        return value
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    if number >= 0.9995:
        return ">99.9%"
    if number <= 0.0005:
        return "<0.1%"
    return f"{number * 100:.{digits}f}%"


def forecast_saturation(rows: Any) -> tuple[int, int]:
    items = list(rows or [])
    saturated = 0
    for item in items:
        try:
            value = float((item or {}).get("p_up"))
        except (TypeError, ValueError):
            continue
        if value >= 0.9995 or value <= 0.0005:
            saturated += 1
    return saturated, len(items)


def fmt_pct(value: Any, digits: int = 1) -> Any:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return f"{float(value) * 100:.{digits}f}%"
    return value


def check_label(lang: str, name: str) -> str:
    key = f"digest.{name}"
    if key in ui_kit.STRINGS:
        return tr(lang, key)
    return name


def _scalar(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float, str)):
        text = str(value)
        return text if len(text) <= 80 else text[:77] + "…"
    return None


_DIGEST_SENTENCES = {
    "per-account audit + attribution present": "逐账户审计与归因齐全",
    "attribution present or explicitly empty": "归因存在或显式为空",
    "no eligible strategy (valid state)": "没有合格策略（合法状态）",
}
_DIGEST_WORDS = (
    (re.compile(r"(?<![A-Za-z])warn(?![A-Za-z])"), "注意"),
    (re.compile(r"(?<![A-Za-z])fail(?![A-Za-z])"), "失败"),
    (re.compile(r"(?<![A-Za-z])ok(?![A-Za-z])"), "通过"),
    (re.compile(r"(?<![A-Za-z])clean(?![A-Za-z])"), "无异常"),
    (re.compile(r"(?<![A-Za-z])lag(?![A-Za-z])"), "滞后"),
    (re.compile(r"record-only"), "仅记录"),
    (re.compile(r"(?<![A-Za-z])TCA(?![A-Za-z])"), "交易成本分析（TCA）"),
    (re.compile(r"(?<![A-Za-z])bps(?![A-Za-z])"), "基点（bps）"),
)
_STALE = re.compile(r"^stale (\S+) artifact: (\d+)d$")
_SUMMARY_KEYS = {
    "failed_accounts": "失败账户", "warned_accounts": "告警账户",
    "missing": "缺失", "status": "状态", "reason": "原因",
    "gap_trading_days": "公告滞后交易日", "age_days": "天数",
    "mode": "模式", "as_of": "截至", "ok": "正常",
    "accounts": "账户", "horizons": "预测期",
    "last_trading": "最近交易日", "stock_daily_max": "日线最新",
    "max_ann_date": "最新公告日", "empty_dates": "空日期",
    "matured_dates": "已成熟日期", "pending_dates": "待成熟日期",
}
_CATALOG_ZH = {"experiment": "实验", "factor": "因子", "paper": "纸面",
               "strategy": "策略"}


def digest_text(lang: str, text: Any) -> str:
    """Translate known digest sentences/tokens; unknown text stays verbatim."""
    raw = "" if text is None else str(text).strip()
    if lang != "zh" or not raw:
        return raw
    if raw in _DIGEST_SENTENCES:
        return _DIGEST_SENTENCES[raw]
    stale = _STALE.match(raw)
    if stale:
        return f"{stale.group(1)} 产物过期：{stale.group(2)} 天"
    for pattern, replacement in _DIGEST_WORDS:
        raw = pattern.sub(replacement, raw)
    return raw


def check_summary(value: Any, lang: str = "zh") -> str:
    """One readable line; never dump nested JSON into the page."""
    if value is None:
        return ""
    if isinstance(value, list):
        return f"{len(value)} items"
    if not isinstance(value, dict):
        return _scalar(value) or ""
    def label(key: str) -> str:
        return _SUMMARY_KEYS.get(key, key) if lang == "zh" else key

    parts: list[str] = []
    for key in ("failed_accounts", "warned_accounts", "missing"):
        if value.get(key):
            parts.append(
                f"{label(key)}={', '.join(str(x) for x in value[key])}")
    for key in ("status", "reason", "gap_trading_days", "age_days", "mode",
                "as_of", "ok"):
        if key in value and value[key] is not None:
            item = value[key]
            if lang == "zh" and key in ("status", "reason", "mode", "ok"):
                text = ui_kit.status_label("zh", item)
                if text == str(item):
                    text = str(ui_kit.term("zh", item))
                item = text
            parts.append(f"{label(key)}={_scalar(item)}")
    if isinstance(value.get("accounts"), dict):
        parts.append(f"{label('accounts')}={len(value['accounts'])}")
    if isinstance(value.get("horizons"), dict):
        parts.append(f"{label('horizons')}: " + ", ".join(
            f"h{k}=" + str(ui_kit.term(lang, v) if lang == "zh" else v)
            for k, v in value["horizons"].items()))
    if not parts:
        for key, item in value.items():
            text = _scalar(item)
            if text is not None:
                parts.append(f"{label(key)}={text}")
            if len(parts) >= 3:
                break
    return "; ".join(parts[:4])


def factor_summary(catalog: dict) -> dict:
    states = catalog.get("states") or {}
    return {
        "count": catalog.get("count"),
        "live": catalog.get("live_count"),
        "states": states,
    }


def factor_rows(catalog: dict, lang: str, *, link: bool = False
                ) -> tuple[list[str], list[list]]:
    headers = [
        tr(lang, "th.name"), tr(lang, "th.state"), tr(lang, "th.direction"),
        tr(lang, "th.unit"), tr(lang, "th.since"), tr(lang, "th.in_library"),
        tr(lang, "th.in_registry"), tr(lang, "th.description"),
    ]
    rows = []
    for item in catalog.get("factors") or []:
        name = item.get("name")
        name_cell = name
        if link and name:
            name_cell = ui_kit.Html(
                f'<a href="/factors/{quote(str(name), safe="")}">'
                f'{html.escape(str(name))}</a>')
        rows.append([
            name_cell,
            badge(lang, item.get("state")),
            ui_kit.term(lang, item.get("direction")),
            ui_kit.term(lang, item.get("unit")),
            item.get("available_since"),
            bool_badge(lang, item.get("in_library")),
            bool_badge(lang, item.get("in_registry")),
            short(item.get("description")),
        ])
    return headers, rows


def strategy_rows(catalog: dict, lang: str) -> tuple[list[str], list[list]]:
    headers = [
        tr(lang, "th.name"), tr(lang, "th.version"), tr(lang, "th.state"),
        tr(lang, "th.verdict"), tr(lang, "th.dsr"), tr(lang, "th.pbo"),
        tr(lang, "th.rank_ic"), tr(lang, "th.paper_ready"),
        tr(lang, "th.block"),
    ]
    rows = []
    for group in catalog.get("strategies") or []:
        for version in group.get("versions") or []:
            metrics = version.get("metrics") or {}
            rows.append([
                version.get("name") or group.get("name"),
                version.get("version"),
                badge(lang, version.get("state")),
                badge(lang, version.get("verdict")),
                fmt_num(metrics.get("dsr"), 3),
                fmt_num(metrics.get("pbo"), 3),
                fmt_num(metrics.get("rank_ic"), 4),
                bool_badge(lang, version.get("paper_ready")),
                ui_kit.term(lang, version.get("paper_block_reason")) or "",
            ])
    return headers, rows


def paper_rows(catalog: dict, lang: str) -> tuple[list[str], list[list]]:
    headers = [
        tr(lang, "th.account"), tr(lang, "th.as_of"), tr(lang, "th.nav"),
        tr(lang, "th.cash"), tr(lang, "th.positions"), tr(lang, "th.gross"),
        tr(lang, "th.hhi"), tr(lang, "th.top5"), tr(lang, "th.var95"),
        tr(lang, "th.flags"),
    ]
    rows = []
    for name, account in sorted((catalog.get("accounts") or {}).items()):
        risk = account.get("risk") or {}
        rows.append([
            name,
            account.get("as_of"),
            fmt_money(account.get("nav")),
            fmt_money(account.get("cash")),
            (account.get("counts") or {}).get("positions"),
            fmt_pct(risk.get("gross_exposure")),
            fmt_pct(risk.get("hhi_nav")),
            fmt_pct(risk.get("top5_weight")),
            fmt_pct(risk.get("var95"), 2),
            ", ".join(str(ui_kit.term(lang, f))
                      for f in flag_names(risk.get("flags"))),
        ])
    return headers, rows


def _name(item: dict, names: dict | None) -> Any:
    name = item.get("name")
    if name:
        return name
    if names:
        return names.get(str(item.get("symbol") or "")) or None
    return None


def selection_rows(selection: dict, limit: int = 10, *,
                   names: dict | None = None) -> list[list]:
    rows = []
    for rank, item in enumerate((selection.get("rows") or [])[:limit], 1):
        rows.append([
            rank, item.get("symbol"), _name(item, names),
            fmt_num(item.get("score"), 3), fmt_num(item.get("close"), 2),
            item.get("industry"),
        ])
    return rows


def forecast_rows(forecast: dict, limit: int = 10, *,
                  names: dict | None = None, lang: str = "zh"
                  ) -> list[list]:
    rows = []
    source = forecast.get("top") or forecast.get("rows") or []
    for rank, item in enumerate(source[:limit], 1):
        rows.append([
            rank, item.get("symbol"), _name(item, names),
            ui_kit.term(lang, item.get("direction")),
            fmt_prob(item.get("p_up"), 1), fmt_pct(item.get("q50"), 2),
        ])
    return rows


def experiments_rows(catalog: dict, lang: str) -> tuple[list[str], list[list]]:
    headers = [
        tr(lang, "th.experiment"), tr(lang, "th.verdict"),
        tr(lang, "th.family"), tr(lang, "th.period"),
        tr(lang, "th.rank_ic"), tr(lang, "th.dsr"), tr(lang, "th.pbo"),
        tr(lang, "th.created"),
    ]
    rows = []
    for item in catalog.get("experiments") or []:
        m = item.get("metrics") or {}
        start, end = item.get("data_start"), item.get("data_end")
        period = f"{start or '—'} → {end or '—'}"
        rows.append([
            item.get("experiment_id"),
            badge(lang, item.get("verdict")),
            item.get("mechanism_family"),
            period,
            fmt_num(m.get("rank_ic", item.get("rank_ic")), 4),
            fmt_num(m.get("dsr", item.get("dsr")), 3),
            fmt_num(m.get("pbo", item.get("pbo")), 3),
            item.get("created_at"),
        ])
    return headers, rows


def digest_rows(digest: dict, lang: str) -> list[list]:
    rows = []
    for check in digest.get("checks") or []:
        rows.append([
            check_label(lang, str(check.get("name") or "")),
            badge(lang, check.get("status")),
            digest_text(lang, check.get("detail")),
            check_summary(check.get("value"), lang),
        ])
    return rows


def kpi_items(*, beta: dict, paper: dict, strategies: dict, factors: dict,
              forecast: dict, scores: dict, lang: str) -> list[Html]:
    paper_accounts = paper.get("count")
    positions = sum(int((a.get("counts") or {}).get("positions") or 0)
                    for a in (paper.get("accounts") or {}).values())
    versions = 0
    ready = 0
    for group in strategies.get("strategies") or []:
        for version in group.get("versions") or []:
            versions += 1
            if version.get("paper_ready") is True:
                ready += 1
    skills = (scores.get("metrics") or {}).get("brier_skill")
    score_as_of = scores.get("as_of")
    return [
        ui_kit.kpi(lang, tr(lang, "overview.paper_accounts"), paper_accounts,
                   hint=f"{tr(lang, 'overview.positions')} {positions}"),
        ui_kit.kpi(lang, tr(lang, "overview.strategies"), versions,
                   hint=f"{tr(lang, 'overview.paper_ready')} {ready}"),
        ui_kit.kpi(lang, tr(lang, "overview.factors"), factors.get("count"),
                   hint=f"{tr(lang, 'overview.live')} {factors.get('live_count')}",
                   tone="warn" if (factors.get("live_count") or 0) == 0 else "default"),
        ui_kit.kpi(lang, tr(lang, "overview.forecast_bss"), fmt_num(skills, 4),
                   hint=f"{tr(lang, 'overview.score_as_of')} {score_as_of or '—'}",
                   tone="bad" if isinstance(skills, (int, float)) and skills < 0 else "default"),
    ]


def overview_digest_rows(digest: dict, lang: str) -> tuple[list[str], list[list]]:
    headers = [tr(lang, "th.check"), tr(lang, "th.status"),
               tr(lang, "th.detail"), tr(lang, "th.summary")]
    return headers, digest_rows(digest, lang)


def realtime_counts(data: dict, lang: str) -> list[Html]:
    counts = data.get("counts") or {}
    return [
        ui_kit.kpi(lang, tr(lang, "realtime.emitted"), counts.get("emitted")),
        ui_kit.kpi(lang, tr(lang, "realtime.folded"), counts.get("folded")),
        ui_kit.kpi(lang, tr(lang, "realtime.suppressed"),
                   counts.get("suppressed")),
    ]


def realtime_rows(data: dict, lang: str = "zh") -> list[list]:
    """Alert rows; percent is pre-formatted so it never reads as a ratio."""
    rows = []
    for item in data.get("recent") or []:
        pct = item.get("change_pct")
        try:
            pct_text = f"{float(pct) * 100:+.2f}%"
        except (TypeError, ValueError):
            pct_text = "—"
        rows.append([
            item.get("ts") or item.get("date"),
            item.get("symbol"),
            item.get("name"),
            ui_kit.term(lang, item.get("rule")),
            ui_kit.term(lang, item.get("direction")),
            item.get("price"),
            pct_text,
            item.get("confidence"),
            item.get("reason"),
        ])
    return rows


def catalog_rows(beta: dict, lang: str) -> list[list]:
    rows = []
    for name, item in sorted((beta.get("catalogs") or {}).items()):
        label = _CATALOG_ZH.get(name, name)
        if lang == "zh" and label != name:
            label = f"{label}（{name}）"
        rows.append([label, badge(lang, (item or {}).get("status")),
                     (item or {}).get("count"), (item or {}).get("generated_at")])
    return rows


def strategy_cards(catalog: dict, lang: str, *, path: str = "/strategies"
                   ) -> list[Html]:
    """Gateway-only cards; static site uses `strategy_rows` + table."""
    cards = []
    for group in catalog.get("strategies") or []:
        for version in group.get("versions") or []:
            metrics = version.get("metrics") or {}
            name = version.get("name") or group.get("name")
            number = version.get("version")
            title = f"{name} v{number}"
            body = (
                f'<div class="chip-row">{badge(lang, version.get("state"))}'
                f'{badge(lang, version.get("verdict"))}'
                f'{bool_badge(lang, version.get("paper_ready"))}</div>'
                f'{ui_kit.metric_grid(lang, [(ui_kit.metric(lang, "DSR"), fmt_num(metrics.get("dsr"), 3)), (ui_kit.metric(lang, "PBO"), fmt_num(metrics.get("pbo"), 3)), (ui_kit.metric(lang, "Rank IC"), fmt_num(metrics.get("rank_ic"), 4))], cols=3).value}'
                f'<p class="card-sub">'
                f'{ui_kit.term(lang, version.get("paper_block_reason")) or ""}</p>'
                f'<a class="button" href="{path}/{quote(str(name), safe="")}/{number}">'
                f'{tr(lang, "strategies.detail")}</a>'
            )
            cards.append(ui_kit.card(title, body))
    return cards
