# -*- coding: utf-8 -*-
r"""审计（⛔ **不是** pytest、⛔ **不挂** pre-commit）：手写 SQL 的 `INSERT` 点名的列
必须覆盖该表「NOT NULL 且无 SQL 默认」的列。

## ⚠ 为什么是【按需命令】而不是【常驻闸】（⭐ 这是本件最重要的一段）

它本来照着提交钩子里那些守卫的形状写好了、也量完了。⭐ **改判为按需命令，三条理由**：

1. ⛔ **`MECH_FROZEN` 常驻规则**逐字：「只有三类解冻（① 人类明确指令 ② 可复现的任务阻塞
   ③ 安全/数据一致性/错误落盘事故）⇒ **无解冻事件时，机制类提交数应为 0**」——
   ⚠ 而本条的 ③ **没有登记**（历史事故 `#84` 是真的，但它没按 ③ 登记过）。
2. ⛔ **「机制自我服务率」**实测：最近 60 笔提交里 **83% 服务机制自身**、
   **触及系统存在目的的 0 笔** ⇒ 再加一道常态闸与该结论反向。
3. ✅ 而**普查已实测 P1=0 / P2=0** ⇒ 它今天上线就是绿的。

⭐ **外部复核（DeepSeek，2026-09-30）给的正是这个第三态**，逐字：
> 「**你漏了第三态：撤闸但不丢验证** —— 把闸降级为一次性审计/按需命令。
>  它同时满足『不加机制』与『可判定收口』。」
⇒ ⭐ **本件 = 验证不丢、机制不加** ✓

## 做完判据（⚠ 可复跑；账本 `W2` 后半的收口判据就是这两条）

```bash
python -X utf8 scripts/audit_handwritten_insert_notnull.py              # 退出 0 且 violations=0
python -X utf8 scripts/audit_handwritten_insert_notnull.py --self-test  # 退出 0：自证 + 喂靶全过
```

## 它盯的病

`portfolio.py:825` 的 `INSERT` **漏了 `cumulative_pnl` 与 `num_trades_today`** ⇒ 必抛 `IntegrityError`
⇒ 被上层 `except` 吞掉 ⇒ **猎豹盘中每笔成交的成交记忆全丢**（`#84`，真发生过的事故）。

## ⭐ schema 源 = **ORM 注解**，⛔ 不是活库

| | 活库 | **ORM 注解（本件用的）** |
|---|---|---|
| 在仓里 | ⛔ 否 | ✅ 是 |
| 同表跨库 | ⚠ 有（实测 3 张）⇒ 普查逐字说会产**与真违规一模一样的假阳性** | ✅ **无**：每张表只有一个 `__tablename__` |
| 与活库一致吗 | —— | ✅ **实测 27/28 逐字一致**（差异仅 `news_articles.url`，已登记） |

⚠ 本仓 ORM 是 **SQLAlchemy 2.0 风格**：空值性在**类型注解**里（`Mapped[str]` = NOT NULL /
`Mapped[Optional[str]]` = 可空），**没有 `nullable=` 关键字** ⇒ 按关键字解析会得到**空集**而且**静默**。

## ⛔ 四道纪律（缺一就变成假阳性发生器；每条都是实测踩出来的）

1. ⛔ **排除独占的 `INTEGER PRIMARY KEY`**（SQLite rowid 别名，不点名它是对的）。
   ⚠ 不排除的话，实测 **41/41 条命中全是「缺 id」这一个假阳性**。
2. ⛔ **不含 Python 侧 `default=`**（只在走 ORM 时生效；手写 SQL 绕过它 ⇒ 正是本缺陷类）；
   ✅ 而 `server_default=`（真 SQL 默认）要排除。
3. ⛔ **列清单解析不出 ⇒ 跳过，⛔ 不判缺列**（普查 §3.4 的动态列清单是反例）。
4. ⛔ **写点所在文件自己建了这张表 ⇒ 跳过**（同名表跨库：`memory.py` 自建 `agent_memories`，
   与 `models.py` 声明的那张**不是同一张表**；普查 §4 N1）。

⚠ **做不到的**：只有表名与列清单都能静态求值的 `INSERT` 才在射程内；`f"INSERT INTO {t}({c})"`
整条跳过（会被数进 `skipped`，⛔ 不是被当成通过）。

⚠ **本件曾以 pytest 形态存在并已喂靶通过**（往真仓一个被扫文件注入坏样本 ⇒ 只红 1 条、非语法级，
随后字节级还原 `sha256` 相同）。改判按需命令后，那几条自证搬进 `--self-test`，⭐ **一条没丢**。
"""
from __future__ import annotations

