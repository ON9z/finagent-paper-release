# -*- coding: utf-8 -*-
"""Read-only beta gateway for a single-tenant research installation.

    python -X utf8 -m scripts.beta_gateway --host 127.0.0.1 --port 8900

Fronts only the research panel server (loopback 8899) plus a generated beta
dashboard. It never proxies the 8888 web server, never accepts writes except the
invite login, and never binds 0.0.0.0 by default.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import html
import ipaddress
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import catalog_qa, llm_draft, spec_draft, public_api, ui_kit, ui_presenters  # noqa: E402

COOKIE = "finagent_beta"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LANG_COOKIE = "finagent_lang"
LANG_TTL = 365 * 24 * 3600
TTL = 7 * 24 * 3600
ALLOW = {
    "beta", "daily_digest", "strategy_allocation",
    "risk_gate", "forecast", "forecast_scores", "structure", "selection",
    "validated3f_selection", "sector_forecast", "tradability", "weight_arms",
    "realtime",
}
LOGIN_LIMIT = (5, 60)
API_LIMIT = (60, 60)
KEY_LIMIT = (120, 60)
MAX_UPSTREAM = 2 * 1024 * 1024
UPSTREAM = "http://127.0.0.1:8899"
_SEG = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_CSS = """body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#222}
a{color:#0645ad}nav a{margin-right:1rem}.card{border:1px solid #ddd;border-radius:8px;padding:1rem;margin:1rem 0}
.bad{color:#a00}.ok{color:#060}.muted{color:#666}table{border-collapse:collapse;width:100%;margin:.5rem 0}
th,td{border:1px solid #ddd;padding:.35rem .5rem;text-align:left;vertical-align:top;font-size:.9rem}
th{background:#f6f6f6}pre{white-space:pre-wrap;word-break:break-word}code{background:#f4f4f4;padding:.05rem .25rem}
footer{margin-top:2rem;color:#666}"""


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_invites(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_secret(path: Path) -> bytes:
    try:
        raw = path.read_bytes().strip()
    except OSError as exc:
        raise RuntimeError("beta secret missing") from exc
    if len(raw) < 32:
        raise RuntimeError("beta secret too short")
    return raw


def _env_secret() -> bytes:
    raw = (os.environ.get("FINAGENT_BETA_SECRET") or "").strip()
    if not raw:
        raise RuntimeError(
            "FINAGENT_BETA_SECRET missing; add it under Studio Settings -> "
            "Environment variables -> Runtime, then Deep restart")
    if len(raw) == 64:
        try:
            raw_bytes = bytes.fromhex(raw)
        except ValueError:
            raw_bytes = raw.encode("utf-8")
    else:
        raw_bytes = raw.encode("utf-8")
    if len(raw_bytes) < 32:
        raise RuntimeError(
            "FINAGENT_BETA_SECRET too short; use 32+ bytes or 64 hex chars")
    return raw_bytes


def _env_invites() -> dict:
    raw = (os.environ.get("FINAGENT_BETA_INVITES_JSON") or "").strip()
    if raw:
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise RuntimeError("FINAGENT_BETA_INVITES_JSON invalid") from exc
        return data if isinstance(data, dict) else {}
    code = (os.environ.get("FINAGENT_BETA_INVITE_CODE") or "").strip()
    if code:
        return {_sha(code): {"label": "env", "expires": None}}
    return {}


def _rate_env(name: str, default: tuple[int, int]) -> tuple[int, int]:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        limit, window = (int(part) for part in raw.split(",", 1))
    except (TypeError, ValueError):
        return default
    if limit < 1 or window < 1:
        return default
    return limit, window


def _env_api_keys() -> dict:
    raw = (os.environ.get("FINAGENT_BETA_API_KEYS_JSON") or "").strip()
    if raw:
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise RuntimeError("FINAGENT_BETA_API_KEYS_JSON invalid") from exc
        keys = data.get("keys") if isinstance(data, dict) else None
        return keys if isinstance(keys, dict) else {}
    token = (os.environ.get("FINAGENT_BETA_API_KEY") or "").strip()
    if not token.startswith("fak_"):
        return {}
    digest = _sha(token)
    return {digest[:12]: {"sha256": digest, "label": "env",
                          "created": date.today().isoformat(),
                          "expires": None, "scopes": ["read"],
                          "revoked": False}}


def _b64(data: bytes) -> str:
    import base64
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    import base64
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_cookie(secret: bytes, now: float | None = None) -> str:
    exp = int((now or time.time()) + TTL)
    nonce = secrets.token_urlsafe(12)
    payload = f"{exp}|{nonce}"
    sig = _b64(hmac.new(secret, payload.encode(), hashlib.sha256).digest())
    return f"{payload}|{sig}"


def verify_cookie(secret: bytes, value: str | None,
                  now: float | None = None) -> bool:
    if not value:
        return False
    parts = value.split("|")
    if len(parts) != 3:
        return False
    exp, nonce, sig = parts
    try:
        if int(exp) < int(now or time.time()):
            return False
        expected = _b64(hmac.new(secret, f"{exp}|{nonce}".encode(),
                                 hashlib.sha256).digest())
    except ValueError:
        return False
    return hmac.compare_digest(sig, expected)


def load_api_keys(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    keys = data.get("keys") if isinstance(data, dict) else None
    return keys if isinstance(keys, dict) else {}


def verify_api_key(keys: dict, token: str | None,
                   now: float | None = None) -> tuple[dict | None, str]:
    if not token or not token.startswith("fak_"):
        return None, "malformed"
    digest = _sha(token)
    for key_id, item in (keys or {}).items():
        if not isinstance(item, dict):
            continue
        expected = str(item.get("sha256") or "")
        if expected and hmac.compare_digest(expected, digest):
            if item.get("revoked"):
                return None, "revoked"
            expires = str(item.get("expires") or "")[:10]
            if expires:
                try:
                    if date.today() > datetime.strptime(
                            expires, "%Y-%m-%d").date():
                        return None, "expired"
                except ValueError:
                    return None, "invalid_expiry"
            scopes = item.get("scopes") or []
            if "read" not in scopes:
                return None, "scope"
            return {"id": str(key_id), **item}, "ok"
    return None, "invalid"


def invite_ok(invites: dict, code: str, now: float | None = None) -> bool:
    if not code:
        return False
    digest = _sha(code.strip())
    item = invites.get(digest)
    if not isinstance(item, dict):
        return False
    exp = item.get("expires")
    if exp:
        try:
            if time.mktime(time.strptime(str(exp)[:10], "%Y-%m-%d")) < (
                    now or time.time()):
                return False
        except ValueError:
            return False
    return True


class Rate:
    def __init__(self, limit: int, window: int):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        now = now or time.time()
        q = self.hits[key]
        while q and q[0] <= now - self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        if len(self.hits) > 4096:
            for k in list(self.hits)[:1024]:
                if not self.hits[k]:
                    del self.hits[k]
        return True


def _nav() -> str:
    return ("<nav><a href='/'>overview</a><a href='/factors'>factors</a>"
            "<a href='/strategies'>strategies</a><a href='/paper'>paper</a>"
            "<a href='/notebooks'>notebooks</a><a href='/logout'>logout</a>"
            "</nav>")


def _page(title: str, body: str) -> bytes:
    text = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="/static/app.css"></head>
<body><h1>{html.escape(title)}</h1>{_nav()}{body}
<footer><small>Paper research only. Not investment advice. Single-tenant
read-only beta.</small></footer></body></html>"""
    return text.encode("utf-8")


def _table(headers: list[str], rows: list[list[object]]) -> str:
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(
            f"<td>{html.escape('' if v is None else str(v))}</td>" for v in row
        ) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _dashboard(panel: Path) -> bytes:
    data = {}
    try:
        data = json.loads((panel / "beta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    parts = ["<p class='muted'>Single-tenant paper research. Every card must "
             "be read with its as_of.</p>"]
    if not data:
        parts.append("<div class='card bad'>beta.json missing; run "
                     "scripts.beta_snapshot</div>")
    else:
        status = data.get("paper_status")
        if status:
            parts.append(f"<div class='card'><b>paper_status:</b> "
                         f"{html.escape(str(status))}</div>")
        for key in ("digest", "selection", "validated3f", "structure",
                    "forecast", "paper", "strategy", "allocator", "risk_gate",
                    "data", "catalogs"):
            if key in data:
                parts.append(f"<div class='card'><h2>{html.escape(key)}</h2>"
                             f"<pre>{html.escape(json.dumps(data[key], ensure_ascii=False, indent=1))}</pre></div>")
        parts.append(f"<p><small>generated_at: "
                     f"{html.escape(str(data.get('generated_at')))}</small></p>")
    parts.append("<p>Detail pages: <a href='/factors'>factors</a> · "
                 "<a href='/strategies'>strategies</a> · "
                 "<a href='/paper'>paper</a> · "
                 "<a href='/notebooks'>notebooks</a></p>")
    parts.append("<p>API v1: <a href='/api/v1/health'>health</a> · "
                 "see docs/research-api.md</p>")
    parts.append("<p>JSON: " + " ".join(
        f"<a href='/api/{n}.json'>{n}</a>" for n in sorted(ALLOW)) + "</p>")
    return _page("FinAgent research beta", "".join(parts))


def _missing_catalog(name: str) -> str:
    return (f"<div class='card bad'>catalog_{html.escape(name)} missing; "
            "run <code>py -3.11 -m scripts.build_research_catalog</code>"
            "</div>")


def _page_factors(panel: Path, query: str) -> bytes:
    parsed = urllib.parse.parse_qs(query)
    q = (parsed.get("q") or [""])[0][:64]
    state = (parsed.get("state") or [""])[0].lower()
    got = public_api.load_catalog(panel, "factors")
    if not got.get("ok"):
        return _page("Factors", _missing_catalog("factor"))
    catalog = got["catalog"]
    rows = public_api.filter_factors(catalog.get("factors") or [],
                                     q=q, state=state)
    states = catalog.get("states") or {}
    state_text = ", ".join(f"{k}={v}" for k, v in sorted(states.items()))
    parts = [f"<p class='muted'>as_of {html.escape(str(catalog.get('as_of')))}"
             f" · generated_at {html.escape(str(catalog.get('generated_at')))}"
             f" · live={catalog.get('live_count')} · count={catalog.get('count')}"
             f" · {html.escape(state_text)}</p>"]
    parts.append("<form method='get' action='/factors'>"
                 f"<input name='q' value='{html.escape(q)}' placeholder='search'>"
                 " <select name='state'><option value=''>all states</option>" +
                 "".join(f"<option value='{html.escape(s)}'"
                         f"{' selected' if s == state else ''}>"
                         f"{html.escape(s)}</option>"
                         for s in sorted((catalog.get("states") or {}).keys()))
                 + "</select> <button>filter</button></form>")
    parts.append(_table(
        ["name", "state", "direction", "unit", "available_since",
         "in_library", "in_registry", "description"],
        [[r.get("name"), r.get("state"), r.get("direction"), r.get("unit"),
          r.get("available_since"), r.get("in_library"),
          r.get("in_registry"),
          (r.get("description") or "")[:160]] for r in rows]))
    parts.append(f"<p class='muted'>{len(rows)} rows</p>")
    return _page("Factor catalog", "".join(parts))


def _page_strategies(panel: Path) -> bytes:
    got = public_api.load_catalog(panel, "strategies")
    if not got.get("ok"):
        return _page("Strategies", _missing_catalog("strategy"))
    catalog = got["catalog"]
    rows = []
    for group in catalog.get("strategies") or []:
        for version in group.get("versions") or []:
            metrics = version.get("metrics") or {}
            rows.append([
                version.get("name"), version.get("version"),
                version.get("state"), version.get("verdict"),
                metrics.get("dsr"), metrics.get("pbo"),
                version.get("paper_ready"),
                version.get("paper_block_reason"),
            ])
    parts = [f"<p class='muted'>as_of {html.escape(str(catalog.get('as_of')))}"
             " · WEAK_PASS is not a strong strategy; paper_ready only means "
             "the latest version is runnable, not funded.</p>"]
    parts.append(_table(
        ["name", "version", "state", "verdict", "DSR", "PBO",
         "paper_ready", "paper_block_reason"], rows))
    links = []
    for group in catalog.get("strategies") or []:
        for version in group.get("versions") or []:
            links.append(
                f"<a href='/strategies/{urllib.parse.quote(str(version.get('name')))}"
                f"/{version.get('version')}'>{html.escape(str(version.get('name')))}"
                f" v{version.get('version')}</a>")
    parts.append("<p>" + " · ".join(links) + "</p>")
    return _page("Strategy library", "".join(parts))


def _load_spec(name: str, version: int) -> dict:
    from src.research import strategy_library
    return strategy_library.load_spec(name, version)


def _find_version(catalog: dict, name: str, version: int | None) -> dict | None:
    for group in catalog.get("strategies") or []:
        if group.get("name") != name:
            continue
        versions = group.get("versions") or []
        if version is None:
            for item in versions:
                if item.get("latest"):
                    return item
            return versions[-1] if versions else None
        for item in versions:
            if int(item.get("version") or 0) == version:
                return item
    return None


def _page_strategy_detail(panel: Path, name: str,
                          version: int | None) -> bytes:
    got = public_api.load_catalog(panel, "strategies")
    if not got.get("ok"):
        return _page("Strategy", _missing_catalog("strategy"))
    item = _find_version(got["catalog"], name, version)
    if item is None:
        return _page("Strategy not found", "<div class='card bad'>not found</div>")
    metrics = item.get("metrics") or {}
    gates = item.get("gates") or {}
    parts = [f"<div class='card'><h2>{html.escape(name)} "
             f"v{item.get('version')}</h2>"
             f"<p>state={html.escape(str(item.get('state')))} · "
             f"verdict={html.escape(str(item.get('verdict')))} · "
             f"paper_ready={html.escape(str(item.get('paper_ready')))}</p>"
             f"<p class='muted'>equity_curve: not stored; only ledger metrics "
             "exist.</p></div>"]
    parts.append("<div class='card'><h3>metrics</h3>" + _table(
        ["metric", "value"], [[k, metrics.get(k)] for k in sorted(metrics)]))
    parts.append("</div><div class='card'><h3>gates</h3>" + _table(
        ["gate", "value"], [[k, gates.get(k)] for k in sorted(gates)]) + "</div>")
    spec_error = None
    try:
        spec = item.get("spec")
        if not isinstance(spec, dict):
            spec = _load_spec(name, int(item.get("version")))
        spec_text = json.dumps(spec, ensure_ascii=False, indent=2)
    except Exception as exc:  # noqa: BLE001
        spec_text = ""
        spec_error = type(exc).__name__
    if spec_error:
        parts.append(f"<div class='card bad'>spec_unavailable: "
                     f"{html.escape(spec_error)}</div>")
    else:
        parts.append("<div class='card'><h3>spec</h3><pre>" +
                     html.escape(spec_text) + "</pre></div>")
    return _page(f"Strategy {name} v{item.get('version')}", "".join(parts))


def _flag_names(flags: object) -> list[str]:
    out = []
    for flag in flags or []:
        text = str(flag).split(":", 1)[0]
        if text not in out:
            out.append(text)
    return out


def _public_account(account: dict) -> dict:
    out = dict(account)
    out["positions"] = [{
        k: p.get(k) for k in ("symbol", "total_qty", "available_qty",
                              "avg_cost", "current_price", "market_value",
                              "unrealized_pnl", "realized_pnl", "holding_days")
    } for p in account.get("positions") or []]
    out["trades"] = [{
        k: t.get(k) for k in ("executed_at", "symbol", "direction",
                              "quantity", "price", "amount", "total_cost")
    } for t in account.get("trades") or []]
    out["snapshots"] = [{
        k: s.get(k) for k in ("date", "total_value", "cash",
                              "positions_value", "daily_pnl",
                              "cumulative_pnl", "num_positions")
    } for s in account.get("snapshots") or []]
    for key in ("risk", "tca", "attribution"):
        part = dict(account.get(key) or {})
        if "flags" in part:
            part["flags"] = _flag_names(part.get("flags"))
        out[key] = part
    out.pop("error", None)
    return out


def _page_paper(panel: Path, query: str) -> bytes:
    got = public_api.load_catalog(panel, "paper")
    if not got.get("ok"):
        return _page("Paper accounts", _missing_catalog("paper"))
    catalog = got["catalog"]
    rows = []
    for name, account in sorted((catalog.get("accounts") or {}).items()):
        risk = account.get("risk") or {}
        rows.append([name, account.get("as_of"), account.get("nav"),
                     account.get("cash"), (account.get("counts") or {}).get(
                         "positions"), risk.get("gross_exposure"),
                     risk.get("hhi_nav"), risk.get("top5_weight"),
                     risk.get("var95"), ", ".join(_flag_names(risk.get("flags")))])
    parts = [f"<p class='muted'>paper_status={html.escape(str(catalog.get('paper_status')))}"
             f" · as_of {html.escape(str(catalog.get('as_of')))}"
             f" · prices_as_of is the snapshot date, not a live quote.</p>"]
    parts.append(_table(
        ["account", "as_of", "NAV", "cash", "positions", "gross", "HHI",
         "top5", "VaR95", "flags"], rows))
    parts.append("<p>" + " · ".join(
        f"<a href='/paper/{urllib.parse.quote(str(name))}'>{html.escape(str(name))}</a>"
        for name in sorted((catalog.get("accounts") or {}))) + "</p>")
    return _page("Paper accounts", "".join(parts))


def _page_paper_detail(panel: Path, name: str) -> bytes:
    got = public_api.load_catalog(panel, "paper")
    if not got.get("ok"):
        return _page("Paper account", _missing_catalog("paper"))
    catalog = got["catalog"]
    account = (catalog.get("accounts") or {}).get(name)
    if not isinstance(account, dict):
        return _page("Paper account not found",
                     "<div class='card bad'>not found</div>")
    risk = account.get("risk") or {}
    tca = account.get("tca") or {}
    attr = account.get("attribution") or {}
    parts = [f"<div class='card'><h2>{html.escape(name)}</h2>"
             f"<p>paper_status={html.escape(str(catalog.get('paper_status')))}"
             f" · as_of {html.escape(str(account.get('as_of')))}"
             f" · prices_as_of {html.escape(str(account.get('prices_as_of')))}</p>"
             f"<p class='muted'>No live quote. No real order. TCA is model "
             "accounting, not broker fills.</p></div>"]
    if catalog.get("paper_status") in ("pending", "skipped"):
        parts.append("<div class='card bad'>paper_pending: no accepted fill "
                     "for the latest paper run. This is not a track record."
                     "</div>")
    parts.append("<div class='card'><h3>positions</h3>" + _table(
        ["symbol", "qty", "available", "avg_cost", "price",
         "market_value", "unrealized", "realized"],
        [[p.get("symbol"), p.get("total_qty"), p.get("available_qty"),
          p.get("avg_cost"), p.get("current_price"), p.get("market_value"),
          p.get("unrealized_pnl"), p.get("realized_pnl")]
         for p in account.get("positions") or []]) + "</div>")
    parts.append("<div class='card'><h3>recent trades</h3>" + _table(
        ["executed_at", "symbol", "direction", "qty", "price", "amount",
         "total_cost"],
        [[t.get("executed_at"), t.get("symbol"), t.get("direction"),
          t.get("quantity"), t.get("price"), t.get("amount"),
          t.get("total_cost")] for t in (account.get("trades") or [])[:50]])
        + "</div>")
    parts.append("<div class='card'><h3>risk</h3>" + _table(
        ["field", "value"], [[k, risk.get(k)] for k in (
            "nav", "gross_exposure", "hhi_nav", "top5_weight", "var95",
            "positions")] + [["flags", ", ".join(_flag_names(risk.get("flags")))]])
        + "</div>")
    parts.append("<div class='card'><h3>TCA</h3>" + _table(
        ["field", "value"], [[k, tca.get(k)] for k in (
            "fill_rate", "filled", "orders", "trades", "fill_equals_limit",
            "slippage_modeled", "participation_median")]
        + [["flags", ", ".join(_flag_names(tca.get("flags")))]])
        + "</div>")
    parts.append("<div class='card'><h3>attribution</h3>" + _table(
        ["field", "value"], [[k, attr.get(k)] for k in (
            "method", "total_return", "benchmark_return", "excess_return",
            "total_pnl", "residual_pnl")]
        + [["flags", ", ".join(_flag_names(attr.get("flags")))]]) + "</div>")
    return _page(f"Paper {name}", "".join(parts))


def _page_notebooks() -> bytes:
    body = ("<div class='card'><p><b>Local only.</b> Notebooks are never "
            "served by this gateway and never proxy the local dashboard.</p>"
            "<p>Executable console (stdlib, read-only):</p>"
            "<pre>py -3.11 -m scripts.research_console</pre>"
            "<p>Template: <code>notebooks/research_console.ipynb</code>. "
            "It needs Jupyter/VS Code + ipykernel; without them it is only "
            "JSON, not a console.</p>"
            "<p>Do not bind a notebook server to a public interface; do not "
            "expose a kernel to beta users.</p></div>")
    return _page("Notebooks (local only)", body)


def _cat(panel: Path, name: str) -> dict:
    got = public_api.load_catalog(panel, name)
    return got.get("catalog") or {} if got.get("ok") else {}


def _panel(panel: Path, name: str) -> dict:
    got = public_api.load_panel(panel, name)
    return got.get("catalog") or {} if got.get("ok") else {}


def _meta(lang: str, as_of=None, generated=None, extra=()) -> list[str]:
    out = []
    if as_of:
        out.append(f"{ui_kit.tr(lang, 'common.as_of')} {as_of}")
    if generated:
        out.append(f"{ui_kit.tr(lang, 'common.generated_at')} {generated}")
    out.extend(str(item) for item in extra if item)
    return out


def _view_dashboard(panel: Path, lang: str, next_path: str) -> bytes:
    beta = _panel(panel, "beta")
    paper = _cat(panel, "paper")
    strategies = _cat(panel, "strategies")
    factors = _cat(panel, "factors")
    selection = public_api.load_selection(panel).get("catalog") or {}
    forecast = public_api.load_forecast(panel, 5).get("catalog") or {}
    scores = _panel(panel, "forecast_scores")
    scorecard = public_api.load_scorecard(panel)
    if scorecard.get("ok"):
        h5 = (scorecard.get("horizons") or {}).get("5") or {}
        scores = {"metrics": {"brier_skill": h5.get("bss_min_of_dates")},
                  "as_of": scorecard.get("as_of")}
    digest = _panel(panel, "daily_digest")
    pstatus = beta.get("paper_status") or paper.get("paper_status") or "unknown"
    dstatus = (beta.get("digest") or {}).get("status") or digest.get("status")
    tone = ("bad" if dstatus in ("alert", "fail")
            else ("warn" if dstatus == "warn" else "ok"))
    banner = ui_kit.callout(
        lang, tone, ui_kit.tr(lang, "overview.status"),
        f"{ui_kit.tr(lang, 'paper.status')}={ui_kit.term(lang, pstatus)}; "
        f"{ui_kit.tr(lang, 'overview.digest')}="
        f"{ui_kit.term(lang, dstatus) if dstatus else '—'}")
    kpis = "".join(str(item) for item in ui_presenters.kpi_items(
        beta=beta, paper=paper, strategies=strategies, factors=factors,
        forecast=forecast, scores=scores, lang=lang))
    names = _panel(panel, "stock_names").get("names") or {}
    sel_headers = [ui_kit.tr(lang, "th.rank"), ui_kit.tr(lang, "th.symbol"),
                   ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.score"),
                   ui_kit.tr(lang, "th.close"), ui_kit.tr(lang, "th.industry")]
    sel_rows = ui_presenters.selection_rows(selection, names=names)
    sel_table = (ui_kit.table(lang, sel_headers, sel_rows, numeric=(0, 3, 4))
                 if sel_rows else ui_kit.empty(lang))
    fc_headers = [ui_kit.tr(lang, "th.rank"), ui_kit.tr(lang, "th.symbol"),
                  ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.direction"),
                  ui_kit.tr(lang, "th.p_up"), ui_kit.tr(lang, "th.q50")]
    fc_rows = ui_presenters.forecast_rows(
        forecast, names=names, lang=lang)
    fc_table = (ui_kit.table(lang, fc_headers, fc_rows, numeric=(0, 4, 5))
                if fc_rows else ui_kit.empty(lang))
    sat, total = ui_presenters.forecast_saturation(
        (forecast.get("top") or forecast.get("rows") or [])[:10])
    fc_warn = ""
    if total and sat / total >= 0.5:
        fc_warn = ui_kit.callout(
            lang, "warn", ui_kit.tr(lang, "forecast.saturated"),
            f"{sat}/{total}")
    dg_headers, dg_rows = ui_presenters.overview_digest_rows(digest, lang)
    dg_table = ui_kit.table(lang, dg_headers, dg_rows)
    st_headers, st_rows = ui_presenters.strategy_rows(strategies, lang)
    st_table = (ui_kit.table(lang, st_headers, st_rows, numeric=(1, 4, 5, 6))
                if st_rows else ui_kit.empty(lang))
    pp_headers, pp_rows = ui_presenters.paper_rows(paper, lang)
    pp_table = (ui_kit.table(lang, pp_headers, pp_rows,
                             numeric=(2, 3, 4, 5, 6, 7, 8))
                if pp_rows else ui_kit.empty(lang))
    cat_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "overview.catalog"),
               ui_kit.tr(lang, "common.status"),
               ui_kit.tr(lang, "overview.catalog_count"),
               ui_kit.tr(lang, "common.generated_at")],
        ui_presenters.catalog_rows(beta, lang))
    sel_link = ('<p><a href="/selection">'
                + html.escape(ui_kit.tr(lang, "selection.open")) + "</a></p>")
    fc_link = ('<p><a href="/forecast">'
               + html.escape(ui_kit.tr(lang, "forecast.open")) + "</a></p>")
    cat_link = ('<p><a href="/experiments">'
                + html.escape(ui_kit.tr(lang, "experiments.title"))
                + " →</a></p>")
    source = f'<p class="source-note">{html.escape(ui_kit.tr(lang, "common.source_note"))}</p>'
    body = (
        f"{banner}<div class=\"kpi-grid\">{kpis}</div>"
        f"<div class=\"grid-2\">"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.selection'), str(sel_table) + sel_link, sub=ui_kit.tr(lang, 'overview.selection_sub'))}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.forecast'), str(fc_warn) + str(fc_table) + fc_link, sub=ui_kit.tr(lang, 'overview.forecast_sub'))}"
        "</div>"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.digest'), dg_table, sub=ui_kit.tr(lang, 'overview.digest_sub'))}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.strategy_summary'), st_table)}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.paper_summary'), pp_table)}"
        f"{ui_kit.card(ui_kit.tr(lang, 'overview.catalogs'), str(cat_table) + cat_link)}"
        + source
    )
    title = ui_kit.tr(lang, "overview.title")
    return ui_kit.page(
        lang, title, body, current="overview", next_path=next_path,
        subtitle=ui_kit.tr(lang, "overview.subtitle"),
        meta=_meta(lang, selection.get("as_of") or forecast.get("as_of"),
                   beta.get("generated_at"),
                   [f"paper={ui_kit.term(lang, pstatus)}"])).encode("utf-8")


def _view_factors(panel: Path, lang: str, query: str, next_path: str) -> bytes:
    catalog = _cat(panel, "factors")
    parsed = urllib.parse.parse_qs(query)
    q = (parsed.get("q") or [""])[0][:64]
    state = (parsed.get("state") or [""])[0].lower()
    factors = public_api.filter_factors(catalog.get("factors") or [],
                                        q=q, state=state)
    subset = dict(catalog)
    subset["factors"] = factors
    headers, rows = ui_presenters.factor_rows(subset, lang, link=True)
    states = catalog.get("states") or {}
    chips = ui_kit.chips(
        [(ui_kit.tr(lang, "overview.live"), catalog.get("live_count")),
         (ui_kit.tr(lang, "common.count"), catalog.get("count"))] +
        [(ui_kit.status_label(lang, k), v)
         for k, v in sorted(states.items())])
    options = "".join(
        f'<option value="{html.escape(k)}"'
        f'{" selected" if k == state else ""}>'
        f'{html.escape(ui_kit.status_label(lang, k))}</option>'
        for k in sorted(states))
    form = (
        "<form class=\"filters\" method=\"get\" action=\"/factors\">"
        f"<label>{html.escape(ui_kit.tr(lang, 'common.search'))}"
        f"<input name=\"q\" value=\"{html.escape(q)}\" "
        f"placeholder=\"{html.escape(ui_kit.tr(lang, 'factors.search_placeholder'))}\"></label>"
        f"<label>{html.escape(ui_kit.tr(lang, 'common.status'))}<select name=\"state\">"
        f"<option value=\"\">{html.escape(ui_kit.tr(lang, 'factors.all_states'))}</option>"
        f"{options}</select></label>"
        f"<button type=\"submit\">{html.escape(ui_kit.tr(lang, 'factors.filter'))}</button>"
        f"<a class=\"back-link\" href=\"/factors\">{html.escape(ui_kit.tr(lang, 'factors.reset'))}</a>"
        "</form>")
    caption = f"{len(rows)} {ui_kit.tr(lang, 'common.rows')}"
    body = (f"{chips}{form}"
            f"{ui_kit.card(ui_kit.tr(lang, 'factors.summary'), ui_kit.table(lang, headers, rows, caption=caption))}"
            f"<p class=\"source-note\">{html.escape(ui_kit.tr(lang, 'common.source_note'))}</p>")
    return ui_kit.page(
        lang, ui_kit.tr(lang, "factors.title"), body, current="factors",
        next_path=next_path, subtitle=ui_kit.tr(lang, "factors.subtitle"),
        meta=_meta(lang, catalog.get("as_of"), catalog.get("generated_at"))).encode("utf-8")


def _flatten_spec(value, prefix="", out=None):
    out = {} if out is None else out
    if isinstance(value, dict):
        for key in sorted(value):
            _flatten_spec(value[key], f"{prefix}.{key}" if prefix else key,
                          out)
    elif isinstance(value, list):
        out[prefix] = json.dumps(value, ensure_ascii=False, sort_keys=True)
    else:
        out[prefix] = value
    return out


def _spec_diff_rows(old: dict, new: dict) -> list[list]:
    fa, fb = _flatten_spec(old), _flatten_spec(new)
    rows = []
    for key in sorted(set(fa) | set(fb)):
        a, b = fa.get(key, "<missing>"), fb.get(key, "<missing>")
        if a == b:
            continue
        rows.append([key, str(a)[:80], str(b)[:80]])
    return rows


def _view_strategy_compare(panel: Path, lang: str, name: str,
                           next_path: str) -> bytes | None:
    catalog = _cat(panel, "strategies")
    group = next((g for g in catalog.get("strategies") or []
                  if str(g.get("name")) == name), None)
    if group is None:
        return None
    versions = group.get("versions") or []
    rows = []
    for version in versions:
        metrics = version.get("metrics") or {}
        num = int(version.get("version") or 0)
        rows.append([
            ui_kit.Html(
                f'<a href="/strategies/{urllib.parse.quote(name, safe="")}'
                f'/{num}">v{num}</a>'),
            ui_kit.badge(lang, version.get("state")),
            ui_kit.badge(lang, version.get("verdict")),
            ui_presenters.fmt_num(metrics.get("dsr"), 3),
            ui_presenters.fmt_num(metrics.get("pbo"), 3),
            ui_presenters.fmt_num(metrics.get("rank_ic"), 4),
            ui_kit.bool_badge(lang, version.get("paper_ready")),
        ])
    table = ui_kit.table(
        lang, [ui_kit.tr(lang, "th.version"), ui_kit.tr(lang, "th.state"),
               ui_kit.tr(lang, "th.verdict"), ui_kit.tr(lang, "th.dsr"),
               ui_kit.tr(lang, "th.pbo"), ui_kit.tr(lang, "th.rank_ic"),
               ui_kit.tr(lang, "th.paper_ready")],
        rows, numeric=(3, 4, 5))
    note = ""
    if len(versions) < 2:
        note = str(ui_kit.callout(lang, "warn",
                                  ui_kit.tr(lang, "strategies.compare"),
                                  ui_kit.tr(lang, "strategies.compare_single")))
    diff_card = ""
    if len(versions) >= 2:
        ordered = sorted(versions, key=lambda v: int(v.get("version") or 0))
        diff_rows = _spec_diff_rows(ordered[-2].get("spec") or {},
                                    ordered[-1].get("spec") or {})
        diff_table = (ui_kit.table(
            lang, [ui_kit.tr(lang, "th.field"), ui_kit.tr(lang, "th.old"),
                   ui_kit.tr(lang, "th.new")], diff_rows)
            if diff_rows else ui_kit.empty(lang))
        diff_card = str(ui_kit.card(
            f"{ui_kit.tr(lang, 'strategies.spec')} · v"
            f"{ordered[-2].get('version')} → v{ordered[-1].get('version')}",
            diff_table))
    body = (f'<a class="back-link" href="/strategies">← '
            f'{html.escape(ui_kit.tr(lang, "strategies.title"))}</a>'
            f'{note}{ui_kit.card(name, table)}{diff_card}')
    return ui_kit.page(
        lang, f"{name} · {ui_kit.tr(lang, 'strategies.compare')}", body,
        current="strategies", next_path=next_path,
        subtitle=ui_kit.tr(lang, "strategies.subtitle"),
        meta=_meta(lang, catalog.get("as_of"), catalog.get("generated_at"))).encode(
            "utf-8")


def _view_factor_detail(panel: Path, lang: str, name: str,
                        next_path: str) -> bytes | None:
    catalog = _cat(panel, "factors")
    item = next((f for f in catalog.get("factors") or []
                 if str(f.get("name")) == name), None)
    if item is None:
        return None
    usage = (_panel(panel, "factor_usage").get("factors") or {}).get(name) or []
    facts = [
        [ui_kit.tr(lang, "th.state"), ui_kit.badge(lang, item.get("state"))],
        [ui_kit.tr(lang, "th.direction"),
         ui_kit.term(lang, item.get("direction")) or "—"],
        [ui_kit.tr(lang, "th.unit"),
         ui_kit.term(lang, item.get("unit")) or "—"],
        [ui_kit.tr(lang, "th.since"), item.get("available_since") or "—"],
        [ui_kit.tr(lang, "th.in_library"),
         ui_kit.bool_badge(lang, item.get("in_library"))],
        [ui_kit.tr(lang, "th.in_registry"),
         ui_kit.bool_badge(lang, item.get("in_registry"))],
    ]
    fact_table = ui_kit.table(lang, [ui_kit.tr(lang, "th.metric"),
                                     ui_kit.tr(lang, "th.value")], facts)
    if usage:
        usage_rows = [[
            ui_kit.Html(
                f'<a href="/strategies/{urllib.parse.quote(str(u.get("name")), safe="")}'
                f'/{int(u.get("version") or 0)}">'
                f'{html.escape(str(u.get("name")))} v{int(u.get("version") or 0)}</a>'),
            ui_presenters.fmt_num(u.get("weight"), 3),
            u.get("transform") or "z",
        ] for u in usage]
        usage_table = ui_kit.table(
            lang, [ui_kit.tr(lang, "backtests.strategy"),
                   ui_kit.tr(lang, "builder.weight"),
                   ui_kit.tr(lang, "th.value")],
            usage_rows, numeric=(1,))
    else:
        usage_table = ui_kit.empty(lang, "factors.no_usage")
    description = str(item.get("description") or "").strip()
    body = (
        f'<a class="back-link" href="/factors">← '
        f'{html.escape(ui_kit.tr(lang, "factors.title"))}</a>'
        f'{ui_kit.card(name, fact_table)}'
        f'{ui_kit.card(ui_kit.tr(lang, "th.description"), "<p>" + html.escape(description) + "</p>")}'
        f'{ui_kit.card(ui_kit.tr(lang, "factors.used_by"), usage_table)}')
    return ui_kit.page(
        lang, name, body, current="factors", next_path=next_path,
        subtitle=ui_kit.tr(lang, "factors.subtitle"),
        meta=_meta(lang, catalog.get("as_of"), catalog.get("generated_at"))).encode(
            "utf-8")


def _view_strategies(panel: Path, lang: str, next_path: str) -> bytes:
    catalog = _cat(panel, "strategies")
    cards = "".join(str(c) for c in ui_presenters.strategy_cards(catalog, lang))
    if not cards:
        cards = str(ui_kit.empty(lang))
    body = (str(ui_kit.callout(lang, "warn", ui_kit.tr(lang, "common.note"),
                               ui_kit.tr(lang, "strategies.not_funded"))) +
            f'<div class="grid-2">{cards}</div>'
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "strategies.no_curve"))}</p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "strategies.title"), body, current="strategies",
        next_path=next_path, subtitle=ui_kit.tr(lang, "strategies.subtitle"),
        meta=_meta(lang, catalog.get("as_of"), catalog.get("generated_at"))).encode("utf-8")


def _view_strategy_detail(panel: Path, lang: str, name: str,
                          version: int | None, next_path: str) -> bytes:
    catalog = _cat(panel, "strategies")
    item = _find_version(catalog, name, version)
    if item is None:
        return ui_kit.error_page(
            lang, title=ui_kit.tr(lang, "error.title"),
            message=ui_kit.tr(lang, "error.not_found"), home_href="/strategies",
            static=False).encode("utf-8")
    metrics = item.get("metrics") or {}
    gates = item.get("gates") or {}
    title = f"{name} v{item.get('version')}"
    metric_html = ui_kit.metric_grid(lang, [
        (ui_kit.metric(lang, "DSR"), ui_presenters.fmt_num(metrics.get("dsr"), 3)),
        (ui_kit.metric(lang, "PBO"), ui_presenters.fmt_num(metrics.get("pbo"), 3)),
        (ui_kit.metric(lang, "Rank IC"),
         ui_presenters.fmt_num(metrics.get("rank_ic"), 4)),
        (ui_kit.metric(lang, "q5-q1"),
         ui_presenters.fmt_num(metrics.get("q5_q1_net_annual"), 4)),
        (ui_kit.metric(lang, "ICIR"), ui_presenters.fmt_num(metrics.get("icir"), 3)),
        (ui_kit.metric(lang, "Sharpe"),
         ui_presenters.fmt_num(metrics.get("ls_sharpe_net"), 3)),
    ], cols=3)
    gate_rows = []
    for key, gate in sorted(gates.items()):
        if isinstance(gate, dict):
            gate_rows.append([
                ui_kit.gate_label(lang, key),
                ui_presenters.fmt_num(gate.get("value")),
                ui_presenters.fmt_num(gate.get("threshold")),
                ui_kit.bool_badge(lang, gate.get("passed"))])
        else:
            gate_rows.append([
                ui_kit.gate_label(lang, key),
                ui_presenters.fmt_num(gate), "", ""])
    gates_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "th.gate"), ui_kit.tr(lang, "th.value"),
               ui_kit.tr(lang, "th.threshold"), ui_kit.tr(lang, "th.passed")],
        gate_rows, numeric=(1, 2))
    spec = item.get("spec")
    if isinstance(spec, dict):
        spec_body = ui_kit.code_block(json.dumps(spec, ensure_ascii=False, indent=2))
    else:
        spec_body = str(ui_kit.empty(lang, "strategies.spec_unavailable"))
    body = (
        f'<a class="back-link" href="/strategies">← {html.escape(ui_kit.tr(lang, "strategies.back"))}</a>'
        f'<p><a href="/strategies/{urllib.parse.quote(name, safe="")}/compare">'
        f'{html.escape(ui_kit.tr(lang, "strategies.compare"))} →</a></p>'
        f'<div class="chip-row">{ui_kit.badge(lang, item.get("state"))}'
        f'{ui_kit.badge(lang, item.get("verdict"))}'
        f'{ui_kit.bool_badge(lang, item.get("paper_ready"))}</div>'
        f'{ui_kit.callout(lang, "warn" if not item.get("paper_ready") else "ok", title, ui_kit.tr(lang, "strategies.not_funded") if not item.get("paper_ready") else ui_kit.tr(lang, "strategies.no_curve"))}'
        f'{ui_kit.card(ui_kit.tr(lang, "strategies.metrics"), metric_html)}'
        f'{ui_kit.card(ui_kit.tr(lang, "strategies.gates"), gates_table)}'
        f'{ui_kit.details(ui_kit.tr(lang, "strategies.spec"), spec_body, open_=False)}'
    )
    return ui_kit.page(
        lang, title, body, current="strategies", next_path=next_path,
        subtitle=ui_kit.tr(lang, "strategies.subtitle"),
        meta=_meta(lang, item.get("data_end"), item.get("created_at"))).encode("utf-8")


def _view_paper(panel: Path, lang: str, next_path: str) -> bytes:
    catalog = _cat(panel, "paper")
    headers, rows = ui_presenters.paper_rows(catalog, lang)
    status = catalog.get("paper_status") or "unknown"
    tone = ("bad" if status in ("unknown", "error", "fail")
            else ("warn" if status in ("pending", "skipped") else "ok"))
    banner = ui_kit.callout(
        lang, tone, ui_kit.tr(lang, "paper.status"),
        ui_kit.tr(lang, "paper.pending_banner") if tone == "warn"
        else f"{ui_kit.term(lang, status)}")
    paper_table = (ui_kit.table(lang, headers, rows,
                                numeric=(2, 3, 4, 5, 6, 7, 8))
                   if rows else ui_kit.empty(lang))
    body = (f"{banner}{ui_kit.card(ui_kit.tr(lang, 'paper.title'), paper_table)}"
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "paper.tca_note"))}</p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "paper.title"), body, current="paper",
        next_path=next_path, subtitle=ui_kit.tr(lang, "paper.subtitle"),
        meta=_meta(lang, catalog.get("as_of"), catalog.get("generated_at"),
                   [f"paper={ui_kit.term(lang, status)}"])).encode("utf-8")


def _view_paper_detail(panel: Path, lang: str, name: str,
                       next_path: str) -> bytes:
    catalog = _cat(panel, "paper")
    account = (catalog.get("accounts") or {}).get(name)
    if not isinstance(account, dict):
        return ui_kit.error_page(
            lang, title=ui_kit.tr(lang, "error.title"),
            message=ui_kit.tr(lang, "error.not_found"), home_href="/paper",
            static=False).encode("utf-8")
    risk = account.get("risk") or {}
    tca = account.get("tca") or {}
    attr = account.get("attribution") or {}
    status = catalog.get("paper_status") or "unknown"
    banner = ui_kit.callout(
        lang, "warn" if status in ("pending", "skipped") else "ok",
        ui_kit.tr(lang, "paper.status"),
        ui_kit.tr(lang, "paper.pending_banner") if status in ("pending", "skipped")
        else f"{ui_kit.term(lang, status)} · "
             f"{ui_kit.tr(lang, 'paper.prices_as_of')} "
             f"{account.get('prices_as_of') or '—'}")
    risk_html = ui_kit.metric_grid(lang, [
        (ui_kit.term(lang, "NAV"), ui_presenters.fmt_money(risk.get("nav"))),
        (ui_kit.term(lang, "gross"),
         ui_presenters.fmt_pct(risk.get("gross_exposure"))),
        (ui_kit.metric(lang, "HHI"), ui_presenters.fmt_pct(risk.get("hhi_nav"))),
        (ui_kit.term(lang, "top5"), ui_presenters.fmt_pct(risk.get("top5_weight"))),
        (ui_kit.term(lang, "VaR95"), ui_presenters.fmt_pct(risk.get("var95"), 2)),
        (ui_kit.term(lang, "positions"), risk.get("positions")),
    ], cols=3)
    tca_html = ui_kit.metric_grid(lang, [
        (ui_kit.tr(lang, "paper.fills"), tca.get("filled")),
        (ui_kit.tr(lang, "paper.orders"), tca.get("orders")),
        (ui_kit.tr(lang, "paper.fill_rate"), ui_presenters.fmt_pct(tca.get("fill_rate"))),
        (ui_kit.tr(lang, "paper.participation"), ui_presenters.fmt_pct(tca.get("participation_median"))),
        (ui_kit.tr(lang, "paper.slippage"), ui_presenters.bool_badge(lang, tca.get("slippage_modeled"))),
        (ui_kit.tr(lang, "paper.limit_eq"), ui_presenters.bool_badge(lang, tca.get("fill_equals_limit"))),
    ], cols=3)
    attr_html = ui_kit.metric_grid(lang, [
        (ui_kit.tr(lang, "paper.total_return"), ui_presenters.fmt_pct(attr.get("total_return"))),
        (ui_kit.tr(lang, "paper.benchmark"), ui_presenters.fmt_pct(attr.get("benchmark_return"))),
        (ui_kit.tr(lang, "paper.excess"), ui_presenters.fmt_pct(attr.get("excess_return"))),
        (ui_kit.tr(lang, "paper.total_pnl"), ui_presenters.fmt_money(attr.get("total_pnl"))),
        (ui_kit.tr(lang, "paper.residual"), ui_presenters.fmt_money(attr.get("residual_pnl"))),
        (ui_kit.tr(lang, "paper.method"),
         ui_kit.term(lang, attr.get("method"))),
    ], cols=3)
    positions = account.get("positions") or []
    trades = account.get("trades") or []
    pos_headers = [ui_kit.tr(lang, "th.symbol"), ui_kit.tr(lang, "th.qty"),
                   ui_kit.tr(lang, "th.available"), ui_kit.tr(lang, "th.avg_cost"),
                   ui_kit.tr(lang, "th.price"), ui_kit.tr(lang, "th.market_value")]
    pos_rows = [[p.get("symbol"), p.get("total_qty"), p.get("available_qty"),
                 ui_presenters.fmt_num(p.get("avg_cost"), 3),
                 ui_presenters.fmt_num(p.get("current_price"), 3),
                 ui_presenters.fmt_money(p.get("market_value"))] for p in positions]
    trade_headers = [ui_kit.tr(lang, "th.executed_at"), ui_kit.tr(lang, "th.symbol"),
                     ui_kit.tr(lang, "th.direction"), ui_kit.tr(lang, "th.qty"),
                     ui_kit.tr(lang, "th.price"), ui_kit.tr(lang, "th.amount")]
    trade_rows = [[t.get("executed_at"), t.get("symbol"),
                   ui_kit.term(lang, t.get("direction")),
                   t.get("quantity"), ui_presenters.fmt_num(t.get("price"), 3),
                   ui_presenters.fmt_money(t.get("amount"))] for t in trades[:50]]
    pos_table = ui_kit.table(lang, pos_headers, pos_rows, caption=ui_kit.tr(lang, "paper.positions_title"), numeric=(1, 2, 3, 4, 5)) if pos_rows else ui_kit.empty(lang, "paper.no_positions")
    trade_table = ui_kit.table(lang, trade_headers, trade_rows, caption=ui_kit.tr(lang, "paper.trades_title"), numeric=(3, 4, 5)) if trade_rows else ui_kit.empty(lang, "paper.no_trades")
    body = (f'<a class="back-link" href="/paper">← {html.escape(ui_kit.tr(lang, "paper.title"))}</a>{banner}'
            f'<div class="grid-2">{ui_kit.card(ui_kit.tr(lang, "paper.risk"), risk_html)}'
            f'{ui_kit.card(ui_kit.tr(lang, "paper.tca"), tca_html)}</div>'
            f'{ui_kit.card(ui_kit.tr(lang, "paper.attribution"), attr_html)}'
            f'{ui_kit.card(ui_kit.tr(lang, "paper.positions_title"), pos_table)}'
            f'{ui_kit.card(ui_kit.tr(lang, "paper.trades_title"), trade_table)}'
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "paper.tca_note"))}</p>')
    return ui_kit.page(
        lang, name, body, current="paper", next_path=next_path,
        subtitle=ui_kit.tr(lang, "paper.subtitle"),
        meta=_meta(lang, account.get("as_of"), catalog.get("generated_at"),
                   [f"paper={ui_kit.term(lang, status)}"])).encode("utf-8")


def _view_notebooks(lang: str, next_path: str) -> bytes:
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
    return ui_kit.page(
        lang, ui_kit.tr(lang, "notebooks.title"), body, current="notebooks",
        next_path=next_path, subtitle=ui_kit.tr(lang, "notebooks.subtitle")).encode("utf-8")


def _view_forecast(panel: Path, lang: str, horizon: int,
                   next_path: str) -> bytes:
    got = public_api.load_forecast(panel, horizon)
    tab_parts = []
    for h in (1, 5, 20):
        aria = ' aria-current="page"' if h == horizon else ""
        tab_parts.append(f'<a href="/forecast?h={h}"{aria}>h{h}</a>')
    tabs = "".join(tab_parts)
    if not got.get("ok"):
        body = (f'<nav class="tabs" aria-label="horizon">{tabs}</nav>'
                + str(ui_kit.empty(lang, "common.no_data")))
        return ui_kit.page(
            lang, ui_kit.tr(lang, "forecast.title"), body,
            current="forecast", next_path=next_path,
            subtitle=ui_kit.tr(lang, "forecast.subtitle")).encode("utf-8")
    data = got["catalog"]
    score = public_api.load_scorecard(panel)
    entry = {}
    if score.get("ok"):
        entry = (score.get("horizons") or {}).get(str(horizon)) or {}
    status = str(entry.get("status") or "unknown")
    bss = entry.get("bss_min_of_dates")
    pooled = entry.get("pooled") or {}
    matured = bss is not None
    if matured:
        metrics = str(ui_kit.metric_grid(lang, [
            (ui_kit.tr(lang, "th.horizon"), f"h{horizon}"),
            (ui_kit.metric(lang, "BSS"), ui_presenters.fmt_num(bss, 4)),
            (ui_kit.tr(lang, "th.coverage"),
             ui_presenters.fmt_pct(entry.get("coverage_pooled"))),
            (ui_kit.tr(lang, "th.samples"), pooled.get("n")),
        ], cols=4))
        note = ""
    else:
        rows = entry.get("rows") or [{}]
        reason = rows[0].get("reason") if rows else None
        metrics = str(ui_kit.metric_grid(lang, [
            (ui_kit.tr(lang, "th.horizon"), f"h{horizon}"),
            (ui_kit.metric(lang, "BSS"), "—"),
            (ui_kit.tr(lang, "th.coverage"), "—"),
            (ui_kit.tr(lang, "th.samples"), "—"),
        ], cols=4))
        note = ui_kit.callout(
            lang, "warn", ui_kit.tr(lang, "forecast.pending"),
            f"{ui_kit.tr(lang, 'forecast.reason')}: "
            f"{ui_kit.term(lang, reason) or ui_kit.status_label(lang, status)}")
    names = _panel(panel, "stock_names").get("names") or {}
    top_rows = data.get("top") or data.get("rows") or []
    sat, total = ui_presenters.forecast_saturation(top_rows[:20])
    sat_note = ""
    if total and sat / total >= 0.5:
        sat_note = ui_kit.callout(
            lang, "warn", ui_kit.tr(lang, "forecast.saturated"),
            f"{sat}/{total}")
    headers = [ui_kit.tr(lang, "th.rank"), ui_kit.tr(lang, "th.symbol"),
               ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.direction"),
               ui_kit.tr(lang, "th.p_up"), ui_kit.tr(lang, "th.q50")]
    rows = ui_presenters.forecast_rows(data, limit=20, names=names, lang=lang)
    table = (ui_kit.table(lang, headers, rows, numeric=(0, 4, 5))
             if rows else ui_kit.empty(lang, "common.no_data"))
    method_link = ('<a href="/method">'
                   + html.escape(ui_kit.tr(lang, "method.title")) + "</a>")
    method_detail = str(ui_kit.details(
        ui_kit.tr(lang, "forecast.method_block"),
        "<p>" + html.escape(ui_kit.tr(lang, "forecast.realtime_note"))
        + " · " + method_link + "</p>"))
    body = (f'<nav class="tabs" aria-label="horizon">{tabs}</nav>'
            f"{metrics}{note}{sat_note}"
            f"{ui_kit.card(ui_kit.tr(lang, 'forecast.rows'), table)}"
            f'<p class="source-note">'
            f'{html.escape(ui_kit.tr(lang, "common.as_of"))} '
            f'{html.escape(str(data.get("as_of") or "—"))} · h{horizon} · '
            f'{html.escape(ui_kit.tr(lang, "common.status"))} '
            f'{html.escape(ui_kit.status_label(lang, status))}</p>'
            f'{method_detail}'
            f'<p class="source-note">'
            f'{html.escape(ui_kit.tr(lang, "forecast.realtime_note"))}</p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "forecast.title"), body, current="forecast",
        next_path=next_path, subtitle=ui_kit.tr(lang, "forecast.subtitle"),
        meta=_meta(lang, data.get("as_of"), data.get("generated_at"),
                   [f"h{horizon}"])).encode("utf-8")


def _selection_dates(panel: Path) -> list[str]:
    roots = (Path(panel).parent.parent / "selection",
             Path(panel).parent / "selection")
    names = []
    for root in roots:
        try:
            names += [p.stem for p in root.glob("*.json")
                      if p.stem != "latest"]
        except OSError:
            continue
    return sorted({n for n in names if _DATE_RE.match(n)}, reverse=True)


def _view_selection(panel: Path, lang: str, mode: str, date: str,
                    next_path: str) -> bytes:
    if mode not in ("premarket", "intraday", "close"):
        mode = "premarket"
    windows = _panel(panel, "selection_windows").get("windows") or {}
    if mode == "close":
        got = (public_api.load_selection(panel, date) if date
               else public_api.load_selection(panel))
        data = got.get("catalog") or {}
        rows = data.get("rows") or []
        as_of = data.get("as_of")
        quote = None
        partial = False
        coverage = data.get("coverage")
        survivor = data.get("survivorship_bias")
        generated = data.get("generated_at")
        reason = None
        ok = got.get("ok")
        if data.get("mode") not in (None, "close") or data.get("partial_day"):
            ok = False
            reason = "not_close"
    else:
        payload = windows.get(mode) or {}
        rows = payload.get("rows") or []
        meta = payload.get("meta") or {}
        as_of = payload.get("as_of_data")
        quote = payload.get("as_of_quote")
        partial = bool(payload.get("partial_day"))
        coverage = meta.get("coverage")
        survivor = meta.get("survivorship_bias")
        generated = payload.get("generated_at")
        reason = payload.get("reason")
        ok = bool(payload.get("ok")) and bool(rows)

    names = _panel(panel, "stock_names").get("names") or {}
    mode_labels = {
        "premarket": ui_kit.tr(lang, "selection.mode_premarket"),
        "intraday": ui_kit.tr(lang, "selection.mode_intraday"),
        "close": ui_kit.tr(lang, "selection.mode_close"),
    }
    tabs = []
    for key in ("premarket", "intraday", "close"):
        aria = ' aria-current="page"' if key == mode else ""
        tabs.append(f'<a href="/selection?mode={key}"{aria}>'
                    f'{html.escape(mode_labels[key])}</a>')
    if mode == "close":
        latest_aria = "" if date else ' aria-current="page"'
        tabs.append(f'<a href="/selection?mode=close"{latest_aria}>'
                    + html.escape(ui_kit.tr(lang, "selection.latest"))
                    + "</a>")
        for item in _selection_dates(panel)[:8]:
            aria = ' aria-current="page"' if item == date else ""
            tabs.append(
                f'<a href="/selection?mode=close&date={item}"{aria}>{item}</a>')
    tab_html = ('<nav class="tabs" aria-label="mode">' + "".join(tabs)
                + "</nav>")
    heading = mode_labels[mode]
    if not ok or not rows:
        note = ui_kit.tr(lang, "selection.mode_empty")
        if reason:
            note += f"（{reason}）"
        body = (tab_html + f'<p class="empty">{html.escape(note)}</p>'
                + f'<p class="source-note">'
                f'{html.escape(ui_kit.tr(lang, "common.as_of"))} '
                f'{html.escape(str(as_of or "—"))}</p>')
        return ui_kit.page(
            lang, ui_kit.tr(lang, "selection.title"), body,
            current="selection", next_path=next_path,
            subtitle=ui_kit.tr(lang, "selection.subtitle")).encode("utf-8")
    price_label = (ui_kit.tr(lang, "selection.last_price")
                   if mode == "intraday" else ui_kit.tr(lang, "th.close"))
    headers = [ui_kit.tr(lang, "th.rank"), ui_kit.tr(lang, "th.symbol"),
               ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.score"),
               price_label, ui_kit.tr(lang, "th.industry")]
    table_rows = ui_presenters.selection_rows(
        {"rows": rows}, limit=20, names=names)
    table = ui_kit.table(lang, headers, table_rows, numeric=(0, 3, 4))
    extra = [heading]
    if quote:
        extra.append(f"{ui_kit.tr(lang, 'selection.quote_time')} {quote}")
    if partial:
        extra.append(ui_kit.tr(lang, "selection.partial"))
    if coverage is not None:
        extra.append(f"{ui_kit.term(lang, 'coverage')}="
                     f"{ui_presenters.fmt_pct(coverage, 1)}")
    if survivor is not None:
        extra.append(f"{ui_kit.term(lang, 'survivorship_bias')}="
                     f"{ui_kit.term(lang, bool(survivor))}")
    meta = _meta(lang, as_of, generated, extra)
    note = (ui_kit.tr(lang, "selection.intraday_note")
            if mode == "intraday" else
            ui_kit.tr(lang, "selection.subtitle"))
    explains = []
    for row in rows[:3]:
        terms = row.get("terms") or []
        if not terms:
            continue
        detail_rows = [[
            t.get("factor"),
            ui_presenters.fmt_num(t.get("value"), 4),
            ui_presenters.fmt_num(t.get("z"), 3),
            ui_presenters.fmt_num(t.get("contribution"), 4),
        ] for t in terms]
        detail_table = ui_kit.table(
            lang, [ui_kit.tr(lang, "th.name"), ui_kit.tr(lang, "th.value"),
                   "z", ui_kit.tr(lang, "th.score")],
            detail_rows, numeric=(1, 2, 3))
        symbol = str(row.get("symbol") or "")
        name = str(row.get("name") or "")
        explains.append(str(ui_kit.details(
            f"{symbol} {name}".strip(), detail_table)))
    explain_card = str(ui_kit.card(
        ui_kit.tr(lang, "selection.explain"),
        "".join(explains) if explains
        else str(ui_kit.empty(lang, "selection.no_explain"))))
    body = (tab_html
            + str(ui_kit.card(ui_kit.tr(lang, "selection.rows"), table))
            + explain_card
            + f'<p class="source-note">{html.escape(note)}</p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "selection.title"), body, current="selection",
        next_path=next_path, subtitle=ui_kit.tr(lang, "selection.subtitle"),
        meta=meta).encode("utf-8")


def _pct_field(value: object, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}%"
    except (TypeError, ValueError):
        return "—"


def _backtest_runs(panel: Path) -> list[dict]:
    data = _panel(panel, "backtests")
    runs = data.get("runs") if isinstance(data, dict) else []
    return [r for r in runs or [] if isinstance(r, dict) and r.get("id")]


def _age(lang: str, stamp: object) -> str:
    text = str(stamp or "").strip()
    if not text:
        return "—"
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return "—"
    now = datetime.now(moment.tzinfo) if moment.tzinfo else _market_now()
    delta = int((now - moment).total_seconds())
    if delta < -60:
        return "—"  # future stamp: do not mask clock skew as "0 min"
    seconds = max(0, delta)
    if lang == "zh":
        if seconds < 3600:
            return f"{seconds // 60} 分钟"
        if seconds < 86400:
            return f"{seconds // 3600} 小时"
        return f"{seconds // 86400} 天"
    if seconds < 3600:
        return f"{seconds // 60} min"
    if seconds < 86400:
        return f"{seconds // 3600} h"
    return f"{seconds // 86400} d"


def _view_agents(panel: Path, lang: str, next_path: str) -> bytes:
    data = _panel(panel, "agents")
    teams = data.get("teams") or []
    sync = data.get("sync") or []
    trail = data.get("trail") or {}
    decisions = data.get("decisions") or []
    artifacts = data.get("artifacts") or {}
    lessons = data.get("lessons") or {}
    orders = data.get("orders") or {}
    latest = sync[0] if sync else {}
    kpis = "".join(str(x) for x in (
        ui_kit.kpi(lang, ui_kit.tr(lang, "common.account"),
                   len(data.get("accounts") or [])),
        ui_kit.kpi(lang, ui_kit.tr(lang, "agents.roles"), len(teams)),
        ui_kit.kpi(lang, ui_kit.tr(lang, "agents.sync"),
                   (f"{latest.get('done')}/{latest.get('total')}"
                    if latest.get("total") else "—")),
        ui_kit.kpi(lang, ui_kit.tr(lang, "agents.decisions"), len(decisions)),
        ui_kit.kpi(lang, ui_kit.tr(lang, "agents.lessons"),
                   lessons.get("count")),
    ))
    sep = ", " if lang == "en" else "、"
    team_rows = [[ui_kit.agent_cell(lang, "wave", t.get("wave")),
                  ui_kit.agent_cell(lang, "role", t.get("role")),
                  ui_kit.bool_badge(lang, t.get("llm")),
                  ui_kit.agent_join(lang, "authority",
                                    t.get("authority") or [], sep),
                  ui_kit.bool_badge(lang, t.get("critical"))]
                 for t in teams]
    team_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "agents.wave"),
               ui_kit.tr(lang, "agents.agent"),
               ui_kit.tr(lang, "agents.llm"),
               ui_kit.tr(lang, "agents.authority"),
               ui_kit.tr(lang, "agents.critical")],
        team_rows) if team_rows else ui_kit.empty(lang)
    sync_rows = [[s.get("trade_date"),
                  ui_kit.agent_cell(lang, "sync", s.get("sync")),
                  f"{s.get('done')}/{s.get('total')}", s.get("last")]
                 for s in sync]
    sync_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "agents.date"), ui_kit.tr(lang, "agents.sync"),
               ui_kit.tr(lang, "common.count"),
               ui_kit.tr(lang, "status.last_run")],
        sync_rows) if sync_rows else ui_kit.empty(lang)
    step_rows = [[s.get("step"),
                  ui_kit.agent_cell(lang, "role", s.get("agent")),
                  ui_kit.agent_cell(lang, "artifact", s.get("type")),
                  ui_kit.agent_summary(lang, s.get("summary_parts"),
                                       s.get("summary")),
                  ui_kit.badge(lang, s.get("status"), show_raw=False)]
                 for s in trail.get("steps") or []]
    trail_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "agents.step"),
               ui_kit.tr(lang, "agents.agent"),
               ui_kit.tr(lang, "agents.type"),
               ui_kit.tr(lang, "common.detail"),
               ui_kit.tr(lang, "common.status")],
        step_rows) if step_rows else ui_kit.empty(lang)
    chain = " → ".join(
        f"{ui_kit.agent_name(lang, 'role', s.get('agent'))}"
        f"({ui_kit.status_label(lang, s.get('status'))})"
        for s in trail.get("steps") or [])
    trail_note = ""
    if chain:
        trail_note = (f'<p class="source-note">'
                      f'{html.escape(trail.get("trade_date") or "")} '
                      f'{html.escape(ui_kit.agent_name(lang, "sync", trail.get("sync")))}'
                      f' · {html.escape(chain)}</p>')
    steps = trail.get("steps") or []
    swim = ""
    if steps:
        swim = ('<ol class="workflow-steps" aria-label="' +
                html.escape(ui_kit.tr(lang, "agents.trail")) + '">' +
                "".join(
                    f'<li><strong>{html.escape(ui_kit.agent_name(lang, "role", s.get("agent")))}</strong>'
                    f'<br>{html.escape(ui_kit.agent_name(lang, "artifact", s.get("type")))}'
                    f'<br>{html.escape(ui_kit.agent_summary(lang, s.get("summary_parts"), s.get("summary")))}'
                    f'<br>{html.escape(ui_kit.status_label(lang, s.get("status")))}</li>'
                    for s in steps) + "</ol>")
    decision_rows = [[ui_kit.agent_cell(lang, "account", d.get("account")),
                      d.get("symbol"),
                      ui_kit.agent_cell(lang, "intent", d.get("intent")),
                      d.get("confidence"),
                      ui_kit.agent_cell(lang, "stage", d.get("stage"))]
                     for d in decisions[:10]]
    decision_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "th.account"), ui_kit.tr(lang, "th.symbol"),
               ui_kit.tr(lang, "th.direction"),
               ui_kit.tr(lang, "th.confidence"),
               ui_kit.tr(lang, "common.status")],
        decision_rows, numeric=(3,)) if decision_rows else ui_kit.empty(lang)
    artifact_rows = [[ui_kit.agent_cell(lang, "artifact", k), v]
                     for k, v in
                     sorted((artifacts.get("counts") or {}).items(),
                            key=lambda kv: -kv[1])]
    artifact_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "agents.type"),
               ui_kit.tr(lang, "common.count")],
        artifact_rows, numeric=(1,)) if artifact_rows else ui_kit.empty(lang)
    lesson_rows = [[ui_kit.badge(lang, k, show_raw=False), v]
                   for k, v in
                   sorted((lessons.get("by_status") or {}).items())]
    lesson_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "common.status"),
               ui_kit.tr(lang, "common.count")],
        lesson_rows, numeric=(1,)) if lesson_rows else ui_kit.empty(lang)
    order_rows = [[ui_kit.badge(lang, k, show_raw=False), v]
                  for k, v in
                  sorted((orders.get("status_counts") or {}).items())]
    order_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "common.status"),
               ui_kit.tr(lang, "common.count")],
        order_rows, numeric=(1,)) if order_rows else ui_kit.empty(lang)
    body = (
        f'<p class="source-note">{html.escape(ui_kit.tr(lang, "agents.shadow"))}</p>'
        f'<div class="kpi-grid">{kpis}</div>'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.trail"), swim + trail_note + str(trail_table))}'
        f'<div class="grid-2">'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.sync"), sync_table)}'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.team"), team_table)}'
        f'</div>'
        f'<div class="grid-2">'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.decisions"), decision_table)}'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.artifacts"), artifact_table)}'
        f'</div>'
        f'<div class="grid-2">'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.lessons"), lesson_table)}'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.orders"), order_table)}'
        f'</div>'
        f'<p><a href="/paper/agent_paper">'
        f'{html.escape(ui_kit.agent_name(lang, "account", "agent_paper"))}'
        f' →</a></p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "agents.title"), body, current="agents",
        next_path=next_path, subtitle=ui_kit.tr(lang, "agents.subtitle"),
        meta=_meta(lang, data.get("as_of"), data.get("generated_at"))).encode(
        "utf-8")


def _view_workflow(panel: Path, lang: str, next_path: str) -> bytes:
    data = _panel(panel, "agents")
    trail = data.get("trail") or {}
    steps = trail.get("steps") or []
    rows = [[s.get("step"),
             ui_kit.agent_cell(lang, "role", s.get("agent")),
             ui_kit.agent_cell(lang, "artifact", s.get("type")),
             ui_kit.agent_summary(lang, s.get("summary_parts"),
                                  s.get("summary")),
             ui_kit.badge(lang, s.get("status"), show_raw=False)]
            for s in steps]
    table = (ui_kit.table(
        lang, [ui_kit.tr(lang, "agents.step"),
               ui_kit.tr(lang, "agents.agent"),
               ui_kit.tr(lang, "agents.type"),
               ui_kit.tr(lang, "common.detail"),
               ui_kit.tr(lang, "common.status")], rows)
        if rows else ui_kit.empty(lang))
    if lang == "zh":
        gates = [("T+1", "当日买入不可卖，按可用数量校验"),
                 ("整手", "买入 100 股整数倍；688 最小 200 股"),
                 ("涨跌停", "主板 10%、双创 20%、北交所 30%、ST 5%"),
                 ("ST/停牌/退市", "不可交易或只可卖，按 PIT 状态"),
                 ("交易时段", "09:30–11:30 / 13:00–15:00；集合竞价另判"),
                 ("费用", "佣金、印花税、过户费；滑点在成交层")]
    else:
        gates = [("T+1", "same-day buys cannot be sold"),
                 ("Board lot", "100-share lots; STAR 688 minimum 200"),
                 ("Price limit", "10% main, 20% ChiNext/STAR, 30% BSE, 5% ST"),
                 ("ST/suspension/delist", "not tradable or sell-only"),
                 ("Session", "09:30-11:30 / 13:00-15:00; auction separately"),
                 ("Fees", "commission, stamp tax, transfer fee; slippage at fill")]
    gate_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "th.rule"),
               ui_kit.tr(lang, "common.detail")], gates)
    chain = " → ".join(
        f"{ui_kit.agent_name(lang, 'role', s.get('agent'))}"
        f"({ui_kit.status_label(lang, s.get('status'))})" for s in steps)
    states = ("IDLE", "EXTRACT", "GENERATE", "VALIDATE", "FEEDBACK",
              "REPAIR", "ACCEPT/REJECT")
    fsm_html = ('<ol class="workflow-steps" aria-label="'
                + html.escape(ui_kit.tr(lang, "workflow.fsm")) + '">'
                + "".join(f'<li><strong>{html.escape(s)}</strong></li>'
                          for s in states) + "</ol>")
    body = (
        f'<p class="source-note">{html.escape(chain or "—")}</p>'
        f'{ui_kit.card(ui_kit.tr(lang, "workflow.fsm"), fsm_html)}'
        f'{ui_kit.card(ui_kit.tr(lang, "agents.trail"), table)}'
        f'{ui_kit.card(ui_kit.tr(lang, "workflow.gates"), gate_table)}'
        f'<p><a href="/agents">/agents</a> · '
        f'<a href="/method">/method</a></p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "workflow.title"), body, current="workflow",
        next_path=next_path, subtitle=ui_kit.tr(lang, "workflow.subtitle"),
        meta=_meta(lang, data.get("as_of"), data.get("generated_at"))).encode(
        "utf-8")


def _view_status(panel: Path, lang: str, next_path: str) -> bytes:
    windows = (_panel(panel, "selection_windows").get("windows") or {})
    rows: list[list] = []

    def add(job_key: str, artifact: object, data_as_of: object,
            state: object, note: object = "") -> None:
        rows.append([
            ui_kit.tr(lang, job_key),
            _age(lang, artifact) if artifact else "—",
            str(data_as_of or "—"),
            ui_kit.badge(lang, state or "missing"),
            str(note or ""),
        ])

    for mode, job in (("premarket", "status.job_premarket"),
                      ("intraday", "status.job_intraday")):
        entry = windows.get(mode) or {}
        if not entry:
            add(job, None, None, "missing", "")
            continue
        state = "ok" if entry.get("ok") else (
            "deferred" if entry.get("reason") == "MEMFLOOR_ABORT"
            else entry.get("reason") or "missing")
        add(job, entry.get("generated_at"), entry.get("as_of_data"),
            state, entry.get("as_of_quote") or entry.get("reason") or "")
    close = _panel(panel, "selection")
    close_ok = bool(close.get("rows")) and not close.get("partial_day")
    close_state = "ok" if close_ok else "missing"
    if close_ok and _realtime_session(None) == "closed":
        if close.get("as_of") != _market_now().date().isoformat():
            close_state = "stale"
    add("status.job_close", close.get("generated_at"), close.get("as_of"),
        close_state, "")

    paper = _cat(panel, "paper")
    positions = sum(int((a.get("counts") or {}).get("positions") or 0)
                    for a in (paper.get("accounts") or {}).values())
    add("status.job_paper", paper.get("generated_at"), paper.get("as_of"),
        paper.get("paper_status") or "missing",
        (f"持仓={positions}" if lang == "zh" else f"positions={positions}"))

    digest = _panel(panel, "daily_digest")
    checks = digest.get("checks") or []
    fresh = next((c for c in checks if c.get("name") == "data_freshness"), {})
    add("status.job_digest",
        digest.get("generated_at") or digest.get("as_of") or digest.get("date"),
        (fresh.get("value") or {}).get("stock_daily_max"),
        digest.get("status") or "missing",
        (f"健康={ui_kit.status_label(lang, digest.get('status'))}"
         if lang == "zh" else f"digest={digest.get('status')}"))

    scores = _panel(panel, "forecast_scores")
    scorecard = public_api.load_scorecard(panel)
    if scorecard.get("ok"):
        horizons = scorecard.get("horizons") or {}
        h5 = horizons.get("5") or {}
        forecast_state = str(h5.get("status") or scorecard.get("status")
                             or "missing")
        bss = h5.get("bss_min_of_dates")
        last = scorecard.get("as_of")
    else:
        metrics = scores.get("metrics") or {}
        bss = metrics.get("brier_skill")
        last = scores.get("generated_at") or scores.get("as_of")
        forecast_state = scores.get("status") or "missing"
    try:
        age_days = (_market_now().date() - date.fromisoformat(
            str(last)[:10])).days
        if age_days > 7:
            forecast_state = "stale"
    except (TypeError, ValueError):
        pass
    add("status.job_forecast", last, last, forecast_state,
        f"BSS={ui_presenters.fmt_num(bss, 3)}")

    realtime = _panel(panel, "realtime")
    counts = realtime.get("counts") or {}
    add("status.job_realtime", realtime.get("as_of"), realtime.get("as_of"),
        realtime.get("status") or "missing",
        (f"新告警={counts.get('emitted')} 折叠={counts.get('folded')}"
         if lang == "zh" else
         f"emitted={counts.get('emitted')} folded={counts.get('folded')}"))

    agents = _panel(panel, "agents")
    agent_sync = (agents.get("sync") or [{}])[0]
    add("status.job_agents", agent_sync.get("last"),
        agent_sync.get("trade_date"),
        "ok" if agent_sync and agent_sync.get("done") == agent_sync.get("total")
        else ("warn" if agent_sync else "missing"),
        f"{agent_sync.get('done')}/{agent_sync.get('total')}")

    backtests = _panel(panel, "backtests")
    add("status.job_backtests", backtests.get("generated_at"), None,
        backtests.get("status") or "missing",
        (f"回测={len(backtests.get('runs') or [])}" if lang == "zh"
         else f"runs={len(backtests.get('runs') or [])}"))

    headers = [ui_kit.tr(lang, "status.job"),
               ui_kit.tr(lang, "status.last_run"),
               ui_kit.tr(lang, "status.data_as_of"),
               ui_kit.tr(lang, "status.state"),
               ui_kit.tr(lang, "status.note")]
    table = ui_kit.table(lang, headers, rows)
    intraday = windows.get("intraday") or {}
    intraday_note = intraday.get("reason") or intraday.get("as_of_quote") or "—"
    data_day = (fresh.get("value") or {}).get("stock_daily_max") or "—"
    preday = (windows.get("premarket") or {}).get("as_of_data") or "—"
    summary = (
        f"{ui_kit.tr(lang, 'status.data_as_of')}: {data_day} · "
        f"{ui_kit.tr(lang, 'status.job_premarket')}: {preday} · "
        f"{ui_kit.tr(lang, 'status.job_intraday')}: {intraday_note}")
    sched = _panel(panel, "scheduler").get("events") or []
    sched_card = ""
    if sched:
        sched_rows = [[e.get("time"), e.get("label") or e.get("name")]
                      for e in sched]
        sched_card = str(ui_kit.card(
            ui_kit.tr(lang, "status.schedule"),
            ui_kit.table(lang, [ui_kit.tr(lang, "th.time"),
                                ui_kit.tr(lang, "th.event")], sched_rows)))
    body = (f'<p class="source-note">{html.escape(summary)}</p>'
            f'{ui_kit.card(ui_kit.tr(lang, "status.title"), table)}'
            f'{sched_card}')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "status.title"), body, current="status",
        next_path=next_path,
        subtitle=ui_kit.tr(lang, "status.subtitle"),
        meta=_meta(lang, None, digest.get("generated_at"))).encode("utf-8")


def _view_backtests(panel: Path, lang: str, next_path: str) -> bytes:
    data = _panel(panel, "backtests")
    runs = _backtest_runs(panel)
    if not runs:
        body = str(ui_kit.empty(lang, "backtests.unavailable"))
    else:
        cards = []
        for run in runs:
            metrics = run.get("metrics") or {}
            items = [
                (ui_kit.tr(lang, "backtests.total"),
                 _pct_field(metrics.get("total_return_pct"), 2)),
                (ui_kit.tr(lang, "backtests.annual"),
                 _pct_field(metrics.get("annual_return_pct"), 2)),
                (ui_kit.tr(lang, "backtests.sharpe"),
                 ui_presenters.fmt_num(metrics.get("sharpe_ratio"), 3)),
                (ui_kit.tr(lang, "backtests.maxdd"),
                 _pct_field(metrics.get("max_drawdown_pct"), 2)),
                (ui_kit.tr(lang, "backtests.trade_count"),
                 metrics.get("total_trades")),
                (ui_kit.tr(lang, "backtests.win"),
                 _pct_field(metrics.get("win_rate_pct"), 1)),
            ]
            grid = ui_kit.metric_grid(lang, items, cols=3)
            body_html = (f'<p class="source-note">'
                         f'{html.escape(str(run.get("start")))} \u2192 '
                         f'{html.escape(str(run.get("end")))}</p>'
                         f'{grid}'
                         f'<p><a href="/backtests/'
                         f'{urllib.parse.quote(str(run.get("id")))}">'
                         f'{html.escape(ui_kit.tr(lang, "backtests.open"))}'
                         f'</a></p>')
            title = str(run.get("name") or run.get("id"))
            aliases = run.get("aliases") or []
            if aliases:
                title += "（同：" + "、".join(str(a) for a in aliases) + "）"
            cards.append(ui_kit.card(title, body_html))
        body = "".join(str(c) for c in cards)
    return ui_kit.page(
        lang, ui_kit.tr(lang, "backtests.title"), body, current="backtests",
        next_path=next_path, subtitle=ui_kit.tr(lang, "backtests.subtitle"),
        meta=_meta(lang, None, data.get("generated_at"),
                   [f"runs={len(runs)}"])).encode("utf-8")


def _view_backtest_detail(panel: Path, lang: str, run_id: str,
                          next_path: str) -> bytes | None:
    run = next((r for r in _backtest_runs(panel)
                if str(r.get("id")) == run_id), None)
    if run is None:
        return None
    metrics = run.get("metrics") or {}
    items = [
        (ui_kit.tr(lang, "backtests.total"),
         _pct_field(metrics.get("total_return_pct"), 2)),
        (ui_kit.tr(lang, "backtests.annual"),
         _pct_field(metrics.get("annual_return_pct"), 2)),
        (ui_kit.tr(lang, "backtests.sharpe"),
         ui_presenters.fmt_num(metrics.get("sharpe_ratio"), 3)),
        (ui_kit.tr(lang, "backtests.maxdd"),
         _pct_field(metrics.get("max_drawdown_pct"), 2)),
        (ui_kit.tr(lang, "backtests.vol"),
         _pct_field(metrics.get("annual_volatility_pct"), 2)),
        (ui_kit.tr(lang, "backtests.trade_count"),
         metrics.get("total_trades")),
        (ui_kit.tr(lang, "backtests.win"),
         _pct_field(metrics.get("win_rate_pct"), 1)),
        (ui_kit.tr(lang, "backtests.turnover"),
         ui_presenters.fmt_pct(
             (run.get("trades") or {}).get("turnover_daily"), 2)),
    ]
    chart = ui_kit.line_chart([
        (ui_kit.tr(lang, "backtests.strategy"), run.get("equity") or []),
        (ui_kit.tr(lang, "backtests.benchmark"), run.get("benchmark") or []),
    ])
    monthly = run.get("monthly") or {}
    month_rows = [[month, ui_presenters.fmt_pct(value, 2)]
                  for month, value in sorted(monthly.items())]
    month_table = ui_kit.table(
        lang, [ui_kit.tr(lang, "backtests.month"),
               ui_kit.tr(lang, "backtests.return")],
        month_rows, numeric=(1,)) if month_rows else ui_kit.empty(lang)
    costs = run.get("costs") or {}
    cost_text = " \u00b7 ".join(
        f"{key}={value}" for key, value in sorted(costs.items()))
    caveats = "".join(
        f"<li>{html.escape(str(item))}</li>"
        for item in run.get("caveats") or [])
    method = html.escape(ui_kit.tr(lang, "backtests.methodology"))
    body = (
        f'<a class="back-link" href="/backtests">\u2190 '
        f'{html.escape(ui_kit.tr(lang, "backtests.title"))}</a>'
        f'<p class="source-note">{html.escape(str(run.get("start")))} \u2192 '
        f'{html.escape(str(run.get("end")))} \u00b7 top_k='
        f'{html.escape(str(run.get("top_k")))} \u00b7 rebalance='
        f'{html.escape(str(run.get("rebalance_days")))}</p>'
        f'{ui_kit.metric_grid(lang, items, cols=4)}'
        f'{ui_kit.card(ui_kit.tr(lang, "backtests.equity"), chart)}'
        f'<div class="grid-2">'
        f'{ui_kit.card(ui_kit.tr(lang, "backtests.monthly"), month_table)}'
        f'{ui_kit.card(ui_kit.tr(lang, "backtests.costs"), "<p>" + html.escape(cost_text) + "</p>")}'
        f'</div>'
        f'{ui_kit.card(ui_kit.tr(lang, "backtests.method"), "<p>" + method + "</p>")}'
        f'{ui_kit.card(ui_kit.tr(lang, "backtests.caveats"), "<ul>" + caveats + "</ul>")}'
    )
    return ui_kit.page(
        lang, str(run.get("name") or run_id), body, current="backtests",
        next_path=next_path, subtitle=ui_kit.tr(lang, "backtests.subtitle"),
        meta=_meta(lang, None,
                   _panel(panel, "backtests").get("generated_at"))).encode(
            "utf-8")


def _view_builder(panel: Path, lang: str, next_path: str) -> bytes:
    catalog = _cat(panel, "factors")
    factors = sorted(
        ({"name": f.get("name"), "state": f.get("state"),
          "direction": f.get("direction")}
         for f in catalog.get("factors") or [] if f.get("name")),
        key=lambda item: str(item["name"]))
    return ui_kit.builder_page(lang, factors, next_path=next_path).encode(
        "utf-8")


def _view_experiments(panel: Path, lang: str, verdict: str, family: str,
                      next_path: str) -> bytes:
    catalog = _cat(panel, "experiments")
    rows_all = catalog.get("experiments") or []
    rows = public_api.filter_experiments(rows_all, verdict=verdict,
                                         family=family)
    verdicts = sorted({str(r.get("verdict") or "") for r in rows_all} - {""})
    options = f'<option value="">{html.escape(ui_kit.tr(lang, "common.all"))}</option>'
    for value in verdicts:
        picked = " selected" if value == verdict else ""
        label = ui_kit.status_label(lang, value)
        options += (f'<option value="{html.escape(value)}"{picked}>'
                    f'{html.escape(label)}</option>')
    form = (
        '<form class="filters" method="get" action="/experiments">'
        f"<label>{html.escape(ui_kit.tr(lang, 'th.verdict'))}"
        f'<select name="verdict">{options}</select></label>'
        f"<label>{html.escape(ui_kit.tr(lang, 'th.family'))}"
        f'<input name="family" value="{html.escape(family)}"></label>'
        f"<button type='submit'>{html.escape(ui_kit.tr(lang, 'common.filter'))}</button>"
        f'<a class="back-link" href="/experiments">'
        f"{html.escape(ui_kit.tr(lang, 'common.reset'))}</a></form>")
    headers, table_rows = ui_presenters.experiments_rows({"experiments": rows},
                                                         lang)
    table = (ui_kit.table(lang, headers, table_rows,
                          caption=f"{len(rows)} {ui_kit.tr(lang, 'common.rows')}",
                          numeric=(4, 5, 6))
             if table_rows else ui_kit.empty(lang, "experiments.empty"))
    body = (form + str(ui_kit.card(ui_kit.tr(lang, "experiments.title"), table)))
    return ui_kit.page(
        lang, ui_kit.tr(lang, "experiments.title"), body, current="experiments",
        next_path=next_path, subtitle=ui_kit.tr(lang, "experiments.subtitle"),
        meta=_meta(lang, catalog.get("as_of"), catalog.get("generated_at"),
                   [f"{len(rows)}/{len(rows_all)}"])).encode("utf-8")


def _market_now() -> datetime:
    """A-share wall clock (UTC+8), independent of the container's TZ.

    ModelScope's Docker image has no TZ and runs UTC; using local time there
    turns 20:44 CST into 12:44 and mislabels the session as lunch.
    """
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)


def _realtime_session(minutes: int | None,
                      now: datetime | None = None) -> str:
    now = now or _market_now()
    if now.weekday() >= 5:
        return "not_trading"
    try:
        from src.utils.calendar import TradingCalendar
        cal = TradingCalendar()
        if not cal.is_fallback and not cal.is_trading_day(now.date()):
            return "not_trading"
    except Exception:
        pass
    clock = now.time()
    morning = dtime(9, 30) <= clock <= dtime(11, 30)
    afternoon = dtime(13, 0) <= clock <= dtime(15, 0)
    if morning or afternoon:
        return "trading" if minutes is not None and minutes <= 10 else "stalled"
    if dtime(11, 30) < clock < dtime(13, 0):
        return "paused"
    if clock > dtime(15, 0):
        return "closed"
    return "not_trading"


def _view_realtime_page(panel: Path, lang: str, next_path: str) -> bytes:
    got = public_api.load_panel(panel, "realtime")
    data = got.get("catalog") or {}
    status = str(data.get("status") or "unknown") if got.get("ok") else "missing"
    counts = "".join(str(x) for x in ui_presenters.realtime_counts(data, lang))
    as_of = data.get("as_of")
    minutes = None
    if as_of:
        try:
            stamp = datetime.fromisoformat(str(as_of)[:19])
            delta = (_market_now() - stamp).total_seconds()
            minutes = int(delta // 60) if delta >= -60 else None
        except ValueError:
            minutes = None
    age = ("—" if minutes is None else
           (f"{minutes} 分钟" if lang == "zh" else f"{minutes} min"))
    session = _realtime_session(minutes)
    session_label = ui_kit.tr(lang, f"realtime.{session}")

    breadth = data.get("breadth") if isinstance(data.get("breadth"), dict) else None
    breadth_kpis = ""
    movers = ""
    if breadth:
        up = int(breadth.get("up") or 0)
        down = int(breadth.get("down") or 0)
        ratio = (f"{up / down:.2f}" if down else "—")
        breadth_kpis = "".join(str(x) for x in (
            ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.up"), up),
            ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.down"), down),
            ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.ratio"), ratio),
            ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.median"),
                        ui_presenters.fmt_pct(breadth.get("median_change"), 2)),
            ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.limit_up"),
                       breadth.get("limit_up")),
            ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.limit_down"),
                       breadth.get("limit_down")),
        ))
        headers = [ui_kit.tr(lang, "th.symbol"),
                   ui_kit.tr(lang, "common.name"),
                   ui_kit.tr(lang, "th.change_pct")]
        gain = [[g.get("symbol"), g.get("name"),
                 ui_presenters.fmt_pct(g.get("change"), 2)]
                for g in breadth.get("top_gainers") or []]
        lose = [[g.get("symbol"), g.get("name"),
                 ui_presenters.fmt_pct(g.get("change"), 2)]
                for g in breadth.get("top_losers") or []]
        tables = []
        if gain:
            tables.append(str(ui_kit.card(
                ui_kit.tr(lang, "realtime.gainers"),
                ui_kit.table(lang, headers, gain, numeric=(2,)))))
        if lose:
            tables.append(str(ui_kit.card(
                ui_kit.tr(lang, "realtime.losers"),
                ui_kit.table(lang, headers, lose, numeric=(2,)))))
        movers = ('<div class="grid-2">' + "".join(tables) + "</div>"
                  if tables else "")

    rows = ui_presenters.realtime_rows(data, lang)
    headers = [ui_kit.tr(lang, "th.time"), ui_kit.tr(lang, "th.symbol"),
               ui_kit.tr(lang, "common.name"), ui_kit.tr(lang, "th.rule"),
               ui_kit.tr(lang, "th.direction"), ui_kit.tr(lang, "th.price"),
               ui_kit.tr(lang, "th.change_pct"),
               ui_kit.tr(lang, "th.confidence"), ui_kit.tr(lang, "th.reason")]
    table = (ui_kit.table(lang, headers, rows, numeric=(5, 7))
             if rows else ui_kit.empty(lang, "realtime.no_alerts"))
    note = ""
    if status == "missing":
        note = ui_kit.callout(lang, "warn", ui_kit.tr(lang, "realtime.status"),
                              ui_kit.tr(lang, "realtime.unavailable"))
    elif session == "stalled":
        note = ui_kit.callout(lang, "warn", ui_kit.tr(lang, "realtime.stalled"),
                              ui_kit.tr(lang, "realtime.no_alerts"))
    elif status in ("no_minute_data", "unknown"):
        note = ui_kit.callout(lang, "warn", ui_kit.tr(lang, "realtime.status"),
                              ui_kit.tr(lang, "realtime.no_alerts"))
    breadth_block = ""
    if breadth:
        breadth_block = (f'<div class="kpi-grid">{breadth_kpis}</div>'
                         + f'{ui_kit.card(ui_kit.tr(lang, "realtime.breadth"), movers)}'
                         if movers else
                         f'<div class="kpi-grid">{breadth_kpis}</div>')
    else:
        breadth_block = str(ui_kit.callout(
            lang, "warn", ui_kit.tr(lang, "realtime.breadth"),
            ui_kit.tr(lang, "realtime.no_breadth")))
    auto = ('<p id="realtime-auto" data-seconds="60" hidden></p>'
            if session == "trading" else "")
    refresh_note = (
        ui_kit.tr(lang, "realtime.auto") if session == "trading" else
        ui_kit.tr(lang, "realtime.snapshot", state=session_label,
                  as_of=as_of or "—"))
    body = (f'<div class="kpi-grid">{counts}'
            f'{ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.age"), age)}'
            f'{ui_kit.kpi(lang, ui_kit.tr(lang, "realtime.status"), session_label)}'
            '</div>'
            f'{note}{breadth_block}{auto}'
            f'{ui_kit.card(ui_kit.tr(lang, "realtime.recent"), table)}'
            f'<p class="source-note">{html.escape(ui_kit.tr(lang, "common.as_of"))} '
            f'{html.escape(str(as_of or "—"))} · '
            f'{html.escape(ui_kit.tr(lang, "common.status"))} '
            f'{html.escape(ui_kit.status_label(lang, status))} · '
            f'{html.escape(refresh_note)}</p>')
    return ui_kit.page(
        lang, ui_kit.tr(lang, "realtime.title"), body, current="realtime",
        next_path=next_path, subtitle=ui_kit.tr(lang, "realtime.subtitle"),
        meta=_meta(lang, as_of, data.get("generated_at")),
        scripts=("/static/realtime.js",)).encode("utf-8")


def _view_about(lang: str, next_path: str) -> bytes:
    body = (
        str(ui_kit.card(ui_kit.tr(lang, "about.scope"),
                        f'<p>{html.escape(ui_kit.tr(lang, "about.scope_body"))}</p>')) +
        str(ui_kit.card(ui_kit.tr(lang, "about.sources"),
                        f'<p>{html.escape(ui_kit.tr(lang, "about.sources_body"))}</p>')) +
        str(ui_kit.callout(lang, "warn", ui_kit.tr(lang, "about.disclaimer"),
                           ui_kit.tr(lang, "about.disclaimer_body"))) +
        f'<p><a href="/method">{html.escape(ui_kit.tr(lang, "method.title"))} →</a></p>' +
        str(ui_kit.card(ui_kit.tr(lang, "about.static_title"),
                        f'<p>{html.escape(ui_kit.tr(lang, "about.static"))}</p>'))
    )
    return ui_kit.page(
        lang, ui_kit.tr(lang, "about.title"), body, current="about",
        next_path=next_path, subtitle=ui_kit.tr(lang, "about.subtitle")).encode("utf-8")


def _view_chat(lang: str, next_path: str) -> bytes:
    return ui_kit.chat_page(lang, next_path=next_path).encode("utf-8")


def _view_login(lang: str, error: str | None = None) -> bytes:
    return ui_kit.login_page(lang, next_path="/login", error=error).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "FinAgentBeta/1"

    def _send(self, code: int, body: bytes, ctype="text/html; charset=utf-8",
              extra: dict | None = None):
        headers = {
            "Content-Type": ctype,
            "Content-Length": str(len(body)),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy":
                "default-src 'self'; connect-src 'self' "
                + str(getattr(self.server, "llm_connect_src",
                              "https://api.deepseek.com https://api.openai.com"))
                + "; frame-ancestors "
                + str(getattr(self.server, "frame_ancestors", "'none'")),
        }
        if getattr(self.server, "cookie_secure", False):
            headers["Strict-Transport-Security"] = "max-age=31536000"
        headers.update(extra or {})
        self.send_response(code)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _ip(self) -> str:
        if getattr(self.server, "trust_proxy", False):
            forwarded = self.headers.get("X-Forwarded-For") or ""
            if forwarded:
                candidate = forwarded.split(",", 1)[0].strip()
                try:
                    return str(ipaddress.ip_address(candidate))
                except ValueError:
                    pass
        return str(self.client_address[0])

    def _cookie_identity(self) -> str | None:
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return None
        morsel = cookie.get(COOKIE)
        if not morsel or not verify_cookie(self.server.secret, morsel.value):
            return None
        digest = hmac.new(self.server.secret, morsel.value.encode(),
                          hashlib.sha256).hexdigest()[:16]
        return "cookie:" + digest

    def _cookie_ok(self) -> bool:
        raw = self.headers.get("Cookie")
        if not raw:
            return False
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return False
        morsel = cookie.get(COOKIE)
        return bool(morsel and verify_cookie(self.server.secret, morsel.value))

    def _json_send(self, code: int, payload: dict,
                   extra: dict | None = None):
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                          default=str).encode("utf-8")
        return self._send(code, body, "application/json", extra)

    def _api_auth(self) -> tuple[bool, str | None, str | None]:
        custom = (self.headers.get("X-FinAgent-Key") or "").strip()
        if custom:
            entry, reason = verify_api_key(
                getattr(self.server, "api_keys", {}), custom)
            if entry is None:
                return False, None, reason
            return True, "key:" + str(entry.get("id")), None
        raw = self.headers.get("Authorization") or ""
        if raw.lower().startswith("bearer "):
            token = raw[7:].strip()
            # ModelScope injects its own Bearer token into studio subrequests;
            # only a real FinAgent key (fak_) may override the cookie.
            if token.startswith("fak_"):
                entry, reason = verify_api_key(
                    getattr(self.server, "api_keys", {}), token)
                if entry is None:
                    return False, None, reason
                return True, "key:" + str(entry.get("id")), None
        identity = self._cookie_identity()
        if identity:
            if self.command == "POST":
                origin = self.headers.get("Origin") or ""
                host = self.headers.get("Host") or ""
                if origin and urllib.parse.urlsplit(origin).netloc != host:
                    return False, None, "csrf_required"
            return True, identity, None
        return False, None, "missing"

    def _llm_take(self) -> bool:
        cap = int(getattr(self.server, "llm_daily_cap", 200))
        day = _market_now().date().isoformat()
        if getattr(self.server, "llm_day", None) != day:
            self.server.llm_day = day
            self.server.llm_calls = 0
        used = int(getattr(self.server, "llm_calls", 0))
        if used >= cap:
            return False
        self.server.llm_calls = used + 1
        return True

    def _q(self, query: str, name: str, default: str = "") -> str:
        return (urllib.parse.parse_qs(query).get(name) or [default])[0]

    def _api_error(self, code: int, error: str,
                   extra: dict | None = None):
        return self._json_send(code, {"ok": False, "error": error}, extra)

    def _ask(self):
        ok, auth_id, reason = self._api_auth()
        if not ok:
            code = 403 if reason in ("scope", "csrf_required") else 401
            return self._api_error(code, f"unauthorized_{reason or 'missing'}",
                                   {"WWW-Authenticate": 'Bearer realm="finagent"'})
        if not getattr(self.server, "api_rate", Rate(*API_LIMIT)).allow(self._ip()):
            return self._api_error(429, "rate_limited")
        if auth_id and not getattr(
                self.server, "key_rate", Rate(*KEY_LIMIT)).allow(auth_id):
            return self._api_error(429, "rate_limited")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._api_error(400, "bad_length")
        if length <= 0 or length > 4096:
            return self._api_error(400, "bad_length")
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._api_error(400, "invalid_json")
        q = str(payload.get("q") or "")
        lang = str(payload.get("lang") or self._lang())
        if lang not in ui_kit.LANGS:
            return self._api_error(400, "bad_language")
        panel = self.server.panel
        forecasts = {}
        for h in (1, 5, 20):
            got = public_api.load_forecast(panel, h)
            if got.get("ok") and got.get("catalog"):
                forecasts[h] = got["catalog"]
        score = public_api.load_scorecard(panel)
        result = catalog_qa.answer(
            q, lang,
            factors=_cat(panel, "factors"),
            strategies=_cat(panel, "strategies"),
            paper=_cat(panel, "paper"),
            selection=public_api.load_selection(panel).get("catalog") or {},
            forecast=forecasts.get(5) or {},
            scores=_panel(panel, "forecast_scores"),
            experiments=_cat(panel, "experiments"),
            realtime=_panel(panel, "realtime"),
            forecasts=forecasts,
            scorecard={"horizons": score.get("horizons") or {}}
            if score.get("ok") else None,
            backtests=_panel(panel, "backtests"),
            agents=_panel(panel, "agents"))
        if not result.get("ok"):
            return self._api_error(400, str(result.get("error") or "bad_question"))
        result["route"] = catalog_qa.route_question(
            q, _cat(panel, "factors"))
        return self._json_send(200, result)

    def _builder_draft(self):
        ok, auth_id, reason = self._api_auth()
        if not ok:
            code = 403 if reason in ("scope", "csrf_required") else 401
            return self._api_error(
                code, f"unauthorized_{reason or 'missing'}",
                {"WWW-Authenticate": 'Bearer realm="finagent"'})
        if not getattr(self.server, "api_rate", Rate(*API_LIMIT)).allow(self._ip()):
            return self._api_error(429, "rate_limited")
        if auth_id and not getattr(
                self.server, "key_rate", Rate(*KEY_LIMIT)).allow(auth_id):
            return self._api_error(429, "rate_limited")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._api_error(400, "bad_length")
        if length <= 0 or length > 4096:
            return self._api_error(400, "bad_length")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._api_error(400, "invalid_json")
        if not isinstance(payload, dict):
            return self._api_error(400, "invalid_json")
        lang = str(payload.get("lang") or self._lang())
        if lang not in ui_kit.LANGS:
            return self._api_error(400, "bad_language")
        raw_terms = payload.get("terms")
        if not isinstance(raw_terms, list) or not raw_terms:
            return self._api_error(400, "terms_required")
        if len(raw_terms) > spec_draft.MAX_TERMS:
            return self._api_error(400, "terms_count")
        catalog = _cat(self.server.panel, "factors")
        meta = {str(f.get("name")): f for f in catalog.get("factors") or []
                if f.get("name")}
        terms, errors, warnings = [], [], []
        for item in raw_terms:
            if not isinstance(item, dict):
                errors.append("term_not_object")
                continue
            name = str(item.get("name") or item.get("factor") or "").strip()[:64]
            entry = meta.get(name)
            if entry is None:
                errors.append(f"unknown_factor:{name}")
                continue
            weight = item.get("weight")
            if weight is None:
                weight = spec_draft.default_weight(entry.get("direction"))
            else:
                try:
                    weight = float(weight)
                except (TypeError, ValueError):
                    errors.append(f"weight_range:{name}")
                    continue
            if str(entry.get("state")) == "dead":
                warnings.append(f"dead_factor:{name}")
            terms.append({"name": name, "weight": weight})
        if errors:
            return self._api_error(400, "invalid_terms", {"errors": errors})

        def as_int(value, default):
            try:
                return int(value)
            except (TypeError, ValueError):
                return value if value is not None else default

        spec = spec_draft.build_draft(
            terms,
            universe=str(payload.get("universe") or "main")[:32],
            start=str(payload.get("start") or "2023-03-01")[:10],
            end=str(payload.get("end") or "2024-06-28")[:10],
            benchmark=str(payload.get("benchmark") or "000300")[:32],
            top_k=as_int(payload.get("top_k"), 20),
            rebalance_days=as_int(payload.get("rebalance_days"), 5),
            weighting=str(payload.get("weighting") or "score")[:32])
        problems = spec_draft.check_draft(spec, allowed_factors=meta.keys())
        if problems:
            return self._api_error(400, "draft_out_of_range",
                                   {"errors": problems})
        return self._json_send(200, {
            "ok": True, "spec": spec, "warnings": warnings,
            "caveat": ui_kit.tr(lang, "builder.caveat")})

    def _builder_llm(self):
        ok, auth_id, reason = self._api_auth()
        if not ok:
            code = 403 if reason in ("scope", "csrf_required") else 401
            return self._api_error(
                code, f"unauthorized_{reason or 'missing'}",
                {"WWW-Authenticate": 'Bearer realm="finagent"'})
        ident = auth_id or self._ip()
        if not getattr(self.server, "llm_rate",
                       Rate(10, 3600)).allow(ident):
            return self._api_error(429, "rate_limited")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._api_error(400, "bad_length")
        if length <= 0 or length > 2048:
            return self._api_error(400, "bad_length")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._api_error(400, "invalid_json")
        if not isinstance(payload, dict):
            return self._api_error(400, "invalid_json")
        lang = str(payload.get("lang") or self._lang())
        if lang not in ui_kit.LANGS:
            return self._api_error(400, "bad_language")
        text = str(payload.get("text") or "").strip()
        if not 2 <= len(text) <= llm_draft.MAX_TEXT:
            return self._api_error(400, "text_invalid")
        if not llm_draft.configured():
            return self._api_error(503, "llm_not_configured")
        if not self._llm_take():
            return self._api_error(429, "llm_budget_exhausted")
        catalog = _cat(self.server.panel, "factors")
        res = llm_draft.draft_from_text(
            text, factors=catalog.get("factors") or [], lang=lang)
        if not res.get("ok"):
            error = str(res.get("error") or "llm_failed")
            if error == "llm_timeout":
                return self._api_error(504, error)
            if error.startswith("llm_http:"):
                try:
                    status = int(error.split(":", 1)[1])
                except ValueError:
                    status = 0
                return self._api_error(429 if status == 429 else 502, error)
            if error in ("llm_bad_json", "llm_invalid_terms"):
                return self._json_send(422, {
                    "ok": False, "error": error,
                    "errors": res.get("errors") or []})
            return self._api_error(502, error)
        spec = spec_draft.build_draft(
            res["terms"], top_k=res["top_k"],
            rebalance_days=res["rebalance_days"],
            weighting=res["weighting"])
        problems = spec_draft.check_draft(
            spec, allowed_factors={str(f.get("name"))
                                   for f in catalog.get("factors") or []
                                   if f.get("name")})
        if problems:
            return self._json_send(422, {
                "ok": False, "error": "draft_out_of_range",
                "errors": problems})
        return self._json_send(200, {
            "ok": True, "spec": spec, "note": res.get("note") or "",
            "model": res.get("model") or llm_draft.model_name(),
            "caveat": ui_kit.tr(lang, "builder.llm_caveat")})

    def _builder_validate(self):
        ok, _auth, reason = self._api_auth()
        if not ok:
            code = 403 if reason in ("scope", "csrf_required") else 401
            return self._api_error(code, f"unauthorized_{reason or 'missing'}")
        if not getattr(self.server, "api_rate", Rate(*API_LIMIT)).allow(self._ip()):
            return self._api_error(429, "rate_limited")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._api_error(400, "bad_length")
        if length <= 0 or length > 8192:
            return self._api_error(400, "bad_length")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._api_error(400, "invalid_json")
        if not isinstance(payload, dict):
            return self._api_error(400, "invalid_json")
        kind = str(payload.get("kind") or "")
        lang = str(payload.get("lang") or self._lang())
        if lang not in ui_kit.LANGS:
            return self._api_error(400, "bad_language")
        data = payload.get("payload")
        if kind == "terms":
            catalog = _cat(self.server.panel, "factors")
            allowed = {str(f.get("name")) for f in catalog.get("factors") or []
                       if f.get("name")}
            clean, errors = llm_draft.validate_terms(data, allowed)
            if clean:
                spec = spec_draft.build_draft(
                    clean["terms"], top_k=clean["top_k"],
                    rebalance_days=clean["rebalance_days"],
                    weighting=clean["weighting"])
                problems = spec_draft.check_draft(spec, allowed_factors=allowed)
                if not problems:
                    return self._json_send(200, {
                        "ok": True, "spec": spec,
                        "note": clean.get("note") or "",
                        "caveat": ui_kit.tr(lang, "builder.llm_caveat")})
                errors = problems
            return self._json_send(422, {
                "ok": False, "error": "invalid_payload", "errors": errors})
        if kind in ("factor", "strategy"):
            clean, errors = llm_draft.validate_hypothesis(data, kind)
            if clean:
                return self._json_send(200, {
                    "ok": True, "hypothesis": clean,
                    "caveat": ui_kit.tr(lang, "builder.hyp_caveat")})
            return self._json_send(422, {
                "ok": False, "error": "invalid_payload", "errors": errors})
        return self._api_error(400, "bad_kind")

    def _builder_hypothesis(self):
        ok, auth_id, reason = self._api_auth()
        if not ok:
            code = 403 if reason in ("scope", "csrf_required") else 401
            return self._api_error(code, f"unauthorized_{reason or 'missing'}")
        ident = auth_id or self._ip()
        if not getattr(self.server, "llm_rate",
                       Rate(10, 3600)).allow(ident):
            return self._api_error(429, "rate_limited")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._api_error(400, "bad_length")
        if length <= 0 or length > 2048:
            return self._api_error(400, "bad_length")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._api_error(400, "invalid_json")
        if not isinstance(payload, dict):
            return self._api_error(400, "invalid_json")
        kind = str(payload.get("kind") or "")
        if kind not in ("factor", "strategy"):
            return self._api_error(400, "bad_kind")
        lang = str(payload.get("lang") or self._lang())
        if lang not in ui_kit.LANGS:
            return self._api_error(400, "bad_language")
        text = str(payload.get("text") or "").strip()
        if not 2 <= len(text) <= llm_draft.MAX_TEXT:
            return self._api_error(400, "text_invalid")
        if not llm_draft.configured():
            return self._api_error(503, "llm_not_configured")
        if not self._llm_take():
            return self._api_error(429, "llm_budget_exhausted")
        res = llm_draft.hypothesis_from_text(text, kind=kind, lang=lang)
        if not res.get("ok"):
            error = str(res.get("error") or "llm_failed")
            if error == "llm_timeout":
                return self._api_error(504, error)
            if error.startswith("llm_http:"):
                try:
                    status = int(error.split(":", 1)[1])
                except ValueError:
                    status = 0
                return self._api_error(429 if status == 429 else 502, error)
            if error in ("llm_bad_json", "llm_invalid_hypothesis"):
                return self._json_send(422, {
                    "ok": False, "error": error,
                    "errors": res.get("errors") or []})
            return self._api_error(502, error)
        return self._json_send(200, {
            "ok": True, "hypothesis": res["hypothesis"],
            "model": res.get("model") or llm_draft.model_name(),
            "caveat": ui_kit.tr(lang, "builder.hyp_caveat")})

    def _api_v1(self, path: str):
        query = urllib.parse.urlparse(self.path).query
        if path == "/api/v1/builder/prompt":
            ok, _auth, reason = self._api_auth()
            if not ok:
                code = 403 if reason in ("scope", "csrf_required") else 401
                return self._api_error(code, f"unauthorized_{reason or 'missing'}")
            kind = self._q(query, "kind", "terms")
            lang = self._q(query, "lang") or self._lang()
            if kind not in ("terms", "factor", "strategy"):
                return self._api_error(400, "bad_kind")
            if lang not in ui_kit.LANGS:
                return self._api_error(400, "bad_language")
            factors = _cat(self.server.panel, "factors").get("factors") or []
            prompt = llm_draft.prompt_for(kind, factors, lang)
            return self._json_send(200, {"ok": True, **prompt})
        if path == "/api/v1/route":
            ok, _auth, reason = self._api_auth()
            if not ok:
                code = 403 if reason in ("scope", "csrf_required") else 401
                return self._api_error(code, f"unauthorized_{reason or 'missing'}")
            q = self._q(query, "q")[:200]
            if not q:
                return self._api_error(400, "empty_question")
            route = catalog_qa.route_question(
                q, _cat(self.server.panel, "factors"))
            return self._json_send(200, {"ok": True, "route": route})
        if path == "/api/v1/settings/status":
            ok, _auth, reason = self._api_auth()
            if not ok:
                code = 403 if reason in ("scope", "csrf_required") else 401
                return self._api_error(code, f"unauthorized_{reason or 'missing'}")
            return self._json_send(200, {
                "ok": True, "operator_key": llm_draft.configured(),
                "byok": True,
                "connect_src": str(getattr(
                    self.server, "llm_connect_src", "")).split()})
        ok, auth_id, reason = self._api_auth()
        if not ok:
            code = 403 if reason in ("scope", "csrf_required") else 401
            return self._api_error(
                code, f"unauthorized_{reason or 'missing'}",
                {"WWW-Authenticate": 'Bearer realm="finagent"'})
        if not getattr(self.server, "api_rate", Rate(*API_LIMIT)).allow(
                self._ip()):
            return self._api_error(429, "rate_limited")
        if auth_id and not getattr(
                self.server, "key_rate", Rate(*KEY_LIMIT)).allow(auth_id):
            return self._api_error(429, "rate_limited")
        panel = self.server.panel

        if path == "/api/v1/health":
            catalogs = {}
            generated = []
            for key in public_api.CATALOG_FILES:
                got = public_api.load_catalog(panel, key)
                cat = got.get("catalog") or {}
                if cat.get("generated_at"):
                    generated.append(str(cat["generated_at"]))
                catalogs[key] = {
                    "status": got.get("status"),
                    "ok": bool(got.get("ok")),
                    "count": cat.get("count"),
                    "generated_at": cat.get("generated_at"),
                }
            return self._json_send(200, {
                "ok": True, "generated_at": max(generated) if generated else None,
                "catalogs": catalogs})

        if path == "/api/v1/factors":
            got = public_api.load_catalog(panel, "factors")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "catalog_missing")
            catalog = got["catalog"]
            rows = public_api.filter_factors(
                catalog.get("factors") or [],
                q=self._q(query, "q"), state=self._q(query, "state"))
            try:
                page, meta = public_api.paginate(
                    rows, self._q(query, "limit", "100"),
                    self._q(query, "offset", "0"))
            except ValueError:
                return self._api_error(400, "bad_pagination")
            return self._json_send(200, {
                "ok": True, "as_of": catalog.get("as_of"),
                "generated_at": catalog.get("generated_at"),
                "live_count": catalog.get("live_count"),
                "count": catalog.get("count"), **meta, "factors": page})

        if path == "/api/v1/strategies":
            got = public_api.load_catalog(panel, "strategies")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "catalog_missing")
            catalog = got["catalog"]
            groups = []
            for group in catalog.get("strategies") or []:
                groups.append({
                    "name": group.get("name"),
                    "latest_version": group.get("latest_version"),
                    "versions": [{
                        "version": v.get("version"),
                        "state": v.get("state"),
                        "verdict": v.get("verdict"),
                        "paper_ready": v.get("paper_ready"),
                        "paper_block_reason": v.get("paper_block_reason"),
                    } for v in group.get("versions") or []],
                })
            return self._json_send(200, {
                "ok": True, "as_of": catalog.get("as_of"),
                "generated_at": catalog.get("generated_at"),
                "count": catalog.get("count"), "strategies": groups})

        if path.startswith("/api/v1/strategies/"):
            rest = path[len("/api/v1/strategies/"):].strip("/")
            if not rest or "//" in rest:
                return self._api_error(404, "not_found")
            parts = rest.split("/")
            if len(parts) > 2:
                return self._api_error(404, "not_found")
            name = urllib.parse.unquote(parts[0])
            if name in (".", "..") or not _SEG.match(name):
                return self._api_error(404, "not_found")
            version = None
            if len(parts) == 2 and parts[1] == "compare":
                return self._api_error(404, "strategy_compare_not_supported")
            if len(parts) == 2:
                raw_version = urllib.parse.unquote(parts[1])
                if not raw_version.isdigit():
                    return self._api_error(400, "bad_version")
                version = int(raw_version)
                if version < 1 or version > 999:
                    return self._api_error(400, "bad_version")
            got = public_api.load_catalog(panel, "strategies")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "catalog_missing")
            item = _find_version(got["catalog"], name, version)
            if item is None:
                return self._api_error(404, "strategy_not_found")
            out = dict(item)
            if not isinstance(out.get("spec"), dict):
                try:
                    out["spec"] = _load_spec(
                        name, int(item.get("version")))
                except Exception as exc:  # noqa: BLE001
                    out["spec_error"] = type(exc).__name__
            return self._json_send(200, {"ok": True, "strategy": out})

        if path == "/api/v1/experiments":
            got = public_api.load_catalog(panel, "experiments")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "catalog_missing")
            catalog = got["catalog"]
            rows = public_api.filter_experiments(
                catalog.get("experiments") or [],
                verdict=self._q(query, "verdict"),
                family=self._q(query, "family"))
            try:
                page, meta = public_api.paginate(
                    rows, self._q(query, "limit", "100"),
                    self._q(query, "offset", "0"))
            except ValueError:
                return self._api_error(400, "bad_pagination")
            return self._json_send(200, {
                "ok": True, "as_of": catalog.get("as_of"),
                "generated_at": catalog.get("generated_at"),
                **meta, "experiments": page})

        if path == "/api/v1/selection":
            got = public_api.load_selection(panel, self._q(query, "date") or None)
            if not got.get("ok"):
                code = 400 if got.get("error") == "bad_date" else 404
                return self._api_error(code, got.get("error") or "selection_missing")
            return self._json_send(200, {"ok": True, **got})

        if path == "/api/v1/forecast":
            try:
                horizon = int(self._q(query, "horizon", "5"))
            except ValueError:
                return self._api_error(400, "bad_horizon")
            got = public_api.load_forecast(panel, horizon)
            if not got.get("ok"):
                return self._api_error(404, got.get("error") or "forecast_missing")
            return self._json_send(200, {"ok": True, "horizon": horizon, **got})

        if path == "/api/v1/realtime":
            got = public_api.load_panel(panel, "realtime")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "realtime_missing")
            data = got["catalog"]
            return self._json_send(200, {
                "ok": True, "as_of": data.get("as_of"),
                "status": data.get("status"),
                "counts": data.get("counts") or {},
                "recent": data.get("recent") or []})

        if path == "/api/v1/paper/accounts":
            got = public_api.load_catalog(panel, "paper")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "catalog_missing")
            catalog = got["catalog"]
            accounts = {}
            for name, acc in (catalog.get("accounts") or {}).items():
                accounts[name] = {
                    "id": acc.get("id"), "as_of": acc.get("as_of"),
                    "prices_as_of": acc.get("prices_as_of"),
                    "nav": acc.get("nav"), "cash": acc.get("cash"),
                    "risk": acc.get("risk"),
                    "counts": acc.get("counts"),
                }
            return self._json_send(200, {
                "ok": True, "as_of": catalog.get("as_of"),
                "paper_status": catalog.get("paper_status"),
                "paper_day": catalog.get("paper_day"),
                "count": catalog.get("count"), "accounts": accounts})

        if path.startswith("/api/v1/paper/accounts/"):
            name = urllib.parse.unquote(
                path[len("/api/v1/paper/accounts/"):].strip("/"))
            if name in (".", "..") or not _SEG.match(name):
                return self._api_error(404, "not_found")
            got = public_api.load_catalog(panel, "paper")
            if not got.get("ok"):
                return self._api_error(503, got.get("error") or "catalog_missing")
            catalog = got["catalog"]
            account = public_api.paper_account(catalog.get("accounts"), name)
            if account is None:
                return self._api_error(404, "account_not_found")
            return self._json_send(200, {
                "ok": True, "paper_status": catalog.get("paper_status"),
                "paper_day": catalog.get("paper_day"),
                "account": _public_account(account)})

        if path.startswith("/api/v1/export/"):
            return self._api_export(path, query, panel)

        return self._api_error(404, "not_found")

    def _api_export(self, path: str, query: str, panel: Path):
        name = path[len("/api/v1/export/"):]
        if not name.endswith(".csv"):
            return self._api_error(404, "not_found")
        resource = name[:-4]
        rows = None
        if resource == "factors":
            got = public_api.load_catalog(panel, "factors")
            if not got.get("ok"):
                return self._api_error(503, "catalog_missing")
            rows = got["catalog"].get("factors") or []
        elif resource == "strategies":
            got = public_api.load_catalog(panel, "strategies")
            if not got.get("ok"):
                return self._api_error(503, "catalog_missing")
            rows = public_api.strategy_rows(got["catalog"])
        elif resource == "experiments":
            got = public_api.load_catalog(panel, "experiments")
            if not got.get("ok"):
                return self._api_error(503, "catalog_missing")
            rows = got["catalog"].get("experiments") or []
        elif resource == "selection":
            got = public_api.load_selection(panel, self._q(query, "date") or None)
            if not got.get("ok"):
                return self._api_error(404, "selection_missing")
            rows = public_api.selection_rows(got["catalog"])
        elif resource == "forecast":
            try:
                horizon = int(self._q(query, "horizon", "5"))
            except ValueError:
                return self._api_error(400, "bad_horizon")
            got = public_api.load_forecast(panel, horizon)
            if not got.get("ok"):
                return self._api_error(404, "forecast_missing")
            rows = public_api.forecast_rows(got["catalog"])
        elif resource == "paper_trades":
            account = self._q(query, "account")
            if not account or not _SEG.match(account):
                return self._api_error(400, "bad_account")
            got = public_api.load_catalog(panel, "paper")
            if not got.get("ok"):
                return self._api_error(503, "catalog_missing")
            acc = public_api.paper_account(got["catalog"].get("accounts"),
                                           account)
            if acc is None:
                return self._api_error(404, "account_not_found")
            rows = public_api.paper_trade_rows(acc)
        else:
            return self._api_error(404, "not_found")
        try:
            body, count = public_api.csv_bytes(resource, rows)
        except ValueError:
            return self._api_error(404, "not_found")
        filename = f"finagent_{resource}_{date.today().isoformat()}.csv"
        return self._send(200, body, "text/csv; charset=utf-8", {
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Row-Count": str(count),
        })

    def _cookie_value(self, name: str) -> str | None:
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return None
        morsel = cookie.get(name)
        return morsel.value if morsel else None

    def _lang(self) -> str:
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        qlang = (query.get("lang") or [""])[0]
        return ui_kit.pick_lang(
            qlang, self._cookie_value(LANG_COOKIE),
            self.headers.get("Accept-Language"))

    def _next_path(self, path: str, query: str) -> str:
        pairs = [(k, v) for k, v in urllib.parse.parse_qsl(
            query, keep_blank_values=True) if k != "lang"]
        clean = urllib.parse.urlencode(pairs, doseq=True)
        return path + (("?" + clean) if clean else "")

    def _safe_next(self, value: str | None) -> str | None:
        if value is None:
            return "/"
        if not value or len(value) > 512:
            return None
        if not value.startswith("/") or value.startswith("//"):
            return None
        if "\\" in value or "://" in value or value.startswith("/lang/"):
            return None
        if any(ord(ch) < 32 for ch in value):
            return None
        return value

    def _lang_redirect(self, target: str, query: str):
        if target not in ui_kit.LANGS:
            return self._send(400, b'{"error":"bad_language"}',
                              "application/json")
        nxt = self._safe_next(self._q(query, "next", "/"))
        if nxt is None:
            return self._send(400, b'{"error":"bad_next"}',
                              "application/json")
        secure = bool(getattr(self.server, "cookie_secure", False))
        same = "None; Secure; Partitioned" if secure else "Lax"
        return self._send(302, b"", extra={
            "Location": nxt,
            "Set-Cookie": (f"{LANG_COOKIE}={target}; Max-Age={LANG_TTL}; "
                           f"Path=/; HttpOnly; SameSite={same}")})

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = parsed.query
        if path == "/healthz":
            return self._send(200, b'{"ok":true}', "application/json")
        if path.startswith("/lang/"):
            return self._lang_redirect(path[len("/lang/"):].strip("/"), query)
        lang = self._lang()
        next_path = self._next_path(path, query)
        if path == "/login":
            return self._send(200, _view_login(lang))
        if path == "/logout":
            secure = "; Secure" if getattr(
                self.server, "cookie_secure", False) else ""
            return self._send(302, b"", extra={
                "Location": "/login",
                "Set-Cookie":
                    f"{COOKIE}=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax"
                    f"{secure}"})
        if path == "/static/app.css":
            return self._send(200, ui_kit.CSS.encode("utf-8"),
                              "text/css; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path == "/static/app.js":
            return self._send(200, ui_kit.APP_JS.encode("utf-8"),
                              "application/javascript; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path == "/static/realtime.js":
            return self._send(200, ui_kit.REALTIME_JS.encode("utf-8"),
                              "application/javascript; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path == "/static/settings.js":
            return self._send(200, ui_kit.SETTINGS_JS.encode("utf-8"),
                              "application/javascript; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path == "/static/builder.js":
            return self._send(200, ui_kit.BUILDER_JS.encode("utf-8"),
                              "application/javascript; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path.startswith("/api/v1/"):
            return self._api_v1(path)
        if not self._cookie_ok():
            return self._send(302, b"", extra={"Location": "/login"})
        if path == "/":
            return self._send(200, _view_chat(lang, next_path))
        if path == "/overview":
            return self._send(200, _view_dashboard(
                self.server.panel, lang, next_path))
        if path.startswith("/factors/"):
            name = urllib.parse.unquote(
                path[len("/factors/"):].strip("/"))[:64]
            page = _view_factor_detail(
                self.server.panel, lang, name, next_path)
            if page is None:
                return self._send(404, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.not_found"),
                    home_href="/factors").encode("utf-8"))
            return self._send(200, page)
        if path == "/factors":
            return self._send(200, _view_factors(
                self.server.panel, lang, query, next_path))
        if path == "/strategies":
            return self._send(200, _view_strategies(
                self.server.panel, lang, next_path))
        if path.startswith("/strategies/"):
            rest = path[len("/strategies/"):].strip("/")
            parts = rest.split("/") if rest else []
            if not parts or len(parts) > 2:
                return self._send(404, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.not_found"),
                    home_href="/strategies").encode("utf-8"))
            name = urllib.parse.unquote(parts[0])
            if name in (".", "..") or not _SEG.match(name):
                return self._send(404, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.not_found"),
                    home_href="/strategies").encode("utf-8"))
            version = None
            if len(parts) == 2 and parts[1] == "compare":
                page = _view_strategy_compare(
                    self.server.panel, lang, name, next_path)
                if page is None:
                    return self._send(404, ui_kit.error_page(
                        lang, title=ui_kit.tr(lang, "error.title"),
                        message=ui_kit.tr(lang, "error.not_found"),
                        home_href="/strategies").encode("utf-8"))
                return self._send(200, page)
            if len(parts) == 2:
                raw_version = urllib.parse.unquote(parts[1])
                if not raw_version.isdigit():
                    return self._send(404, ui_kit.error_page(
                        lang, title=ui_kit.tr(lang, "error.title"),
                        message=ui_kit.tr(lang, "error.not_found"),
                        home_href="/strategies").encode("utf-8"))
                version = int(raw_version)
                if version < 1 or version > 999:
                    return self._send(404, ui_kit.error_page(
                        lang, title=ui_kit.tr(lang, "error.title"),
                        message=ui_kit.tr(lang, "error.not_found"),
                        home_href="/strategies").encode("utf-8"))
            return self._send(200, _view_strategy_detail(
                self.server.panel, lang, name, version, next_path))
        if path == "/paper":
            return self._send(200, _view_paper(
                self.server.panel, lang, next_path))
        if path.startswith("/paper/"):
            name = urllib.parse.unquote(path[len("/paper/"):].strip("/"))
            if name in (".", "..") or not _SEG.match(name):
                return self._send(404, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.not_found"),
                    home_href="/paper").encode("utf-8"))
            return self._send(200, _view_paper_detail(
                self.server.panel, lang, name, next_path))
        if path == "/realtime":
            return self._send(200, _view_realtime_page(
                self.server.panel, lang, next_path))
        if path == "/forecast":
            raw = self._q(query, "h", "5").strip() or "5"
            try:
                horizon = int(raw)
            except ValueError:
                horizon = -1
            if horizon not in (1, 5, 20):
                return self._send(400, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.bad_request"),
                    home_href="/forecast").encode("utf-8"))
            return self._send(200, _view_forecast(
                self.server.panel, lang, horizon, next_path))
        if path == "/agents":
            return self._send(200, _view_agents(
                self.server.panel, lang, next_path))
        if path == "/workflow":
            return self._send(200, _view_workflow(
                self.server.panel, lang, next_path))
        if path == "/method":
            return self._send(200, ui_kit.method_page(
                lang, next_path=next_path).encode("utf-8"))
        if path == "/status":
            return self._send(200, _view_status(
                self.server.panel, lang, next_path))
        if path == "/backtests":
            return self._send(200, _view_backtests(
                self.server.panel, lang, next_path))
        if path.startswith("/backtests/"):
            run_id = urllib.parse.unquote(
                path[len("/backtests/"):].strip("/"))[:64]
            page = _view_backtest_detail(
                self.server.panel, lang, run_id, next_path)
            if page is None:
                return self._send(404, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.not_found"),
                    home_href="/backtests").encode("utf-8"))
            return self._send(200, page)
        if path == "/selection":
            mode = (self._q(query, "mode") or "premarket").strip()
            date = self._q(query, "date").strip()
            if date and not _DATE_RE.match(date):
                return self._send(400, ui_kit.error_page(
                    lang, title=ui_kit.tr(lang, "error.title"),
                    message=ui_kit.tr(lang, "error.bad_request"),
                    home_href="/selection").encode("utf-8"))
            return self._send(200, _view_selection(
                self.server.panel, lang, mode, date, next_path))
        if path == "/settings":
            return self._send(200, ui_kit.settings_page(
                lang, next_path=next_path).encode("utf-8"))
        if path == "/builder":
            return self._send(200, _view_builder(
                self.server.panel, lang, next_path))
        if path == "/experiments":
            verdict = self._q(query, "verdict")[:32]
            family = self._q(query, "family")[:64]
            return self._send(200, _view_experiments(
                self.server.panel, lang, verdict, family, next_path))
        if path == "/notebooks":
            return self._send(200, _view_notebooks(lang, next_path))
        if path == "/about":
            return self._send(200, _view_about(lang, next_path))
        if path.startswith("/api/") and path.endswith(".json"):
            name = path[len("/api/"):-len(".json")]
            if name not in ALLOW:
                return self._send(404, b'{"error":"not_allowed"}',
                                  "application/json")
            if not self.server.api_rate.allow(self._ip()):
                return self._send(429, b'{"error":"rate_limited"}',
                                  "application/json")
            return self._proxy(name)
        return self._send(404, ui_kit.error_page(
            lang, title=ui_kit.tr(lang, "error.title"),
            message=ui_kit.tr(lang, "error.not_found"),
            home_href="/").encode("utf-8"))

    def do_POST(self):
        post_path = urllib.parse.urlparse(self.path).path
        if post_path == "/api/v1/ask":
            return self._ask()
        if post_path == "/api/v1/builder/draft":
            return self._builder_draft()
        if post_path == "/api/v1/builder/llm":
            return self._builder_llm()
        if post_path == "/api/v1/builder/validate":
            return self._builder_validate()
        if post_path == "/api/v1/builder/hypothesis":
            return self._builder_hypothesis()
        if post_path != "/login":
            return self._send(405, b'{"error":"read_only"}',
                              "application/json")
        lang = self._lang()
        # Per-socket global bucket: spoofed X-Forwarded-For cannot mint an
        # unlimited number of per-IP login buckets.
        if not getattr(self.server, "login_global", None):
            self.server.login_global = Rate(20, 60)
        if not self.server.login_global.allow(str(self.client_address[0])):
            return self._send(429, _view_login(
                lang, ui_kit.tr(lang, "login.error")))
        if not self.server.login_rate.allow(self._ip()):
            return self._send(429, _view_login(
                lang, ui_kit.tr(lang, "login.error")))
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 4096:
            return self._send(400, _view_login(
                lang, ui_kit.tr(lang, "login.error")))
        body = self.rfile.read(length).decode("utf-8", "replace")
        code = urllib.parse.parse_qs(body).get("invite", [""])[0]
        if not invite_ok(self.server.invites, code):
            return self._send(401, _view_login(
                lang, ui_kit.tr(lang, "login.error")))
        cookie = issue_cookie(self.server.secret)
        secure = bool(getattr(self.server, "cookie_secure", False))
        same = "None; Secure; Partitioned" if secure else "Lax"
        return self._send(302, b"", extra={
            "Location": "/",
            "Set-Cookie": (f"{COOKIE}={cookie}; Max-Age={TTL}; Path=/; "
                           f"HttpOnly; SameSite={same}")})

    def _proxy(self, name: str):
        local = getattr(self.server, "panel", None)
        if local is not None:
            got = public_api.load_panel(local, name)
            if got.get("ok"):
                raw = json.dumps(got["catalog"],
                                 ensure_ascii=False).encode("utf-8")
                if len(raw) > MAX_UPSTREAM:
                    return self._send(502, b'{"error":"panel_too_large"}',
                                      "application/json")
                return self._send(200, raw, "application/json")
        try:
            with urllib.request.urlopen(
                    f"{UPSTREAM}/api/{name}.json", timeout=5) as resp:
                data = resp.read(MAX_UPSTREAM + 1)
        except (urllib.error.URLError, OSError):
            return self._send(503, b'{"error":"upstream_unavailable"}',
                              "application/json")
        if len(data) > MAX_UPSTREAM:
            return self._send(502, b'{"error":"upstream_too_large"}',
                              "application/json")
        return self._send(200, data, "application/json")

    def log_message(self, fmt, *args):
        # Never log cookies or query strings.
        print(f"{self._ip()} {self.command} {urllib.parse.urlparse(self.path).path}"
              f" {args[1] if len(args) > 1 else ''}", file=sys.stderr)


def serve(*, host: str, port: int, panel: Path,
          secret_path: Path | None = None,
          invites_path: Path | None = None,
          api_keys_path: Path | None = None,
          secret: bytes | None = None,
          invites: dict | None = None,
          api_keys: dict | None = None,
          allow_public_bind: bool = False,
          cookie_secure: bool = False,
          trust_proxy: bool = False,
          frame_ancestors: str | None = None) -> None:
    if host == "0.0.0.0" and not (
            allow_public_bind and os.environ.get("FINAGENT_CONTAINER") == "1"):
        raise SystemExit("refusing 0.0.0.0 unless --allow-public-bind and "
                         "FINAGENT_CONTAINER=1")
    if secret is None and secret_path is None:
        raise SystemExit("beta secret missing")
    if invites is None and invites_path is None:
        raise SystemExit("beta invites missing")
    server = ThreadingHTTPServer((host, port), Handler)
    server.panel = panel
    server.secret = (secret if secret is not None
                     else load_secret(secret_path))  # type: ignore[arg-type]
    server.invites = (invites if invites is not None
                      else load_invites(invites_path))  # type: ignore[arg-type]
    if api_keys is not None:
        server.api_keys = api_keys
    else:
        server.api_keys = (load_api_keys(api_keys_path)
                           if api_keys_path is not None else {})
    if not server.invites and not server.api_keys:
        raise SystemExit(
            "no beta credentials: set FINAGENT_BETA_INVITE_CODE or "
            "FINAGENT_BETA_API_KEY under Studio Settings -> Environment "
            "variables -> Runtime, then Deep restart")
    server.cookie_secure = bool(cookie_secure)
    server.trust_proxy = bool(trust_proxy)
    server.frame_ancestors = (
        frame_ancestors
        or os.environ.get("FINAGENT_FRAME_ANCESTORS")
        or "'none'")
    server.login_rate = Rate(*_rate_env("FINAGENT_LOGIN_LIMIT", LOGIN_LIMIT))
    server.login_global = Rate(20, 60)
    server.api_rate = Rate(*_rate_env("FINAGENT_API_LIMIT", API_LIMIT))
    server.key_rate = Rate(*_rate_env("FINAGENT_KEY_LIMIT", KEY_LIMIT))
    server.llm_rate = Rate(*_rate_env("FINAGENT_LLM_LIMIT", (10, 3600)))
    try:
        server.llm_daily_cap = int(
            (os.environ.get("FINAGENT_LLM_DAILY") or "200").strip())
    except ValueError:
        server.llm_daily_cap = 200
    server.llm_calls = 0
    server.llm_day = _market_now().date().isoformat()
    server.llm_connect_src = (
        os.environ.get("FINAGENT_LLM_CONNECT_SRC")
        or "https://api.deepseek.com https://api.openai.com").strip()
    print(json.dumps({"host": host, "port": port, "panel": str(panel),
                      "invites": len(server.invites),
                      "api_keys": len(server.api_keys),
                      "cookie_secure": server.cookie_secure,
                      "trust_proxy": server.trust_proxy,
                      "frame_ancestors": server.frame_ancestors,
                      "llm_key_present": llm_draft.configured()},
                     ensure_ascii=False))
    server.serve_forever()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8900)
    ap.add_argument("--panel", default=str(_ROOT / "logs" / "research" / "panel"))
    ap.add_argument("--secret", default=str(
        _ROOT / "config" / "beta_gateway.secret"))
    ap.add_argument("--invites", default=str(
        _ROOT / "config" / "beta_invites.json"))
    ap.add_argument("--api-keys", default=str(
        _ROOT / "config" / "beta_api_keys.json"))
    ap.add_argument("--from-env", action="store_true",
                    help="read secret/invites/API keys from env (container)")
    ap.add_argument("--allow-public-bind", action="store_true",
                    help="allow 0.0.0.0 only when FINAGENT_CONTAINER=1")
    ap.add_argument("--cookie-secure", action="store_true")
    ap.add_argument("--trust-proxy", action="store_true")
    ap.add_argument("--frame-ancestors", default=None,
                    help="CSP frame-ancestors value; default 'none'")
    args = ap.parse_args(argv)
    from_env = args.from_env or bool(
        os.environ.get("FINAGENT_BETA_SECRET"))
    if from_env:
        print(json.dumps({
            "env_present": {
                "FINAGENT_BETA_SECRET": bool(
                    os.environ.get("FINAGENT_BETA_SECRET")),
                "FINAGENT_BETA_INVITE_CODE": bool(
                    os.environ.get("FINAGENT_BETA_INVITE_CODE")),
                "FINAGENT_BETA_API_KEY": bool(
                    os.environ.get("FINAGENT_BETA_API_KEY")),
                "FINAGENT_LLM_API_KEY": llm_draft.configured(),
            }
        }), file=sys.stderr)
        serve(host=args.host, port=args.port, panel=Path(args.panel),
              secret=_env_secret(), invites=_env_invites(),
              api_keys=_env_api_keys(),
              allow_public_bind=args.allow_public_bind,
              cookie_secure=args.cookie_secure,
              trust_proxy=args.trust_proxy,
              frame_ancestors=args.frame_ancestors)
    else:
        serve(host=args.host, port=args.port, panel=Path(args.panel),
              secret_path=Path(args.secret),
              invites_path=Path(args.invites),
              api_keys_path=Path(args.api_keys),
              allow_public_bind=args.allow_public_bind,
              cookie_secure=args.cookie_secure,
              trust_proxy=args.trust_proxy,
              frame_ancestors=args.frame_ancestors)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
