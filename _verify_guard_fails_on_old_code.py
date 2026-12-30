"""自证: 把 `_fetch_sina_kline` 还原成改前的「except Exception 一把抓」版本,
本测试守卫必须 FAIL。不修改工作区文件 —— 只在内存里改源码文本再 exec。

判据:
  - old code 下 456 被吞 → http_456 计数恒 0, 熔断永不打开 → test_http_456_* 必 FAIL
  - old code 下熔断不存在 → 20 次调用会真的发 20 次请求 → test_circuit_blocks_* 必 FAIL
  - old code 下 datalen 硬编码 → 十年区间仍 500 → test_datalen_scales_* 必 FAIL
"""
from __future__ import annotations

import re
import sys
import types
import urllib.error

sys.path.insert(0, r"C:/Users/<USER>\finagent")

SRC_PATH = r"C:/Users/<USER>\finagent\src\data\sources\sina_client.py"
NEW_456_BLOCK = re.compile(
    r"        except urllib\.error\.HTTPError as e:.*?            return pd\.DataFrame\(\)\n"
    r"        except \(_socket\.timeout, TimeoutError\):.*?            return pd\.DataFrame\(\)\n"
    r"        except Exception:\n            _sina_kline_record\(\"net_err\"\)\n            return pd\.DataFrame\(\)\n",
    re.S,
)
OLD_456_BLOCK = "        except Exception:\n            return pd.DataFrame()\n"
CIRCUIT_GUARD = re.compile(
    r"        if _sina_kline_circuit_open\(\):\n"
    r"            _sina_kline_record\(\"circuit_skip\"\)\n"
    r"            return pd\.DataFrame\(\)\n\n"
)


def build_old_module():
    src = open(SRC_PATH, encoding="utf-8").read()
    n1 = len(NEW_456_BLOCK.findall(src))
    n2 = len(CIRCUIT_GUARD.findall(src))
    assert n1 == 1, f"456 分型块匹配 {n1} 次(期望 1)"
    assert n2 == 1, f"熔断守卫匹配 {n2} 次(期望 1)"
    src = NEW_456_BLOCK.sub(OLD_456_BLOCK, src)
    src = CIRCUIT_GUARD.sub("", src)
    src = src.replace("&ma=no&datalen={int(datalen)}", "&ma=no&datalen=500")
    # 还原 datalen 推算(改前不存在该概念 → 恒 500)
    src = src.replace(
        "    n = int(days * 0.72) + 10\n    return max(_SINA_KLINE_DATALEN_MIN, min(_SINA_KLINE_DATALEN_MAX, n))",
        "    return 500")
    # 还原日期归一(改前直接拿原始入参比)
    src = src.replace('        _s = str(start_date).replace("-", "")[:8]\n'
                      '        _e = str(end_date).replace("-", "")[:8]\n',
                      '        _s = start_date\n        _e = end_date\n')
    # ── 第 5 类: 单位闸 ── 还原成「不做 %→分数 换算」(我在改造中真的犯过这个错)
    assert 'float(r.get("turnover") or 0) / 100.0' in src, "快照单位换算未找到"
    src = src.replace('float(r.get("turnover") or 0) / 100.0',
                      'float(r.get("turnover") or 0)')
    assert 'df["turnover"].astype(float) / 100.0' in src, "东财逐只单位换算未找到"
    src = src.replace('df["turnover"].astype(float) / 100.0',
                      'df["turnover"].astype(float)')
    # ── 第 6 类: 移除的两节 ── 还原成「zzshare/akshare 仍在 ETF 链里」
    OLD_TAIL = '                ("etf_em", lambda: self._fetch_daily_etf_em(code, start_date, end_date)),'
    assert OLD_TAIL in src, "etf_em 链节未找到"
    src = src.replace(OLD_TAIL,
                      '                ("zzshare_daily", lambda: _zzshare_daily(code, start_date, end_date)),\n'
                      '                ("akshare_daily", lambda: self._fetch_daily_akshare(code, start_date, end_date)),\n'
                      + OLD_TAIL)
    # ── 第 7 类: 东财熔断 ── 还原成「无熔断守卫」
    assert "        if _em_etf_circuit_open():\n            return pd.DataFrame(columns=daily_cols)\n" in src, \
        "东财熔断守卫未找到"
    src = src.replace(
        "        if _em_etf_circuit_open():\n            return pd.DataFrame(columns=daily_cols)\n", "")
    mod = types.ModuleType("sina_client_old")
    mod.__dict__["__file__"] = SRC_PATH
    exec(compile(src, SRC_PATH + " [OLD] ", "exec"), mod.__dict__)
    mod.__dict__["_OLD_SRC_TEXT"] = src
    return mod