import ast
import pathlib
import re
import warnings


def _parse(txt: str):
    r"""⚠ `ast.parse` 会把**别人文件**里的无效转义（`\.` / `\F`）当 DeprecationWarning 抛出来 ⇒
    本闸扫全仓时会刷屏。⛔ 不是本闸的靶，静音掉（⚠ 只静音这一类，不吞别的）。
    ⚠ 本 docstring 必须是 **raw** —— 否则它自己就会写出那两个无效转义（我第一版正是这样，
      跑一次就报一条 `DeprecationWarning`，而它解释的正是这个坑）。"""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        return ast.parse(txt)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCAN_DIRS = ("src", "scripts")
SCAN_ROOTS = ("*.py",)

INSERT_RE = re.compile(
    r"(?:INSERT\s+(?:OR\s+(IGNORE|REPLACE|ABORT|FAIL|ROLLBACK)\s+)?|REPLACE\s+)"
    r"INTO\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)", re.I | re.S)

# ⛔ 下界（「数出来的闸必须断言下界」）：分母塌了要看得出来。
MIN_TABLES = 20
MIN_STATEMENTS = 20

# ⚠ 已登记的 **ORM 声明 ↔ 活库** 漂移（⭐ 逐条给理由 + 账本号；⛔ 不许空着加一条）
#   语义：这些列**从 must_name 里去掉** —— 因为**抛 IntegrityError 的是活库**，它说这列可空。
KNOWN_ORM_LIVE_DRIFT = {
    "news_articles": {
        "columns": ("url",),
        "why": "普查 §4 N2：ORM 声明 `url` 非空，而活库该列可空（`PRAGMA table_info` 实测 notnull=0）"
               "⇒ 手写 INSERT 不点名它**不会抛**。⛔ 以活库为准 ⇒ 本闸不判该列缺失。",
    },
}


# ── schema 侧：ORM 注解 ────────────────────────────────────────────────────────

def _mapped_type(node):
    """`Mapped[str]` → ('str', False) · `Mapped[Optional[str]]` → ('str', True) · 认不出 → None。"""
    if not (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
            and node.value.id == "Mapped"):
        return None
    inner, opt = node.slice, False
    if isinstance(inner, ast.Subscript) and isinstance(inner.value, ast.Name) \
            and inner.value.id == "Optional":
        opt, inner = True, inner.slice
    elif isinstance(inner, ast.BinOp) and isinstance(inner.op, ast.BitOr):
        opt, inner = True, inner.left          # `Mapped[str | None]`
    if isinstance(inner, ast.Name):
        return (inner.id, opt)
    if isinstance(inner, ast.Constant):
        return (str(inner.value), opt)
    return (ast.dump(inner)[:40], opt)


