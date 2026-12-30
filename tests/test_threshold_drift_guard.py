"""阈值漂移守卫（09-20 修 #115）。

#115 = 「阈值漂移同族（`_UTIL_TOL`/`COOLDOWN`/`STUCK_AFTER_MIN`/…）需回归样例」。
本文件覆盖**本队员文件域内**的三条同族阈值，手法统一：**断言绑定是活的**，而不是断言数值相等。

为什么不能只断言数值相等：`_UTIL_TOL = 0.02` 与 `pt.TOL["sharpe"] = 0.02` 相等，
一份**字面量副本**同样相等 —— 数值断言对「副本已经存在」完全失明。真正要防的是
「两边各自改一处 ⇒ 静默不一致」，所以要 monkeypatch **源常量**，看**消费者是否跟随**。

| 消费者（constraint_judge） | 单一事实源 | 修前形态 |
|---|---|---|
| `_UTIL_TOL` | `param_tuner.TOL["sharpe"]` | 字面量 0.02（注释只写「同 param_tuner.TOL」） |
| `_ROUNDTRIP_COST` | `factor_backtester.ROUNDTRIP_COST` | 字面量 0.0015（注释只写「与 … 对齐」） |
| `_SPLIT_FRAC` | `param_tuner.SPLIT_TUNE` | **已派生**（正例：本文件也锁它防回退） |

⚠ 域外项（不在本队员文件域，未动）：`trading_daemon.RESTART_COOLDOWN`（交易路径，禁改）、
`factor_pnl_tracker` 的死区双阈值、`sina_client`/`baostock_client`/`money_flow` 各自的
`*_COOLDOWN` 熔断常量。它们的共同形态都是「同名词在不同模块各自定义」，登记在 #115 名下。
"""
from __future__ import annotations

import importlib

import pytest

from src.agent import constraint_judge as cj
from src.agent import factor_backtester as fb
from src.agent import param_tuner as pt


def _reload_cj():
    """重新导入 constraint_judge（源常量已被 monkeypatch 改过）。

    ⚠ 关键：不能用 `monkeypatch.setattr(cj, "_UTIL_TOL", x)` —— 那是改**消费者**，
    消费者当然等于自己，证明不了任何事。必须改**源**、再 reload，看消费者是否跟随。
    """
    return importlib.reload(cj)


@pytest.fixture(autouse=True)
def _restore_cj():
    """每条测试后把 constraint_judge 恢复成与真实源一致的状态(防 reload 污染同进程其它测试)。"""
    yield
    importlib.reload(cj)


# ── 1. 绑定是活的: 源变 ⇒ 消费者必须跟随 ────────────────────────────────────
def test_util_tol_follows_param_tuner_source(monkeypatch):
    """改 `pt.TOL["sharpe"]` ⇒ `_UTIL_TOL` 必须跟随。写成字面量副本则 FAIL。"""
    monkeypatch.setitem(pt.TOL, "sharpe", 0.077)
    m = _reload_cj()
    try:
        assert m._UTIL_TOL == 0.077, (
            f"_UTIL_TOL 未跟随源 param_tuner.TOL['sharpe']（={pt.TOL['sharpe']}），"
            f"得 {m._UTIL_TOL} —— 说明它退化成了**字面量副本**（#115 漂移复发）"
        )
    finally:
        monkeypatch.undo()
        importlib.reload(cj)


def test_roundtrip_cost_follows_factor_backtester_source(monkeypatch):
    """改 `fb.ROUNDTRIP_COST` ⇒ `_ROUNDTRIP_COST` 必须跟随。"""
    monkeypatch.setattr(fb, "ROUNDTRIP_COST", 0.0123)
    m = _reload_cj()
    try:
        assert m._ROUNDTRIP_COST == 0.0123, (
            f"_ROUNDTRIP_COST 未跟随源 factor_backtester.ROUNDTRIP_COST，得 {m._ROUNDTRIP_COST} "
            "—— 字面量副本（#115 漂移复发）"
        )
    finally:
        monkeypatch.undo()
        importlib.reload(cj)


