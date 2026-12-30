# -*- coding: utf-8 -*-
"""探针：`tests/test_no_import_time_db_writes.py` 的检测器**会不会把非 DB 的东西判成 DB 写**？

⭐ 出身：2026-10-02 轮 104。它先前住在 `logs/tmp/_r104_fp_probe.py`
   —— ⚠ **而 `logs/tmp/` 被 gitignore** ⇒ 那条「复现命令」只对我一个人有效
   （旧教训 `work-style-ignored-is-not-persisted`：ignored 的文件可以**落盘成功后**消失）
   ⇒ ⭐ 所以提升为跟踪件（⚠ 提升时**改了 1 行**：`sys.path` 的层级
   —— 原文件假设自己住在 `logs/tmp/`（`parents[2]` = 仓根），搬到 `scripts/` 后同一句话会指向**用户目录**
   ⇒ 那正是本仓 `work-style-counting-guard-must-assert-its-floor` 里那次「ROOT 搬家 ⇒ 分母静默塌成 0」）。

## 实测到的两件事（2026-10-02，FinAgent 仓）
 ① **只读**脚本（`sqlite3.connect("file:...?mode=ro", uri=True)` + `pd.read_sql_query`）**不**判红 ✓
    ⇒ 那次红**不是**「漏放真写」，是**假红**。
 ② ⭐ 模块级的 **pandas `df.rename(...)` / `df.drop(...)`** 被判红
    —— 因为判据看的是**方法名的字面**（`WRITE_METHODS` 含 `rename`/`drop`，
    且第三支 `name in ("commit","vacuum","drop","rename")` 直接命中）
    ⚠ 属性名要**逐字相等**才命中 ⇒ `drop_duplicates` **不**命中（同一类里只撞上一半）。

⚠ 本探针**只读**：⛔ 不写任何库 · ⛔ 不改那道闸 · 它只**把样本喂给那道闸自己的检测函数**。
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # ⚠ 本文件住在 scripts/ ⇒ 上级 = 仓根
assert (ROOT / "tests" / "test_no_import_time_db_writes.py").exists(), (
    "⚠ 找不到那个测试模块 ⇒ 本探针的分母是空的 ⇒ 拒绝静默通过：%s" % ROOT)

sys.path.insert(0, str(ROOT / "tests"))

import test_no_import_time_db_writes as G  # noqa: E402

SAMPLES = {
    "已知坏（闸自己已喂过的那类：模块级 DELETE）":
        'import sqlite3\nc = sqlite3.connect("x.db")\nc.execute("DELETE FROM t")\n',
    "只读连接 + read_sql_query（⛔ 与 DB 写无关）":
        'import sqlite3, pandas as pd\n'
        'con = sqlite3.connect("file:x.db?mode=ro", uri=True)\n'
        'df = pd.read_sql_query("SELECT a FROM t", con)\ncon.close()\n',
    "pandas DataFrame.rename（⛔ 与 DB 无关）":
        'import pandas as pd\nd = pd.DataFrame()\n'
        'd = d.rename(columns={"a": "b"})\n',
    "pandas DataFrame.drop（⛔ 与 DB 无关）":
        'import pandas as pd\nd = pd.DataFrame()\nd = d.drop(columns=["a"])\n',
    "pandas DataFrame.drop_duplicates（对照：属性名不相等）":
        'import pandas as pd\nd = pd.DataFrame()\nd = d.drop_duplicates(subset=["a"])\n',
}


def main() -> int:
    print("%-50s %-6s %s" % ("样本", "判红", "命中的写法"))
    print("-" * 90)
    red = {}
    for name, src in SAMPLES.items():
        tree = ast.parse(src)
        hits = G._module_level_writes(tree)
        flagged = bool(hits) and not G._has_main_guard(tree)
        red[name] = flagged
        print("%-50s %-6s %s" % (name, "是" if flagged else "否",
                                 " · ".join("%s(第%d行)" % (w, ln) for ln, w in hits) or "—"))

    # ── 下界断言（⚠ 否则本探针的分母塌了也全绿）─────────────────────────
    assert sum(red.values()) >= 3, "⚠ 只有 %d 个样本判红 ⇒ 检测器可能已改 ⇒ 本探针的结论过期" % sum(red.values())
    assert red["已知坏（闸自己已喂过的那类：模块级 DELETE）"], (
        "⚠ 连已知坏样本都不判红 ⇒ 是检测器坏了，⛔ 不是「假阳性」这条结论成立")
    assert not red["只读连接 + read_sql_query（⛔ 与 DB 写无关）"], (
        "⚠ 只读样本被判红 ⇒ ⛔ 本探针的「假红不是漏放真写」这句前提不成立")
    print()
    print("⚠ 读法：第 2 行（只读）**不应**判红，第 3/4 行（pandas）也**不应** —— 它们都不是 DB 写。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
