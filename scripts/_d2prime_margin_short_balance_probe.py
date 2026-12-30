# -*- coding: utf-8 -*-
"""D2′ 判据（**只读 · 双向 · 含喂靶对照**）。

对象 = `docs/backlog-master-20260917.md` 行 2158（`D2′`）／别名 `97`（行 2429）。
本行原描述的缺陷 = 「`margin_trading` 融券余额被伪造成 0.0（不是缺值，是假值 ⇒
`is None` 守卫抓不住）」——`short_balance` 09-02→09-15 恰好 10 天全 0.0，
`total_balance` 同 10 天全 NULL。

★ `97` 那一行记的「存量侧（旧伪造 0.0 行）**未核**」= 本脚本要填的那个洞。
三态：
 ① **无假值**：`short_balance` / `total_balance` 里 `== 0.0` 的行数**全 = 0**。
 ② **无伪装缺值**：两列非空数 == 总行数（⛔ 不是「用 0 占位」）。
 ③ **喂靶（反向）**：把已知坏样本（10 天全 0.0）喂给同一个纯函数 ⇒ 必须变红。

⚠ 本脚本**只读**（DB 以 `mode=ro` 打开）。退出码 0 = 全过。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
COLS = ("short_balance", "total_balance")
KEY_NOUN = "D2′"


def verdict(counts: dict) -> tuple[bool, list[str]]:
    """纯函数（**为了喂靶**）：counts = {col: (总行数, 非空数, ==0.0 数)}。"""
    msgs, ok = [], True
    for c, (n, notnull, zero) in counts.items():
        if notnull != n:
            ok = False
            msgs.append("⛔ %s 有 %d 行是 NULL ⇒ 缺值被伪装" % (c, n - notnull))
        if zero > 0:
            ok = False
            msgs.append("⛔ %s 有 %d 行 = 0.0 ⇒ 伪造占位仍在" % (c, zero))
    return ok, msgs


def main() -> int:
    print("=" * 70)
    print("%s 判据：margin_trading 融券余额是否仍有伪造 0.0 / 伪装缺值" % KEY_NOUN)
    print("=" * 70)

    con = sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    try:
        cur = con.cursor()
        counts = {}
        for c in COLS:
            cur.execute("SELECT COUNT(*), COUNT(%s), SUM(CASE WHEN %s=0.0 THEN 1 ELSE 0 END) "
                        "FROM margin_trading" % (c, c))
            n, notnull, zero = cur.fetchone()
            counts[c] = (n, notnull, zero or 0)
    finally:
        con.close()

    print("\n① ② 只读实测（%s）" % DB.as_posix())
    for c, (n, notnull, zero) in counts.items():
        print("   %-14s 总=%-6d 非空=%-6d ==0.0=%d" % (c, n, notnull, zero))
    ok, msgs = verdict(counts)
    for m in msgs:
        print("   " + m)
    print("   %s ① 无假值 · ② 无伪装缺值" % ("✅" if ok else "❌"))

    # ③ 喂靶：已知坏样本 —— 09-02~09-15 十天全 0.0 + total_balance 全 NULL
    bad = {"short_balance": (2610, 2610, 10), "total_balance": (2610, 2600, 0)}
    bad_ok, bad_msgs = verdict(bad)
    print("\n③ 喂靶（反向）：注入已知坏样本 short_balance==0.0 × 10 天 + total_balance NULL × 10 天")
    for m in bad_msgs:
        print("   " + m)
    fed_ok = not bad_ok
    print("   %s 坏样本被拒 ⇒ ①② 非空满足" % ("✅" if fed_ok else "❌"))

    good = ok and fed_ok
    print("\n" + "=" * 70)
    print("%s  %s" % ("✅ PASS" if good else "❌ FAIL", KEY_NOUN))
    print("=" * 70)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
