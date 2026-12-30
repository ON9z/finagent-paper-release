# -*- coding: utf-8 -*-
"""给那个【从未被备份过】的 10.6 GB 库做一次**可验证**备份（⚠ 只读源库）。

## 为什么用 sqlite3 的 online backup API，⛔ 不用 copy
⭐ 本仓已记过一类真伤：**对 WAL 活库做撕裂拷贝**（`A3`：备份备到的是「错误且陈旧」的库）。
⚠ 而本库正在被盘后采集写（mtime 就在今天）
⇒ ⭐ `Connection.backup()` 是 SQLite 官方的**在线备份**：它按页拷贝 + 自动处理并发写者
⇒ ⛔ 不产生撕裂快照 ✓

## 判据（⚠ 本笔必须自己证明「备份可用」，⛔ 不是「文件存在」）
① 目标文件存在且 `PRAGMA integrity_check` = ok
② 页数与源库**一致**（backup API 的 `page_count`）
③ 目标文件能**独立打开**并数出源库最大的那张表的行数（⚠ 下界 > 0）
"""
from __future__ import annotations

import hashlib
import pathlib
import sqlite3
import sys
import time

SRC = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
DST_DIR = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\backup")
STAMP = time.strftime("%Y%m%d_%H%M%S")
DST = DST_DIR / ("minute_bars.%s.pre_analyze.db" % STAMP)


def main() -> int:
    if not SRC.exists():
        print("⛔ 源库不存在: %s" % SRC); return 1
    src_mb = SRC.stat().st_size / 1024 / 1024
    print("⭐ 源库: %s  (%.1f MB)" % (SRC, src_mb))
    DST_DIR.mkdir(parents=True, exist_ok=True)

    s = sqlite3.connect("file:%s?mode=ro" % SRC.as_posix(), uri=True)
    try:
        # 源库自述的页数 ⇒ 用于事后比对「备份是不是完整」
        src_pages = s.execute("PRAGMA page_count").fetchone()[0]
        src_page_size = s.execute("PRAGMA page_size").fetchone()[0]
        n_rows = s.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
        print("⭐ 源库自述: page_count=%d page_size=%d ⇒ 理论 %.1f MB · minute_bars=%d 行"
              % (src_pages, src_page_size, src_pages * src_page_size / 1024 / 1024, n_rows))

        d = sqlite3.connect(str(DST))
        try:
            t0 = time.time()
            s.backup(d, pages=4096)          # ⚠ 分块：让进度可见、且不长时间占锁
            d.commit()
            print("⭐ 在线备份完成，用时 %.0f 秒" % (time.time() - t0))
        finally:
            d.close()
    finally:
        s.close()

    # ---- 验证（⚠ 三条都要，⛔ 不是只看文件在不在）----
    print("\n=== 验证 ===")
    print("① 目标存在: %s (%.1f MB)" % (DST.exists(), DST.stat().st_size / 1024 / 1024))
    c = sqlite3.connect(str(DST))
    try:
        ic = c.execute("PRAGMA integrity_check").fetchone()[0]
        print("② integrity_check = %s" % ic)
        dst_pages = c.execute("PRAGMA page_count").fetchone()[0]
        print("③ page_count: 源=%d 目标=%d ⇒ %s" % (src_pages, dst_pages,
              "一致 ✓" if src_pages == dst_pages else "⛔ 不一致"))
        dst_rows = c.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
        print("④ minute_bars 行数: 源=%d 目标=%d ⇒ %s" % (n_rows, dst_rows,
              "一致 ✓" if n_rows == dst_rows else "⛔ 不一致"))
    finally:
        c.close()

    ok = (ic == "ok") and (src_pages == dst_pages) and (n_rows == dst_rows) and n_rows > 0
    print("\n⭐ 结论: %s" % ("备份可验证 ✓（integrity=ok · 页数一致 · 行数一致）" if ok
                            else "⛔ 备份不可验证 ⇒ 不许据此往下走"))
    if ok:
        print("   ⚠ 记下路径供后续引用: %s" % DST)
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
