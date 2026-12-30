"""公司行动(分红送转)处理 — 修复 PaperBroker 账本真实性缺陷 (09-05 缺陷#2)。

问题: sim_positions.total_dividend 从建仓起恒 0, 现金分红/送转从不入账。红利股
除息日(ex_date)不复权价格会跌 cash_div 幅度, 但纸面账户既不收现金、也不加股,
红利底仓的纸面收益被系统性低估 —— 而分红正是红利策略收益的大头。

本模块在每日收盘结算时, 对持仓应用「实施」状态的分红送转事件(tushare dividend):
  - 现金分红: cash += cash_div(税前) × 除权前持股数; total_dividend 同步累计。
  - 送股/转增: total_qty/available_qty × (1+stk_div); avg_cost ÷ 等比(成本守恒, 用取整后股数反推)。
幂等: corporate_actions 表记 (portfolio_id, symbol, end_date), 不重复入账。
红利税(持股期限 0/10%/20%)未建模 — 记税前, 长期持有近似正确。

用法:
  python -m src.simulation.corporate_action              # 试跑: 今日应入账的公司行动(不写库)
  python -m src.simulation.corporate_action --apply      # 实际入账(收盘结算时由调度器调用)
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ⚠ 2026-10-08：原来是裸 `load_dotenv(".env")` —— ⛔ cwd 相关。
#   cwd ≠ 仓根时它**静默什么都不加载**（不报错），随后读者 os.getenv("TUSHARE_TOKEN") 拿到 ""，
#   现象看起来像「源没配」而不是「路径没找对」—— 静默失败与正常不可区分。
#   改法 = 本仓**已裁口径**（用户裁决 `A-5e` 的 **D**）：相对路径锚定到【项目根】，⛔ 不是 cwd。
#   ⚠ 与 config_loader.py / llm_client.py / ipo_reminder.py / notify.py 同一形状。
_ENV_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# 2026-11-05（`W10`）：凭据已移出仓库；顺序/回退/SUNSET 见 `src/utils/env_boot.py`。
from src.utils.env_boot import load_env
load_env(_ENV_ROOT)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _ts_symbol(symbol: str) -> str:
    """6 位代码 → tushare ts_code(带交易所后缀)。"""
    s = str(symbol).strip()
    if s.startswith(("60", "68", "90", "11", "12", "51", "52", "53", "56", "58", "50", "13")):
        return s + ".SH"
    if s.startswith(("00", "30", "20", "15", "16", "18")):
        return s + ".SZ"
    if s.startswith(("8", "4", "92")):
        return s + ".BJ"
    return s + ".SH"


def _pro():
    token = os.getenv("TUSHARE_TOKEN", "")
    if not token or "your" in token:
        return None
    import tushare as ts
    ts.set_token(token)
    return ts.pro_api()


FUND_PREFIXES = ("50", "51", "52", "53", "56", "58", "15", "16", "18")


def _is_fund(symbol: str) -> bool:
    """场内基金/ETF 代码前缀判定(沪 50/51/52/56/58, 深 15/16/18)。"""
    return str(symbol).strip().startswith(FUND_PREFIXES)


def fetch_implemented_dividends(symbol: str) -> list[dict]:
    """拉某只票「实施」状态的分红送转事件(税前现金 + 送转 stk_div)。

    个股走 tushare `dividend`(每股派息 cash_div); 场内基金/ETF 走 `fund_div`
    (每股派息 div_cash, 基金无送转故 stk_div=0)。ETF 分红税与个股同规(持股期限差别化,
    财税[2015]101号), 由调用方按 ex_date 判, 本函数只给税前口径。
    """
    if _is_fund(symbol):
        return _fetch_fund_dividends(symbol)
    return _fetch_stock_dividends(symbol)


def _fetch_stock_dividends(symbol: str) -> list[dict]:
    """个股分红送转 (tushare dividend)。"""
    pro = _pro()
    if pro is None:
        return []
    try:
        df = pro.dividend(
            ts_code=_ts_symbol(symbol),
            fields="end_date,div_proc,stk_div,cash_div,record_date,ex_date,pay_date",
        )
    except Exception as e:
        logger.warning("分红拉取失败", symbol=symbol, error=str(e))
        return []
    if df is None or len(df) == 0:
        return []

    out = []
    impl = df[df["div_proc"] == "实施"]
    for _, r in impl.iterrows():
        ex = str(r.get("ex_date")).strip()
        if ex in ("", "nan", "None"):
            continue
        end = str(r.get("end_date")).strip()
        def _f(v):
            try:
                f = float(v)
                return f if f == f else 0.0
            except (TypeError, ValueError):
                return 0.0
        cash = _f(r.get("cash_div"))
        stk = _f(r.get("stk_div"))
        if cash <= 0 and stk <= 0:
            continue  # 无实质分红/送转(纯预案或已剔除)
        rec = str(r.get("record_date")).strip()
        pay = str(r.get("pay_date")).strip()
        out.append({
            "end_date": end,
            "ex_date": _iso(ex),
            "record_date": _iso(rec) if rec not in ("", "nan", "None") else _iso(ex),
            "pay_date": _iso(pay) if pay not in ("", "nan", "None") else _iso(ex),
            "cash_div": cash,
            "stk_div": stk,
        })
    out.sort(key=lambda e: e["ex_date"])  # 时间升序: 送转/分红按先后叠加(现金按登记日持股)
    return out


def _fetch_fund_dividends(symbol: str) -> list[dict]:
    """场内基金/ETF 分红 (tushare fund_div)。每股派息 = div_cash, 无送转 stk_div=0。

    fund_div 同一事件可能按份额档返回多行 → 按 ex_date 聚合 div_cash 求和去重。
    基金无「报告期」概念, 用 ex_date(除息日)作幂等键 end_date —— 一次分配可拆多档派息
    (同一 ann_date 多 ex_date, 见 159919 2021 拆 0.07+0.14), 用 ann_date 作键会撞主键丢档。
    """
    pro = _pro()
    if pro is None:
        return []
    try:
        df = pro.fund_div(
            ts_code=_ts_symbol(symbol),
            fields="ts_code,ann_date,div_proc,div_cash,record_date,ex_date,pay_date",
        )
    except Exception as e:
        logger.warning("基金分红拉取失败", symbol=symbol, error=str(e))
        return []
    if df is None or len(df) == 0:
        return []

    impl = df[df["div_proc"] == "实施"]
    if len(impl) == 0:
        return []

    def _f(v):
        try:
            f = float(v)
            return f if f == f else 0.0
        except (TypeError, ValueError):
            return 0.0

    out = []
    for ex, g in impl.groupby("ex_date", sort=False):
        ex_s = str(ex).strip()
        if ex_s in ("", "nan", "None"):
            continue
        cash = _f(g["div_cash"].sum())  # 同事件多档求和(去重)
        if cash <= 0:
            continue
        r0 = g.iloc[0]
        rec = str(r0.get("record_date")).strip()
        pay = str(r0.get("pay_date")).strip()
        out.append({
            "end_date": _iso(ex_s),  # 幂等键用 ex_date(多档派息时 ann_date 会重复)
            "ex_date": _iso(ex_s),
            "record_date": _iso(rec) if rec not in ("", "nan", "None") else _iso(ex_s),
            "pay_date": _iso(pay) if pay not in ("", "nan", "None") else _iso(ex_s),
            "cash_div": cash,
            "stk_div": 0.0,
        })
    out.sort(key=lambda e: e["ex_date"])
    return out


def _iso(ymd: str) -> str:
    ymd = str(ymd).strip()
    if len(ymd) == 8 and ymd.isdigit():
        return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
    return ymd


def init_ledger(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS corporate_actions (
            portfolio_id INTEGER,
            symbol TEXT,
            end_date TEXT,
            ex_date TEXT,
            cash_div REAL,
            stk_div REAL,
            cash_credited REAL,
            shares_before REAL,
            shares_after REAL,
            applied_at TEXT,
            split_done INTEGER NOT NULL DEFAULT 0,
            dividend_done INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (portfolio_id, symbol, end_date)
        )
    """)
    # 迁移旧表(无 split_done/dividend_done 列) — 非破坏性 ALTER
    cols = {r[1] for r in conn.execute("PRAGMA table_info(corporate_actions)")}
    if "split_done" not in cols:
        conn.execute("ALTER TABLE corporate_actions ADD COLUMN split_done INTEGER NOT NULL DEFAULT 0")
    if "dividend_done" not in cols:
        conn.execute("ALTER TABLE corporate_actions ADD COLUMN dividend_done INTEGER NOT NULL DEFAULT 0")


