import sys, time
sys.path.insert(0, ".")

def step(name):
    print(f"[{time.strftime('%H:%M:%S')}] {name}", flush=True)

step("1. get_calendar")
t = time.time()
from src.utils.calendar import get_calendar
cal = get_calendar()
step(f"   get_calendar 完成 {time.time()-t:.1f}s")

step("2. get_session")
t = time.time()
from src.data.storage.database import get_session
s = get_session()
step(f"   get_session 完成 {time.time()-t:.1f}s")

step("3. repos 实例化")
t = time.time()
from src.data.storage.repositories import (
    StockRepo, FundRepo, IndexRepo, NorthboundRepo, MarginRepo,
    DragonTigerRepo, NewsRepo, PolicyRepo, PortfolioRepo,
)
repos = [StockRepo(s), FundRepo(s), IndexRepo(s), NorthboundRepo(s),
         MarginRepo(s), DragonTigerRepo(s), NewsRepo(s), PolicyRepo(s), PortfolioRepo(s)]
step(f"   repos 完成 {time.time()-t:.1f}s")

step("4. 全部完成")
