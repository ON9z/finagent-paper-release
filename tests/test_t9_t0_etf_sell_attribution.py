"""`T9` 验收（2026-09-29 · 用户常设授权后的裁决 · 外部复核判 **(b) 只修归因**）。

## 缺陷本体（两侧读码实测，⛔ 不是推断）

- **上层放行**：`src/agent/trading_daemon.py` 逐字
  `is_t0_etf = is_etf and symbol[:3] in ("511", "513", "518")`，
  随后 `if direction == "SELL": if not is_t0_etf:` ⇒ ⭐ **T+0 ETF 跳过 T+1 检查**。
- **下层无条件卡**：`src/simulation/portfolio.py` 逐字
  `if not pos or float(pos["available_qty"]) < quantity:` ⇒
  **当日买入的 T+0 ETF 当日卖出必被拒**，且旧版 `reason` 逐字写
  `Insufficient shares: have 0, need N`。

⇒ ⭐ **静默的不是「丢弃」（它返回了 `False`），是【归因】** ——
它把「策略不允许 T+0」说成了「股份不足」。

## 裁决（外部复核逐字）

「**当前意图取『不做 T+0』；授权是流程裁决，⛔ 不是风险偏好变更**」⇒
⛔ **不改交易行为，只把归因说清** ✓

## 本测试钉两件事（⛔ 都不改生产行为）

1. **行为**：T+0 ETF 当日回转被拒时，`reason` 必须点名**策略**，
   ⛔ 不是「股份不足」；
2. **单一事实源**：两侧的 T+0 判据必须是**同一个元组** ——
   ⭐ **改一边不改另一边 ⇒ 本测试红**（这正是外部复核 Q2 点名的「两处口径」）。

⚠ **双向**（准则 05）：普通标的与 ⭐ **非 T+0 的股票型 ETF（510/512/588/159）**
必须**仍然**报 `Insufficient shares` ——
⭐ 这一半防的是「有人把豁免放宽到全部 ETF」（那是**风险偏好变更**，要找用户点头）。
"""
from __future__ import annotations

import ast
import pathlib
import re
import tempfile
from datetime import date

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DAEMON = ROOT / "src" / "agent" / "trading_daemon.py"
PORTFOLIO = ROOT / "src" / "simulation" / "portfolio.py"

T0_SYMBOLS = ("511880", "513100", "518880")  # 货币 / 跨境 / 商品
NOT_T0 = ("600519", "000001", "510300", "512880", "588000", "159915")


class _FakeRow(dict):
    """`sqlite3.Row` 支持按**列名**取值 ⇒ dict 即可（⭐ 读行按列名，⛔ 不按位置）。"""


class _FakeConn:
    def __init__(self, row):
        self._row = row

    def execute(self, *a, **k):  # noqa: D102
        return self

    def fetchone(self):  # noqa: D102
        return self._row


def _portfolio(available_qty: float):
    """⚠ 只造走到那条闸所必需的三个属性（⛔ 不建 DB、⛔ 不碰生产库）。"""
    from src.simulation.portfolio import PaperPortfolio

    pf = PaperPortfolio.__new__(PaperPortfolio)
    pf._use_sqlite3 = True
    pf._pf_id = 2
    pf._conn = _FakeConn(_FakeRow(total_qty=100.0, available_qty=available_qty, avg_cost=1.0))
    return pf


def _sell(symbol: str, available_qty: float = 0.0, quantity: int = 100) -> dict:
    return _portfolio(available_qty).execute_sell(symbol, 1.0, quantity, date(2026, 9, 29))


def _assert_reason_names_the_policy(out: dict) -> None:
    """⭐ **主断言本体**（⚠ 喂靶测调的是【这同一个函数】，⛔ 不是它的复制品）。"""
    assert out["success"] is False, "被拒这件事本身【不变】（裁决：(b) 只修归因）"
    assert "T0_DISALLOWED_BY_POLICY" in out["reason"], out["reason"]
    assert "Insufficient shares" not in out["reason"], (
        "⛔ 仍把「策略不允许 T+0」说成「股份不足」⇒ 归因没修：" + out["reason"]
    )