def http_error(code):
    return urllib.error.HTTPError(url="u", code=code, msg="e", hdrs=None, fp=None)


def main() -> int:
    S = build_old_module()
    failures = []

    # ── 断言 1: 456 必须被识别 ──
    S._SINA456_FAILURES = 0
    S._SINA456_OPEN_UNTIL = 0.0
    for k in S._SINA_KLINE_STATS:
        S._SINA_KLINE_STATS[k] = 0
    S._urlopen = lambda req, timeout=None: (_ for _ in ()).throw(http_error(456))
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    for _ in range(S._SINA456_LIMIT):
        sc._fetch_sina_kline("510300", "20260918", "20260918")
    st = S.get_sina_kline_stats()
    print(f"[old code] http_456={st['http_456']} circuit_open={st['circuit_open']}")
    if st["http_456"] != S._SINA456_LIMIT:
        failures.append(f"守卫未识别 456: http_456={st['http_456']} != {S._SINA456_LIMIT}")
    if st["circuit_open"]:
        failures.append("旧代码竟打开了熔断(不该)")

    # ── 断言 2: 熔断期内不得再发请求(旧代码无熔断 → 每次都发) ──
    calls = {"n": 0}

    def _boom(req, timeout=None):
        calls["n"] += 1
        raise http_error(456)

    S._urlopen = _boom
    S._SINA456_FAILURES = 0
    S._SINA456_OPEN_UNTIL = 0.0
    for _ in range(S._SINA456_LIMIT):
        sc._fetch_sina_kline("510300", "20260918", "20260918")
    before = calls["n"]
    for _ in range(20):
        sc._fetch_sina_kline("510050", "20260918", "20260918")
    print(f"[old code] 熔断期内额外发出请求数 = {calls['n'] - before}")
    if calls["n"] - before != 0:
        failures.append(f"旧代码熔断期内仍发出 {calls['n'] - before} 次请求(无退避)")

    # ── 断言 3: datalen 随区间放大 ──
    dl = S._sina_kline_datalen_for("20160101", "20260918")
    print(f"[old code] datalen_for(2016..2026) = {dl}")
    if dl <= 500:
        failures.append(f"旧代码十年区间 datalen={dl}(=500 静默截断)")

    # ── 断言 4: ISO 入参区间过滤 ──
    class _Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self):
            return (b'[{"day":"2026-09-17","open":"4.5","high":"4.6","low":"4.5",'
                    b'"close":"4.55","volume":"100"},{"day":"2026-09-18","open":"4.556",'
                    b'"high":"4.596","low":"4.548","close":"4.582","volume":"200"}]')

    S._urlopen = lambda req, timeout=None: _Resp()
    S._SINA456_FAILURES = 0
    S._SINA456_OPEN_UNTIL = 0.0
    n_iso = len(sc._fetch_sina_kline("510300", "2026-09-18", "2026-09-18"))
    print(f"[old code] ISO 单日入参返回行数 = {n_iso}")
    # 旧代码返回 0 = ISO 被字符串序判成「区间外」= 缺陷; 新代码应返回 1。
    if n_iso != 1:
        failures.append(f"旧代码 ISO 入参返回 {n_iso} 行(期望 1) — "
                        f"对照 test_iso_dates_are_normalized_for_range_filter")

    print()
    if failures:
        print("自证成立 —— 守卫在改前代码上全部 FAIL:")
        for f in failures:
            print("   FAIL:", f)
        return 0
    print("自证不成立 —— 守卫在改前代码上没 FAIL, 说明守卫是空转的")
    return 1


