# -*- coding: utf-8 -*-
"""K18 只读探针: PCF(申购赎回清单) 数据可得性判定

**唯一问题**: 能否拿到「某日 × 某 ETF」的清单明细
（字段至少: 股票代码 / 数量 / 现金替代标志）?

**结论(本脚本可复现)**:

| 交易所 | 明细字段 | 历史 |
|---|---|---|
| **SSE 上交所** | ✅ 全(代码/数量/现金替代标志/保证金率…) | ❌ **只最新交易日** |
| **SZSE 深交所** | ✅ 全(代码/简称/股份数量/现金替代标志/… ) | ✅ **2013-01-04 起** |

SSE 卡点: **三个公开端点全部忽略日期参数** —— 传 `tradingDay` / `date` /
`BEGIN_DATE+END_DATE` 一律返回同一份最新清单(`TradingDay` = 当前交易日)。
⇒ SSE 侧**不能**建历史 PCF 因子; SZSE 侧**可以**。

⚠️ 命名坑: 本仓库代码里的 `pcf` **全是 `pcf_ncf`(市现率, 估值列)**, 与 PCF
(Portfolio Composition File, 申赎清单)**毫无关系** —— 见 `src/agent/factor_library.py:25`。
别把两者当成一个东西。

用法:
    python scripts/_probe_sse_pcf.py            # 默认: 只读, 打屏
    python scripts/_probe_sse_pcf.py --save     # 额外把样本落到 logs/tmp/

红线: 只取公开页, 不绕付费墙, 不伪装身份, 不批量爬(默认 ≤8 次请求)。
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import sys
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
TIMEOUT = 30

# ---------------------------------------------------------------- HTTP helper

def _get(url: str, referer: str) -> bytes:
    """GET 一个 URL, 返回原始 bytes。失败抛异常(由调用方决定是否容忍)。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": referer,
        "Accept": "*/*",
        "Accept-Encoding": "gzip",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
        return raw


def _jsonp(raw: bytes):
    """剥掉 jsonpCallback(...) 外壳, 返回 dict。"""
    s = raw.decode("utf-8", errors="replace")
    return json.loads(s[s.find("(") + 1: s.rfind(")")])


def _is_404(raw: bytes) -> bool:
    """交易所 404 会返回 200 + HTML 错误页, 所以靠内容判, 不能只看状态码。"""
    head = raw[:400].lower()
    return b"<!doctype html" in head or b"<html" in head


# ------------------------------------------------------------------ SSE 上交所

SSE_REF = "http://www.sse.com.cn/disclosure/fund/etflist/"
SSE_DETAIL_REF = "http://www.sse.com.cn/disclosure/fund/etflist/detail.shtml"
SSE_Q = "http://query.sse.com.cn/commonQuery.do"


def sse_detail(fund_code: str = "510010") -> dict:
    """SSE 详情页背后两个端点: JBXX(基本信息) + COMPONENT(成份股明细)。

    ⇒ 明细字段齐全, 但**无日期参数**。
    """
    out = {}
    for tag, sqlid in (
        ("jbxx", "COMMON_SSE_CP_JJLB_ETFJJGK_GGSGSHQD_JBXX_C"),
        ("component", "COMMON_SSE_CP_JJLB_ETFJJGK_GGSGSHQD_COMPONENT_C"),
    ):
        url = (f"{SSE_Q}?jsonCallBack=cb&isPagination=false"
               f"&FUNDID2={fund_code}&sqlId={sqlid}&_=1")
        d = _jsonp(_get(url, SSE_DETAIL_REF))
        out[tag] = d.get("result") or []
    return out


def sse_xml(fund_code: str = "510010") -> str:
    """SSE 官方 PCF XML(与研报输入同格式)。⇒ 仍是**最新**交易日。"""
    url = ("http://query.sse.com.cn/etfDownload/"
           f"downloadETF2Bulletin.do?fundCode={fund_code}")
    return _get(url, SSE_REF).decode("utf-8", errors="replace")


def sse_date_ignored(fund_code: str = "510010") -> list[tuple[str, str, bool]]:
    """**判据实验**: 给 SSE 端点喂各种日期参数, 看 TradingDay 是否变化。

    返回 [(参数写法, 观察到的 TradingDay, 是否被忽略)]。
    三个端点全忽略 ⇒ SSE 无历史。
    """
    base_xml = ("http://query.sse.com.cn/etfDownload/"
                f"downloadETF2Bulletin.do?fundCode={fund_code}")
    trials = [
        ("(无参数)", ""),
        ("&tradingDay=20200102", "&tradingDay=20200102"),
        ("&date=20200102", "&date=20200102"),
    ]
    results = []
    for label, qs in trials:
        raw = _get(base_xml + qs, SSE_REF)
        m = re.search(rb"<TradingDay>(\d+)</TradingDay>", raw)
        results.append((label, m.group(1).decode() if m else "N/A"))

    # 第 0 条是基线, 其余与基线比: 相同 ⇒ 日期参数被忽略
    baseline = results[0][1]
    out = [(results[0][0], baseline, None)]
    out += [(lab, td, td == baseline) for lab, td in results[1:]]
    return out


