import sys; sys.path.insert(0, ".")
from src.data.money_flow import MoneyFlowFetcher
mf = MoneyFlowFetcher()
r = mf.get_batch_flow(["600519","000001","300750","600276","601857","600611","600036"])
for k, v in r.items():
    print(f"{k} {v.get('name',''):8s}: main={v['main_net']:+6.1f}% super={v['super_large']:+6.1f}% large={v['large']:+6.1f}% small={v['small']:+6.1f}%")
print(f"\nCache: {mf.cache_stats()}")
