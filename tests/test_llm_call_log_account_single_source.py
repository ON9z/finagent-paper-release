# -*- coding: utf-8 -*-
r"""`llm_call_log.account` 的**单一来源**（写端与读端必须解析到**同一个符号**）。

## 治什么

写端 `AgentOrchestrator._persist_llm_call_log` 与读端 `replay/reconcile._load_crocodile_
recommendations` 原先**各自写了一份字面量** `"portfolio_2"`（写端 = INSERT 的第 2 个参数；
读端 = 默认参数）⇒ ⭐ 两侧**只因为两个字面量恰好相等**才连得上，**没有任何机制保证一致**。

⚠ 失配的后果**不是报错**：读端 `WHERE date=? AND account=?` 匹配不到行 ⇒ 返回空集 ⇒
`recall=None`。该函数 docstring 逐字写着这是「如实标注不假绿」的降级 ——
⭐ 所以症状是**一条测量能力静默消失**（重放对账失去基准），⛔ 不是「报了个错的数」。

## ⛔ 本文件只读源码 + 只写**临时** DB；⛔ 不碰生产库、⛔ 不联网

⚠ 写端把库路径**硬编码**成生产路径 ⇒ 本文件**必须**把 `sqlite3.connect` 重定向到临时库，
   否则「跑一次写端」= 写生产库。本文件用一个**调用计数器**证明重定向真的生效了
   （⚠ 准则「接线≠生效」：只证明 `connect` 被换过，⛔ 不等于证明它真的被走了）。
"""
from __future__ import annotations

import inspect
import sqlite3
from datetime import date

import pytest

from src.agent import orchestrator as _O
from src.replay import reconcile as _R
from src.utils import constants as _C

#: ⭐ 迁移前的**基线值**。⚠ 它是**字面量**（⛔ 不是从被断言的那个常量里取的）——
#: 否则「断言常量等于它自己」是恒真句，什么都守不住。
_BASELINE = "portfolio_2"

_DAY = date(2026, 1, 2)

_RESULTS = {
    "think": {"llm_tier": "tier-1", "reasoning": "R-think"},
    "decide": {"recommendations": {
        "reasoning": "R-recs",
        "recommendations": [
            {"symbol": "600000", "direction": "BUY", "confidence": 0.9,
             "reason": "x", "strategy_name": "s", "combined_score": 1.0},
            {"symbol": "000001", "direction": "SELL", "confidence": 0.5,
             "reason": "y", "strategy_name": "s", "combined_score": 0.2},
        ],
    }},
    "act": {"executed": 1, "rejected": 0,
            "trades": [{"symbol": "600000", "direction": "BUY"}]},
}

_EXPECTED = {("600000", "BUY"), ("000001", "SELL")}

#: ⭐ **已知坏样本**：迁移前写端那一段（含引号字面量）⇒ 喂给下面的扫描器，它**必须**为真。
#:    ⚠ 没有这一步，扫描器可能恒假而无人知道（准则：机制要能自证）。
_BAD_SNIPPET = (
    "                    (\n"
    "                        str(target_date),\n"
    '                        "portfolio_2",\n'
    '                        think.get("llm_tier"),\n'
)


def _has_quoted_account_literal(src: str) -> bool:
    """写端函数体里是否还残留**引号包起来的**账户字面量（= 耦合点本身）。

    ⚠ **只**查带引号的 Python 字符串字面量：该函数的 docstring 里有**裸词**
    `portfolio_2`（中文叙述「落库鳄鱼(portfolio_2)」）—— ⛔ 那不是耦合点，
    把它也算红 = 判据面比被守护的类宽（准则：闸的「面」≠ 被守护的「类」）。
    """
    return '"portfolio_2"' in src


# ── ① ⭐ 迁移基线与单一来源 ──────────────────────────────────────────────
def test_constant_equals_the_migration_baseline():
    """⚠ 值必须**没动** —— 本次是「换符号」，⛔ 不是「改值」。"""
    assert _C.LLM_CALL_LOG_ACCOUNT == _BASELINE, (
        "⛔ 常量值 %r ≠ 迁移基线 %r ⇒ 这不是换符号，是**改行为**（须单独裁决）"
        % (_C.LLM_CALL_LOG_ACCOUNT, _BASELINE))


