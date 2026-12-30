# -*- coding: utf-8 -*-
"""`TradingDaemon._record_trade_memory` 写失败必须**出声**（账本 `#169`）。

## 缺陷

外层的 `except Exception:` 原来是**裸 `pass`** —— ⭐ 吞掉之后**没有任何出声**
（无 logger、无 print、函数返回 None）⇒ ⭐ **「学习记录写失败」与「本来就没这条记录」
无法区分**（同族：`A16`「跑了但 0 产出报 ok」）。

## ⛔⛔ 修法边界（照【同名孪生】的逐字自述，⛔ 别越界）

`src/simulation/async_orders.py::AsyncOrderManager._record_trade_memory` docstring 逐字
「失败静默**不阻断撮合**」；同模块三个兄弟也逐字「失败静默(绝不阻断交易)」。
⇒ ⭐ **本函数只许加「出声」** —— ⛔ 不 `raise`、⛔ 不返回错误码、⛔ 不改判定。
⇒ 本文件第 ③ 条把这个边界**钉住**（静态断言：那段 except 里不许出现 raise/return）。

## ⚠⚠ 为什么用 `capsys` 而⛔ 不用 `caplog` —— 实测 + **归因被分片订正过**

`src/agent/trading_daemon.py` 用的是 `from src.utils.logging_config import get_logger`，
而它**返回 structlog**。⭐ 我实测（探针，`log.warning("PROBE")`）：

| 探测器 | 结果 |
|---|---|
| stdlib 根 logger 上的 handler（= `caplog` 的机制） | **`[]` ⇒ ⛔ 看不见** |
| `sys.stdout`（= `capsys`） | ✅ 看得见（`...[warning  ] PROBE-CAPLOG`） |

⚠⚠ **但我第一版把这个现象归因成「structlog 的性质」并写成【本仓通则】—— ❌ 那是错的**
（分片 `recon-daemon` 静态取证订正，⭐ 我复核后接受）：

⭐ **真实机制是【条件】的**：`structlog.configure` 只在 **`setup_logging` 体内**
（`src/utils/logging_config.py:51`），而 `setup_logging` 在仓内**只有两个调用点** ——
`scripts/train_all.py:28` · `scripts/train_minute_v2.py:28`（**两个训练脚本**）
⇒ ⭐ **daemon / web / agent 的运行路径上 structlog 从未被 `configure`**
⇒ 退回**默认** `PrintLoggerFactory`（写 stdout）⇒ 才 `caplog` 看不见。
⚠ 而 `:54` 逐字有 `logger_factory=structlog.stdlib.LoggerFactory()`
⇒ ⭐ **一旦 `setup_logging()` 被调用，记录就走 stdlib logging，那时 `caplog` 就看得见了**
⇒ ⛔ 所以「structlog 写 stdout、不过 stdlib logging」**⛔ 不是本仓通则，是有条件的**。

⭐⭐ **而分片还给出一个【对我有利、理由更强】的结论：`capsys` 比我说得更稳** ——
未配置态写 **stdout**；已配置态根 logger 挂的是 `logging.StreamHandler(sys.stdout)`（`:63`）
⇒ ⭐ **两种状态下 `capsys` 都看得见**，而 `caplog` **只在已配置态**有效
⇒ ⭐ **将来若有人把 `setup_logging` 接进 daemon，本文件不会失效** ✅。

⭐ 0 号测试（正对照）就是为这件事存在的：**先证明探测器看得见，再断言。**

⚠ 并记一条我自己的措辞病：我把「**本进程**没配置」写成了「**这个库**的性质」——
⭐ 同族：把「某个具体状态下的观察」升格成「通则」，而**两者在文档里长得一样**。
"""
from __future__ import annotations

import sys

import pytest

from src.agent import memory as mem_mod
from src.agent.trading_daemon import TradingDaemon


def _daemon():
    """⚠ 用 `object.__new__` 避开重型 `__init__`（本仓教训：重活函数要打桩）。

    ⚠ `_record_trade_memory` 里只用了形参、没用到 `self` 的状态 ⇒ 这样是安全的；
    但它**仍会** `from src.agent.memory import AgentMemory` 并**真的实例化** ⇒
    ⭐ 所以下面用 monkeypatch 让实例化就抛 —— 那正是我们要走的 except 路径。
    """
    return object.__new__(TradingDaemon)


# ── ⓪ ⭐ 正对照：先证明探测器看得见这个 logger ─────────────────────────
def test_probe_can_see_structlog_output(capsys):
    """⚠ 没有这一条，下面那些断言绿了也说明不了什么（可能是「仪器看不见」）。

    ⭐ 本仓踩过：`structlog` 不过 stdlib logging ⇒ `caplog` 恒为空 ⇒
    「仪器看不见」被读成「没发生」。
    """
    from src.utils.logging_config import get_logger
    get_logger("probe.control").warning("PROBE-CONTROL-牌")
    out = capsys.readouterr()
    assert "PROBE-CONTROL-牌" in (out.out + out.err), (
        "⛔ 探针看不见这个 logger ⇒ 本文件其余断言全部无效。"
        "（out=%r err=%r）" % (out.out[:120], out.err[:120]))


def _boom(*a, **k):
    raise RuntimeError("模拟写记忆失败")


