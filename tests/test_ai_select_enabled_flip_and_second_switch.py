# -*- coding: utf-8 -*-
r"""⭐ `AI_SELECT_ENABLED` **已开**（2026-10-06，用户逐字「开」）—— 而**开 ≠ 在跑**。

## 为什么需要本条（两件事，各自都会静默）

**① 翻回去是静默的。** 那个常量是**字面量布尔**（它自己的设计：⛔ 不读 config，
「要重新启用必须**改代码**」）⇒ 任何人一次误改就把它关回 `False`，
而**没有任何东西会变红** —— 因为这条路径**本来就什么都不产出**（见 ②）。
⇒ 本条把「已开」钉住，并**喂靶**证明这个钉子认得出「关」那一版。

**② 「已开」会被读成「在跑」。** 这条路径有**两把相互独立的开关**，2026-10-06 实测**两把都曾是关的**：

| 开关 | 位置 | 2026-10-06 状态 |
|---|---|---|
| `AI_SELECT_ENABLED` | `orchestrator.py` 字面量 | ✅ 已翻 `True` |
| `IWENCAI_API_KEY` | `.env` | ❌ **不存在** |

第二把不在场时 `query_iwencai_stocks` **优雅返回 `[]`**（它在 key 判断处提前 return，
⛔ 根本不发请求）⇒ `_stage_ai_select` 返回 `[]` ⇒ `signals + []` ⇒ **零行为变化**。
⇒ ⭐ 所以「常量是 `True`」**答不了**「这条路径动没动」。要判后者得跑：
`python -X utf8 -c "import re,pathlib;t=pathlib.Path('.env').read_text(encoding='utf-8',errors='replace');print('IWENCAI key present =', bool((dict(re.findall(r'^([A-Z0-9_]+)=(.*)$',t,re.M)).get('IWENCAI_API_KEY') or '').strip()))"`

⚠⚠ **这才是本文件真正守的东西**：`AI_SELECT_ENABLED=True` 这个**外观**，
与「LLM 参与选股」这件**事**之间，隔着一把**我无权补的** key
（付费 API = 采购/部署动作 ⇒ 归用户）。
⚠ 而剩下的那**一根**保险丝，正是源码自己斥为「**那是巧合，不是设计**」的那一根。

## ⭐⭐ 2026-10-16 **契约已变**（用户逐字采纳「不用采购 key；把妙想接进来」）

上面那句「无 key ⇒ 零行为」**从今天起是假的**：`query_iwencai_stocks` 在**问财取空**时
**回落**到妙想 MCP 选股（`src/agent/tools/iwencai_query.py::_query_miaoxiang`）。
影子清单 = `docs/pending-a52-shadow-20261016.md` **§7**（含新引入的仓外耦合：
`~/.claude.json`）。

| 半 | 变没变 | 谁守着 |
|---|---|---|
| 问财那一层的 **key 闸**（无 key ⇒ 一个请求都不发） | ⛔ **没变** | `test_without_the_key_the_iwencai_layer_still_sends_no_request` |
| 取空**之后**的归宿（原来是 `[]`，现在是妙想） | ⭐ **变了** | `test_without_the_key_the_tool_falls_back_to_miaoxiang` |
| 端到端「翻转 = 零行为」 | ⛔ **不再成立** | `test_flip_is_no_longer_inert_end_to_end`（同名结论已改写，⛔ 未删） |

⚠ 单测**必须替身掉妙想**（`_stub_miaoxiang`）：否则它会真去连东财 MCP —— 联网 + 依赖仓外文件。

## ⚠ 本条**不**断言的（防过度红）

⛔ 不主张「`AI_SELECT_ENABLED` 该是 `False`」（用户已点名「开」，`True` 才是当前**正确**状态）。
⛔ 不主张「补 key 之前不许开」。本条只主张：**开的状态要被钉住，且它今天不产生行为**。

⚠ 只读源码 + **替身掉两个网络边界**（问财 `_post` / 妙想 `screener`）；
⛔ 不联网、⛔ 不碰 DB（⚠ 2026-10-16 改：旧版靠「无 key 必短路」避免联网，
而**回落**让那条不再成立 ⇒ 现在**显式**替身）。
"""
from __future__ import annotations

import inspect
import os
import re
import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

orch = pytest.importorskip("src.agent.orchestrator",
                           reason="orchestrator 不在 ⇒ ⚠ 跳过（⛔ 不等于通过）")


