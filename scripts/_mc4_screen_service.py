# -*- coding: utf-8 -*-
"""i问财 等价物的最小服务：NL 问法 → 结构化条件 → PIT 数据执行 → 名单。

- 快照字段：价量/估值/基本面/资金流/龙虎榜/大宗/分析师/概念（新闻/政策先标 pending）；
- 执行器：filters（field/op/value）+ sort + top_k，全部在 as_of 的 PIT 快照上；
- NL→schema：DeepSeek 看字段目录 + 问法，输出 JSON；⛔ 不承诺收益，只产名单+字段。
用法：
  python _mc4_screen_service.py --as_of 2026-10-30 --query "近5日主力净流入为正、ROE>15、PE<30 的股票，按主力净流入降序取20只"
  python _mc4_screen_service.py --as_of 2026-10-30 --schema-json '{"filters":[...]}'
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import pickle
import re
import sqlite3
import sys
import urllib.request
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from src.agent.factor_library import compute_factor  # noqa: E402
from _mc4_fwd_eval import prepare  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
CATALOG = [
    # field, type, desc, source
    ("ret20", "float", "20日收益率(%)", "stock_daily_qfq"),
    ("ret60", "float", "60日收益率(%)", "stock_daily_qfq"),
    ("vol20", "float", "20日波动(%)", "stock_daily_qfq"),
    ("turnover_z", "float", "换手率z(20日)", "stock_daily_qfq"),
    ("amount", "float", "当日成交额(元)", "stock_daily_qfq"),
    ("mv", "float", "总市值(亿)", "stock_daily_qfq"),
    ("pe", "float", "PE_TTM", "stock_daily_qfq"),
    ("pb", "float", "PB", "stock_daily_qfq"),
    ("ps", "float", "PS_TTM", "valuation_baostock_hist"),
    ("roe", "float", "ROE(%,未年化)", "fundamental_indicators"),
    ("nm", "float", "净利率(%)", "fundamental_indicators"),
    ("rev_g", "float", "营收增速(%)", "fundamental_indicators"),
    ("np_g", "float", "净利增速(%)", "fundamental_indicators"),
    ("dta", "float", "资产负债率(%)", "fundamental_indicators"),
    ("sue", "float", "盈利惊喜z", "finance_pit"),
    ("main_net_5d", "float", "近5日主力净流入合计(百万元; 校准=1e6)", "money_flow_daily"),
    ("main_net_20d", "float", "近20日主力净流入合计(百万元)", "money_flow_daily"),
    ("main_ratio_5d", "float", "近5日主力净流入/5日成交额(%)", "money_flow_daily"),
    ("dt_net_5d", "float", "近5日龙虎榜净买(元)", "dragon_tiger_seat"),
    ("block_amt_5d", "float", "近5日大宗成交额(元)", "block_trades"),
    ("analyst_score", "float", "分析师评级分(1买..5卖,低=看多)", "analyst_rating"),
    ("concept", "str", "概念/板块名(等值)", "stock_board_concept"),
    ("news_cnt_5d", "float", "近5日相关新闻数", "news_articles+news_sentiments"),
    ("news_neg_5d", "float", "近5日负面新闻数", "news_sentiments"),
    ("news_score_5d", "float", "近5日新闻情感均值(-1..1)", "news_sentiments"),
    ("news_impact_5d", "float", "近5日新闻市场影响均值", "news_sentiments"),
    ("ann_cnt_5d", "float", "近5日公告数", "apocdata_announcements"),
    ("ann_cat", "str", "最近公告类别(等值)", "apocdata_announcements"),
    ("policy_ind_cnt_30d", "float", "近30日行业受益政策数", "policy_events"),
    ("policy_ind_impact_30d", "float", "近30日行业政策影响分均值", "policy_events"),
    ("limit_nums", "float", "最近涨停梯队连板数(0=未上榜)", "limit_board_ladder"),
    ("fund_ratio", "float", "最新季度基金持仓比例合计(%)", "fund_holdings"),
    ("holder_chg", "float", "股东户数环比变化(%)", "holder_number"),
]
FIELD_DESC = "\n".join(f"- {f} ({t}): {d} [{s}]" for f, t, d, s in CATALOG)
SYSTEM = """你是 A 股筛选条件解析器。只输出一个 JSON，不解释。
可用字段：
%s