# ── ① ⭐ 已知坏样本：写失败必须**出声**（未修时此处是裸 pass ⇒ 会红）──────
def test_write_failure_is_audible(capsys, monkeypatch):
    monkeypatch.setattr(mem_mod, "AgentMemory", _boom, raising=True)
    d = _daemon()
    TradingDaemon._record_trade_memory(
        d, "600519", "BUY", "test_strategy", "unit-test", 100.0, 100,
        portfolio_name="main_paper")
    out = capsys.readouterr()
    text = out.out + out.err
    assert "成交记忆写入失败" in text, (
        "⛔ 写失败**没有出声** —— 与「本来就没这条记录」不可区分（#169 未修）。"
        "实际输出：%r" % text[:300])


# ── ② ⭐ 出声里要能看出是哪个标的/方向（⛔ 别只打一句「失败了」）────────
def test_audible_message_names_the_context(capsys, monkeypatch):
    monkeypatch.setattr(mem_mod, "AgentMemory", _boom, raising=True)
    d = _daemon()
    TradingDaemon._record_trade_memory(
        d, "000001", "SELL", "s2", "unit-test", 10.0, 5, portfolio_name="portfolio_2")
    text = capsys.readouterr().out
    assert "000001" in text and "SELL" in text, (
        "⛔ 出了声但看不出是哪个标的/方向，排障价值低：%r" % text[:300])


# ── ③ ⛔⛔ 边界锁：那段 except **不许** raise / return（孪生逐字「不阻断撮合」）──
def test_except_must_not_raise_or_return():
    """⭐ 回归锁：把「出个声」改成「抛出去/返回错误码」会**违反一条有意为之的裁决**。

    ⚠ 判据是**形状**匹配（源码那段 `except` 体内不许出现 `raise` / `return`）——
    ⛔ 它挡不住「换个写法再犯」，但能挡住最直接的那种越界。

    ⚠⚠ **它不是本条缺陷的判据**（别把它算进红数）：在**未修版**上它也会红，
    但红的原因是「找不到那句新文案」（`found=False`），⛔ 与「有没有出声」无关。
    ⇒ ⭐ **① 才是缺陷判据，③ 只是防越界的回归锁。**
    """
    import ast, pathlib
    src = pathlib.Path(__file__).resolve().parent.parent / "src" / "agent" / "trading_daemon.py"
    tree = ast.parse(src.read_text(encoding="utf-8"))

    # ⚠⚠ 分片 `recon-daemon` 订正（我接受）：**必须在【符号】里找，⛔ 不能在【全文】里找文案**。
    #   原写法 `ast.walk(整个文件)` + 按 `"成交记忆写入失败" in body_src` 认处理器
    #   ⇒ ⭐ **若日后别处复制了同一句文案（很常见），`found` 仍为 True**
    #     而断言会**跑在另一个处理器上** ⇒ ⛔ **检查了错的对象，而且永远绿**。
    #   ⚠ 同族本仓教训：「白名单守卫对名单外的东西永远沉默」——这里是**锚在了文案上**。
    fn = None
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == "_record_trade_memory":
            fn = n
            break
    assert fn is not None, "⛔ 找不到 `_record_trade_memory`（改名了？复核本测试）"

    hits = []
    for n in ast.walk(fn):                    # ⭐ 只在这个函数体内找
        if not isinstance(n, ast.Try):
            continue
        for h in n.handlers:
            if "成交记忆写入失败" in "\n".join(ast.unparse(s) for s in h.body):
                hits.append(h)
    # ⭐ 多个匹配 ⇒ 直接报错，⛔ 不静默取一个（分片点名的第 2 处）
    assert len(hits) == 1, (
        "⛔ 在 `_record_trade_memory` 里找到 %d 个带该文案的处理器（期望 1）"
        " ⇒ 断言可能跑在错的对象上" % len(hits))

    h = hits[0]
    # ⚠⚠ 分片点名的第 3 处：原写法只看 handler 体的**顶层**
    #   ⇒ 嵌在 `if` 里的 `return` 会被**漏掉**。⇒ 用 `ast.walk` 走整棵子树。
    bad = [type(s).__name__ for s in ast.walk(h)
           if isinstance(s, (ast.Raise, ast.Return))]
    assert not bad, (
        "⛔ 那个 except 里出现了 %r —— 违反孪生 docstring 的「失败静默不阻断撮合」"
        "（⚠ 含嵌套在 if 里的；⛔ 只许出声）" % bad)


# ── ④ ⭐ 反向：不抛异常时⛔ 不许出这条 warning（别把闸做成"总是报"）──────
def test_success_path_does_not_warn(capsys, monkeypatch):
    class _OK:
        def __init__(self, *a, **k): pass
        def smart_remember(self, *a, **k): return 123      # 正常返回一个 id
    monkeypatch.setattr(mem_mod, "AgentMemory", _OK, raising=True)
    d = _daemon()
    TradingDaemon._record_trade_memory(
        d, "600519", "BUY", "s", "unit-test", 100.0, 100, portfolio_name="main_paper")
    # ⚠ 分片订正：这里原来只取 `.out`，而 ① 取 `.out + .err` ⇒ 不统一。
    #   ⭐ ④ 是**反向**断言，漏掉 stderr 会让它在「已配置态」（日志走 stdlib + StreamHandler）
    #   下**更松** ⇒ 统一成两者都收。
    _cap = capsys.readouterr()
    text = _cap.out + _cap.err
    assert "成交记忆写入失败" not in text, (
        "⛔ 成功路径也报了失败 —— 那会让这条告警失去意义：%r" % text[:300])
