# -*- coding: utf-8 -*-
"""UI kit is presentation-only, bilingual, escaped, and CDN-free."""
from __future__ import annotations

from src.research import ui_kit, ui_presenters


def test_language_precedence_and_accept_language():
    assert ui_kit.pick_lang("en", "zh", "zh-CN") == "en"
    assert ui_kit.pick_lang(None, "en", "zh-CN") == "en"
    assert ui_kit.pick_lang(None, None, "en-US,en;q=0.9,zh;q=0.8") == "en"
    assert ui_kit.pick_lang(None, None, "zh-Hans-CN,zh;q=0.9,en;q=0.8") == "zh"
    assert ui_kit.pick_lang(None, None, "fr-FR,en;q=0.9,zh;q=0.1") == "en"
    assert ui_kit.pick_lang(None, None, "en;q=0,zh;q=0.5") == "zh"
    assert ui_kit.pick_lang(None, None, "garbage") == "zh"
    assert ui_kit.pick_lang("xx", "xx", "xx") == "zh"


def test_strings_have_key_parity_and_status_labels():
    for key, pair in ui_kit.STRINGS.items():
        assert set(pair) == {"zh", "en"}, key
    assert ui_kit.status_label("zh", "fail") == "失败"
    assert ui_kit.status_label("en", "skipped") == "Skipped"
    assert ui_kit.status_label("en", "WEAK_PASS") == "Weak pass"
    assert ui_kit.status_label("zh", "WEAK_PASS") == "弱通过"


def test_table_escapes_and_marks_columns():
    html = ui_kit.table("zh", ["名称", "<script>"], [
        ["<script>alert(1)</script>", 1.23456],
    ], caption="cap", numeric=(1,))
    assert "&lt;script&gt;" in html.value
    assert "<script>" not in html.value
    assert 'scope="col"' in html.value
    assert "table-wrap" in html.value
    assert 'class="num"' in html.value
    assert "1.2346" in html.value


def test_badge_and_bool_badge_have_text_not_only_color():
    fail = ui_kit.badge("en", "fail").value
    pending = ui_kit.badge("zh", "pending").value
    yes = ui_kit.bool_badge("en", True).value
    assert "badge-bad" in fail and "Fail" in fail
    assert "badge-warn" in pending and "待运行" in pending
    assert "Yes" in yes


def test_page_has_lang_skip_nav_footer_and_language_switch():
    page = ui_kit.page("en", "Overview", "<p>body</p>", current="overview",
                       next_path="/factors?state=dead")
    assert '<html lang="en">' in page
    assert 'class="skip-link"' in page
    assert 'aria-current="page"' in page
    assert "/lang/zh?next=%2Ffactors%3Fstate%3Ddead" in page
    assert "Research only" in page
    assert "<script" not in page
    assert "style=" not in page


def test_login_page_contains_invite_and_language_switch():
    page = ui_kit.login_page("zh", error=ui_kit.tr("zh", "login.error"))
    assert 'name="invite"' in page
    assert "邀请码" in page
    assert "/lang/en?next=%2Flogin" in page
    assert "style=" not in page


def test_css_is_self_contained_and_responsive():
    css = ui_kit.CSS
    assert "style=" not in css
    assert "http" not in css.lower()
    assert "@import" not in css
    assert "@media" in css
    assert "prefers-reduced-motion" in css
    assert "table-wrap" in css
    assert ".app::before" in css and "width:248px" in css
    assert ".app::before{display:none}" in css
    assert "overflow-y:auto" in css and "scrollbar-width:thin" in css
    assert ".sidebar-foot{margin-top:auto;flex:0 0 auto" in css
    assert ".sidebar .nav a,.sidebar .nav-group-label,.session-list{flex:0 0 auto}" in css
    assert "--primary" in css
    assert "table.data .num{text-align:right" in css
    assert "table.data .num{text-align:left" not in css
    num_rule = css.split("table.data .num{", 1)[1].split("}", 1)[0]
    assert "font-family:inherit" in num_rule
    assert "var(--font-mono)" not in num_rule