def test_split_frac_follows_param_tuner_source(monkeypatch):
    """正例防回退: `_SPLIT_FRAC` 已派生自 `pt.SPLIT_TUNE`，锁住不许退回字面量。"""
    monkeypatch.setattr(pt, "SPLIT_TUNE", 0.619)
    m = _reload_cj()
    try:
        assert m._SPLIT_FRAC == 0.619, (
            f"_SPLIT_FRAC 未跟随源 param_tuner.SPLIT_TUNE，得 {m._SPLIT_FRAC}（#115 回退）"
        )
    finally:
        monkeypatch.undo()
        importlib.reload(cj)


# ── 2. 出货态与真实源一致(防「派生到别的常量上」) ────────────────────────────
def test_shipped_values_match_declared_sources():
    assert cj._UTIL_TOL == pt.TOL["sharpe"]
    assert cj._ROUNDTRIP_COST == fb.ROUNDTRIP_COST
    assert cj._SPLIT_FRAC == pt.SPLIT_TUNE


def test_gate2_exposes_tolerance_and_units():
    """#149 **已修(2026-09-20, OPT-A)**: 容差与其比较量必须**同量纲**。

    ⚠ 本断言**原为** `tol_unit != cmp_unit`（要求两者**不**匹配）—— 那是**把已知缺陷钉住、
    防被静默改动**的有意设计，并当场预留了指令：「若 #149 已按量纲修复, 请同步更新本断言」。
    本次即按该指令从「钉住缺陷」翻转为「**钉住修复**」。
    """
    import numpy as np
    g = cj._gate2_aux(np.full(200, 0.01), np.ones(200), 20)
    assert g["tol"] == cj._UTIL_TOL
    assert g["tol_unit"] == "sharpe"
    assert g["cmp_unit"] == "sharpe"
    assert g["tol_unit"] == g["cmp_unit"], (
        "量纲不匹配回归（#149 复发）: 容差是 Sharpe 量纲, 比较量却是收益量纲 ⇒ 闸门会再次形同虚设"
    )
    # 报告面必须把 Sharpe 两侧都暴露出来，否则读者仍无从察觉量纲
    assert "sharpe_F" in g and "sharpe_FC" in g


# ── 3. 守卫自证: 把「源」换成字面量副本, 守卫必须 FAIL ───────────────────────
def test_guard_fails_on_literal_copy(monkeypatch):
    """证明本套判据真能抓到「字面量副本」: 模拟修前形态(消费者用字面量)。

    手法: 把源改成 A, 同时把消费者**钉**成 A 的旧值(等价于字面量副本) ⇒ 守卫判据必须不成立。
    """
    monkeypatch.setitem(pt.TOL, "sharpe", 0.077)
    # 直接验证判据本身: 「消费者 == 源」在「消费者是字面量 0.02」时不成立
    literal_copy = 0.02                     # ← 修前 `_UTIL_TOL = 0.02`
    assert literal_copy != pt.TOL["sharpe"], (
        "字面量副本竟等于源 —— 本自证无区分度(源值需与副本不同)"
    )
    # 反向确认: 出货实现是**派生**的, 故在同样的源变更下会跟随
    m = _reload_cj()
    try:
        assert m._UTIL_TOL == 0.077, "出货实现未跟随源 —— 与上面的字面量副本无区别"
    finally:
        monkeypatch.undo()
        importlib.reload(cj)


def test_guard_has_no_orphan_tolerance_literals():
    """结构守卫: `constraint_judge` 源码里不应再有 `= 0.02`/`= 0.0015` 这类同族字面量。"""
    import inspect
    import re
    src = inspect.getsource(cj)
    head = src[:src.index("# ── 工具")]
    hits = re.findall(r"^(_[A-Z_]+)\s*=\s*(0\.0*2|0\.0015)\s*$", head, flags=re.M)
    assert not hits, (
        f"常量区仍有同族字面量副本 {hits} —— 应改为派生引用单一事实源（#115）"
    )


# ───────────────────── #115 余族：声明的耦合 + 单源性（2026-09-27 加） ─────────────────────
#
# ⚠ 上面头部那段「域外项」清单是**按名字**收的 —— 我 2026-09-27 实测核了**类别**，
#   结论是：那三个 `*_COOLDOWN` **不是**「同名词各自定义」那一类（各自**只有一处定义**），
#   ⚠ **但其中一条有一条【自己声明的跨模块耦合】而无人锁它** ⇒ 那才是本类真正的余项。

