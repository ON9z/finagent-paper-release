# -*- coding: utf-8 -*-
"""Read-only beta gateway: invite auth, allowlist, no writes."""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import pytest

from scripts import beta_gateway as bg


def _server(tmp_path, monkeypatch):
    panel = tmp_path / "panel"
    panel.mkdir(parents=True)
    (panel / "beta.json").write_text(json.dumps({"generated_at": "x",
                                                 "digest": {"status": "ok"}}))
    secret = tmp_path / "secret"
    secret.write_bytes(b"x" * 32)
    invites = tmp_path / "invites.json"
    code = "invite-one"
    invites.write_text(json.dumps({
        bg._sha(code): {"label": "test"}}))
    srv = bg.ThreadingHTTPServer(("127.0.0.1", 0), bg.Handler)
    srv.panel = panel
    srv.secret = secret.read_bytes()
    srv.invites = json.loads(invites.read_text())
    srv.login_rate = bg.Rate(5, 60)
    srv.api_rate = bg.Rate(60, 60)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    return srv, base, code


def _get(url, cookie=None, redirect=True):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener() if redirect else \
        urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url)
    if cookie:
        req.add_header("Cookie", f"{bg.COOKIE}={cookie}")
    try:
        with opener.open(req, timeout=3) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def test_login_and_readonly_allowlist(tmp_path, monkeypatch):
    srv, base, code = _server(tmp_path, monkeypatch)
    try:
        status, _, headers = _get(base + "/", redirect=False)
        assert status == 302 and headers["Location"] == "/login"
        assert b"invite" in _get(base + "/login")[1]
        assert _get(base + "/api/daily_digest.json", redirect=False)[0] == 302
        # login (do not follow the 302: the cookie is on that response)
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        req = urllib.request.Request(
            base + "/login", data=f"invite={code}".encode(), method="POST")
        try:
            urllib.request.build_opener(NoRedirect).open(req, timeout=3)
            raise AssertionError("expected 302")
        except urllib.error.HTTPError as e:
            assert e.code == 302
            set_cookie = e.headers.get("Set-Cookie", "")
        assert bg.COOKIE in set_cookie
        cookie = set_cookie.split(";")[0].split("=", 1)[1]
        assert _get(base + "/", cookie=cookie)[0] == 200
        # mutation is rejected
        req = urllib.request.Request(base + "/api/run_daily", data=b"x",
                                     method="POST")
        try:
            urllib.request.urlopen(req, timeout=3)
            raise AssertionError("mutation reached upstream")
        except urllib.error.HTTPError as e:
            assert e.code == 405
        # non-allowlisted API is 404
        assert _get(base + "/api/secret.json", cookie=cookie)[0] == 404
    finally:
        srv.shutdown()


def test_cookie_tamper_is_rejected():
    secret = b"x" * 32
    good = bg.issue_cookie(secret)
    assert bg.verify_cookie(secret, good) is True
    assert bg.verify_cookie(secret, good + "x") is False
    import time
    assert bg.verify_cookie(secret, good,
                            now=time.time() + bg.TTL + 10) is False


def test_invite_hash_and_expiry():
    code = "abc"
    invites = {bg._sha(code): {"label": "x"}}
    assert bg.invite_ok(invites, code) is True
    assert bg.invite_ok(invites, "wrong") is False
    invites[bg._sha(code)]["expires"] = "2000-01-01"
    assert bg.invite_ok(invites, code) is False


def _api_server(tmp_path, *, expires=None, revoked=False, scopes=("read",)):
    panel = tmp_path / "panel"
    panel.mkdir(parents=True)
    (panel / "beta.json").write_text(json.dumps({
        "generated_at": "2026-12-08T00:00:00+00:00",
        "paper_status": "pending", "digest": {"status": "alert"}}))
    (panel / "factor_catalog.json").write_text(json.dumps({
        "status": "ok", "count": 1, "live_count": 0, "as_of": "2026-12-07",
        "generated_at": "2026-12-08T00:00:00+00:00",
        "factors": [{"name": "<script>", "state": "dead", "direction": "high",
                     "unit": "ratio", "available_since": "2020-01-01",
                     "in_library": True, "in_registry": True,
                     "description": "=cmd"}]}), encoding="utf-8")
    (panel / "strategy_catalog.json").write_text(json.dumps({
        "status": "ok", "count": 1, "as_of": "2026-12-07",
        "generated_at": "2026-12-08T00:00:00+00:00",
        "strategies": [{"name": "s", "latest_version": 1, "versions": [{
            "name": "s", "version": 1, "latest": True, "state": "validated",
            "verdict": "WEAK_PASS", "paper_ready": True,
            "paper_block_reason": None, "metrics": {"dsr": 0.9},
            "gates": {}, "spec_error": None}]}]}), encoding="utf-8")
    (panel / "experiment_catalog.json").write_text(json.dumps({
        "status": "ok", "count": 0, "as_of": "2026-12-07",
        "generated_at": "2026-12-08T00:00:00+00:00",
        "experiments": []}), encoding="utf-8")
    (panel / "paper_catalog.json").write_text(json.dumps({
        "status": "ok", "count": 1, "as_of": "2026-12-07",
        "paper_status": "pending", "generated_at": "2026-12-08T00:00:00+00:00",
        "accounts": {"acct": {
            "id": 1, "as_of": "2026-12-07", "prices_as_of": "2026-12-07",
            "nav": 1.0, "cash": 1.0, "risk": {"var95": None},
            "counts": {"positions": 0, "trades": 0},
            "positions": [], "trades": [], "tca": {}, "attribution": {}}}}),
        encoding="utf-8")
    key = "fak_testkey"
    digest = hashlib.sha256(key.encode()).hexdigest()
    keys = {digest[:12]: {"sha256": digest, "label": "t",
                          "created": "2026-12-08", "expires": expires,
                          "scopes": list(scopes), "revoked": revoked}}
    secret = tmp_path / "secret"
    secret.write_bytes(b"x" * 32)
    invites = tmp_path / "invites.json"
    invites.write_text(json.dumps({bg._sha("invite"): {"label": "t"}}))
    srv = bg.ThreadingHTTPServer(("127.0.0.1", 0), bg.Handler)
    srv.panel = panel
    srv.secret = secret.read_bytes()
    srv.invites = json.loads(invites.read_text())
    srv.api_keys = keys
    srv.login_rate = bg.Rate(5, 60)
    srv.api_rate = bg.Rate(60, 60)
    srv.key_rate = bg.Rate(120, 60)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}", key


