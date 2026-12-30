# -*- coding: utf-8 -*-
"""写事务不得跨网络 I/O 存活 —— 「长跑写者饿死其它写者」这一族的守卫。

## 缺陷（2026-09-21，实测定位，非推断）
`cmd_pull` 的拉取循环里 `conn.commit()` 只在 `i % 10 == 0` 才调，而 `executemany`
在组合内的 chunk 循环里 ⇒ **写事务横跨最多 10 个组合的 `query_symbol_ranking`
网络等待**。日志实测每组合 ~20-30s（提交间隔 2.5-6min）⇒ 单次持锁 **~3-5 分钟**。
而本进程 `PRAGMA busy_timeout=120000` 使它成为「有耐心的写者」⇒ 其余短超时写者被饿死。

**实测后果**：2026-09-21 23:48 概念板块采集 `[1/20] 基因测序: 失败
OperationalError database is locked`；60s 内 30/30 次写锁采样全被占。

## 这个测试怎么证明它有效（`work-style-guard-must-fail-on-known-bad`）
用**非空**合成表触发真实 `executemany`，并在**每次 `query_symbol_ranking` 被调用
那一刻**从第二条连接以 `timeout=0` 试 `BEGIN IMMEDIATE`。

## ⭐ 坏样本是【内嵌的固定副本】—— ⛔ 不是 `git show HEAD:`
`test_the_harness_detects_the_known_bad_pre_fix_version` 把 `_PREFIX_CMD_PULL_SRC`
（**2026-09-21 修复前 `cmd_pull` 的逐字副本**，取自 `1c41c8b`）`exec` 进被测模块，
再跑**同一套**探针 ⇒ ⭐ **断言它必须变红**（`locked > 0`）。⛔ 不靠任何人手动跑配方。

⚠⚠ **为什么⛔ 不许把坏样本换成 `git show HEAD:scripts/tqsdk_ranking_pull.py`**
（本仓 `HANDOFF §1 第13条` / 记忆 `work-style-guard-must-fail-on-known-bad`）：
修复一提交，`HEAD:` 就变成**已修复的版本** ⇒ 那个「喂坏样本」的配方会**静默地**
喂进去一份好代码 ⇒ 只会 PASS ⇒ ⭐ **自证变成假的，而它看起来仍在工作**。
（2026-09-26 审计分片 `audit-process` 命中 ①：本 docstring 当时写的正是那个配方。）
⭐ 正解是**固定副本**：它的内容**不随提交移动**。⛔ 任何基于 git rev（含 `HEAD~3`）
的取法都只是把腐烂推迟几个提交，**不是修**。

⚠ 断言是**双向**的：既要求 `locked == 0`，也要求 `n_rows > 0`。
若只有前者，那么「一行都没写进去」（= 从没开过写事务）会让探针恒为 F ⇒ **空满足假绿**。
2026-09-21 首版 harness 就踩了这个坑（合成表缺 NOT NULL 的 `broker` 字段）。

## 与 `test_tqsdk_pull_cursor.py` 的分工
那个测试用**空表**，覆盖断点语义、**不进入写入分支**（它自己的 docstring 已如实标注）；
本测试用**非空表**，专门覆盖「写入分支打开的事务何时释放」。二者互补不重叠。

## 局限（如实标）
只覆盖 `cmd_pull`。probe 循环（原 `% 25` 门控）同处已修，但未在此单独断言。
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
# ⚠ 允许用环境变量换成任意版本的被测文件（⚠ 只在**手查**时用；⛔ 别把 `git show HEAD:`
#   的产物喂进来 —— 那会喂进好代码、让自证静默变成假的，见模块 docstring）。
_MOD_PATH = Path(os.environ.get("TQSDK_PULL_MODULE")
                 or (_ROOT / "scripts" / "tqsdk_ranking_pull.py"))
_SYM = "CFFEX.IF2409"

# ── ⭐⭐ 内嵌的【已知坏样本】—— 2026-09-21 修复前 `cmd_pull` 的逐字副本 ─────────
# 来源: `git show 1c41c8b:scripts/tqsdk_ranking_pull.py`（`1c41c8b` = 修复提交
#       `fe47db3` 的**父**版本；该 rev 已冻结 ⇒ 这份副本的内容永不移动）。
# 复算（⛔ 只作复核，运行时不依赖 git）—— `1c41c8b` 里 `cmd_pull` 正好是 284..379 行:
#   git show 1c41c8b:scripts/tqsdk_ranking_pull.py | sed -n '284,379p'
#   ⇒ 2026-09-26 实测：与下面这 96 行**逐字相同**；sha256 同为
#       ae468b043fa98d8a5e07f3a7edbfaf63967f0f627bd28ffc0aa763671c8aacfe
#      （⚠ 若哪天这个 sha 对不上 ⇒ 有人动了副本 ⇒ 先去看那次改动的提交信息）。
#   ⚠ 用**行号范围**（⛔ 不用 `/^def cmd_pull(/,/^def cmd_status(/` 那种区间）——
#     那会连 `cmd_pull` 与 `cmd_status` 之间的**空行**一起带出来（实测差 1 字节）。
# ⚠ 与修复后版本的差别**只有 4 处**：无「写入后立刻 commit」、失败时无 `rollback()`、
#   progress 行后无 commit、`i % 10 == 0` 分支里**仍有**那个 commit。
#
# ⚠⚠ 这份源码会被 `exec` 进【当前】模块的名字空间 ⇒ 它引用到的 `_load_meta` / `_conn` /
#    `_expiry_date` / `SCAN_*` / `CHUNK_*` 等**全部取自当前版本**（⛔ 本副本不带它们）。
#    该缺陷（写事务跨网络 I/O）完全落在 `cmd_pull` 体内 ⇒ 这样嵌入是忠实的。
_PREFIX_CMD_PULL_SRC = '''def cmd_pull(api, conn, types=RANK_TYPES, limit=None, symbols=None):
    if symbols:
        _load_meta(api, symbols)
        rows = [(s, rt, None) for s in symbols for rt in types]
    else:
        # ⚠ 排序把 **VOLUME 排在最后**：VOLUME 是三个榜里信息量最低的（成交量≠持仓），
        #   若被外部原因提前中断，优先保住 LONG/SHORT 两条持仓榜。
        rows = conn.execute(
            "SELECT symbol, ranking_type, cursor_date FROM futures_ranking_pull_progress "
            "WHERE status IN ('active','partial') "
            "ORDER BY (ranking_type='VOLUME'), symbol, ranking_type").fetchall()
        rows = [r for r in rows if r[1] in types]
        _load_meta(api, [r[0] for r in rows])
    if limit:
        rows = rows[:limit]
    _log(f"[pull] 待拉 {len(rows)} 个(合约×榜) 组合  types={','.join(types)}")
    t0 = time.time()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    total_net = 0
    for i, (sym, rt, cursor) in enumerate(rows, 1):
        ed = _expiry_date(sym)
        ey, em = _expiry(sym)
        sy, sm = _shift_month(ey, em, SCAN_BACK_MONTHS)
        win_end = ed + timedelta(days=SCAN_TAIL_DAYS)
        cur = date(*[int(x) for x in cursor.split("-")]) if cursor else date(sy, sm, 1)
        if cur < date(sy, sm, 1):
            cur = date(sy, sm, 1)
        # ⚠ 2026-09-20 修（我把自己修过的 bug 又写了一遍）：早先用「送进 executemany 的行数」当
        #   写入量 ⇒ 分块**重叠**导致同一 (symbol,date,type,broker) 被反复计 ⇒ 幂等复跑也报 5,138。
        #   **净增（表内行数差）才是判断幂等/进度的正确指标**。
        _n0 = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
        chunks = written = errs = consec = 0
        last_ok = cur            # ★ 断点存「已成功覆盖到哪」，**不存已推进的 cur**
        holes: list[str] = []    # 失败过的窗口起点（可观测；重跑会从断点补回）
        while cur <= win_end:
            nxt = cur + timedelta(days=CHUNK_STEP_CAL)
            try:
                df = api.query_symbol_ranking(sym, rt, CHUNK_DAYS, cur)
                if len(df):
                    import pandas as pd
                    d = df.copy()
                    d["td"] = pd.to_datetime(
                        d["datetime"].astype(str).str[:8], format="%Y%m%d").dt.strftime("%Y-%m-%d")
                    rk = {"VOLUME": "volume_ranking", "LONG": "long_ranking",
                          "SHORT": "short_ranking"}[rt]
                    qy = {"VOLUME": "volume", "LONG": "long_oi", "SHORT": "short_oi"}[rt]
                    qc = {"VOLUME": "volume_change", "LONG": "long_change",
                          "SHORT": "short_change"}[rt]
                    ts = time.strftime("%Y-%m-%d %H:%M:%S")
                    batch = [(r.get("symbol"), r.get("exchange_id"), r.get("instrument_id"),
                              r["td"], rt, r.get("broker"), r.get(rk), r.get(qy),
                              r.get(qc), ts) for _, r in d.iterrows()]
                    conn.executemany(
                        "INSERT OR REPLACE INTO futures_member_ranking VALUES (?,?,?,?,?,?,?,?,?,?)",
                        batch)
                chunks += 1
                consec = 0
                last_ok = nxt        # ★ 只有成功才推进断点
            except Exception as e:
                errs += 1
                consec += 1
                holes.append(str(cur))
                _log(f"[pull] ⚠ {sym} {rt} @{cur} {type(e).__name__}: {str(e)[:70]}")
                time.sleep(min(2 ** consec, 60))
                if consec > 8:
                    _log(f"[pull] ⛔ {sym} {rt} 连续 {consec} 错 ⇒ 停本组合；断点留在 {last_ok}"
                         f"，下次重跑从断点补回（含这 {len(holes)} 个空洞）")
                    break
            cur = nxt
        status = "ok" if errs == 0 else "partial"
        net = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0] - _n0
        written = net        # ← 上报**净增**，不是送批行数
        total_net += net
        # ★ 断点 = **最早的失败窗口**（无空洞时 = 已成功覆盖到的位置）。
        # ⚠ 2026-09-20：日志与落库**必须同源**。原日志打的是 `last_ok`，而落库是 `holes[0]` ——
        #   有空洞时两者**语义相反**（last_ok 在空洞之后还会前进），把复核的人直接带偏：
        #   实测那行日志印「断点=2024-10-07」（越过窗口末尾），而真正持久化的游标是 2023-10-25。
        #   ⇒ 现在两者都取 `resume_pt`，并加了测试断言它们必须相等。
        resume_pt = holes[0] if holes else str(last_ok)
        conn.execute("INSERT OR REPLACE INTO futures_ranking_pull_progress"
                     "(symbol,ranking_type,status,probe_hits,cursor_date,chunks_done,"
                     "rows_written,errors,updated_at) VALUES (?,?,?,"
                     "(SELECT probe_hits FROM futures_ranking_pull_progress WHERE symbol=? "
                     "AND ranking_type=?),?,?,?,?,?)",
                     (sym, rt, status, sym, rt, resume_pt, chunks, written, errs, now))
        if holes:
            _log(f"[pull] ℹ {sym} {rt} 本次 {len(holes)} 个空洞已记（断点={resume_pt}，重跑自动补）: "
                 + ",".join(holes[:5]) + ("..." if len(holes) > 5 else ""))
        if i % 10 == 0 or i == len(rows):
            conn.commit()
            el = time.time() - t0
            _log(f"[pull] {i}/{len(rows)}  本组合净增 {net:,} 行(幂等复跑应为 0)  "
                 f"累计净增 {total_net:,}  用时 {el/60:.1f}min  ETA {el/i*(len(rows)-i)/60:.1f}min"
                 f"  当前 {sym} {rt}")
    conn.commit()
    _log(f"[pull] ✅ 完成 用时 {(time.time()-t0)/60:.1f}min  本次累计净增 {total_net:,} 行")
'''


def _probe_write_lock(db_path: str) -> bool:
    """此刻能否从**另一条连接**拿到写锁。拿不到 ⇒ 有人攥着未提交的写事务。"""
    c = sqlite3.connect(db_path, timeout=0, isolation_level=None)
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("ROLLBACK")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        c.close()


class _FakeApi:
    """⚠ **必须返回非空表** —— 空表不写库、不开写事务，探针会恒 F（空满足）。"""

    def __init__(self, pd, db_path):
        self._pd = pd
        self.db_path = db_path
        self.lock_free: list[bool] = []   # 每次网络调用时刻「写锁是否可被别人拿到」

    def query_symbol_ranking(self, sym, rt, days, start):
        self.lock_free.append(_probe_write_lock(self.db_path))
        return self._pd.DataFrame([{
            # ⚠ `broker` 是 NOT NULL —— 漏了它 ⇒ executemany 全违约 ⇒ 一次写入都不发生
            #   ⇒ 探针空满足。2026-09-21 首版就踩了这个坑。
            "broker": "中信期货", "datetime": "20240102", "symbol": sym,
            "exchange_id": "CFFEX", "instrument_id": sym.split(".")[1],
            "volume_ranking": 1, "long_ranking": 2, "long_oi": 3, "long_change": 4,
            "short_ranking": 5, "short_oi": 6, "short_change": 7,
            "volume": 8, "volume_change": 9,
        }])

    def query_symbol_info(self, symbols):
        return self._pd.DataFrame()


def _load_module():
    """加载**当前**被测模块（`TQSDK_PULL_MODULE` 可覆盖路径）。"""
    assert _MOD_PATH.exists(), "被测文件不存在: %s" % _MOD_PATH
    spec = importlib.util.spec_from_file_location("tqsdk_lockhold_mod", str(_MOD_PATH))
    m = importlib.util.module_from_spec(spec)
    sys.modules["tqsdk_lockhold_mod"] = m
    spec.loader.exec_module(m)
    return m


def _run_scenario(m, tmp_path, monkeypatch):
    """跑合成场景 ⇒ `(写进表里的行数, 每次网络调用时刻「写锁可被别人拿到」的序列)`。"""
    import pandas as pd

    db = str(tmp_path / "t.db")
    monkeypatch.setattr(m, "DB", db)
    monkeypatch.setattr(m, "LOG", str(tmp_path / "pull.log"))
    m._META.clear()
    m._META[_SYM] = (2024, 9, date(2024, 9, 20))   # 预置权威到期 ⇒ 不走 query_symbol_info

    conn = m._conn()
    api = _FakeApi(pd, db)
    m.cmd_pull(api, conn, types=("LONG",), limit=None, symbols=[_SYM])
    n_rows = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
    conn.close()
    return n_rows, api.lock_free


def test_pull_never_holds_write_txn_across_network(tmp_path, monkeypatch):
    m = _load_module()
    n_rows, lock_free = _run_scenario(m, tmp_path, monkeypatch)

    # ① 非空满足守卫：必须真的写进去过，否则下面的断言毫无意义
    assert n_rows > 0, "一行都没写入 ⇒ 没开过写事务 ⇒ 探针恒真（空满足）"
    assert len(lock_free) >= 5, (
        "网络调用只有 %d 次，不足以覆盖「跨调用持锁」" % len(lock_free))

    # ② 不变量：每一次网络调用时刻，写锁都不该被本连接攥着
    locked = lock_free.count(False)
    seq = "".join("F" if f else "L" for f in lock_free)
    print("[修后] 写入 %d 行 · 网络调用 %d 次 · 拿不到锁 %d 次 · 序列 %s"
          % (n_rows, len(lock_free), locked, seq))
    assert locked == 0, (
        "%d/%d 次网络调用时刻写锁被本连接占着 —— 写事务跨网络 I/O 存活（序列 %s）"
        % (locked, len(lock_free), seq))


# ── ⭐⭐ 反向自证：同一套探针，喂【已知坏版本】必须变红 ──────────────────────
def test_the_harness_detects_the_known_bad_pre_fix_version(tmp_path, monkeypatch):
    """⭐⭐ 拿**已知会失败**的样本喂一遍，证明上面那条不变量断言**真的会红**。

    ⚠⚠ 这条存在的原因（2026-09-26 审计 `audit-process` 命中 ①）：本文件原来的
    「喂已知坏版本」配方是 `git show HEAD:…` —— 而修复一提交，`HEAD:` 就**是**修复后的
    版本 ⇒ ⭐ 那个配方喂进去的是**好代码**，只会 PASS ⇒ **自证是假的**，
    却看起来仍在工作。⇒ 现在坏样本是**内嵌的固定副本**，⛔ 不随提交移动。

    ⚠ 本条的判据是**能假**的：若哪天 `locked == 0`（探针抓不到跨网络写事务），
    或那份内嵌副本被换成了修复后的代码 ⇒ ⭐ **本测试变红**（上面那条不变量随即失去意义）。
    """
    # ① 先钉住「这份副本确实还是坏版本」—— ⛔ 防它被换成好代码后自证静默变假
    assert "每次写入后立刻提交" not in _PREFIX_CMD_PULL_SRC, (
        "⛔ 内嵌的「坏版本」里出现了修复注释 ⇒ 它已被换成修复后的代码 ⇒ 本条自证是假的")
    assert "conn.rollback()" not in _PREFIX_CMD_PULL_SRC, (
        "⛔ 内嵌的「坏版本」里出现了失败回滚 ⇒ 它已被换成修复后的代码 ⇒ 本条自证是假的")
    assert "i % 10 == 0" in _PREFIX_CMD_PULL_SRC, (
        "⛔ 内嵌的「坏版本」里找不到 `i % 10 == 0` 那个门控 ⇒ 它不再是 2026-09-21 的坏版本")

    # ② 把坏版本 exec 进**当前**模块的名字空间 ⇒ 覆盖 `cmd_pull`（其余取自当前版本）
    m = _load_module()
    exec(compile(_PREFIX_CMD_PULL_SRC,
                 "<embedded pre-fix cmd_pull @1c41c8b>", "exec"), m.__dict__)

    n_rows, lock_free = _run_scenario(m, tmp_path, monkeypatch)
    locked = lock_free.count(False)
    seq = "".join("F" if f else "L" for f in lock_free)
    print("[坏版本 @1c41c8b] 写入 %d 行 · 网络调用 %d 次 · 拿不到锁 %d 次 · 序列 %s"
          % (n_rows, len(lock_free), locked, seq))

    assert n_rows > 0, "坏版本一行都没写 ⇒ 探针空满足 ⇒ 本条自证无效（⛔ 不是「探针有效」）"
    assert locked > 0, (
        "⚠ 喂了【已知坏版本】而探针全绿（locked==0，序列 %s）⇒ ⭐ 探针**抓不到**"
        "跨网络写事务 ⇒ `test_pull_never_holds_write_txn_across_network` 的不变量断言"
        "**证明不了任何事**（它是空满足）。请先修探针，⛔ 别删本条。" % seq)
