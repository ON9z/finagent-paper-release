# -*- coding: utf-8 -*-
"""`A61` 的甲档限损动作：**那个「休眠的魔法常数」的短路，必须对新增调用点也生效**。

## 一句话背景

`paper_broker._get_impact_cost` 里有一个**没有来源的魔法常数**（`×0.02`），
⚠ 它**只被 `skip_slippage=True` 短路**。

⭐⭐ **而本笔实测（2026-09-27）把它的真形状翻出来了**：
- `paper_broker.py` 的签名逐字是 `skip_slippage: bool = False` ⇒ ⭐ **默认值是 `False`**
- 而 `:345` 是 `if not skip_slippage:` ⇒ ⭐ **默认下【会跑】**
- ⭐ **挡着它的是【三处生产调用点都显式传了 `True`】**（`src/agent/orchestrator.py` 的三处）
  ⇒ ⚠ **⛔ 不是默认值挡着**（默认值那一侧是「会跑」）

⇒ ⭐ **所以风险不是「有人改默认值」，而是「有人【新增一条调用】而忘了传那个参数」**：
⚠ 那条新调用会**直接启用**那个无来源的 `×0.02`，而它与 `D5` 的口径差 **~100 倍**。

⭐ 本闸只做一件事：**把「每一处调用都显式传了 `skip_slippage`」变成会红的断言**。
⛔ 它不改那个常数、⛔ 不改默认值（⚠ 那是 `A61` 的待裁项，须用户点名）。

⚠ 只读源码（AST），⛔ 不 import 那个模块、⛔ 不连库。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "simulation" / "paper_broker.py"
FUNC = "process_pending_orders"
KW = "skip_slippage"

# ⚠ 下界：全仓至少这么多处调用（⛔ 防「扫描器坏了 ⇒ 0 处 ⇒ 全绿」）
MIN_CALLS = 3


def _calls() -> list[tuple[str, int, bool]]:
    """返回 [(相对路径, 行号, 有没有显式传 KW)] —— 扫全仓，⛔ 不只扫一个目录。"""
    out: list[tuple[str, int, bool]] = []
    for p in list(ROOT.rglob("*.py")):
        if any(s in p.parts for s in (".git", "logs", "__pycache__", "tests")):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, OSError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
            if name != FUNC:
                continue
            passed = any(k.arg == KW for k in node.keywords)
            out.append((p.relative_to(ROOT).as_posix(), node.lineno, passed))
    return sorted(out)


def test_census_is_not_vacuous():
    """⭐ 下界：调用点必须找得到 —— ⛔ 「没扫到」不等于「没有」。"""
    calls = _calls()
    assert len(calls) >= MIN_CALLS, (
        "⛔ 只找到 " + str(len(calls)) + " 处 `" + FUNC + "` 调用（下界 " + str(MIN_CALLS) + "）"
        "⇒ ⭐ 扫描器很可能坏了（路径/函数名变了），⛔ 这个通过是无意义的")
    # ⭐ 反向：那个被短路的函数必须还在（⚠ 它若被删了，本闸就该重写而非静默通过）
    assert TARGET.exists(), "⛔ " + TARGET.name + " 不存在 ⇒ 本闸的对象没了"
    src = TARGET.read_text(encoding="utf-8", errors="replace")
    assert "if not " + KW in src, (
        "⛔ 那句 `if not " + KW + "` 不见了 ⇒ ⚠ 短路形状变了，本闸的判据要重写（⛔ 不许静默通过）")


def _check_every_call_passes_skip_slippage_explicitly():
    """⭐ 核心断言：**每一处调用都必须显式传 `skip_slippage`**。

    ⚠ 因为默认值是 `False`（= **会跑**）⇒ ⭐ 一条不传的调用会**直接启用**那个无来源的 `×0.02`。

    ⚠⚠ **2026-09-27 本闸第一次跑就红了，而它翻出一件真事**：
    实测有 **3 处**调用不传那个参数，且**全在交易链路上** ——
    `src/agent/trading_daemon.py` 的 **信号下单（`:1928`）· 止损（`:3285`）· 止盈（`:3307`）**。
    ⇒ ⭐ **所以 `A61` 格内那句「生产三处调用全传 `True` ⇒ 生产中不跑」【只看了一半】**：
    它看的是 `orchestrator.py` 那三处（确实传了 `True`），
    ⛔ **而 `trading_daemon.py` 这三处没传** ⇒ ⭐ **按默认值它们【会跑】** ✓
    ⚠ 而 `A61` 的 (ii) 还引了一条记忆说「`daemon` 撮合 `fill_price=Sina` 快照价，**无冲击成本建模**」
    ⇒ ⭐ **那条记忆与实测【矛盾】**（⚠ 本笔只核到 L1：那条路确实会走到 `_get_slippage_penalty`；
    ⛔ `_get_impact_cost` 内部有无别的条件【未核】）。

    ⚠ **而本断言现在是 `xfail(strict=True)`** ⇒ ⭐ **两个方向都会发声**：
    ⑴ 若有人把那三处**补上显式传参** ⇒ ⭐ **它会变成 XPASS ⇒ 报错**（逼人回来更新本文件）；
    ⑵ 若有人**新增**第 4 处不传的调用 ⇒ ⚠ ⚠ **它也还是 xfail** ⇒
    ⛔ **所以本次【没有】做到「新增必红」** —— ⭐ 那要等 `A61` 裁完、那三处处置掉之后
    （⚠ 到时候把 `xfail` 摘掉，本闸才是真的单向都能抓）✓
    ⛔ **本文件的立场**：那三处要不要补传参 = **改交易链路** ⇒ ⭐ **归用户点名**（`A61` 的待裁项）✓
    """
    bad = [(f, n) for f, n, passed in _calls() if not passed]
    assert not bad, (
        "⛔ 有 " + str(len(bad)) + " 处 `" + FUNC + "` 调用【没有显式传 `" + KW + "`】：\n  "
        + "\n  ".join("%s:%d" % (f, n) for f, n in bad)
        + "\n⇒ ⚠ 那个参数的默认值是 `False` ⇒ ⭐ 这几处会**直接启用** `_get_impact_cost` 里"
          "**没有来源的 `×0.02`**，而它与 `D5` 的口径差 ~100 倍。\n"
          "⇒ ⭐ 处置（二选一，⛔ 都不许静默）：⑴ 补上显式传参（⚠ 若你确实想短路它）；"
          "⑵ 若你**是**想让那个常数生效 ⇒ ⚠ 那是一个【口径决定】⇒ 请先裁 `A61` 的四条待裁项 ✓")


def test_every_call_passes_skip_slippage_explicitly():
    """⭐ 核心断言（⚠ 2026-10-01 起是【真单向闸】，⛔ 不再是 xfail）。

    ⭐⭐ 处置记录（账本 `A61` ⑦，用户 2026-10-01 全权授权）：
    那三处（`trading_daemon.py` 的信号下单 / 止损 / 止盈）**已补上显式传参**，
    ⚠ 且传的是**签名默认值 `False`** ⇒ ⭐ **零行为变化**（⛔ 不是把它们改成 `True`）。
    ⇒ 本闸因此从 `xfail(strict=True)` 升级为**真的默认拒绝**：
    ⭐ **新增第 4 处不传的调用 ⇒ 当场红**（⚠ 而这正是它原来做不到的那一半）。

    ⚠⚠ **为什么当初选 `False` 而不是 `True`（本笔一手实测，⛔ 不是权衡口味）**：
    `skip_slippage=True` 跳过的**不只是**那个没有来源的 `×0.02` ——
    它跳过的是**整个** `_get_slippage_penalty`，而该函数逐字返回
    `max(base + impact, self._slippage)`，其中 `self._slippage` 的兜底值是 **0.002（0.2%）**。
    ⇒ ⭐ 所以两条路径的真实差是 **0.2% vs 0**（**每个成交**），
    ⛔ **不是**账本原来点名的那个 `×0.02`（它只有 ≈2e-6，**早被 0.2% 淹没** ⇒ 是个红鲱鱼）✓
    ⇒ ⭐ 因此「把 daemon 改成 `True`」= **动 0.2%/笔的成本口径**（⚠ 那是另一件事，
    而且它把 orchestrator 那侧的「跳过全部滑点」照抄到**盘中活路径**上）；
    ⚠ 而「显式传 `False`」= **把默认值写出来** ⇒ 口径一字未动，只把隐患从隐式变显式 ✓

    ⚠⚠ **2026-10-01 实测订正（上面那段里的「0.2% / 0.002」是【兜底值】不是【有效值】）**：
    ⭐ 一手实测（读 config + 跑那两个纯函数）：
    `cfg.get("simulation.slippage_penalty")` 与
    `cfg.get("simulation", {}).get("slippage_penalty", 0.002)` **都返回 `0.0005`**
    ⇒ ⭐ **`self._slippage` 的有效值 = 0.0005，那个 0.002 兜底【未被取到】**
    （它只在「键缺失」或「取配置抛异常」时才生效）。
    ⇒ ⭐ 于是 `_get_slippage_penalty` 实际返回 `max(base + impact, 0.0005)`：
    **hunter `0.001002` · validator `0.000502`** ⇒ ⭐ **base 胜出，账户区分成立**。
    ⇒ ⚠ **两条路径的真实差是 `0.1002%`(hunter) / `0.05%`(validator) vs `0`**，
    ⛔ **不是** 0.2% vs 0（⚠ 原句把**代码兜底值**当成了**有效值** ——
    与 `work-style-guard-wrong-missing-value` 同族：拿兜底值去推断有效行为）。
    ✅ **结论不变**（`False` 仍是零行为变化、`True` 仍是动成本口径）——
    ⭐ 因为「非零成本 vs 零成本」这条原则与比例大小无关；⚠ 但**写下来的数错了**，
    ⚠ 而下一个复核者会拿它去重算 ⇒ 所以必须订正（准则：结论对 ≠ 机制对）。
    """
    _check_every_call_passes_skip_slippage_explicitly()


def test_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 自证：拿【已知坏样本】喂核心断言 ⇒ 必须真的红。

    ⚠ 做法：造一个**没传那个参数**的调用（⛔ 不碰任何真文件），把扫描根换到 tmp_path。
    """
    me = __import__("sys").modules[__name__]
    src = tmp_path / "src" / "simulation"
    src.mkdir(parents=True)
    # ⭐ 坏样本：调用时【不传】KW（⚠ 那正是本闸要抓的形状）
    (src / "fake.py").write_text(
        "def f(broker, d, m):\n    return broker.process_pending_orders(d, m)\n",
        encoding="utf-8")
    monkeypatch.setattr(me, "ROOT", tmp_path)
    monkeypatch.setattr(me, "MIN_CALLS", 0)
    try:
        _check_every_call_passes_skip_slippage_explicitly()
    except AssertionError as e:
        assert "没有显式传" in str(e), "⛔ 红了但不是因为核心断言：%s" % str(e)[:80]
        return
    raise AssertionError("⛔⛔ 喂了已知坏样本却【没红】= 空满足！")
