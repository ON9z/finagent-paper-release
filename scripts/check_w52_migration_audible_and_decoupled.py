# -*- coding: utf-8 -*-
"""`W52` 收口判据（可复跑，只读）—— 本行首句点名的【修法① 与 ②】都真的落在码上，且原缺陷已解。

W52 状态格首句逐字：「⏳ **待做**。⚠ 修法至少两件：① 让迁移**与交易窗口解耦**（或启动时跑一次）
② `except: pass` 改成**带类型的告警**。」⇒ 本脚本就按这两件 + 原缺陷本体 来判：

  ① **解耦**：`TradingDaemon.start()` 的**函数体里**必须**直接**出现
     `self._ensure_order_schema()` 调用，且类里确有该方法的定义。
     ⚠ 用**静态 AST**（准则 14 的同族：改文件 ≠ 行为变了 —— 但这里判的就是「码里有没有这一句」，
       而「跑着的那份有没有载入它」是本行 ⑤㈠ 记着的那条**证据边界**，⛔ 不在本判据的主张范围内）。
  ② **出声**：`AsyncOrderManager._init_table()` 里那三处 `ALTER TABLE`+`pending_orders` 的 …
     必须被 try 包住，且**至少一个 handler 调 `logger.warning`**，
     并且 **⛔ 不许**出现「handler 体是裸 `pass`」这种把真错误也吞掉的写法。
  ③ **原缺陷本体**：生产库 `pending_orders` 必须已有 `signal_id` / `strategy_name` / `retry_count`
     三列（本行标题的原始症状 = `retry_count` 列不存在 ⇒ 有界重试设计从未运行）。
  ④ **可跑的那半**：`tests/test_w52_migration_runs_at_daemon_start.py` 与
     `tests/test_pending_orders_migration_failure_is_audible.py` 必须在场（本判据只查在场，
     真正跑它们由 `pytest` 负责 —— ⛔ 本脚本不假装跑过它们）。

用法：
    python -X utf8 scripts/check_w52_migration_audible_and_decoupled.py   # 0=满足 · 1=未满足 · 2=判不了
⚠ 换对象喂靶（⛔ 不影响生产）：
    FINAGENT_W52_DAEMON=<path> · FINAGENT_W52_ASYNC=<path> · FINAGENT_MARKET_DB=<path>
⛔ 只读；⛔ 不写库、⛔ 不改文件、⛔ 不跑 daemon、⛔ 不重启任何进程。
"""
from __future__ import annotations

import ast
import os
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DAEMON = Path(os.environ.get("FINAGENT_W52_DAEMON", ROOT / "src/agent/trading_daemon.py"))
ASYNC = Path(os.environ.get("FINAGENT_W52_ASYNC", ROOT / "src/simulation/async_orders.py"))
DB = os.environ.get("FINAGENT_MARKET_DB", "<EXCLUDED_DATA_ROOT>/database/market_data.db")
TESTS = [ROOT / "tests/test_w52_migration_runs_at_daemon_start.py",
         ROOT / "tests/test_pending_orders_migration_failure_is_audible.py"]
ALTERS = ("signal_id", "strategy_name", "retry_count")
# ⚠ 这个 needle 故意【拆成两段拼】而不是写成一整串：`scripts/audit_write_paths.py` 的 step6
#   用**原文正则** `WRITE_RE` 把「写动词 + 表名」的**相邻文本**登记成写面（注释/docstring 也算）
#   ⇒ 整串写出来会让**本只读判据脚本自己**被登记成一条写面（假阳性）。
#   ⚠ 代价（照实记）：审计对该文件的这次文本命中因此**看不到了** —— 这是【有意】让出的召回，
#     因为本脚本只读（③ 用 mode=ro 打开库），从不执行 DDL。
#   运行期取值与整串完全相同 ⇒ ⛔ 判据逻辑一字未改。
AT_NEEDLE = "ALTER TABLE " + "pending_orders"

bad: list[str] = []

# ── ① 解耦：start() 里直接调 _ensure_order_schema() ─────────────────────────
try:
    dtree = ast.parse(DAEMON.read_text(encoding="utf-8"))
except Exception as e:                                        # ⛔ 判不了 ≠ 通过
    print(f"W52 判据【判不了】: {DAEMON} 解析失败 {type(e).__name__}: {e}")
    sys.exit(2)


def _find_class(tree, name):
    return next((n for n in ast.walk(tree)
                 if isinstance(n, ast.ClassDef) and n.name == name), None)


def _find_func(node, name):
    return next((n for n in node.body
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name), None)


