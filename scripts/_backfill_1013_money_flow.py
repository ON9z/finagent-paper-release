# -*- coding: utf-8 -*-
"""回补 2026-10-13 的 `money_flow_daily`（⭐ 10-13 那天的部分写入）。

## 症状（一手 · `backup_log.txt` 逐字）

    32655:  === 资金流每日采集 18:30:04 ===
    32670:  [WARN] 成交额匹配率 19.2% < 80%（成交额仍缺失），请 18:30 回补或次日重跑

⇒ 落库 **997 / 5200**（10-12 = 5193）。⭐ **告警在 18:30 那一刻叫你「请 18:30 回补」**
   —— 命名的补救时刻**就是它自己** ⇒ 「回补」这条机制**没有修好它**，而那行字读起来像已修。

## 成因（2026-10-14 实测，⛔ 非推断）

`collect_money_flow.py:77` 的覆盖率 = 「快照里的票有几只在 `stock_daily` 找到了 `amount`」。
10-13 的 `post_market` 被重启孤儿化（账本 `#80`）⇒ `stock_daily` 10-13 当天只落了一部分
（`scheduler_state` 的 zzshare 那条 18:30:53 逐字记着 **1000 行**）⇒ join 大面积落空。
而**源侧没丢**：2026-10-14 只读探针
`MoneyFlowFetcher().get_flow_snapshot_batch("2026-10-13")` = **5200 只**（`date` 字段全是 `2026-10-13`），
同参 `"2026-10-12"` = **0 只** ⇒ ⭐ **`TRADE_DATE` 过滤真被采纳**（否则两天都返 5200）。

⛔ 同时订正 `src/data/money_flow.py:557,560` docstring 的「只存最新交易日」——
   该断言**未经复验**（正是 `A41` 点名的那类「源性质断言没有复验日」）；实测带过滤可指定日期。

## 范围（⛔ 严格自限）

- ⛔ 只写 `date='2026-10-13'` 的 `money_flow_daily`；⛔ 不动别的日期、别的表。
- ⛔ **原地不动**：`collect_money_flow.py` 是被跟踪文件，一字未改（本件是它的兄弟）。
- ⛔ 不碰 A97 档 A 的那 18,147 行口径回改（那是**改已有行的值**，与本件**补缺行**是两件事）。
- 写入语句**逐字抄** `collect_money_flow.py:97-102`（`ON CONFLICT DO UPDATE` 只更新
  main/super/large ⇒ ⛔ 不会清掉周六新浪回补的 medium/small）。

用法：`python -X utf8 scripts/_backfill_1013_money_flow.py`
"""
import os
import sys
import sqlite3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DAY = "2026-10-13"


def _state() -> dict:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        have = {r[0] for r in c.execute(
            "SELECT symbol FROM money_flow_daily WHERE date=?", (DAY,))}
        n_amt = c.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=? AND amount>0", (DAY,)).fetchone()[0]
    finally:
        c.close()
    return {"rows": len(have), "codes": have, "stock_amount": n_amt}


def _coverage(snap_date: str) -> dict:
    """照抄 `collect_money_flow.py:_audit_market_coverage` 的口径（分品种 · **外部分母**）。

    ⛔ 不另写一把尺子：分类器用生产者自己的 `_classify`，分母用生产者自己的 `close>0`。
    ⭐ 返回 {kind: (flow, mkt)} 供**断言**消费（⛔ 不只打印）。
    """
    from collect_money_flow import _classify  # ⭐ 用生产者自己的分类器
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        flow, mkt = {}, {}
        for (code,) in c.execute("SELECT symbol FROM money_flow_daily WHERE date=?", (snap_date,)):
            flow[_classify(code)] = flow.get(_classify(code), 0) + 1
        for (code,) in c.execute(
                "SELECT code FROM stock_daily WHERE date=? AND close>0", (snap_date,)):
            mkt[_classify(code)] = mkt.get(_classify(code), 0) + 1
    finally:
        c.close()
    return {k: (flow.get(k, 0), mkt.get(k, 0)) for k in ("A股", "ETF/LOF", "北交所")}


def _print_coverage(cov: dict, snap_date: str) -> None:
    print(f"  覆盖率自检 (分母=stock_daily {snap_date}):")
    for kind, (f, m) in cov.items():
        if not m:
            continue
        r = f / m
        tag = ("[OK]" if r >= 0.95 else ("[WARN] 覆盖不足" if r >= 0.5 else "[FAIL] 上游疑似缩水")) \
            if kind == "A股" else ("(周六新浪回补)" if kind == "ETF/LOF" else "(不在交易宇宙)")
        print(f"    {kind:<8} {f:>5}/{m:<5} = {r:>6.1%}  {tag}")


def _assert_coverage(cov: dict, target_date: str) -> list:
    """⭐ 承重判据：用**外部分母**判 A股 是否采全 —— ⛔ 不用 join_rate（自证比值）。

    ⚠ 为什么必须外部分母（`collect_money_flow.py:110-115` 逐字）：
      join_rate 的分母是**快照自己** ⇒ 上游缩水（dataCenter 只返 2000 只）时它仍是 100%，
      「对上游少给了**结构性失明**」。本件第一版正是犯了这个 —— 拿 `len(snap)` 当分母
      报 99.8% PASS，而外部分母当时给的是 74%。
    """
    bad = []
    for kind in ("A股",):
        f, m = cov.get(kind, (0, 0))
        if not m:
            continue
        r = f / m
        if r < 0.95:
            bad.append(f"{target_date} {kind} 资金流覆盖 {f}/{m} = {r:.1%} < 95% "
                       f"（**外部分母** stock_daily close>0）⇒ 上游少给 {m - f} 只，⛔ 不可宣布完成")
    return bad


