# -*- coding: utf-8 -*-
"""Build the sanitized static site for a Hugging Face Static Space.

    py -3.11 -m scripts.build_static_site

Input is only ``logs/research/panel``. Output is ``dist/hf_space``. No market
DB, no strategy run, no factor computation, no backend, no auth.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import public_api, ui_kit, ui_presenters  # noqa: E402

_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[\\/][^\n\r\"']*|\\\\[^\s\"']+|(?<![\w])/(?:Users|home|tmp|var)/[^\s\"']*)"
)
_DROP = {"secret", "token", "password", "api_key", "authorization",
         "note", "spec", "trades", "positions", "tca", "attribution",
         "error", "decision_id", "order_id", "snapshot_id"}
_METRICS = ("rank_ic", "icir", "dsr", "pbo", "q5_q1_net_annual",
            "ls_sharpe_net", "max_drawdown_net", "turnover_daily")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(value):
    if isinstance(value, str):
        text = _PATH_RE.sub("<redacted-path>", value.replace("\x00", ""))
        return text[:600]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()
                if str(k).lower() not in _DROP}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


def _read(panel: Path, name: str) -> dict:
    try:
        data = json.loads((panel / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _json(path: Path, payload) -> None:
    _write(path, json.dumps(_clean(payload), ensure_ascii=False,
                            sort_keys=True, default=str) + "\n")


def _static_page(lang: str, title: str, body: str, *, current: str,
                 alt: str, subtitle: str | None = None,
                 meta: list[str] | None = None) -> str:
    return ui_kit.page(
        lang, title, body, current=current, static=True,
        css_href="style.css", lang_alt=alt, subtitle=subtitle,
        meta=meta or ())


def _meta(lang: str, payload: dict, *extra) -> list[str]:
    as_of = payload.get("as_of")
    generated = payload.get("generated_at")
    if generated is None and isinstance(payload.get("meta"), dict):
        generated = payload["meta"].get("generated_at")
    out = []
    if as_of:
        out.append(f"{ui_kit.tr(lang, 'common.as_of')} {as_of}")
    if generated:
        out.append(f"{ui_kit.tr(lang, 'common.generated_at')} {generated}")
    out.extend(str(x) for x in extra if x)
    return out


def _overview(lang: str, *, beta: dict, factors: dict, strategies: dict,
              paper: dict, selection: dict, forecast: dict, scores: dict,
              digest: dict, names: dict | None = None) -> str:
    pstatus = beta.get("paper_status") or paper.get("paper_status") or "unknown"
    dstatus = (beta.get("digest") or {}).get("status") or digest.get("status")
    tone = ("bad" if dstatus in ("alert", "fail")
            else ("warn" if dstatus == "warn" else "ok"))
    banner = ui_kit.callout(
        lang, tone, ui_kit.tr(lang, "overview.status"),
        f"{ui_kit.tr(lang, 'paper.status')}="
        f"{ui_kit.term(lang, pstatus)}; "
        f"{ui_kit.tr(lang, 'overview.digest')}="
        f"{ui_kit.term(lang, dstatus) if dstatus else '—'}")
    kpis = "".join(str(x) for x in ui_presenters.kpi_items(
        beta=beta, paper=paper, strategies=strategies, factors=factors,
        forecast=forecast, scores=scores, lang=lang))
    sel_headers = [ui_kit.tr(lang, "th.rank"), ui_kit.tr(lang, "th.symbol"),
                   ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.score"),
                   ui_kit.tr(lang, "th.close"), ui_kit.tr(lang, "th.industry")]
    sel = ui_kit.table(lang, sel_headers,
                       ui_presenters.selection_rows(selection, names=names),
                       numeric=(0, 3, 4))
    fc_headers = [ui_kit.tr(lang, "th.rank"), ui_kit.tr(lang, "th.symbol"),
                  ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.direction"),
                  ui_kit.tr(lang, "th.p_up"), ui_kit.tr(lang, "th.q50")]
    fc = ui_kit.table(lang, fc_headers,
                      ui_presenters.forecast_rows(
                          forecast, names=names, lang=lang),
                      numeric=(0, 4, 5))
    dg_headers, dg_rows = ui_presenters.overview_digest_rows(digest, lang)
    dg = ui_kit.table(lang, dg_headers, dg_rows)
    st_headers, st_rows = ui_presenters.strategy_rows(strategies, lang)
    st = ui_kit.table(lang, st_headers, st_rows, numeric=(1, 4, 5, 6))
    pp_headers, pp_rows = ui_presenters.paper_rows(paper, lang)
    pp = ui_kit.table(lang, pp_headers, pp_rows, numeric=(2, 3, 4, 5, 6, 7, 8))
    cat = ui_kit.table(
        lang, [ui_kit.tr(lang, "overview.catalog"),
               ui_kit.tr(lang, "common.status"),
               ui_kit.tr(lang, "overview.catalog_count"),
               ui_kit.tr(lang, "common.generated_at")],
        ui_presenters.catalog_rows(beta, lang))
    body = (
        f"{banner}<div class=\"kpi-grid\">{kpis}</div>"
        f"<div class=\"grid-2\">"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.selection'), sel, sub=ui_kit.tr(lang, 'overview.selection_sub'))}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.forecast'), fc, sub=ui_kit.tr(lang, 'overview.forecast_sub'))}"
        "</div>"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.digest'), dg, sub=ui_kit.tr(lang, 'overview.digest_sub'))}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.strategy_summary'), st)}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.paper_summary'), pp)}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.catalogs'), cat)}"
        f'<p class="source-note">{html.escape(ui_kit.tr(lang, "common.source_note"))}</p>'
    )
    return _static_page(
        lang, ui_kit.tr(lang, "overview.title"), body, current="overview",
        alt=("index.en.html" if lang == "zh" else "index.html"),
        subtitle=ui_kit.tr(lang, "overview.subtitle"),
        meta=_meta(lang, selection or forecast,
                   f"{ui_kit.tr(lang, 'paper.status')}="
                   f"{ui_kit.term(lang, pstatus)}"))


def _factors_page(lang: str, factors: dict) -> str:
    headers, rows = ui_presenters.factor_rows(factors, lang)
    states = factors.get("states") or {}
    chips = ui_kit.chips(
        [(ui_kit.tr(lang, "overview.live"), factors.get("live_count")),
         (ui_kit.tr(lang, "common.count"), factors.get("count"))] +
        [(ui_kit.status_label(lang, k), v)
         for k, v in sorted(states.items())])
    caption = f"{len(rows)} {ui_kit.tr(lang, 'common.rows')}"
    body = (f"{chips}"
            f"{ui_kit.card(ui_kit.tr(lang, 'factors.summary'), ui_kit.table(lang, headers, rows, caption=caption))}"
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "common.source_note"))}</p>')
    return _static_page(
        lang, ui_kit.tr(lang, "factors.title"), body, current="factors",
        alt=("factors.en.html" if lang == "zh" else "factors.html"),
        subtitle=ui_kit.tr(lang, "factors.subtitle"),
        meta=_meta(lang, factors))


def _strategies_page(lang: str, strategies: dict) -> str:
    headers, rows = ui_presenters.strategy_rows(strategies, lang)
    body = (str(ui_kit.table(lang, headers, rows, numeric=(1, 4, 5, 6))) +
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "strategies.not_funded"))}</p>')
    return _static_page(
        lang, ui_kit.tr(lang, "strategies.title"), body, current="strategies",
        alt=("strategies.en.html" if lang == "zh" else "strategies.html"),
        subtitle=ui_kit.tr(lang, "strategies.subtitle"),
        meta=_meta(lang, strategies))


def _paper_page(lang: str, paper: dict) -> str:
    headers, rows = ui_presenters.paper_rows(paper, lang)
    status = str(paper.get("paper_status") or "unknown")
    banner = ""
    if status in ("pending", "skipped"):
        banner = str(ui_kit.callout(lang, "warn", ui_kit.tr(lang, "paper.status"),
                                   ui_kit.tr(lang, "paper.pending_banner")))
    body = (banner + str(ui_kit.table(lang, headers, rows, numeric=(2, 3, 4, 5, 6, 7, 8))) +
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "paper.tca_note"))}</p>')
    return _static_page(
        lang, ui_kit.tr(lang, "paper.title"), body, current="paper",
        alt=("paper.en.html" if lang == "zh" else "paper.html"),
        subtitle=ui_kit.tr(lang, "paper.subtitle"),
        meta=_meta(lang, paper, f"paper={status}"))


def _notebooks_page(lang: str) -> str:
    body = (
        str(ui_kit.callout(lang, "warn", ui_kit.tr(lang, "notebooks.local_only"),
                           ui_kit.tr(lang, "notebooks.boundary"))) +
        str(ui_kit.card(ui_kit.tr(lang, "notebooks.run"),
                        ui_kit.code_block("py -3.11 -m scripts.research_console"))) +
        str(ui_kit.card(ui_kit.tr(lang, "notebooks.template"),
                        ui_kit.code_block("notebooks/research_console.ipynb"))) +
        str(ui_kit.card(ui_kit.tr(lang, "notebooks.security"),
                        f'<p>{html.escape(ui_kit.tr(lang, "notebooks.boundary"))}</p>'))
    )
    return _static_page(
        lang, ui_kit.tr(lang, "notebooks.title"), body, current="notebooks",
        alt=("notebooks.en.html" if lang == "zh" else "notebooks.html"),
        subtitle=ui_kit.tr(lang, "notebooks.subtitle"))


def _about_page(lang: str) -> str:
    body = (
        str(ui_kit.card(ui_kit.tr(lang, "about.scope"),
                        f'<p>{html.escape(ui_kit.tr(lang, "about.scope_body"))}</p>')) +
        str(ui_kit.card(ui_kit.tr(lang, "about.sources"),
                        f'<p>{html.escape(ui_kit.tr(lang, "about.sources_body"))}</p>')) +
        str(ui_kit.callout(lang, "warn", ui_kit.tr(lang, "about.disclaimer"),
                           ui_kit.tr(lang, "about.disclaimer_body"))) +
        str(ui_kit.card(ui_kit.tr(lang, "about.static_title"),
                        f'<p>{html.escape(ui_kit.tr(lang, "about.static"))}</p>'))
    )
    return _static_page(
        lang, ui_kit.tr(lang, "about.title"), body, current="about",
        alt=("about.en.html" if lang == "zh" else "about.html"),
        subtitle=ui_kit.tr(lang, "about.subtitle"))


def build(*, panel: str | Path, out: str | Path) -> dict:
    panel = Path(panel)
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    beta = _read(panel, "beta.json")
    factors = _read(panel, "factor_catalog.json")
    strategies = _read(panel, "strategy_catalog.json")
    experiments = _read(panel, "experiment_catalog.json")
    paper = _read(panel, "paper_catalog.json")
    selection = _read(panel, "selection.json")
    validated3f = _read(panel, "validated3f_selection.json")
    forecast_got = public_api.load_forecast(panel, 5)
    forecast = (forecast_got.get("catalog") if forecast_got.get("ok")
                else _read(panel, "forecast.json"))
    scores = _read(panel, "forecast_scores.json")
    digest = _read(panel, "daily_digest.json")
    names = _read(panel, "stock_names.json").get("names") or {}

    # Pages get sanitized view-models; ui_kit itself never sanitizes.
    safe_beta = _clean(beta)
    safe_factors = _clean(factors)
    safe_strategies = _clean(strategies)
    safe_paper = _clean(paper)
    for name, account in (paper.get("accounts") or {}).items():
        if isinstance(account, dict) and name in (safe_paper.get("accounts") or {}):
            counts = account.get("counts") or {}
            safe_paper["accounts"][name]["counts"] = {
                "positions": counts.get("positions"),
                "trades": counts.get("trades"),
            }
    safe_selection = _clean(selection)
    safe_forecast = _clean(forecast)
    safe_scores = _clean(scores)
    safe_digest = _clean(digest)
    _write(out / "style.css", ui_kit.CSS)

    _json(out / "data" / "factor_catalog.json", {
        "as_of": factors.get("as_of"),
        "generated_at": factors.get("generated_at"),
        "status": factors.get("status"), "count": factors.get("count"),
        "live_count": factors.get("live_count"),
        "states": factors.get("states"),
        "factors": [{k: f.get(k) for k in (
            "name", "state", "direction", "unit", "available_since",
            "in_library", "in_registry", "description")}
            for f in factors.get("factors") or []],
    })
    _json(out / "data" / "strategy_catalog.json", {
        "as_of": strategies.get("as_of"),
        "generated_at": strategies.get("generated_at"),
        "status": strategies.get("status"), "count": strategies.get("count"),
        "strategies": [{
            "name": group.get("name"),
            "latest_version": group.get("latest_version"),
            "versions": [{
                "name": v.get("name"), "version": v.get("version"),
                "state": v.get("state"), "verdict": v.get("verdict"),
                "paper_ready": v.get("paper_ready"),
                "paper_block_reason": v.get("paper_block_reason"),
                "metrics": {k: (v.get("metrics") or {}).get(k)
                            for k in _METRICS},
            } for v in group.get("versions") or []],
        } for group in strategies.get("strategies") or []],
    })
    _json(out / "data" / "experiment_catalog.json", {
        "as_of": experiments.get("as_of"),
        "generated_at": experiments.get("generated_at"),
        "status": experiments.get("status"), "count": experiments.get("count"),
        "experiments": [{
            "experiment_id": e.get("experiment_id"),
            "verdict": e.get("verdict"),
            "mechanism_family": e.get("mechanism_family"),
            "data_start": e.get("data_start"), "data_end": e.get("data_end"),
            "created_at": e.get("created_at"),
            "metrics": {k: (e.get("metrics") or {}).get(k) for k in _METRICS},
        } for e in experiments.get("experiments") or []],
    })
    _json(out / "data" / "paper_catalog.json", {
        "as_of": paper.get("as_of"), "generated_at": paper.get("generated_at"),
        "status": paper.get("status"), "paper_status": paper.get("paper_status"),
        "count": paper.get("count"),
        "accounts": {name: {
            "as_of": acc.get("as_of"), "nav": acc.get("nav"),
            "cash": acc.get("cash"), "risk": acc.get("risk"),
            "counts": {
                "position_count": (acc.get("counts") or {}).get("positions"),
                "trade_count": (acc.get("counts") or {}).get("trades"),
            },
        } for name, acc in (paper.get("accounts") or {}).items()},
    })
    _json(out / "data" / "selection.json", {
        "as_of": selection.get("as_of"),
        "generated_at": selection.get("generated_at"),
        "status": selection.get("status"), "coverage": selection.get("coverage"),
        "top10": [r.get("symbol") for r in (selection.get("rows") or [])[:10]],
        "validated3f": {
            "as_of": validated3f.get("as_of"), "ok": validated3f.get("ok"),
            "top10": validated3f.get("top10"),
            "coverage": validated3f.get("coverage"),
            "term_coverage": validated3f.get("term_coverage"),
            "analyst_report_max_date": validated3f.get(
                "analyst_report_max_date"),
        },
    })
    _json(out / "data" / "forecast.json", {
        "as_of": forecast.get("as_of"),
        "generated_at": (forecast.get("meta") or {}).get("generated_at"),
        "horizon": forecast.get("horizon") or (forecast.get("meta") or {}).get(
            "horizon"),
        "status": scores.get("status"),
        "metrics_as_of": scores.get("as_of"),
        "metrics": {k: (scores.get("metrics") or {}).get(k) for k in (
            "brier", "brier_skill", "direction_hit_rate", "n")},
        "top": [{k: r.get(k) for k in (
            "symbol", "direction", "p_up", "q10", "q50", "q90", "confidence")}
            for r in (forecast.get("top") or forecast.get("rows") or [])[:10]],
    })
    _json(out / "data" / "overview.json", {
        "generated_at": _now(),
        "paper_status": beta.get("paper_status") or paper.get("paper_status"),
        "digest": beta.get("digest"),
        "catalogs": beta.get("catalogs"),
    })
    for resource, rows in (
            ("factors", factors.get("factors") or []),
            ("strategies", public_api.strategy_rows(strategies)),
            ("experiments", experiments.get("experiments") or []),
            ("selection", public_api.selection_rows(selection))):
        try:
            body, _ = public_api.csv_bytes(resource, rows)
        except ValueError:
            continue
        (out / "data").mkdir(parents=True, exist_ok=True)
        (out / "data" / f"{resource}.csv").write_bytes(body)

    pages = (
        ("index", lambda lang: _overview(
            lang, beta=safe_beta, factors=safe_factors,
            strategies=safe_strategies, paper=safe_paper,
            selection=safe_selection, forecast=safe_forecast,
            scores=safe_scores, digest=safe_digest, names=names)),
        ("factors", lambda lang: _factors_page(lang, safe_factors)),
        ("strategies", lambda lang: _strategies_page(lang, safe_strategies)),
        ("paper", lambda lang: _paper_page(lang, safe_paper)),
        ("notebooks", lambda lang: _notebooks_page(lang)),
        ("about", lambda lang: _about_page(lang)),
    )
    for base, render in pages:
        for lang in ("zh", "en"):
            filename = f"{base}.html" if lang == "zh" else f"{base}.en.html"
            _write(out / filename, render(lang))
    _write(out / "README.md", """---
title: FinAgent Research Snapshot
emoji: 📊
colorFrom: blue
colorTo: green
sdk: static
pinned: false
---

# FinAgent research snapshot

Single-tenant, paper-only, read-only. Not investment advice, not live quotes.

单租户、纸面、只读研究快照。不是投资建议，不是实时行情，不接单，不构成业绩。

- Chinese: `index.html`, `factors.html`, `strategies.html`, `paper.html`,
  `about.html`
- English: `index.en.html`, `factors.en.html`, `strategies.en.html`,
  `paper.en.html`, `about.en.html`
- Data: `data/*.json`, `data/*.csv`; every card carries `as_of`.
- No backend, no login, no API key, no orders.
""")
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*")
                   if p.is_file())
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    return {"out": str(out), "files": files, "bytes": size,
            "generated_at": _now()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="build HF static snapshot")
    ap.add_argument("--panel", default=str(
        _ROOT / "logs" / "research" / "panel"))
    ap.add_argument("--out", default=str(_ROOT / "dist" / "hf_space"))
    args = ap.parse_args(argv)
    try:
        summary = build(panel=Path(args.panel), out=Path(args.out))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": type(exc).__name__},
                         ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, **summary}, ensure_ascii=False,
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
