# -*- coding: utf-8 -*-
"""备份的两条旧缺陷守卫（2026-09-19，A8 的 #129 / #130）。

## #129 —— 备份无**磁盘空间预检**

备份目录与 `market_data.db` **同在 D: 盘** ⇒ 盘满不只是「备份失败」，而是
**活库写不进去**（SQLite 报错/锁异常）⇒ **打爆实盘**。
⇒ 修：拷贝前按「源大小 × 1.2 + 500MB 余量」判可用空间，不够就**跳过该件并写明**。

## #130 —— `vacuum_db.py` 无 `busy_timeout`

`web_server` 常年持有 `market_data.db` ⇒ `VACUUM` 立刻抛 "database is locked"
⇒ 被 `except` 打成「跳过」⇒ **每周 VACUUM 实际上从未生效**，而输出看起来像跑了。
⇒ 修：`PRAGMA busy_timeout=30000`。
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

import backup_data


@pytest.fixture
def tiny_backup_items(monkeypatch, tmp_path):
    """⭐ **把 BACKUP_ITEMS 换成小 fixture** —— 这是本文件的关键前提。

    ⚠ 我第一版**没换**，于是 `test_backup_proceeds_when_space_is_ample` 真的去拷了
      `BACKUP_ITEMS` 里的 `market_data.db`（**11.6 GB**）⇒ 单条测试 **61 秒**、
      每次跑测试写 11 GB。**测试绝不能碰真文件** —— 这是本 fixture 存在的唯一理由。
    """
    src = tmp_path / "src"
    src.mkdir()
    (src / "small.bin").write_bytes(b"x" * 4096)
    (src / "small2.bin").write_bytes(b"y" * 4096)
    import sqlite3
    for _nm in ("t.db", "t2.db"):
        _c = sqlite3.connect(str(src / _nm))
        _c.execute("CREATE TABLE t(a)")
        _c.commit()
        _c.close()
    # ⚠⚠ 2026-10-01 修（本夹具**两处**过时，合起来让两条用例全炸 `IndexError`）：
    #   ① **每项必须有第 4 个元素 `item_id`** —— `A119` 给 `BACKUP_ITEMS` 加了稳定 id，
    #      `backup_data.backup()` 里 `it[3]` 与 `for path, critical, desc, item_id in ...`
    #      都按 **4 元**读 ⇒ ⛔ 3 元夹具会在 `it[3]` 上 `IndexError`。
    #   ② **项数必须 ≥ 4** —— `backup()` 自己有一条**故意**的下界断言
    #      （「一个数出来的闸必须断言下界」，⛔ 别为了好看把它放松）⇒ 夹具得满足它。
    monkeypatch.setattr(backup_data, "BACKUP_ITEMS",
                        [(src / "small.bin", True, "小文件", "small_bin"),
                         (src / "small2.bin", True, "小文件2", "small_bin_2"),
                         (src / "t.db", True, "小库", "tiny_db"),
                         (src / "t2.db", True, "小库2", "tiny_db_2")])
    monkeypatch.setattr(backup_data, "BACKUP_DIR", tmp_path / "backups")
    return tmp_path


def test_backup_skips_item_when_disk_is_nearly_full(monkeypatch, tiny_backup_items):
    """**#129**：可用空间不足时，该件必须被**跳过并写明**，而不是开始写、写到一半填满盘。"""
    monkeypatch.setattr(
        shutil, "disk_usage",
        lambda p: shutil._ntuple_diskusage(total=10**9, used=10**9 - 10**6, free=10**6))
    res = backup_data.backup(critical_only=True)
    skipped = [k for k, v in res.items() if isinstance(v, str) and "空间不足" in v]
    # ⚠ 写成【与清单等长】而⛔ 不写死数字：题意是「**全部件**都被跳过」，
    #   写死 2 会在夹具增减时变成一句**与题意无关**的断言（2026-10-01 夹具由 2 项改 4 项）。
    assert len(skipped) == len(backup_data.BACKUP_ITEMS), f"空间不足却没跳过全部件：{res}"
    written = [k for k, v in res.items() if isinstance(v, str) and v.endswith("MB")]
    assert not written, f"空间不足却写了：{written}"


def test_backup_proceeds_when_space_is_ample(tiny_backup_items):
    """对照：空间充足时**不得**因此跳过（防我把预检写成恒跳过）。"""
    res = backup_data.backup(critical_only=True)
    skipped = [k for k, v in res.items() if isinstance(v, str) and "空间不足" in v]
    assert not skipped, f"空间充足却跳过了：{skipped}"
    assert all(isinstance(v, str) and v.endswith("MB") for v in res.values()), \
        f"空间充足却没写出备份：{res}"


def test_src_size_bytes_counts_dirs_recursively(tmp_path):
    """`_src_size_bytes` 对目录要**递归求和**（不是只看目录本身）。"""
    d = tmp_path / "d"
    (d / "sub").mkdir(parents=True)
    (d / "a.bin").write_bytes(b"x" * 100)
    (d / "sub" / "b.bin").write_bytes(b"y" * 50)
    assert backup_data._src_size_bytes(d) == 150
    f = tmp_path / "f.bin"
    f.write_bytes(b"z" * 7)
    assert backup_data._src_size_bytes(f) == 7


def test_vacuum_sets_busy_timeout_before_vacuum():
    """**#130**：`vacuum_db.py` 必须在 `VACUUM` **之前**设置 `busy_timeout`。

    ⚠ **已知局限（明说）**：这是**源码级**守卫，不是行为级 —— 它只能证明「那行在」，
      证明不了「真的会等」。行为级要造一个「另一个连接持锁」的场景，而函数里
      `busy_timeout` 硬编码 30s ⇒ 测试会挂 30 秒。**权衡后选源码级，并写明局限。**
    """
    src = Path("vacuum_db.py").read_text(encoding="utf-8")
    i_bt = src.find("PRAGMA busy_timeout")
    i_vac = src.find('execute("VACUUM")')
    assert i_bt != -1, "vacuum_db.py 里没有 PRAGMA busy_timeout ⇒ #130 复发"
    assert i_vac != -1, "找不到 VACUUM 语句？结构变了，请更新本守卫"
    assert i_bt < i_vac, "busy_timeout 必须设在 VACUUM **之前**"