# ── ① ⭐ 开关：已开，且【仍然是代码字面量】（⛔ 没被搬进 config）────────────
def _literal_value(src: str) -> bool:
    """从模块源码里取 `AI_SELECT_ENABLED` 的**字面量**值。⭐ 抽成具名谓词 ⇒ 可被喂靶。

    ⚠ 只认 `NAME = True|False` 这种**裸字面量**形状：若有人把它改成
      `AI_SELECT_ENABLED = os.getenv(...)` 或 `= "1"`，本谓词**直接炸**（⛔ 不是静默放过）
      —— ⭐ 那正是它自己的设计（「**故意不放 config**」），值得钉住。
    """
    m = re.search(r"^AI_SELECT_ENABLED = (True|False)$", src, re.M)
    assert m, (
        "⛔ 找不到 `AI_SELECT_ENABLED = True|False` 这行**裸字面量** ⇒ "
        "它要么被删了、要么被搬进了 config/os.getenv（⚠ 那是**设计变更**，不是重构）")
    return m.group(1) == "True"


def test_the_switch_is_on_and_stays_a_code_literal():
    """⭐ 已开 = 用户点名「开」的结果；⭐ 字面量 = 它自己的设计（改要改代码）。"""
    assert _literal_value(inspect.getsource(orch)) is True, (
        "⛔ 开关不是 `True` ⇒ ⚠ 有人把它关回去了（或被 config 化的改动顺手改了）"
        "—— 用户 2026-10-06 逐字裁决「开」")


def test_the_switch_scanner_catches_the_off_version():
    """⭐⭐ **喂靶**：把**翻之前那一版**喂给**同一个谓词** ⇒ 必须读出 `False`。

    ⚠ 没有这一步，上面那条可能是**恒真**（比如谓词写成了永远找到 `True` 的串）。
    ⚠ 反向：当前真实源码必须读出 `True`（准则 05 双向夹逼）。
    """
    assert _literal_value("AI_SELECT_ENABLED = False\n") is False, (
        "⛔ 谓词认不出「关」那一版 ⇒ 上一条断言没守住东西（翻回去不会变红）")
    assert _literal_value(inspect.getsource(orch)) is True


def test_the_switch_is_actually_wired_to_the_call_site():
    """⭐ 准则 09：**接线 ≠ 生效**，但**没接线就根本谈不上生效**。

    ⚠ 判据：`_stage_decide` 里那道 `if` 必须**逐字**带着这个常量
      —— 否则本文件上面两条守的是一个**没人读的变量**。
    """
    src = inspect.getsource(orch.AgentOrchestrator._stage_decide)
    assert re.search(r"if\s*\(?\s*AI_SELECT_ENABLED\s+and", src), (
        "⛔ `_stage_decide` 的 `if` 里没有 `AI_SELECT_ENABLED` ⇒ 这个常量是死的（零消费者）")


# ── ② ⭐⭐ 第二把开关：无 key ⇒ 工具**短路**（⛔ 连请求都不发）────────────
# ⚠⚠ **探针必须落在闸【下面】**（⚠ 我第一版栽在这）：key 闸逐字住在
#   `IwencaiClient.query_stocks` 的**函数体里**（`if not self.api_key: return None`）
#   ⇒ ⭐ 把 `query_stocks` 整个换掉 = **把闸一起换掉了** ⇒ 替身必然被调到，
#     ⚠ 而那个「被调到」**什么也证明不了**（恒红的判据，长得像"发现了问题"）。
#   ⇒ ⭐ 真正的网络边界是 `IwencaiClient._post(...)` —— 它**在闸下面**。
def _spy_post(monkeypatch):
    """把网络边界 `_post` 换成**只记调用**的替身（⭐ 于是不可能有真请求）。"""
    from src.data.sources import iwencai_client as _IC
    seen = []

    def fake(url, body, headers=None):
        seen.append((url, dict(body or {}), dict(headers or {})))
        return {"status_code": 0, "datas": []}

    monkeypatch.setattr(_IC.IwencaiClient, "_post", staticmethod(fake))
    return seen


# ── ⭐ 2026-10-16 新契约：问财空 ⇒ **回落妙想**（用户逐字采纳）──────────
# ⚠ 落点 = `src/agent/tools/iwencai_query.py::_query_miaoxiang`；影子清单 §7。
# ⚠ 单测**必须替身掉妙想** —— 否则真去连东财 MCP（联网 + 依赖 `~/.claude.json`）。
def _stub_miaoxiang(monkeypatch, rows_payload):
    """替身掉妙想 MCP。`rows_payload=None` ⇒ 模拟「不可用」（`.claude.json` 无配置）。

    ⭐ 传进去的是**远端原样形状**（`{data:[{columns,items}]}`）⇒ 连 `rows()` 展平
      与 `_pick` 的**前缀匹配**（列名带日期后缀）**一起**被测到，
      ⛔ 不是喂一张已经归一化好的假表。
    """
    from src.data.sources.miaoxiang_client import MiaoxiangClient
    calls = []
    if rows_payload is None:
        monkeypatch.setattr(MiaoxiangClient, "available", property(lambda self: False))
        return calls
    monkeypatch.setattr(MiaoxiangClient, "available", property(lambda self: True))

    def fake_screener(self, question):
        calls.append(question)
        return rows_payload

    monkeypatch.setattr(MiaoxiangClient, "screener", fake_screener)
    return calls