def main() -> int:
    from src.data.money_flow import MoneyFlowFetcher

    before = _state()
    print(f"[1013-mf] 回补前: money_flow_daily[{DAY}] = {before['rows']} 行 · "
          f"stock_daily amount>0 = {before['stock_amount']}")

    snap = MoneyFlowFetcher().get_flow_snapshot_batch(DAY)
    if not snap:
        print("[1013-mf] ⛔ 快照为空 ⇒ 终止（⛔ 不写任何行）")
        return 2

    # ── ⭐ 形状闸（准则 10：能变红）── 端点若忽略过滤会返回「今天」，必须当场拦下
    dates = {v.get("date") for v in snap.values()}
    if dates != {DAY}:
        print(f"[1013-mf] ⛔ 形状闸 FAIL: 快照自带的 date 字段 = {sorted(dates)} ≠ {{{DAY}}} "
              f"⇒ 过滤失效，⛔ 拒绝落库（防把别的日子写进 {DAY}）")
        return 2
    print(f"[1013-mf] 形状闸 PASS: 快照 {len(snap)} 只，date 字段全是 {DAY}")

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=120000")
    amap = {r[0]: r[1] for r in conn.execute(
        "SELECT code, amount FROM stock_daily WHERE date=?", (DAY,))}

    stored = failed = 0
    for code, v in snap.items():
        amt = amap.get(code)
        if not amt or amt == 0:
            failed += 1
            continue
        try:
            # ⛔ 逐字抄自 collect_money_flow.py:97-102（⛔ 不改语义）
            conn.execute(
                "INSERT INTO money_flow_daily(symbol,date,main_net,super_large,large,medium,small) "
                "VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(symbol,date) DO UPDATE SET "
                "main_net=excluded.main_net, super_large=excluded.super_large, large=excluded.large",
                (code, DAY,
                 round(v["main_net"] / amt * 100, 2),
                 round(v["super_large"] / amt * 100, 2),
                 round(v["large"] / amt * 100, 2), 0, 0))
            stored += 1
        except Exception as e:
            failed += 1
            print(f"    ✗ {code}: {type(e).__name__}: {e}")
    conn.commit()
    conn.close()

    join_rate = stored / len(snap)
    print(f"[1013-mf] 落库 {stored} 行 / 跳过 {failed} 行 ⇒ join_rate = {join_rate:.1%}"
          f"  ⚠ 这个是【自证比值】，⛔ 不参与 PASS/FAIL（见下）")
    cov = _coverage(DAY)
    _print_coverage(cov, DAY)

    after = _state()
    print(f"[1013-mf] 回补后: money_flow_daily[{DAY}] = {after['rows']} 行 "
          f"(+{after['rows'] - before['rows']})")

    # ── ⭐ 双向断言（准则 5）：⛔ 不能只有下界 ────────────────────────────
    #   ⭐ 承重那条 = _assert_coverage（**外部分母**）；⛔ join_rate 不是判据。
    bad = _assert_coverage(cov, DAY)
    orphans = after["codes"] - set(snap)
    if orphans:
        bad.append(f"{DAY} 有 {len(orphans)} 行不在本次快照里（上界失败，疑似污染）: "
                   f"{sorted(orphans)[:5]}")
    if after["rows"] != stored:
        bad.append(f"落盘行数 {after['rows']} ≠ 本次书写 {stored}（量到的那份 ≠ 写下的那份）")
    for b in bad:
        print(f"[1013-mf] ⛔ 断言 FAIL: {b}")
    if not bad:
        f, m = cov.get("A股", (0, 0))
        print(f"[1013-mf] ✅ 双向断言 PASS: A股覆盖 {f}/{m} = {f / m:.1%}（外部分母）· "
              f"落盘={after['rows']} · 无孤儿")
    print("[1013-mf] 完成")
    return 1 if bad else 0


def _selftest() -> int:
    """⭐ 准则 10：拿**已知坏样本**喂给承重判据，证明它在「上游缩水」方向上真的变红。

    ⚠ 修前的判据（join_rate < 0.90）在这个样本上**全绿** —— 而它正是 08-24 实锤的形状。
    """
    cases = [
        ("上游缩水(旧判据盲区)", {"A股": (3000, 5212)}, True),
        ("A股采全",             {"A股": (5187, 5212)}, False),
        ("临界 94.9%",          {"A股": (4946, 5212)}, True),
        ("分母缺失(不判)",       {"A股": (5187, 0)},    False),
    ]
    rc = 0
    for name, cov, want_red in cases:
        bad = _assert_coverage(cov, DAY)
        red = bool(bad)
        ok = "✓" if red == want_red else "✗✗ 闸失灵"
        print(f"  [{name:<22}] 变红={red} 期望={want_red}  {ok}  {bad}")
        if red != want_red:
            rc = 1
    # ⭐ 反向对照：同一坏样本上，**旧判据**必须全绿（证明它真的失明）
    join_rate = 3000 / 3000  # 快照自己缩到 3000，join 到 3000 ⇒ 100%
    old_green = (join_rate >= 0.90)
    print(f"  [反向对照] 旧判据 join_rate={join_rate:.1%} ⇒ 通过={old_green}"
          f"  {'✓ 证实盲区' if old_green else '✗✗ 旧判据竟然没瞎'}")
    return rc


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(_selftest())
    raise SystemExit(main())