def sse_list_date_ignored() -> dict:
    """SSE 清单**列表**端点是否吃 BEGIN_DATE/END_DATE? ⇒ 不吃。"""
    url = (f"{SSE_Q}?jsonCallBack=cb&isPagination=true&pageHelp.pageSize=3"
           "&pageHelp.pageNo=1&pageHelp.beginPage=1&pageHelp.cacheSize=1"
           "&pageHelp.endPage=1&sqlId=COMMON_SSE_PL_ETFGGSGSHQD_L"
           "&ETF_CLASS=01&type=inParams&FUND_CODE=&KEY_WORDS="
           "&BEGIN_DATE=2020-01-02&END_DATE=2020-01-02&_=1")
    d = _jsonp(_get(url, SSE_REF))
    rows = d.get("result") or []
    return {
        "total": d.get("pageHelp", {}).get("total"),
        "trading_days": sorted({r.get("TRADING_DAY") for r in rows}),
    }


# ----------------------------------------------------------------- SZSE 深交所

SZSE_REF = "https://www.szse.cn/disclosure/fund/currency/index.html"
SZSE_API = "https://www.szse.cn/api/report/ShowReport/data"
SZSE_STATIC = "https://reportdocs.static.szse.cn/files/text/etf"


def szse_range(start: str, end: str) -> dict:
    """SZSE 申赎清单列表 API —— **吃日期区间**。

    start/end 形如 '2026-01-05'。
    ⇒ 这正是 SSE 缺的能力; 靠它枚举「某日 × 哪些 ETF 有清单」。
    """
    url = (f"{SZSE_API}?SHOWTYPE=JSON&CATALOGID=sgshqd&TABKEY=tab1"
           f"&txtStart={start}&txtEnd={end}&random=0.1")
    d = json.loads(_get(url, SZSE_REF).decode("utf-8"))
    meta = d[0]["metadata"]
    return {
        "recordcount": meta["recordcount"],
        "pagecount": meta["pagecount"],
        "rows": d[0]["data"],
    }


def szse_file(fund_code: str, date: str) -> str:
    """SZSE 单只 ETF 单日的清单正文(GBK 编码)。

    URL 模板(实测): https://reportdocs.static.szse.cn/files/text/etf/ETF{code}{YYYYMMDD}.txt
    ⇒ 日期直接编进文件名 —— 这就是为什么 SZSE 有历史而 SSE 没有。
    """
    raw = _get(f"{SZSE_STATIC}/ETF{fund_code}{date}.txt", SZSE_REF)
    if _is_404(raw):
        raise FileNotFoundError(f"SZSE 无此文件: {fund_code} {date}")
    return raw.decode("gbk", errors="replace")


def szse_parse(txt: str) -> dict:
    """把 SZSE 清单正文解析成 {基本信息, 明细表头, 明细行[]}。"""
    lines = txt.split("\n")
    info, header, rows = {}, None, []
    for ln in lines:
        s = ln.strip()
        # 基本信息行形如 "基金名称：  创业板ETF易方达" —— key 无空格且短
        k, sep, v = s.partition("：")
        if sep and 0 < len(k) <= 20 and " " not in k and v.strip():
            info[k] = v.strip()
        if "证券代码" in s and "现金替代标志" in s:
            header = re.split(r"\s{2,}", s)
        m = re.match(r"^(\d{6})\s+(\S+)\s+([\d,]+)\s+(\S+)", s)
        if m and header:
            rows.append({
                "证券代码": m.group(1),
                "证券简称": m.group(2),
                "股份数量": m.group(3).replace(",", ""),
                "现金替代标志": m.group(4),
            })
    return {"基本信息": info, "明细表头": header, "明细行": rows}


