# -*- coding: utf-8 -*-
"""备份必须读得到 WAL 内容（A3「备份对 WAL 活库做撕裂拷贝」，2026-09-19）。

实测背景：`market_data.db` 是 WAL 模式；当时 `PRAGMA wal_checkpoint(PASSIVE)` 返回
`(0, 187, 0)` ⇒ **187 帧（≈770 KB）已提交但未落主库**。
`backup_data.py` 原来对文件走 `shutil.copy2(*.db)` —— **不带 `-wal`** ⇒
**备份「成功」却少掉最新事务**，manifest 还报正常大小 = 静默失真。

本测试同时证明两件事：
  ① `shutil.copy2` 在 WAL 活动时**确实会丢数据**（= 已知坏版本的复现）；
  ② `_copy_sqlite()`（在线 backup API）**一条不丢**。
"""
from __future__ import annotations

import shutil
import sqlite3

import backup_data


def _make_wal_db(path) -> sqlite3.Connection:
    """造一个 WAL 模式的库：写入并 commit，但**保持连接开着** ⇒ 内容留在 -wal 里。"""
    conn = sqlite3.connect(str(path))
    assert conn.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower() == "wal"
    conn.execute("CREATE TABLE t (a INTEGER)")
    conn.execute("INSERT INTO t VALUES (1)")
    conn.commit()
    return conn


def _count(path) -> int:
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return c.execute("SELECT COUNT(*) FROM t").fetchone()[0]
    finally:
        c.close()


def test_shutil_copy2_loses_wal_content(tmp_path):
    """**已知坏版本**：裸文件拷贝在 WAL 活动时丢数据（这就是 A3 的复现）。

    若哪天这条不成立了（例如库改回 journal_mode=delete），说明前提变了，
    应当重新评估 —— 所以它不是废话断言，是**前提哨兵**。
    """
    src = tmp_path / "src.db"
    conn = _make_wal_db(src)
    try:
        wal = src.with_name(src.name + "-wal")
        assert wal.exists() and wal.stat().st_size > 0, "前提不成立：WAL 里没有内容"
        naive = tmp_path / "naive.db"
        shutil.copy2(src, naive)
        # ⚠ 实测比「少行」更糟：连**读都读不出来**（库头声明 WAL、却缺 `-wal`）。
        try:
            n = _count(naive)
        except sqlite3.DatabaseError:
            n = -1
        assert n != 1, "裸拷贝居然读到了已提交的行？前提变了，需重新评估"
    finally:
        conn.close()


def test_copy_sqlite_keeps_wal_content(tmp_path):
    """**修复后**：在线 backup API 一条不丢。"""
    src = tmp_path / "src.db"
    conn = _make_wal_db(src)
    try:
        dst = tmp_path / "hot.db"
        backup_data._copy_sqlite(src, dst)
        assert _count(dst) == 1, "在线备份把 WAL 里的已提交事务丢了"
        # 备份件必须是**自洽的独立文件**（不依赖任何 -wal）
        assert not dst.with_name(dst.name + "-wal").exists(), \
            "备份产出了 -wal 伴生文件 ⇒ 不是自洽的独立文件"
    finally:
        conn.close()


def test_copy_sqlite_result_is_readable_after_source_removed(tmp_path):
    """备份件在**源库被删**后仍可读 —— 这才是「备份」的意义。"""
    src = tmp_path / "src.db"
    conn = _make_wal_db(src)
    conn.close()
    dst = tmp_path / "hot.db"
    backup_data._copy_sqlite(src, dst)
    for p in (src, src.with_name(src.name + "-wal"), src.with_name(src.name + "-shm")):
        if p.exists():
            p.unlink()
    assert _count(dst) == 1


def test_backup_items_db_paths_go_through_hot_copy():
    """结构守卫：`backup()` 里凡 `.db` 的项都不得走 `shutil.copy2`。"""
    import inspect
    src = inspect.getsource(backup_data.backup)
    assert "_copy_sqlite" in src, "backup() 不再使用在线备份 ⇒ WAL 内容会丢"


# ── A2：备份路径必须与「应用真实使用的那个库」一致 ──────────────────────────
# 实测背景：`backup_data.py` 原来指 `C:/Users/<USER>\finagent\agent_memory.db`
# （139 KB 陈旧死文件），而活库在 `<EXCLUDED_DATA_ROOT>\database\agent_memory.db`（1.5 MB）
# ⇒ **备份一直在归档错的文件，manifest 照样记「成功」**。
# 这条守卫把「备份路径 == 应用路径」钉死：两边任何一处漂移都会红。

def test_backup_path_matches_the_live_memory_db():
    """备份清单里的 agent_memory.db 必须就是 `AgentMemory` 用的那个。"""
    from pathlib import Path

    from src.agent.memory import AgentMemory

    live = Path(AgentMemory._get_default_db_path()).resolve()
    # ⚠ 用【下标】而⛔ 不用元组解包：`BACKUP_ITEMS` 的**元数会随需求增长**
    #   （`A119` 就加过第 4 个元素 `item_id`）⇒ 解包会在**加字段时** `ValueError`，
    #   而本条的**题意**只关心 `[0]` 路径 与 `[2]` 描述 ⇒ 下标更稳、也不影响可读性。
    #   （⚠ 2026-10-01 修的就是这个：解包写死 3 元 ⇒ 加 `item_id` 后本条直接炸。）
    backed = [Path(it[0]).resolve() for it in backup_data.BACKUP_ITEMS
              if "AI记忆" in it[2] or "记忆" in it[2]]
    assert backed, "备份清单里找不到 agent_memory.db 项？结构变了，需更新本守卫"
    assert live in backed, (
        f"备份的是 {backed}，而应用实际用的是 {live} —— 备份在归档错的文件"
    )


def test_vacuum_paths_match_the_live_dbs():
    """`vacuum_db.py` 的 agent_memory.db 同样不得指陈旧死文件。"""
    import re
    from pathlib import Path

    from src.agent.memory import AgentMemory

    src = Path("vacuum_db.py").read_text(encoding="utf-8")
    m = re.search(r'"agent_memory\.db"\s*:\s*r?"([^"]+)"', src)
    assert m, "vacuum_db.py 里找不到 agent_memory.db 条目？结构变了，需更新本守卫"
    assert Path(m.group(1)).resolve() == Path(AgentMemory._get_default_db_path()).resolve()
