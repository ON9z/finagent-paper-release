import sys, time
sys.path.insert(0, ".")

def step(n):
    print(f"[{time.strftime('%H:%M:%S')}] {n}", flush=True)

step("A: import calendar")
from src.utils.calendar import get_calendar
step("B: import database")
from src.data.storage.database import get_session
step("C: import repositories")
from src.data.storage.repositories import StockRepo, FundRepo, IndexRepo, NorthboundRepo, MarginRepo, DragonTigerRepo, NewsRepo, PolicyRepo, PortfolioRepo
step("D: 全部 import 完成")

step("E: 调 get_calendar")
cal = get_calendar()
step("F: get_calendar 返回")
step("G: 调 get_session")
s = get_session()
step("H: get_session 返回")
step("I: 完成")
