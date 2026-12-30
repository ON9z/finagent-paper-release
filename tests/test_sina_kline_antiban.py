"""新浪 K线 456 反爬熔断 + datalen 推算 + ETF 批量快照日期守卫 的守卫测试。

背景(2026-09-19 实测):
  改前 `_fetch_sina_kline` 用 `except Exception: return 空 DataFrame` 一把抓,
  **HTTP 456(IP 级反爬)与「该代码无数据」在调用方看来完全一样** ⇒ 被封时链只会静默
  逐个降级, 而 baostock 恰好在盘后 17:0x 实测宕机(09-18 日志 3 次 `10002007 网络接收
  错误`) ⇒ 两个故障叠加时无人知道。

本测试用**已知坏样本**(伪造的 HTTPError 456 / 429 / 空响应)自证守卫会 FAIL:
  - 456 必须被识别、计数、并最终打开熔断;
  - 熔断打开后**不得再发出请求**(真正的退避, 而非换个姿势继续打);
  - 空响应(无数据)**不得**触发熔断(否则一批退市 ETF 会误触发)。
"""

from __future__ import annotations

import urllib.error

import pandas as pd
import pytest

import src.data.sources.sina_client as S


@pytest.fixture(autouse=True)
def _reset_antiban_state():
    """每个用例前把模块级熔断/计数状态复位, 避免用例间串味。"""
    def _reset():
        S._SINA456_FAILURES = 0
        S._SINA456_OPEN_UNTIL = 0.0
        S._SINA456_LAST_TS = 0.0
        for k in S._SINA_KLINE_STATS:
            S._SINA_KLINE_STATS[k] = 0
        S._ETF_SNAPSHOT_STATE.update(ts=0.0, ttl=0.0, date=None, rows={})
    _reset()
    yield
    _reset()


def _http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url="https://money.finance.sina.com.cn/x", code=code, msg="err", hdrs=None, fp=None
    )


# ── 1. 已知坏样本: HTTP 456 必须被识别并最终熔断 ──────────────────────────────

def test_http_456_is_classified_and_opens_circuit(monkeypatch):
    """连续 456 → 计数正确 + 熔断打开。改前这条必 FAIL(456 被 except 吞掉, 计数恒 0)。"""
    calls = {"n": 0}

    def _boom(req, timeout=None):
        calls["n"] += 1
        raise _http_error(456)

    monkeypatch.setattr(S, "_urlopen", _boom)
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    for _ in range(S._SINA456_LIMIT):
        assert sc._fetch_sina_kline("510300", "20260918", "20260918").empty

    stats = S.get_sina_kline_stats()
    assert stats["http_456"] == S._SINA456_LIMIT
    assert stats["circuit_open"] is True
    assert stats["cooldown_remaining_s"] > 0
    assert stats["last_456_ts"] is not None
    # 熔断期间的成功率为 0(真发出了 _SINA456_LIMIT 次, 全部 456)
    assert stats["ok_rate"] == 0.0


def test_circuit_blocks_further_requests(monkeypatch):
    """熔断打开后必须**停止发请求**(退避)。改前没有熔断 → calls 会随调用次数线性增长。"""
    calls = {"n": 0}

    def _boom(req, timeout=None):
        calls["n"] += 1
        raise _http_error(456)

    monkeypatch.setattr(S, "_urlopen", _boom)
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    for _ in range(S._SINA456_LIMIT):
        sc._fetch_sina_kline("510300", "20260918", "20260918")
    assert S._sina_kline_circuit_open() is True
    calls_before = calls["n"]

    # 冷却期内再打 20 次: 一次都不应该真的发出去
    for _ in range(20):
        assert sc._fetch_sina_kline("510050", "20260918", "20260918").empty

    assert calls["n"] == calls_before, "熔断期内仍在向被封 IP 发请求 = 退避失效"
    assert S.get_sina_kline_stats()["circuit_skip"] == 20


def test_ok_rate_excludes_circuit_skip(monkeypatch):
    """成功率的分母只能是**真发出的请求**; circuit_skip 没发请求, 不能拉低 ok_rate。"""
    def _boom(req, timeout=None):
        raise _http_error(456)

    monkeypatch.setattr(S, "_urlopen", _boom)
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    for _ in range(S._SINA456_LIMIT):
        sc._fetch_sina_kline("510300", "20260918", "20260918")
    for _ in range(5):
        sc._fetch_sina_kline("510050", "20260918", "20260918")

    stats = S.get_sina_kline_stats()
    assert stats["circuit_skip"] == 5
    assert stats["ok_rate"] == 0.0  # 3/3 发出全是 456, 不是 3/(3+5)


