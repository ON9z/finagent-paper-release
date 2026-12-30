# -*- coding: utf-8 -*-
"""tqsdk 探针 3: 只定一件事 —— 会员持仓排名 (query_symbol_ranking) 的历史深度到底到哪一年。
决定「到期前抢不抢得到历史」与回补成本。
"""
import datetime
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main():
    from tqsdk import TqApi, TqAuth

    env = {}
    for line in open(r"C:/Users/<USER>\finagent\.env", encoding="utf-8"):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k] = v
    print("T0 =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    api = TqApi(auth=TqAuth(env["TQ_USER"], env["TQ_PASSWORD"]), disable_print=True)
    try:
        # 每个年份取一个当时的主力合约, start_dt 设在该合约活跃期内
        cases = [
            ("SHFE.rb1905", datetime.date(2019, 3, 1)),
            ("SHFE.rb2105", datetime.date(2021, 3, 1)),
            ("SHFE.rb2305", datetime.date(2023, 3, 1)),
            ("SHFE.rb2505", datetime.date(2025, 3, 3)),
        ]
        for sym, sd in cases:
            try:
                df = api.query_symbol_ranking(symbol=sym, ranking_type="LONG", days=1, start_dt=sd)
                if len(df):
                    print(f"   {sym} start={sd} rows={len(df)} date={sorted(set(df['datetime']))[:3]}")
                else:
                    print(f"   {sym} start={sd} rows=0 → 无该期数据")
            except Exception as e:
                print(f"   {sym} start={sd} ERR {type(e).__name__} {str(e)[:100]}")
    finally:
        api.close()
        print("T1 =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)


if __name__ == "__main__":
    main()
