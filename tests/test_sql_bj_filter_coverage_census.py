# -*- coding: utf-8 -*-
"""A123 收口闸：`code NOT LIKE '4%'/'8%'` 型过滤的**覆盖普查**。

⭐ 这个文件存在的理由（2026-09-27）：我做了一次「北交所判据有两个版本」的普查，
   先用**窗口里的表名**当代理量报出「12 处暴露」—— ⚠ **而逐条人读后是 0 处需要修**。
   三层假阳性：
     ① **没排除注释**：`trading_daemon.py:898` 那处命中的**是注释**；
     ② **没检查别的 `NOT LIKE` 是否已覆盖 `92`**：`NOT LIKE '9%'` 顺带排除了 `92`（10 处）；
     ③ **`JOIN stocks` 让 `stocks` 进了窗口，而真正被过滤的列来自 `stock_daily`**。
   ⇒ ⭐ 三层是同一个病：**拿「窗口里的表名」当「这个码会不会进来」的代理量**。
   ⚠ 教训：**判据报出「N 处不符合」时，⛔ 不许先报 N —— 先人读其中一条。**

⭐⭐ 而人读翻出了**真隐患**（这比原来那 12 处值钱）：
   10 处站点的安全**不是被 SQL 保护的，是被【数据】保护的** ——
   它们的 SQL 里**根本没有**北交所防护（注释却逐字写着「非北交所」），
   安全 100% 依赖「`stock_daily` 表里没有 `920` 码」这一个**数据事实**。
   ⇒ ⚠ 一旦北交所数据进了 `stock_daily`，这 10 处会**同时失守、且没有任何测试会红**。
   ⇒ ⭐ 本文件的 `test_data_layer_assumption_still_holds` 就是**把那个默认值变成会红的断言**。

⚠ 本文件 **不读网络的行情接口**；只读本地 DB 且**只读**（`mode=ro`）。
"""
from __future__ import annotations

import pathlib
import re
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
# ⭐ 复用同一份实现，⛔ 不复制 —— 复制出来的两份必然会各自漂移。
from test_exchange_prefix_census import _code_only  # noqa: E402

PAT_48 = re.compile(r"NOT\s+LIKE\s+['\"](?:4|8)%['\"]", re.I)
PAT_9 = re.compile(r"NOT\s+LIKE\s+['\"]9%['\"]", re.I)
PAT_92 = re.compile(r"NOT\s+LIKE\s+['\"]92%['\"]", re.I)