def main_extra() -> int:
    """第 5/6/7 类守卫(单位闸 / 移除的两节 / 东财熔断)的自证。"""
    import pandas as pd

    S = build_old_module()
    failures = []

    # ── 5. 单位闸: 改前快照存百分数(2.66), 列口径是分数(0.0266) ──
    S._ETF_SNAPSHOT_STATE.update(ts=S.time.time(), ttl=3600, date="20260918", rows={
        "510300": {"close": 4.582, "volume": 6297211.0, "turnover": 2.66},
        "159915": {"close": 3.391, "volume": 18523198.0, "turnover": 9.26},
    })
    sc = S.SinaClient(cache_enabled=False, rate_limit_per_minute=0)
    tv = float(sc._fetch_daily_etf_snapshot("510300", "20260918", "20260918").iloc[0]["turnover"])
    ok_snapshot = abs(tv - 0.0266) < 1e-9
    print(f"[old code] 快照 turnover = {tv} (分数口径应为 0.0266)")
    if not ok_snapshot:
        failures.append(f"快照换手率未换算为分数: {tv} != 0.0266 (放大 {tv/0.0266:.0f}×)")

    # 东财逐只同理
    import akshare as ak
    _orig = ak.fund_etf_hist_em
    ak.fund_etf_hist_em = lambda **kw: pd.DataFrame([
        {"日期": "2026-09-18", "开盘": 4.556, "收盘": 4.582, "最高": 4.596, "最低": 4.548,
         "成交量": 6297211.0, "成交额": 2877462543.0, "涨跌幅": 1.1, "换手率": 2.66}])
    try:
        r = sc._fetch_daily_etf_em("510300", "20260918", "20260918")
        em_tv = float(r.iloc[0]["turnover"]) if len(r) else None
    finally:
        ak.fund_etf_hist_em = _orig
    print(f"[old code] 东财逐只 turnover = {em_tv} (分数口径应为 0.0266)")
    if em_tv is not None and abs(em_tv - 0.0266) > 1e-9:
        failures.append(f"东财逐只换手率未换算为分数: {em_tv}")

    # ── 6. 移除的两节: 改前 zzshare/akshare 还在 ETF 链里 ──
    # 用改造后的源码文本(exec 出来的模块没有源文件, inspect.getsource 取不到)
    old_src = S.__dict__["_OLD_SRC_TEXT"]
    i0 = old_src.find("_etf_sources = []")
    i1 = old_src.find("first_success(_etf_sources)")
    assert i0 > 0 and i1 > i0, f"ETF 链切片锚点失效: {i0}, {i1}"
    etf_code = "\n".join(l for l in old_src[i0:i1].splitlines()
                         if not l.strip().startswith("#"))
    # **守卫的守卫**: 切片必须真含链节, 否则「不含 zzshare」恒真 = 空转
    assert "etf_em" in etf_code and "etf_sina_native" in etf_code, \
        "切片没含链节 ⇒ 第 6 类自证是空转的"
    back = [k for k in ("zzshare_daily", "akshare_daily") if k in etf_code]
    print(f"[old code] ETF 链里仍在的「对 ETF 恒 0 行」源 = {back}")
    if back:
        failures.append(f"改前 ETF 链仍含 {back}(对 ETF 恒 0 行, 白付 0.6s + 18s 超时风险)")

    # ── 7. 东财熔断: 改前无守卫 → 20 次调用真的发 20 次请求 ──
    calls = {"n": 0}

    def _boom(**kw):
        calls["n"] += 1
        raise ConnectionError("RemoteDisconnected")

    ak.fund_etf_hist_em = _boom
    try:
        S._EM_ETF_FAILURES = 0
        S._EM_ETF_OPEN_UNTIL = 0.0
        for _ in range(S._EM_ETF_FAIL_LIMIT):
            sc._fetch_daily_etf_em("510300", "20260918", "20260918")
        before = calls["n"]
        for _ in range(20):
            sc._fetch_daily_etf_em("510050", "20260918", "20260918")
        extra = calls["n"] - before
    finally:
        ak.fund_etf_hist_em = _orig
    print(f"[old code] 东财熔断期内额外发出请求数 = {extra}")
    if extra != 0:
        failures.append(f"改前东财源无熔断: 熔断期内仍发出 {extra} 次请求(持续对 WAF 加压)")

    print()
    if failures:
        print("自证成立 —— 第 5/6/7 类守卫在改前代码上全部 FAIL:")
        for f in failures:
            print("   FAIL:", f)
        return 0
    print("自证不成立 —— 这些守卫是空转的")
    return 1


if __name__ == "__main__":
    rc = main()
    print("=" * 70)
    rc2 = main_extra()
    sys.exit(0 if (rc == 0 and rc2 == 0) else 1)