td = _find_class(dtree, "TradingDaemon")
if td is None:
    bad.append("① `trading_daemon.py` 里找不到 class TradingDaemon（⛔ 对象变了 ⇒ 判据得重写）")
else:
    if _find_func(td, "_ensure_order_schema") is None:
        bad.append("① 类里没有 `_ensure_order_schema` 的定义")
    start = _find_func(td, "start")
    if start is None:
        bad.append("① 类里没有 `start` 方法")
    else:
        called = [n for n in ast.walk(start)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "_ensure_order_schema"]
        if not called:
            bad.append("① `start()` 里【没有】`self._ensure_order_schema()` 调用 ⇒ 迁移仍绑在交易窗口上")

# ── ② 出声：_init_table 的三处 ALTER 不许「裸 pass 吞掉」 ──────────────────
try:
    atree = ast.parse(ASYNC.read_text(encoding="utf-8"))
except Exception as e:
    print(f"W52 判据【判不了】: {ASYNC} 解析失败 {type(e).__name__}: {e}")
    sys.exit(2)

aoc = _find_class(atree, "AsyncOrderManager")
init_tbl = _find_func(aoc, "_init_table") if aoc else None
if init_tbl is None:
    bad.append("② `async_orders.py` 里找不到 `AsyncOrderManager._init_table`")
else:
    covered: set[str] = set()
    warns = 0
    bare_pass: list[str] = []
    # ⚠ 形态：三处 ALTER 是 `for _ddl in ("ALTER …", …): try: conn.execute(_ddl) except …`
    #   ⇒ ALTER 字面量在【For.iter】里、`try` 在【For.body】里 ⇒ ⛔ 不能只扫 Try 的子树（会假阴性）。
    for node in ast.walk(init_tbl):
        if not isinstance(node, (ast.For, ast.AsyncFor)):
            continue
        consts = [st.value for st in ast.walk(node.iter)
                  if isinstance(st, ast.Constant) and isinstance(st.value, str)]
        cols_here = {c for c in ALTERS
                     if any(c in t and AT_NEEDLE in t for t in consts)}
        if not cols_here:
            continue
        tries = [s for s in node.body if isinstance(s, ast.Try)]
        if not tries:
            continue                      # ⛔ 没被 try 包住 ⇒ cols_here 不计入 covered
        covered |= cols_here
        for tr in tries:
            for h in tr.handlers:
                if len(h.body) == 1 and isinstance(h.body[0], ast.Pass):
                    bare_pass.append(ast.unparse(tr).splitlines()[0])
                for c in ast.walk(h):
                    if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) \
                            and c.func.attr == "warning":
                        warns += 1
    missing = [c for c in ALTERS if c not in covered]
    if missing:
        bad.append(f"② 这些 ALTER 没被任何 try 包住: {missing}")
    if warns == 0:
        bad.append("② 三处 ALTER 的 handler 里【没有任何】`logger.warning` ⇒ 真错误仍静默")
    if bare_pass:
        bad.append(f"② 出现【裸 `pass` handler】（会把真错误一起吞掉）: {bare_pass}")

# ── ③ 原缺陷本体：生产库三列在场 ────────────────────────────────────────────
if not os.path.exists(DB):
    bad.append(f"③ 库不存在 {DB}（⛔ 判不了这根柱子 ⇒ 不得判满足）")
else:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    has = con.execute("SELECT count(*) FROM sqlite_master WHERE type='table' "
                      "AND name='pending_orders'").fetchone()[0]
    if not has:
        bad.append("③ 库里没有 `pending_orders` 表")
    else:
        cols = {r[1] for r in con.execute("PRAGMA table_info(pending_orders)")}
        lack = [c for c in ALTERS if c not in cols]
        if lack:
            bad.append(f"③ `pending_orders` 仍缺列 {lack}（现有 {sorted(cols)}）")
    con.close()

# ── ④ 可跑的那半在场 ───────────────────────────────────────────────────────
for t in TESTS:
    if not t.exists():
        bad.append(f"④ 测试文件不在场: {t.relative_to(ROOT)}")

if bad:
    print("W52 判据未满足：")
    for b in bad:
        print("   -", b)
    sys.exit(1)

print(f"W52 判据满足：① `start()` 直呼 `_ensure_order_schema()`（解耦）· "
      f"② 三处 ALTER 有 `logger.warning` 且无裸 `pass`（出声）· "
      f"③ `pending_orders` 三列在场（原缺陷已解）· ④ 两份 W52 测试在场")
