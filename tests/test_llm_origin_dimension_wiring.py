# -*- coding: utf-8 -*-
r"""`llm_calls.origin` 的**来源维接线**（2026-10-10 —— 账本 `A131`）。

## 治什么（一手实测，⛔ 不是推断）

`scripts/post_deploy_verify.py::_c_llm_alive` 要回答的是「**生产**通路今天还活着吗」，
而它读的那张 `llm_calls` 表是**多主体共写**的（生产路径 + 离线评测**都**往这里写）
⇒ 只要表里有**任何**行它就印 `ok`。实测 2026-10-10：那天**生产 0 行**、
离线评估（`provider='ollama'`）写了 **3051 行** ⇒ 该闸印「ok，3051 行」= **假绿**。

## 本条守什么

写侧显式的来源维：`origin ∈ {production, experiment, unknown}`，**默认 `unknown`**
（⛔ 不许默认 `production` —— 未知不能假装通过；外部顾问 2026-10-10 逐字）。

⭐ 三环合起来才叫「接线」：
  ① **写端**（`_record_llm_call`）把 origin 落进行里 —— 本文件 §②
  ② **生产入口**（`web_server.run_server`）显式声明自己是 `production` —— §③
  ③ **读端**（`_c_llm_alive`）**只问** `origin='production'` —— §④（喂靶在 §④）
⛔ 少任何一环，那道闸就还是拿共写表当单人表。

⚠ 只读源码 + 只写**临时** DB；⛔ 不碰生产库、⛔ 不联网、⛔ 不调模型。
"""
from __future__ import annotations

import ast
import pathlib
import sqlite3
import subprocess
import sys

import pytest

from src.agent import llm_client as _L

ROOT = pathlib.Path(__file__).resolve().parent.parent


# ── 隔离：`_ORIGIN_DEFAULT` 是模块全局；环境变量也是全局 ⇒ 每条都要还原 ──────
@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    # ⚠ 先「登记」现值的还原，再让被测代码去改它（set_default_origin 走 global 赋值）
    monkeypatch.setattr(_L, "_ORIGIN_DEFAULT", _L._ORIGIN_DEFAULT)
    monkeypatch.delenv(_L.ENV_ORIGIN, raising=False)      # ⛔ 别让外面 shell 里的值渗进来
    yield


# ── ① ⭐ 优先级：显式 > 进程内声明 > 环境变量 > unknown ──────────────────────
class _FakeClient:
    def __init__(self, origin=None):
        self.provider = "deepseek"
        self.model = "m"
        self.task = "t"
        if origin is not None:
            self.origin = origin


def test_origin_defaults_to_unknown_and_never_production():
    """⭐⭐ ⛔ **默认值必须是 `unknown`**。判据：什么都没声明时 ⇒ 落 `unknown`。

    ⚠ 这一条是**整个修复的地基**：只要默认是 `production`，一个没被标注过的进程
      就会被读成生产 ⇒ 那道闸重新变成假绿（= A131 原样复活，且**看起来完全正常**）。
    """
    assert _L.resolve_origin(None) == "unknown"
    assert _L.resolve_origin(_FakeClient()) == "unknown"


def test_explicit_constructor_origin_wins(monkeypatch):
    """⭐ 构造点显式给的**高于**进程内声明与环境变量。"""
    monkeypatch.setenv(_L.ENV_ORIGIN, "experiment")
    _L.set_default_origin("production")
    assert _L.resolve_origin(_FakeClient(origin="experiment")) == "experiment"


def test_in_process_declaration_beats_the_environment(monkeypatch):
    """⭐⭐ 进程内 `set_default_origin` **高于**环境变量。

    ⚠ 顺序的理由：一个**生产**进程即使用户 shell 里恰好设了
      `FINAGENT_LLM_ORIGIN=experiment`，它自己的声明仍然要赢 ——
      否则「谁在跑」这件事会被**继承来的环境**改写。
    """
    monkeypatch.setenv(_L.ENV_ORIGIN, "experiment")
    _L.set_default_origin("production")
    assert _L.resolve_origin(_FakeClient()) == "production"
    assert _L.resolve_origin(None) == "production"