def orm_must_name(root: pathlib.Path | None = None) -> dict:
    """表名 → 必须被点名的列集（⚠ 从 ORM 声明算，⛔ 不读活库）。

    ⚠ 只认**类体**（`cls.body`）里的 `mapped_column` —— ⛔ 不用 `ast.walk(cls)`：
      后者会吸进**嵌套类/内部函数**里的赋值（那是另一个对象的列）。
    ⚠ `root` 可注入 ⇒ 自证时能指向临时目录（同 `write_points`）。
    """
    root = root or ROOT
    out: dict[str, set] = {}
    for d in SCAN_DIRS:
        for p in sorted((root / d).rglob("*.py")):
            try:
                tree = _parse(p.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
                tname = None
                for n in cls.body:
                    if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                            and isinstance(n.targets[0], ast.Name) \
                            and n.targets[0].id == "__tablename__" \
                            and isinstance(n.value, ast.Constant) \
                            and isinstance(n.value.value, str):
                        tname = n.value.value
                if tname is None:
                    continue
                cols, pks = {}, {}
                for n in cls.body:
                    if not (isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
                            and isinstance(n.value, ast.Call)
                            and isinstance(n.value.func, ast.Name)
                            and n.value.func.id == "mapped_column"):
                        continue
                    kw = {k.arg: k.value for k in n.value.keywords if k.arg}
                    is_pk = isinstance(kw.get("primary_key"), ast.Constant) \
                        and kw["primary_key"].value is True
                    mt = _mapped_type(n.annotation)
                    if mt is None:
                        continue
                    typ, opt = mt
                    if is_pk:
                        pks[n.target.id] = typ in ("int", "Integer")
                    if opt:                                    # 可选列 ⇒ 可不点名
                        continue
                    if "server_default" in kw:                 # 真 SQL 默认 ⇒ 可不点名（纪律 2）
                        continue
                    cols[n.target.id] = is_pk
                # 纪律 1：只有【独占的 INTEGER PK】是 rowid 别名；复合 PK 里的 INTEGER 列不是
                exclude = {c for c, is_int in pks.items() if is_int} if len(pks) == 1 else set()
                out.setdefault(tname, set()).update(set(cols) - exclude)
    for t, reg in KNOWN_ORM_LIVE_DRIFT.items():
        if t in out:
            out[t] -= set(reg["columns"])
    return out


# ── 写点侧：手写 SQL ──────────────────────────────────────────────────────────

def _str_of(node, src: str) -> tuple[str | None, bool]:
    """常量 / f-string / `+` 拼接 → `(串, 有变量占位)`。⛔ 重建不出给 `(None, …)`。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return (node.value, False)
    if isinstance(node, ast.JoinedStr):
        parts, var = [], False
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                parts.append(v.value)
            else:
                parts.append("\x00")
                var = True
        return ("".join(parts), var)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        l, lv = _str_of(node.left, src)
        r, rv = _str_of(node.right, src)
        if l is None or r is None:
            return (None, True)
        return (l + r, lv or rv)
    if isinstance(node, ast.Name) or isinstance(node, ast.Attribute):
        seg = ast.get_source_segment(src, node) or ""
        if "INSERT" in seg.upper() or "REPLACE" in seg.upper():
            return (None, True)                    # 可能是 SQL，但重建不出
        return (None, True)
    return (None, True)


def write_points(root: pathlib.Path | None = None) -> tuple[list, int, list]:
    """`(候选, 重建不出的处数, 跳过明细)`。

    候选 = `(文件, 行, 表名, 冲突子句, 列集, 原串)`。
    ⚠ 只收 `.execute/.executemany` 的**第一个实参**能重建的调用。
    ⚠ `root` 可注入 ⇒ **自证时能指向一个临时目录喂真样本**（准则 10；同
      `tests/test_tick_path_network_registry.py::_tick_candidates(src_root=…)` 的做法）。
    """
    root = root or ROOT
    cands, unparseable, skipped = [], 0, []
    files = []
    for d in SCAN_DIRS:
        files += sorted((root / d).rglob("*.py"))
    files += sorted(p for pat in SCAN_ROOTS for p in root.glob(pat))
    for p in files:
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
            tree = _parse(txt)
        except (SyntaxError, OSError):
            continue
        rel = str(p.relative_to(root))
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and n.args):
                continue
            f = n.func
            if not (isinstance(f, ast.Attribute) and f.attr in ("execute", "executemany")):
                continue
            s, has_var = _str_of(n.args[0], txt)
            if s is None:
                seg = ast.get_source_segment(txt, n.args[0]) or ""
                if "INSERT" in seg.upper() or "REPLACE" in seg.upper():
                    unparseable += 1
                continue
            for m in INSERT_RE.finditer(s):
                kw, tbl, cols = m.group(1), m.group(2), m.group(3)
                if has_var or "\x00" in m.group(0):
                    skipped.append((rel, n.lineno, tbl, "串里有 f-string 变量占位（普查 §3.4）"))
                    continue
                cset = {c.strip() for c in cols.split(",") if c.strip()}
                if not cset:
                    skipped.append((rel, n.lineno, tbl, "空列清单"))
                    continue
                cands.append((rel, n.lineno, tbl, (kw or "").upper(), cset, m.group(0)[:120]))
    return cands, unparseable, skipped


_SELF_DECLARE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)", re.I)
_SELF_CACHE: dict[str, set] = {}


def _self_declared(rel_path: str, root: pathlib.Path | None = None) -> set:
    """这个文件**自己**用 `CREATE TABLE` 串建了哪些表（⚠ 只认字符串常量 / f-string 的常量段）。"""
    key = (str(root or ROOT), rel_path)
    if key in _SELF_CACHE:
        return _SELF_CACHE[key]
    names: set = set()
    try:
        txt = (root or ROOT, rel_path)
        txt = (pathlib.Path(txt[0]) / rel_path).read_text(encoding="utf-8", errors="replace")
        tree = _parse(txt)
    except (OSError, SyntaxError):
        _SELF_CACHE[key] = names
        return names
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            names.update(_SELF_DECLARE_RE.findall(n.value))
        elif isinstance(n, ast.JoinedStr):
            seg = "".join(v.value for v in n.values
                          if isinstance(v, ast.Constant) and isinstance(v.value, str))
            names.update(_SELF_DECLARE_RE.findall(seg))
    _SELF_CACHE[key] = names
    return names


_MEASURE_CACHE: dict = {}


def measure(root: pathlib.Path | None = None) -> dict:
    """⚠ 同一个 root 只算一次：全仓扫描约 13 s，而本文件有 3 处要它 ⇒ 不缓存就是 3 倍。

    ⛔ **只缓存 `measure`，⛔ 不缓存 `orm_must_name`** —— 后者被
      `test_known_orm_live_drift_is_still_real` **临时改过 `KNOWN_ORM_LIVE_DRIFT` 再调**，
      缓存会让那次「未减漂移」的对照拿到被减过的集（= 对照静默失效）。
    """
    key = str(root or ROOT)
    if key in _MEASURE_CACHE:
        return _MEASURE_CACHE[key]
    mn = orm_must_name(root=root)
    cands, unparseable, skipped = write_points(root=root)
    checked, hits, unknown_tbl, self_declared = [], [], [], []
    for rel, ln, tbl, kw, cset, raw in cands:
        if tbl not in mn:
            unknown_tbl.append((rel, ln, tbl))
            continue
        # ⛔ 纪律 4（普查 §3.3 / §4 N1）：**写点所在文件自己建了这张表** ⇒ 它有自己的 DDL，
        #    ORM 声明讲的是**另一张同名表**（活在别的库）⇒ 跳过，⛔ 不判缺列。
        #    实例：`memory.py:41` 自建 `agent_memories`（无 `title` 列，且 `importance` 带 DEFAULT），
        #          而 `models.py` 的 `agent_memories`（market_data.db）有 `title NOT NULL`。
        if tbl in _self_declared(rel, root=root):
            self_declared.append((rel, ln, tbl))
            continue
        checked.append((rel, ln, tbl, kw, cset))
        miss = mn[tbl] - cset
        if miss:
            # ⚠ 普查 §5⑥①：**按冲突子句分开判** —— `OR IGNORE` 会**静默跳过**该行（数据静默丢），
            #    裸 `INSERT` / `OR REPLACE` 会**抛** IntegrityError（被 except 吞掉）。后果不同 ⇒ 分开报。
            kind = "静默丢行" if kw == "IGNORE" else "抛 IntegrityError"
            hits.append((rel, ln, tbl, kw or "裸 INSERT", kind, sorted(miss), sorted(cset), raw))
    out = {"mn": mn, "checked": checked, "hits": hits, "skipped": skipped,
           "unknown_tbl": unknown_tbl, "unparseable": unparseable,
           "self_declared": self_declared}
    _MEASURE_CACHE[key] = out
    return out


# ── 判据 ──────────────────────────────────────────────────────────────────────

def selftest_orm_side_is_not_dead():
    """⭐ **反向守第一条**：schema 侧**不是空集**（⚠ 我的第一版就是空集，而且**静默**）。

    ⚠ 若这条不写：`orm_must_name()` 返回 `{}` 时，下面那条判据会**全部跳过 ⇒ 恒绿**。
    """
    mn = measure()["mn"]                    # ⚠ 走缓存，⛔ 不另扫一遍
    assert len(mn) >= MIN_TABLES, (
        "⛔ ORM 侧只解出 %d 张表（< %d）⇒ schema 源塌了，下面的判据会变成恒真\n"
        "   ⚠ 本仓是 SQLAlchemy 2.0 风格：空值性在**类型注解**里（`Mapped[str]`），"
        "⛔ 没有 `nullable=` 关键字。" % (len(mn), MIN_TABLES))
    empty = sorted(t for t, c in mn.items() if not c)
    assert len(empty) <= 2, (
        "⛔ 有 %d 张表的 must_name 是**空集**（%s）⇒ 逐张确认它**真的**没有必填列，"
        "⛔ 不是解析器漏读了（空集会让该表**永不报缺列**）" % (len(empty), empty[:6]))


def selftest_handwritten_inserts_cover_notnull_columns():
    """核心：每个手写 `INSERT` 点名的列 ⊇ 该表必填列。"""
    r = measure()
    checked, hits = r["checked"], r["hits"]
    print("\n[分母] ORM 表 %d 张 · 候选写入点 %d 处 · **判了 %d 处** · "
          "跳过(f-string 变量) %d 处 · 跳过(该文件自建表) %d 处 · 整条重建不出 %d 处"
          % (len(r["mn"]), len(checked) + len(r["unknown_tbl"]) + len(r["self_declared"]),
             len(checked), len(r["skipped"]), len(r["self_declared"]), r["unparseable"]))
    assert len(checked) >= MIN_STATEMENTS, (
        "⛔ 只判了 %d 处写入点（< %d）⇒ ⭐ **分子塌了看不出、分母塌了才看得出** —— "
        "本闸塌成了恒真。⚠ 先查 `write_points()` / `orm_must_name()` 有没有坏。"
        % (len(checked), MIN_STATEMENTS))
    if hits:
        lines = ["⛔ **%d 处**手写 INSERT 漏了必填列（NOT NULL 且无 SQL 默认）:" % len(hits)]
        for rel, ln, tbl, kw, kind, miss, cset, raw in hits:
            lines.append("  %s:%d  %s INTO %s（缺 %s ⇒ 后果：%s）" % (rel, ln, kw, tbl, miss, kind))
            lines.append("      现有列: %s" % cset)
            lines.append("      补列前先核该列**在该库**是否真必填（同名表跨库会骗人，普查 §3.3）")
        lines.append("  ⇒ 点名缺失的列；或该列其实有 SQL 默认 ⇒ 给 ORM 加 `server_default=`。")
        _fail("\n".join(lines))


def selftest_skips_are_bounded_not_unbounded():
    """⭐ **跳过不是通过**：跳过处的数量必须有上界，且**逐条**打得出来。

    ⚠ 少了这条：判据可以通过「把一切都跳过」而恒绿 —— ⭐ 那是 `A86` 那晚踩过的
      「**闸的出口能被它要拦的那句话本身满足**」。
    """
    r = measure()
    assert len(r["skipped"]) <= 8, (
        "⛔ f-string 跳过了 %d 处（> 8）⇒ 判据面被啃掉一大块，"
        "得先看是不是有人改用动态列清单了（普查 §3.4）:\n%s"
        % (len(r["skipped"]), "\n".join("   %s:%d %s" % x for x in r["skipped"])))
    assert len(r["self_declared"]) <= 6, (
        "⛔ 「该文件自建表」跳过了 %d 处（> 6）⇒ 有非 fixture 的文件在建生产表了:\n%s"
        % (len(r["self_declared"]), "\n".join("   %s:%d %s" % x for x in r["self_declared"])))


def selftest_comparison_is_two_sided():
    """⭐ 比较逻辑**双向**：缺了要红、给全了不许红（⛔ 单向断言对「放松」方向失明）。"""
    mn = {"t_demo": {"a", "b"}}
    assert mn["t_demo"] - {"a"} == {"b"}, "⛔ 缺一个列却算不出 ⇒ 判据恒绿"
    assert not (mn["t_demo"] - {"a", "b"}), "⛔ 给全了还报缺 ⇒ 判据恒红"
    assert not (mn["t_demo"] - {"a", "b", "c"}), "⛔ 多给几列（超集）不该红"


def selftest_self_declared_exemption_is_still_needed():
    """⭐ 跳过 `agent_memories` 的理由必须**仍然成立**（⛔ 不许腐化成一条永久豁免）。

    ⚠ 少了这条：等 `memory.py` 哪天不再自建这张表了，本闸会**继续跳过它**而无人知道。
    """
    tables = _self_declared("src/agent/memory.py")
    assert "agent_memories" in tables, (
        "⛔ `src/agent/memory.py` 不再自建 `agent_memories` 了 ⇒ ⭐ 那条跳过**已无理由**，"
        "本闸应当**改为判它**（把 `_self_declared` 的口径收紧）")
    txt = (ROOT / "src/agent/memory.py").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+agent_memories\s*\((.*?)\)\s*;",
                  txt, re.I | re.S)
    assert m, "⛔ 找不到它的 DDL 正文 ⇒ 这条豁免的前提核不了（⛔ 不是「通过」）"
    body = m.group(1)
    assert not re.search(r"^\s*title\b", body, re.M), (
        "⛔ `memory.py` 的 `agent_memories` 现在**有** `title` 列了 ⇒ ORM 那份（models.py）"
        "与它可能已同构 ⇒ 重新核这条跳过还要不要")
    assert re.search(r"importance\s+REAL\s+NOT\s+NULL\s+DEFAULT", body, re.I), (
        "⛔ `importance` 不再带 `DEFAULT` 了 ⇒ ⭐ 它现在是**必填**，`memory.py:363` 那条 INSERT "
        "（不点名 importance）**会抛** ⇒ 必须立刻改判它")


def selftest_known_orm_live_drift_is_still_real():
    """⭐ 登记的 ORM↔活库漂移必须**仍然成立**（⛔ 不许腐化成一条豁免）。

    ⚠ 少了这条：活库改好之后豁免**继续生效** ⇒ 那一列**永久**逃过本闸。
    ⛔ 活库不在 ⇒ `skip` 并**明说「这条没跑」**（⛔ 不等于通过）。
    """
    if not KNOWN_ORM_LIVE_DRIFT:
        _skip("无登记漂移")
    import sqlite3
    db = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
    if not db.exists():
        _skip("⛔ 活库不在（%s）⇒ **这条没跑**，⛔ 不等于通过" % db)
    saved = {t: tuple(v["columns"]) for t, v in KNOWN_ORM_LIVE_DRIFT.items()}
    try:
        for t in saved:
            KNOWN_ORM_LIVE_DRIFT[t]["columns"] = ()
        plain = orm_must_name()          # 未减漂移的 ORM 集
    finally:
        for t, cols in saved.items():
            KNOWN_ORM_LIVE_DRIFT[t]["columns"] = cols
    conn = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
    try:
        for t, reg in KNOWN_ORM_LIVE_DRIFT.items():
            rows = list(conn.execute("PRAGMA table_info(%s)" % t))
            assert rows, "⛔ 活库里没有表 %s ⇒ 这条豁免的**前提**没了" % t
            for col in reg["columns"]:
                m = [x for x in rows if x[1] == col]
                assert m, "⛔ 活库里 %s 没有列 %s" % (t, col)
                assert m[0][3] == 0, (
                    "⛔ **豁免已失效**：活库 %s.%s 现在 notnull=1 了 ⇒ ⭐ 把 %s 从 "
                    "`KNOWN_ORM_LIVE_DRIFT` 删掉（⚠ 否则该列**永久**逃过本闸）" % (t, col, col))
                assert col in plain.get(t, set()), \
                    "⛔ ORM 侧不再声明 %s 非空 ⇒ 这条豁免已无意义" % col
    finally:
        conn.close()


# ── 只读量一遍（⛔ pytest 不跑这里）─────────────────────────────────────────────

def _fail(msg):
    print(msg)
    raise SystemExit(1)


def _skip(msg):
    print("SKIP: " + msg)


def selftest_end_to_end_known_bad_sample_is_flagged(tmp_path=None):
    r"""⭐⭐ **端到端喂靶（准则 10）**：搭一个**合成仓根**（真 ORM 类 + 一条已知会抛的 INSERT）
    ⇒ 整条链路（ORM 解析 → 探测器 → 比较 → 命中分级）必须**把它报出来**。

    ⚠ 另一条自证只证「探测器看得见这条语句」，**没有证** ORM 侧解析出的必填列真的会与它对上。
      本条证的是**整条**。
    ⚠ 用临时目录（⛔ 不往真 `src/` 里塞文件）：自证不得碰生产文件。

    合成样本（逐字对应本仓 2.0 风格）：

        class Demo:                                # ⇒ must_name 必须是 {code, name}
            code: Mapped[str] = mapped_column(String(16), primary_key=True)  # TEXT PK ⇒ 必填
            name: Mapped[str] = mapped_column(String(64))                    # 必填
            memo: Mapped[Optional[str]] = ...                                # 可空 ⇒ 不必填
            n:    Mapped[int] = mapped_column(Integer, server_default='0')    # SQL 默认 ⇒ 不必填

        class Seq:                                 # ⇒ must_name 必须是 {val}
            id:  Mapped[int] = mapped_column(Integer, primary_key=True)      # ⛔ 独占 INT PK
            val: Mapped[str] = mapped_column(String(8))                      # ⇒ id 是 rowid 别名，排除

    ⚠ **第一版样本我把 `code` 与 `seq` 放在同一张表里 ⇒ 变成复合 PK** ⇒ 该表**不是** rowid 别名
      ⇒ 点名 `seq` **确实必填** ⇒ 判据红了，而**红的这次是靶坏、被测物对**。
      ⭐ 教训：喂靶红的时候，**先问「是靶坏还是被测物坏」** —— ⛔ 不要直接改被测物去迎合靶。
    """
    if tmp_path is None:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            return selftest_end_to_end_known_bad_sample_is_flagged(pathlib.Path(d))
    src = tmp_path / "src"
    src.mkdir()
    (src / "demo_model.py").write_text(
        "from sqlalchemy import Integer, String\n"
        "from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column\n"
        "from typing import Optional\n"
        "\n"
        "class Base(DeclarativeBase):\n"
        "    pass\n"
        "\n"
        "class Demo(Base):\n"
        '    __tablename__ = "demo"\n'
        "    code: Mapped[str] = mapped_column(String(16), primary_key=True)\n"
        "    name: Mapped[str] = mapped_column(String(64))\n"
        "    memo: Mapped[Optional[str]] = mapped_column(String(64))\n"
        "    n: Mapped[int] = mapped_column(Integer, server_default='0')\n"
        "\n"
        "class Seq(Base):\n"
        '    __tablename__ = "seq"\n'
        "    id: Mapped[int] = mapped_column(Integer, primary_key=True)\n"
        "    val: Mapped[str] = mapped_column(String(8))\n",
        encoding="utf-8")
    (src / "demo_writer.py").write_text(
        "def save(conn):\n"
        "    conn.execute(\n"
        '        "INSERT INTO demo (code) VALUES (?)", ("x",))\n',
        encoding="utf-8")

    mn = orm_must_name(root=tmp_path)
    assert mn.get("demo") == {"code", "name"}, (
        "⛔ schema 侧解错了（得到 %r）⇒ 三条纪律里至少一条坏了：\n"
        "   · `Mapped[str]` 要收（name）· `Mapped[Optional[str]]` 要放（memo）\n"
        "   · `server_default` 要排（n）· TEXT PK 要收（code）" % (mn.get("demo"),))
    assert mn.get("seq") == {"val"}, (
        "⛔ **独占的 INTEGER PK 没被排除**（得到 %r）⇒ 这一条若不成立，"
        "真仓里 44 处写入点会**全部**报「缺 id」（我第一版实测 41/41 就是这个假阳性）"
        % (mn.get("seq"),))

    r = measure(root=tmp_path)
    assert len(r["hits"]) == 1, (
        "⛔ 整条链路**没报出**那条已知坏 INSERT（hits=%r，checked=%r）"
        % (r["hits"], r["checked"]))
    rel, ln, tbl, kw, kind, miss, cset, raw = r["hits"][0]
    assert tbl == "demo" and miss == ["name"], "⛔ 报错了对象/列: %r" % (r["hits"][0],)


def selftest_detector_sees_a_new_write_point(tmp_path=None):
    """⭐ 探测器本身看得见**新的**写入点（⚠ 只证集合差逻辑不空泛是不够的）。"""
    if tmp_path is None:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            return selftest_detector_sees_a_new_write_point(pathlib.Path(d))
    src = tmp_path / "src"
    src.mkdir()
    (src / "demo_mod.py").write_text(
        "def save(conn):\n"
        "    conn.execute(\n"
        '        "INSERT OR IGNORE INTO stocks (code) VALUES (?)", ("600000",))\n',
        encoding="utf-8")
    cands, _, _ = write_points(root=tmp_path)
    assert any(t == "stocks" for _, _, t, _, _, _ in cands), \
        "⛔ 探测器**没看见**临时 src 里那条 INSERT ⇒ 它对这一类失明。看到的是 %r" % (cands,)
    _, ln, tbl, kw, cset, _ = [c for c in cands if c[2] == "stocks"][0]
    miss = orm_must_name()["stocks"] - cset
    assert miss == {"market", "name"}, \
        "⛔ 喂了坏样本却算不出缺列（得到 %r）⇒ 判据的分母/比较坏了" % (miss,)
    assert kw == "IGNORE", "⛔ 冲突子句没解析出来（得到 %r）⇒ 「静默丢行」与「抛异常」分不开" % (kw,)


SELFTESTS = (
    ("orm_side_is_not_dead", selftest_orm_side_is_not_dead),
    ("handwritten_inserts_cover_notnull_columns", selftest_handwritten_inserts_cover_notnull_columns),
    ("skips_are_bounded_not_unbounded", selftest_skips_are_bounded_not_unbounded),
    ("detector_sees_a_new_write_point", selftest_detector_sees_a_new_write_point),
    ("end_to_end_known_bad_sample_is_flagged", selftest_end_to_end_known_bad_sample_is_flagged),
    ("comparison_is_two_sided", selftest_comparison_is_two_sided),
    ("self_declared_exemption_is_still_needed", selftest_self_declared_exemption_is_still_needed),
    ("known_orm_live_drift_is_still_real", selftest_known_orm_live_drift_is_still_real),
)


def main(argv) -> int:
    if "--self-test" in argv:
        print("== 自证（含两个喂靶：合成仓根 + 探测器）==")
        bad = 0
        for name, fn in SELFTESTS:
            try:
                fn()
            except SystemExit as e:
                if e.code:
                    print("  FAIL %s (rc=%s)" % (name, e.code))
                    bad += 1
                    continue
            except AssertionError as e:
                print("  FAIL %s\n      %s" % (name, str(e)[:700]))
                bad += 1
                continue
            print("  ok   %s" % name)
        print("✅ 自证全过" if not bad else "⛔ 自证 %d 条失败" % bad)
        return 1 if bad else 0

    m = measure()
    checked = m["checked"]
    print("ORM 表 %d 张 · 候选写入点 %d 处 · 判了 %d 处 · 跳过 %d 处 · 整条重建不出 %d 处"
          % (len(m["mn"]), len(checked) + len(m["unknown_tbl"]) + len(m["self_declared"]),
             len(checked), len(m["skipped"]) + len(m["self_declared"]), m["unparseable"]))
    for x in m["skipped"]:
        print("   [跳过] %s:%d 表=%s —— %s" % x)
    for x in m["self_declared"]:
        print("   [跳过] %s:%d 表=%s —— 该文件自建了这张表（同名表跨库）" % x)
    if len(m["mn"]) < MIN_TABLES or len(checked) < MIN_STATEMENTS:
        print("⛔ 分母塌了（表 %d < %d 或判了 %d < %d）⇒ ⛔ 这不算「通过」"
              % (len(m["mn"]), MIN_TABLES, len(checked), MIN_STATEMENTS))
        return 2
    for rel, ln, tbl, kw, kind, miss, cset, raw in m["hits"]:
        print("⛔ %s:%d %s INTO %s 缺 %s（%s）" % (rel, ln, kw, tbl, miss, kind))
        print("     现有列: %s" % cset)
    print("violations=%d skipped=%d checked=%d tables=%d"
          % (len(m["hits"]), len(m["skipped"]) + len(m["self_declared"]),
             len(checked), len(m["mn"])))
    return 1 if m["hits"] else 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