# ── 2. 反向守卫: 不该触发熔断的样本不能触发 ──────────────────────────────────

def test_empty_response_does_not_open_circuit(monkeypatch):
    """空响应(退市 ETF 无数据)**绝不能**触发 456 熔断 —— 否则一批退市代码会误封自己。"""
    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"null"

    monkeypatch.setattr(S, "_urlopen", lambda req, timeout=None: _Resp())
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    for code in ("510331", "510361", "510451", "511601", "511651"):
        assert sc._fetch_sina_kline(code, "20260918", "20260918").empty

    stats = S.get_sina_kline_stats()
    assert stats["empty"] == 5
    assert stats["http_456"] == 0
    assert stats["circuit_open"] is False


def test_classification_distinguishes_456_from_429(monkeypatch):
    """456 与 429 分开计数(前者是 IP 级反爬, 后者是限速), 且都参与熔断; 500 不参与。"""
    seq = iter([456, 429, 500])

    def _boom(req, timeout=None):
        raise _http_error(next(seq))

    monkeypatch.setattr(S, "_urlopen", _boom)
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    sc._fetch_sina_kline("510300", "20260918", "20260918")
    sc._fetch_sina_kline("510300", "20260918", "20260918")
    sc._fetch_sina_kline("510300", "20260918", "20260918")

    stats = S.get_sina_kline_stats()
    assert stats["http_456"] == 1
    assert stats["http_429"] == 1
    assert stats["http_err"] == 1
    # 500 不是限流信号, 不该单独开熔断(此时连续限流计数=2 < LIMIT=3)
    assert stats["circuit_open"] is False


def test_success_resets_consecutive_counter(monkeypatch):
    """成功一次要清零**连续**限流计数 —— 否则全天零散的 456 会累积成假熔断。"""
    resp = b'[{"day":"2026-09-18","open":"4.556","high":"4.596","low":"4.548","close":"4.582","volume":"629721123"}]'

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return resp

    mode = {"fail": True}

    def _maybe(req, timeout=None):
        if mode["fail"]:
            raise _http_error(456)
        return _Resp()

    monkeypatch.setattr(S, "_urlopen", _maybe)
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    for _ in range(S._SINA456_LIMIT - 1):
        assert sc._fetch_sina_kline("510300", "20260918", "20260918").empty
    mode["fail"] = False
    assert len(sc._fetch_sina_kline("510300", "20260918", "20260918")) == 1
    mode["fail"] = True
    for _ in range(S._SINA456_LIMIT - 1):
        sc._fetch_sina_kline("510300", "20260918", "20260918")

    assert S.get_sina_kline_stats()["circuit_open"] is False, "成功未清零连续计数"


# ── 3. datalen 推算 (修 datalen=500 静默截断) ────────────────────────────────

def test_datalen_scales_with_window():
    assert S._sina_kline_datalen_for("20260918", "20260918") == S._SINA_KLINE_DATALEN_MIN
    wide = S._sina_kline_datalen_for("20160101", "20260918")
    assert wide > 500, "十年区间仍要 500 根 = 静默截断未修"
    assert wide <= S._SINA_KLINE_DATALEN_MAX
    # ISO 与 YYYYMMDD 必须同解 —— 不同解会让同一区间取到不同长度的序列
    assert S._sina_kline_datalen_for("2026-09-18", "2026-09-18") == \
        S._sina_kline_datalen_for("20260918", "20260918")
    # 不可解析的输入退回默认(不放大请求)
    assert S._sina_kline_datalen_for("bad", "worse") == S._SINA_KLINE_DATALEN_DEFAULT


def test_iso_dates_are_normalized_for_range_filter(monkeypatch):
    """ISO 入参不得让整个区间被判成「区间外」。

    '20260918' < '2026-09-18' 在字符串序下为真 ⇒ 归一前 ISO 入参会静默返回空。
    """
    resp = (b'[{"day":"2026-09-17","open":"4.5","high":"4.6","low":"4.5","close":"4.55","volume":"100"},'
            b'{"day":"2026-09-18","open":"4.556","high":"4.596","low":"4.548","close":"4.582","volume":"200"}]')

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return resp

    monkeypatch.setattr(S, "_urlopen", lambda req, timeout=None: _Resp())
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    iso = sc._fetch_sina_kline("510300", "2026-09-18", "2026-09-18")
    assert len(iso) == 1, "ISO 入参被当成区间外 = 静默返回空(与「无数据」不可区分)"
    assert iso.iloc[0]["date"] == "20260918"


# ── 4. ETF 批量快照的日期守卫 (宁可慢, 不可用错日期的数据) ────────────────────