# ⭐⭐ 2026-09-29（账本 `A123`；外部复核判「**回写已有登记 = 量具修复**，⛔ 新增机器回归锁才需解冻」）——
#   ⭐ **manual_verified = pass · machine_gate = not_covered** ✓
#   ⚠ 那句话的**准确含义**（⛔ 别读大）：下面这 12 条 `kind=src_stock_daily` / `src_minute_bars` 的
#   「**源表**」声称，**本笔已【人工逐条读过 SQL】并与实测一致**（11 条真来源 = `stock_daily`，
#   其中 2 条是 `stock_daily sd JOIN stocks s` 且过滤 `sd.code`；1 条 = `minute_bars`）✓
#   ⛔ **而【没有任何一道闸】去验这句声称** —— 本文件四道闸里只有 `has_9` / `has_92` 两种 kind 被验
#   （见 `test_has_9_and_has_92_claims_are_true`）⇒ ⭐ **若某个站点的 SQL 哪天漂到另一张表，
#   四道闸会【全绿而它已失守】** ✓
#   ⚠ **实测风险面（只读）**：被声称的 `stock_daily.code` 的 `92` 前缀 = **0**，
#   而**同批数据的另一张表 `stock_daily_qfq.code` 里该前缀 = 336,187 行** ✓
#   ⛔ **本笔【不加】那条回归锁** —— 那是**新增自动验证 = 机制新增** ⇒ 按 `MECH_FROZEN` +
#   「人类点名 ≠ 解冻」⇒ **归用户** ✓
# ⭐⭐ 2026-10-01（账本 `A124`；用户明确授权）—— 上面那 10 条 `src_stock_daily` **已就地加固**：
#   它们的 SQL 里现在**真的**有 `NOT LIKE '92%'` ⇒ kind 由 `src_stock_daily` 改判 `has_92`
#   （逐条由 `test_has_9_and_has_92_claims_are_true` 重读 SQL 窗口复核，⛔ 不再是口头声称）✓
#   ⚠ 于是「靠数据保护」的声称只剩 1 条（`check_pool.py` 的 `src_minute_bars`，实测 920 前缀 = 0），
#   `MIN_SRC_CHECKED` 随之 8 ⇒ 1（⚠ 覆盖面确实缩小了，⛔ 不是放宽判据）。
# ⚠ 锚点用【SQL 里的特征子串】而不是行号 —— 行号会漂，漂了就会静默赦免错对象。
# 每条 = (相对路径, 锚点, 判据kind, 说明)
#   kind ∈ {has_9, has_92, src_stock_daily, src_minute_bars, docstring_quote, one_shot}
SITES = [
    ("backfill_all.py", "code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'",
     "has_9", "⛔ 一次性回补(Aug 3-11)；有 9% 顺带覆盖 92"),
    ("backfill_all_stocks.py", "AND code NOT LIKE '8%' AND code NOT LIKE '4%'",
     "has_9", "⛔ 一次性回补；同行另有 NOT LIKE '9%' 顺带覆盖"),
    ("backfill_aug10.py", "AND code NOT LIKE '8%' ORDER BY code",
     "one_shot", "🔴 **唯一真暴露**（无 9%/4%/92%）⛔ 但零收益：目标是 20260810 这一天，早跑完了"),
    ("backfill_batch.py", "AND code NOT LIKE '8%' AND code NOT LIKE '4%'",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；⛔ 且是一次性脚本(2026-08-14/17)"),
    ("backfill_money_flow.py", "code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'",
     "has_9", "有 9% 顺带覆盖 92"),
    ("backfill_money_flow_serial.py", "code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'",
     "has_9", "有 9% 顺带覆盖 92"),
    ("backfill_money_flow_sina.py", "code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'",
     "has_9", "有 9% 顺带覆盖 92（⚠ 该脚本的 sina_prefix 另有 92 缺口，见 A123 正文）"),
    ("check_pool.py", "AND code NOT LIKE '1%' AND code NOT LIKE '5%' AND code NOT LIKE '8%'",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；⛔ 且只用于打印"),
    ("check_pool.py", "AND code NOT LIKE '8%' AND code NOT LIKE '4%'",
     "src_minute_bars", "⚠ 源是 **minute_bars**（实测 920 前缀 = 0）；⛔ 且只用于打印"),
    ("collect_money_flow.py", "北交所不在交易宇宙内(核心池 SQL 一直 NOT LIKE '8%'/'4%')",
     "docstring_quote", "⛔ **这是 docstring 里的引文，不是代码**（复用 `_code_only` 只剥 COMMENT，"
                        "⛔ 不剥 STRING —— 剥 STRING 会把判据本身也剥掉）"),
    ("fix_active_pool_classification.py", "AND code NOT LIKE '8%' ORDER BY amount DESC LIMIT 50",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；⛔ 且是一次性脚本"),
    ("verify_sector.py", "AND code NOT LIKE '8%' ORDER BY amount DESC LIMIT 50",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；⛔ 且是一次性脚本"),
    ("scripts/compare_scan_change.py", "AND code NOT LIKE '1%' AND code NOT LIKE '5%' AND code NOT LIKE '8%'",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；⛔ 且是分析脚本"),
    ("scripts/eval_factor_ic.py", "AND code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'",
     "has_9", "有 9% 顺带覆盖 92"),
    ("src/agent/hunter_strategy.py", "AND sd.code NOT LIKE '8%' AND sd.code NOT LIKE '4%'",
     "has_92", "✅ 已加固：SQL 里加了 sd.code NOT LIKE '92%'（A124，2026-10-01）"),
    ("src/agent/t3_band.py", "AND code NOT LIKE '688%' AND code NOT LIKE '4%' AND code NOT LIKE '8%'",
     "has_9", "同行有 NOT LIKE '9%'；⚠ 且源也是 stock_daily（双重）"),
    ("src/agent/trading_daemon.py", "AND code NOT LIKE '4%' AND code NOT LIKE '8%' AND code NOT LIKE '92%'",
     "has_92", "✅ 全仓唯一显式写 92% 的一处"),
    ("src/agent/trading_daemon.py", "AND code NOT LIKE '8%' ORDER BY amount DESC LIMIT 50",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；原注写「非北交所」"),
    ("src/agent/trading_daemon.py", "AND code NOT LIKE '8%' AND code NOT LIKE '4%'",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；原注写「同上」"),
    ("src/data/pipeline.py", "code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'",
     "has_9", "有 9% 顺带覆盖 92"),
    ("src/data/universe.py", "AND s.code NOT LIKE '8%' AND s.code NOT LIKE '4%'",
     "has_9", "相邻行有 NOT LIKE '9%' 顺带覆盖 92"),
    ("src/ml/minute_collector.py", "AND code NOT LIKE '4%' AND code NOT LIKE '8%'",
     "has_9", "相邻行有 NOT LIKE '9%' 顺带覆盖 92"),
    ("src/replay/universe.py", "AND code NOT LIKE '1%' AND code NOT LIKE '5%' AND code NOT LIKE '8%'",
     "has_92", "✅ 已加固：SQL 里加了 NOT LIKE '92%'（A124，2026-10-01）；docstring 原写「非北交所」"),
    ("src/replay/universe.py", "AND sd.code NOT LIKE '8%' AND sd.code NOT LIKE '4%'",
     "has_92", "✅ 已加固：SQL 里加了 sd.code NOT LIKE '92%'（A124，2026-10-01）；与 hunter_strategy 同形"),
]

# ⚠ 下界：站点数不得低于此值（⛔ 否则闸塌到 0 也全绿，而它自己不知道）
MIN_SITES = 20


def _scan_sites() -> list[tuple[str, int, str, str]]:
    """返回 [(相对路径, 行号, 该行, 该行所在 ±3 行窗口的各种覆盖情况)]。"""
    files = sorted(
        [p for p in ROOT.glob("*.py")]
        + [p for p in (ROOT / "src").rglob("*.py")]
        + [p for p in (ROOT / "scripts").rglob("*.py")]
    )
    out = []
    for p in files:
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        code = _code_only(raw)
        if not PAT_48.search(code):
            continue
        rel = p.relative_to(ROOT).as_posix()
        lines = code.splitlines()
        for i, ln in enumerate(lines):
            if not PAT_48.search(ln):
                continue
            win = "\n".join(lines[max(0, i - 3):i + 4])
            out.append((rel, i + 1, ln, win))
    return out


def _norm(s: str) -> str:
    """锚点匹配用：把连续空白压成单个空格（⚠ 源码缩进会变，语义不会）。"""
    return re.sub(r"\s+", " ", s).strip()


def test_census_is_not_vacuous():
    """⭐ 下界断言：站点太少 ⇒ 扫描器坏了（⛔ 「没跑」不等于「通过」）。"""
    sites = _scan_sites()
    assert len(sites) >= MIN_SITES, (
        "⛔ 只扫到 %d 处（下界 %d）—— 扫描器很可能坏了（路径/正则/剥注释），"
        "⛔ 这个通过是无意义的" % (len(sites), MIN_SITES))
    # ⭐ 反向方向：剥注释必须真的剥掉一点东西，否则说明剥注释没生效
    n_raw = sum(1 for p in list(ROOT.glob("*.py"))
                + list((ROOT / "src").rglob("*.py"))
                + list((ROOT / "scripts").rglob("*.py"))
                for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()
                if PAT_48.search(ln))
    assert n_raw >= len(sites), "⛔ 剥注释后反而变多了 ⇒ 剥注释逻辑反常"


def test_every_site_has_a_recorded_verdict():
    """⭐ 新出现的站点必须被【人读】并登记 —— ⛔ 不许静默通过。"""
    sites = _scan_sites()
    anchors = {_norm(a) for _, a, _, _ in SITES}
    unrecorded = []
    for rel, n, ln, _win in sites:
        if not any(_norm(a) in _norm(ln) for a in anchors):
            unrecorded.append("%s:%d  %s" % (rel, n, ln.strip()[:100]))
    # ⚠⚠ 消息里【绝不能】用 `%` 格式化 —— 本文件的第一版就是 `... %s ...  '%'`，
    #   ⭐ 而消息正文里含 `'4%'/'8%'` ⇒ `%'` 不是合法格式符
    #   ⇒ **条件成立时抛 `ValueError` 而不是 `AssertionError`** ——
    #   ⚠ 「闸红了，但你看不到它想说什么」（⭐ 喂靶当场抓到的）。
    #   ⇒ ⭐ 一律用 f-string / 拼接，⛔ 不用 `%`。
    assert not unrecorded, (
        "⛔ 出现【未登记】的 `NOT LIKE '4%'/'8%'` 站点 " + str(len(unrecorded)) + " 处：\n  "
        + "\n  ".join(unrecorded)
        + "\n⇒ ⭐ **先人读它**（⛔ 别用窗口/正则自动判 —— 本文件的 docstring 记着三层假阳性），"
        "再决定是加 `92%`/`9%` 覆盖、还是登记进 SITES 并写明理由。")


def test_registry_is_not_stale():
    """⭐ 反向：SITES 里若某条锚点已找不到 ⇒ 也要红（⛔ 不让赦免累积）。"""
    joined = "\n".join(_norm(ln) for _, _n, ln, _w in _scan_sites())
    gone = ["%s  ← %s" % (rel, anchor[:70]) for rel, anchor, _k, _d in SITES
            if _norm(anchor) not in joined]
    assert not gone, (
        "⛔ SITES 里有 %d 条锚点已经找不到对应站点 ⇒ 赦免已过期，请删除或更新：\n  %s"
        % (len(gone), "\n  ".join(gone)))


def test_has_9_and_has_92_claims_are_true():
    """⭐ 声称「有 9% / 92% 顺带覆盖」的那些，必须**真的**在窗口里有 —— ⛔ 不许口头覆盖。"""
    sites = _scan_sites()
    bad = []
    for rel, anchor, kind, _d in SITES:
        if kind not in ("has_9", "has_92"):
            continue
        hit = [w for r, _n, ln, w in sites if r == rel and _norm(anchor) in _norm(ln)]
        if not hit:
            continue  # 交给 test_registry_is_not_stale 报
        pat = PAT_92 if kind == "has_92" else PAT_9
        if not pat.search(hit[0]):
            bad.append("%s 声称 %s 但窗口里没有" % (rel, kind))
    assert not bad, "⛔ 覆盖声称不实：\n  " + "\n  ".join(bad)


# ⭐⭐⭐ 本文件真正的价值：把「借来的安全」变成**会红的断言**。
DB_MAIN = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
DB_MIN = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")


def _count_920(db: pathlib.Path, table: str, col: str) -> int | None:
    if not db.exists():
        return None
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
        try:
            return con.execute(
                "SELECT COUNT(*) FROM %s WHERE %s LIKE '92%%'" % (table, col)).fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error:
        return None


@pytest.mark.parametrize("table,col,expected_zero", [
    ("stock_daily", "code", True),
    ("minute_bars", "code", True),
])
def test_data_layer_assumption_still_holds(table, col, expected_zero):
    """⭐⭐⭐ 那 11 处「源表保护」的站点，安全性 100% 来自「这张表里没有 920 码」。

    ⇒ ⭐ 这条断言就是**那个默认值本身**。它一旦变红，说明 SQL 层无防护的那批
      **已经同时失守**，而它们在代码上看不出任何问题（注释还写着「非北交所」）。
    """
    db = DB_MAIN if table == "stock_daily" else DB_MIN
    n = _count_920(db, table, col)
    if n is None:
        pytest.skip("⛔ %s 不可读（未挂载/表不存在）—— ⚠ 这一条【没跑】，⛔ 不等于通过" % table)
    if expected_zero:
        assert n == 0, (
            "⛔⛔ `" + table + "." + col + "` 里出现了 **" + str(n) + "** 个 `92` 段代码 ⇒ "
            "⭐ 那批「靠数据保护」的站点（见本文件 SITES 里 kind=src_* 的条目）"
            "**已同时失守**：它们的 SQL 里没有任何北交所防护。"
            "⇒ 去给它们加 `NOT LIKE '92%'`（⚠ 或改成本文件声称的覆盖方式）。")
    else:
        assert n > 0


def test_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ **自证**：拿**已知会失败**的样本逐个喂这四道闸 ⇒ 它们必须真的红。

    ⚠ 为什么必须写：本文件第一次跑是 `6 passed` —— 而「**全绿**」既可能是
      「真的没问题」，也可能是「**闸从来没被接上**」。⭐ 唯一的区分办法是喂靶。
      ⚠ 而喂靶当场就抓到了那条 `%` 格式化 bug（条件成立时抛 `ValueError` 而非
      `AssertionError`）—— ⛔ **不喂靶就永远不会发现**。
    """
    me = sys.modules[__name__]

    # ① 一个【未登记】的新站点 ⇒ 必须红（⚠ 用 tmp_path 当 ROOT，⛔ 不污染仓库）
    (tmp_path / "_zz_feed.py").write_text(
        '# -*- coding: utf-8 -*-\n'
        'X = "SELECT code FROM stocks WHERE code NOT LIKE \'8%\' AND code NOT LIKE \'4%\'"\n',
        encoding="utf-8")
    monkeypatch.setattr(me, "ROOT", tmp_path)
    monkeypatch.setattr(me, "MIN_SITES", 0)   # ⚠ 否则先撞下界断言，测不到这一条
    with pytest.raises(AssertionError):
        test_every_site_has_a_recorded_verdict()
    monkeypatch.undo()

    # ② SITES 里塞一条【找不到对应站点】的假锚点 ⇒ 必须红
    monkeypatch.setattr(me, "SITES", list(SITES) + [
        ("backfill_all.py", "NOT LIKE '99%' 这个锚点根本不存在", "has_9", "喂靶")])
    with pytest.raises(AssertionError):
        test_registry_is_not_stale()
    monkeypatch.undo()

    # ③ 把每一条 has_9 谎报成 has_92（真实站点里没有 92%）⇒ 必须红
    monkeypatch.setattr(me, "SITES", [
        (rel, a, ("has_92" if k == "has_9" else k), d) for rel, a, k, d in SITES])
    with pytest.raises(AssertionError):
        test_has_9_and_has_92_claims_are_true()
    monkeypatch.undo()

    # ④ 把 stock_daily 换成一个【含 92 码】的临时库 ⇒ 必须红（⛔ 绝不碰真库）
    fake = tmp_path / "market_data.db"
    con = sqlite3.connect(str(fake))
    try:
        con.execute("CREATE TABLE stock_daily (code TEXT, date TEXT, close REAL)")
        con.executemany("INSERT INTO stock_daily VALUES (?,?,?)",
                        [("600519", "2026-09-24", 1.0), ("920001", "2026-09-24", 1.0)])
        con.commit()
    finally:
        con.close()
    monkeypatch.setattr(me, "DB_MAIN", fake)
    with pytest.raises(AssertionError):
        test_data_layer_assumption_still_holds("stock_daily", "code", True)
    monkeypatch.undo()


# ═══════════════════════════════════════════════════════════════════════════════
# 2026-09-29 (backlog A123; user authorized the mechanism change the same night).
# WHY this test exists -- it closes the LAST unchecked claim in SITES:
#   The four guards above verify only `has_9` / `has_92`. The 12 entries whose kind is
#   `src_stock_daily` / `src_minute_bars` claim "this site is protected by the DATA,
#   not by SQL" -- and NO guard verified that claim. Measured risk: the declared table
#   (`stock_daily.code`) has 0 rows with a `92` prefix, while the OTHER table holding
#   the same universe (`stock_daily_qfq.code`) has 336,187. So if a site's SQL ever
#   drifts to that other table, all four guards stay GREEN while the site is exposed.
#   REF: docs/audit-staleness-20260925/deepseek-7items-20260929.md (Q2 item 2).
# WHAT it pins: the table a site declares must actually appear in that site's SQL.
#   NOT "the nearest FROM" -- calibrated 2026-09-29: nearest is 1..4 lines for all 11,
#   but `hunter_strategy.py`'s nearest is `stocks` (4 lines) while its real filter is
#   on `sd.code` from `stock_daily sd JOIN stocks s`. So: assert PRESENCE, not nearest.
# ⚠ ASCII-only below is NOT required here (tests/ has CJK everywhere), but the window
#   size is a CALIBRATED constant -- do not shrink it without re-running the measurement.
# ═══════════════════════════════════════════════════════════════════════════════
SRC_TABLES = {"src_stock_daily": "stock_daily", "src_minute_bars": "minute_bars"}
SRC_WINDOW = 6          # calibrated: max measured distance 4 (2026-09-29); 6 leaves slack
# ⚠ KNOWN LIMIT (measured by the feed-test below, 2026-09-29): the window is FILE-LEVEL
#   coarse -- if one file holds two queries on different tables within SRC_WINDOW lines
#   of each other, the check cannot tell them apart (check_pool.py is exactly that case).
#   The feed-test therefore uses an anchor whose window genuinely lacks the table; a
#   wrong-declaration feed on check_pool.py would NOT raise. Shrinking SRC_WINDOW to 4
#   would tighten it to the measured max, but leaves ZERO slack -- do not do it blindly.
MIN_SRC_CHECKED = 1     # floor: ⭐ A124(2026-10-01) 把那 10 条 src_stock_daily 加固成 has_92 ⇒
                        #   本守卫只剩 1 条 src_minute_bars(check_pool.py) 可查。⛔ 降到 1 不是放宽
                        #   判据：它仍抓「匹配器塌到 0」；⚠ 但覆盖面确实随 A124 缩小了（如实记）。


def test_declared_source_table_actually_appears_in_that_site_sql():
    """⭐ Each `src_*` claim must be backed by the table actually appearing in its SQL."""
    checked, bad = 0, []
    for rel, anchor, kind, note in SITES:
        want = SRC_TABLES.get(kind)
        if want is None:
            continue
        p = ROOT / rel
        if not p.exists():
            bad.append(rel + " : file missing (cannot judge != pass)")
            continue
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        a = _norm(anchor)
        idx = next((i for i, l in enumerate(lines) if a in _norm(l)), None)
        if idx is None:
            continue                       # test_registry_is_not_stale reports this
        lo, hi = max(0, idx - SRC_WINDOW), min(len(lines), idx + SRC_WINDOW + 1)
        win = _norm(" ".join(lines[lo:hi]))
        if not re.search(r"\b" + want + r"\b", win):
            bad.append("%s claims %s but that table is NOT within %d lines of the anchor"
                       % (rel, kind, SRC_WINDOW))
        checked += 1
    # ⚠ FLOOR: a "counting" guard must assert its floor, or it goes mute and reports pass
    assert checked >= MIN_SRC_CHECKED, (
        "check only resolved %d sites (floor %d) -- the matcher is broken, "
        "so this pass is meaningless" % (checked, MIN_SRC_CHECKED))
    assert not bad, "src_* claims not backed by the SQL:\n  " + "\n  ".join(bad)


def test_src_guard_fails_on_known_bad(monkeypatch):
    """⭐ Self-proof: feed it a WRONG declaration -- it must go red, not stay green."""
    me = sys.modules[__name__]
    # ⚠ 喂靶样本要是【真的没有那张表】的 —— ⭐ 我第一版挑了 `check_pool.py` 的一个锚点，
    #   ⚠ 而它 ±6 行窗口里**恰好也有 `minute_bars`**（同文件两个查询挨着）⇒ `DID NOT RAISE` ✓
    #   ⭐ 那【不是】守卫的错，是喂靶样本挑错了（⚠ 而这正是「喂靶要挑已知坏样本」的意义）✓
    monkeypatch.setattr(me, "SITES", list(SITES) + [
        ("backfill_batch.py", "AND code NOT LIKE '8%' AND code NOT LIKE '4%'",
         "src_minute_bars", "feed: that SQL reads stock_daily, not minute_bars")])
    with pytest.raises(AssertionError) as ei:
        test_declared_source_table_actually_appears_in_that_site_sql()
    assert "not backed by the SQL" in str(ei.value)
    monkeypatch.undo()

    # feed 2: the floor itself must fire (matcher collapsed => no vacuous pass)
    monkeypatch.setattr(me, "SITES", [s for s in SITES if not s[2].startswith("src_")])
    with pytest.raises(AssertionError) as ei2:
        test_declared_source_table_actually_appears_in_that_site_sql()
    assert "floor" in str(ei2.value)
