"""`freshness_sentinel` 的回归测试（09-19，A12）。

★ 本文件的核心是**自证**（见记忆 `work-style-guard-must-fail-on-known-bad`）:
  拿一个**已知坏样本**（某张有生产者的表落后 5 个交易日）喂进去，断言它 **FAIL + rc=1**；
  再拿**好样本**断言 rc=0。**只有「坏版本会响 + 好版本不响」同时成立，哨兵才算存在。**

⚠ 为什么必须按**交易日**判滞后: 日历日口径下，每个周一都会把「周一 vs 周五」
  报成滞后 3 天 ⇒ 哨兵上线第一天就变成假阳性机器。下面 `test_weekend_gap_is_not_stale`
  专门锁死这一条。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "freshness_sentinel",
    Path(__file__).resolve().parent.parent / "scripts" / "freshness_sentinel.py")
fs = importlib.util.module_from_spec(_SPEC)
sys.modules["freshness_sentinel"] = fs
_SPEC.loader.exec_module(fs)

# 连续 10 个交易日（含跨周末：09-11 周五 → 09-14 周一）
CAL = ["2026-09-18", "2026-09-17", "2026-09-16", "2026-09-15", "2026-09-14",
       "2026-09-11", "2026-09-10", "2026-09-09", "2026-09-08", "2026-09-07"]


# ⚠⚠ 2026-10-01：`stock_daily` 与 `stock_daily_qfq` **必须带 `code` 列**。
#   权威判据 `_check_qfq_completeness.check()` 的 SQL 同时用 `s.code` 与 `q.code`
#   （它按 code 做 LEFT JOIN）⇒ 只给一个 `date` 列会让它 `no such column: q.code`
#   ⇒ 那一行掉进 `UNCLASSIFIED`「**判不了**（⛔ 不是通过）」。
#   ⚠⚠ 而那**不会**让测试变红（`fails` 只装 FAIL）⇒ ⭐ **测试会绿，但绿在「判不了」上
#   （空满足），⛔ 不是绿在「覆盖率完好」上** —— 2026-10-01 我当场把那一行打出来才看见。
_CODES = ("000001", "000002", "600000")     # ⛔ 都不带 `16` 前缀（LOF 整类不在 qfq，见权威）
# ⚠⚠ 2026-10-15：`stock_daily` **必须带 `volume` 列**（同 2026-10-01 那次 `code` 列的失效模式）。
#   权威判据的 SQL 现在含 `AND s.volume > 0`（用户逐字裁决「停牌日不算缺口」；
#   证据 `docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`）
#   ⇒ 只给 `(date, code)` 会让它 `no such column: s.volume`
#   ⇒ 那一行掉进 `UNCLASSIFIED` ⇒ ⭐ **测试照样绿，但绿在「判不了」上（空满足）**，
#   正是 `test_qfq_row_is_genuinely_judged_not_vacuous` 专门钉住的那件事。
_SUSP = "000003"          # ⭐ 停牌股：`volume=0`、⛔ 无 qfq 行 ⇒ 权威**必须排除它**（不是缺口）


def _mk_db(tmp_path, table_dates: dict[str, str | None]) -> str:
    """建一个只含哨兵所需表的最小库。`table_dates` 里没给的表 ⇒ 全取时钟日。"""
    p = tmp_path / "m.db"
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE stock_daily (date TEXT, code TEXT, volume REAL)")
    s_rows = [(d, c, 1000.0) for d in CAL for c in _CODES]
    # ⭐ 停牌股：**每日都在** `stock_daily`、`volume=0`、⛔ 无 qfq 行 —— 新判据必须忽略它
    s_rows += [(d, _SUSP, 0.0) for d in CAL]
    conn.executemany("INSERT INTO stock_daily VALUES (?,?,?)", s_rows)
    # ⚠ 用 `fs.classified_specs()` 而不是自己拼三个名单：09-20 新增 EVENT_GATED /
    #   NON_SENSOR 两个 bucket 时，自拼版本的用例当场碎了 2 条（新表在最小库里不存在
    #   ⇒ NODATA ⇒ main() 返回 2）。收敛到哨兵里的那一个函数就不会再碎。
    specs = fs.classified_specs()
    done = {"stock_daily"}
    for t, c in specs:
        if t in done:
            continue                    # stock_daily 已作时钟表建过
        done.add(t)
        if t == "stock_daily_qfq":
            # ⭐ 让权威**真的能判一次**：与 `stock_daily` 同日、同 code 集 ⇒ 全覆盖 ⇒ OK。
            #   ⛔ 不这么做的话本文件会「绿在判不了上」（见上面那段为什么）。
            d = table_dates.get(t, CAL[0])
            conn.execute("CREATE TABLE stock_daily_qfq (date TEXT, code TEXT)")
            # ⭐ 2026-10-05：权威 `_check_qfq_completeness` 的 SQL 现用
            #   `... FROM stock_daily_qfq INDEXED BY idx_qfq_date`（`aa6677fb` 的加速修；
            #   ⚠ **刻意** fail-loud：索引缺失即报「判不了」，⛔ 不静默降级）⇒ 临时库**必须**建
            #   同名索引，否则本文件会红在「判不了」上（那不是本用例要测的东西；生产库有该索引）。
            conn.execute("CREATE INDEX idx_qfq_date ON stock_daily_qfq(date)")
            if d:
                conn.executemany("INSERT INTO stock_daily_qfq VALUES (?,?)",
                                 [(d, c) for c in _CODES])
            continue
        conn.execute(f"CREATE TABLE {t} ({c} TEXT)")
        d = table_dates.get(t, CAL[0])
        if d:
            conn.execute(f"INSERT INTO {t} VALUES (?)", (d,))
    conn.commit()
    conn.close()
    return str(p)


def _run(db: str, clock: str | None = None):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    return fs.evaluate(conn, clock)


# ── ★ 坏样本：有生产者的表落后 5 个交易日 ⇒ 必须 FAIL ────────────────────
def test_known_bad_stale_producer_fails(tmp_path):
    db = _mk_db(tmp_path, {"money_flow_daily": "2026-09-11"})   # 时钟 09-18, 落后 5td
    res = _run(db)
    assert "money_flow_daily" in res["fails"], (
        f"落后 5 个交易日的表未被判 FAIL — fails={res['fails']}")
    row = next(r for r in res["rows"] if r["table"] == "money_flow_daily")
    assert row["lag"] == 5, f"滞后交易日数算错: {row}"
    assert row["severity"] == "FAIL"


def test_strict_exit_code_1_on_bad(tmp_path, monkeypatch):
    """⚠ 2026-09-26 随 `N8` **改判据**（⛔ 不是「改测试让它变绿」）：

    原断言是「坏样本 ⇒ rc=1」，而 `N8` 把退出码从**存在量**改成**变化量**
    ⇒ ⭐ **首次**遇到坏集合（无基准）现在是 **rc=3**（新停摆）；**同一集合再来**才是 **rc=1**（旧债）。
    ⇒ 本用例**改成把两档都断言** —— ⭐ **比原来更强**（原来只测了「有 FAIL」这一件事）。
    ⚠ 旧的 `rc==1` 语义若被别处依赖，那种调用方要一起看（`N8` 的 note 明写这条）——
    实测：全仓**无** `errorlevel` 式消费，唯一「调用方」就是本文件的旧断言。
    """
    db = _mk_db(tmp_path, {"money_flow_daily": "2026-09-11"})
    # ⚠⭐ **必须 patch 本模块自己的 `fs`**（⛔ 不靠 conftest）：
    #   实测：conftest 里 patch `sys.modules["freshness_sentinel"]` 在全套里**会失手** ——
    #   因为别的测试可能**重新注册**过那个名字 ⇒ `sys.modules[...]` 与本文件的 `fs`
    #   **不是同一个对象** ⇒ 隔离落空 ⇒ ⭐ 真 `logs/` 被写。
    #   ⭐ 教训与今天另两例同族：**「我 patch 的对象」必须就是「被测的那个对象」明写的那个**。
    monkeypatch.setattr(fs, "FAILSET_STATE", str(tmp_path / "freshness_last_fails.json"))
    monkeypatch.setattr(sys, "argv",
                        ["x", "--db", db, "--strict", "--record-state"])
    assert fs.main() == 3, "首次（无基准）遇坏样本 = 新停摆 ⇒ 必须 rc=3"
    assert fs.main() == 1, "同一坏集合再来 = 已知旧债 ⇒ 必须 rc=1（这才是原来那条断言）"


# ── 好样本：全部跟上时钟 ⇒ 不响 ──────────────────────────────────────────
def test_good_sample_is_silent(tmp_path, monkeypatch):
    db = _mk_db(tmp_path, {})
    res = _run(db)
    assert res["fails"] == [], f"好样本误报 FAIL: {res['fails']}"
    monkeypatch.setattr(sys, "argv", ["x", "--db", db, "--strict"])
    assert fs.main() == 0, "好样本下 --strict 必须退出码 0"


def test_source_t1_expected_lag_passes_and_reports_raw_lag(tmp_path):
    """⭐ 2026-10-17（用户授权 · 处方 ⑤ 的第二支）：`etf_premium_nav_daily` 的**源侧契约 T-1**。

    ⚠ 本格锁三件事（准则 05 双向夹逼的「好」那一半）：
      ① 表尾 = **上一交易日**（lag=1）⇒ **OK**（⛔ 不是 FAIL）；
      ② 打印的 `lag` 字段必须是**原始**交易日滞后 `1`，⛔ 不是被期望值抵掉的 `0`
         —— 否则「落后几天」这个**事实**会被判定逻辑改写成谎；
      ③ `tol` 仍是 **0**（⭐ 用 `SOURCE_EXPECT_LAG_TD` 承载期望，⛔ 不是把容差放成 1）。
    """
    db = _mk_db(tmp_path, {"etf_premium_nav_daily": CAL[1]})   # 时钟 09-18, 表尾 09-17
    res = _run(db)
    row = next(r for r in res["rows"] if r["table"] == "etf_premium_nav_daily")
    assert row["severity"] == "OK", f"源侧 T-1 被误判（{row['note']!r}）"
    assert row["lag"] == 1, f"`lag` 字段被改写了（应为原始滞后 1）: {row}"
    assert row["tol"] == 0, f"容差被放宽了（应为 0，由 SOURCE_EXPECT_LAG_TD 承载）: {row}"
    assert "etf_premium_nav_daily" not in res["fails"]


def test_source_t1_expected_lag_still_catches_a_real_stall(tmp_path):
    """⭐ 已知坏样本：表尾落后 **2 个交易日** ⇒ 必须 **FAIL**（期望值只抵掉 1 天）。

    ⚠ 这就是「⛔ 不是把容差改成 1 就算完」的差别所在：真停更仍要在**第一天**被抓住。
    """
    db = _mk_db(tmp_path, {"etf_premium_nav_daily": CAL[2]})   # 时钟 09-18, 表尾 09-16 ⇒ lag=2
    res = _run(db)
    row = next(r for r in res["rows"] if r["table"] == "etf_premium_nav_daily")
    assert row["severity"] == "FAIL", f"真停更被期望值吃掉了: {row}"
    assert row["lag"] == 2, row
    assert "etf_premium_nav_daily" in res["fails"]
    assert "源侧契约" in row["note"], f"FAIL 理由没写明 T-1 期望的来历: {row['note']!r}"


def test_qfq_row_is_genuinely_judged_not_vacuous(tmp_path):
    """⭐⭐ **反向夹逼**：`stock_daily_qfq` 那一行必须是**真判过的 `OK`**，⛔ 不是 `UNCLASSIFIED`。

    ⚠ 存在理由（2026-10-01 一手实测）：权威判据 `_check_qfq_completeness.check()` 原来
      **自己开一条到【生产库】的连接** ⇒ 本文件给它临时库也没用 ⇒ 那条「好样本必须静默」
      的断言**随生产覆盖率红绿**，⛔ 抓不到本分支的代码回归。
      改成传「调用者正在用的那个库」之后，隐形风险**换了个方向**：临时库若缺 `code` 列，
      权威会报 `no such column: q.code` ⇒ 该行掉进 `UNCLASSIFIED`「**判不了**」——
      ⭐ 而 `fails` 只装 `FAIL` ⇒ ⭐ **测试照样绿，但那是【空满足】**（准则 17 的半个修复）。
      ⇒ 本断言把「绿」**钉在 `OK` 上**：谁把 `_mk_db` 的 `code` 列拿掉，这里**立刻红** ✓
    """
    db = _mk_db(tmp_path, {})
    res = _run(db)
    rows = [r for r in res["rows"] if r["table"] == "stock_daily_qfq"
            and str(r.get("producer", "")).startswith("authority")]
    assert len(rows) == 1, f"⛔ 期望恰有一行来自权威的 qfq 判定，实得 {len(rows)}: {rows}"
    row = rows[0]
    assert row["severity"] == "OK", (
        f"⛔ qfq 那一行不是真判过的 OK（⚠ UNCLASSIFIED = 空满足，看着绿而已）: {row}")
    assert "判不了" not in (row.get("note") or ""), row
    # ⭐ 2026-10-15 反向夹逼：上面那个 `OK` **必须是在「有停牌股」这个前提下达成的** ——
    #   ⛔ 否则它没在测新判据（准则 06：这条要能答出「什么输入下它为假」）。
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    n_susp = c.execute("SELECT COUNT(*) FROM stock_daily WHERE code=? AND volume=0",
                       (_SUSP,)).fetchone()[0]
    n_susp_qfq = c.execute("SELECT COUNT(*) FROM stock_daily_qfq WHERE code=?",
                           (_SUSP,)).fetchone()[0]
    c.close()
    assert n_susp == len(CAL), (
        "⚠ fixture 里没有停牌样本 ⇒ 上面那条 OK 没在测新判据（实测停牌行 %d）" % n_susp)
    assert n_susp_qfq == 0, "停牌样本不该有 qfq 行（⛔ 否则它就不是「缺」的那个负样本了）"


# ── ★ 交易日口径：跨周末不得误报 ─────────────────────────────────────────
def test_weekend_gap_is_not_stale(tmp_path):
    """时钟=周一(09-14)、表=上周五(09-11)：**日历日差 3 天，交易日差 1 天**。

    取 `valuation_daily`（容差 2 交易日）⇒ 必须 OK。
    若按日历日判，这里会 3 > 2 误报 FAIL —— 这就是本用例要挡的假阳性。
    """
    cal = ["2026-09-14", "2026-09-11", "2026-09-10", "2026-09-09", "2026-09-08"]
    db = _mk_db(tmp_path, {"valuation_daily": "2026-09-11"})
    # 把库里的交易日序列缩到「09-14 是最近交易日」
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM stock_daily")
    conn.executemany("INSERT INTO stock_daily VALUES (?,?,?)",
                     [(d, c, 1000.0) for d in cal for c in _CODES]
                     + [(d, _SUSP, 0.0) for d in cal])   # ⚠ 与 `_mk_db` 同形（含 volume）
    conn.execute("UPDATE observation_auction SET date='2026-09-14'")
    conn.commit()
    conn.close()
    res = _run(db)
    row = next(r for r in res["rows"] if r["table"] == "valuation_daily")
    assert row["lag"] == 1, f"跨周末应算 1 个交易日, 实得 {row['lag']}"
    assert row["severity"] == "OK", "跨周末被误报为 stale（日历日口径的假阳性）"


# ── 「无每日生产者」的表：停更必须**不**判 FAIL ─────────────────────────
def test_no_producer_table_never_fails(tmp_path):
    db = _mk_db(tmp_path, {"valuation_baostock_hist": "2026-09-07"})
    res = _run(db)
    assert "valuation_baostock_hist" not in res["fails"], (
        "「无每日生产者(设计如此)」的表被误判成 FAIL ⇒ 哨兵会变噪声源")
    row = next(r for r in res["rows"] if r["table"] == "valuation_baostock_hist")
    assert row["severity"] == "INFO"


# ── fail-loud：表缺失/为空 ⇒ NODATA + rc=2，绝不报「正常」 ──────────────
def test_missing_table_is_fail_loud(tmp_path, monkeypatch):
    p = tmp_path / "empty.db"
    sqlite3.connect(str(p)).close()
    monkeypatch.setattr(sys, "argv", ["x", "--db", str(p)])
    assert fs.main() == 2, "读不到数据时必须 rc=2, 不得报「正常」"


def test_nonexistent_db_is_fail_loud(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", "--db", str(tmp_path / "nope.db")])
    assert fs.main() == 2


# ── 备份目录新鲜度（2026-09-19 审计发现的**静默漏跑**）─────────────────────
# 实测：近 5 周里备份在 **3 个交易日**静默没跑（08-21/09-17/09-18），无人知。
# 根因面：计划任务设的是「只使用交互方式」⇒ 没登录就静默跳过。
# 下面四条合起来才算哨兵存在：坏样本响、好样本不响、读不到报 NODATA、只认目录名。

def _mk_backups(root: Path, days) -> None:
    for d in days:
        (root / f"{d}_153001").mkdir(parents=True, exist_ok=True)


def test_backup_check_fails_when_lagging(tmp_path, monkeypatch):
    monkeypatch.setattr(fs, "BACKUP_DIR", tmp_path)
    _mk_backups(tmp_path, ["20260918"])            # 昨天有 ⇒ lag=1
    got, _ = fs._latest_backup()
    assert got == "2026-09-18"
    assert fs.lag_cal(got, "2026-09-19") == 1 <= fs.BACKUP_TOL
    # **已知坏版本**：删掉 09-18，最新停在 09-17 ⇒ lag=2 > 容差 ⇒ 必须报落后
    (tmp_path / "20260918_153001").rmdir()
    _mk_backups(tmp_path, ["20260917"])
    got2, _ = fs._latest_backup()
    assert got2 == "2026-09-17"
    assert fs.lag_cal(got2, "2026-09-19") == 2 > fs.BACKUP_TOL


def test_backup_check_uses_dirname_not_mtime(tmp_path, monkeypatch):
    """**本轮踩到的坑**：备份目录的 mtime 被批量动过（实测全是 09-15 00:54）
    ⇒ 若用 mtime 判新鲜度，会得出「所有备份都是 09-15」的错结论。必须只认目录名。"""
    import os
    import time
    monkeypatch.setattr(fs, "BACKUP_DIR", tmp_path)
    _mk_backups(tmp_path, ["20260908", "20260916", "20260919"])
    old = time.time() - 86400 * 30
    for d in tmp_path.iterdir():
        os.utime(d, (old, old))                     # 全部改成 30 天前
    got, _ = fs._latest_backup()
    assert got == "2026-09-19", f"用了 mtime 就会得出错的（实得 {got}）"


def test_missing_backup_dir_is_nodata_not_ok(tmp_path, monkeypatch):
    """读不到 ⇒ NODATA，**绝不报「正常」**（同哨兵 docstring ③ 的 fail-loud 铁律）。"""
    monkeypatch.setattr(fs, "BACKUP_DIR", tmp_path / "nope")
    got, note = fs._latest_backup()
    assert got is None and note


def test_backup_dir_with_no_valid_names_is_nodata(tmp_path, monkeypatch):
    """目录名格式变了（或被清空）⇒ NODATA，不是 OK。"""
    monkeypatch.setattr(fs, "BACKUP_DIR", tmp_path)
    (tmp_path / "garbage").mkdir()
    got, note = fs._latest_backup()
    assert got is None and note