def test_snapshot_rejects_multi_day_window(monkeypatch):
    """快照只有一天 ⇒ 多日请求必须拒绝, 不能拿一天的数据冒充一段区间。"""
    S._ETF_SNAPSHOT_STATE.update(ts=S.time.time(), ttl=3600, date="20260918",
                                 rows={"510300": {"close": 4.582, "volume": 1}})
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    assert sc._fetch_daily_etf_snapshot("510300", "20260901", "20260918").empty


def test_snapshot_rejects_date_mismatch(monkeypatch):
    """快照数据日期 ≠ 请求日期 ⇒ 必须返回空(让链走真历史源), 不得张冠李戴。"""
    S._ETF_SNAPSHOT_STATE.update(ts=S.time.time(), ttl=3600, date="20260917",
                                 rows={"510300": {"close": 4.582, "volume": 1}})
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    assert sc._fetch_daily_etf_snapshot("510300", "20260918", "20260918").empty


def test_snapshot_answers_matching_single_day():
    """日期吻合的单日请求 → 正常应答, 且成交量按「手→股」×100。"""
    S._ETF_SNAPSHOT_STATE.update(ts=S.time.time(), ttl=3600, date="20260918", rows={
        "510300": {"open": 4.556, "high": 4.596, "low": 4.548, "close": 4.582,
                   "volume": 6297211.0, "amount": 2877462543.0, "turnover": 2.66,
                   "pre_close": 4.532, "change_pct": 1.1},
    })
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    df = sc._fetch_daily_etf_snapshot("510300", "20260918", "20260918")

    assert len(df) == 1
    r = df.iloc[0]
    assert float(r["close"]) == 4.582
    assert float(r["volume"]) == 629721100.0, "东财成交量单位=手, 未 ×100 会与别的源差 100 倍"
    assert float(r["amount"]) == 2877462543.0
    assert float(r["turnover"]) == pytest.approx(0.0266), \
        "东财换手率是百分数, 列口径是分数 ⇒ 必须 ÷100"
    assert r["date"] == "20260918"


def test_snapshot_turnover_is_fraction_not_percent():
    """单位闸: 东财「换手率」=百分数(2.66), `stock_daily.turnover` 列口径=分数(0.0266)。

    锚点:`screening.py:72-75`「turnover 单位「分数」(0.03=3%)」+ `baostock_client.py:201`
    的 `/100`。实测三源同口径(2026-09-18): 东财 2.66 / baostock turn 2.656929。
    不除 100 的后果不是「差一点」, 而是: ①列内出现两种量纲混用;
    ②`turnover>0.01` 这类闸门(活跃池/筛选)被静默放宽到「几乎全通过」。
    """
    S._ETF_SNAPSHOT_STATE.update(ts=S.time.time(), ttl=3600, date="20260918", rows={
        "510300": {"close": 4.582, "volume": 6297211.0, "turnover": 2.66},
        "159915": {"close": 3.391, "volume": 18523198.0, "turnover": 9.26},
    })
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    for code, pct in (("510300", 2.66), ("159915", 9.26)):
        df = sc._fetch_daily_etf_snapshot(code, "20260918", "20260918")
        tv = float(df.iloc[0]["turnover"])
        assert tv == pytest.approx(pct / 100.0), f"{code} turnover 未按分数口径存储(得到 {tv})"
        # 量纲自证: 分数口径下换手率必然 <1(100%); 百分数口径下会 >1
        assert tv < 1.0, f"{code} turnover={tv} ≥1 说明存的是百分数"


def test_snapshot_unknown_code_returns_empty():
    S._ETF_SNAPSHOT_STATE.update(ts=S.time.time(), ttl=3600, date="20260918",
                                 rows={"510300": {"close": 4.582}})
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    assert sc._fetch_daily_etf_snapshot("159999", "20260918", "20260918").empty


# ── 5. 链结构: ETF 链必须含新增的两源, 且顺序固定 ───────────────────────────

def test_etf_chain_contains_new_sources_in_order():
    """锁住 ETF 链的成员与相对顺序 —— 防未来重构把它悄悄改回去。"""
    import inspect
    src = inspect.getsource(S.SinaClient.get_stock_daily)
    i_etf = src.find('code[0] in ("1", "5")')
    assert i_etf > 0
    branch = src[i_etf:]
    order = [branch.find(k) for k in (
        "etf_snapshot_em", "etf_sina_native", "etf_sina",
        "baostock_daily", "tencent_daily", "etf_em",
    )]
    assert all(i >= 0 for i in order), f"ETF 链缺源: {order}"
    assert order == sorted(order), f"ETF 链顺序被改动: {order}"


