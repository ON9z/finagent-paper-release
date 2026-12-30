# -*- coding: utf-8 -*-
"""tqsdk 探针 2: 只测 3 件事 (上一轮后段超时, 本轮串行+少量)。
   A. query_symbol_ranking 的历史深度 (days 上限 → 决定回补成本)
   B. 具体合约(非主连) 日线 K 线能否拉 (上一轮 TqTimeoutError)
   C. query_edb_data 是否可用 (需正确 id)
"""
import datetime
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def load_env():
    d = {}
    for line in open(r"C:/Users/<USER>\finagent\.env", encoding="utf-8"):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            d[k] = v
    return d


def main():
    from tqsdk import TqApi, TqAuth

    env = load_env()
    print("T0 =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    api = TqApi(auth=TqAuth(env["TQ_USER"], env["TQ_PASSWORD"]), disable_print=True)
    try:
        print("\n--- A. ranking 历史深度 (days 上限) ---", flush=True)
        for days, sd in [(30, datetime.date(2016, 1, 4)),
                         (300, datetime.date(2016, 1, 4)),
                         (3000, datetime.date(2016, 1, 4))]:
            try:
                df = api.query_symbol_ranking(symbol="SHFE.cu1603", ranking_type="LONG",
                                              days=days, start_dt=sd)
                if len(df):
                    print(f"   days={days:<5} rows={len(df)} "
                          f"dates={sorted(set(df['datetime']))[:1]}..{sorted(set(df['datetime']))[-1:]} "
                          f"n_dates={df['datetime'].nunique()}")
                else:
                    print(f"   days={days:<5} rows=0")
            except Exception as e:
                print(f"   days={days:<5} ERR {type(e).__name__} {str(e)[:110]}")

        print("\n--- A2. ranking 是否按'日期'可回补(单日) ---", flush=True)
        try:
            df = api.query_symbol_ranking(symbol="SHFE.cu1603", ranking_type="LONG",
                                          days=1, start_dt=datetime.date(2016, 3, 1))
            print(f"   rows={len(df)} date={set(df['datetime']) if len(df) else None}")
        except Exception as e:
            print(f"   ERR {type(e).__name__} {str(e)[:110]}")

        print("\n--- B. 具体合约日线 ---", flush=True)
        import time as _t
        for sym in ["SHFE.cu1603"]:
            for attempt in (1, 2):
                try:
                    df = api.get_kline_data_series(symbol=sym, duration_seconds=86400,
                                                   start_dt=datetime.date(2016, 1, 4),
                                                   end_dt=datetime.date(2016, 6, 30))
                    print(f"   {sym} rows={len(df)} cols={list(df.columns)[:8]}")
                    break
                except Exception as e:
                    print(f"   {sym} try{attempt} ERR {type(e).__name__} {str(e)[:90]}")
                    _t.sleep(3)

        print("\n--- C. EDB ---", flush=True)
        for ids in ([1], [1000001]):
            try:
                df = api.query_edb_data(ids=ids, start_dt=datetime.date(2024, 1, 1),
                                        end_dt=datetime.date(2024, 3, 1))
                print(f"   ids={ids} rows={len(df)} cols={list(df.columns)[:8]}")
            except Exception as e:
                print(f"   ids={ids} ERR {type(e).__name__} {str(e)[:110]}")
    finally:
        api.close()
        print("\nT1 =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)


if __name__ == "__main__":
    main()