_MX_PAYLOAD_1 = {"data": [{
    "columns": ["代码", "名称", "最新价(元)-2026.10.16", "涨跌幅(%)-2026.10.16"],
    "items": [["600519", "贵州茅台", "1700.0", "1.23"]],
}]}


def test_without_the_key_the_iwencai_layer_still_sends_no_request(monkeypatch):
    """⭐⭐ 「那把 **key 闸** 还在」—— 问财那一层**仍然一次请求都不发**。

    ⚠ 本条**没变**，也**必须**没变：我改的是「取空**之后**发生什么」，⛔ 不是闸本身。
    ⚠ 两源都空时工具仍返回 `[]`（所以这里把妙想也替身成「不可用」）。
    """
    monkeypatch.delenv("IWENCAI_API_KEY", raising=False)
    seen = _spy_post(monkeypatch)
    _stub_miaoxiang(monkeypatch, None)              # ⚠ 妙想也不可用
    from src.agent.tools.iwencai_query import query_iwencai_stocks

    assert query_iwencai_stocks("连续涨停的股票") == []
    assert seen == [], (
        "⛔ 无 key 时仍然走到了问财的 `_post` ⇒ 那道 key 闸没了")


def test_without_the_key_the_tool_falls_back_to_miaoxiang(monkeypatch):
    """⭐⭐ 2026-10-16 **新契约**：问财取空 ⇒ 妙想回落**真的产出了候选**。

    ⚠ 这是「接线 ≠ 生效」的**正面**一半：⛔ 不满足于「代码里有那条分支」，
      而是量**它真的出现在返回里**（含 `source_label` ⇒ 运维分得清产源）。
    ⚠ 同时钉住「带日期后缀的列名」这条实测（准则 24：我猜的列名 vs 远端真列名）。
    """
    monkeypatch.delenv("IWENCAI_API_KEY", raising=False)
    _spy_post(monkeypatch)
    calls = _stub_miaoxiang(monkeypatch, _MX_PAYLOAD_1)
    from src.agent.tools.iwencai_query import query_iwencai_stocks

    got = query_iwencai_stocks("连续涨停的股票")
    assert len(calls) == 1, "⛔ 问财空却没落妙想（或落了多次）⇒ 回落分支没接线"
    assert [s["code"] for s in got] == ["600519"], "⛔ 回落的候选没进返回：%r" % (got,)
    assert got[0]["source_label"] == "妙想", "⛔ 没标产源 ⇒ 运维侧分不清问财/妙想"
    assert got[0]["price"] == "1700.0" and got[0]["change_pct"] == "1.23", (
        "⛔ 带**日期后缀**的列名没取到值 ⇒ `_pick` 的前缀匹配坏了")


def test_the_key_gate_is_what_opens_it(monkeypatch):
    """⭐ **反方向**（准则 05）：同一谓词、只翻**输入** ⇒ 判决必须翻转。

    ⚠ 这是「那个空是 key 闸产出的」的**决定性**一半：key 在场时它**确实**越过闸
      —— 而且越过的证据是**请求头里带着它**（⛔ 不是「没报错就算过」）。
    ⛔ `_post` 是替身 ⇒ 仍然**不联网**（本条守的是**控制流**）。
    """
    monkeypatch.setenv("IWENCAI_API_KEY", "__probe_not_a_real_key__")
    seen = _spy_post(monkeypatch)
    # ⚠ 2026-10-16：替身返回 `datas=[]` ⇒ 会走到**回落**那一支 ⇒ 必须把妙想也替身掉，
    #   否则本条会真去连东财 MCP（且断言的是「已越过闸」这件事，⛔ 与妙想无关）。
    _stub_miaoxiang(monkeypatch, {})
    from src.agent.tools.iwencai_query import query_iwencai_stocks

    query_iwencai_stocks("连续涨停的股票")
    assert len(seen) == 1, (
        "⛔ key 在场却**没**走到 `_post` ⇒ ⚠ 上一段那个「空是 key 闸产出的」判错了因"
        "（真因在别处）· 实测 seen=%r" % (seen,))
    _url, _body, _hdrs = seen[0]
    assert _hdrs.get("Authorization") == "Bearer __probe_not_a_real_key__", (
        "⛔ 请求头里没带上那把 key ⇒ 「key 闸」与「发请求」是两件不相干的事")
    assert _body.get("query") == "连续涨停的股票"