@pytest.mark.parametrize("symbol", T0_SYMBOLS)
def test_t0_etf_sell_reason_names_the_policy(symbol: str):
    """⭐ 主断言：T+0 ETF 的当日回转被拒 ⇒ 归因必须点名**策略**。"""
    _assert_reason_names_the_policy(_sell(symbol))


@pytest.mark.parametrize("symbol", NOT_T0)
def test_non_t0_sell_reason_still_says_insufficient(symbol: str):
    """⭐ 反方向（准则 05）：**普通标的与股票型 ETF 必须【仍】报股份不足**。

    ⚠ 这一半才是防「放松」的那一半 —— 单向断言对放宽方向失明。
    """
    out = _sell(symbol)
    assert out["success"] is False
    assert "Insufficient shares" in out["reason"], out["reason"]
    assert "T0_DISALLOWED" not in out["reason"], (
        "⛔ 豁免被放宽到非 T+0 标的（510/512/588/159 是 T+1）—— 那是【风险偏好变更】：" + out["reason"]
    )


def test_insufficient_available_qty_but_some_held_is_still_the_gate():
    """⭐ 闸门本身没被搬走：`available_qty=0` 仍然拒（⛔ 不是「改成看 total_qty」）。"""
    out = _sell("511880", available_qty=0.0, quantity=100)
    assert out["success"] is False
    assert out["order_id"] == 0


def _t0_tuple(path: pathlib.Path) -> tuple[str, ...]:
    src = path.read_text(encoding="utf-8")
    hits = re.findall(r"symbol\[:3\]\s+in\s+(\([^)]*\))", src)
    assert len(hits) == 1, (
        f"⛔ {path.name} 里 `symbol[:3] in (...)` 出现 {len(hits)} 次（期望 1）—— "
        "多出来的那一处就是**没有单一事实源**的新分叉"
    )
    return tuple(ast.literal_eval(hits[0]))


def _assert_same_source(path_a: pathlib.Path, path_b: pathlib.Path) -> None:
    """⭐ **不变量本体**（⚠ 真测试与喂靶测【调的是同一个函数】——
    ⛔ 否则喂靶测的是它的复制品，⛔ 证明不了真那道闸会红）。"""
    side_a = _t0_tuple(path_a)
    side_b = _t0_tuple(path_b)
    assert side_a == side_b, (
        f"⛔ 两侧 T+0 判据不一致：daemon={side_a} portfolio={side_b} —— "
        "⭐ 这正是 `T9` 本体（上层放行 / 下层无条件卡）的复发形状"
    )
    assert set(side_b) == {"511", "513", "518"}, (
        "⚠ 判据本身被改过了。⛔ 改 T+0 豁免面 = 【风险偏好变更】⇒ 归用户点名。"
    )


def test_t0_predicate_has_a_single_source_of_truth():
    """⭐⭐ 两侧判据必须是**同一个元组** —— ⭐ **改一边不改另一边 ⇒ 红**。

    ⚠ 这是外部复核 Q2 点名的形状：「**两处口径没有单一事实源**」。
    ⚠ 本测试⛔ 不去要求「抽成一个常量」（那是**设计决定**）；
    ⭐ 它只钉住**一个可复跑的不变量**：两侧相等。
    """
    _assert_same_source(DAEMON, PORTFOLIO)


def test_guard_would_fail_on_known_bad():
    """⭐ 喂靶（准则 10）：把一侧的元组**故意改坏** ⇒ 上面那道不变量必须红。

    ⚠ 「护栏没喂过靶 = 不知道它会不会红」；
    ⚠ 且**喂靶必须调真那道闸**（⛔ 不是复写一遍断言）—— 否则喂的是复制品。
    """
    src = PORTFOLIO.read_text(encoding="utf-8")
    bad = src.replace('symbol[:3] in ("511", "513", "518")',
                      'symbol[:3] in ("511", "513", "518", "510")')
    assert bad != src, "⛔ 喂靶前提不成立：没找到那句（判据的位置变了 ⇒ 本测试要跟着改）"

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "portfolio_bad.py"
        tmp.write_text(bad, encoding="utf-8")
        with pytest.raises(AssertionError) as ei:
            _assert_same_source(DAEMON, tmp)
        assert "不一致" in str(ei.value), "⛔ 喂靶红了，但红的不是那条不变量：" + str(ei.value)