def _req(url, *, key=None, cookie=None, method="GET", data=None,
         follow=True, key_header="Authorization"):
    req = urllib.request.Request(url, data=data, method=method)
    if key:
        if key_header == "X-FinAgent-Key":
            req.add_header("X-FinAgent-Key", key)
        else:
            req.add_header("Authorization", "Bearer " + key)
    if cookie:
        req.add_header("Cookie", f"{bg.COOKIE}={cookie}")
    if follow:
        opener = urllib.request.build_opener()
    else:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=3) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def test_api_key_auth_and_scopes(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        assert _req(base + "/api/v1/health")[0] == 401
        assert _req(base + "/api/v1/health", key="fak_wrong")[0] == 401
        assert _req(base + "/api/v1/health", key=key)[0] == 200
        assert _req(base + "/api/v1/health", key=key,
                    key_header="X-FinAgent-Key")[0] == 200
        status, body, headers = _req(base + "/api/v1/factors", key=key)
        assert status == 200
        assert "C:\\\\" not in body.decode()
        assert "Access-Control-Allow-Origin" not in headers
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    finally:
        srv.shutdown()


def test_expired_and_revoked_keys(tmp_path):
    cases = (("expired", {"expires": "2000-01-01"}, 401),
             ("revoked", {"revoked": True}, 401),
             ("scope", {"scopes": ("write",)}, 403))
    for name, kwargs, expected in cases:
        sub = tmp_path / name
        sub.mkdir()
        srv, base, key = _api_server(sub, **kwargs)
        try:
            assert _req(base + "/api/v1/health", key=key)[0] == expected
        finally:
            srv.shutdown()


def test_api_key_does_not_open_pages(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        status, _, headers = _req(base + "/factors", key=key, follow=False)
        assert status == 302
        assert headers["Location"] == "/login"
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite",
            follow=False)
        assert status == 302
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        assert _req(base + "/api/v1/health", cookie=cookie)[0] == 200
    finally:
        srv.shutdown()


def test_export_csv_and_path_traversal(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        status, body, headers = _req(
            base + "/api/v1/export/factors.csv", key=key)
        assert status == 200
        assert headers["Content-Type"].startswith("text/csv")
        assert "attachment" in headers["Content-Disposition"]
        text = body.decode("utf-8-sig")
        assert "'=cmd" in text
        assert _req(base + "/api/v1/strategies/../../etc/passwd",
                    key=key)[0] == 404
        assert _req(base + "/api/v1/strategies/s/1/2", key=key)[0] == 404
        assert _req(base + "/api/v1/export/paper_trades.csv",
                    key=key)[0] == 400
    finally:
        srv.shutdown()


def test_env_credentials_and_container_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAGENT_BETA_SECRET", "a" * 64)
    monkeypatch.setenv("FINAGENT_BETA_INVITE_CODE", "invite-env")
    monkeypatch.setenv("FINAGENT_BETA_API_KEY", "fak_envkey")
    secret = bg._env_secret()
    assert len(secret) == 32
    invites = bg._env_invites()
    assert bg.invite_ok(invites, "invite-env") is True
    keys = bg._env_api_keys()
    entry, reason = bg.verify_api_key(keys, "fak_envkey")
    assert entry is not None and reason == "ok"
    assert bg._rate_env("NO_SUCH_LIMIT", (5, 60)) == (5, 60)
    monkeypatch.setenv("FINAGENT_API_LIMIT", "300,60")
    assert bg._rate_env("FINAGENT_API_LIMIT", (60, 60)) == (300, 60)
    with pytest.raises(SystemExit):
        bg.serve(host="0.0.0.0", port=0, panel=tmp_path,
                 secret=secret, invites=invites, api_keys=keys)
    with pytest.raises(SystemExit):
        bg.serve(host="127.0.0.1", port=0, panel=tmp_path,
                 secret=secret, invites={}, api_keys={})


def test_chat_page_and_catalog_ask(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite",
            follow=False)
        assert status == 302
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        status, body, _ = _req(base + "/", cookie=cookie)
        assert status == 200
        assert b"chat-form" in body and b"/static/app.js" in body
        assert _req(base + "/overview", cookie=cookie)[0] == 200
        assert _req(base + "/static/app.js")[0] == 200
        req = urllib.request.Request(
            base + "/api/v1/ask",
            data=json.dumps({"q": "acct NAV", "lang": "zh"}).encode(),
            headers={"Content-Type": "application/json",
                     "Cookie": f"{bg.COOKIE}={cookie}"},
            method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            payload = json.loads(r.read())
        assert r.status == 200 and payload["ok"] is True
        assert "acct" in payload["answer"]
        bad = urllib.request.Request(
            base + "/api/v1/ask",
            data=json.dumps({"q": "acct", "lang": "xx"}).encode(),
            headers={"Content-Type": "application/json",
                     "Cookie": f"{bg.COOKIE}={cookie}"},
            method="POST")
        try:
            urllib.request.urlopen(bad, timeout=3)
            raise AssertionError("bad lang accepted")
        except urllib.error.HTTPError as e:
            assert e.code == 400
    finally:
        srv.shutdown()


def test_language_switch_and_redirect_safety(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        body = _req(base + "/login?lang=en")[1].decode()
        assert '<html lang="en">' in body
        status, _, headers = _req(
            base + "/lang/en?next=%2Ffactors", follow=False)
        assert status == 302
        assert headers["Location"] == "/factors"
        assert "finagent_lang=en" in headers["Set-Cookie"]
        assert _req(base + "/lang/xx", follow=False)[0] == 400
        assert _req(base + "/lang/en?next=//evil", follow=False)[0] == 400
        assert _req(base + "/lang/en?next=%2Flang%2Fen",
                    follow=False)[0] == 400
        assert _req(base + "/factors?lang=en", follow=False)[0] == 302
    finally:
        srv.shutdown()


def test_about_page_requires_cookie_and_renders_bilingual(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        assert _req(base + "/about", follow=False)[0] == 302
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite",
            follow=False)
        assert status == 302
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        body = _req(base + "/about?lang=en", cookie=cookie)[1].decode()
        assert "About" in body and '<html lang="en">' in body
        body = _req(base + "/about", cookie=cookie)[1].decode()
        assert "关于" in body and '<html lang="zh-CN">' in body
    finally:
        srv.shutdown()


def test_frame_ancestors_override(tmp_path):
    srv, base, _ = _api_server(tmp_path)
    srv.frame_ancestors = "'self' https://modelscope.cn"
    try:
        status, _, headers = _req(base + "/healthz")
        assert status == 200
        csp = headers["Content-Security-Policy"]
        assert "frame-ancestors 'self' https://modelscope.cn" in csp
    finally:
        srv.shutdown()


def test_secure_cookie_flag(tmp_path):
    srv, base, _ = _api_server(tmp_path)
    srv.cookie_secure = True
    try:
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite",
            follow=False)
        assert status == 302
        assert "Secure" in headers["Set-Cookie"]
        assert headers["Strict-Transport-Security"]
    finally:
        srv.shutdown()


def test_pages_escape_and_require_cookie(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        status, body, _ = _req(base + "/factors", cookie="bad", follow=False)
        assert status == 302
        # login to get a cookie
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite",
            follow=False)
        assert status == 302
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        status, body, _ = _req(base + "/factors", cookie=cookie)
        assert status == 200
        assert b"<script>" not in body
        assert b"&lt;script&gt;" in body
        assert _req(base + "/notebooks/research_console.ipynb",
                    cookie=cookie)[0] == 404
        assert _req(base + "/api/ops.json", cookie=cookie)[0] == 404
        assert _req(base + "/api/run_daily", method="POST",
                    data=b"x")[0] in (404, 405)
    finally:
        srv.shutdown()


def _login(base):
    status, _, headers = _req(
        base + "/login", method="POST", data=b"invite=invite", follow=False)
    assert status == 302
    return headers["Set-Cookie"].split(";")[0].split("=", 1)[1]


def test_realtime_page_and_api_missing_file(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        assert _req(base + "/realtime", follow=False)[0] == 302
        cookie = _login(base)
        status, body, _ = _req(base + "/realtime", cookie=cookie)
        assert status == 200
        text = body.decode()
        assert "实时监控" in text
        assert "缺失" in text            # missing file is named, not faked
        assert "realtime.json" not in text
        assert _req(base + "/api/v1/realtime", key=key)[0] == 503
    finally:
        srv.shutdown()


def test_realtime_page_and_api_with_data(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        (srv.panel / "realtime.json").write_text(json.dumps({
            "status": "running", "as_of": "2026-12-08T10:05:00",
            "generated_at": "2026-12-08T10:05:01",
            "counts": {"emitted": 2, "folded": 116, "suppressed": 3},
            "recent": [{"ts": "2026-12-08T10:04:00", "symbol": "600000",
                        "name": "浦发银行", "rule": "vol_spike",
                        "direction": "up", "price": 10.2,
                        "change_pct": 0.032, "confidence": 0.5,
                        "reason": "5分钟涨3.2%"}]}), encoding="utf-8")
        cookie = _login(base)
        status, body, _ = _req(base + "/realtime", cookie=cookie)
        assert status == 200
        text = body.decode()
        assert "vol_spike" in text and "600000" in text
        assert "+3.20%" in text and "5分钟涨3.2%" in text
        assert "缺失" not in text
        status, body, _ = _req(base + "/api/v1/realtime", key=key)
        assert status == 200
        payload = json.loads(body)
        assert payload["ok"] is True and payload["counts"]["emitted"] == 2
        status, body, _ = _req(base + "/api/realtime.json", cookie=cookie)
        assert status == 200 and json.loads(body)["status"] == "running"
    finally:
        srv.shutdown()


def _nested_panel(tmp_path, srv):
    """load_forecast resolves panel.parent.parent; keep it inside tmp_path."""
    import shutil
    panel = tmp_path / "logs" / "research" / "panel"
    panel.mkdir(parents=True, exist_ok=True)
    for item in srv.panel.glob("*.json"):
        shutil.copy2(item, panel / item.name)
    srv.panel = panel


def _forecast_files(tmp_path):
    root = tmp_path / "logs" / "forecast"
    root.mkdir(parents=True, exist_ok=True)
    (root / "scorecard").mkdir(exist_ok=True)
    row = {"symbol": "600410", "name": "华胜天成", "direction": "up",
           "p_up": 0.9, "q50": 0.007}
    for h, name in ((1, "2026-12-07.h1.json"), (5, "2026-12-07.json"),
                    (20, "2026-12-07.h20.json")):
        (root / name).write_text(json.dumps({
            "ok": True, "as_of": "2026-12-07", "horizon": h,
            "top": [dict(row)]}), encoding="utf-8")
    (root / "scorecard" / "latest.json").write_text(json.dumps({
        "as_of": "2026-12-07",
        "horizons": {
            "1": {"status": "warn", "bss_min_of_dates": None,
                  "rows": [{"reason": "future_dates_missing"}]},
            "5": {"status": "fail", "bss_min_of_dates": -6.928,
                  "coverage_pooled": 0.8, "pooled": {"n": 100},
                  "rows": [{"reason": None}]},
            "20": {"status": "warn", "bss_min_of_dates": None,
                   "rows": [{"reason": "future_dates_missing"}]},
        }}), encoding="utf-8")


def test_forecast_page_states_and_bad_horizon(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _nested_panel(tmp_path, srv)
        _forecast_files(tmp_path)
        cookie = _login(base)
        assert _req(base + "/forecast", follow=False)[0] == 302
        status, body, _ = _req(base + "/forecast?h=5", cookie=cookie)
        assert status == 200
        text = body.decode()
        assert "布里尔技能分数（BSS）" in text and "600410" in text
        assert "未成熟（pending）" not in text
        status, body, _ = _req(base + "/forecast?h=1", cookie=cookie)
        text = body.decode()
        assert status == 200 and "未成熟（pending）" in text
        assert "未来交易日未到（future_dates_missing）" in text
        assert _req(base + "/forecast?h=9", cookie=cookie)[0] == 400
        assert _req(base + "/forecast?h=x", cookie=cookie)[0] == 400
    finally:
        srv.shutdown()


def test_forecast_page_without_files_is_empty_not_zero(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _nested_panel(tmp_path, srv)
        cookie = _login(base)
        status, body, _ = _req(base + "/forecast?h=5", cookie=cookie)
        assert status == 200
        assert "暂无数据" in body.decode() or "No data" in body.decode()
    finally:
        srv.shutdown()


def test_experiments_page_filter_and_empty(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        (srv.panel / "experiment_catalog.json").write_text(json.dumps({
            "status": "ok", "as_of": "2026-12-07", "count": 2,
            "generated_at": "2026-12-08T00:00:00+00:00",
            "experiments": [
                {"experiment_id": "e1", "verdict": "FAIL",
                 "mechanism_family": "fam", "data_start": "2020-01-01",
                 "data_end": "2024-12-31", "rank_ic": 0.01, "dsr": 0.1,
                 "pbo": 0.4, "created_at": "x"},
                {"experiment_id": "e2", "verdict": "WEAK_PASS",
                 "mechanism_family": "fam2", "data_start": "2020-01-01",
                 "data_end": "2024-12-31", "rank_ic": 0.05, "dsr": 0.3,
                 "pbo": 0.2, "created_at": "y"}]}), encoding="utf-8")
        cookie = _login(base)
        assert _req(base + "/experiments", follow=False)[0] == 302
        status, body, _ = _req(base + "/experiments", cookie=cookie)
        text = body.decode()
        assert status == 200 and "e1" in text and "e2" in text
        status, body, _ = _req(base + "/experiments?verdict=FAIL", cookie=cookie)
        text = body.decode()
        assert "e1" in text and "e2" not in text
        status, body, _ = _req(base + "/experiments?verdict=NOPE", cookie=cookie)
        assert "没有符合条件的实验" in body.decode()
    finally:
        srv.shutdown()


def test_chat_answers_per_horizon_with_maturity(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _nested_panel(tmp_path, srv)
        _forecast_files(tmp_path)
        cookie = _login(base)
        def ask(q):
            req = urllib.request.Request(
                base + "/api/v1/ask",
                data=json.dumps({"q": q, "lang": "zh"}).encode(),
                headers={"Content-Type": "application/json",
                         "Cookie": f"{bg.COOKIE}={cookie}"}, method="POST")
            with urllib.request.urlopen(req, timeout=3) as r:
                return json.loads(r.read())["answer"]
        assert "未成熟" in ask("h1 的预测")
        assert "未成熟" in ask("20 日预测")
        answer = ask("5 日预测 BSS")
        assert "布里尔技能分数（BSS）=-6.928" in answer
    finally:
        srv.shutdown()


def _builder_panel(srv):
    (srv.panel / "factor_catalog.json").write_text(json.dumps({
        "status": "ok", "as_of": "2026-12-07",
        "factors": [
            {"name": "size", "state": "observing", "direction": "low",
             "unit": "ratio", "available_since": "2016-01-04",
             "in_library": True, "in_registry": True, "description": ""},
            {"name": "idio_vol", "state": "dead", "direction": "high",
             "unit": "ratio", "available_since": "2016-01-04",
             "in_library": True, "in_registry": True, "description": ""}]}),
        encoding="utf-8")


def _post_json(url, payload, cookie=None, key=None):
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = f"{bg.COOKIE}={cookie}"
    if key:
        headers["X-FinAgent-Key"] = key
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers=headers,
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_builder_page_and_draft_endpoint(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        assert _req(base + "/builder", follow=False)[0] == 302
        cookie = _login(base)
        status, body, _ = _req(base + "/builder", cookie=cookie)
        text = body.decode()
        assert status == 200 and "builder-form" in text
        assert "/static/builder.js" in text and "size" in text
        assert _req(base + "/static/builder.js")[0] == 200
        status, payload = _post_json(
            base + "/api/v1/builder/draft",
            {"terms": [{"name": "size"}, {"name": "idio_vol", "weight": 0.5}]},
            cookie=cookie)
        assert status == 200 and payload["ok"] is True
        terms = payload["spec"]["score"]["terms"]
        assert terms[0]["factor"] == "size" and terms[0]["weight"] == -1.0
        assert terms[1]["weight"] == 0.5
        assert "dead_factor:idio_vol" in payload["warnings"]
        assert "未校验" in payload["caveat"]
        status, payload = _post_json(
            base + "/api/v1/builder/draft",
            {"terms": [{"name": "nope"}]}, cookie=cookie)
        assert status == 400 and payload["error"] == "invalid_terms"
        status, payload = _post_json(
            base + "/api/v1/builder/draft",
            {"terms": [{"name": "size"}], "top_k": 999}, cookie=cookie)
        assert status == 400 and payload["error"] == "draft_out_of_range"
        status, payload = _post_json(
            base + "/api/v1/builder/draft", {"terms": []}, cookie=cookie)
        assert status == 400
        assert _post_json(base + "/api/v1/builder/draft",
                          {"terms": [{"name": "size"}]})[0] == 401
        too_many = {"terms": [{"name": "size"} for _ in range(9)]}
        assert _post_json(base + "/api/v1/builder/draft", too_many,
                          cookie=cookie)[0] == 400
    finally:
        srv.shutdown()


def test_chat_builds_strategy_draft_link(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        cookie = _login(base)
        req = urllib.request.Request(
            base + "/api/v1/ask",
            data=json.dumps({"q": "用 size 和 idio_vol 生成策略",
                             "lang": "zh"}).encode(),
            headers={"Content-Type": "application/json",
                     "Cookie": f"{bg.COOKIE}={cookie}"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            answer = json.loads(r.read())["answer"]
        assert "/builder?factors=" in answer
        assert "未回测" in answer and "不是 alpha 主张" in answer
    finally:
        srv.shutdown()


def test_builder_llm_endpoint_and_key_secrecy(tmp_path, monkeypatch):
    from tests.test_llm_draft import KEY, _Provider
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        cookie = _login(base)
        monkeypatch.delenv("FINAGENT_LLM_API_KEY", raising=False)
        status, payload = _post_json(
            base + "/api/v1/builder/llm", {"text": "小市值策略"},
            cookie=cookie)
        assert status == 503 and payload["error"] == "llm_not_configured"
        provider = _Provider([{"terms": [{"name": "size", "weight": -1}],
                               "top_k": 20, "rebalance_days": 5,
                               "weighting": "score", "note": "小市值"}])
        monkeypatch.setenv("FINAGENT_LLM_API_KEY", KEY)
        monkeypatch.setenv("FINAGENT_LLM_BASE", provider.base)
        monkeypatch.setenv("FINAGENT_LLM_MODEL", "fake-model")
        try:
            status, payload = _post_json(
                base + "/api/v1/builder/llm", {"text": "小市值策略"},
                cookie=cookie)
            assert status == 200 and payload["ok"] is True
            assert payload["spec"]["score"]["terms"][0]["factor"] == "size"
            assert payload["model"] == "fake-model"
            assert KEY not in json.dumps(payload, ensure_ascii=False)
            body = _req(base + "/builder", cookie=cookie)[1].decode()
            js = _req(base + "/static/builder.js")[1].decode()
            assert KEY not in body and KEY not in js
        finally:
            provider.close()
    finally:
        srv.shutdown()


def test_builder_llm_rate_limit(tmp_path, monkeypatch):
    from tests.test_llm_draft import KEY, _Provider
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        srv.llm_rate = bg.Rate(2, 3600)
        cookie = _login(base)
        provider = _Provider([{"terms": [{"name": "size", "weight": -1}]}])
        monkeypatch.setenv("FINAGENT_LLM_API_KEY", KEY)
        monkeypatch.setenv("FINAGENT_LLM_BASE", provider.base)
        try:
            first = _post_json(base + "/api/v1/builder/llm",
                               {"text": "小市值"}, cookie=cookie)[0]
            second = _post_json(base + "/api/v1/builder/llm",
                                {"text": "小市值"}, cookie=cookie)[0]
            third = _post_json(base + "/api/v1/builder/llm",
                               {"text": "小市值"}, cookie=cookie)[0]
            assert (first, second, third) == (200, 200, 429)
        finally:
            provider.close()
    finally:
        srv.shutdown()


def test_selection_page_latest_date_and_missing(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _nested_panel(tmp_path, srv)
        row = {"symbol": "600410", "name": "华胜天成", "score": 10.2,
               "close": 28.49, "industry": "计算机",
               "terms": [{"factor": "ret", "value": 0.12, "z": 2.1,
                          "contribution": 2.1}]}
        (srv.panel / "selection.json").write_text(json.dumps({
            "as_of": "2026-12-07", "coverage": 1.0,
            "survivorship_bias": False, "rows": [row]}), encoding="utf-8")
        (srv.panel / "selection_windows.json").write_text(json.dumps({
            "generated_at": "2026-12-08T08:45:00+00:00",
            "windows": {
                "premarket": {"mode": "premarket", "ok": True,
                              "as_of_data": "2026-12-07",
                              "as_of_quote": None, "partial_day": False,
                              "rows": [row],
                              "meta": {"coverage": 1.0,
                                       "survivorship_bias": True}},
                "intraday": {"mode": "intraday", "ok": True,
                             "as_of_data": "2026-12-07",
                             "as_of_quote": "2026-12-08 13:00",
                             "partial_day": True, "rows": [row],
                             "meta": {"coverage": 1.0,
                                      "survivorship_bias": True}}}},
            ), encoding="utf-8")
        hist = tmp_path / "logs" / "selection"
        hist.mkdir(parents=True)
        (hist / "2026-12-04.json").write_text(json.dumps({
            "as_of": "2026-12-04", "coverage": 1.0, "rows": [row]}),
            encoding="utf-8")
        assert _req(base + "/selection", follow=False)[0] == 302
        cookie = _login(base)
        status, body, _ = _req(base + "/selection", cookie=cookie)
        text = body.decode()
        assert status == 200 and "华胜天成" in text
        assert "盘前名单" in text and "盘中重算" in text
        assert "为什么选它" in text and "ret" in text
        status, body, _ = _req(base + "/selection?mode=intraday",
                               cookie=cookie)
        text = body.decode()
        assert "最新价" in text and "2026-12-08 13:00" in text
        status, body, _ = _req(base + "/selection?mode=close",
                               cookie=cookie)
        text = body.decode()
        assert "2026-12-07" in text and "2026-12-04" in text
        status, body, _ = _req(
            base + "/selection?mode=close&date=2026-12-04", cookie=cookie)
        assert status == 200 and "2026-12-04" in body.decode()
        assert _req(base + "/selection?date=abc", cookie=cookie)[0] == 400
        (srv.panel / "selection_windows.json").write_text(json.dumps({
            "windows": {"premarket": {"ok": False,
                                      "reason": "MEMFLOOR_ABORT",
                                      "rows": []}}}), encoding="utf-8")
        status, body, _ = _req(
            base + "/selection?mode=premarket", cookie=cookie)
        text = body.decode()
        assert status == 200 and "MEMFLOOR_ABORT" in text
        assert "华胜天成" not in text
    finally:
        srv.shutdown()


def test_builder_prompt_and_validate_endpoints(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        assert _req(base + "/api/v1/builder/prompt", follow=False)[0] == 401
        cookie = _login(base)
        status, body, _ = _req(
            base + "/api/v1/builder/prompt?kind=terms", cookie=cookie)
        payload = json.loads(body)
        assert status == 200 and payload["ok"] is True
        assert "size" in payload["system"]
        assert _req(base + "/api/v1/builder/prompt?kind=nope",
                    cookie=cookie)[0] == 400
        status, payload = _post_json(base + "/api/v1/builder/validate", {
            "kind": "terms",
            "payload": {"terms": [{"name": "size", "weight": -1}],
                        "top_k": 10, "rebalance_days": 5,
                        "weighting": "score"}}, cookie=cookie)
        assert status == 200 and payload["spec"]["portfolio"]["top_k"] == 10
        status, payload = _post_json(base + "/api/v1/builder/validate", {
            "kind": "terms",
            "payload": {"terms": [{"name": "made_up", "weight": 1}]}},
            cookie=cookie)
        assert status == 422 and payload["errors"]
        status, payload = _post_json(base + "/api/v1/builder/validate", {
            "kind": "factor",
            "payload": {"kind": "factor", "name": "x1",
                        "title": "t", "definition": "d",
                        "formula": "import os", "direction": "high"}},
            cookie=cookie)
        assert status == 422 and "formula_chars" in payload["errors"]
        status, payload = _post_json(base + "/api/v1/builder/validate", {
            "kind": "strategy",
            "payload": {"kind": "strategy", "name": "trend_1", "title": "t",
                        "definition": "d",
                        "rules": [{"when": "收盘>20日高", "action": "buy"}]}},
            cookie=cookie)
        assert status == 200 and payload["hypothesis"]["rules"]
    finally:
        srv.shutdown()


def test_llm_quota_is_per_cookie(tmp_path, monkeypatch):
    from tests.test_llm_draft import KEY, _Provider
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        srv.llm_rate = bg.Rate(1, 3600)
        cookie_a = _login(base)
        cookie_b = _login(base)
        assert cookie_a != cookie_b
        provider = _Provider([{"terms": [{"name": "size", "weight": -1}]}])
        monkeypatch.setenv("FINAGENT_LLM_API_KEY", KEY)
        monkeypatch.setenv("FINAGENT_LLM_BASE", provider.base)
        try:
            first = _post_json(base + "/api/v1/builder/llm", {"text": "小市值"},
                               cookie=cookie_a)[0]
            second = _post_json(base + "/api/v1/builder/llm", {"text": "小市值"},
                                cookie=cookie_a)[0]
            other = _post_json(base + "/api/v1/builder/llm", {"text": "小市值"},
                               cookie=cookie_b)[0]
            assert (first, second, other) == (200, 429, 200)
        finally:
            provider.close()
    finally:
        srv.shutdown()


def test_builder_page_is_manual_only(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        cookie = _login(base)
        body = _req(base + "/builder", cookie=cookie)[1].decode()
        assert "builder-form" in body
        for marker in ("byok-key", "byok-run", "hyp-run", "byok-base"):
            assert marker not in body
        assert "sk-" not in body
        settings = _req(base + "/settings", cookie=cookie)[1].decode()
        assert "set-key" in settings and "api.deepseek.com" in settings
    finally:
        srv.shutdown()


def test_settings_page_status_and_route_endpoint(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        assert _req(base + "/settings", follow=False)[0] == 302
        assert _req(base + "/api/v1/settings/status",
                    follow=False)[0] == 401
        assert _req(base + "/api/v1/route?q=x", follow=False)[0] == 401
        cookie = _login(base)
        status, body, _ = _req(base + "/settings", cookie=cookie)
        text = body.decode()
        assert status == 200
        for marker in ("set-key", "set-save", "set-clear", "set-test",
                       "set-operator", "set-tab"):
            assert marker in text
        assert "sk-" not in text
        status, body, _ = _req(base + "/api/v1/settings/status",
                               cookie=cookie)
        payload = json.loads(body)
        assert status == 200 and payload["byok"] is True
        assert isinstance(payload["operator_key"], bool)
        assert isinstance(payload["connect_src"], list)
        status, body, _ = _req(
            base + "/api/v1/route?q=" + urllib.parse.quote("生成一个策略"),
            cookie=cookie)
        assert json.loads(body)["route"] == "terms"
        status, body, _ = _req(
            base + "/api/v1/route?q=" + urllib.parse.quote("观察2 的 DSR"),
            cookie=cookie)
        assert json.loads(body)["route"] == "qa"
        page = _req(base + "/", cookie=cookie)[1].decode()
        assert "chat-form" in page and "帮我设计一个低波动小市值策略" in page
        assert "data-route-terms" in page and "data-store" in page
        assert "chat-artifacts-toggle" in page and "model-status" in page
        assert "chat-sessions" in page
        assert "/static/app.js" in page
        assert "byok-key" not in _req(base + "/builder", cookie=cookie)[1].decode()
    finally:
        srv.shutdown()


def _backtests_fixture(srv):
    (srv.panel / "backtests.json").write_text(json.dumps({
        "generated_at": "2026-12-09T00:00:00+00:00", "status": "ok",
        "runs": [{
            "id": "observing2_pilot_v2", "name": "observing2_pilot v2",
            "aliases": ["observing3_pilot"], "start": "2023-03-01",
            "end": "2024-06-28", "top_k": 20, "rebalance_days": 5,
            "metrics": {"total_return_pct": -35.81, "annual_return_pct": -28.26,
                        "sharpe_ratio": -1.236, "max_drawdown_pct": 41.83,
                        "annual_volatility_pct": 24.89, "total_trades": 165,
                        "win_rate_pct": 70.6},
            "equity": [["2023-03-01", 1.0], ["2023-06-01", 0.8],
                       ["2024-06-28", 0.64]],
            "benchmark": [["2023-03-01", 1.0], ["2023-06-01", 0.9],
                          ["2024-06-28", 0.78]],
            "monthly": {"2023-03": 0.01, "2023-04": -0.05},
            "trades": {"count": 165, "win_rate": 0.706, "turnover_daily": 0.018},
            "costs": {"commission": 0.00025, "slippage": 0.002},
            "caveats": ["T+1", "未含冲击成本"]}]}), encoding="utf-8")


def test_backtest_pages_and_chat(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        _builder_panel(srv)
        _backtests_fixture(srv)
        assert _req(base + "/backtests", follow=False)[0] == 302
        cookie = _login(base)
        status, body, _ = _req(base + "/backtests", cookie=cookie)
        text = body.decode()
        assert status == 200 and "observing2_pilot v2" in text
        assert "总收益" in text and "-35.81%" in text
        status, body, _ = _req(
            base + "/backtests/observing2_pilot_v2", cookie=cookie)
        text = body.decode()
        assert status == 200 and "<svg" in text and "-1.236" in text
        assert "月度收益" in text and "成本假设" in text
        assert _req(base + "/backtests/nope", cookie=cookie)[0] == 404
        req = urllib.request.Request(
            base + "/api/v1/ask",
            data=json.dumps({"q": "回测 observing2", "lang": "zh"}).encode(),
            headers={"Content-Type": "application/json",
                     "Cookie": f"{bg.COOKIE}={cookie}"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            payload = json.loads(r.read())
        assert "/backtests/observing2_pilot_v2" in payload["citations"][0]["href"]
        assert "-35.81%" in payload["answer"]
    finally:
        srv.shutdown()


def test_sessions_only_on_chat_between_chat_and_overview(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        cookie = _login(base)
        chat = _req(base + "/", cookie=cookie)[1].decode()
        at = chat.index('id="chat-sessions"')
        assert chat.index('href="/"') < at < chat.index('href="/overview"')
        overview = _req(base + "/overview", cookie=cookie)[1].decode()
        assert 'id="chat-sessions"' not in overview
        factors = _req(base + "/factors", cookie=cookie)[1].decode()
        assert 'id="chat-sessions"' not in factors
    finally:
        srv.shutdown()


def test_status_page_states_and_missing(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        cookie = _login(base)
        assert _req(base + "/status", follow=False)[0] == 302
        status, body, _ = _req(base + "/status", cookie=cookie)
        text = body.decode()
        assert status == 200 and "选股·盘前" in text and "缺失" in text
        (srv.panel / "selection_windows.json").write_text(json.dumps({
            "windows": {
                "premarket": {"ok": True, "as_of_data": "2026-12-08",
                              "generated_at": "2026-12-09T08:45:00+00:00"},
                "intraday": {"ok": False, "reason": "MEMFLOOR_ABORT",
                             "generated_at": "2026-12-09T13:00:00+00:00"}}}),
            encoding="utf-8")
        status, body, _ = _req(base + "/status", cookie=cookie)
        text = body.decode()
        assert "2026-12-08" in text and "DEFERRED" in text
    finally:
        srv.shutdown()


def test_factor_detail_usage_and_strategy_compare(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        (srv.panel / "factor_catalog.json").write_text(json.dumps({
            "status": "ok", "as_of": "2026-12-07",
            "factors": [{"name": "size", "state": "observing",
                         "direction": "low", "unit": "ratio",
                         "available_since": "2016-01-04",
                         "in_library": True, "in_registry": True,
                         "description": "小市值"}]}), encoding="utf-8")
        (srv.panel / "factor_usage.json").write_text(json.dumps({
            "status": "ok", "factors": {"size": [
                {"name": "s", "version": 1, "weight": -0.5,
                 "transform": "z"}]}}), encoding="utf-8")
        cookie = _login(base)
        status, body, _ = _req(base + "/factors", cookie=cookie)
        assert status == 200
        assert 'href="/factors/size"' in body.decode()
        status, body, _ = _req(base + "/factors/size", cookie=cookie)
        text = body.decode()
        assert status == 200 and "小市值" in text and "s v1" in text
        assert _req(base + "/factors/nope", cookie=cookie)[0] == 404
        status, body, _ = _req(base + "/strategies/s/compare", cookie=cookie)
        text = body.decode()
        assert status == 200 and "版本对比" in text
        assert "仅一个版本" in text
        detail = _req(base + "/strategies/s/1", cookie=cookie)[1].decode()
        assert "/strategies/s/compare" in detail
    finally:
        srv.shutdown()


def test_realtime_page_shows_breadth(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        (srv.panel / "realtime.json").write_text(json.dumps({
            "as_of": "2026-12-08T13:05:00", "status": "ok",
            "counts": {"emitted": 0, "folded": 12, "suppressed": 1},
            "breadth": {"codes": 3000, "up": 1800, "down": 1100, "flat": 100,
                        "median_change": 0.004, "limit_up": 30,
                        "limit_down": 5,
                        "top_gainers": [{"symbol": "600000", "name": "浦发银行",
                                         "change": 0.086}],
                        "top_losers": [{"symbol": "000001", "name": "平安银行",
                                        "change": -0.052}]},
            "recent": []}), encoding="utf-8")
        cookie = _login(base)
        status, body, _ = _req(base + "/realtime", cookie=cookie)
        text = body.decode()
        assert status == 200
        assert "上涨家数" in text and "1800" in text
        assert "领涨" in text and "浦发银行" in text
        assert "/static/realtime.js" in text
    finally:
        srv.shutdown()


def test_method_page_and_chat_intent(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        assert _req(base + "/method", follow=False)[0] == 302
        cookie = _login(base)
        status, body, _ = _req(base + "/method", cookie=cookie)
        text = body.decode()
        assert status == 200 and "120 个交易日" in text
        assert "5000" in text and "21:25" in text
        about = _req(base + "/about", cookie=cookie)[1].decode()
        assert 'href="/method"' in about
        req = urllib.request.Request(
            base + "/api/v1/ask",
            data=json.dumps({"q": "选股是怎么选的", "lang": "zh"}).encode(),
            headers={"Content-Type": "application/json",
                     "Cookie": f"{bg.COOKIE}={cookie}"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            payload = json.loads(r.read())
        assert payload["citations"][0]["href"] == "/method"
        assert "120" in payload["answer"]
    finally:
        srv.shutdown()


def test_agents_page_and_chat_intent(tmp_path):
    srv, base, code = _server(tmp_path, None)
    try:
        (srv.panel / "agents.json").write_text(json.dumps({
            "generated_at": "2026-12-09T04:00:00+00:00",
            "as_of": "2026-12-09",
            "accounts": [{"name": "agent_paper", "mode": "paper_agent",
                          "enabled": True}],
            "teams": [{"wave": "wave1", "role": "risk_officer",
                       "llm": False, "authority": ["risk_veto"],
                       "critical": True}],
            "sync": [{"trade_date": "2026-12-09", "sync": "midday",
                      "total": 3, "done": 3,
                      "last": "2026-12-09T04:05:10+00:00"}],
            "trail": {"trade_date": "2026-12-09", "sync": "midday",
                      "steps": [
                          {"step": 1, "agent": "portfolio_manager",
                           "type": "DecisionProposal",
                           "summary": "BUY 600000 x100",
                           "summary_parts": {
                               "kind": "decision", "side": "BUY",
                               "symbol": "600000", "quantity": 100},
                           "status": "done"},
                          {"step": 2, "agent": "risk_officer",
                           "type": "RiskVerdict",
                           "summary": "approve (9 checks, 0 failed)",
                           "summary_parts": {
                               "kind": "verdict", "verdict": "approve",
                               "checks": 9, "failed": 0},
                           "status": "done"}]},
            "decisions": [{"account": "agent_paper", "symbol": "600000",
                           "intent": "BUY", "confidence": 0.58,
                           "stage": "decide"}],
            "artifacts": {"counts": {"RiskVerdict": 12}, "latest": []},
            "lessons": {"count": 3, "by_status": {"candidate": 3},
                        "latest": []},
            "orders": {"count": 20,
                       "status_counts": {"REJECTED": 20}}}))
        status, _, headers = _get(base + "/agents", redirect=False)
        assert status == 302
        status, _, headers = _req(
            base + "/login", method="POST", data=f"invite={code}".encode(),
            follow=False)
        assert status == 302
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        status, body, _ = _get(base + "/agents", cookie=cookie)
        assert status == 200
        text = body.decode("utf-8")
        for needle in ("风控官", "第一波", "盘中", "决策提案",
                       "买入 600000 ×100 股", "通过（9 项检查，0 项失败）",
                       "已拒绝", "3/3", "影子/纸面",
                       "title=\"risk_officer\"", "title=\"wave1\"",
                       "title=\"midday\"", "title=\"DecisionProposal\"",
                       "title=\"REJECTED\"", "workflow-steps",
                       "/paper/agent_paper"):
            assert needle in text, needle
        for raw in ("ok=True note=", "approve (9 checks, 0 failed)",
                    "BUY 600000 x100", ">shadow<", ">Agent<", ">LLM<"):
            assert raw not in text, raw
        status, english, _ = _get(base + "/agents?lang=en", cookie=cookie)
        assert status == 200
        english = english.decode("utf-8")
        for needle in ("Agent team", "Risk officer", "Decision proposal",
                       "is not a fill"):
            assert needle in english, needle
        req = urllib.request.Request(
            base + "/api/v1/ask",
            data=json.dumps({"q": "多agent 为什么买", "lang": "zh"}).encode(),
            headers={"Content-Type": "application/json",
                     "Cookie": f"{bg.COOKIE}={cookie}"},
            method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            payload = json.loads(r.read())
        assert payload["ok"] is True
        assert "/agents" in json.dumps(payload["citations"], ensure_ascii=False)
        assert "已拒绝" in payload["answer"]
        assert "REJECTED" in payload["answer"]
        assert "买入 600000 ×100 股" in payload["answer"]
        assert "midday" not in payload["answer"]
        assert "done=" not in payload["answer"]
        assert "BUY 600000" not in payload["answer"]
    finally:
        srv.shutdown()


def test_platform_bearer_falls_back_to_cookie(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite",
            follow=False)
        assert status == 302
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        data = json.dumps({"q": "acct NAV", "lang": "zh"}).encode()
        status, body, _ = _req(base + "/api/v1/ask", cookie=cookie,
                               key="platform-token", method="POST", data=data)
        assert status == 200, body
        assert json.loads(body)["ok"] is True
        status, body, _ = _req(base + "/api/v1/ask",
                               key="platform-token", method="POST", data=data)
        assert status == 401
        status, body, _ = _req(base + "/api/v1/ask", cookie=cookie,
                               key="fak_wrong", method="POST", data=data)
        assert status == 401
    finally:
        srv.shutdown()


def test_realtime_session_uses_market_clock():
    assert bg._realtime_session(
        3, now=datetime(2026, 12, 9, 10, 0)) == "trading"
    assert bg._realtime_session(
        30, now=datetime(2026, 12, 9, 10, 0)) == "stalled"
    assert bg._realtime_session(
        None, now=datetime(2026, 12, 9, 10, 0)) == "stalled"
    assert bg._realtime_session(
        3, now=datetime(2026, 12, 9, 12, 44)) == "paused"
    assert bg._realtime_session(
        3, now=datetime(2026, 12, 9, 20, 44)) == "closed"
    assert bg._realtime_session(
        3, now=datetime(2026, 12, 12, 10, 0)) == "not_trading"
    assert bg._realtime_session(
        3, now=datetime(2026, 12, 9, 9, 0)) == "not_trading"


def test_realtime_page_closed_shows_snapshot_note(tmp_path, monkeypatch):
    srv, base, key = _api_server(tmp_path)
    try:
        (srv.panel / "realtime.json").write_text(json.dumps({
            "as_of": "2026-12-09T14:55:02", "status": "ok",
            "counts": {"emitted": 1, "folded": 60, "suppressed": 1},
            "recent": []}), encoding="utf-8")
        monkeypatch.setattr(
            bg, "_market_now", lambda: datetime(2026, 12, 9, 20, 44))
        cookie = _login(base)
        status, body, _ = _req(base + "/realtime", cookie=cookie)
        text = body.decode()
        assert status == 200
        assert "实时监控" in text
        assert "已收盘" in text
        assert "最后扫描快照" in text and "14:55:02" in text
        assert "不会自动刷新" in text
        assert "盘中监控" not in text
        assert "交易时段每 60 秒自动刷新" not in text
        assert "status=" not in text and "session=" not in text
    finally:
        srv.shutdown()


def test_realtime_page_trading_keeps_auto_refresh(tmp_path, monkeypatch):
    srv, base, key = _api_server(tmp_path)
    try:
        (srv.panel / "realtime.json").write_text(json.dumps({
            "as_of": "2026-12-09T09:58:00", "status": "ok",
            "counts": {"emitted": 0, "folded": 1, "suppressed": 0},
            "recent": []}), encoding="utf-8")
        monkeypatch.setattr(
            bg, "_market_now", lambda: datetime(2026, 12, 9, 10, 0))
        cookie = _login(base)
        status, body, _ = _req(base + "/realtime", cookie=cookie)
        text = body.decode()
        assert status == 200
        assert "交易中" in text
        assert "交易时段每 60 秒自动刷新" in text
        assert "页面显示最后扫描快照" not in text
        assert "不会自动刷新" not in text
    finally:
        srv.shutdown()


def test_age_naive_uses_market_clock(monkeypatch):
    monkeypatch.setattr(
        bg, "_market_now", lambda: datetime(2026, 12, 9, 20, 44))
    assert bg._age("zh", "2026-12-09T14:55:02") == "5 小时"
    assert bg._age("en", "2026-12-09T14:55:02") == "5 h"
    assert bg._age("zh", "2026-12-09T21:00:00") == "—"
    assert bg._age("zh", "") == "—"


def test_api_strategy_compare_is_json_404(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        status, body, _ = _req(
            base + "/api/v1/strategies/s/compare", key=key)
        assert status == 404
        assert json.loads(body)["error"] == "strategy_compare_not_supported"
    finally:
        srv.shutdown()


def test_cookie_post_with_cross_site_origin_is_rejected(tmp_path):
    srv, base, key = _api_server(tmp_path)
    try:
        cookie = _login(base)
        data = json.dumps({"q": "acct NAV", "lang": "zh"}).encode()
        req = urllib.request.Request(
            base + "/api/v1/ask", data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Cookie", f"{bg.COOKIE}={cookie}")
        req.add_header("Origin", "https://evil.example")
        req.add_header("Host", urllib.parse.urlsplit(base).netloc)
        try:
            urllib.request.urlopen(req, timeout=3)
            raise AssertionError("cross-site origin accepted")
        except urllib.error.HTTPError as e:
            assert e.code == 403
            assert b"csrf_required" in e.read()
        req2 = urllib.request.Request(
            base + "/api/v1/ask", data=data, method="POST")
        req2.add_header("Content-Type", "application/json")
        req2.add_header("Cookie", f"{bg.COOKIE}={cookie}")
        req2.add_header("Origin", base)
        with urllib.request.urlopen(req2, timeout=3) as r:
            assert r.status == 200
    finally:
        srv.shutdown()


def test_llm_daily_cap_resets_on_market_date(monkeypatch):
    from types import SimpleNamespace
    server = SimpleNamespace(llm_daily_cap=1, llm_calls=1,
                             llm_day="2026-12-08")
    fake = SimpleNamespace(server=server)
    monkeypatch.setattr(
        bg, "_market_now", lambda: datetime(2026, 12, 9, 10, 0))
    assert bg.Handler._llm_take(fake) is True
    assert server.llm_calls == 1 and server.llm_day == "2026-12-09"
    assert bg.Handler._llm_take(fake) is False


def test_selection_dates_accepts_bundle_layout(tmp_path):
    panel = tmp_path / "app" / "panel"
    panel.mkdir(parents=True)
    sel = panel.parent / "selection"
    sel.mkdir(parents=True)
    (sel / "2026-12-07.json").write_text("{}", encoding="utf-8")
    assert bg._selection_dates(panel) == ["2026-12-07"]


def test_strategy_spec_diff_rows_are_field_level():
    rows = bg._spec_diff_rows(
        {"score": {"terms": [{"factor": "ret", "weight": 1.0}]}},
        {"score": {"terms": [{"factor": "ret", "weight": 2.0}]}})
    assert any(row[0] == "score.terms" for row in rows)


def test_workflow_page_is_read_only(tmp_path):
    srv, base, code = _server(tmp_path, None)
    try:
        (srv.panel / "agents.json").write_text(json.dumps({
            "as_of": "2026-12-09", "generated_at": "x",
            "teams": [], "sync": [], "decisions": [], "artifacts": {},
            "lessons": {}, "orders": {},
            "trail": {"trade_date": "2026-12-09", "sync": "close",
                      "steps": [{"step": 0, "agent": "settlement_officer",
                                 "type": "Reconciliation",
                                 "summary": "ok=True note=",
                                 "summary_parts": {"kind": "report",
                                                   "ok": True, "note": ""},
                                 "status": "done"}]}}))
        status, _, _ = _get(base + "/workflow", redirect=False)
        assert status == 302
        status, _, headers = _req(
            base + "/login", method="POST", data=b"invite=invite-one",
            follow=False)
        cookie = headers["Set-Cookie"].split(";")[0].split("=", 1)[1]
        status, body, _ = _get(base + "/workflow", cookie=cookie)
        assert status == 200
        text = body.decode()
        assert "工作流与约束审计" in text and "T+1" in text
        assert "workflow-steps" in text
        assert _req(base + "/workflow", method="POST", cookie=cookie)[0] == 405
    finally:
        srv.shutdown()
