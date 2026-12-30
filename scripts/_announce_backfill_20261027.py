# -*- coding: utf-8 -*-
"""存量回补驱动器：把 6,747 条「有 URL 无正文」的 cninfo PDF 抽成正文写回 `content`。

⚠ 为什么写驱动器而**不改生产模块**：`fetch_contents()` 已经在生产里、已被调度用过，
   ⛔ 不给它加新分支（那会让「生产路径」与「我这次用的路径」分叉）。
   本文件只做一件事：用**生产原装函数**、给它一个比默认大得多的 `days_back`/`cap`。

⚠ 三条硬约束：
   1. **只加不删**：只写 `content IS NULL` 的行（SQL 由生产函数自己拼），⛔ 不覆盖已有正文。
   2. **评测集不受影响**：冻结题 `tasks_extract_20261027.jsonl` 自带正文 + `content_sha256`
      （sha256 `16b5b5b8…`，379 题）⇒ 评测**不读这张表**。本节实测 URL 交集 0。
   3. **可中断**：每行独立 commit ⇒ 断在任何一点，已写的保留、未写的仍是 NULL，重跑即续。

用法：
  python -X utf8 scripts/_announce_backfill_20261027.py --dry            # 只数，不写
  python -X utf8 scripts/_announce_backfill_20261027.py --cap 3          # 小样验证
  python -X utf8 scripts/_announce_backfill_20261027.py --cap 7000       # 全量
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(HERE, "src", "data", "market", "announcements_apocdata.py")


def _load():
    spec = importlib.util.spec_from_file_location("_ann_prod", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days-back", type=int, default=120)
    ap.add_argument("--cap", type=int, default=7000)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    m = _load()
    tool = m._pdftotext()
    print("pdftotext = %r" % tool, flush=True)
    if not tool and not a.dry:
        print("⛔ 没有 pdftotext ⇒ 抽不出文本 ⇒ 拒绝开跑（⛔ 不静默降级）", flush=True)
        return 3
    print("days_back=%d cap=%d dry=%s" % (a.days_back, a.cap, a.dry), flush=True)
    n = m.fetch_contents(days_back=a.days_back, cap=a.cap, dry_run=a.dry)
    print("== 结果：成功 %d 篇 ==" % n, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