def test_env_var_is_honoured_when_nothing_else_declares(monkeypatch):
    """⭐ 环境变量**是**一条通路 —— 它是唯一能给【字节冻结的评测器】打标的入口。

    ⚠ 为什么需要它（一手核对过）：跑评测的是 `evals/run.py`，而
      `evals/frozen/tool_contract_v1/MANIFEST.json` 记着它的
      `harness_sha256`（⭐ 实测 = **原始字节**的 sha256，逐字节对上当前工作树）
      ⇒ ⛔ 不许为了打标去改它一个字节。
    """
    monkeypatch.setenv(_L.ENV_ORIGIN, "experiment")
    assert _L.resolve_origin(_FakeClient()) == "experiment"


def test_blank_env_var_does_not_become_a_value(monkeypatch):
    """⚠ 空串/空格不算声明 ⇒ 仍然回落到 `unknown`（⛔ 别把「设了个空」读成「设了」）。"""
    for junk in ("", "   "):
        monkeypatch.setenv(_L.ENV_ORIGIN, junk)
        assert _L.resolve_origin(_FakeClient()) == "unknown", junk


# ── ② ⭐⭐ 写端：origin 真的落到行里（临时库，双向）─────────────────────────
@pytest.fixture
def redirect(tmp_path):
    """把 `_record_llm_call` 的 `sqlite3.connect` 重定向到临时库，并**复位** `_calls_ready`。

    ⚠ 与 `tests/test_llm_account_attribution_wiring.py` 同款 fixture（同一族问题同一个夹具）。
    """
    p = tmp_path / "calls.db"
    real = sqlite3.connect
    seen = []

    def fake(db, *a, **kw):
        seen.append(db)
        return real(str(p), *a, **kw)

    sqlite3.connect = fake
    old_ready = _L._calls_ready
    old_cols = _L._calls_cols_ready
    _L._calls_ready = False
    _L._calls_cols_ready = False
    try:
        yield p, seen
    finally:
        sqlite3.connect = real
        _L._calls_ready = old_ready
        _L._calls_cols_ready = old_cols


def _write(client):
    _L._record_llm_call(client, {"messages": [{"role": "user", "content": "hi"}]}, True,
                        body={"choices": [{"message": {"content": "ok"},
                                           "finish_reason": "stop"}]})


def _origins(p):
    c = sqlite3.connect(str(p))
    try:
        return [r[0] for r in c.execute("SELECT origin FROM llm_calls").fetchall()]
    finally:
        c.close()


def test_declared_production_is_written(redirect):
    """⭐⭐ 正方向：进程声明了生产 ⇒ 行里必须**写着** `production`。"""
    p, seen = redirect
    _L.set_default_origin("production")
    _write(_FakeClient())
    assert seen, "⛔ 一次都没连库 ⇒ 下面在空库上断言（空满足）"
    assert _origins(p) == ["production"], "⛔ `origin` 没落进行里"


def test_undeclared_process_is_written_as_unknown_not_production(redirect):
    """⭐⭐ **反方向**（准则 05 双向夹逼）：**什么都没声明** ⇒ 必须落 `unknown`。

    ⭐ 这一条把「真的声明了生产」与「谁都没说、于是被默认成生产」**分开** ——
      后者正是 A131 那个假绿的来源，而它**没有任何症状**。
    """
    p, _ = redirect
    _write(_FakeClient())
    assert _origins(p) == ["unknown"], (
        "⛔ 没声明的进程被写成了别的值 ⇒ 那道闸又能被非生产流量点亮")


def test_experiment_client_is_written_as_experiment(redirect):
    """⭐ 离线实验路径打自己的标（这条让读端的 `experiment` 分支**不是死代码**）。"""
    p, _ = redirect
    _write(_FakeClient(origin="experiment"))
    assert _origins(p) == ["experiment"]


def test_env_declaration_is_written(redirect, monkeypatch):
    """⭐ 环境变量那条通路**真的到了库里**（⛔ 不只是 `resolve_origin` 里算对）。"""
    p, _ = redirect
    monkeypatch.setenv(_L.ENV_ORIGIN, "experiment")
    _write(_FakeClient())
    assert _origins(p) == ["experiment"]


def test_fixture_db_has_the_column_with_unknown_default(redirect):
    """⭐ 表自己的 `DEFAULT` 也得是 `unknown` —— 老行/将来漏标的行由它兜（⛔ 不是 NULL、更不是 production）。"""
    p, _ = redirect
    _write(_FakeClient())
    c = sqlite3.connect(str(p))
    try:
        info = {r[1]: r[4] for r in c.execute("PRAGMA table_info(llm_calls)")}
    finally:
        c.close()
    assert "origin" in info, "⛔ 表里没有 origin 列"
    assert info["origin"] is not None and "unknown" in str(info["origin"]).lower(), (
        "⛔ origin 列的 DEFAULT 不是 'unknown'：%r" % (info["origin"],))


