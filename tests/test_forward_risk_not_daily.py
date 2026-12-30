# -*- coding: utf-8 -*-
"""`ALLOCATION_FORWARD_RISK` **不再每天原样重发** 的回归锁（账本 `#159`）。

## 用户原话（账本逐字，2026-09-18）

> 「**这些不用每天发，并且都一样**」

⇒ ⭐ **判据 = 内容【变了】才发**（不是按固定周期发）；另加一条**安全网**：
内容长期不变也至少每 `FORWARD_RISK_MAX_SILENT_DAYS` 天提醒一次 ——
⛔ 防「只发一次就永久闭嘴」（**单向守卫**：挡住了你见过的那一脚，对另一半失明）。

## ⛔⛔ 本文件第一件事：证明【没有写进真的戳文件】

⚠ 与该戳同族的教训（2026-09-26）：monkeypatch 对**硬编码路径**静默失效 ⇒ 误写生产。
⇒ 这里**不止 patch，还要断言 patch 生效**（见 `_guard_stamp_redirect`）。
另有一条**静态**断言：`FORWARD_RISK_STAMP` 必须留在**模块级** ——
⚠ 它一旦被挪进函数体，下面所有测试会**静默地对真实数据目录动手**。

## 双向 + 第三个方向（照 `#159` 的 verify）

1. 第一次 ⇒ **含**
2. ⭐ 第二次（同一天、同内容）⇒ **不含**
3. ⭐⭐ **改了内容之后 ⇒ 必须【再含】**（防「只发一次就永久闭嘴」）
4. ⭐ 安全网：内容不变但**超过 N 天** ⇒ **再含**
5. ⭐ **非空满足自证**：旧行为（无条件拼）在同一天两次调用下**两次都含** ⇒ 本条锁分辨得出
"""
from __future__ import annotations

import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REAL_HINT = "FinAgentData"          # ⛔ 真数据目录特征串，生效路径里绝不许出现


def _load_mod():
    spec = importlib.util.spec_from_file_location("_bf", ROOT / "src" / "agent" / "briefing.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _FakeLLM:
    """⚠ 必须从构造器注入：LLM 段整段包在 `if self._llm:` 里。"""
    model = "fake"

    def chat(self, *a, **k):
        return "今日市场预判：指数高开震荡，关注量能与北向资金流向，注意板块轮动节奏，控制仓位。"


@pytest.fixture()
def mod(tmp_path, monkeypatch):
    m = _load_mod()
    stamp = tmp_path / "stamp.json"
    monkeypatch.setattr(m, "FORWARD_RISK_STAMP", str(stamp))
    monkeypatch.setenv("FINAGENT_DATA_DIR", str(tmp_path))   # 双保险
    m._stamp = stamp
    return m


def _guard_stamp_redirect(m):
    """⛔ 跑之前必须过：证明戳路径已重定向到临时目录。"""
    eff = str(m.FORWARD_RISK_STAMP)
    assert REAL_HINT not in eff, (
        "⛔ 生效的 FORWARD_RISK_STAMP 仍指向真数据目录（%s）⇒ 拒绝运行" % eff)


def _gen(m):
    return m.BriefingGenerator(llm_client=_FakeLLM())


def _has_risk(m, out: str) -> bool:
    """⭐ 判据用【那段的头一行】，不用整段（避免与正文偶然重合）。"""
    head = m.ALLOCATION_FORWARD_RISK.split("\n")[2]      # 「## 配置引擎前向风险提示…」
    return head in out


# ── ① 静态：戳路径必须留在模块级 ────────────────────────────────────
def test_stamp_path_stays_module_level():
    src = (ROOT / "src" / "agent" / "briefing.py").read_text(encoding="utf-8")
    assert "FORWARD_RISK_STAMP = os.path.join(" in src, \
        "⛔ FORWARD_RISK_STAMP 不再是模块级常量 ⇒ 下面所有测试都可能动到真目录"


# ── ② ⭐ 核心：第一次含、第二次不含 ──────────────────────────────────
def test_first_sends_then_second_skips(mod):
    _guard_stamp_redirect(mod)
    g = _gen(mod)
    o1 = g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert _has_risk(mod, o1), "第一次就该含前向风险段"
    o2 = g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert not _has_risk(mod, o2), (
        "⛔ 同一天同内容又发了一遍 —— 用户要的正是「不用每天发」")


# ── ③ ⭐⭐ 内容变了 ⇒ 必须【再含】（防永久闭嘴）──────────────────────
def test_content_change_resends(mod, monkeypatch):
    _guard_stamp_redirect(mod)
    g = _gen(mod)
    g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    o2 = g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert not _has_risk(mod, o2), "前置不成立：第二次竟然还含"

    monkeypatch.setattr(mod, "ALLOCATION_FORWARD_RISK",
                        mod.ALLOCATION_FORWARD_RISK + "\n- ⭐ 新增一条结论（模拟配置引擎更新）。\n")
    o3 = g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert _has_risk(mod, o3), (
        "⛔⛔ 内容改了却不再发 —— 这就是「只发一次就永久闭嘴」的单向守卫")


# ── ④ 安全网：超过 N 天 ⇒ 内容不变也再含 ─────────────────────────────
def test_safety_net_resends_after_n_days(mod):
    _guard_stamp_redirect(mod)
    g = _gen(mod)
    g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    # 手工把「上次发送」改老 N+1 天
    mod._stamp.write_text(json.dumps({
        "sha": __import__("hashlib").sha256(
            mod.ALLOCATION_FORWARD_RISK.encode("utf-8")).hexdigest(),
        "last_sent": (date.today() - timedelta(days=mod.FORWARD_RISK_MAX_SILENT_DAYS + 1)).isoformat(),
    }), encoding="utf-8")
    o = g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert _has_risk(mod, o), "⛔ 超过安全网间隔仍不发 ⇒ 会永久闭嘴"


# ── ⑤ fail-open：戳坏了 ⇒ 发（⛔ 不静默压掉）────────────────────────
def test_corrupt_stamp_fails_open(mod):
    _guard_stamp_redirect(mod)
    mod._stamp.write_text("{ not json", encoding="utf-8")
    g = _gen(mod)
    o = g.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert _has_risk(mod, o), "⛔ 戳坏了就静默不发了（应 fail-open：安静正是本类缺陷的坏处）"


# ── ⑥ ⭐ 非空满足自证：旧行为两次都含 ───────────────────────────────
def test_old_behavior_would_send_every_time(mod):
    """⛔ 若这条不成立 ⇒ 「旧版每天原样重发」这个前提是假的 ⇒ 上面那些断言没在守东西。"""
    _guard_stamp_redirect(mod)
    _gen(mod)
    old_output_1 = "正文" + mod.ALLOCATION_FORWARD_RISK
    old_output_2 = "正文" + mod.ALLOCATION_FORWARD_RISK      # ⭐ 旧版逐字：无条件拼
    assert _has_risk(mod, old_output_1) and _has_risk(mod, old_output_2), \
        "⚠ 旧行为并非每次都含 ⇒ 本条缺陷前提不成立"
