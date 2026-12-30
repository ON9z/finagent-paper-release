# -*- coding: utf-8 -*-
"""定位会员持仓排名的历史起点(2020-03 vs 2021-03 之间)。"""
import datetime, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
from tqsdk import TqApi, TqAuth
env = {}
for line in open(r"C:/Users/<USER>\finagent\.env", encoding="utf-8"):
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1); env[k] = v
api = TqApi(auth=TqAuth(env["TQ_USER"], env["TQ_PASSWORD"]), disable_print=True)
try:
    for sym, sd in [("SHFE.rb2005", datetime.date(2020, 3, 2)),
                    ("SHFE.rb2009", datetime.date(2020, 7, 1)),
                    ("SHFE.rb2010", datetime.date(2020, 8, 3))]:
        try:
            df = api.query_symbol_ranking(symbol=sym, ranking_type="LONG", days=1, start_dt=sd)
            print(f"   {sym} start={sd} rows={len(df)} date={sorted(set(df['datetime']))[:2] if len(df) else None}")
        except Exception as e:
            print(f"   {sym} ERR {type(e).__name__} {str(e)[:90]}")
finally:
    api.close()
