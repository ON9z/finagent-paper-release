"""T+3波段盘后任务 — T日盘后选股 + 挂次日开盘单。

纪律化波段: T日盘后选股(完整收盘数据多因子) → 挂次日9:30限价单 → 次日开盘买入 → T+3卖出。

用法(盘后 15:05 后运行):
    python t3_daily.py

⭐ 出口契约(2026-10-02 加, 账本 `6`; ⛔ 不建表、⛔ 不新增写库路径、⛔ 不新增自动消费者):
  本脚本【每次运行恰好打印一行】 RESEARCH_SIGNAL:
      RESEARCH_SIGNAL status=<OK|NO_CANDIDATE|STALE|NO_DATA|SKIP> date=<数据日> expected=<该到的交易日> count=<n>
  · 它同时是【存活心跳】与【可机读出口】: 某天日志里【没有】这一行 ⇒ 脚本根本没跑到 ——
    ⛔ 与「跑了但无候选」不同(旧版那行「跳过」不带日期, 两种情形在日志里长得一样)。
  · status=STALE ⇒ 数据日 ≠ 该到的交易日 ⇒ 这一行【是陈旧的】, ⛔ 别当今日信号读。
  ⚠ 消费者今天 = 账本 `6` 的 grep 判据 + 我每轮的复核(⛔ 未新增任何自动消费者 —— 机制冻结)。
"""
import sqlite3
import sys

sys.path.insert(0, ".")
from datetime import date, datetime

from src.agent.t3_band import DB, select_t3_candidates
from src.simulation.async_orders import AsyncOrderManager
from src.simulation.paper_broker import FAST_TRACK_READ_ONLY
from src.utils.calendar import get_calendar


def _emit(status: str, data_date, expected, count: int) -> None:
    """打印唯一的机读出口行, 并刷新 stdout(它被 shell 追加进 backup_log.txt)。"""
    print(f"RESEARCH_SIGNAL status={status} date={data_date} expected={expected} count={count}")
    sys.stdout.flush()


cal = get_calendar()
today = date.today()
expected = cal.most_recent_trading_day().isoformat()

# ① 非交易日: ⛔ 不拿上一交易日的收盘数据当【今天】的信号。
#    本仓同一条 15:30 链里的 collect_valuation.py:62-68 就是这么做的 —— 本脚本原先缺这一步。
#    ⚠ 实测(2026-10-02, 当天为非交易日): 缺了它, 选股照 09-30 的数据算出了 334 候选(前 5 只)。
if not cal.is_trading_day(today):
    print(f"[研究轨只读] 非交易日({today}), 跳过 T+3 选股+挂单"
          f"(FAST_TRACK_READ_ONLY={FAST_TRACK_READ_ONLY})")
    _emit("SKIP", "-", expected, 0)
    sys.exit(0)

print(f"=== T+3波段盘后选股 {datetime.now().strftime('%H:%M:%S')} ===")

# ② 数据水位: 选股解析的是 stock_daily 的 MAX(date)(t3_band.py 同一句 SQL)。
#    这里【显式解析一次并传下去】⇒ 脚本报的 date 与被扫描的那一天, 由构造保证是同一个值。
conn = sqlite3.connect("file:%s?mode=ro" % str(DB).replace("\\", "/"), uri=True)
data_date = conn.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
conn.close()

if not data_date:
    _emit("NO_DATA", "-", expected, 0)
    sys.exit(0)

# ⚠ 只【标注】不【拦截】: 「15:30 时当日线是否已落库」我【没有实测过】(可量的那天还没到) ——
#    ⛔ 不拿一个没量过的时序假设当硬闸(那会把脚本在交易日也关掉)。
# ⚠ 实测(喂靶 R3: 只关掉①而保留本行) ⇒ 09-30 的数据被标成 status=OK —— 因为「该到的交易日」
#    那天就是 09-30。⇒ ⭐ 两道闸【不冗余】: 真正挡住陈旧信号的是 ①, 本行只在【交易日】有效力
#    (那天 expected=今天)。⛔ 别把本行当成 ① 的替代。
status = "OK" if data_date == expected else "STALE"

candidates = select_t3_candidates(trade_date=data_date)

if not candidates:
    print("无候选(情绪冰点/退潮, 或筛选无果), 今日不挂 T+3 单")
    _emit("NO_CANDIDATE", data_date, expected, 0)
    sys.exit(0)

# ③ 只读硬闸: 【只产信号不下单】(09-05 研究轨硬闸 task#66)。
#    ⚠ 闸在这里、⛔ 不在脚本开头 —— 放在开头会把「产信号」也一起跳过,
#    与这道闸自己声明的意图(「只产信号不下单」)正好相反。
if FAST_TRACK_READ_ONLY:
    print(f"[研究轨只读] FAST_TRACK_READ_ONLY=True, 只产信号不下单"
          f"(09-05 研究轨硬闸 task#66)")
    print(f"=== 候选 {len(candidates)} 只 (研究轨只读: 只登记, ⛔ 不挂单) ===")
    for c in candidates:
        print(f"  {c['code']} 收{c['close']} 涨{c['chg_pct']}% 量比{c['vol_ratio']}")
    _emit(status, data_date, expected, len(candidates))
    sys.exit(0)

# ↓ 以下 = 只读开关为 False 时的生产轨, 与原逻辑逐字一致。
aom = AsyncOrderManager()
print(f"选出 {len(candidates)} 只候选, 挂前 3 只次日开盘单:")

for c in candidates[:3]:
    qty = int(5000 / c["close"] / 100) * 100  # 每只约5000元
    if qty < 100:
        continue
    limit = round(c["close"] * 1.01, 2)  # 允许开盘涨1%内买入(避免大幅高开追高)
    oid = aom.place_t3_order(
        c["code"], qty, limit, "main_paper",
        notes=f"T+3波段 涨{c['chg_pct']}% 量比{c['vol_ratio']}",
    )
    print(f"  {c['code']} {qty}股 限价{limit} (涨{c['chg_pct']}% 量比{c['vol_ratio']})")

_emit(status, data_date, expected, len(candidates))
print("\n次日 9:30 开盘后, daemon 自动撮合满足限价的 T+3 单")