def test_chat_page_and_js_are_same_origin_and_safe():
    page = ui_kit.chat_page("zh")
    assert 'id="chat-form"' in page
    assert 'id="chat-thread"' in page
    assert "/static/app.js" in page
    assert "观察2 的 DSR/PBO" in page
    assert 'id="chat-artifacts-toggle"' in page
    assert 'id="model-status"' in page
    assert 'id="chat-sessions"' in page
    assert "data-sessions=" in page
    assert page.count("nav-group-label") == 4
    assert (page.index('>工作台</span>') < page.index('>研究</span>')
            < page.index('>交易</span>') < page.index('>系统</span>'))
    assert 'id="slash-menu"' in page
    sessions_at = page.index('id="chat-sessions"')
    assert page.index('href="/"') < sessions_at
    assert sessions_at < page.index('href="/overview"')
    assert "<script src=\"/static/app.js\" defer></script>" in page
    js = ui_kit.APP_JS
    assert "innerHTML" not in js
    assert "eval(" not in js
    assert "http" not in js.lower()
    assert "localStorage" in js
    assert "textContent" in js
    assert "finagent_sessions_v1" in js
    assert "finagent_chat_v1" in js
    assert "data-artifact" in js
    assert "/api/v1/settings/status" in js
    assert "copy-button" in js
    assert "slashCommands" in js and "slash-menu" in js
    assert "ArrowDown" in js and "aria-selected" in js
    assert "isEmpty(active)" in js
    assert "emptySession" in js
    assert "session-more" in js
    assert "session-menu" in js
    assert "session-rename" in js
    assert "titleAuto" in js
    assert "removeSession" in js
    assert "remember(entry, sid)" in js
    assert "删除这个会话？" in page
    assert "document.body.appendChild(menu)" in js
    assert "getBoundingClientRect" in js
    assert "session-new" in js
    assert ".session-list button{" not in ui_kit.CSS
    assert ".session-new{" in ui_kit.CSS


def test_presenters_empty_catalog_does_not_fabricate_zero():
    headers, rows = ui_presenters.factor_rows({}, "zh")
    assert headers and rows == []
    headers, rows = ui_presenters.strategy_rows({}, "en")
    assert headers and rows == []
    _, rows = ui_presenters.paper_rows({}, "zh")
    assert rows == []
    assert ui_presenters.check_summary(None) == ""


def test_selection_and_forecast_rows_carry_names_and_align_headers():
    sel = {"rows": [{"symbol": "600410", "name": "", "score": 10.2,
                     "close": 28.49, "industry": "计算机"}]}
    rows = ui_presenters.selection_rows(sel, names={"600410": "华胜天成"})
    assert rows[0][2] == "华胜天成"
    fc = {"top": [{"symbol": "002771", "direction": "up", "p_up": 0.9,
                   "q50": 0.007}]}
    rows = ui_presenters.forecast_rows(fc, names={"002771": "真视通"})
    assert rows[0][2] == "真视通"
    rows = ui_presenters.forecast_rows(fc)
    assert rows[0][2] is None          # never invented
    html = ui_kit.table("zh", ["排名", "名称", "分数"], [[1, "A", 2.5]],
                        numeric=(0, 2)).value
    assert html.count('scope="col" class="num"') == 2
    assert '<th scope="col">名称</th>' in html


def test_term_translates_known_values_and_keeps_unknown():
    assert ui_kit.term("zh", "percent") == "百分比（percent）"
    assert ui_kit.term("zh", "not_latest_version") == "非最新版本（not_latest_version）"
    assert ui_kit.term("zh", "no_positions") == "无持仓（no_positions）"
    assert ui_kit.term("zh", "some_new_flag") == "some_new_flag"
    assert ui_kit.term("zh", None) is None
    assert ui_kit.term("en", "percent") == "percent"


def test_presenters_translate_units_directions_flags_block():
    cat = {"factors": [{"name": "size", "state": "observing",
                        "direction": "low", "unit": "percent",
                        "available_since": "x", "in_library": True,
                        "in_registry": True, "description": "d"}]}
    _, rows = ui_presenters.factor_rows(cat, "zh")
    assert rows[0][2] == "低（low）" and rows[0][3] == "百分比（percent）"
    _, rows = ui_presenters.factor_rows(cat, "en")
    assert rows[0][2] == "low" and rows[0][3] == "percent"

    strat = {"strategies": [{"name": "s", "versions": [{
        "name": "s", "version": 2, "latest": True, "state": "validated",
        "verdict": "WEAK_PASS", "paper_ready": False,
        "paper_block_reason": "protocol_hash_mismatch", "metrics": {}}]}]}
    _, rows = ui_presenters.strategy_rows(strat, "zh")
    assert rows[0][-1] == "协议哈希不一致（protocol_hash_mismatch）"

    paper = {"accounts": {"a": {"as_of": "x", "nav": 1, "cash": 1,
                                "counts": {"positions": 0},
                                "risk": {"flags": ["no_positions"]}}}}
    _, rows = ui_presenters.paper_rows(paper, "zh")
    assert rows[0][-1] == "无持仓（no_positions）"

    fc = {"top": [{"symbol": "600410", "direction": "up", "p_up": 0.9,
                   "q50": 0.0}]}
    rows = ui_presenters.forecast_rows(fc, lang="zh")
    assert rows[0][3] == "上涨（up）"
    rows = ui_presenters.forecast_rows(fc, lang="en")
    assert rows[0][3] == "up"