def test_declared_coupling_money_flow_cooldown_equals_cache_ttl():
    """⭐ `money_flow.BAN_COOLDOWN_SECONDS` 的注释**自己声明**了「与 `CACHE_TTL` 一致」。

    ⚠ 两个值今天相等（120 = 120）**不等于**那条声明成立 ——
    一份**独立字面量**同样可以先相等、再各自漂走。
    ⇒ ⭐ 本断言锁的是【那条声明的耦合】，⛔ 不是「两个数现在相等」这个巧合。
    """
    from src.data import money_flow as mf
    assert mf.BAN_COOLDOWN_SECONDS == mf.CACHE_TTL, (
        "⛔ `BAN_COOLDOWN_SECONDS` 的注释声明「与 CACHE_TTL 一致」，但两者已不等："
        f"{mf.BAN_COOLDOWN_SECONDS} != {mf.CACHE_TTL} ⇒ 要么改回一致、要么把注释里的声明删掉"
        "（⛔ 别留着一条已经不成立的声明）。")


# ⚠ 这三个名字今天在 `src/` 里【各只有一处定义】⇒ 本条锁的是【这个单源性】本身：
#   一旦有人复制出第二份，值可以仍然相等，而「两处各自改」的隐患就回来了。
_SINGLE_DEFINITION = ("RESTART_COOLDOWN", "BAN_COOLDOWN_SECONDS", "_CB_COOLDOWN",
                      # ⚠ 2026-09-27 补：头部那段的域外项清单里还有 `sina_client` 的
                      # `*_COOLDOWN` —— ⚠ 它们**名字不同、用途不同**（ETF 熔断 vs 456 限流）
                      # ⇒ ⛔ **不是「同名词各自定义」那一类**，⭐ 但**同样没有锁** ⇒ 一并纳入单源性断言。
                      "_ETF_SINA_COOLDOWN", "_SINA456_COOLDOWN")
# ⛔ 头部那段还列了 `factor_pnl_tracker` 的「死区双阈值」—— ⚠ 我 2026-09-27 核了：
#   那是**一个滞回状态机里的两个阈值**（`DZ_DEFAULTS["k_exit"]` 等），⛔ **不是「同名词各自定义」**
#   ⇒ ⭐ **不属于本类**（本测试不覆盖它，⚠ 但不等于它没问题 —— 它该由**它自己那一类**的判据管）。


def _definitions(name, src_text):
    """返回 `[(行号, 原文)]` —— 形如 `<name> = ...` 的定义行（⚠ 允许类属性缩进）。"""
    import re
    pat = re.compile(r"^\s*%s\s*=" % re.escape(name), re.M)
    return [(src_text[:m.start()].count("\n") + 1, m.group(0).strip())
            for m in pat.finditer(src_text)]


def test_remnant_cooldown_constants_are_single_definition():
    """⭐ 那三个余族的 `*_COOLDOWN`：**在 `src/` 里各只有一处定义**。

    ⚠ 判据不是「值是多少」（值会腐烂），而是「**它有没有被复制出第二份**」——
    ⭐ 一旦有第二份，两处各自改就**静默不一致**，而那正是 `#115` 那一类。
    ⛔ 注：`trading_daemon.RESTART_COOLDOWN` 在**交易路径**上 ⇒ 本测试**只读**，
       ⛔ 不碰它的值、不改它的代码。
    """
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent / "src"
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                     for p in sorted(root.rglob("*.py")))
    for name in _SINGLE_DEFINITION:
        got = _definitions(name, text)
        assert len(got) == 1, (
            f"⛔ `{name}` 在 `src/` 里有 {len(got)} 处定义 {got} —— "
            "本类要防的就是「同名词各自定义 ⇒ 静默漂移」（#115）。")


def test_selfproof_the_definition_scanner_catches_a_copy():
    """⭐ **自证**：喂一个**合成的第二份定义** ⇒ 上面那条判据**必须红**。

    ⚠ 否则「零命中」与「扫描器没跑」不可区分（本仓既有教训）。
    """
    one = "RESTART_COOLDOWN = 300\n"
    two = one + "class X:\n    RESTART_COOLDOWN = 300\n"
    assert len(_definitions("RESTART_COOLDOWN", one)) == 1
    assert len(_definitions("RESTART_COOLDOWN", two)) == 2, (
        "⛔ 扫描器对「第二份定义」失明 ⇒ 上面那条守卫是空的")