def _first_buy_date(conn, portfolio_id: int, symbol: str) -> str | None:
    """该持仓最早的买入日期(YYYY-MM-DD), 用于判断除权日是否在持股窗口内。"""
    row = conn.execute(
        "SELECT MIN(SUBSTR(executed_at,1,10)) FROM sim_trades "
        "WHERE portfolio_id=? AND symbol=? AND direction='BUY'",
        (portfolio_id, symbol)).fetchone()
    return row[0] if row and row[0] else None


def apply_corporate_actions(name: str, asof: date, dry_run: bool = False) -> dict:
    """对某账户当日应入账的公司行动入账(幂等)。返回摘要。"""
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    init_ledger(conn)

    pf = conn.execute("SELECT id FROM sim_portfolios WHERE name=?", (name,)).fetchone()
    if pf is None:
        conn.close()
        return {"account": name, "ok": False, "reason": "账户不存在", "applied": []}
    pid = pf["id"]
    asof_s = asof.isoformat()

    positions = conn.execute(
        "SELECT symbol, total_qty, available_qty, avg_cost FROM sim_positions "
        "WHERE portfolio_id=? AND total_qty>0", (pid,)).fetchall()

    applied = []
    for pos in positions:
        sym = pos["symbol"]
        qty = float(pos["total_qty"])
        avail = float(pos["available_qty"])
        avg_cost = float(pos["avg_cost"])
        events = fetch_implemented_dividends(sym)  # 已按 ex_date 升序
        first_buy = _first_buy_date(conn, pid, sym)
        for ev in events:
            # 除权后才买入, 无分红权(股权登记日须 >= 最早买入日)
            if first_buy and first_buy > ev["record_date"]:
                continue
            if ev["record_date"] > asof_s:
                continue  # 登记日未到, 登记日持股尚不可知; 不提前固化 shares_before
            qty_pre = qty  # 登记日持股(送转前), 现金按此计
            will_split = ev["stk_div"] > 0 and ev["ex_date"] <= asof_s
            will_div = ev["cash_div"] > 0 and ev["pay_date"] <= asof_s

            if dry_run:
                if will_split:
                    nq = round(qty_pre * (1.0 + ev["stk_div"]))
                    applied.append({"symbol": sym, "kind": "SPLIT", "ex_date": ev["ex_date"],
                                    "cash": 0.0, "stk_div": ev["stk_div"],
                                    "shares": f"{qty_pre}->{nq}"})
                    qty = nq
                if will_div:
                    applied.append({"symbol": sym, "kind": "DIVIDEND", "ex_date": ev["pay_date"],
                                    "cash": round(ev["cash_div"] * qty_pre, 2), "stk_div": 0.0,
                                    "shares": f"{qty_pre}"})
                continue

            # 确保幂等标记行存在(INSERT OR IGNORE 保留主键), 首次写入「登记日持股(送转前)」
            conn.execute(
                "INSERT OR IGNORE INTO corporate_actions(portfolio_id, symbol, end_date, ex_date, "
                "cash_div, stk_div, shares_before) VALUES(?,?,?,?,?,?,?)",
                (pid, sym, ev["end_date"], ev["ex_date"], ev["cash_div"], ev["stk_div"], qty_pre))
            st = conn.execute(
                "SELECT split_done, dividend_done, shares_before FROM corporate_actions "
                "WHERE portfolio_id=? AND symbol=? AND end_date=?",
                (pid, sym, ev["end_date"])).fetchone()
            rec_qty = st["shares_before"]  # 登记日持股(送转前), 送转/现金都按此

            # ⚠⚠ **T1 修复（2026-09-24 用户拍板）—— 去掉内层 `BEGIN`**：
            #   原实现：`:274` 的 `INSERT OR IGNORE`（DML ⇒ SQLite 已开**隐式事务**）之后，
            #   这里**再** `conn.execute("BEGIN")` ⇒ `sqlite3.OperationalError:
            #   cannot start a transaction within a transaction` ⇒ 被 `except` 接住
            #   ⇒ **每次重跑都在同一个地方失败**（送转与分红**两条支都断**）。
            #   ⭐ 修法：**`conn` 自己就在管事务** ⇒ 用 `conn.commit()` / `conn.rollback()`，
            #   ⛔ **不要再发裸 `BEGIN`/`COMMIT`/`ROLLBACK` 语句**。
            #   ⚠ **并把幂等标记【先落盘】**：下面 `conn.commit()` 之后的标记行是耐久的
            #   ⇒ 若后续更新失败，标记仍在且 `split_done=0` ⇒ **下一轮会重试**（幂等重试语义）。
            conn.commit()  # ① 幂等标记行落盘（幂等的基础：⛔ 不能与后续更新同生共死）

            # 送转(除权除息日 ex_date 到账, 调整股数/成本)
            if will_split and not st["split_done"]:
                new_qty = round(rec_qty * (1.0 + ev["stk_div"]))
                new_avail = min(new_qty, round(avail * (1.0 + ev["stk_div"])))
                new_cost = round(avg_cost * rec_qty / new_qty, 4) if new_qty > 0 else avg_cost
                try:
                    conn.execute("UPDATE sim_positions SET total_qty=?, available_qty=?, avg_cost=? "
                                 "WHERE portfolio_id=? AND symbol=?",
                                 (new_qty, new_avail, new_cost, pid, sym))
                    conn.execute(
                        "UPDATE corporate_actions SET split_done=1, shares_before=?, shares_after=?, "
                        "applied_at=? WHERE portfolio_id=? AND symbol=? AND end_date=?",
                        (rec_qty, new_qty, asof_s, pid, sym, ev["end_date"]))
                    conn.commit()
                    applied.append({"symbol": sym, "kind": "SPLIT", "ex_date": ev["ex_date"],
                                    "cash": 0.0, "stk_div": ev["stk_div"],
                                    "shares": f"{rec_qty}->{new_qty}"})
                    qty, avail, avg_cost = new_qty, new_avail, new_cost
                except Exception as e:
                    conn.rollback()
                    logger.error("公司行动送转入账失败", account=name, symbol=sym, error=str(e))

            # 现金分红(派息日 pay_date 到账, 按登记日持股 rec_qty)
            if will_div and not st["dividend_done"]:
                cash_amt = round(ev["cash_div"] * rec_qty, 2)
                try:
                    conn.execute("UPDATE sim_portfolios SET cash=cash+? WHERE id=?",
                                 (cash_amt, pid))
                    conn.execute("UPDATE sim_positions SET total_dividend=COALESCE(total_dividend,0)+? "
                                 "WHERE portfolio_id=? AND symbol=?", (cash_amt, pid, sym))
                    conn.execute(
                        "UPDATE corporate_actions SET dividend_done=1, cash_credited=?, applied_at=? "
                        "WHERE portfolio_id=? AND symbol=? AND end_date=?",
                        (cash_amt, asof_s, pid, sym, ev["end_date"]))
                    conn.commit()
                    applied.append({"symbol": sym, "kind": "DIVIDEND", "ex_date": ev["pay_date"],
                                    "cash": cash_amt, "stk_div": 0.0, "shares": f"{rec_qty}"})
                except Exception as e:
                    conn.rollback()
                    logger.error("公司行动分红入账失败", account=name, symbol=sym, error=str(e))

    conn.close()
    return {"account": name, "ok": True, "applied": applied,
            "n": len(applied), "dry_run": dry_run}


def apply_all_active(asof: date, dry_run: bool = False) -> list[dict]:
    """对全部活跃账户入账。"""
    conn = sqlite3.connect(DB)
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sim_portfolios WHERE is_active=1 ORDER BY id").fetchall()]
    conn.close()
    return [apply_corporate_actions(n, asof, dry_run) for n in names]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="实际入账(默认只试跑)")
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, 默认今日")
    args = ap.parse_args()
    asof = date.fromisoformat(args.date) if args.date else date.today()
    dry_run = not args.apply
    for r in apply_all_active(asof, dry_run):
        tag = "[试跑]" if dry_run else "[入账]"
        if not r["ok"]:
            print(f"{tag} {r['account']}: {r.get('reason')}")
            continue
        print(f"{tag} {r['account']}: {r['n']} 笔")
        for a in r["applied"]:
            tag = "送转" if a.get("kind") == "SPLIT" else "派息"
            print(f"    · {a['symbol']} [{tag}] {a['ex_date']} 现金¥{a['cash']:.2f} "
                  f"送转{a['stk_div']:.2f} 股数{a['shares']}")


if __name__ == "__main__":
    main()