def test_metric_gate_and_detail_labels():
    assert ui_kit.metric("zh", "DSR") == "紧缩夏普比率（DSR）"
    assert ui_kit.metric("zh", "Sharpe") == "夏普比率（Sharpe）"
    assert ui_kit.metric("en", "DSR") == "DSR"
    assert ui_kit.metric("zh", "UNKNOWN") == "UNKNOWN"
    assert ui_kit.gate_label("zh", "dsr") == "紧缩夏普比率（dsr）"
    assert ui_kit.gate_label("zh", "term_coverage:size") == "项覆盖率（term_coverage）：size"
    assert ui_kit.gate_label("zh", "new_gate") == "new_gate"
    assert ui_kit.gate_label("en", "dsr") == "dsr"
    assert ui_kit.term("zh", "NAV") == "净值（NAV）"
    assert ui_kit.term("zh", "filled") == "已成交（filled）"
    assert ui_kit.term("zh", "realized_unrealized_by_industry") == "已实现+未实现（按行业）（realized_unrealized_by_industry）"


def test_digest_text_and_summary_are_chinese():
    d = ui_presenters.digest_text
    assert d("zh", "per-account audit + attribution present") == "逐账户审计与归因齐全"
    assert d("zh", "attribution present or explicitly empty") == "归因存在或显式为空"
    assert d("zh", "no eligible strategy (valid state)") == "没有合格策略（合法状态）"
    assert d("zh", "stale risk_gate artifact: 3d") == "risk_gate 产物过期：3 天"
    assert "注意" in d("zh", "逐账户；warn>=80% fail>=95%")
    assert "仅记录" in d("zh", "record-only")
    assert d("zh", "some_unknown_detail") == "some_unknown_detail"
    assert d("en", "warn") == "warn"
    s = ui_presenters.check_summary(
        {"failed_accounts": ["a"], "status": "fail",
         "reason": "future_dates_missing", "gap_trading_days": 3}, "zh")
    assert "失败账户=a" in s and "状态=失败" in s
    assert "未来交易日未到（future_dates_missing）" in s
    assert "公告滞后交易日=3" in s
    assert "status=fail" in ui_presenters.check_summary({"status": "fail"}, "en")


def test_metric_headers_are_chinese_in_zh():
    assert "DSR" in ui_kit.tr("zh", "th.dsr")
    assert "紧缩夏普比率" in ui_kit.tr("zh", "th.dsr")
    assert "回测过拟合概率" in ui_kit.tr("zh", "th.pbo")
    assert "秩信息系数" in ui_kit.tr("zh", "th.rank_ic")
    assert "赫芬达尔指数" in ui_kit.tr("zh", "th.hhi")
    assert "前五大权重" in ui_kit.tr("zh", "th.top5")
    assert "风险价值" in ui_kit.tr("zh", "th.var95")
    assert ui_kit.tr("en", "th.dsr") == "DSR"


def test_builder_is_manual_only_and_settings_holds_byok():
    page = ui_kit.builder_page("zh", [{"name": "size", "state": "observing",
                                      "direction": "low"}])
    assert "builder-form" in page
    for marker in ("byok-key", "byok-run", "hyp-run", "byok-status"):
        assert marker not in page
    settings = ui_kit.settings_page("zh")
    for marker in ("set-key", "set-save", "set-clear", "set-test",
                   "set-operator", "set-tab"):
        assert marker in settings
    js = ui_kit.SETTINGS_JS
    assert "sessionStorage" in js and "chat/completions" in js
    assert "localStorage" not in js
    assert "FINAGENT_LLM_API_KEY" not in js and "FINAGENT_LLM_API_KEY" not in settings


