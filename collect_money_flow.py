"""资金流每日采集 — 盘后拉取全市场资金流快照落库。

数据来源: Eastmoney datacenter RPT_DMSK_TS_STOCKNEW
          (money_flow.py::get_flow_snapshot_batch)
  - 批量: 全市场约 5195 只, 11 页×500 只, 约 1-2 秒
  - 未封: datacenter-web host 与 push2his 独立, 不易触发封禁
  - 同定义: 主力/超大单/大单净额与 push2his f57/f61/f60 精确一致(已验证)
  - 局限: 只存最新交易日快照(无历史), 每日落库自然积累 30+ 天即可激活 ML 闸门

落库: money_flow_daily 表 (symbol, date, main_net, super_large, large, medium, small)
  - main_net = PRIME_INFLOW/成交额×100 (%); super_large/large 同理
  - medium/small datacenter 不提供 → 新日期写 0; 冲突时只更新东财 3 列, 保留已有的
    medium/small(周六新浪回补的散户/中单), 避免被每日采集清零

用法:
    python collect_money_flow.py           # 采集当天(收盘后)
    python collect_money_flow.py --init    # 初始化表结构
"""

import sys, sqlite3, time
sys.path.insert(0, ".")
from datetime import date, datetime

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def init_table():
    """创建 money_flow_daily 表。"""
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS money_flow_daily (
            symbol TEXT,
            date TEXT,
            main_net REAL,       -- 主力净流入占比%
            super_large REAL,    -- 超大单净流入%
            large REAL,          -- 大单净流入%
            medium REAL,         -- 中单净流入%
            small REAL,          -- 小单净流入%
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mf_date ON money_flow_daily(date)")
    conn.commit()
    conn.close()
    print("表 money_flow_daily 已就绪")

def collect():
    """采集最新交易日资金流快照(datacenter, 批量且未封)。"""
    # 交易日检查: 用交易日历(识别法定节假日), 非交易日跳过
    from src.utils.calendar import get_calendar
    if not get_calendar().is_trading_day(date.today()):
        print(f"非交易日({date.today()}), 跳过资金流采集")
        return 0
    from src.data.money_flow import MoneyFlowFetcher
    mf = MoneyFlowFetcher()

    t0 = time.time()
    snap = mf.get_flow_snapshot_batch()
    if not snap:
        print("  [FAIL] 资金流快照拉取失败(datacenter)")
        return 0
    # 快照日期(同一交易日全市场统一)
    snap_date = next(iter(snap.values()))["date"]
    print(f"  快照 {len(snap)} 只, 交易日 {snap_date}, 用时 {time.time()-t0:.1f}s")

    # 取成交额(元)把净额换算成占比%; 用快照自身日期保证对齐。
    # 成交额来自 web_server 盘后 fetch_market_data 写入的 stock_daily。15:30 backup_task
    # 与 15:05 web_server 日线采集是独立进程、无协调: 日线慢时(baostock 兜底拖慢)资金流
    # 会跑在日线写完之前 → amount 缺失 → 覆盖率崩(08-24 实测 10.2%)。
    # 覆盖闸门: 覆盖率不足 80% 时轮询等待日线写完(最多 wait_s 秒), 再重算。
    conn = sqlite3.connect(DB)

    def _load_amount() -> dict:
        return {r[0]: r[1] for r in conn.execute(
            "SELECT code, amount FROM stock_daily WHERE date=?", (snap_date,))}

    amount_map = _load_amount()
    coverage = (sum(1 for c in snap if amount_map.get(c)) / len(snap)) if snap else 0
    wait_s = 1200  # 最多等 20 分钟
    waited = 0
    while coverage < 0.8 and waited < wait_s:
        print(f"  成交额覆盖 {coverage:.1%} < 80%，等待 web_server 日线采集完成({waited}s/{wait_s}s)...")
        time.sleep(120)
        waited += 120
        amount_map = _load_amount()
        coverage = (sum(1 for c in snap if amount_map.get(c)) / len(snap)) if snap else 0

    stored = 0; failed = 0
    for code, v in snap.items():
        amt = amount_map.get(code)
        if not amt or amt == 0:
            failed += 1
            continue
        try:
            main = round(v["main_net"] / amt * 100, 2)
            super_l = round(v["super_large"] / amt * 100, 2)
            large = round(v["large"] / amt * 100, 2)
            conn.execute(
                "INSERT INTO money_flow_daily(symbol,date,main_net,super_large,large,medium,small) "
                "VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(symbol,date) DO UPDATE SET "
                "main_net=excluded.main_net, super_large=excluded.super_large, large=excluded.large",
                (code, snap_date, main, super_l, large, 0, 0))
            stored += 1
        except Exception:
            failed += 1
    conn.commit()
    conn.close()

    # ⚠ 这个比值**不是**市场覆盖率, 它的分子分母都出自同一次 snap 抓取, 只能回答
    #   「快照里的票有几只在 stock_daily 里找到了成交额」。datacenter 哪怕只返回
    #   2000 只(缩水 60%), 这个数仍是 100% —— 对「上游少给了」结构性失明。
    #   08-24 实锤: A股从 5205 掉到 5192, 日志报 99.98%, 无任何告警。
    #   故重命名为 join_rate, 真正的覆盖率用**外部分母**另算(见下)。
    join_rate = stored / len(snap) if snap else 0
    print(f"\n资金流采集完成: {stored} 成功, {failed} 失败, 成交额匹配率 {join_rate:.1%}")
    if join_rate < 0.8:
        print(f"[WARN] 成交额匹配率 {join_rate:.1%} < 80%（成交额仍缺失），请 18:30 回补或次日重跑")

    _audit_market_coverage(snap_date)
    return stored


def _classify(code: str) -> str:
    """按品种分类 —— 覆盖率必须分品种看, 混在一起会互相掩盖。"""
    c = str(code)
    if c[:2] in ("51", "15", "58", "56", "50", "16", "13"):
        return "ETF/LOF"
    if c[:1] in ("8", "4") or c[:2] == "92":
        return "北交所"
    return "A股"


def _audit_market_coverage(snap_date: str) -> None:
    """用**外部分母**(stock_daily)核对当日资金流覆盖, 分品种告警。

    为什么必须外部分母: 见上面 join_rate 的注释 —— 自证的比值查不出上游缩水。
    stock_daily 由独立的日线采集链路(web_server fetch_market_data / baostock)写入,
    与 datacenter 资金流无共同故障点, 可以互为参照。

    只对 A股 设告警阈值。ETF/北交所 记录事实但不告警, 因为:
      - datacenter RPT_DMSK_TS_STOCKNEW 恒 5195 行, **结构性只含 A股**(已探针确认),
        ETF 资金流靠周六 weekend_pipeline 跑 backfill_money_flow_sina 回补;
      - 北交所不在交易宇宙内(核心池 SQL 一直 NOT LIKE '8%'/'4%')。
    把它们计入总覆盖率只会制造「常年 76%」的噪音告警, 反而淹没真实故障。
    """
    try:
        conn = sqlite3.connect(DB)
        flow = {}
        for (code,) in conn.execute(
                "SELECT symbol FROM money_flow_daily WHERE date=?", (snap_date,)):
            flow[_classify(code)] = flow.get(_classify(code), 0) + 1
        mkt = {}
        for (code,) in conn.execute(
                "SELECT code FROM stock_daily WHERE date=? AND close>0", (snap_date,)):
            mkt[_classify(code)] = mkt.get(_classify(code), 0) + 1
        conn.close()
    except Exception as e:
        print(f"[WARN] 覆盖率自检失败(不影响采集): {e}")
        return

    print(f"\n覆盖率自检 (分母=stock_daily {snap_date}):")
    for kind in ("A股", "ETF/LOF", "北交所"):
        f, m = flow.get(kind, 0), mkt.get(kind, 0)
        if not m:
            continue
        r = f / m
        if kind == "A股":
            tag = "[OK]" if r >= 0.95 else ("[WARN] 覆盖不足" if r >= 0.5 else "[FAIL] 上游疑似缩水")
        else:
            tag = "(周六新浪回补)" if kind == "ETF/LOF" else "(不在交易宇宙)"
        print(f"  {kind:<8} {f:>5}/{m:<5} = {r:>6.1%}  {tag}")
        if kind == "A股" and r < 0.95:
            print(f"  [WARN] A股资金流覆盖 {r:.1%} < 95% —— 上游少给了 {m - f} 只, "
                  f"查 datacenter 是否缩水/改接口, 勿只看成交额匹配率")

if __name__ == "__main__":
    print(f"=== 资金流每日采集 {datetime.now().strftime('%H:%M:%S')} ===")
    if "--init" in sys.argv:
        init_table()
    else:
        init_table()
        n = collect()
        # 统计累计
        conn = sqlite3.connect(DB)
        total = conn.execute("SELECT COUNT(*), COUNT(DISTINCT date) FROM money_flow_daily").fetchone()
        conn.close()
        print(f"\n累计: {total[0]} 行, {total[1]} 个日期")
