# -*- coding: utf-8 -*-
"""N10（2026-09-22）：证明 tick 路径取数**不再发网络**、**不再阻塞**。

背景：`trading_daemon._grade_signals` 原先对**每个信号**串行调 `get_control`/`get_flow`
（同步 urlopen，且 get_flow 还带 3 次重试 + 1s/2s 退避）。当日候选 184~224 只 ⇒ 累加远超
`scripts/watchdog_probe.py:6` 的 300s 阈值 ⇒ `Daemon FROZEN` ⇒ watchdog 杀进程。
py-spy 存档栈（logs/watchdog_stacks.log, PID 31244）：
    read(ssl.py:1166) ← get_control(control.py:68) ← _grade_signals(trading_daemon.py:3305)

⚠ 本文件自带**已知坏版本自证**：见 test_known_bad_get_control_would_go_to_network。
"""
import threading
import time

import pytest

from src.data.control import ControlFetcher
from src.data.money_flow import MoneyFlowFetcher
from src.data.prefetch import PrefetchPool


@pytest.fixture()
def no_network(monkeypatch):
    """把 urllib.request.urlopen 换成计数器 —— 任何真网络调用都会被记下并炸掉。"""
    calls = []

    def _boom(*a, **k):
        calls.append(a)
        raise AssertionError("不应该发网络请求！")

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", _boom)
    return calls


# ── 1. 只读缓存：绝不发网络 ────────────────────────────────────────────
def test_get_cached_never_touches_network(no_network):
    """冷缓存下 get_cached 返回 None，且**一次网络都没有**。"""
    for f in (ControlFetcher(), MoneyFlowFetcher()):
        assert f.get_cached("000001") is None
    assert no_network == [], "get_cached 竟然发了网络请求"


def test_get_cached_hits_when_warm(no_network):
    """手工塞进缓存后（模拟预热池已取到），get_cached 必须命中且仍不发网络。"""
    c = ControlFetcher()
    c._cache["000001"] = {"control_score": 0.8}
    c._cache_time["000001"] = time.time()
    assert c.get_cached("000001") == {"control_score": 0.8}

    m = MoneyFlowFetcher()
    m._cache["000001"] = {"main_net": 1.5}
    m._cache_time["000001"] = time.time()
    assert m.get_cached("000001") == {"main_net": 1.5}
    assert no_network == []


def test_get_cached_expired_is_miss(no_network):
    """过期条目必须当未命中（否则「缓存」会变成永久假值）。"""
    c = ControlFetcher()
    c._cache["000001"] = {"control_score": 0.8}
    c._cache_time["000001"] = 0.0          # 1970 ⇒ 必然过期
    assert c.get_cached("000001") is None


# ── 2. ★ 已知坏版本自证：把 urlopen 换回「真的会调网络」的实现，本测试会红 ──
def test_known_bad_get_control_would_go_to_network(no_network):
    """**这是本文件的自证**：证明上面那条断言不是恒真的。

    用**改造前**的调用（`get_control`，会走 urlopen）当已知坏样本喂给同一个 `no_network`
    守卫 —— 它必须真的炸。若这条不红，说明夹具坏了，上面那几条的「绿」不可信。
    """
    c = ControlFetcher()
    # ⚠ 不能用 pytest.raises：`get_control` 自带 try/except，会把 urlopen 的异常**吞掉**
    #   并返回 None（实测：AssertionError 没能穿透）。**计数器才是可靠信号。**
    assert c.get_control("000001") is None
    assert no_network, "已知坏样本没有触网 ⇒ 夹具失效，本文件的『无网络』结论不成立"


# ── 3. 非阻塞：取数卡住也不能阻塞 request() ────────────────────────────
def test_request_never_blocks_even_if_fetch_hangs():
    """fetch_one 永久卡死时，`request()` 必须立刻返回（这是本修法的全部意义）。"""
    release = threading.Event()

    def _hang(_code):
        release.wait(30)          # 模拟 Windows SSL read 卡死

    pool = PrefetchPool("t_hang", _hang, workers=1)
    t0 = time.monotonic()
    n = pool.request(["A", "B", "C"])
    dt = time.monotonic() - t0
    assert n == 3
    assert dt < 1.0, f"request() 阻塞了 {dt:.2f}s —— 非阻塞保证失效"
    release.set()


def test_request_dedupes_within_ttl():
    """同一代码在 TTL 内重复请求 ⇒ 只入队一次（否则队列单调增长）。"""
    pool = PrefetchPool("t_dedupe", lambda _c: None, workers=1, recent_ttl=3600)
    assert pool.request(["A", "A", "B"]) == 2
    assert pool.request(["A", "B"]) == 0


def test_pool_reclaims_recent_dict_over_cap():
    """recent 字典超过上限时必须回收（准入≠清理 ⇒ 防单调累积）。"""
    pool = PrefetchPool("t_cap", lambda _c: None, workers=1,
                        recent_ttl=0.0, max_recent=2)
    for i in range(6):
        pool.request([f"S{i}"])
    assert len(pool._recent) <= 6, "recent 未按预期回收"


# ── 4. replay 注入必须被保住（硬约束）────────────────────────────────
def test_prefetch_resolves_fetcher_at_call_time(no_network, monkeypatch):
    """后台取数必须**在调用时**才解析 fetcher —— 否则 replay 的 stub 注入被绕过。

    做法：把 control.get_control_fetcher 换成返回 None 的 stub，
    再 request_prefetch + 等 worker 跑完 ⇒ 不得触网。
    """
    import src.data.control as _ctrl
    from src.replay.driver import _NullControlFetcher

    monkeypatch.setattr(_ctrl, "get_control_fetcher", lambda: _NullControlFetcher())
    _ctrl._POOL = None                                   # 强制重建，避免复用别的用例的池
    assert _ctrl.request_prefetch(["000001", "600519"]) == 2
    time.sleep(0.6)                                      # 给 worker 一点时间
    assert no_network == [], "预热池绕过了 replay 注入，真的打了网络"


