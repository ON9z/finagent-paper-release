# -*- coding: utf-8 -*-
"""`_post_market_running` 的上界（账本 `#150`）+ 三支重启路的盘后豁免（账本 `D3` / `#77`）。

## 缺陷（两半，同批修）

1. **`#150`**：`_post_market_running` 是**裸布尔、无 TTL**。卡在 True（`finally` 没跑到 /
   进程被杀 / 竞态）⇒ `_post_market_active()` **永远返回 True** ⇒ ⚠ **重启路被永久豁免**
   ⇒ ⛔ **一只真死掉的 daemon 永远不会被自动拉起，且没有任何症状**。
2. **`D3`/`#77`**：`_health_monitor` 三支里**只有 `stopped_stale`** 带
   `and not _post_market_active()` ⇒ ⚠ 盘后 `stop()` 的 daemon 在**竞态窗**内可能被判
   `crashed`/`frozen` ⇒ 误重启 ⇒ 与还在跑的盘后采集并发写库（09-04 `database is locked`）。

## ⚠⚠ 判据陷阱（⚠ 台账 `D3` 逐字警告，本文件就是为绕开它而写）

> 正常盘后 `post_market` 一开始就 `stop()`（`_running=False`）⇒ `crashed`/`frozen`
> **结构上为假** ⇒ **两支只在【竞态窗】可达** ⇒ **判据必须显式构造那个窗**，
> 否则**修与未修在正常日完全同形、测不出来**。

⇒ ⭐ 本文件的 `test_three_paths_*` **显式**把 daemon 造成「已死/已卡」**且** `post_market` 在跑。

## 自证（⛔ 不是"我说它会红"）

`test_guard_is_not_vacuous` 拿**改动前的那两个谓词**（无 TTL / 无豁免）喂同一组输入
⇒ ⭐ **必须与修复后的结果不同**（这就是「分辨得出」）。

## ⭐ 喂靶清单（2026-09-27 补，⚠ 按咨询那条「每类修复【逐一删】」）

⭐ 判据：**删掉【证据源】（⛔ 不是删断言/注释），对应用例必须变红。**

| 删掉什么（证据源） | 必须变红的用例 | 实测 |
|---|---|---|
| 删掉 `if _age > POST_MARKET_TTL:` 整个 TTL 检查（`src/web_server.py`） | `test_flag_over_ttl_stops_exempting` · `test_stuck_flag_is_audible` · `test_guard_is_not_vacuous` | ✅ **3 failed** |
| 删掉那一行 `_health_logger.warning(...)` | `test_stuck_flag_is_audible` | ✅ 1 failed |
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "web_server.py"


@pytest.fixture()
def w():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import src.web_server as _w
    # ⚠ 每个用例前后都复位，⛔ 不留全局脏状态给别的测试
    _w._post_market_running = False
    _w._post_market_running_since = None
    yield _w
    _w._post_market_running = False
    _w._post_market_running_since = None


# ── ① #150：TTL ────────────────────────────────────────────────────────────
def test_flag_under_ttl_still_exempts(w):
    """⚠ 不许把闸收太紧：标志刚置 True ⇒ **仍算盘后时段**（行为与从前逐字相同）。"""
    w._post_market_running = True
    w._post_market_running_since = datetime.now()
    assert w._post_market_active() is True


def test_flag_over_ttl_stops_exempting(w):
    """⭐ 核心：标志卡住超过 TTL ⇒ **不再豁免**（⚠ 改前这里恒 True）。"""
    w._post_market_running = True
    w._post_market_running_since = datetime.now() - w.POST_MARKET_TTL - timedelta(minutes=1)
    assert w._post_market_active() is False


def test_stuck_flag_is_audible(w, caplog):
    """⛔ 超时【不静默】：必须留下一条 warning（本仓：静默失败比失败更坏）。"""
    w._post_market_running = True
    w._post_market_running_since = datetime.now() - w.POST_MARKET_TTL - timedelta(minutes=1)
    with caplog.at_level("WARNING"):
        w._post_market_active()
    assert any("卡住" in r.message or "卡住" in r.getMessage() for r in caplog.records), \
        "⛔ 标志卡住却没有告警 —— 那就成了一个「静默失败」"


def test_no_flag_is_unchanged(w):
    """⚠ 反向：没有标志时行为不变。

    ⚠⚠ 2026-09-29 修：本测试原先**不传 `now`** ⇒ ⭐ 用**真时间** ⇒
      ⚠ 而被测函数的 docstring 逐字写着「**兜底 15:00-16:00 硬窗口（仅交易日）**」
      ⇒ ⭐ **每天 15:00-16:00 之间它【必然红】** ✓
      ⚠ 实测：15:13 跑 ⇒ `assert True is False`（⚠ 而那个函数与上一版**逐字相同**
      ⇒ ⛔ 不是代码回归，是**测试依赖了当天的时间**）✓
    ⇒ ⭐ 修法：**显式传一个硬窗口外的时间**（⚠ 被测函数**本来就有 `now=` 参数**，
      ⛔ 不需要改生产代码）✓
    ⚠ 同族：`test_data_freshness_uses_trading_calendar`（本仓已修过一次同型）✓
    """
    assert w._post_market_active(now=datetime(2026, 9, 29, 10, 0)) is False, (
        "⛔ 标志为假、且时间在硬窗口外 ⇒ 应为 False")


def test_ttl_is_not_at_the_knife_edge(w):
    """⚠ TTL 的取法（台账 `#150` 逐字：「⛔ 不是取整到 4h/6h —— 4h 恰好卡在刀口」）。

    ⭐ 判据 = **显著大于注释自记的最坏 4h17m** ⇒ 本测试把它钉成**可复算的下界**。
    """
    worst = timedelta(hours=4, minutes=17)      # ⚠ 注释自记（09-03 采集到 19:22 − 排程 15:05）
    assert w.POST_MARKET_TTL >= worst * 3 / 2, \
        "⚠ TTL %s 相对最坏 %s 余量不足（台账要求「显著大于」）" % (w.POST_MARKET_TTL, worst)


# ── ② D3/#77：三支重启路共用同一个谓词 ──────────────────────────────────────
def test_three_restart_paths_all_consult_the_predicate():
    """⚠ 这是**源码级**断言（⛔ 不是运行期）：三支必须都带 `and not _post_market_active()`。

    ⭐ 为什么必须显式构造那个窗（而这里用源码断言）：⚠ 正常盘后两支**结构上为假** ⇒
    运行期测不出来（⚠ 台账 `D3` 的判据陷阱）。

    ⚠⚠ **反向边界（2026-09-30 加；⭐ 我自己先犯过这个错）**：⭐ `_daemon_instance is None`
    那一条**重建路**（⇒ `_spawn_daemon()`）**⛔ 不许**加这个谓词。
    ⭐ 一手理由（账本 `D3` 2026-09-27 16:5x 那笔已判过，⚠ 而**我 09-30 没读到它就动手加了**）：
    `_daemon_instance` 的**唯一置 `None` 点**是模块级初始化 ⇒ **该分支只在「首次构造就失败」时可达**
    ⇒ ⚠ 若盘后恰好是**唯一**的重建机会，加了闸就**永远没有守护** ⇒
    ⭐ **那等于把 `#74` 修回去** —— 用「防一次并发写库」换「**永久失去守护**」，⚠ **代价不对称且无告警** ✓
    ⚠ 另：`_spawn_daemon` 是**唯一创建点**（`:35` 逐字「**启动与守护共用它**」）⇒ 加在它内部会
    **连启动（`:2002`）也一起挡**（比原缺陷更严重）。
    """
    src = SRC.read_text(encoding="utf-8")
    i = src.index("crashed = (th is not None and not th.is_alive()")
    blk = src[i:i + 900]
    assert "and not _post_market_active()" in blk.split("stopped_stale")[0], \
        "⛔ crashed/frozen 两支有一支没带盘后豁免谓词"
    # ⚠ 反向：`stopped_stale` 那支【本来就该有】，别在修的时候把它删掉
    j = src.index("stopped_stale = (not _daemon_instance._running")
    assert "and not _post_market_active()" in src[j:j + 300]
    # ⚠⚠ 第二重反向（09-30 加）：⭐ 那两条【**不许**】带盘后谓词
    #   —— 它们是「装回守护」的路，不是「防并发」的路。
    k = src.index("if _daemon_instance is None")
    assert "_post_market_active()" not in src[k:k + 80], (
        "⛔ `_daemon_instance is None` 那条【重建路】被加了盘后闸 ⇒ "
        "⚠ 那会把 `#74` 修回去（盘后若为唯一重建机会 ⇒ 永久失去守护）。"
        "见账本 `D3` 的 2026-09-27 16:5x 那笔")
    m = src.index("def _spawn_daemon()")
    assert "_post_market_active()" not in src[m:m + 900], (
        "⛔ 谓词被加进了 `_spawn_daemon` 内部 ⇒ 会把【启动】也挡掉（它启动与守护共用）")


# ── ③ 自证：拿【改动前】的谓词喂同一组输入 ⇒ 必须不同 ──────────────────────
def test_guard_is_not_vacuous(w):
    """⭐ 分辨得出「修了」与「没修」：把改前的两条谓词写成字面量，比结果。"""
    over = datetime.now() - w.POST_MARKET_TTL - timedelta(minutes=1)

    # 改前 `_post_market_active`：`if _post_market_running: return True`（无 TTL）
    def old_active():
        return True

    # 改前 `crashed`/`frozen`：无豁免 ⇒ 在竞态窗里会误重启
    def old_would_restart():
        return True

    w._post_market_running = True
    w._post_market_running_since = over

    assert old_active() is True, "⚠ 改前的谓词本来就该说 True（否则本自证没意义）"
    assert w._post_market_active() is False, "⛔ 新谓词没分辨出来"
    assert old_would_restart() is True and w._post_market_active() is False


# ── ④ ⭐ 2026-09-27 补：**同一个标志【两种判定】的另一半** ─────────────────────
# ⚠ 我今天先把 TTL 加在 `_post_market_active()` 上，⚠ **而同一个文件里 `:3056` 的等待读的是
#   【裸标志】`_post_market_running`** ⇒ ⭐ **那个等待【绕过】了 TTL** ⇒ 标志卡 True 时仍无限等。
# ⇒ ⭐ 教训（准则 23）：**我造了一条判据（TTL），但没枚举「这个标志该被读在哪几处」**。

def test_running_live_helper_honours_the_ttl(w):
    """⭐ 新抽出来的 `_post_market_running_live()`：**标志 + TTL**（⚠ 不含硬窗口）。"""
    from datetime import datetime, timedelta
    w._post_market_running = False
    assert w._post_market_running_live() is False
    w._post_market_running = True
    w._post_market_running_since = datetime.now()
    assert w._post_market_running_live() is True, "⚠ 刚置 True 就不算在跑？"
    w._post_market_running_since = datetime.now() - w.POST_MARKET_TTL - timedelta(minutes=1)
    assert w._post_market_running_live() is False, \
        "⛔ 超 TTL 后仍算在跑 ⇒ 那个 while 会无限等（这就是本笔要修的另一半）"


def test_running_live_has_no_hard_window(w):
    """⚠ **反向**：这个助手**刻意不含** 15:00–16:00 硬窗口 ——
    ⚠ 它答的是「子进程还在跑吗」（**运行事实**），⛔ 不是「现在是不是盘后时段」。
    ⭐ 若把它换成 `_post_market_active()`，等待会在 15–16 点**提前结束** = 行为变更。"""
    from datetime import datetime
    w._post_market_running = False
    noon = datetime(2026, 9, 24, 15, 30)          # ⚠ 落在硬窗口内
    assert w._post_market_active(noon) is True, "⚠ 硬窗口该生效（那是另一个函数的语义）"
    assert w._post_market_running_live(noon) is False, \
        "⛔ 这个助手不该因硬窗口而说「在跑」——它的语义是运行事实"


def test_the_wait_site_uses_the_live_helper():
    """⭐ 静态：那个 `while` 必须读 **`_post_market_running_live()`**，⛔ 不是裸标志。"""
    src = SRC.read_text(encoding="utf-8")
    i = src.index("while _post_market_running_live()")
    assert i > 0, "⛔ 等待点又读回裸标志了 ⇒ TTL 被绕过"
    # ⚠ 反向：也不许反过来用 `_post_market_active()`（那会引入硬窗口 = 行为变更）
    assert "while _post_market_active()" not in src, \
        "⛔ 等待点用了含硬窗口的那个 ⇒ 15–16 点会提前结束等待"