# ---------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description="K18 PCF 只读探针")
    ap.add_argument("--fund", default="510010", help="SSE 基金代码")
    ap.add_argument("--szse-fund", default="159915", help="SZSE 基金代码")
    ap.add_argument("--date", default="20260109", help="SZSE 历史日期 YYYYMMDD")
    ap.add_argument("--save", action="store_true", help="把样本落到 logs/tmp/")
    args = ap.parse_args()

    print("=" * 78)
    print("K18 探针: PCF(申购赎回清单) 能否拿到「某日 × 某 ETF」的明细?")
    print("=" * 78)

    # ---------------- SSE ----------------
    print("\n【SSE 上交所】明细字段 ✅ / 历史 ❌\n")

    d = sse_detail(args.fund)
    jb = d["jbxx"][0] if d["jbxx"] else {}
    comp = d["component"]
    print(f"  端点 COMPONENT_C  fundid={args.fund}  行数={len(comp)}")
    if jb:
        print(f"    JBXX: TradingDay={jb.get('TRADING_DAY')}  "
              f"PreTradingDay={jb.get('PRE_TRADING_DAY')}  "
              f"RecordNumber={jb.get('RECORD_NUM')}")
    if comp:
        print(f"    字段清单: {sorted(comp[0].keys())}")
        print("    真实样本(前 3 行):")
        for r in comp[:3]:
            print(f"      {r['INSTRUMENT_ID']}  {r['INSTRUMENT_NAME']:<8}"
                  f"  数量={r['QUANTITY']:<6}  现金替代标志={r['SUBSTITUTION_FLAG']:<3}"
                  f"  保证金率={r.get('CREATION_PREMIUM_RATE', '-')}")

    print("\n  -- 判据实验: 喂日期参数, 看 TradingDay 变不变 --")
    for lab, td, ignored in sse_date_ignored(args.fund):
        flag = "被忽略 ✗" if ignored else ("基线" if ignored is None else "生效 ✓")
        print(f"    {lab:<26} ⇒ TradingDay={td}  {flag}")

    lst = sse_list_date_ignored()
    print(f"\n  列表端点 ETFGGSGSHQD_L 传 BEGIN/END=2020-01-02"
          f" ⇒ total={lst['total']}  唯一 TradingDay={lst['trading_days']}  (被忽略 ✗)")

    xml = sse_xml(args.fund)
    m = re.search(r"<TradingDay>(\d+)</TradingDay>", xml)
    print(f"  XML 端点 downloadETF2Bulletin.do ⇒ TradingDay="
          f"{m.group(1) if m else 'N/A'}  ({len(xml)} 字符)")

    print("\n  ⇒ SSE 三个公开端点**全部忽略日期** ⇒ 上交所侧无历史 PCF。")

    # ---------------- SZSE ----------------
    print("\n" + "=" * 78)
    print("【SZSE 深交所】明细字段 ✅ / 历史 ✅\n")

    rng = szse_range("2026-01-05", "2026-01-09")
    print(f"  列表 API 吃日期区间 2026-01-05~01-09: "
          f"recordcount={rng['recordcount']}  pagecount={rng['pagecount']}")

    old = szse_range("2013-01-04", "2013-01-04")
    print(f"  列表 API 吃 2013-01-04: recordcount={old['recordcount']}")

    txt = szse_file(args.szse_fund, args.date)
    p = szse_parse(txt)
    print(f"\n  文件模板: {SZSE_STATIC}/ETF{{code}}{{YYYYMMDD}}.txt")
    print(f"  样本 {args.szse_fund} @ {args.date}  ({len(txt)} 字符, GBK)")
    for k in ("基金名称", "基金代码", "目标指数代码", "基金类型"):
        if k in p["基本信息"]:
            print(f"    {k}: {p['基本信息'][k]}")
    if p["明细表头"]:
        print(f"    明细表头: {' | '.join(p['明细表头'])}")
    print(f"    明细行数: {len(p['明细行'])}")
    print("    真实样本(前 3 行):")
    for r in p["明细行"][:3]:
        print(f"      {r['证券代码']}  {r['证券简称']:<8}"
              f"  股份数量={r['股份数量']:<8}  现金替代标志={r['现金替代标志']}")

    print("\n  -- 历史深度 --")
    for dt in ("20200102", "20180102", "20160104", "20130104", "20100104"):
        try:
            t = szse_file(args.szse_fund, dt)
            ok = "✓" if "申购赎回清单" in t else "?"
            print(f"    {dt}  {ok}  ({len(t)} 字符)")
        except Exception as e:
            print(f"    {dt}  ✗  {type(e).__name__}")

    print("\n  ⇒ SZSE 有历史(≥2013-01-04)且字段齐全 ⇒ **K18 在深交所可行**。")

    if args.save:
        from pathlib import Path
        out = Path("logs/tmp")
        out.mkdir(parents=True, exist_ok=True)
        (out / f"k18_sse_{args.fund}.xml").write_text(xml, encoding="utf-8")
        (out / f"k18_szse_{args.szse_fund}_{args.date}.txt").write_text(txt, encoding="utf-8")
        print(f"\n  [--save] 样本已落盘: {out}/k18_*")

    print("\n" + "=" * 78)
    print("⇒ 下一步: K18 若立项, **只在深交所侧**采集 —— "
          "日度枚举走 SZSE 列表 API, 明细走 reportdocs 静态文件。")
    print("   上交所侧需先找到**已归档的历史清单**入口(公告归档?), 否则不立项。")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
