# -*- coding: utf-8 -*-
"""`baostock_client._market_symbol` 的**交易所前缀守卫**（账本 `106` 子项⑤，2026-09-27）。

## 缺陷（⭐ 「隐患被一个默认值挡着，它看起来像不存在」）

原实现 `prefix = "sh" if code[0] in ("5","6","9") else "sz"` ⇒ 对 **北交所（4/8 开头）**
会**静默返回 `sz.830799`** —— ⛔ **一个错误的交易所**。
⚠ 比「查不到」更坏的是「**查到别家的数据**」。

⭐ **实测前提（本文件自带普查）**：`stock_daily` 全部 **7403** 个代码里 **4/8 开头 = 0 个**
⇒ 今天**不可达** ⇒ 这正是「**看不到就不存在**」的错觉：它不是不存在，是**每次都被
那个 `else "sz"` 挡住**（准则 20 的镜像）。

## 判据

| 输入 | 必须 |
|---|---|
| `"830799"` / `"430047"`（4/8 开头） | ⛔ **抛 ValueError**（⛔ 不是 `sz.…`） |
| `"688017"` | `sh.688017`（科创板 → 沪市） |
| `"600519"` | `sh.600519` |
| `"000001"` / `"300750"` | `sz.…`（深市主板/创业板） |
| **真实宇宙每一个代码** | 都不触发那条守卫（= 今天行为不变） |

## 自证（⛔ 不是「我说它更坏」）

`test_old_rule_would_silently_pick_sz` 把**改动前那一行**写成字面量 ⇒
⭐ 必须对 `"830799"` 给出 `sz.830799`（= 证明缺陷真实存在，且新实现**分辨得出**）。
"""
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "data" / "sources" / "baostock_client.py"
DB = Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")


def _fn():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.data.sources.baostock_client import _market_symbol
    return _market_symbol


# ── ① 核心：4/8 必须响亮失败 ─────────────────────────────────────────────────
@pytest.mark.parametrize("bad", ["830799", "430047", "8", "4"])
def test_bj_codes_fail_loudly(bad):
    with pytest.raises(ValueError) as e:
        _fn()(bad)
    assert "北交所" in str(e.value), "⛔ 报错信息要说清是哪一类，⛔ 别只抛个 ValueError"


# ── ② 已有行为不许变（双向：⛔ 别把闸收太紧）────────────────────────────────
@pytest.mark.parametrize("code,expect", [
    ("688017", "sh.688017"),   # 科创板 → 沪
    ("600519", "sh.600519"),   # 沪主板
    ("601318", "sh.601318"),
    ("000001", "sz.000001"),   # 深主板
    ("300750", "sz.300750"),   # 创业板 → 深
    ("002594", "sz.002594"),
])
def test_known_markets_unchanged(code, expect):
    assert _fn()(code) == expect


# ── ③ 真实宇宙普查：守卫今天不该被触发（= 行为不变）────────────────────────
def test_no_code_in_the_real_universe_trips_the_guard():
    """⭐ 用**真实库**普查（只读）。⚠ 库不在 ⇒ skip（⛔ 但 skip 不算通过）。"""
    if not DB.exists():
        pytest.skip("生产库不在本机（⛔ 未验证）")
    con = sqlite3.connect("file:%s?mode=ro" % str(DB).replace("\\", "/"), uri=True)
    try:
        codes = [r[0] for r in con.execute(
            "SELECT DISTINCT code FROM stock_daily").fetchall()]
    finally:
        con.close()
    assert codes, "⚠ 一个代码都没查到 ⇒ 本普查的入口条件不成立"
    bj = [c for c in codes if str(c)[:1] in ("4", "8")]
    assert not bj, (
        "⛔ 宇宙里出现了北交所代码 %s（共 %d 个）⇒ ⭐ 那条守卫**现在会被触发**！\n"
        "   ⇒ 本条的定性（「不可达」）已失效 ⇒ 必须回来给 baostock 补 bj. 分支"
        % (bj[:5], len(bj)))
    f = _fn()
    bad = [c for c in codes if f(c).split(".")[0] not in ("sh", "sz")]
    assert not bad, "⛔ 有代码映射成了未知交易所：%s" % bad[:5]


# ── ④ 自证：改动前那一行**真的**会静默给出 sz. ───────────────────────────────
def test_old_rule_would_silently_pick_sz():
    """⭐⭐ 把改动前的实现写成字面量 ⇒ 必须对 `830799` 给出 `sz.830799`。

    ⚠ 这就是「静默给出错误的交易所」这个前提的入口条件：若旧实现本来就抛异常
    （或给对），本条的定性不成立。
    """
    def old(code):
        prefix = "sh" if code[0] in ("5", "6", "9") else "sz"     # ⚠ 改动前，逐字
        return prefix + "." + code

    assert old("830799") == "sz.830799", \
        "⚠ 旧实现居然没给出 sz. ⇒ 「静默给错交易所」这个前提要重核"
    assert old("000001") == "sz.000001", "⚠ 旧实现对深市本来就是对的"
    # ⭐ 分辨得出：新旧对同一个输入给出【不同】结果（新的抛，旧的给错值）
    with pytest.raises(ValueError):
        _fn()("830799")


# ── ⑤ 接线：docstring 里那句「5/6/9 沪市, 其余深市」不能再是全部事实 ─────────
def test_docstring_discloses_the_bj_gap():
    """⚠ 准则 19：改一个函数，要让**下一个人读它自己的声明**就知道这条边界。"""
    src = SRC.read_text(encoding="utf-8")
    i = src.index("def _market_symbol")
    blk = src[i:i + 1600]
    assert "北交所" in blk, "⛔ docstring 没说北交所这条边界"
    assert re.search(r"7403|4/8", blk), "⛔ docstring 没把【实测前提】写下来"