# ── ③ ⭐ 生产入口必须**显式**声明（源码扫描 + 喂靶）─────────────────────────
def _origin_declarations(src: str, func: str) -> list:
    """返回 `src` 里 `func` 函数体内所有 `set_default_origin(<常量>)` 的常量值。

    ⚠ 用 AST 而不是 `in` —— 「文件里出现过这个串」不等于「入口真的调了它」
      （可能在一个没人调的函数里，或在一句注释里）。⚠ 且**不 import 该模块**
      （`web_server` 很重），只解析文本。
    """
    out = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func:
            for sub in ast.walk(node):
                if (isinstance(sub, ast.Call)
                        and getattr(sub.func, "id", None) == "set_default_origin"
                        and sub.args and isinstance(sub.args[0], ast.Constant)):
                    out.append(sub.args[0].value)
    return out


#: ⭐ **已知坏样本** = 改动前 `run_server` 的开头，**逐字取自
#: `git show HEAD:src/web_server.py`**（⛔ 非凭记忆转写）。
_BEFORE_RUN_SERVER = (
    'def run_server():\n'
    '    """Start the web dashboard server + trading daemon with auto-recovery."""\n'
    '    _redirect_stdout_to_file()\n'
)


def _web_server_src() -> str:
    return (ROOT / "src" / "web_server.py").read_text(encoding="utf-8")


def test_production_entry_declares_production():
    """⭐⭐ `web_server.run_server` = **唯一在跑的生产服务**（CLAUDE.md：真调度在进程内
    `TradingScheduler`）⇒ 它必须显式声明 `production`，否则本进程的调用落 `unknown`
    ⇒ 那道闸当天被判「判不出」（⚠ 可见，⛔ 不是静默通过 —— 失败方向是安全的）。
    """
    got = _origin_declarations(_web_server_src(), "run_server")
    assert "production" in got, (
        "⛔ web_server.run_server 没有声明 production ⇒ 生产调用全落 unknown：%r" % (got,))


def test_the_source_scanner_catches_the_known_bad_version():
    """⭐⭐ **喂靶**：拿**改动前那一版**的 `run_server` 喂给**同一个谓词** ⇒ 必须为空。

    ⚠ 没有这一步，上一条可能**恒真**（比如判据写成永远找不到的串）。
    ⚠ 喂靶只证「谓词能红」，⛔ 不证「它测的是你想测的」—— 所以与上一条**合起来**读。
    """
    assert _origin_declarations(_BEFORE_RUN_SERVER, "run_server") == [], (
        "⛔ 谓词认不出已知坏样本（改动前那一版）⇒ 上一条断言什么也没守")
    # ⭐ 反方向：真实源码必须**非空**（准则 05 双向夹逼）
    assert _origin_declarations(_web_server_src(), "run_server") != []


# ── ④ ⭐⭐ 读端：读数脚本自己的 `--selftest`（含 A131 喂靶段）必须过 ──────────
def test_post_deploy_verify_selftest_is_green():
    """⭐⭐ 跑 `scripts/post_deploy_verify.py --selftest`。

    ⚠ 那条自检**本来就有**（它自己的 A)/B)/C) 段：好样本全绿、坏样本全红）；
      2026-10-10 我给它加了 **D) 段** —— 把 A131 那次假绿的**现场形状**
      （生产 0 行 + 评估 3 行）喂给新判据，要求它判 `bad`，⚠ 并把**同一份数据**
      喂给**改动前那一版**的逻辑要求它判 `ok`（= 重现假绿）。
    ⭐ 这正是准则 10 要的形状：**拿已知会失败的样本喂一遍，证明它真的会红**。
    """
    r = subprocess.run([sys.executable, "-X", "utf8",
                        str(ROOT / "scripts" / "post_deploy_verify.py"), "--selftest"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=str(ROOT), timeout=180)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, "⛔ --selftest 没通过：\n" + out[-3000:]
    assert "A131 喂靶" in out, "⛔ 没看到 A131 喂靶段 ⇒ 我加的那段没跑"
    assert "假绿可复现" in out, "⛔ D) 段的『对照（旧判据判 ok）』那一步没跑"
