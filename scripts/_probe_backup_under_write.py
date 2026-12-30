# -*- coding: utf-8 -*-
"""A8 前置 2b：**源库被写时** sqlite_backup 的耗时/阻塞/报错行为。

为什么需要它（用户 2026-09-17 评审）:
  `sqlite3.Connection.backup()` 在源库**被并发写**时的行为（是否阻塞、是否报错、
  耗时倍数）与空载完全不同。空载测出的耗时**不能**外推到真实备份窗口——而真实窗口里
  `minute_bars.db` 是被 A股分钟采集/抢拉持续写的。
  **必须用独立写进程**，不要拿分钟抢拉进程做测试（它有自己的节流/生命周期，会引入额外变量）。

做法:
  1. 起一个**独立 Python 子进程**，持续 INSERT 目标库（可配速率）；
  2. 主进程同时跑 sqlite_backup，记录耗时/峰值内存；
  3. 与 2a 空载基线对比，给出**耗时倍数**与是否阻塞/报错。

用法（**2a 与 2b 必须分别跑、分别记数**）:
    python scripts/_probe_backup_under_write.py --no-writer        # 2a 空载基线
    python scripts/_probe_backup_under_write.py                    # 2b 有写入(默认 200 行/秒)
    python scripts/_probe_backup_under_write.py --rate 2000        # 更高写入压力
    python scripts/_probe_backup_under_write.py --db D:/.../x.db   # 换库(默认 minute_bars.db)
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import subprocess
import sys
import tempfile
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

# ⚠️ 安全前置（用户 2026-09-17 评审）：**绝不对生产库直接跑本探针**。
# 原版会把 `_probe_w` 表写进 minute_bars.db —— 那是 5.6GB「永不删除」且**零备份**的库,
# 任何写入都不可接受。现改为：
#   1. 默认**先把源库复制到临时路径**, 探针只对**副本**读写;
#   2. 或显式 `--inplace` 才动原库(且必须先确认该库有备份)。
# 复制本身用 sqlite3 backup()（WAL 安全），避免 copy2 拷出撕裂副本。
import shutil

# 独立写进程: 持续往**副本**的 `_probe_w` 表 INSERT（只测「同一文件被并发写」这一件事）。
_WRITER = r'''
import sqlite3, sys, time
db, rate = sys.argv[1], float(sys.argv[2])
c = sqlite3.connect(db, timeout=30)
c.execute("PRAGMA busy_timeout=60000")
c.execute("CREATE TABLE IF NOT EXISTS _probe_w (i INTEGER PRIMARY KEY, v REAL)")
i = 0
t0 = time.time()
while time.time() - t0 < 600:
    n = max(1, int(rate / 10))
    for _ in range(n):
        i += 1
        c.execute("INSERT OR REPLACE INTO _probe_w(i,v) VALUES(?,?)", (i, time.time()))
    c.commit()
    time.sleep(0.1)
'''


def _make_copy(src: str, dst: str) -> None:
    """WAL 安全地把源库复制到临时路径（探针只碰副本）。"""
    if os.path.exists(dst):
        os.unlink(dst)
    s = sqlite3.connect(src, timeout=60)
    s.execute("PRAGMA busy_timeout=60000")
    d = sqlite3.connect(dst, timeout=60)
    s.backup(d, pages=20000, sleep=0.05)
    d.commit(); d.close(); s.close()


def _peak_mb() -> float:
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / 1024 / 1024
    except Exception:
        return -1.0


def _prewarm(db: str) -> float:
    """**预热读**：全表扫一遍，把页读进 OS page cache。

    为什么需要（用户 09-17 评审 #4）：副本刚复制完是**冷缓存**，而生产库是**热缓存**
    （A股分钟采集/抢拉持续读写）。两者直接对比会**高估**副本耗时、**低估**生产真实耗时。
    预热后再跑 backup，才有可比性。
    """
    t0 = time.time()
    c = sqlite3.connect(db, timeout=60)
    try:
        c.execute("SELECT COUNT(*) FROM minute_bars").fetchone()
        c.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
    except sqlite3.OperationalError:
        pass                                   # 表不存在(副本可能是别的库) → 只算主表
    finally:
        c.close()
    return round(time.time() - t0, 2)


def do_backup(src: str, dst: str, pages: int = 20000, prewarm: bool = True) -> tuple[float, float, str, float]:
    """返回 (backup耗时秒, 峰值MB, 备注, 预热耗时秒)。

    ⚠ 预热与 backup **分开计时**（用户评审 #4）—— 合在一起无法判断慢在哪。
    """
    t_warm = _prewarm(src) if prewarm else 0.0
    if os.path.exists(dst):
        os.unlink(dst)
    for sc in (f"{dst}-wal", f"{dst}-shm"):
        if os.path.exists(sc):
            os.remove(sc)
    t0 = time.time()
    note = "ok"
    try:
        s = sqlite3.connect(src, timeout=60)
        s.execute("PRAGMA busy_timeout=60000")
        d = sqlite3.connect(dst, timeout=60)
        s.backup(d, pages=pages, sleep=0.05)
        d.commit()
        d.close()
        s.close()
    except Exception as e:  # noqa: BLE001
        note = f"{type(e).__name__}: {e}"
    return round(time.time() - t0, 2), round(_peak_mb(), 1), note, t_warm


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--no-writer", action="store_true", help="2a: 空载基线")
    # 速率默认对齐**真实峰值**（用户 09-17 评审 #4：不对齐则结果不反映真实场景）:
    #   实测今日 A股分钟线 341,025 行 / 7h ≈ 13.5 行/秒(平均)
    #   但采集是**突发**的: 全宇宙 5 分钟一批 6,882 只 → 批内 ≈ 2,000-3,000 行/秒
    # 备份撞上的正是这个突发窗口 ⇒ 默认取峰值档。
    ap.add_argument("--rate", type=float, default=2000.0,
                    help="写进程速率(行/秒); 默认 2000 = 全宇宙批次峰值; 平均仅 ~14")
    ap.add_argument("--pages", type=int, default=20000)
    ap.add_argument("--inplace", action="store_true",
                    help="⚠ 直接对原库跑(默认先复制到临时副本; 原库若无备份严禁用)")
    args = ap.parse_args()

    if not os.path.exists(args.db):
        print(f"[FAIL] 源库不存在: {args.db}", file=sys.stderr)
        return 2

    work = args.db
    if not args.inplace:
        # ⚠ 安全默认: 对**副本**跑, 绝不碰生产库
        work = os.path.join(tempfile.gettempdir(), "_probe_backup_src.db")
        t0 = time.time()
        _make_copy(args.db, work)
        print(f"[安全前置] 已 WAL 安全复制到副本 {work} "
              f"({os.path.getsize(work)/1024/1024:.0f} MB, {time.time()-t0:.1f}s) —— 探针只碰副本")
    else:
        print("⚠ [--inplace] 直接对**原库**跑 —— 确认该库有备份, 否则不要用")

    src_mb = os.path.getsize(work) / 1024 / 1024
    dst = os.path.join(tempfile.gettempdir(), "_probe_backup_dst.db")

    proc = None
    if not args.no_writer:
        # ⚠ 写进程必须打**副本**(work) —— 原版打 args.db 会往生产库写表
        proc = subprocess.Popen([sys.executable, "-X", "utf8", "-c", _WRITER,
                                 work, str(args.rate)])
        time.sleep(2.0)                      # 让写进程先热起来
        print(f"[2b] 独立写进程已起 PID={proc.pid}, 速率≈{args.rate:.0f} 行/秒")
    else:
        print("[2a] 空载基线（无并发写）")

    print(f"     源 {work}  {src_mb:.0f} MB")
    el, peak, note, t_warm = do_backup(work, dst, pages=args.pages)   # ⚠ 对副本做备份, 不碰原库

    if proc is not None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()

    ok = note == "ok"
    # 分项计时（用户评审 #4）：预热 / backup / 总 / 峰值
    print(f"\n  结果(分项): 预热读 {t_warm}s | backup {el}s | 合计 {round(t_warm+el,2)}s "
          f"| 峰值 {peak} MB | {note}")
    print(f"  目标大小 {os.path.getsize(dst)/1024/1024:.0f} MB" if os.path.exists(dst) else "  目标未生成")
    # 一致性自证: 目标可读且页数>0
    try:
        chk = sqlite3.connect(dst, timeout=30)
        pc = chk.execute("PRAGMA page_count").fetchone()[0]
        qc = chk.execute("PRAGMA quick_check").fetchone()[0]
        print(f"  自证: page_count={pc} quick_check={qc}")
        chk.close()
    except Exception as e:  # noqa: BLE001
        print(f"  自证失败: {type(e).__name__}: {e}")

    print(f"\n  → 把上面这行抄进 docs/fix-plan-backup.md §7 的 2{'a' if args.no_writer else 'b'} 行")
    print("  → 建议 3 档都跑: --rate 14(平均) / 500(中) / 2000(峰值)，取**最坏**那档定余量")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
