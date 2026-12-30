# -*- coding: utf-8 -*-
"""`get_daily_by_date` 的**截断默认值**不许被静默依赖（账本 `#100`）。

## 缺陷（一手复核，2026-09-26）

`src/data/storage/repositories.py::get_daily_by_date(self, d, limit=5000)` 的实现体是
`select(StockDaily).where(date == d).limit(limit)` —— **无 `ORDER BY`**。
⭐ 实测（我自己的只读查询）：

```
交易日数 = 2608 · >5000 行的天数 = 1002（38.4%）
最大的三天 = 2026-09-22:7078 · 09-23:7075 · 09-21:7072
```

⇒ **不传 `limit` 调它，就会返回 5000 行、静默丢掉约 2000 行**（≈29%）。

## ⚠ 本条是**预防闸**，⛔ 不是缺陷闸 —— 而且它的「空转」必须说清楚

**生产消费者 = 0**（我复算：全仓只有定义处 + `scripts/_selfproof_fix96.py` 那处
**阴性对照**，其 docstring 逐字「**坏版本**」，且只读）
⇒ ⭐ **今天这个闸不会红，因为它要保护的东西今天没人用。**
⚠ 那是**「还没触发」**，⛔ 不是**「没有缺陷」** —— 本仓已有同型先例
（`tests/test_limitup_ths_pagination_guard.py` 的 docstring 逐字写了同一句话）。
⇒ 所以本文件把**危险是活的**这件事单独断言出来（见 ②），⛔ 不让「零消费者」把整条读空。

## ⛔ 两条**会假绿**的判据，本文件刻意不用（取证分片点名的）

1. 「调两次、比对结果集一致」—— SQLite 同库执行计划稳定 ⇒ **虽存在非确定性它仍然绿**。
2. 「断言 `len > 0`」或「断言 `limit` 形参存在」—— ⭐ **恒真**。

⚠ 并记一条：**只加 `ORDER BY` 不等于修复** —— 那只是把「**非确定地丢**」换成
「**确定地丢同样的 ~2000 行**」。两者都要治才叫修好。
"""
from __future__ import annotations

import ast
import pathlib
import sqlite3

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO_SRC = ROOT / "src" / "data" / "storage" / "repositories.py"
DB = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# ⚠ 已知的合法例外：那处是 #96 的**阴性对照/已知坏样本**，其 docstring 逐字「坏版本」，
#   且**只读**。⛔ 它不是生产消费者。（⭐ 措辞必须带修饰语 —— 分数「调用点 1 / 生产 0」。）
KNOWN_NON_PROD = {("scripts/_selfproof_fix96.py", "_old_df_from_stock_daily")}


def _callers() -> list[tuple[str, int, str, bool]]:
    """全仓扫 `get_daily_by_date` 的调用点 ⇒ [(相对路径, 行号, 所属函数, 是否显式传 limit)]。

    ⚠ 用 AST 而⛔ 不用正则 —— 本仓教训：grep 命中可能是注释/docstring/报告文本。
    """
    out: list[tuple[str, int, str, bool]] = []
    for p in sorted(ROOT.rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith((".git/", "logs/")) or rel.startswith("tests/"):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for n in ast.walk(fn):
                if not isinstance(n, ast.Call):
                    continue
                f = n.func
                name = f.attr if isinstance(f, ast.Attribute) else (
                    f.id if isinstance(f, ast.Name) else None)
                if name != "get_daily_by_date":
                    continue
                explicit = any(k.arg == "limit" for k in n.keywords)
                out.append((rel, n.lineno, fn.name, explicit))
    return out


# ── ① ⭐ 主判据：任何调用点都必须**显式传 limit**（⛔ 不许吃那个 5000 默认）────
def test_no_caller_relies_on_the_truncating_default():
    bad = [(r, l, f) for r, l, f, explicit in _callers()
           if not explicit and (r, f) not in KNOWN_NON_PROD]
    assert not bad, (
        "⛔ 有调用点依赖 get_daily_by_date 的 limit=5000 默认值 ⇒ 会静默截断市场。\n"
        "   ⚠ 要按业务需要显式传 limit（或改用 get_daily_qfq_by_date / 分页）。\n"
        "   命中：%r" % bad)


# ── ② ⭐⭐ 让「危险是活的」可见 —— ⛔ 防止本文件被当成空转 ────────────────
def test_the_hazard_is_live_not_imaginary():
    """⭐ 本闸今天不红是因为**没人用**，⛔ 不是因为**没危险**。

    这条断言「**存在 >5000 行的交易日**」⇒ ⭐ 只要有新调用点不传 limit，后果就是真丢数据。
    ⚠ 该断言需要库 ⇒ 库不在时 skip（⛔ 不伪绿）。
    """
    if not DB.exists():
        pytest.skip("库不在（%s）—— ⛔ 不伪绿，如实 skip" % DB)
    c = sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    try:
        # ⚠ 用 `MAX(date)` + 数那一天，⛔ **不用** `GROUP BY date HAVING COUNT(*)>5000`：
        #   两者同义，但 GROUP BY 要扫 11.6M 行、而这个是索引点查。
        #   ⭐ 我实测后者 **0.0s**（前者在并发重进程下慢得多——⚠ 那次 58s 是**争用**不是本测）。
        mx = c.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()
        n = 0 if not mx or not mx[0] else c.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0", (mx[0],)).fetchone()[0]
    finally:
        c.close()
    assert n > 5000, (
        "⚠ 最近交易日 %r 只有 %d 行（≤5000）⇒ 本闸的**前提**暂不成立。\n"
        "   ⛔ 若这是真的（例如库被裁过），请复核本文件的判据是否还有意义 —— "
        "⛔ 别把它当成「缺陷已消失」。" % (mx[0] if mx else None, n))


# ── ③ ⭐ 方法自己的 docstring 必须**继续**警告（⛔ 别把警告删掉）──────────
def test_the_method_still_carries_its_warning():
    """⚠ 它 docstring 里逐字有「不要用它做估值/市值类筛选（#96）」那类警告。

    ⇒ ⭐ 本闸的定位与该警告一致：**保留方法 + 限用**（⛔ 不是要求删掉它）。
    """
    txt = REPO_SRC.read_text(encoding="utf-8")
    i = txt.find("def get_daily_by_date")
    assert i > 0, "⛔ 找不到 get_daily_by_date（改名了？复核本文件）"
    seg = txt[i:i + 1400]
    assert "#96" in seg or "不要用" in seg, (
        "⛔ 那条警告不见了 —— 它是本方法『保留但限用』这个决定的一部分")


# ── ④ ⚠ 判据自证：枚举器**真的**找得到定义处与那个已知例外 ────────────────
def test_the_enumerator_actually_works():
    """⭐ 没有这条，① 的绿可能只是「枚举器什么都没找到」⇒ 假绿。

    ⚠ 我在这里显式断言「它至少找得到那处**已知例外**」——
    那证明枚举器**看得见**这类调用；⛔ 若哪天它返回空，① 就变成恒真了。
    """
    hits = _callers()
    files = {r for r, _, _, _ in hits}
    assert "scripts/_selfproof_fix96.py" in files, (
        "⛔ 枚举器连已知的那处都找不到 ⇒ 它坏了 ⇒ ① 的绿没有意义。实得：%r" % sorted(files))
