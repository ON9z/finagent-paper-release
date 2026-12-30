# -*- coding: utf-8 -*-
"""`longrun_sentinel` 的回归测试（09-19，长跑进程存活探针）。

★ 核心是**自证**（记忆 `work-style-guard-must-fail-on-known-bad`）:
  每个用例要么喂**已知坏样本**证明它会响, 要么喂**已知会误导它的样本**证明它不误报。
  「测试通过」不等于「测到了东西」—— 下面每条都写清它挡的是哪一种失败。

四个「已知坏/已知误导」样本:
  A. `test_known_bad_stalled_cal_job_fails`           坏: 可续跑 job 停更且没收尾 → 必须 STALLED
  B. `test_td_job_stale_despite_old_completion`       坏: 每日 job 停更, 但日志里有**上一轮**的
                                                      `完成:` → 必须仍 STALLED（假阴性回归闸）
  C. `test_log_mtime_stale_but_product_fresh`         误导: 日志 mtime 很旧而产物在动 → 必须 OK
                                                      （09-19 itick 块缓冲假停滞的真实形态）
  D. `test_finished_cal_job_is_done_not_stalled`      误导: 已收尾的 job 永远停更 → 不得判 STALLED
                                                      （否则哨兵第一天就变噪声源）
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "longrun_sentinel",
    Path(__file__).resolve().parent.parent / "scripts" / "longrun_sentinel.py")
ls = importlib.util.module_from_spec(_SPEC)
sys.modules["longrun_sentinel"] = ls
_SPEC.loader.exec_module(ls)

# 市场时钟 = 2026-09-18（最近交易日）, 现在 = 09-19 13:00
CAL = ["2026-09-18", "2026-09-17", "2026-09-16", "2026-09-15", "2026-09-14",
       "2026-09-11", "2026-09-10", "2026-09-09"]
NOW = datetime(2026, 9, 19, 13, 0, 0)
FRESH_TD = "2026-09-18"                 # 落后 0 个交易日
FRESH_TS = "2026-09-19 12:55:00"        # 5 分钟前


def _build(tmp_path, market_over=None, minute_over=None, logs=None):
    """建最小库 + 日志树。`*_over` = {job_name: marker 值}；`logs` = {相对路径: 内容}。"""
    market_over, minute_over, logs = market_over or {}, minute_over or {}, logs or {}
    dbs = {}
    for key in ("market", "minute"):
        p = tmp_path / f"{key}.db"
        conn = sqlite3.connect(str(p))
        conn.execute("CREATE TABLE stock_daily (date TEXT)")
        conn.executemany("INSERT INTO stock_daily VALUES (?)", [(d,) for d in CAL])
        conn.commit()
        dbs[key] = (conn, str(p))

    for j in ls.JOBS:
        conn, _ = dbs[j["db"]]
        over = market_over if j["db"] == "market" else minute_over
        val = over.get(j["name"], FRESH_TD if j["kind"] == "td" else FRESH_TS)
        conn.execute(f"CREATE TABLE {j['table']} ({j['col']} TEXT)")
        if val is not None:
            conn.execute(f"INSERT INTO {j['table']} VALUES (?)", (val,))
        conn.commit()

    for rel, text in logs.items():
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")

    conns = {k: c for k, (c, _) in dbs.items()}
    return conns, tmp_path


def _run(tmp_path, **kw):
    conns, root = _build(tmp_path, **kw)
    return ls.evaluate(conns, root, NOW)


def _row(res, name):
    return next(r for r in res["rows"] if r["name"] == name)


# ── 好样本: 全都跟上 ⇒ 不响 ─────────────────────────────────────────────
def test_good_sample_is_silent(tmp_path):
    res = _run(tmp_path)
    assert res["stalled"] == [], f"好样本误报停摆: {res['stalled']}"
    assert res["nodata"] == [], f"好样本报读不到: {res['nodata']}"


# ── ★ A. 坏样本: 可续跑 job 停更且无收尾 ⇒ 必须 STALLED ─────────────────
def test_known_bad_stalled_cal_job_fails(tmp_path):
    """复刻 09-17 那次: `_pull_all_futures_minute` 死在 6/79, 日志冻结 45.6h。"""
    res = _run(tmp_path, minute_over={"futures_minute": "2026-09-16 00:00:00"},
               logs={"scripts/_pull_all_futures_minute.log":
                     "[13:03:36]   [1/88] rb ...\n[13:04:15]   [2/88] hc ...\n"})
    assert "futures_minute" in res["stalled"], (
        f"停在半路的可续跑 job 未被判 STALLED — stalled={res['stalled']}")
    assert _row(res, "futures_minute")["severity"] == "STALLED"


def test_stalled_exit_code_1(tmp_path, monkeypatch):
    conns, root = _build(tmp_path, minute_over={"futures_minute": "2026-09-16 00:00:00"})
    monkeypatch.setattr(sys, "argv", [
        "x", "--strict", "--now", NOW.isoformat(), "--root", str(root),
        "--market-db", str(root / "market.db"), "--minute-db", str(root / "minute.db")])
    assert ls.main() == 1, "坏样本下 --strict 必须退出码 1"


# ── ★ B. 坏样本（假阴性回归）: 每日 job 停更 + 日志里有**上一轮**完成标记 ──
def test_td_job_stale_despite_old_completion(tmp_path):
    """mairui 是**每日**生产者: 一个 09-10 的 `[完成]` 绝不能盖住「09-19 没跑」。

    这正是 `done` 短路只允许对 `cal` 生效的原因 —— 对 `td` 生效 = 假阴性,
    而「每日 job 悄悄不跑了」恰恰是本哨兵存在的理由（348 天断层就是这么来的）。
    """
    res = _run(tmp_path, market_over={"mairui_ztgc": "2026-09-10"},
               logs={"logs/mairui_ztgc.log": "[开始] ...\n[完成] 成功 3 日 / 累计 120 行\n"})
    assert "mairui_ztgc" in res["stalled"], (
        "每日 job 停更却被旧完成标记洗白 — 假阴性, stalled={}".format(res["stalled"]))
    r = _row(res, "mairui_ztgc")
    assert r["severity"] == "STALLED"
    assert r["lag"] == 6, f"交易日滞后算错: {r['lag']}"   # CAL 里 > 09-10 的有 6 个
    assert r["tol_unit"] == "td", "td job 的容差单位必须是交易日, 不是小时"


# ── ★ C. 误导样本: 日志 mtime 很旧, 但产物在动 ⇒ 必须 OK ─────────────────
def test_log_mtime_stale_but_product_fresh(tmp_path):
    """09-19 itick 实测形态: 命令行无 `-u` ⇒ stdout 块缓冲 ⇒ 日志假停滞 49min,
    而库 `MAX(collected_at)` 2 秒前刚写过。判活若看日志 mtime, 这里会误报「卡住」。"""
    # ⚠ 必须先落 mtime 再判 —— 在 evaluate 之后 utime 只改了盘上的属性, 不影响已算出的结果
    # （本用例第一版就踩了这个: log_age_h 算出 -0.15h = 文件时间在未来）。
    conns, root = _build(tmp_path, logs={
        "scripts/_pull_all_futures_minute.log": "[13:04:15] [2/88] hc\n"})
    old = NOW.timestamp() - 5 * 3600
    os.utime(root / "scripts" / "_pull_all_futures_minute.log", (old, old))
    res = ls.evaluate(conns, root, NOW)
    r = _row(res, "futures_minute")
    assert r["log_age_h"] is not None and r["log_age_h"] > 4
    assert r["severity"] == "OK", (
        f"产物新鲜却被日志 mtime 误判为 {r['severity']} — 这是块缓冲假阳性")
    assert "futures_minute" not in res["stalled"]


# ── ★ D. 误导样本: 已收尾的 job 永久停更 ⇒ 不得 STALLED ────────────────
def test_finished_cal_job_is_done_not_stalled(tmp_path):
    """**一次性批量**收尾后 marker 永久冻结 ⇒ 必须 DONE, 不得判 STALLED。
    判它 STALLED = `freshness_sentinel` docstring ② 警告的「把设计当缺陷」。

    ⚠ 2026-09-20 **换过标靶**: 原用 `concept_boards_ths` 充当这个「已收尾」样本,
    而**那个前提本身是错的** —— 只读实测它是**每日**滚动 job（真游标
    `_concept_snapshot_state.last_snapshot_date` 09-13→09-19 **每天推进**,
    每次滚 20 个概念, ~19 天覆盖全 375）。它当时显示 DONE 是**哨兵盯错了表**
    （`--snapshot` 分支从不写 `_concept_board_progress`）, 不是「跑完了」。
    ⇒ 换成**真正的一次性批量** `futures_minute`（88 品种抢拉, 无持续生产者）。
    **原理没变**（终态 job 收尾 ⇒ DONE）, 只是标靶从「被误判为终态的周期性 job」
    换成「真终态 job」—— 否则这条守的是错的东西。
    """
    res = _run(tmp_path, minute_over={"futures_minute": "2026-09-16 00:00:00"},
               logs={"scripts/_pull_all_futures_minute.log":
                     "[13:04:15]   [2/88] hc\n\n完成: 5239 根\n"})
    r = _row(res, "futures_minute")
    assert r["severity"] == "DONE", f"收尾的 job 未被认成 DONE: {r['severity']}"
    assert "futures_minute" not in res["stalled"]


# ── 无完成标记可判的 job: 只报事实, 不判缺陷（防噪声源）─────────────────
def test_stale_without_done_probe_is_not_stalled(tmp_path):
    res = _run(tmp_path, market_over={"market_cap": "2026-09-10 00:00:00"})
    r = _row(res, "market_cap")
    assert r["severity"] == "STALE?", f"无完成标记可判的 job 被判成 {r['severity']}"
    assert "market_cap" not in res["stalled"]


# ── dormant（一次性批量 · 设计如此）: 永不 FAIL ────────────────────────
def test_dormant_never_fails(tmp_path):
    res = _run(tmp_path, minute_over={"minute_bars_sina": "2026-09-08 03:18:18"})
    r = _row(res, "minute_bars_sina")
    assert r["severity"] == "DORMANT", f"一次性批量被误判: {r['severity']}"
    assert "minute_bars_sina" not in res["stalled"]


# ── fail-loud: 库缺失 ⇒ rc=2, 绝不报「正常」 ───────────────────────────
def test_missing_db_is_fail_loud(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", [
        "x", "--market-db", str(tmp_path / "nope.db"),
        "--minute-db", str(tmp_path / "nope2.db"), "--root", str(tmp_path)])
    assert ls.main() == 2, "读不到数据时必须 rc=2"


def test_missing_table_is_nodata(tmp_path):
    """表不存在（≠ 表为空）也必须落到 NODATA, 不得静默当 OK。"""
    conns, root = _build(tmp_path)
    conns["minute"].execute("DROP TABLE futures_minute")
    conns["minute"].commit()
    res = ls.evaluate(conns, root, NOW)
    assert "futures_minute" in res["nodata"], "缺表未报 NODATA"
    assert _row(res, "futures_minute")["severity"] == "NODATA"


# ── 覆盖闸: JOBS 表里每个 kind 都被测到（防止将来加 job 时静默漏测）─────
def test_every_kind_is_covered():
    kinds = {j["kind"] for j in ls.JOBS}
    assert kinds == {"td", "cal", "dormant"}, f"出现了未覆盖的 kind: {kinds}"
    assert len(ls.JOBS) == len({j["name"] for j in ls.JOBS}), "JOBS 里有重名"


# ══════════════════════════════════════════════════════════════════════════
# ★ E/F/G (2026-09-20): `pending` 判据 —— 治「终态完成标记挂在周期性 job 上」
#
# 缺陷: `fund_holdings` 原挂 `done=[("fh_hybrid_10yr.log", r"完成: \d+ 行")]`,
#   命中的是**上一批**收尾日志 ⇒ severity 恒为 DONE ⇒ **永远不 FAIL**,
#   把「有新活却写不进去」永久盖住（记忆 work-style-done-marker-only-for-terminal-jobs）。
#   而该 job 由 `backfill_idle.py` **每日**拉起, `funds` 会持续新增 = 周期性。
#
# ⚠ 但**不能裸删 done**: 2026-09-20 16:20 **只读实测** `pending=0`
#   （股票型池 1122 只全部已完成, 混合型 9573 走 fh_hybrid）⇒ marker 天然冻结,
#   裸删会把「闲」判成 STALLED = **永久假阳性**。
#   ⇒ 判据改成 `pending`: 没活判 OK, 有活却推不动判 STALLED。
# ══════════════════════════════════════════════════════════════════════════
_STALE_MARKER = "2026-09-15 21:34:47"     # 停更 ≈87.6h, 远超 tol=26h


def _with_funds(conns, pending=(), done=()):
    """给 market 库补上 `funds` 表 + 进度表的 `fund_code`（`pending` 判据要读它们）。

    `pending` = 在 funds 里但**不在**进度表（= 有待办）; `done` = 两边都在（= 已完成）。
    """
    c = conns["market"]
    c.execute("DROP TABLE _fund_holdings_progress")
    c.execute("CREATE TABLE _fund_holdings_progress ("
              "fund_code TEXT PRIMARY KEY, years TEXT, updated_at TEXT, fund_type TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS funds (code TEXT, fund_type TEXT)")
    c.executemany("INSERT INTO funds VALUES (?, '股票型')",
                  [(x,) for x in list(pending) + list(done)])
    c.executemany("INSERT INTO _fund_holdings_progress (fund_code, years, updated_at) "
                  "VALUES (?,?,?)", [(x, "2016", _STALE_MARKER) for x in done])
    c.commit()


# ── ★ E. 误导样本: 无待办 + marker 冻死 ⇒ 必须 OK（挡假阳性）─────────────
def test_pending_job_idle_is_ok_not_stalled(tmp_path):
    """**已知误导样本（挡假阳性）**: 股票型全部补完 ⇒ `pending=0`, marker 永久冻结。

    这是 2026-09-20 的**真实形态**（实测 pending=0）。若判 STALLED,
    哨兵会天天喊「fund_holdings 停摆」——第一天就变噪声源。
    """
    conns, root = _build(tmp_path,
                         market_over={"fund_holdings": _STALE_MARKER},
                         logs={"fh_hybrid_10yr.log": "完成: 120952 行 / 失败 782\n"})
    _with_funds(conns, pending=(), done=("000001", "000002"))
    res = ls.evaluate(conns, root, NOW)
    r = _row(res, "fund_holdings")
    assert r["pending"] == 0, f"待办数算错: {r['pending']}"
    assert r["severity"] == "OK", (
        f"无待办却判 {r['severity']} — 假阳性（把「闲」当「卡」）")
    assert "fund_holdings" not in res["stalled"]
    assert "fund_holdings" not in res["done"], (
        "不得再落回 DONE —— 那正是「终态标记永久盖住后续失败」的根因")


# ── ★ F. 坏样本（假阴性回归闸）: **有待办** + marker 冻死 ⇒ 必须 STALLED ──
def test_pending_job_with_outstanding_work_is_stalled(tmp_path):
    """**已知坏样本（本守卫的核心靶）**: 出现一只新股票型基金（`pending=1`）却没被补进去。

    这正是 09-20 扫出的缺陷形态: `backfill_fund_holdings_2016.py:214` 位置式 INSERT
    对活表 4 列必然抛错 ⇒ 载荷被 rollback 带走 ⇒ marker 推不动。
    **修前** `done` 标记会把这一格判成 DONE（永远不 FAIL）⇒ 缺陷无告警通路。
    ⇒ 本条断言 STALLED: 证明假阴性**确实被堵上了**, 不是换了个地方藏。
    """
    conns, root = _build(tmp_path,
                         market_over={"fund_holdings": _STALE_MARKER},
                         logs={"fh_hybrid_10yr.log": "完成: 120952 行 / 失败 782\n"})
    _with_funds(conns, pending=("999999",), done=("000001",))
    res = ls.evaluate(conns, root, NOW)
    r = _row(res, "fund_holdings")
    assert r["pending"] == 1, f"待办数算错: {r['pending']}"
    assert r["severity"] == "STALLED", (
        f"**有活却推不动**却只判 {r['severity']} — 假阴性, 缺陷又藏起来了")
    assert "fund_holdings" in res["stalled"], "未进 stalled 名单 ⇒ --strict 抓不到"


# ── 覆盖闸 ②: 待办数查不出来时**不得**静默按「无待办」放行 ─────────────
def test_pending_query_failure_does_not_silently_pass(tmp_path):
    """fail-safe: `pending` 查询报错(表/列缺失) ⇒ 退回无 pending 的老判据,
    **绝不**当成 pending=0（那会把「查不出」变成「没事」——本项目三病根之一）。"""
    res = _run(tmp_path, market_over={"fund_holdings": _STALE_MARKER})
    # _build 建的表没有 fund_code 列 ⇒ pending 查询必然报错
    r = _row(res, "fund_holdings")
    assert r["pending"] is None, f"查不出时应为 None, 实得 {r['pending']}"
    assert r["severity"] == "STALE?", (
        f"查不出待办却判 {r['severity']} —— 既不该 OK(静默放行) 也不该 STALLED(武断)")
    assert "fund_holdings" not in res["stalled"]


# ══════════════════════════════════════════════════════════════════════════
# ★ H/I/J (2026-09-20): `concept_boards_ths` —— **哨兵盯错了表**（第三种答案）
#
# 实测: 旧配置(table=_concept_board_progress.updated_at, tol=26, done=...) 长期显示
#   [DONE] 停更=184.1h。**但真产物每天在动** —— concept_member_snapshot 09-13→09-19
#   逐日 ~900 行; _concept_snapshot_state.last_snapshot_date 每天推进。
# 根因(collect_concept_boards_ths.py:293-301): _concept_board_progress **只在
#   「不带 --snapshot」的 else 分支才写**, 而每日唯一调用者(concept_board_daily.bat:8)
#   **恒带 --snapshot** ⇒ 哨兵盯的那张表**按设计不再被写**。
# ⇒ **不是停摆, 是哨兵指错表。** 判据: 「日志在动、marker 不动」先问
#   「这张表按设计还该动吗」, 再问是不是停摆。
# ⚠ tol=50h 是**实测标度**: marker 是日期型, `_norm_ts("2026-09-19")`=当日 00:00
#   ⇒ 正常运转 age 恒 ~24-48h(23:30 跑完写当日, 下次跑前达 ~47.5h) ⇒ 旧 26h 必假阳性。
#   ⚠ **不能反向放大到 ~456h**(19 天) —— 那会容许连停 18 天才报。
# NOW = 2026-09-19 13:00 ⇒ marker=09-18 → 37.0h(正常带内); marker=09-17 → 61.0h(漏跑一次)
# ══════════════════════════════════════════════════════════════════════════

def test_date_marker_daily_job_normal_age_is_ok(tmp_path):
    """**误导样本（挡假阳性）**: 日期型 marker 在**正常运转带**内(~37h) ⇒ 必须 OK。

    拿本题真值形态: 09-18 23:30 那轮写了 last_snapshot_date=2026-09-18,
    到 09-19 13:00 看就是 37h。**旧 tol=26h 会在这里误报 STALLED**
    （实测线上 40.96h > 26h, 就是这个假阳性）。
    """
    res = _run(tmp_path, market_over={"concept_boards_ths": "2026-09-18"})
    r = _row(res, "concept_boards_ths")
    assert r["tol"] == 50 and r["tol_unit"] == "h", f"标度不对: {r['tol']}{r['tol_unit']}"
    assert 26 < r["lag"] < 50, f"喂靶构造失败: 应落在 26~50h 的争议带, 实得 {r['lag']}h"
    assert r["severity"] == "OK", (
        f"正常运转带内判 {r['severity']} — 假阳性（旧 tol=26h 的病）")
    assert "concept_boards_ths" not in res["stalled"]


def test_date_marker_daily_job_stopped_is_stalled(tmp_path):
    """**坏样本（假阴性回归闸）**: 漏跑一整天(marker 停在 09-17, 61h) ⇒ 必须 STALLED。

    若 marker 停在**真游标**上却只判 OK/STALE?, 「每日 job 悄悄不跑了」就没人报 ——
    那正是本哨兵存在的理由。`--strict` 必须能抓到（⇒ 必须进 `stalled`）。
    """
    res = _run(tmp_path, market_over={"concept_boards_ths": "2026-09-17"})
    r = _row(res, "concept_boards_ths")
    assert r["lag"] > 50, f"喂靶构造失败: 应超过 tol, 实得 {r['lag']}h"
    assert r["severity"] == "STALLED", (
        f"每日 job 漏跑一整天却只判 {r['severity']} — 假阴性")
    assert "concept_boards_ths" in res["stalled"], "未进 stalled ⇒ --strict 抓不到"


def test_concept_boards_watches_the_table_the_daily_path_writes():
    """**守类别**: 该 job 的 marker 必须指向**每日 `--snapshot` 分支真正写的表**。

    旧配置盯 `_concept_board_progress` —— 它只在「不带 --snapshot」的 else 分支被写,
    而每日唯一调用者恒带 `--snapshot` ⇒ 永远不动, 却因 done 标记长期显示 [DONE]。
    本断言不写死表名, 而是**对准写者**: 从 `collect_concept_boards_ths.py` 里
    取出「daily .bat 实际带上 `--snapshot` 时」会写的那张表, 要求哨兵盯的就是它。
    """
    import re as _re
    root = Path(__file__).resolve().parent.parent
    bat = (root / "concept_board_daily.bat").read_text(encoding="utf-8", errors="replace")
    assert "--snapshot" in bat, (
        "daily .bat 不再带 --snapshot ⇒ 本测试的前提变了, 必须重判（别直接删）")
    src = (root / "collect_concept_boards_ths.py").read_text(encoding="utf-8", errors="replace")
    # args.snapshot 为真那一支里写的表 = 真游标
    m = _re.search(r"if args\.snapshot:\s*\n(?:\s*.*\n)*?\s*conn\.execute\(\s*"
                   r"\"INSERT OR REPLACE INTO (\w+)", src)
    assert m, "解析不出 snapshot 分支写的表 —— 解析器失效, 修测试别看代码改结论"
    real_table = m.group(1)
    j = next(x for x in ls.JOBS if x["name"] == "concept_boards_ths")
    assert j["table"] == real_table, (
        f"哨兵盯 {j['table']} 而每日 --snapshot 分支写 {real_table} "
        f"⇒ 盯的表按设计不再被写（这正是 184.1h 那次的根因）")
    assert not j.get("done"), "每日真产物不该挂终态完成标记（会永久盖住停摆）"


# ══════════════════════════════════════════════════════════════════════════
# ★ K/L/M (2026-09-20): `money_flow_sina` —— marker 的真实节奏是**周度**, 不是每日
#
# 实测(2026-09-20): 原 tol=26h ⇒ 每周约 **6.4 天**处于假 STALLED ⇒ 把 --strict 的 rc 钉死。
# 根因(backfill_money_flow_sina.py:191-193): `todo = symbols - done`, 而周六
#   weekend_pipeline STEP 0 跑 `--clear-progress`(先 DELETE 进度表再全量重写)
#   ⇒ 工作日 no-arg 跑时 todo=0 ⇒ 循环不进 ⇒ marker 不推进。
# 实测间隔(STEP0 完成→下次完成): 167.6h / 168.7h / 168.0h ⇒ **最长 168.7h**
#   4/4 周六全跑, NumberOfMissedRuns=0, StartWhenAvailable=True。
# NOW = 2026-09-19 13:00 ⇒ 168.7h 前 = 2026-09-12 12:18; 336h 前 = 2026-09-05 13:00
# ══════════════════════════════════════════════════════════════════════════

def test_weekly_marker_within_measured_gap_is_ok(tmp_path):
    """**误导样本（挡假阳性）**: marker 落后 **168.7h**（= 实测的最长周度间隔）⇒ 必须 OK。

    这是线上真形态: 周六 STEP 0 写完, 下个周六才再写。**旧 tol=26h 会在这里判 STALLED**
    —— 而且不是偶尔, 是**每周 6.4 天**都这样, 于是把 --strict 的 rc 钉死为 1。
    """
    res = _run(tmp_path, market_over={"money_flow_sina": "2026-09-12 12:18:00"})
    r = _row(res, "money_flow_sina")
    assert r["tol"] == 180, f"容差没改成实测值: {r['tol']}"
    assert 168 < r["lag"] < 180, f"喂靶构造失败: 应落在 168~180h, 实得 {r['lag']}h"
    assert r["severity"] == "OK", (
        f"实测最长的正常周度间隔被判 {r['severity']} — 假阳性（旧 tol=26h 的病）")
    assert "money_flow_sina" not in res["stalled"]


def test_weekly_marker_missing_a_whole_run_is_stalled(tmp_path):
    """**坏样本（假阴性回归闸）**: 漏掉一整个周六（落后 336h）⇒ 必须 STALLED 且进 stalled。

    容差放宽**不等于**放弃告警: 漏一周就该报。若只判 OK/STALE?, 「周度全量悄悄不跑了」
    就再没人报 —— 那正是放宽 tol 最容易被顺手做掉的代价。
    """
    res = _run(tmp_path, market_over={"money_flow_sina": "2026-09-05 13:00:00"})
    r = _row(res, "money_flow_sina")
    assert r["lag"] > 180, f"喂靶构造失败: 应超过 tol, 实得 {r['lag']}h"
    assert r["severity"] == "STALLED", (
        f"漏掉一整个周度全量却只判 {r['severity']} — 假阴性")
    assert "money_flow_sina" in res["stalled"], "未进 stalled ⇒ --strict 抓不到"


def test_weekly_job_has_no_permanent_marker():
    """**守类别**: 该 job 不得挂终态完成标记 —— 它会永久盖住「之后漏跑的那一周」。

    原配置的 done 两条**都不可靠**: `完成: done=` 是**死正则**(日志里 0 次命中,
    真实文案是 `完成: 本次落库 N 行`); `STEP 0: backfill OK` 只在 pipeline 恰好在
    STEP 0 之后被打断时才落进尾部 ⇒ DONE 短路。
    ⇒ 超容差必须是**确定缺陷**: 用 regular_producer, 不用 done。
    """
    j = next(x for x in ls.JOBS if x["name"] == "money_flow_sina")
    assert not j.get("done"), (
        f"又挂上终态完成标记了: {j.get('done')!r} —— 会永久盖住之后漏跑的那一周")
    assert j.get("regular_producer") is True, (
        "没有 regular_producer ⇒ 超容差只会报 ?STALE?, 放宽 tol 后就再也抓不到停摆")


# ══════════════════════════════════════════════════════════════════════════
# ★ `_marker(recent=N)` —— 只读提速，且**等价性必须被钉住**
#
# 2026-09-20 实伤：`MAX(collected_at) FROM futures_minute`（5663 万行、该列无索引）
# 实测 **19.5–21 s**，而本哨兵其余 7 个 job 全部 ≤0.08 s ⇒ **这一条吃掉了
# `check_pending.py` 的 20 s hook 预算** ⇒ **整段长跑哨兵从未被注入过**。
# 修法：`MAX(col) FROM (最后 N 行 by rowid)`（实测 0.00s，判决不变）。
# ⚠ 假设 = 该表**追加写**且 `col` 随写入顺序单调；**违反时取到更旧的值 ⇒ 报 STALE ⇒ fail-loud**（安全方向）。
# ══════════════════════════════════════════════════════════════════════════

def test_marker_recent_equals_full_max_on_append_only_table(tmp_path):
    """**核心判据**：追加写表上 `recent=N` 必须与全局 MAX **完全相等**。"""
    import sqlite3
    db = tmp_path / "m.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE t (k TEXT)")
    # ⚠ 必须**单调** —— 这正是被测函数的**前提**（「追加写且 col 随写入顺序单调」）。
    #   我第一版写成 `i % 28`（循环值）⇒ fixture 违反了前提 ⇒ 测试 FAIL。
    #   **那是 fixture 错，不是生产错**（判据：前提写在该函数 docstring 里）。
    for i in range(500):
        c.execute("INSERT INTO t VALUES (?)", (f"2026-{i // 28 + 1:02d}-{i % 28 + 1:02d}",))
    c.commit()
    full, _ = ls._marker(c, "t", "k")
    for n in (1, 10, 100, 10000):          # N > 行数也要正确
        got, _ = ls._marker(c, "t", "k", n)
        assert got == full, f"recent={n} 得 {got}，全局 MAX 为 {full}"
    c.close()


def test_marker_recent_fails_loud_when_older_rows_appended(tmp_path):
    """**反例（必须 fail-loud，不能 fail-silent）**：末尾追加**更旧**的行 ⇒
    `recent` 取到的值**小于**全局 MAX ⇒ 哨兵会报 STALE，而不是谎报「正常」。

    这条把「不安全方向」钉死：假设被违反时**朝报警的方向错**，不是朝沉默的方向错。
    """
    import sqlite3
    db = tmp_path / "m2.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE t (k TEXT)")
    c.execute("INSERT INTO t VALUES ('2026-09-19')")     # 真正的最大值
    for _ in range(200):
        c.execute("INSERT INTO t VALUES ('2020-01-01')")  # 之后追加更旧的行
    c.commit()
    full, _ = ls._marker(c, "t", "k")
    got, _ = ls._marker(c, "t", "k", 50)
    assert full == "2026-09-19", f"喂靶构造失败: {full}"
    assert got < full, (
        f"recent=50 得 {got}，应**小于**全局 MAX {full} —— "
        f"若它反而相等，说明本守卫的「假设被违反」场景没造出来")
    c.close()


def test_futures_minute_job_declares_marker_recent():
    """**结构守卫**：那个 5663 万行的 job 必须声明 `marker_recent`（否则 hook 又被吃掉）。
    守**类别**（「超大表的 marker 不能走全表 MAX」），不守具体数字。"""
    j = [x for x in ls.JOBS if x["name"] == "futures_minute"]
    assert j, "找不到 futures_minute job"
    assert j[0].get("marker_recent"), (
        "futures_minute 未声明 marker_recent ⇒ `MAX(collected_at)` 全表扫 5663 万行(19.5s) "
        "⇒ 吃掉 check_pending 的 20s hook 预算 ⇒ 整段长跑哨兵不会被注入（09-20 实伤）")


def test_no_td_job_carries_a_done_marker():
    """**结构守卫**：`kind=="td"` 的 job 一律不得带 `done=`（守**类别**，⛔ 不守具体名字）。

    依据（读码核过控制流，⛔ 不是按注释采信）：`done` 全脚本只有三个读取点，**全在 `cal` 分支内** ——
      · `:316 elif done and j["kind"] == "cal":`（DONE 短路，显式要求 cal）
      · `:324 elif j["kind"] == "td":`（td 分支**不读 `done`**，只看 lag）
      · `:358 definite = bool(j.get("done")) or ...`（在 `:333 elif j["kind"]=="cal"` 内部）
    ⇒ 对 td job，`done` 是**死配置**：唯一活效果是报告行 `↳ 完成标记命中`(`:401`)，
      而那一行**不代表收尾** —— 它曾把 `docs/AUTONOMOUS-BRIEF-20260926.md:2497` 骗成证据。

    ⚠ `:364` 对 `concept_boards_ths` 已有一条同名判据，但那条只守 **1 个形状**；
    本断言 = 把该原则提升到**全类别**（[[work-style-guard-must-fail-on-known-bad]] 的「守类别非形状」）。
    ⭐ 自证非平凡：HEAD 上 `mairui_ztgc` / `futures_daily` 真实是这个形状
    （双向夹逼实测 HEAD→红出这两个名字、本树→绿），故谓词不是恒真。
    """
    bad = [j["name"] for j in ls.JOBS if j.get("kind") == "td" and j.get("done")]
    assert not bad, f"td job 挂了终态完成标记（死配置 + 会误导报告行）: {bad}"
    # ⭐ 自证（准则 10）：谓词必须能认出「一个确定带 done 的 td job」，否则本守卫恒真。
    _probe = {"name": "__probe__", "kind": "td", "done": [("_x.log", "完成")]}
    assert [j["name"] for j in [_probe]
            if j.get("kind") == "td" and j.get("done")] == ["__probe__"], (
        "谓词认不出带 done 的 td job ⇒ 本守卫恒真（准则 06）")
