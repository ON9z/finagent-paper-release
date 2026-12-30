# -*- coding: utf-8 -*-
"""极省探针: tqsdk(天勤, trial 到期 2026-09-28)到期前还剩哪些未抢能力。

⚠ 2026-10-06 订正：trial 到期后账号落到【免费版】，**源没有断**（一手实测：
  认证成功 / 主连日线回 2016 / 1min 至 2026-09-30 / 区间取数亦通 —— 见
  `src/data/market/futures_daily.py` 模块 docstring）⇒ 「到期前」这个时间窗**不是**截止线。
  （⚠ 本探针本身仍然有用：它问的是「哪些能力还有」，与到期与否无关。）


只做「能不能拉到 + 历史有多深」的判定, 不落库、不长跑。
不打印任何凭据 (只报键名/长度)。

用法: python scripts/_probe_tqsdk_remaining.py
"""
import datetime
import os
import sys
import traceback

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ENV = r"C:/Users/<USER>\finagent\.env"


def load_env() -> dict:
    d = {}
    for line in open(ENV, encoding="utf-8"):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            d[k] = v
    return d


def sec(title: str) -> None:
    print("\n" + "=" * 12 + " " + title + " " + "=" * 12, flush=True)


def main() -> None:
    from tqsdk import TqApi, TqAuth

    env = load_env()
    user, pwd = env.get("TQ_USER", ""), env.get("TQ_PASSWORD", "")
    print(f"凭据键: TQ_USER(len={len(user)}) TQ_PASSWORD(len={len(pwd)})  ← 只报长度")
    if not user or not pwd:
        raise SystemExit("缺少 TQ_USER/TQ_PASSWORD")

    print("T0 =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    api = TqApi(auth=TqAuth(user, pwd), disable_print=True)
    try:
        # --- 1. 可查询的权限/合约类别 ---
        sec("1. 合约类别计数 (query_quotes)")
        for cls in ["FUTURE", "OPTION", "INDEX", "STOCK", "FUND", "COMBINE"]:
            try:
                q = api.query_quotes(ins_class=cls)
                print(f"   {cls:8} n={len(q)}  样例={list(q)[:3]}")
            except Exception as e:
                print(f"   {cls:8} ERR {type(e).__name__} {str(e)[:110]}")

        # --- 2. 期货会员持仓排名 (query_symbol_ranking) ---
        sec("2. query_symbol_ranking 会员持仓排名 (历史?)")
        for sym in ["SHFE.rb2405", "KQ.m@SHFE.rb"]:
            for rt in ["LONG", "VOLUME"]:
                try:
                    df = api.query_symbol_ranking(symbol=sym, ranking_type=rt, days=3,
                                                  start_dt=datetime.date(2024, 3, 1))
                    print(f"   {sym:16} {rt:7} rows={len(df)} cols={list(df.columns)[:10]}")
                    if len(df):
                        print(f"        head={df.head(2).to_dict('records')}")
                except Exception as e:
                    print(f"   {sym:16} {rt:7} ERR {type(e).__name__} {str(e)[:110]}")

        # --- 3. 主连→具体合约映射 (query_his_cont_quotes) ---
        sec("3. query_his_cont_quotes 主连历史主力合约映射")
        try:
            df = api.query_his_cont_quotes(symbol="KQ.m@SHFE.rb", n=5)
            print(f"   rows={len(df)} cols={list(df.columns)}")
            print(f"   head={df.head(3).to_dict('records')}")
        except Exception as e:
            print(f"   ERR {type(e).__name__} {str(e)[:150]}")

        # --- 4. 结算价 (query_symbol_settlement) ---
        sec("4. query_symbol_settlement 每日结算价")
        try:
            df = api.query_symbol_settlement(symbol="KQ.m@SHFE.rb", days=3,
                                             start_dt=datetime.date(2024, 3, 1))
            print(f"   rows={len(df)} cols={list(df.columns)}")
            print(f"   head={df.head(3).to_dict('records')}")
        except Exception as e:
            print(f"   ERR {type(e).__name__} {str(e)[:150]}")

        # --- 5. 期权链 ---
        sec("5. 期权链 (query_options)")
        for und in ["SHFE.rb2405", "CFFEX.IO2403", "SSE.510300"]:
            try:
                q = api.query_options(underlying_symbol=und)
                print(f"   {und:16} n={len(q)} 样例={list(q)[:3]}")
            except Exception as e:
                print(f"   {und:16} ERR {type(e).__name__} {str(e)[:110]}")

        # --- 6. 指定合约 K 线历史深度 ---
        sec("6. 具体合约(非主连) K线历史深度")
        for sym in ["SHFE.rb2410", "SHFE.rb2405"]:
            try:
                import pandas as pd
                df = api.get_kline_data_series(symbol=sym, duration_seconds=86400,
                                               start_dt=datetime.date(2024, 1, 2),
                                               end_dt=datetime.date(2024, 3, 1))
                print(f"   {sym} rows={len(df)} cols={list(df.columns)[:8]}")
            except Exception as e:
                print(f"   {sym} ERR {type(e).__name__} {str(e)[:130]}")

        # --- 7. EDB 宏观指标 ---
        sec("7. query_edb_data EDB 宏观经济指标")
        try:
            df = api.query_edb_data(ids=[1], start_dt=datetime.date(2024, 1, 1),
                                    end_dt=datetime.date(2024, 3, 1))
            print(f"   id=1 rows={len(df)} cols={list(df.columns)}")
            print(f"   head={df.head(3).to_dict('records')}")
        except Exception as e:
            print(f"   id=1 ERR {type(e).__name__} {str(e)[:150]}")

    except Exception:
        traceback.print_exc()
    finally:
        api.close()
        print("\nT1 =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)


if __name__ == "__main__":
    main()
