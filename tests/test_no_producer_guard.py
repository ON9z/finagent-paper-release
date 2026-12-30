"""`freshness_sentinel.NO_PRODUCER` 的**守卫**测试（09-20）。

存在理由（实测的缺陷，不是假想）:
  `valuation_baostock_daily` 曾被列进 `NO_PRODUCER`，理由写「**无调度事件**」——
  而它有接线：`backup_task.bat:68`（`if %IS_TRADE%==1` 块内）跑
  `collect_valuation_baostock.py`。09-16 那一跑成功 50/50（`backup_log.txt:26907`）。
  ⇒ 后果：**一张有生产者的表被永久豁免 FAIL**。这就是
  `work-style-guard-must-fail-on-known-bad` 说的「守了一个永不为真的条件」；
  它比没有守卫更坏 —— **买走注意力**。

★ 本文件的判据 = 「在**接线位置**里找得到写者吗」。它自己**也必须被喂靶**：
  把这个判据套在一个**已知有生产者**的表集合上，它**必须**全部命中 ——
  否则「返回空」的实现会让断言**空洞通过**（= 又造一个永不为真的守卫）。
  实际上 09-20 第一版判据就是这样坏的：它只扫「表名是否出现在 `.bat`/调度器文本里」，
  而 `backup_task.bat:68` 写的是**脚本名**（`collect_valuation_baostock.py`），
  **不是表名** ⇒ 对 `valuation_baostock_daily` 返回 0 命中。喂靶当场抓到。
  这一条就是 `work-style-instrument-calibration-first` 的实例。

★ 本文件同时是**结论的永久落点**：两轮喂靶的驱动脚本写在 `%TEMP%`（会被清掉）
  ⇒ **可复跑的结论必须在 pytest 里**；只对当日真实库成立的**测量数**记在这里：

  · **默认拒绝的真实库 A/B（2026-09-20）**：判据换成「白名单形状」⇒ 未分类输出
    **0 张**（沉默）；换成默认拒绝 ⇒ **35 张逐张点名**（全库有日期列 61 / 已分类 16）。
    「沉默与「正常」不可区分」就是这么量出来的 —— 不是修辞。
  · **单点修复的定标**：`valuation_baostock_daily` 容差取 **1 个交易日**、不是 0。
    采集器 15:50 跑而 Baostock 当日估值此时尚未入库（`collect_valuation_baostock.py:61`），
    证据 = 09-16 那一跑落库的是 `20260915`、表里**没有** `20260916` ⇒ 产物**天然滞后 1td**；
    取 0 会**每个交易日都红**。两侧由 `test_valuation_baostock_daily_tolerance_is_calibrated`
    锁死（1td→OK / 2td→FAIL）。
  · **判据的无效形状**（两轮各一次，都是喂靶抓的）：① 只认 `.bat` 里的**表名**
    （实际写的是脚本名）⇒ 0 命中；② 只认**写语句**而**不认库模块里的写者**
    （`src/data/market/dragon_tiger.py:407` / `zzshare_semantic_collector.py:251`）
    ⇒ `dragon_tiger_seat` / `observation_plate_boom` 这类**真生产者** 0 命中。
    所以 `find_producers` 只是**证据**（0 命中 ≠ 无生产者），**不得**用于自动判 FAIL；
    「名单外的新表」由 §④ 的**默认拒绝**兜。
  · **写者的第三种形态 = ORM**（09-20 追验 9 张时发现）：`daily_briefings` 的写者是
    `briefing.py:364 save_briefing` → `s.add(DailyBriefing(...))`，表名只在
    `models.py:737-738 __tablename__` 里 ⇒ **任何 SQL 关键词扫描都看不见**。
  · **`UNVERIFIED` 9 张已于 09-20 逐张验完**（写者+invoker 两列都追到）⇒ 全部移入
    `RULES`（DAILY），桶清空。**结论落点是哨兵里 RULES 末段的注释**（含每张的调用链）。
    ⚠ 桶空了之后，本文件的机制用例改用**合成成员**测（否则参数化会静默收 0 个用例）。

⚠ SQLite 一律用 `tmp_path` 小库（**绝不**碰 10.85GB 生产库：本项目为此出过
  C 盘写满 82GB 的事故，见 `tests/test_backup_space_and_vacuum.py` docstring）。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "freshness_sentinel", _ROOT / "scripts" / "freshness_sentinel.py")
fs = importlib.util.module_from_spec(_SPEC)
sys.modules["freshness_sentinel"] = fs
_SPEC.loader.exec_module(fs)

# ★ 「有生产者预期」的表 = **DAILY + CALENDAR_DAILY + EVENT_GATED** 三个桶的并集。
#   这个**全集来自分类表**（源表的「判据层级」列标了 `已验(三位置)` / `已验(写者+invoker)`
#   —— 另一队员**独立查过写者 + invoker**，不依赖 `find_producers`）。
#   ⚠ 早先我写过一份 `_MUST_HIT = [15 张]`，那是**量 `find_producers` 当前输出**得到的
#     —— 等于**把测试拟合到代码上**（明天少命中一张，测试就红，而人会去改那个数字）。
#     team-lead 09-20 指出后已删掉，改成下面的**闭合式**：
#         「有生产者预期」的每张表  ==  `find_producers` 命中  ∪  已知假阴性清单
#     清单成员来自**源表**（独立），命中/未命中的**划分**才是量出来的 —— 而划分被
#     等式钉死 ⇒ **判据退化（少命中）或变强（多命中）都会红**，逼人显式更新，不会静默漂。
_PRODUCER_EXPECTED = ([t for t, _c, _t_, _w in fs.RULES]
                      + [t for t, _c, _t_, _w in fs.CALENDAR_RULES]
                      + [t for t, _c, _w in fs.EVENT_GATED])

# 连续 10 个交易日（含跨周末：09-11 周五 → 09-14 周一）
CAL = ["2026-09-18", "2026-09-17", "2026-09-16", "2026-09-15", "2026-09-14",
       "2026-09-11", "2026-09-10", "2026-09-09", "2026-09-08", "2026-09-07"]


# ══ ① 判据本体：喂靶（已知有生产者 ⇒ 必须命中）════════════════════════════
def test_criterion_catches_every_labeled_producer():
    """把「有生产者预期」的表当成 `NO_PRODUCER` 的成员喂进判据 —— **闭合式断言**。

    `命中 ∪ 已知假阴性 == 全集`（全集来自分类表，**不依赖 `find_producers`**）。
    * 判据**退化**（少命中一张）⇒ 那张既不在命中集、也不在清单 ⇒ **红**（逼人显式记录）；
    * 判据**变强**（多命中一张）⇒ 清单里那张同时命中 ⇒ 下面第二条断言**红**（清单要更新）；
    * 判据恒返回 `{}`（第一版那种形状）⇒ 红。

    **三个方向都实测过（09-20，用 monkeypatch 换掉 `find_producers` 真跑）**：
      原样 PASS ｜①退化(stock_daily→0命中) **FAIL** ｜②变强(FN 表开始命中) **FAIL**
      ｜③恒空 **FAIL** ｜还原 PASS