def test_both_sides_import_it_from_the_neutral_module():
    """⭐⭐ **单一来源的【机制】住在源码里**：两侧都必须从 `src.utils.constants` 取它。

    ⭐ 这一条**比 `is` 强** —— 原因见下条：CPython 会在编译期**驻留**像 `"portfolio_2"`
    这样形如标识符的字符串字面量，所以两个**各写各的**字面量也可能 `is` 为真
    （⚠ 我第一版就差点把「`is` 为真」当成单一来源的证明）。
    """
    for mod, name in ((_O, "orchestrator"), (_R, "reconcile")):
        src = inspect.getsource(mod)
        assert "from src.utils.constants import LLM_CALL_LOG_ACCOUNT" in src, (
            "⛔ %s 没有从常量模块 import ⇒ 它又在自己写一份（或走了别的来源）" % name)


def test_writer_and_reader_resolve_the_same_object():
    """⭐⭐ **本条就是「单一来源」本身**：三个模块拿到的是**同一个对象**（`is`，⛔ 不是 `==`）。

    ⚠ 用 `is` 而不是 `==`：两个相等的字符串字面量在 CPython 里**可能**被驻留而 `is` 为真
    ⇒ 所以本断言**单独不足以**证明单一来源；它必须与下面那条源码扫描**合起来**读。
    """
    assert _O.LLM_CALL_LOG_ACCOUNT is _C.LLM_CALL_LOG_ACCOUNT
    assert _R.LLM_CALL_LOG_ACCOUNT is _C.LLM_CALL_LOG_ACCOUNT


def test_reader_default_parameter_is_the_constant_object():
    """⭐ 读端的**默认参数对象本身** = 常量（⛔ 不是「值相等的另一个字面量」）。"""
    d = inspect.signature(_R._load_crocodile_recommendations).parameters["account"].default
    assert d is _C.LLM_CALL_LOG_ACCOUNT, (
        "⛔ 读端默认参数解析成了 %r ⇒ 它又被写回独立字面量了" % (d,))


# ── ② ⭐⭐ 源码扫描（⚠ 带**喂靶**自证）──────────────────────────────────
def test_writer_no_longer_hardcodes_the_literal():
    """⭐ 写端函数体必须**引用常量**且**不再有引号字面量** —— ⛔ 两头都要断。"""
    src = inspect.getsource(_O.AgentOrchestrator._persist_llm_call_log)
    assert _has_quoted_account_literal(src) is False, (
        "⛔ 写端仍硬编码 \"portfolio_2\" ⇒ 与读端的耦合回来了")
    assert "LLM_CALL_LOG_ACCOUNT" in src, (
        "⛔ 写端既没有字面量、也没有常量 ⇒ 它根本没写 account 列？")


def test_the_source_scanner_catches_the_known_bad_version():
    """⭐⭐ **喂靶**：拿**迁移前那一版**喂给扫描器 ⇒ 它必须变红。

    ⚠ 没有这一条，`test_writer_no_longer_hardcodes_the_literal` 可能**恒真**而无人知情。
    """
    assert _has_quoted_account_literal(_BAD_SNIPPET) is True, (
        "⛔ 扫描器认不出已知坏样本 ⇒ 它恒假 ⇒ 上面那条断言什么也没守")
    # ⚠ 反向：当前源码必须为假（判据双向夹逼，准则 05）
    assert _has_quoted_account_literal(
        inspect.getsource(_O.AgentOrchestrator._persist_llm_call_log)) is False


# ── ③ ⭐⭐ 等价 / 往返（顾问 C4 的「外部观察等价」判据）──────────────────
@pytest.fixture(scope="module")
def written_db(tmp_path_factory):
    """跑一次**最小写者函数**，`sqlite3.connect` 被重定向到临时库 ⇒ 返回 (库路径, 调用数)。"""
    p = tmp_path_factory.mktemp("llmcalllog") / "t.db"
    real_connect = sqlite3.connect
    calls = []

    def fake_connect(database, *a, **kw):
        calls.append(database)              # ⭐ 记录**被请求的原始路径**（应是生产路径）
        return real_connect(str(p), *a, **kw)

    sqlite3.connect = fake_connect
    try:
        # ⚠ `self` 未被该函数使用（实测：函数体里 0 处 `self.`）⇒ 安全地 unbound 调用。
        _O.AgentOrchestrator._persist_llm_call_log(None, _DAY, _RESULTS)
    finally:
        sqlite3.connect = real_connect
    return p, calls