def test_guard_would_fail_when_the_rule_itself_is_widened():
    """⭐ 喂靶②（另一端）：**判据【方向】改了但两边同步** ⇒ `set` 那一条必须红。

    ⚠ 这是防「两个文件一起被放宽」—— ⭐ 只看「两侧相等」抓不住它（相等仍然成立）。
    """
    src = PORTFOLIO.read_text(encoding="utf-8")
    widened = src.replace('symbol[:3] in ("511", "513", "518")',
                          'symbol[:3] in ("511", "513", "518", "510")')
    with tempfile.TemporaryDirectory() as td:
        a = pathlib.Path(td) / "daemon_widened.py"
        b = pathlib.Path(td) / "portfolio_widened.py"
        a.write_text(widened, encoding="utf-8")
        b.write_text(widened, encoding="utf-8")
        with pytest.raises(AssertionError) as ei:
            _assert_same_source(a, b)
        assert "判据本身被改过" in str(ei.value), "⛔ 放宽方向【没有】红：" + str(ei.value)


# ── 行为那一半的喂靶：把源码**还原成修前那一版**，在内存里加载它，看主断言会不会红 ──
_NEW_BLOCK = (
    '                if _is_t0_etf:\n'
    '                    _why = (f"T0_DISALLOWED_BY_POLICY: T+1 available_qty gate; "\n'
    '                            f"have={_avail}, need={quantity}")\n'
    '                else:\n'
    '                    _why = f"Insufficient shares: have {_avail}, need {quantity}"\n'
)
_OLD_BLOCK = '                _why = f"Insufficient shares: have {_avail}, need {quantity}"\n'


def test_behavior_assertion_would_have_caught_the_old_code():
    """⭐⭐ 喂靶（准则 10）：**修前那一版**必须让主断言变红 —— ⚠ 且这一条要真跑。

    ⚠ 做法：拿**当前源码**把那 5 行换回修前的 1 行，写进临时文件，
    用 `importlib` 以**独立模块名**加载 ⇒ 直接拿它造组合、调 `execute_sell`。
    ⭐ 这样量的是【真代码路径】，⛔ 不是复写一遍断言。
    """
    import importlib.util

    src = PORTFOLIO.read_text(encoding="utf-8")
    assert _NEW_BLOCK in src, "⛔ 喂靶前提不成立：找不到新的 `_why` 分支（它被改过 ⇒ 本测试要跟着改）"
    old_src = src.replace(_NEW_BLOCK, _OLD_BLOCK)
    assert old_src != src

    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "_pf_old_for_t9.py"
        p.write_text(old_src, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("_pf_old_for_t9", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        pf = mod.PaperPortfolio.__new__(mod.PaperPortfolio)
        pf._use_sqlite3 = True
        pf._pf_id = 2
        pf._conn = _FakeConn(_FakeRow(total_qty=100.0, available_qty=0.0, avg_cost=1.0))
        got = pf.execute_sell("511880", 1.0, 100, date(2026, 9, 29))

    assert "Insufficient shares" in got["reason"], (
        "⛔ 还原出来的【不是】修前那一版，喂靶无效：" + got["reason"]
    )
    # ⭐ 决定性的一句：**主断言本体**在修前那一版上确实会红
    #   ⚠ 它红在【第一条】（`T0_DISALLOWED_BY_POLICY in reason`）—— ⭐ 那正是本缺陷的名字
    #   ⛔ 别写死「红在最后一条」：断言是**按顺序**判的，写死就会误判成「闸没红」
    with pytest.raises(AssertionError) as ei:
        _assert_reason_names_the_policy(got)
    assert "T0_DISALLOWED_BY_POLICY" in str(ei.value), (
        "⛔ 红了，但红的不是本缺陷那条判据：" + str(ei.value)
    )