输出 schema：
{"as_of":"YYYY-MM-DD","filters":[{"field":"<字段>","op":">=|<=|>|<|==|!=","value":<数字或字符串>}],
 "sort":{"field":"<字段>","desc":true},"top_k":<1..200>}
规则：只准用上面列出的字段；概念筛选用 {"field":"concept","op":"==","value":"概念名"}；
没提到的排序/数量给默认（按 mv 降序，top_k=50）；不得编造字段。""" % FIELD_DESC


def key():
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = pathlib.Path(r"C:/Users/<USER>\finagent\.env")
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call_ds(system, user):
    body = json.dumps({"model": "deepseek-flash",
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}],
                       "max_tokens": 3000, "temperature": 0.0}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key()})
    with urllib.request.urlopen(req, timeout=180) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


CACHE = pathlib.Path("logs/tmp/_mc4/_screen_cache")


def snapshot(as_of: str, refresh: bool = False):
    CACHE.mkdir(parents=True, exist_ok=True)
    cpath = CACHE / f"{as_of}.pkl"
    if cpath.exists() and not refresh:
        obj = pickle.loads(cpath.read_bytes())
        return obj["u"], obj["cb"]
    d = date.fromisoformat(as_of)
    # 交易窗口：20 个交易日
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    days = [r[0] for r in con.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? ORDER BY date DESC LIMIT 25",
        (as_of,))]
    con.close()
    start = days[-1]
    prep = prepare(date.fromisoformat(start), d, freq="M", h=10, st_mode="none",
                   extra_cols=["close", "pe_ttm", "pb", "ps_ttm", "roe_avg",
                               "net_margin", "revenue_growth", "profit_growth",
                               "debt_to_asset", "fpit_sue", "industry"])
    work = prep.work
    pos = prep.pos_by_date.get(d)
    if pos is None:
        # 任意交易日：直接用 work 的当日行 + 重算宇宙过滤
        ts = np.datetime64(d, "ns")
        pos = np.where(work["date"].to_numpy() == ts)[0]
        if len(pos) == 0:
            raise SystemExit(f"{as_of} 无快照（非交易日或未加载）")
        day = work.iloc[pos].copy()
        amount = pd.to_numeric(day["amount"], errors="coerce")
        close = pd.to_numeric(day["close"], errors="coerce")
        listd = pd.to_datetime(day["list_date"], errors="coerce")
        deld = pd.to_datetime(day["delist_date"], errors="coerce")
        import bisect as _bis
        ok_age = np.array([
            (not pd.isna(ld)) and
            (_bis.bisect_right(prep.full_cal, d) - _bis.bisect_left(prep.full_cal, pd.Timestamp(ld).date()) >= 60)
            for ld in listd])
        mask = ((amount.fillna(-1) >= 5.0e7) & (close > 0) & (close <= 200) & ok_age
                & ~(deld <= pd.Timestamp(d)).fillna(False).to_numpy())
        u = day.loc[mask].copy()
    else:
        day = work.iloc[pos].copy()
        base = prep.day_base[d]
        mask = base["mask"].to_numpy()
        u = day.loc[mask].copy()
    u["code"] = u["code"].astype(str).str.zfill(6)
    for name, params, scale in (("ret", {"days": 20}, 100), ("ret", {"days": 60}, 100),
                                ("idio_vol", {}, 1), ("turnover_zscore", {}, 1),
                                ("fpit_sue", {}, 1)):
        arr = pd.Series(compute_factor(work, name, params)).to_numpy(dtype="float64")
        col = {"ret20": "ret20", "ret60": "ret60", "idio_vol": "vol20",
               "turnover_zscore": "turnover_z", "fpit_sue": "sue"}[
                   name if name != "ret" else ("ret20" if params["days"] == 20 else "ret60")]
        u[col] = arr[pos][mask] * scale
    u["amount"] = pd.to_numeric(u["amount"], errors="coerce")
    u["mv"] = pd.to_numeric(u["total_mv"], errors="coerce") / 1e4
    u["pe"] = pd.to_numeric(u["pe_ttm"], errors="coerce")
    u["pb"] = pd.to_numeric(u["pb"], errors="coerce")
    u["ps"] = pd.to_numeric(u.get("ps_ttm"), errors="coerce")
    u["roe"] = pd.to_numeric(u["roe_avg"], errors="coerce")
    u["nm"] = pd.to_numeric(u["net_margin"], errors="coerce")
    u["rev_g"] = pd.to_numeric(u["revenue_growth"], errors="coerce")
    u["np_g"] = pd.to_numeric(u["profit_growth"], errors="coerce")
    u["dta"] = pd.to_numeric(u["debt_to_asset"], errors="coerce")
    # 资金流 5/20 日
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    mf = pd.read_sql_query(
        "SELECT symbol AS code,date,main_net FROM money_flow_daily WHERE date<=? AND date>=?",
        con, params=(as_of, days[-1]))
    con.close()
    if len(mf):
        mf["code"] = mf["code"].astype(str).str.zfill(6)
        mf["date"] = pd.to_datetime(mf["date"])
        last5 = set(days[:5])
        last20 = set(days[:20])
        g = mf.groupby("code")
        u["main_net_5d"] = u["code"].map(g.apply(lambda x: x[x["date"].astype(str).str[:10].isin(last5)]["main_net"].sum()))
        u["main_net_20d"] = u["code"].map(g.apply(lambda x: x[x["date"].astype(str).str[:10].isin(last20)]["main_net"].sum()))
        con2 = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        amt5 = pd.read_sql_query(
            "SELECT code,SUM(amount) AS amt5 FROM stock_daily_qfq WHERE date<=? AND date>=? GROUP BY code",
            con2, params=(as_of, days[min(4, len(days) - 1)]))
        con2.close()
        if len(amt5):
            amt5["code"] = amt5["code"].astype(str).str.zfill(6)
            u["amt5"] = u["code"].map(amt5.set_index("code")["amt5"])
        else:
            u["amt5"] = np.nan
        u["main_ratio_5d"] = 100 * (u["main_net_5d"] * 1e6) / u["amt5"].replace(0, np.nan)
    else:
        u["main_net_5d"] = u["main_net_20d"] = u["main_ratio_5d"] = np.nan
    # 龙虎榜/大宗/分析师/概念（近5日/最新）
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dt = pd.read_sql_query(
        "SELECT code,SUM(net) AS dt_net FROM dragon_tiger_seat WHERE date<=? AND date>=? GROUP BY code",
        con, params=(as_of, days[min(4, len(days) - 1)]))
    blk = pd.read_sql_query(
        "SELECT code,SUM(deal_amt) AS block_amt FROM block_trades WHERE date<=? AND date>=? GROUP BY code",
        con, params=(as_of, days[min(4, len(days) - 1)]))
    ar = pd.read_sql_query(
        "SELECT code,rating_score FROM analyst_rating WHERE report_date<=? ORDER BY report_date",
        con, params=(as_of,))
    cb = pd.read_sql_query("SELECT code,concept_name FROM stock_board_concept", con)
    # ---- P3: news / announcements / policy / limit / fund / holders ----
    news = pd.read_sql_query(
        "SELECT a.id,a.publish_time,s.sentiment_score,s.sentiment_label,s.entities_json,s.market_impact "
        "FROM news_articles a JOIN news_sentiments s ON s.article_id=a.id "
        "WHERE substr(a.publish_time,1,10)<=? AND substr(a.publish_time,1,10)>=?",
        con, params=(as_of, days[min(4, len(days) - 1)]))
    ann = pd.read_sql_query(
        "SELECT symbol AS code,category,sentiment FROM apocdata_announcements "
        "WHERE ann_date<=? AND ann_date>=?", con, params=(as_of, days[min(4, len(days) - 1)]))
    pol = pd.read_sql_query(
        "SELECT publish_date,affected_sectors_json,impact_score FROM policy_events "
        "WHERE publish_date<=? AND publish_date>=?",
        con, params=(as_of, (d - timedelta(days=30)).isoformat()))
    lim = pd.read_sql_query(
        "SELECT ts_code,nums,trade_date FROM limit_board_ladder WHERE trade_date<=? "
        "ORDER BY trade_date DESC", con, params=(as_of,))
    fund = pd.read_sql_query(
        "SELECT stock_code,quarter,SUM(ratio) AS ratio FROM fund_holdings "
        "WHERE quarter<=? GROUP BY stock_code,quarter ORDER BY quarter",
        con, params=(as_of[:4] + "Q" + str((int(as_of[5:7]) - 1) // 3 + 1),))
    hold = pd.read_sql_query(
        "SELECT code,ann_date,holder_num FROM holder_number WHERE ann_date<=? "
        "ORDER BY ann_date DESC", con, params=(as_of,))
    con.close()
    # news: 6位代码从 entities_json 里取
    nrows = []
    for _, r in news.iterrows():
        codes_n = set(re.findall(r"(?<!\d)(\d{6})(?!\d)", str(r["entities_json"] or "")))
        for c in codes_n:
            nrows.append({"code": c, "score": r["sentiment_score"],
                          "label": str(r["sentiment_label"]), "impact": r["market_impact"]})
    if nrows:
        nd = pd.DataFrame(nrows)
        g = nd.groupby("code")
        u["news_cnt_5d"] = u["code"].map(g.size())
        u["news_neg_5d"] = u["code"].map(g.apply(lambda x: (x["score"] < 0).sum()))
        u["news_score_5d"] = u["code"].map(g["score"].mean())
        u["news_impact_5d"] = u["code"].map(g["impact"].mean())
    else:
        for c in ("news_cnt_5d", "news_neg_5d", "news_score_5d", "news_impact_5d"):
            u[c] = 0.0
    # announcements
    if len(ann):
        ann["code"] = ann["code"].astype(str).str.zfill(6)
        ga = ann.groupby("code")
        u["ann_cnt_5d"] = u["code"].map(ga.size()).fillna(0.0)
        neg = ann["sentiment"].astype(str).str.lower().isin(("false", "negative", "负面", "负"))
        u["ann_neg_5d"] = u["code"].map(ann.assign(n=neg).groupby("code")["n"].sum()).fillna(0.0)
        u["ann_cat"] = u["code"].map(ga["category"].last())
    else:
        u["ann_cnt_5d"] = u["ann_neg_5d"] = 0.0
        u["ann_cat"] = None
    # policy by industry
    ind_cnt, ind_imp = {}, {}
    for _, r in pol.iterrows():
        try:
            secs = json.loads(r["affected_sectors_json"] or "[]")
        except Exception:
            secs = []
        for sec in secs:
            ind_cnt[sec] = ind_cnt.get(sec, 0) + 1
            ind_imp.setdefault(sec, []).append(float(r["impact_score"] or 0))
    u["policy_ind_cnt_30d"] = u["industry"].map(ind_cnt).fillna(0.0)
    u["policy_ind_impact_30d"] = u["industry"].map(
        {k: float(np.mean(v)) for k, v in ind_imp.items()}).fillna(0.0)
    # limit ladder: latest per code
    if len(lim):
        lim["code"] = lim["ts_code"].astype(str).str[:6]
        latest = lim.drop_duplicates("code", keep="first").set_index("code")["nums"]
        u["limit_nums"] = u["code"].map(latest).fillna(0.0)
    else:
        u["limit_nums"] = 0.0
    # fund holdings latest quarter
    if len(fund):
        fund["stock_code"] = fund["stock_code"].astype(str).str.zfill(6)
        fq = fund["quarter"].max()
        fsub = fund[fund["quarter"] == fq].set_index("stock_code")["ratio"]
        u["fund_ratio"] = u["code"].map(fsub)
    else:
        u["fund_ratio"] = np.nan
    # holders: latest vs previous
    if len(hold):
        hold["code"] = hold["code"].astype(str).str.zfill(6)
        hold = hold.sort_values(["code", "ann_date"], ascending=[True, False])
        g = hold.groupby("code")["holder_num"]
        latest = g.nth(0)
        prev = g.nth(1)
        u["holder_chg"] = 100 * (u["code"].map(latest) - u["code"].map(prev)) / u["code"].map(prev)
    else:
        u["holder_chg"] = np.nan
    for df, col in ((dt, "dt_net_5d"), (blk, "block_amt_5d")):
        if len(df):
            df["code"] = df["code"].astype(str).str.zfill(6)
            u[col] = u["code"].map(df.set_index("code")[col if col in df else df.columns[1]])
        else:
            u[col] = np.nan
    if len(ar):
        ar["code"] = ar["code"].astype(str).str.zfill(6)
        u["analyst_score"] = u["code"].map(ar.drop_duplicates("code", keep="last").set_index("code")["rating_score"])
    else:
        u["analyst_score"] = np.nan
    cpath.write_bytes(pickle.dumps({"u": u, "cb": cb}))
    return u, cb


def apply_schema(u: pd.DataFrame, cb: pd.DataFrame, schema: dict) -> pd.DataFrame:
    out = u
    for f in schema.get("filters") or []:
        field, op, val = f.get("field"), f.get("op"), f.get("value")
        if field == "concept":
            codes = set(cb[cb["concept_name"].astype(str) == str(val)]["code"].astype(str).str.zfill(6))
            out = out[out["code"].isin(codes)]
            continue
        if field not in out:
            continue
        s = pd.to_numeric(out[field], errors="coerce") if not isinstance(val, str) else out[field]
        if op == ">=":
            out = out[s >= float(val)]
        elif op == "<=":
            out = out[s <= float(val)]
        elif op == ">":
            out = out[s > float(val)]
        elif op == "<":
            out = out[s < float(val)]
        elif op == "==":
            out = out[s == val]
        elif op == "!=":
            out = out[s != val]
    sort = schema.get("sort") or {}
    sf = sort.get("field")
    if sf in out:
        out = out.sort_values(sf, ascending=not bool(sort.get("desc", True)))
    return out.head(int(schema.get("top_k") or 50))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as_of", required=True)
    ap.add_argument("--query", default="")
    ap.add_argument("--schema-json", default="")
    ap.add_argument("--show", type=int, default=20)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    if a.schema_json:
        schema = json.loads(a.schema_json)
    elif a.query:
        raw = call_ds(SYSTEM, a.query)
        m = re.search(r"\{.*\}", raw, re.S)
        schema = json.loads(m.group(0)) if m else {}
        schema["as_of"] = a.as_of   # ⛔ 不让模型自选日期
        print("SCHEMA", json.dumps(schema, ensure_ascii=False))
    else:
        raise SystemExit("need --query or --schema-json")
    u, cb = snapshot(a.as_of, refresh=a.refresh)
    res = apply_schema(u, cb, schema)
    cols = ["code", "industry", "ret20", "mv", "pe", "pb", "roe", "nm", "rev_g",
            "np_g", "dta", "sue", "main_net_5d", "main_ratio_5d", "dt_net_5d",
            "block_amt_5d", "analyst_score"]
    cols = [c for c in cols if c in res]
    print("COUNT", len(res))
    print(res[cols].head(a.show).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