def test_redirect_was_actually_exercised(written_db):
    """⭐ 准则「接线≠生效」：必须证明重定向**真的被走过**了，且请求的确实是**生产路径**。

    ⚠ 若写端哪天改成从参数取库路径 ⇒ 本计数会变 ⇒ **当场发现**本文件的隔离前提失效。
    """
    _, calls = written_db
    assert len(calls) >= 1, "⛔ 写端一次都没连库 ⇒ 下面的断言全在**空**库上跑（空满足）"
    assert all("FinAgentData" in str(c) for c in calls), (
        "⚠ 写端请求的不是预期那条生产路径 ⇒ 本文件的隔离前提要重写：%r" % (calls,))


def test_roundtrip_reader_default_finds_what_writer_wrote(written_db):
    """⭐⭐ **等价判据的落点**：写端落库 ⇒ 读端**默认参数**读回来，字段逐项相等。

    ⚠ 同时断言**下界**（行数 ≥ 1）：写端的失败是 `try/except ... logger.debug` **静默**的
    ⇒ ⛔ 只比较「读回的集合」会让「一次都没写成功」看起来和「读端降级」一模一样。
    """
    p, _ = written_db
    conn = sqlite3.connect(str(p))
    try:
        n = conn.execute("SELECT COUNT(*) FROM llm_call_log").fetchone()[0]
        row = conn.execute(
            "SELECT account, date, recommendations_json, executed_json FROM llm_call_log"
        ).fetchone()
    finally:
        conn.close()
    assert n == 1, "⛔ 写端应落 1 行（UNIQUE(date,account)），实测 %d 行 ⇒ 写失败被静默吞了" % n
    assert row[0] == _BASELINE and row[1] == _DAY.isoformat()
    assert row[3] and "600000" in row[3], "⚠ executed_json 没落盘？"

    got = _R._load_crocodile_recommendations(str(p), _DAY)      # ⭐ 用**默认** account
    assert got == _EXPECTED, "⛔ 读端默认参数读不回写端刚写的那一行：%r" % (got,)


def test_mismatched_account_yields_the_documented_silent_empty(tmp_path):
    """⭐⭐ **反向夹逼**（准则 05）：行写在**另一个** account 下 ⇒ 读端**默认**必须返回**空集**。

    ⭐ 这同时钉住三件：
      ① 读端**真的**按 account 过滤（⛔ 不是恒真 —— 同一条行显式点名时**立刻**读得到）；
      ② 那条失配的**症状**就是 docstring 承诺的「空集 → recall=None」⇒ ⭐ **静默降级**、
         ⛔ **不是报错** ⇒ 任何一侧漏改都**不会有告警**（这就是本文件存在的理由）；
      ③ ⑧ 号断言用**显式** account 读同一条行 ⇒ 证伪「表坏了 / 列名写错了」这个替代解释。
    """
    p = tmp_path / "t.db"
    conn = sqlite3.connect(str(p))
    try:
        conn.execute("CREATE TABLE llm_call_log (date TEXT, account TEXT, "
                     "recommendations_json TEXT, UNIQUE(date, account))")
        conn.execute(
            "INSERT INTO llm_call_log (date, account, recommendations_json) VALUES (?,?,?)",
            (_DAY.isoformat(), "__not_the_channel__",
             '[{"symbol": "600000", "direction": "BUY"}]'))
        conn.commit()
    finally:
        conn.close()
    assert _R._load_crocodile_recommendations(str(p), _DAY) == set(), (
        "⛔ 读端默认在【另一个 account 的行】上也读出了东西 ⇒ 它根本没按 account 过滤")
    assert _R._load_crocodile_recommendations(
        str(p), _DAY, "__not_the_channel__") == {("600000", "BUY")}, (
        "⚠ 显式点名也读不到 ⇒ 上面那句「空集」是中不了靶的空满足（表/列/JSON 有问题）")