# ── ③ ⭐⭐ 端到端：开关=开 + 真工具 + 无 key ⇒ 零信号（⛔ 不抛）──────────
def _fake_agent_with_real_tool():
    """⭐ 哑对象：只提供 `_stage_ai_select` 要的两样东西（⛔ 不跑 `__init__`、⛔ 不碰 DB）。"""
    obj = object.__new__(orch.AgentOrchestrator)

    def _loop(**_kw):                                             # noqa: ARG001
        # ⭐ **真的**调那个工具（⛔ 不是喂一个假的空表）—— 空必须是它自己产出的
        from src.agent.tools.iwencai_query import query_iwencai_stocks
        return {"tool_calls": [{"name": "query_iwencai_stocks",
                                "result": query_iwencai_stocks("连续涨停的股票")}]}

    obj._run_tool_loop = _loop
    from src.agent.fact_checker import FactChecker
    obj._fact_checker = FactChecker()
    return obj


def test_flip_is_no_longer_inert_end_to_end(monkeypatch):
    """⭐⭐ 本文件的**结论，2026-10-16 已改写**（⛔ 未删）：常量 `True` + 真工具 + 无 key
    ⇒ **不再返回 `[]`** —— 它经妙想回落**产出候选**（用户逐字采纳的接线）。

    ⚠ 判据仍**双向**：
      · ✅ **产出了候选**，且 `reason` 标的是**妙想**（⛔ 不是「问财」那个假标签）
      · ⛔ **不抛** `FactCheckRejected`（⭐ 若它抛，调用点会把**今天**记成
        「事实核查未过 ⇒ 本日阻断」= 一条**不存在的事故**，且它落 DB、跨重启可见）
      · ⛔ 问财那一层**仍不联网**（`_post` 替身没被调到 —— ⛔ 别假设，直接量）
    """
    monkeypatch.delenv("IWENCAI_API_KEY", raising=False)
    posted = _spy_post(monkeypatch)
    _stub_miaoxiang(monkeypatch, _MX_PAYLOAD_1)      # ⚠ 替身 ⇒ 单测不联网
    obj = _fake_agent_with_real_tool()
    try:
        sigs = obj._stage_ai_select({}, "STRONG_BULL")
    except orch.FactCheckRejected as e:
        pytest.fail(
            "⛔ 回落产出的候选被记成了**事实核查拒绝** %r ⇒ "
            "账本上会多一条不存在的事故（⚠ 且它落 DB、跨重启可见）"
            % (e.payload.get("warnings"),))
    assert [s["symbol"] for s in sigs] == ["600519"], (
        "⛔ 回落接线后 `_stage_ai_select` 没产出候选：%r ⇒ ⚠ 「接线 ≠ 生效」" % (sigs,))
    assert "妙想" in sigs[0]["reason"], (
        "⛔ `reason` 是假标签（写成「问财」了）：%r ⇒ 运维侧会把产源读反" % (sigs[0]["reason"],))
    assert sigs[0]["score_source"] == "fallback_no_llm_score", (
        "⚠ 兜底常量的标签变了 ⇒ 影子清单 §7.4「仍是形状不是信号」那句要跟着改")
    assert posted == [], (
        "⛔ 这条路径在无 key 时**仍然联了问财的网** ⇒ 侧信道存在（回落不该动问财那一层）")


def test_the_env_probe_the_source_documents_actually_answers(monkeypatch):
    """⭐ 源码注释里写给运维的那条**一行命令**，它取的键就是本文件判的那个。

    ⚠ 为什么值得测：注释里那句 `IWENCAI key present = ...` 是**读者唯一能自己去判
      「今天动没动」的手段** —— ⛔ 若它取的键名与真键名漂了，它会**恒报 False**
      （⭐ 又一条「看起来在工作」的守卫），而**没有任何东西会红**。
    """
    from src.data.sources.iwencai_client import IwencaiClient

    monkeypatch.delenv("IWENCAI_API_KEY", raising=False)
    assert IwencaiClient().api_key is None, (
        "⛔ 无 key 时构造出的 client 仍带着 key ⇒ 注释里那条探针答的不是这件事")

    monkeypatch.setenv("IWENCAI_API_KEY", "__probe_detail__")
    assert IwencaiClient().api_key == "__probe_detail__", (
        "⛔ 设了 `IWENCAI_API_KEY` 而 client 读不到 ⇒ 探针键名与实现**漂了**")
    # ⚠ 顺带钉住：那条命令读的是**同一个键名**（⛔ 不是另一个名字的副本）
    assert re.search(r"IWENCAI_API_KEY", (ROOT / "src" / "agent" / "orchestrator.py")
                     .read_text(encoding="utf-8")), "源码注释里的探针命令不见了"
    assert "IWENCAI_API_KEY" in os.environ  # ⚠ 上一条 setenv 生效（防 monkeypatch 漏改）