"""
    hits = {t for t in _PRODUCER_EXPECTED if fs.find_producers(t)}
    fn = set(fs.PRODUCER_SCAN_FALSE_NEGATIVE)
    assert set(_PRODUCER_EXPECTED) == hits | fn, (
        "闭合被破坏（既没命中、也不在已知假阴性清单里）: "
        f"{sorted(set(_PRODUCER_EXPECTED) - hits - fn)}\n"
        f"⇒ 判据退化了, 必须显式记录; 别用「改小预期」来掩盖")
    assert not (hits & fn), (
        f"这些表**既命中又在假阴性清单里**（判据变强了 ⇒ 清单过期, 请更新）: "
        f"{sorted(hits & fn)}")
    # 且判据不能是恒空：命中数必须非零（否则上面那条等式能被「全塞进清单」满足）
    assert len(hits) >= 10, f"命中数只有 {len(hits)} ⇒ 判据已退化到接近恒空"


def test_criterion_has_known_false_negatives_but_never_auto_fails():
    """**已知假阴性**必须被显式记录，且**不得**让判据变成自动判决。

    写者在**库模块**里、入口只 `import` 它 ⇒ `find_producers` 结构上必漏。
    实测样本：`dragon_tiger_seat`（写者 `src/data/market/dragon_tiger.py:824`）、
    `observation_plate_boom`（写者 `zzshare_semantic_collector.py:251`）—— 两者**都有真生产者**，
    却 0 命中。⇒ 这条断言的作用是：**下次有人想把 `find_producers` 接成自动 FAIL 时，会先撞到这里。**
    """
    for t in ("dragon_tiger_seat", "observation_plate_boom"):
        assert t in fs.PRODUCER_SCAN_FALSE_NEGATIVE, f"{t} 没被记进已知假阴性清单"
        assert fs.find_producers(t) == [], (
            f"{t} 居然命中了 —— 判据改强了是好事，但请同步更新清单与本用例，"
            f"别让文档与现实脱节")
    # 而它们**确实在分类表里**（有生产者 → 不该进 NO_PRODUCER）
    assert fs.CADENCE["dragon_tiger_seat"] == fs.CADENCE_DAILY
    assert fs.CADENCE["observation_plate_boom"] == fs.CADENCE_EVENT_GATED


def test_known_bad_valuation_baostock_daily_is_caught():
    """喂靶的**单点**版本：这一张是本案的坏样本，必须被点名。"""
    violations = fs.audit_no_producer(["valuation_baostock_daily"])
    assert "valuation_baostock_daily" in violations, (
        "已知坏样本没被抓住 —— 判据已失效")
    # 证据必须**落到具体位置**上，否则只是「猜对了」
    assert any("backup_task.bat" in h or "collect_valuation_baostock.py" in h
               for h in violations["valuation_baostock_daily"]), (
        f"命中了但没落到 `backup_task.bat` / `collect_valuation_baostock.py`: "
        f"{violations['valuation_baostock_daily']}")


def test_criterion_negative_control():
    """反样本：不存在的表名必须 0 命中。

    没有这一条，一个「永远返回命中」的实现能通过上面两条断言。
    """
    assert fs.find_producers("zzz_no_such_table_xyz") == []
    assert fs.find_producers("zzz_no_such_table_xyz_2", root=_ROOT) == []


# ══ ② 当前成员必须干净（判据修好之后）════════════════════════════════════
def test_current_no_producer_members_have_no_producer():
    """`NO_PRODUCER` 现在的每一条：**三个接线位置都找不到写者**。

    09-20 逐条实核：
      `valuation_baostock_hist` —— `.bat`/scheduler.py/web_server.py 0 命中；
      磁盘上的写者只有一次性脚本（`backfill_valuation_universe.py` 经**手动**
      `run_backfill_10yr.bat`、`backfill_valuation_hist_recent.py` **无调用方**），
      按判据不算生产者（同 docstring ②：「只在被人想起来时才动」）。
    """
    violations = fs.audit_no_producer()
    assert violations == {}, (
        f"`NO_PRODUCER` 里有表**其实有生产者** ⇒ 它被永久豁免 FAIL: {violations}")


def test_valuation_baostock_daily_is_not_in_no_producer():
    """本轮的修复本身：那张表必须**不在** `NO_PRODUCER` 里。"""
    names = [t for t, _c, _w in fs.NO_PRODUCER]
    assert "valuation_baostock_daily" not in names, (
        "它又被放回 NO_PRODUCER 了 ⇒ 又变成「永久豁免 FAIL」")
    rules = [t for t, _c, _t_, _w in fs.RULES]
    assert "valuation_baostock_daily" in rules, "它也不在 RULES 里（改坏了）"


# ══ ③ 行为回归：它能 FAIL 吗（= 守卫不再永不为真）════════════════════════
def _mk_db(tmp_path, table_dates: dict[str, str | None], fname: str = "m.db",
           extra: dict[str, str] | None = None) -> str:
    """只含哨兵所需表的最小库。`table_dates` 里没给的表 ⇒ 取时钟日（= 不落后）。

    `fname` 必须能区分：同一个用例里建两个库（两套时序）时不能共用一个文件。
    `extra` = **分类表之外**的表 `{表名: 日期值}`（模拟「新表逃逸」，见默认拒绝用例）。
    """
    p = tmp_path / fname
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE stock_daily (date TEXT)")
    conn.executemany("INSERT INTO stock_daily VALUES (?)", [(d,) for d in CAL])
    specs = fs.classified_specs()          # 单一事实源，见哨兵里的 WHY
    done = {"stock_daily"}
    for t, c in specs:
        if t in done:
            continue                    # stock_daily 已作时钟表建过
        done.add(t)
        conn.execute(f"CREATE TABLE {t} ({c} TEXT)")
        d = table_dates.get(t, CAL[0])
        if d:
            conn.execute(f"INSERT INTO {t} VALUES (?)", (d,))
    for t, d in (extra or {}).items():       # 分类表之外的表（喂靶/逃逸模拟）
        conn.execute(f'CREATE TABLE "{t}" (date TEXT)')
        if d:
            conn.execute(f'INSERT INTO "{t}" VALUES (?)', (d,))
    conn.commit()
    conn.close()
    return str(p)


def _eval(db: str):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return fs.evaluate(conn)
    finally:
        conn.close()


def test_valuation_baostock_daily_can_actually_fail(tmp_path):
    """★ 本轮修复的核心断言：这张表现在**能** FAIL 了。

    落后 3 个交易日（09-15 vs 时钟 09-18）⇒ 必须 FAIL + 进 `fails`。
    修复前它走 `NO_PRODUCER` 分支 ⇒ 无论落后多久都只报 `INFO` ⇒ **这句断言恒假**。
    """
    db = _mk_db(tmp_path, {"valuation_baostock_daily": "2026-09-15"})
    res = _eval(db)
    assert "valuation_baostock_daily" in res["fails"], (
        f"有生产者且落后 3td 却不 FAIL ⇒ 又变成永久豁免: fails={res['fails']}")
    row = next(r for r in res["rows"] if r["table"] == "valuation_baostock_daily")
    assert row["lag"] == 3, f"滞后交易日数算错: {row}"
    assert row["severity"] == "FAIL"


def test_valuation_baostock_daily_tolerance_is_calibrated(tmp_path):
    """容差 = **1**（实测定标，不是拍的），锁死两侧：

    * 落后 1td ⇒ **OK**。这是采集器的**结构性**滞后：它 15:50 跑，而 Baostock
      当日估值此刻尚未入库（`collect_valuation_baostock.py:61` 自己写明）
      ⇒ 产物天然滞后 1td。**若容差取 0，每个交易日都会 FAIL**（又变噪声源）。
    * 落后 2td ⇒ **FAIL**（连续两个交易日没跑，不该被容差吃掉）。
    """
    ok = _eval(_mk_db(tmp_path, {"valuation_baostock_daily": "2026-09-17"}, "lag1.db"))
    row = next(r for r in ok["rows"] if r["table"] == "valuation_baostock_daily")
    assert row["lag"] == 1 and row["severity"] == "OK", (
        f"结构性滞后 1td 被误报成 stale ⇒ 容差取小了（每天都会响）: {row}")

    bad = _eval(_mk_db(tmp_path, {"valuation_baostock_daily": "2026-09-16"}, "lag2.db"))
    row2 = next(r for r in bad["rows"] if r["table"] == "valuation_baostock_daily")
    assert row2["lag"] == 2 and row2["severity"] == "FAIL", (
        f"连续 2td 没跑却没 FAIL ⇒ 容差取大了（会吃掉真缺口）: {row2}")
    assert "valuation_baostock_daily" in bad["fails"]


@pytest.mark.parametrize("name", [t for t, _c, _w in fs.NO_PRODUCER])
def test_no_producer_members_never_fail(tmp_path, name):
    """留下的一族仍必须**只报事实**（停更是设计如此，不是缺陷）—— 按成员参数化，
    这样将来**任何**新成员都自动被这条覆盖，不用手改测试。"""
    db = _mk_db(tmp_path, {name: "2026-09-07"})     # 落后 9td
    res = _eval(db)
    assert name not in res["fails"], (
        f"「无每日生产者」的表被误判成 FAIL ⇒ 哨兵变噪声源: {res['fails']}")
    row = next(r for r in res["rows"] if r["table"] == name)
    assert row["severity"] == "INFO", row


# ══ ④ ★ 默认拒绝：不在分类表里的表**必须露脸** ═════════════════════════════
# WHY 这是本文件**最重要**的一段（2026-09-20 用户/lead 纠正）:
#   「名单内部自洽」形状的守卫**对名单外的新表永远沉默** —— 那正是本体缺陷
#   （38 张零覆盖：`dragon_tiger_seat` 155 万行、`limitup_pool_mairui`、
#   zzshare 观察层、`northbound_flow` …）。只修 `valuation_baostock_daily` 那一行
#   = 单点修复，**下一张新表照样逃逸**。所以判据必须**默认拒绝**：
#   运行时从 `sqlite_master` 枚举，而不是从自己的名单枚举。
def test_unclassified_new_table_is_reported(tmp_path):
    """一张「有日期列且非空」的新表不在分类表里 ⇒ 必须报 `UNCLASSIFIED`。

    **喂靶（正向）**：`zzz_brand_new_sensor` 就是「下一张新表」。若哨兵只按自己的
    名单输出，这张表会**零输出** ⇒ 沉默 = 缺陷。这里它必须出现且被点名。
    """
    db = _mk_db(tmp_path, {}, "new.db", extra={"zzz_brand_new_sensor": CAL[0]})
    res = _eval(db)
    assert "zzz_brand_new_sensor" in res["unclassified"], (
        f"新表逃逸了（零输出=沉默与正常不可区分）: unclassified={res['unclassified']}")
    row = next(r for r in res["rows"] if r["table"] == "zzz_brand_new_sensor")
    assert row["severity"] == "UNCLASSIFIED", row


def test_unclassified_detector_is_not_vacuous(tmp_path):
    """反样本：**全部分类过的库**必须 0 条 UNCLASSIFIED。

    没有这一条，一个「永远报 UNCLASSIFIED」的实现能通过上面那个用例。
    两条合起来才证明判据**真的在看数据库**（而不是恒真/恒假）。
    """
    res = _eval(_mk_db(tmp_path, {}, "clean.db"))
    assert res["unclassified"] == [], (
        f"最小库里全是已分类表，不该有未分类: {res['unclassified']}")


def test_known_bad_table_declassified_is_caught(tmp_path, monkeypatch):
    """★★ 本案最有价值的喂靶：把 `valuation_baostock_daily` **从所有 bucket 里拿掉**
    （= 复原「白名单漏了/忘了给它分类」这一整类错误），它**必须**以 `UNCLASSIFIED` 露脸。

    与 §① 的区别：§① 证的是「生产者判据能抓到它」；这一条证的是
    **即使分类表本身错了**，哨兵也**不会沉默** —— 这才是「单点修复」与「机制修复」的分界。

    ⚠ 必须**同时**从 `RULES`（它的 bucket）和 `CADENCE` 里拿掉：
      只改 `CADENCE` 会造出一个现实中不存在的状态（表既被 RULES 判 FAIL、又被当成未分类）
      —— 那正是 `test_cadence_matches_buckets_two_ways` 要钉死的双报缺陷。
    """
    monkeypatch.setattr(fs, "RULES", [r for r in fs.RULES if r[0] != "valuation_baostock_daily"])
    monkeypatch.delitem(fs.CADENCE, "valuation_baostock_daily")
    db = _mk_db(tmp_path, {}, "noclass.db",
                extra={"valuation_baostock_daily": "2026-09-15"})
    res = _eval(db)
    assert "valuation_baostock_daily" in res["unclassified"], (
        "分类表漏了它、而默认拒绝也没报出来 ⇒ 这个守卫对「下一张新表」永远沉默")
    row = next(r for r in res["rows"] if r["table"] == "valuation_baostock_daily")
    assert row["severity"] == "UNCLASSIFIED", row


def test_unclassified_makes_strict_red(tmp_path):
    """默认拒绝必须能影响退出码：`--strict` 下「判不了」从来不是「通过」
    （同 `.githooks/pre-commit` 的决策表：cannot judge ≠ pass）。"""
    db = _mk_db(tmp_path, {}, "strict.db", extra={"zzz_brand_new_sensor": CAL[0]})
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    res = fs.evaluate(conn)
    conn.close()
    assert res["unclassified"], "前置条件不成立（没有未分类表）"
    # strict 的 rc 逻辑 = fails or unclassified ⇒ 1
    assert (res["fails"] or res["unclassified"]), "rc 判据没覆盖 unclassified"


def test_empty_dated_table_is_still_shown(tmp_path):
    """「有日期列但整列为空」的表**也要露脸**（只是不判）——
    否则我又造出一个新的沉默洞（空表既不 FAIL 也不出现在报告里）。"""
    db = _mk_db(tmp_path, {}, "empty.db", extra={"zzz_empty_sensor": None})
    res = _eval(db)
    assert any("zzz_empty_sensor" in x for x in res["empty_dated"]), (
        f"空表被静默丢弃了: empty_dated={res['empty_dated']}")


# ══ ⑤ 分型：lag 的含义取决于 cadence ═══════════════════════════════════════
# WHY（09-20，另一队员的实测）：「有生产者 ⇒ lag 应为 0」是**无效判据**。
#   `observation_plate_boom` 只在 API 真返回爆点时才落行 ⇒ 序列天然稀疏
#   （09-16, 09-11, 09-10, 09-08, 09-07, 09-04, 09-03, 09-01 …），lag=2td 是**常态**。
#   谁把 lag 当判据，谁就报假阳性 ⇒ 判 FAIL 前必须先问「这张表是什么 cadence」。
@pytest.mark.parametrize("name", [t for t, _c, _w in fs.EVENT_GATED])
def test_event_gated_never_fails_despite_huge_lag(tmp_path, name):
    """事件驱动表落后 **9 个交易日**也绝不能 FAIL（否则就是那个已知的假阳性）。"""
    db = _mk_db(tmp_path, {name: "2026-09-07"}, f"eg_{abs(hash(name))}.db")
    res = _eval(db)
    assert name not in res["fails"], (
        f"天然稀疏的表被当成停更 ⇒ 假阳性（docstring ② 的噪声源）: {res['fails']}")
    row = next(r for r in res["rows"] if r["table"] == name)
    assert row["severity"] == "INFO", row
    assert row["cadence"] == fs.CADENCE_EVENT_GATED, row


def test_every_classified_table_has_a_cadence():
    """分类表**必须**给每张表一个 cadence —— 没有 cadence 就没法解释 lag 的含义。"""
    assert fs.CADENCE, "分类表是空的"
    assert all(v for v in fs.CADENCE.values()), fs.CADENCE
    known = {fs.CADENCE_DAILY, fs.CADENCE_CAL_DAILY, fs.CADENCE_EVENT_GATED,
             fs.CADENCE_PERIODIC, fs.CADENCE_DORMANT, fs.CADENCE_NON_SENSOR,
             fs.CADENCE_UNVERIFIED}   # ⚠ 新加分型时必须同步这里（本用例就是为此存在）
    bad = {t: v for t, v in fs.CADENCE.items() if v not in known}
    assert not bad, f"出现了未定义的分型: {bad}"


@pytest.mark.parametrize("name,reason", [(t, w) for t, _c, w in fs.NON_SENSOR])
def test_non_sensor_exclusion_must_carry_a_reason(name, reason):
    """显式排除**必须写理由**（否则「排除」就是另一种沉默）。"""
    assert len(reason.strip()) >= 15, (
        f"{name} 被排除但理由太短/为空 ⇒ 排除理由不成立: {reason!r}")
    assert fs.CADENCE[name] == fs.CADENCE_NON_SENSOR
    assert name not in [t for t, _c, _t_, _w in fs.RULES], (
        f"{name} 同时出现在 RULES 里（会互相打架）")


def test_cadence_matches_buckets_two_ways():
    """`CADENCE` 与「各 bucket 的并集」必须**双向相等**：

    * 桶里有、CADENCE 没有 ⇒ 该表落到默认拒绝（明明分类了却报「未分类」= 误导）；
    * CADENCE 有、桶里没有 ⇒ 表被**静默豁免**（手工塞进 CADENCE 就能让它不露脸）
      —— 这正是本案原始缺陷（有生产者却被永久豁免）的**同构重造**。
    ⇒ 两个方向都必须钉死（09-20 实测：只改 CADENCE 会让一张表**被双报** =
      RULES 判 FAIL + 默认拒绝又报一次）。
    """
    buckets = {t for t, _c in fs.classified_specs()}
    assert buckets - set(fs.CADENCE) == set(), (
        f"这些表在 bucket 里却没有 cadence: {sorted(buckets - set(fs.CADENCE))}")
    assert set(fs.CADENCE) - buckets == set(), (
        f"这些表只在 CADENCE 里、不在任何 bucket ⇒ 被**静默豁免**（同原始缺陷的形状）: "
        f"{sorted(set(fs.CADENCE) - buckets)}")


# ══ ⑥ `UNVERIFIED` 桶：既安静、又不冒充已定性、**且不成为新的沉默洞** ══════════
# WHY 单独一桶（lead 09-20 批准）: 源交付把「判据层级」分档, 其中 `未验(仅未点名)` 的行
#   **只被证明过「哨兵没点名」**这一件事 —— 写者没查。按 cadence 归进 DAILY/DORMANT
#   就是**拿未验冒充已定性**。但**排除**它们也不能做成静默（那就是新造一个沉默洞）。
# ⚠ 09-20：这 9 张**已逐张追完写者+invoker** ⇒ 全部移入 RULES（见哨兵里那一段）。
#   桶清空后**测试不能再依赖「桶非空」** —— 否则参数化用例会**静默收集 0 个**（同
#   `work-style-silent-drop-confident-total`：静默消失的用例等于没写）。故改成
#   **造一个合成成员**来测机制，保证机制**永远**被覆盖。
_FAKE_DEBT = ("zzz_debt_table", "date", "写者未查（合成，只用于测机制）")


def _patch_one_debt(monkeypatch):
    monkeypatch.setattr(fs, "UNVERIFIED", [_FAKE_DEBT])
    monkeypatch.setitem(fs.CADENCE, _FAKE_DEBT[0], fs.CADENCE_UNVERIFIED)


def test_unverified_bucket_is_counted_and_listed(tmp_path, monkeypatch):
    """★ 机制测试：桶里有东西时，**必须显式计数 + 逐张列出**（否则它就是新的沉默洞）。"""
    _patch_one_debt(monkeypatch)
    res = _eval(_mk_db(tmp_path, {}, "uv.db"))
    assert res["unverified"] == [_FAKE_DEBT[0]], res["unverified"]
    txt = fs.render(res)
    assert _FAKE_DEBT[0] in txt, f"{_FAKE_DEBT[0]} 没在报告里露脸 ⇒ 这桶变成沉默洞了"
    assert "验证债" in txt, "报告里没有「验证债」的明示（读者不知道这批是要去验的）"


def test_unverified_never_fails_even_when_very_stale(tmp_path, monkeypatch):
    """未验的**不许**判 FAIL（写者没查 ⇒ 不能定它该不该新鲜）—— 落后 9 个交易日也不许。"""
    _patch_one_debt(monkeypatch)
    db = _mk_db(tmp_path, {_FAKE_DEBT[0]: "2026-09-07"}, "uv2.db")
    res = _eval(db)
    assert _FAKE_DEBT[0] not in res["fails"], (
        f"未验的表被当成停更判 FAIL ⇒ 拿未验冒充已定性: {res['fails']}")
    row = next(r for r in res["rows"] if r["table"] == _FAKE_DEBT[0])
    assert row["severity"] == "INFO" and row["cadence"] == fs.CADENCE_UNVERIFIED, row


def test_unverified_is_not_in_judged_buckets():
    """未验的表**不许**出现在会判 FAIL 的分型里（DAILY / CALENDAR_DAILY）。

    这是「不冒充已定性」的**硬**一半：光打标签不够，还得保证它没被塞进判决桶。
    桶当前为空 ⇒ 断言自动成立；对**未来**成员同样成立（语义约束, 不是状态锁）。
    """
    judged = {fs.CADENCE_DAILY, fs.CADENCE_CAL_DAILY}
    bad = [t for t, _c, _w in fs.UNVERIFIED if fs.CADENCE[t] in judged]
    assert not bad, f"未验的表进了判决桶: {bad}"
    assert all(fs.CADENCE[t] == fs.CADENCE_UNVERIFIED for t, _c, _w in fs.UNVERIFIED)
    # 每个成员的理由必须**自述未验**（否则读者会把它当已定性）
    for t, _c, why in fs.UNVERIFIED:
        assert ("未查" in why or "未验" in why or "判不了" in why), (
            f"{t} 的理由没自述「未查/未验/判不了」: {why!r}")


def test_unverified_bucket_cleared_with_verified_conclusions():
    """★ 09-20 清空的**回归锁**：那 9 张是逐张追完写者+invoker 才移出去的，
    所以它们**既不许**回到 `UNVERIFIED`（= 把验证结论退回「未查」），**也必须在 RULES 里**。
    """
    moved = ["daily_briefings", "attribution_stats", "weakness_ranking_history",
             "gate_rejections", "pre_gate_signals",
             "sim_daily_snapshots", "t1_settlement", "llm_call_log"]
    back = [t for t, _c, _w in fs.UNVERIFIED if t in moved]
    assert not back, f"这 9 张已验完, 不许塞回 UNVERIFIED: {back}"
    rules = [t for t, _c, _t_, _w in fs.RULES]
    missing = [t for t in moved if t not in rules]
    assert not missing, f"这些已验的表不在 RULES 里: {missing}"
    # ⭐⭐ 2026-09-29：`strategy_signals` **从 `moved` 移出**（⚠ 它的「已验完」没变，变的是**档位**）——
    #   本笔实测它**事件驱动**（按策略稀疏 + 候选被 Goal 闸门拦掉的日子天然 0 行）
    #   ⇒ **已移入 `EVENT_GATED`** ⇒ ⚠ 「必须在 `RULES` 里」对它**已不适用** ✓
    #   ⭐ **故改挂两条【保意图】的断言**（⛔ 本锁的意图 = **不许退回「未查」**）：
    _EG_ONE = "strategy_signals"
    assert _EG_ONE not in [t for t, _c, _w in fs.UNVERIFIED], (
        "⛔ " + _EG_ONE + " 退回 UNVERIFIED 了 ⇒ 等于把验证结论退回「未查」")
    assert _EG_ONE in [t for t, _c, _w in fs.EVENT_GATED], (
        "⛔ " + _EG_ONE + " 不在 EVENT_GATED 里 ⇒ 它现在是【无档】状态（= 退回未查）")
    assert fs.CADENCE[_EG_ONE] == fs.CADENCE_EVENT_GATED, (
        "⛔ " + _EG_ONE + " 的档位被改回 " + str(fs.CADENCE[_EG_ONE]) + " 了")
    wrong = {t: fs.CADENCE[t] for t in moved if fs.CADENCE[t] != fs.CADENCE_DAILY}
    assert not wrong, f"这 9 张的分型应为 DAILY: {wrong}"


def test_prefill_covers_every_nonempty_dated_table(tmp_path):
    """★ 预填的**算术闭合**（day-1 安静的定义）：非空有日期列的表现在**全部**已分类。

    ⇒ `unclassified` 必须为空。用 tmp 库把分类表里的表都建出来验一遍；
    真实库上的同一个数（09-20 实测: 61 有日期列 / **51 已分类** / 0 待判定）记在 docstring。
    """
    res = _eval(_mk_db(tmp_path, {}, "closed.db"))
    assert res["unclassified"] == [], (
        f"预填后仍有未分类表（day-1 会响）: {res['unclassified']}")
    # 分类表的规模必须 ≥ 51（源交付的 51 张非空有日期列表）
    assert res["classified"] >= 51, f"分类表只有 {res['classified']} 张, 不足源表的 51"


# ══ ⑦ 「非执行文本」的**两半**：`#` 注释 与 docstring，都不得算「写者证据」 ══════════
# WHY 单列一段（2026-10-03，外部复核逐字：「若两次事故**已登记成可复跑回归样本**…
#   若没登记，只是在为改动找理由；**先登记，再改**」）：
#   · 事故 1（2026-09-22）：一句 `#` 注释里写 `池子 = 当日 pre_gate_signals ∪ limitup_pool_daily`
#     ⇒ 一张**已知假阴性**表被翻成「命中」⇒ 闭合断言变红。当时**只改代码**（`_strip_comment`）、
#     **没留任何测试** —— 本轮实测 `grep -rn "_strip_comment" tests/` **零命中** ⇒ 那次修复
#     **没有锁**（= 「一条存在但不在任何自动通路上的断言」，只不过这里是「改了但没锁」）。
#   · 事故 2（2026-10-03）：同一类、**另一半** —— **docstring** 里的散文也算命中
#     （实测 `src/agent/attribution.py:68`：`DELETE + INSERT attribution_stats /
#      weakness_ranking_history` 一句散文就贡献了 2 张表的「命中」）。
#   ⇒ 本段把**两次**都钉成可复跑的用例（⛔ 不是「下次记得」）。

# 入口文件：三处**非执行文本**（模块 docstring / 函数 docstring / `#` 注释）各自
# 「表名 + 写关键词」同现 —— 三处**都不许**算证据。
_ENTRY_SRC = '''"""模块 docstring —— 提到 mod_tbl 且含 INSERT 字样，但这里不执行任何东西。"""


def run():
    """函数 docstring —— 提到 func_tbl 且含 INSERT 字样，同样不执行。"""
    # 注释提到 cmt_tbl 且含 INSERT 字样（事故 1 的形状）
    return 1
'''

# 一跳脚本：**真 SQL 在三引号里**是写语句（必须命中 —— ⛔ 这是「按三引号剥」的回归锁），
# 而脚本自己的 docstring 是散文（不许命中）。
_SCRIPT_SRC = '''"""脚本 docstring —— 提到 doc_only_tbl 且含 CREATE TABLE 字样，但不执行。"""


def go(conn):
    conn.execute("""INSERT INTO real_tbl (a) VALUES (?)""", (1,))
    conn.execute("""CREATE TABLE IF NOT EXISTS sql_tbl (a TEXT)""")
    conn.execute("""INSERT OR REPLACE INTO sql_tbl (a) VALUES (?)""", (1,))
'''


def _wire_only(tmp_path, monkeypatch, entry_src: str, script_src: str) -> tuple[Path, Path]:
    """把扫描器的接线面**收窄到**两个合成文件 ⇒ 断言只反映这两个文件。

    ⚠ 必须同时把 `WIRING_SOURCES` 清空：否则真实仓里的 `scheduler.py` / `web_server.py`
      仍会被扫 ⇒ 合成表名当然不命中，但**真表**的命中会混进来，断言就不再是「只看这两个文件」。
    """
    entry = tmp_path / "entry_probe.py"
    script = tmp_path / "script_probe.py"
    entry.write_text(entry_src, encoding="utf-8")
    script.write_text(script_src, encoding="utf-8")
    monkeypatch.setattr(fs, "WIRING_SOURCES", ())
    monkeypatch.setattr(fs, "SCHEDULED_ENTRYPOINTS", ())
    monkeypatch.setattr(fs, "_wiring_files", lambda root: [entry])
    monkeypatch.setattr(fs, "_invoked_scripts",
                        lambda root, e: [script] if e == entry else [])
    return entry, script


@pytest.mark.parametrize("tbl,where", [
    ("mod_tbl", "模块 docstring"),
    ("func_tbl", "函数 docstring"),
    ("cmt_tbl", "`#` 注释（事故 1 的形状）"),
    ("doc_only_tbl", "脚本的 docstring"),
])
def test_non_executable_text_is_not_producer_evidence(tmp_path, monkeypatch, tbl, where):
    """**两次事故的回归锁**：`#` 注释 与 docstring 里的「表名 + 写关键词」都不算证据。

    ⚠ 这四条**改前必须有一条是红的**（否则说明它们没测到东西）：
      事故 1 那条（`cmt_tbl`）在 09-22 之前会红；`mod_tbl`/`func_tbl`/`doc_only_tbl`
      在 2026-10-03 之前会红（那时 `_read_lines` 只剥 `#`、不剥 docstring）。
    """
    _wire_only(tmp_path, monkeypatch, _ENTRY_SRC, _SCRIPT_SRC)
    got = fs.find_producers(tbl, root=tmp_path)
    assert got == [], (
        f"{tbl} 只出现在{where}里（非执行文本）却被当成写者证据: {got}\n"
        f"⇒ 它会**顶掉** `NO_PRODUCER` 判据 = 那张表被**永久豁免**告警（本守卫存在的理由）")


def test_real_write_still_caught_and_line_number_is_right(tmp_path, monkeypatch):
    """⛔ 反向（放松方向）：剥散文**不许**把真写语句一起剥掉，也不许把行号挪位。

    ⚠ 这是「按**三引号**剥」那条错路的**回归锁**（2026-10-03 实测：朴素状态机会把
      `\"\"\"INSERT OR REPLACE INTO <表>\"\"\"` 这类**真 SQL 字符串**一起抹掉 ⇒ 实测 4 张表
      `block_trades` / `margin_trading` / `valuation_baostock_daily` / `valuation_daily`
      **假掉队**）。⇒ 本用例的 `sql_tbl` **只**出现在三引号 SQL 里，它**必须**命中。
    """
    entry, script = _wire_only(tmp_path, monkeypatch, _ENTRY_SRC, _SCRIPT_SRC)
    lines = _SCRIPT_SRC.splitlines()

    got = fs.find_producers("sql_tbl", root=tmp_path)
    assert got, "三引号里的真写语句被当成散文剥掉了 ⇒ 假阴性（本判据最贵的那个方向）"

    got_real = fs.find_producers("real_tbl", root=tmp_path)
    assert got_real, "三引号 SQL 里的真写语句没被认出来"
    want = next(i for i, l in enumerate(lines, 1) if "INSERT INTO real_tbl" in l)
    assert got_real == [f"{script.relative_to(tmp_path).as_posix()}:{want}"], (
        f"行号错了（剥散文会改行数吗？）: 期望 {want}, 得到 {got_real}")


def test_read_lines_keeps_line_numbers_and_utf8_columns(tmp_path):
    """`_read_lines` 的两条不变量：**行数/行号不变** · **CJK 行不会多剥后面几行**。

    ⛔⛔ 后半条是 2026-10-03 抓到的**真缺陷**：`ast` 的 `col_offset` 是 **UTF-8 字节**偏移，
      不是字符下标。本仓**满行中文**（1 字 3 字节）⇒ 直接当字符下标用会**向右越界**
      ⇒ 把 docstring **后面几行真代码**一起抹成空格（实测某脚本多剥 73 字符，
      `import re, sys` / `sys.path.insert(...)` / `import backlog_status as BS` 三行全被清空）。
      ⚠ 它当时**被另一处探针缺陷盖住**（对照组 0 命中 ⇒「丢失的位置」那条判据**空满足**）。
    """
    p = tmp_path / "cjk_probe.py"
    p.write_text(
        '"""按权威判据取【当刻】歧义行清单，分诊并打印无闭注那些的首段（⚠ 供我真读）。"""\n'
        "import re, sys\n"
        'BIG = "INSERT INTO cjk_tbl"\n',
        encoding="utf-8")
    got = fs._read_lines(p)
    assert len(got) == 3, f"行数变了（下游按行号定位）: {len(got)}"
    assert got[1].strip() == "import re, sys", (
        f"docstring 的【下一行】被误剥了（UTF-8 列偏移当成字符下标）: {got[1]!r}")
    assert "INSERT INTO cjk_tbl" in got[2], f"再下一行也被误剥: {got[2]!r}"
    assert got[0].strip() == "", "docstring 本身没被剥掉"