def _etf_chain_code_text(src: str) -> str:
    """从 `get_stock_daily` 源码文本里切出 **ETF 链的代码区**(去注释)。

    切法必须锚在 `_etf_sources = []` 与 `first_success(_etf_sources)` 之间 ——
    若图省事用 `split("_etf_sources")[-1]`, 取到的是 `first_success(_etf_sources)`
    之后的 `)` , 断言会**恒真**变成空转守卫(本文件初版就是这个错, 已修)。
    """
    i0 = src.find("_etf_sources = []")
    i1 = src.find("first_success(_etf_sources)")
    assert i0 > 0 and i1 > i0, f"ETF 链切片锚点未找到: {i0}, {i1}"
    return "\n".join(l for l in src[i0:i1].splitlines()
                     if not l.strip().startswith("#"))


def test_etf_chain_slice_anchor_is_not_vacuous():
    """**守卫的守卫**: 切片必须真的包含链节, 否则下面的断言是空转的。

    空转的表现: 切出一段空文本 →「不含 zzshare」恒真 → 永远绿。
    这里用「已知必然存在的 `etf_em` 必须被切到」把它钉死。
    """
    import inspect
    code = _etf_chain_code_text(inspect.getsource(S.SinaClient.get_stock_daily))
    assert "etf_em" in code, "切片没含链节 ⇒ 下面的移除断言是空转守卫"
    assert "etf_sina_native" in code and "tencent_daily" in code


def test_etf_chain_dropped_dead_for_etf_sources():
    """`zzshare_daily` / `akshare_daily` 对 ETF 恒 0 行(实测 6/6 + 一次 18.13s 超时),
    已于 2026-09-19 从 **ETF** 链移除。股票链必须仍在用它们(不能误删全局)。"""
    import inspect
    src = inspect.getsource(S.SinaClient.get_stock_daily)
    i_etf = src.find('code[0] in ("1", "5")')
    i_stock = src.find("        else:", i_etf)
    assert i_etf > 0 and i_stock > i_etf
    stock_branch = src[i_stock:]

    etf_code = _etf_chain_code_text(src)
    assert "zzshare_daily" not in etf_code and "akshare_daily" not in etf_code, \
        f"对 ETF 恒 0 行的源又回到 ETF 链里了: {etf_code}"
    assert "zzshare_daily" in stock_branch and "akshare_daily" in stock_branch, \
        "股票链不该被连带删除"


def test_em_etf_circuit_breaker_stops_requests(monkeypatch):
    """东财 ETF K线熔断: 连续失败 N 次后必须停止发请求。

    依据实测: push2his 连打 ~10 次后从「正常」退化为「全窗口 ConnectionError」,
    20min 未恢复。链尾源被反复触发 = 持续对正在封我们的 WAF 加压。
    """
    calls = {"n": 0}

    def _boom(**kwargs):
        calls["n"] += 1
        raise ConnectionError("RemoteDisconnected")

    S._EM_ETF_FAILURES = 0
    S._EM_ETF_OPEN_UNTIL = 0.0
    import akshare as ak
    monkeypatch.setattr(ak, "fund_etf_hist_em", _boom, raising=False)

    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    for _ in range(S._EM_ETF_FAIL_LIMIT):
        assert sc._fetch_daily_etf_em("510300", "20260918", "20260918").empty
    assert S._em_etf_circuit_open() is True

    before = calls["n"]
    for _ in range(20):
        assert sc._fetch_daily_etf_em("510050", "20260918", "20260918").empty
    assert calls["n"] == before, "熔断期内仍在向 push2his 发请求 = 退避失效"

    S._EM_ETF_FAILURES = 0
    S._EM_ETF_OPEN_UNTIL = 0.0


def test_em_etf_success_resets_circuit(monkeypatch):
    """偶发失败(1~2 次)不得累积成假熔断 —— 中间成功一次就要清零。"""
    import akshare as ak

    seq = {"ok": False}

    def _flaky(**kwargs):
        if not seq["ok"]:
            raise ConnectionError("RemoteDisconnected")
        return pd.DataFrame([{"日期": "2026-09-18", "开盘": 4.556, "收盘": 4.582,
                              "最高": 4.596, "最低": 4.548, "成交量": 6297211.0,
                              "成交额": 2877462543.0, "涨跌幅": 1.1, "换手率": 2.66}])

    monkeypatch.setattr(ak, "fund_etf_hist_em", _flaky, raising=False)
    S._EM_ETF_FAILURES = 0
    S._EM_ETF_OPEN_UNTIL = 0.0
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)

    for _ in range(S._EM_ETF_FAIL_LIMIT - 1):
        assert sc._fetch_daily_etf_em("510300", "20260918", "20260918").empty
    seq["ok"] = True
    assert len(sc._fetch_daily_etf_em("510300", "20260918", "20260918")) == 1
    assert S._em_etf_circuit_open() is False, "成功未清零连续失败计数"

    S._EM_ETF_FAILURES = 0
    S._EM_ETF_OPEN_UNTIL = 0.0