def test_forecast_probability_bounds_and_saturation():
    assert ui_presenters.fmt_prob(0.9997) == ">99.9%"
    assert ui_presenters.fmt_prob(0.0002) == "<0.1%"
    assert ui_presenters.fmt_prob(0.973) == "97.3%"
    rows = [{"p_up": 1.0}] * 15 + [{"p_up": 0.5}] * 5
    assert ui_presenters.forecast_saturation(rows) == (15, 20)
    rows = [{"p_up": 1.0}] * 5 + [{"p_up": 0.5}] * 15
    assert ui_presenters.forecast_saturation(rows) == (5, 20)


def test_agent_terms_labels_and_summaries():
    assert ui_kit.agent_name("zh", "role", "risk_officer") == "风控官"
    assert ui_kit.agent_name("en", "role", "risk_officer") == "Risk officer"
    assert ui_kit.agent_label("zh", "role", "risk_officer") == \
        "风控官（risk_officer）"
    assert ui_kit.agent_label("en", "role", "risk_officer") == "Risk officer"
    assert ui_kit.agent_label("zh", "role", "unknown_role") == "unknown_role"
    assert ui_kit.status_label("zh", "done") == "已完成"
    assert ui_kit.status_label("zh", "FILLED") == "已成交"
    assert ui_kit.agent_summary("zh", {
        "kind": "decision", "side": "BUY", "symbol": "600000",
        "quantity": 100}) == "买入 600000 ×100 股"
    assert ui_kit.agent_summary("zh", {
        "kind": "critique", "objections": 3, "objection": True}) == "异议 3 项"
    assert ui_kit.agent_summary("zh", {
        "kind": "critique", "objections": 0, "objection": False}) == "无异议"
    assert ui_kit.agent_summary("zh", {
        "kind": "verdict", "verdict": "approve", "checks": 9,
        "failed": 0}) == "通过（9 项检查，0 项失败）"
    assert ui_kit.agent_summary("zh", {
        "kind": "execution", "success": True, "reason": "risk_veto"}) == \
        "成功：是；原因：风控否决"
    assert ui_kit.agent_summary("zh", {
        "kind": "report", "ok": True, "note": ""}) == "正常；备注：无"
    assert ui_kit.agent_summary("zh", {
        "kind": "strategy", "active": False, "strategy_kind": "candidate"}) \
        == "已启用：否；类型：候选"
    assert ui_kit.agent_summary("en", {"kind": "decision"}, "BUY 1 x2") == \
        "BUY 1 x2"
    assert ui_kit.agent_summary("zh", None, "legacy") == "legacy"
    assert ui_kit.agent_summary("zh", {"kind": "unknown"}, "fallback") == \
        "fallback"


def test_agent_label_unknown_value_is_escaped_by_table():
    html = ui_kit.table("zh", ["角色"], [
        [ui_kit.agent_label("zh", "role", "<script>")]]).value
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_agent_cell_keeps_raw_in_title_and_hides_it_from_badge():
    cell = ui_kit.agent_cell("zh", "role", "risk_officer").value
    assert ">风控官<" in cell
    assert 'title="risk_officer"' in cell
    assert "risk_officer<" not in cell
    join = ui_kit.agent_join("zh", "authority",
                             ["risk_veto", "report"]).value
    assert "风控否决" in join and "报告" in join
    assert 'title="risk_veto"' in join
    plain = ui_kit.badge("zh", "REJECTED", show_raw=False).value
    assert "已拒绝" in plain and "<code>" not in plain
    with_raw = ui_kit.badge("zh", "REJECTED").value
    assert "<code>REJECTED</code>" in with_raw


def test_realtime_rule_terms_are_translated():
    assert ui_kit.term("zh", "volume_spike") == "量能异动（volume_spike）"
    assert ui_kit.term("zh", "limit_seal") == "涨停封板（limit_seal）"
    assert ui_kit.term("zh", "unknown_rule") == "unknown_rule"


def test_nav_exposes_builder_and_method_and_builder_workflow():
    keys = [item[0] for item in ui_kit.NAV]
    assert "builder" in keys and "method" in keys
    page = ui_kit.builder_page("zh", [])
    assert "workflow-steps" in page
    assert "因子" in page and "基准" in page


def test_chat_page_states_catalog_snapshot():
    page = ui_kit.chat_page("zh")
    assert "catalog 快照" in page