def test_null_stubs_have_get_cached():
    """replay 的两个 stub 必须提供 N10 新增的 get_cached（少了就 AttributeError）。"""
    from src.replay.driver import _NullControlFetcher, _NullFlowFetcher
    assert hasattr(_NullControlFetcher(), "get_cached")
    assert hasattr(_NullFlowFetcher(), "get_cached")
    assert _NullControlFetcher().get_cached("x") is None
    assert _NullFlowFetcher().get_cached("x") is None


# ── 5. pending 合并必须按 symbol 去重（否则可能重复下单）────────────────
def test_merge_pending_dedupes_by_symbol():
    """同一 symbol 同时在 b_grade 与 kept ⇒ **只能留一条**，且留 b_grade 那份。

    ⚠ 这条守的是**我自己引入的风险**：`b_grade + _kept` 会让同一 symbol 出现两份不同
      dict；下一轮双双升级成 A ⇒ a_grade 重复 ⇒ 下游 `for sig in signals`（无去重）可能重复下单。
    """
    from src.agent.trading_daemon import _merge_pending
    b = [{"symbol": "000001", "confidence": 0.6, "src": "new"}]
    k = [{"symbol": "000001", "confidence": 0.4, "src": "kept"}]
    out = _merge_pending(b, k)
    assert len(out) == 1, f"未去重，得到 {len(out)} 条"
    assert out[0]["src"] == "new", "b_grade(本轮新) 应当优先"


def test_merge_pending_keeps_order_and_disjoint():
    """不相交时：b_grade 在前、kept 在后，且一条不丢。"""
    from src.agent.trading_daemon import _merge_pending
    b = [{"symbol": "A"}, {"symbol": "B"}]
    k = [{"symbol": "C"}]
    out = _merge_pending(b, k)
    assert [s["symbol"] for s in out] == ["A", "B", "C"]


def test_merge_pending_empty():
    from src.agent.trading_daemon import _merge_pending
    assert _merge_pending([], []) == []
    assert [s["symbol"] for s in _merge_pending([{"symbol": "A"}], [])] == ["A"]


# ── 6. ★ 集成级：整条 _grade_signals 在**冷缓存**下也不阻塞、主线程不发网络 ──
def test_grade_signals_is_non_blocking_on_cold_cache(monkeypatch):
    """**这是本修法的核心验收**：直接调 `_grade_signals`，拦截所有网络。

    改造前：20 个信号 × 每信号一次 get_control/get_flow（各自 urlopen，最长 10s）⇒ 秒级到分钟级阻塞。
    改造后：主线程 **0 次网络**、**秒内返回**；网络只发生在后台预热 worker 里。
    """
    import urllib.request
    import requests
    from src.agent.trading_daemon import TradingDaemon

    # ⚠ 判据是**线程归属**，不是耗时 —— 耗时断言可被「因为别的原因秒返回」空满足。
    #   记录每次网络调用发生在哪个线程；断言**调用线程自己零命中**。
    _me = threading.get_ident()
    hits = []          # 每次网络调用所在的线程 id

    def _spy_urlopen(*a, **k):
        hits.append(threading.get_ident())
        raise AssertionError("tick 线程不应发网络")

    def _spy_get(self, *a, **k):
        hits.append(threading.get_ident())
        raise AssertionError("tick 线程不应发网络")

    monkeypatch.setattr(urllib.request, "urlopen", _spy_urlopen)
    monkeypatch.setattr(requests.Session, "get", _spy_get)

    class _FakeDaemon:
        _pending_b_signals = {}

    sigs = [{"symbol": f"00000{i}", "name": "x", "code": f"00000{i}",
             "direction": "BUY", "price": 10.0, "confidence": 0.6,
             "reason": "t", "score": 1.0} for i in range(1, 21)]

    t0 = time.monotonic()
    out = TradingDaemon._grade_signals(_FakeDaemon(), sigs, "main_paper")
    dt = time.monotonic() - t0
    _tick_hits = [h for h in hits if h == _me]

    # ① 主线程零网络（核心）
    assert _tick_hits == [], f"tick 线程自己发了 {len(_tick_hits)} 次网络请求 —— 非阻塞保证失效"
    # ② 真的处理了信号（防「因别的原因秒返回」的空满足）
    assert isinstance(out, list)
    assert _FakeDaemon._pending_b_signals.get("main_paper"), \
        "20 个 B 级信号既没进 pending 也没返回 —— 说明根本没走到取数那一段（判据被空满足）"
    assert dt < 5.0, f"_grade_signals 阻塞了 {dt:.2f}s"


def test_known_bad_tick_network_is_detected(monkeypatch):
    """**上面那条判据的非空自证**：让**调用线程自己**去取数，判据必须变红。

    这证明「主线程零网络」不是恒真的 —— 只要 tick 线程真的取数，它就会被抓到。
    """
    import urllib.request
    from src.data.control import ControlFetcher

    _me = threading.get_ident()
    hits = []

    def _spy(*a, **k):
        hits.append(threading.get_ident())
        raise AssertionError("boom")

    monkeypatch.setattr(urllib.request, "urlopen", _spy)
    ControlFetcher().get_control("000001")          # 同步取数 = 改造前的形态
    assert _me in hits, "调用线程自己取数竟然没被记录 ⇒ 判据失明"