def test_em_etf_units_are_hand_and_percent_corrected(monkeypatch):
    """东财逐只 K线的单位换算: 成交量手→股 ×100, 换手率 %→分数 ÷100。

    ⚠ 这两条是**按 fund_etf_spot_em 的已抽验口径类推**(该端点全程 blocked, 未独立抽验),
    本测试锁住的是「换算确实做了」, 不是「换算系数已被本端点验证」。
    """
    import akshare as ak
    monkeypatch.setattr(ak, "fund_etf_hist_em", lambda **kw: pd.DataFrame([
        {"日期": "2026-09-17", "开盘": 4.5, "收盘": 4.532, "最高": 4.6, "最低": 4.5,
         "成交量": 5000000.0, "成交额": 2.2e9, "涨跌幅": 0.7, "换手率": 2.13},
        {"日期": "2026-09-18", "开盘": 4.556, "收盘": 4.582, "最高": 4.596, "最低": 4.548,
         "成交量": 6297211.0, "成交额": 2877462543.0, "涨跌幅": 1.1, "换手率": 2.66},
    ]), raising=False)

    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    df = sc._fetch_daily_etf_em("510300", "20260918", "20260918")
    assert len(df) == 1
    r = df.iloc[0]
    assert float(r["volume"]) == 629721100.0, "成交量未 ×100(手→股)"
    assert float(r["turnover"]) == pytest.approx(0.0266), "换手率未 ÷100(%→分数)"
    assert float(r["turnover"]) < 1.0, "换手率 ≥1 说明存的是百分数"
    # pre_close 用全量序列 shift, 单日取数也要拿到真前收(不能是 0)
    assert float(r["pre_close"]) == 4.532


def test_pipeline_health_fields_never_break_collection(monkeypatch):
    """pipeline 里的反爬统计必须**失败也不影响采集**(统计是观测, 不是采集的前提)。"""
    import src.data.sources.sina_client as SC

    def _boom():
        raise RuntimeError("stats broken")

    monkeypatch.setattr(SC, "get_sina_kline_stats", _boom)
    src_txt = open(SC.__file__, encoding="utf-8").read()
    # pipeline 侧必须把它包在 try 里 —— 静态断言, 防止未来有人把 try 去掉
    import inspect
    from src.data import pipeline as _pl
    pl_src = inspect.getsource(_pl.DailyPipeline.fetch_market_data)
    assert "get_sina_kline_stats" in pl_src
    assert pl_src.count("try:") > 0 and "except Exception as _e_stats" in pl_src, \
        "反爬统计未包在 try/except 里 ⇒ 统计一坏就拖垮采集"
    assert src_txt  # 保持对 sina_client 的引用(monkeypatch 目标存在性)


def test_multi_day_request_walks_the_chain_without_snapshot(monkeypatch):
    """多日请求: 快照源**根本不入链**, 因此不会在 source_chain 里留下假失败。

    设计性拒绝(快照只有一天)若被记成 fail, 观测封禁用的源健康度就被污染成噪声。
    """
    import src.data.sources.source_chain as SC

    SC._source_stats.clear()
    calls = {"snapshot": 0, "native": 0}

    def _no_snapshot(*a, **k):
        calls["snapshot"] += 1
        return pd.DataFrame()

    monkeypatch.setattr(S.SinaClient, "_fetch_daily_etf_snapshot", _no_snapshot)
    monkeypatch.setattr(S.SinaClient, "_fetch_daily_etf_sina_native",
                        lambda self, c, s, e: (calls.__setitem__("native", calls["native"] + 1)
                                               or pd.DataFrame([{
                                                   "date": "20260105", "open": 1.0, "high": 1.0,
                                                   "low": 1.0, "close": 1.0, "volume": 1.0,
                                                   "amount": 1.0, "change_pct": 0.0,
                                                   "turnover": 0.0, "pre_close": 1.0}])))
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    df = sc.get_stock_daily("510300", "20260101", "20260918")

    assert calls["snapshot"] == 0, "多日请求不应触达快照源"
    assert calls["native"] == 1
    assert len(df) == 1
    assert "etf_snapshot_em" not in SC.get_stats(), "设计性拒绝污染了源健康度统计"
