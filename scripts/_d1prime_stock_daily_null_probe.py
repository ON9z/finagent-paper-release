# -*- coding: utf-8 -*-
"""D1′ 判据（**只读 · 双向 · 含喂靶对照**）。

对象 = `docs/backlog-master-20260917.md` 行 2157（`D1′`）／别名 `96`（行 2428）。
本行原描述的缺陷 = 「`stock_daily` 四个估值列 100% NULL，**而筛选器静默依赖它们**」
（`analyze screen -p value` 永远打印 No stocks match）。

本脚本把该行做成**可复跑**判据，三态：
 ① **前提**：四列非空数**全 = 0**（若源开始供值 ⇒ 本行前提变了，须重写本行）。
 ② **依赖已切走**：`analyze screen` 只读 `stock_daily_qfq`，⛔ 不读 `stock_daily`。
 ③ **喂靶（反向）**：把源文本里的 `get_daily_qfq_by_date` 换回 `get_daily_by_date`
    ⇒ ② 必须变红（证明 ② 不是空满足）。

⚠ 本脚本**只读**（DB 以 `mode=ro` 打开；源码只 `read_text`）。退出码 0 = 全过。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
DB = Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
SCREEN_CLI = ROOT / "src" / "cli" / "analyze_commands.py"
COLS = ("pe_ttm", "pb", "total_mv", "circ_mv")
KEY_NOUN = "D1′"


def probe_null() -> dict:
    """① 四列非空数（只读）。"""
    con = sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    try:
        cur = con.cursor()
        sel = ", ".join("COUNT(%s)" % c for c in COLS)
        cur.execute("SELECT COUNT(*), %s FROM stock_daily" % sel)
        row = cur.fetchone()
    finally:
        con.close()
    return {"rows": row[0], **{c: v for c, v in zip(COLS, row[1:])}}


def consumer_ok(text: str) -> tuple[bool, str]:
    """② 纯函数：`analyze screen` 的取数口是否只走 qfq。

    ⚠ 写成纯函数是**为了喂靶** —— 直接把坏版本文本喂进来即可。
    """
    has_qfq = "get_daily_qfq_by_date" in text
    has_raw = "get_daily_by_date" in text
    if has_raw and not has_qfq:
        return False, "⛔ 读的是 stock_daily（缺陷复活）"
    if has_raw and has_qfq:
        return False, "⛔ 两个取数口都在 ⇒ 无法分辨（缺陷可能已在）"
    if not has_qfq:
        return False, "⛔ 连 stock_daily_qfq 都没有 ⇒ 取数口已被改掉，须重读"
    return True, "✅ 只经 get_daily_qfq_by_date 取数"


def main() -> int:
    print("=" * 70)
    print("%s 判据：stock_daily 四估值列「无活消费者」是否仍成立" % KEY_NOUN)
    print("=" * 70)
    ok = True

    # ① 前提
    n = probe_null()
    print("\n① 前提（只读实测，<EXCLUDED_DATA_ROOT>/database/market_data.db）")
    print("   总行数 %d" % n["rows"])
    for c in COLS:
        print("     非空 %-9s = %d" % (c, n[c]))
    null_ok = all(n[c] == 0 for c in COLS)
    print("   %s 四列非空数全 = 0 ⇒ 本行「100%% NULL」前提成立" % ("✅" if null_ok else "❌"))
    ok &= null_ok

    # ② 依赖已切走
    text = SCREEN_CLI.read_text(encoding="utf-8", errors="replace")
    good, msg = consumer_ok(text)
    print("\n② 依赖已切走（%s）" % SCREEN_CLI.relative_to(ROOT).as_posix())
    print("   %s %s" % ("✅" if good else "❌", msg))
    ok &= good

    # ③ 喂靶：把好版本换成坏版本 —— ② 必须变红
    bad_text = text.replace("get_daily_qfq_by_date", "get_daily_by_date")
    assert bad_text != text, "喂靶无效：替换没生效（判据会假绿）"
    bad_ok, bad_msg = consumer_ok(bad_text)
    print("\n③ 喂靶（反向）：把 get_daily_qfq_by_date 换成 get_daily_by_date")
    print("   坏版本判定 = %s · %s" % ("OK(!)" if bad_ok else "REJECTED", bad_msg))
    fed_ok = not bad_ok
    print("   %s 坏版本被拒 ⇒ ② 非空满足" % ("✅" if fed_ok else "❌"))
    ok &= fed_ok

    print("\n" + "=" * 70)
    print("%s  %s" % ("✅ PASS" if ok else "❌ FAIL", KEY_NOUN))
    print("=" * 70)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
