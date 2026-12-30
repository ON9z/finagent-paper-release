"""三席位对手盘结构因子 —— factor_backtester 完整闸门验证 vs dt_inst_net 基线。

目的(用户 09-03 指令): 把「对手盘结构」5日 alpha(裸回测 IC+0.091) 送进 factor_backtester
走完整 8-10 闸门(成本/幸存者/可执行/中性化/缺失审计/数据契约/置换检验/DSR),
对照 dt_inst_net(机构净买单席位) 基线, 回答: 「三席位(机构+游资+北向)」是真增额, 还是 size/成本/幸存者马甲?

因子定义(均归一化为「净买强度=净买额/成交额」, 与 dt_inst_net 同口径):
  1. inst_net   基线 = 机构专用席位净买额(现有 _load_qfq 已加载, 机构-only 宇宙)。
  2. hot_north  = 游资 + 沪深股通(北向) 净买额 —— 「对手盘」独立信号(机构之外的聪明钱)。
  3. smart      = 机构 + 游资 + 北向 合计净买额 —— 「聪明钱共识」三席位, 更宽宇宙(全龙虎榜事件)。

调用 FactorBacktester._backtest_series + _finalize(与 backtest() 同一条路径, 10 闸门全走),
不修改生产代码, 只是用同一套闸门跑三个因子做对照。
"""
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

from src.agent.factor_backtester import FactorBacktester, _increment_trial_count, _verdict

DAYS = 10
H = 5
SINCE = "2016-01-04"
SELECTION = 0.10


def intensity(df: pd.DataFrame, col: str, days: int) -> pd.Series:
    """净买强度 = 近N日净买额(shift1)/近N日成交额, 复刻 _dt_inst_net 口径。"""
    g = df.groupby("code", sort=False)
    num = g[col].transform(lambda s: s.shift(1).rolling(days, min_periods=1).sum())
    den = g["amount"].transform(lambda s: s.rolling(days, min_periods=days // 2).sum())
    return num / den.replace(0, np.nan)


def main():
    fb = FactorBacktester(horizon=H)
    data = fb._data()
    df = data["df"]

    # 追加 游资/北向/拉萨 三席位净买额(全龙虎榜事件, 不覆盖现有 inst_net)
    c = sqlite3.connect(fb.db_path)
    c.execute("PRAGMA busy_timeout=5000")
    seat = pd.read_sql_query(
        "SELECT date, code, "
        "  SUM(CASE WHEN seat_type='游资' THEN net ELSE 0 END) AS hot_net, "
        "  SUM(CASE WHEN seat_type='沪深股通' THEN net ELSE 0 END) AS north_net, "
        "  SUM(CASE WHEN seat_type='拉萨天团' THEN net ELSE 0 END) AS lhasa_net "
        "FROM dragon_tiger_seat GROUP BY date, code", c)
    c.close()
    df = df.merge(seat, on=["code", "date"], how="left")

    # 三席位列(非龙虎榜事件 NaN; 游资-only 事件 inst_net.fillna(0)=0)
    df["hot_north"] = df["hot_net"] + df["north_net"]
    df["smart"] = df["inst_net"].fillna(0) + df["hot_net"] + df["north_net"]

    factors = {
        "inst_net(基线,机构only)": "inst_net",
        "hot_north(游资+北向)": "hot_north",
        "smart(机构+游资+北向)": "smart",
    }

    results = {}
    for name, col in factors.items():
        fv = intensity(df, col, DAYS)
        r, raw, audit, contract = fb._backtest_series(
            df, fv, SINCE, "high", SELECTION, H, neutralize="sector,size")
        if len(r) == 0:
            print(f"{name}: 无样本")
            continue
        meta = {
            "factor": name, "params": {"days": DAYS}, "direction": "high",
            "selection": SELECTION, "horizon_days": H, "available_since": SINCE,
            "trial_index": _increment_trial_count(), "neutralize": "sector,size",
        }
        res = fb._finalize(r, raw, meta, audit=audit, contract=contract)
        results[name] = res

    # ── 对照表 ──
    print(f"\n=== 三席位对手盘结构 vs dt_inst_net (days={DAYS}, h={H}, top{int(SELECTION*100)}%, 中性化=sector,size) ===\n")
    hdr = (f"{'因子':26s} {'test超额':>8s} {'test_t':>7s} {'IC均值':>7s} "
           f"{'覆盖%':>6s} {'净超额':>8s} {'中性test':>8s} {'中性t':>7s} {'置换p':>7s}")
    print(hdr)
    print("-" * len(hdr))
    for name, res in results.items():
        te = res.get("test", {})
        fu = res.get("full", {})
        print(
            f"{name:26s} "
            f"{te.get('excess_per_horizon', 0)*100:+8.3f} "
            f"{te.get('excess_t', 0):+7.2f} "
            f"{fu.get('ic_mean', 0):+7.4f} "
            f"{fu.get('coverage', 0)*100:6.1f} "
            f"{te.get('excess_net_per_horizon', 0)*100:+8.3f} "
            f"{res.get('neutralized_test_excess', 0)*100:+8.3f} "
            f"{res.get('neutralized_test_t', 0):+7.2f} "
            f"{res.get('p_value_permuted', float('nan')):7.3f}"
        )

    # ── 判决 + 关键闸门 ──
    print("\n=== 判决与关键闸门 ===")
    for name, res in results.items():
        v = res.get("verdict", {})
        ma = res.get("missing_audit", {})
        dc = res.get("data_contract", {})
        print(f"\n[{name}]")
        print(f"  verdict: {v.get('verdict', v.get('final', '?'))}")
        if v:
            for k in ("pass_gates", "fail_gates", "reasons", "note"):
                if k in v and v[k]:
                    print(f"  {k}: {v[k]}")
        if ma:
            print(f"  缺失审计: 市值偏倚={ma.get('size_bias')} 行业偏倚={ma.get('ind_bias')} ST偏倚={ma.get('st_bias')} (缺省=无偏倚)")
        if dc:
            print(f"  数据契约: ok={dc.get('ok')} (violations={dc.get('violations') or '无'})")

    # 保存详细结果供复查
    import json
    out = {k: {kk: vv for kk, vv in v.items()
               if kk not in ("verdict",)}
           for k, v in results.items()}
    for k, v in results.items():
        out[k]["verdict"] = v.get("verdict", {})
    with open("validate_seat_structure_result.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    print("\n详细结果 → validate_seat_structure_result.json")


if __name__ == "__main__":
    main()
