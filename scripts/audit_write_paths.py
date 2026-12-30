"""变更路径审计自动化(七步法) — 替代人肉 grep, 消除计数疲劳。

背景(round-14): 连续 13 轮「已全拦/无泄漏/无绕过」审计全靠人肉 grep + 人肉判读,
round-13 把 execute_buy/execute_sell 调用点从 4 误记成 3 —— 人肉计数疲劳的实锤。
教训: 全称断言(「无第 5 处直写」「触发器=0」「线程全采集」)必须由机器清单支撑,
人只做「解读机器清单」, 不做「枚举」——枚举交给脚本, 且快照 diff 让改动后新增
调用点/触发器/线程立刻暴露(回归保护)。

七步(对应 work-style-global-switch-first item 8; 枚举与判定分离, 判定边界显式标):
  ① 写面穷举     INSERT INTO|UPDATE|DELETE FROM|CREATE TABLE × 目标表
  ② 调用图核对   execute_buy/execute_sell/place_* 调用点 + 行号 + 归属方法 + DEF/CALL
  ③ 动态调用检查 getattr|eval(|exec(|importlib|__import__
  ④ 触发器/钩子  CREATE TRIGGER|before_flush|after_flush|event.listen*
  ⑤ 后台线程     Thread|threading|ThreadPoolExecutor|asyncio|Process(
  ⑥ 运维脚本     根目录/scripts 全部 .py 直写目标表(不做命名过滤)
  ⑦ 配置文件     根目录/docs 的 .json/.yaml/.toml 里的下单函数名字符串(配置驱动 dispatch 会绕过 .py grep)
  ⑧ 动态写面     `DataFrame.to_sql` + f-string 插值表名(行正则结构上抓不到, 必须走 AST;
                 见 backlog #69 盲点②③)

退出码:
  0 = 跑完且(有基准时)diff 已打印
  3 = **无 HEAD 基准, diff 无法计算** ⇒ pre-commit hook 判「无法判定」并拦截(#66 洞①)
  ≠0/≠3 = 扫描器自身异常(未捕获) ⇒ 由 hook 决定(见 .githooks/pre-commit)

⚠ 枚举 vs 判定边界: ①-⑦ 只做「枚举」(机器); 「每个调用点是否经 :167 闸」需跨文件
  调用链分析(判定 broker 变量是否绑定 PaperBroker 实例), 属人肉——脚本只自动判
  「闸是否在 place_order 方法内且先于 execute_buy/sell」(结构判定, 见输出)。

审计频率(触发条件写死): 改 src/simulation/、src/agent/、scripts/、根目录 任何 .py 后跑一次
  + 每次 commit 前跑一次(diff 非空=审计面变了, 人工复核); 非每轮会话。
diff 基准: docs/write-path-audit.snapshot.json 随 commit 提交 git(不 gitignore), 工作区 vs 上次快照。

输出:
  stdout — 七节人类可读清单 + 结构判定 + 与上次快照的 diff(ADD/REMOVE)
  docs/write-path-audit.snapshot.json — 机器可读快照(供下次 diff)

用法:
  python scripts/audit_write_paths.py            # 全量 + diff + 落快照
  python scripts/audit_write_paths.py --no-diff  # 只跑不 diff(首次/重置基线)
  python scripts/audit_write_paths.py --no-save  # 只跑不落快照(干跑)
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "docs" / "write-path-audit.snapshot.json"

# ---- 目标表(研究轨状态, 4 层 taxonomy) --------------------------------------
TABLES = {
    "下单面": ["sim_portfolios", "sim_positions", "sim_orders", "sim_trades", "pending_orders"],
    "会计面": ["t1_settlement", "corporate_actions"],
    "记录面": ["sim_daily_snapshots", "strategy_signals", "trade_decision",
               "pre_gate_signals", "gate_rejections"],
    "执行轨": ["exec_positions", "exec_orders", "exec_fills", "exec_nav", "exec_account"],
}
ALL_TABLES = [t for g in TABLES.values() for t in g]

# ---- 目标写函数(下单入口) ---------------------------------------------------
WRITE_FUNCS = ["execute_buy", "execute_sell", "place_order", "place_limit_order",
               "place_batch_orders", "place_verify_order", "place_t3_order",
               "_place_verify_after_fill"]

# ⚠ 2026-09-20 (backlog #69): 加 DROP TABLE/VIEW + ALTER TABLE。
#   原式只有 INSERT/UPDATE/DELETE/CREATE TABLE ⇒ `DROP VIEW IF EXISTS x` 与
#   `ALTER TABLE t ADD COLUMN` **完全不在写面清单里**。实测: scripts/_backtest_chase.py:59
#   对**生产库** DROP VIEW, add_peak_price.py:9 对 sim_positions ALTER TABLE —— 两条都扫不到。
#   保留原 4 个动词的 key 拼法(verb@table@file:line), 故旧 key 不变, 只新增。
#   `(?:IF\s+(?:NOT\s+)?EXISTS\s+)?` 吃掉 `DROP TABLE IF EXISTS t` 的中间词。
WRITE_RE = re.compile(
    r"(INSERT(?:\s+OR\s+REPLACE)?\s+INTO|UPDATE|DELETE\s+FROM|CREATE\s+TABLE"
    r"|DROP\s+TABLE|DROP\s+VIEW|ALTER\s+TABLE)"
    r"\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?[`\"\[]?(\w+)",
    re.I,
)
# ---- #69 盲点②③: to_sql / f-string 插值表名 ---------------------------------
# 这两种写**没有可 grep 的 SQL 字符串**(to_sql 是 pandas API; f-string 的表名在
# 运行期才拼出来), 所以行正则 WRITE_RE 结构上抓不到, 必须走 AST。
TO_SQL_METHOD = "to_sql"
DYNAMIC_WRITE_VERBS = (
    r"INSERT(?:\s+OR\s+REPLACE)?\s+INTO|UPDATE|DELETE\s+FROM"
    r"|CREATE\s+TABLE|DROP\s+TABLE|DROP\s+VIEW|ALTER\s+TABLE"
)
# 把 f-string 的非字面片段换成 \x00 哨兵后, 若某写动词后面紧跟哨兵 ⇒ 表名是插值的
DYN_TABLE_RE = re.compile(
    r"(" + DYNAMIC_WRITE_VERBS + r")"
    r"\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?\x00", re.I)
FSTRING_HOLE = "\x00"
CALL_RE = re.compile(r"\b(" + "|".join(WRITE_FUNCS) + r")\s*\(")
DYNAMIC_RE = re.compile(r"\bgetattr\b|\beval\s*\(|\bexec\s*\(|\bimportlib\b|\b__import__\b")
TRIGGER_RE = re.compile(r"CREATE\s+TRIGGER|before_flush|after_flush|event\.listens_for|event\.listen")
THREAD_RE = re.compile(r"\bThread\b|\bthreading\b|ThreadPoolExecutor|\basyncio\b|\bProcess\s*\(")


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _core_files() -> list[Path]:
    """核心代码(①-⑤ 扫描范围): src/**/*.py。"""
    return sorted(ROOT.glob("src/**/*.py"))


def _ops_files() -> list[Path]:
    """运维脚本(⑥ 扫描范围): 根目录 + scripts/ 全部 .py, 不做命名过滤——
    任何直写目标表的脚本都列(命名过滤是残留人肉假设, 会漏 fix_*/clean_* 变体)。"""
    return sorted(ROOT.glob("*.py")) + sorted(ROOT.glob("scripts/*.py"))


def _docstring_mask(lines: list[str]) -> list[bool]:
    """三引号切换启发式: 标每行是否处于 docstring 内(排除 portfolio.py:16 这类示例)。"""
    mask, in_ds = [], False
    for line in lines:
        mask.append(in_ds)
        if line.count('"""') % 2 == 1 or line.count("'''") % 2 == 1:
            in_ds = not in_ds
    return mask


def _enclosing_def(lines: list[str], idx: int) -> str:
    for j in range(idx - 1, -1, -1):
        m = re.match(r"\s*(?:async\s+)?def\s+(\w+)", lines[j])
        if m:
            return m.group(1)
    return "<module>"


def _scan(files, regex, label_fn):
    """通用扫描: 返回 [{key, text}]。label_fn(match, rel, line_no, line, def_name) -> (key, text)。"""
    out = []
    for p in files:
        rel = _rel(p)
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            for m in regex.finditer(line):
                key, text = label_fn(m, rel, i, line, _enclosing_def(lines, i))
                if key:
                    out.append({"key": key, "text": text})
    return out


# ---- 七步 -------------------------------------------------------------------

def step1_write_surface(files):
    """① 写面穷举: 写动词 × 目标表。"""
    def lbl(m, rel, ln, line, d):
        verb, table = m.group(1).upper().replace(" ", "_"), m.group(2)
        if table not in ALL_TABLES:
            return None, None
        return f"{verb}@{table}@{rel}:{ln}", f"{rel}:{ln}  {verb} {table}   (在 {d})"
    return _scan(files, WRITE_RE, lbl)


def step2_call_sites(files):
    """② 调用图: 目标写函数调用点, 排除 docstring, 区分 DEF/CALL。"""
    def lbl(m, rel, ln, line, d):
        func = m.group(1)
        kind = "DEF" if line.lstrip().startswith(("def ", "async def ")) else "CALL"
        return f"{func}@{rel}:{ln}", f"{rel}:{ln}  {func}  [{kind}]  在 {d}"
    out = []
    for p in files:
        rel = _rel(p)
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        mask = _docstring_mask(lines)
        for i, line in enumerate(lines, 1):
            if mask[i - 1]:  # docstring 内(示例代码)跳过
                continue
            for m in CALL_RE.finditer(line):
                key, text = lbl(m, rel, i, line, _enclosing_def(lines, i))
                out.append({"key": key, "text": text})
    return out


def step3_dynamic(files):
    def lbl(m, rel, ln, line, d):
        pat = m.group(0).split("(")[0]
        return f"{pat}@{rel}:{ln}", f"{rel}:{ln}  {pat}: {line.strip()[:80]}"
    return _scan(files, DYNAMIC_RE, lbl)


def step4_triggers(files):
    def lbl(m, rel, ln, line, d):
        pat = m.group(0)
        return f"{pat}@{rel}:{ln}", f"{rel}:{ln}  {pat}: {line.strip()[:80]}"
    return _scan(files, TRIGGER_RE, lbl)


def step5_threads(files):
    def lbl(m, rel, ln, line, d):
        pat = m.group(0).split("(")[0]
        return f"{pat}@{rel}:{ln}", f"{rel}:{ln}  {pat}: {line.strip()[:80]}"
    return _scan(files, THREAD_RE, lbl)


def _scheduled_refs(script: Path) -> list[str]:
    """检测运维脚本是否被调度入口(.bat/.ps1)引用。调度形态 = 散 .bat + Windows schtasks,
    '接进调度' = 在某 .bat/.ps1 写死 python <脚本名>。返回引用它的 .bat/.ps1 文件名。"""
    stem = script.stem
    refs = []
    for pat in ("*.bat", "*.ps1"):
        for sched in ROOT.glob(pat):
            try:
                if stem in sched.read_text(encoding="utf-8", errors="replace"):
                    refs.append(sched.name)
            except OSError:
                continue
    return sorted(refs)


def step6_ops_scripts(files):
    """⑥ 运维脚本直写目标表: 根目录/scripts 全部 .py 里出现的写动词×目标表(全量, 不做命名过滤)。
    按写面分两类标注: 只写记录面/会计面 → 「结构性不闸(记录面/会计面)」(不需要防调度约束);
    写下单面/执行轨 → 「手动/被调度引用」(真正需要防调度约束, 每次跑审计自动验证是否被
    .bat/.ps1 引用, 把「手动触发」动态假设升级为机器验证而非一次性口头判定)。"""
    order_tables = set(TABLES["下单面"]) | set(TABLES["执行轨"])
    out = []
    for p in files:
        rel = _rel(p)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        verbs, tables_in_hits = [], set()
        for m in WRITE_RE.finditer(text):
            table = m.group(2)
            if table in ALL_TABLES:
                verbs.append(f"{m.group(1).upper().replace(' ', '_')} {table}")
                tables_in_hits.add(table)
        if verbs:
            if tables_in_hits & order_tables:
                refs = _scheduled_refs(p)
                tag = f"⚠被调度引用:{','.join(refs)}" if refs else "手动(未发现调度引用)"
                if p.name.startswith(("_verify_", "_test_")):
                    tag += " + 测试脚本(临时库)"
            else:
                tag = "结构性不闸(记录面/会计面)"
            key = f"{rel}::{','.join(sorted(set(verbs)))}::{tag}"
            out.append({"key": key, "text": f"{rel}  直写 {sorted(set(verbs))}  [{tag}]"})
    return out


def step7_config_refs():
    """⑦ 配置文件函数名字符串: .json/.yaml/.toml/.ini/.conf 里的下单函数名(含大小写变体)。
    配置驱动 dispatch(函数名存在配置里、运行时 getattr 取)会绕过 .py 静态 grep, 此步枚举
    所有含下单函数名字符串的配置文件, 人判读「声明/禁止」vs「调用配置」。
    边界: 只扫「字符串文本形式」(re.I 覆盖大小写), 不解析 JSON 结构语义/嵌套值/模板变量求值。"""
    out = []
    pat = re.compile(r"\b(" + "|".join(WRITE_FUNCS) + r")\b", re.I)
    cand = []
    for g in ("*.json", "*.yaml", "*.yml", "*.toml", "*.ini", "*.conf",
              "docs/*.json", "docs/*.yaml", "docs/*.yml"):
        cand += list(ROOT.glob(g))
    for p in sorted(set(cand)):
        if p.resolve() == SNAPSHOT.resolve():  # 排除脚本自身快照(含调用点 key 会自匹配)
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in pat.finditer(text):
            func = m.group(1)
            out.append({"key": f"{func}@{_rel(p)}",
                        "text": f"{_rel(p)}  含 '{func}' 字符串"})
    return out


def _fstring_template(node) -> str:
    """把 f-string 的插值片段替换成 FSTRING_HOLE 哨兵, 字面片段原样保留。
    `f"DROP VIEW IF EXISTS {tbl}"` -> `DROP VIEW IF EXISTS \\x00`。"""
    parts = []
    for v in node.values:
        if isinstance(v, ast.Constant) and isinstance(v.value, str):
            parts.append(v.value)
        else:
            parts.append(FSTRING_HOLE)
    return "".join(parts)


def step8_dynamic_writes(files):
    """#69 盲点②③: `DataFrame.to_sql(...)` 与 f-string 插值表名。

    为什么必须走 AST 而不是行正则: 这两种写法都**没有**「写动词+表名」的可 grep 文本。
    to_sql 的"表名"是 pandas 的位置实参; f-string 的表名在运行期才拼出来。
    实测(scripts/_probe_audit_blindspots.py): 行正则对 `df.to_sql("sim_trades", ...)`
    与 `conn.execute(f"UPDATE {tbl} SET ...")` **全 MISSED**。

    key 三种形态:
      TO_SQL@<表名>@rel:ln          字面表名
      TO_SQL@<非字面>@rel:ln        表名非字面(变量/表达式) ⇒ 同样进清单, 人判读
      DYNTABLE@<动词>@rel:ln        f-string 里「动词后面紧跟插值」= 表名运行期才定
    """
    out = []
    for p in files:
        rel = _rel(p)
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            # ② DataFrame.to_sql(table, conn, ...)
            if isinstance(f, ast.Attribute) and f.attr == TO_SQL_METHOD:
                tbl = "<动态>"
                if node.args:
                    a0 = node.args[0]
                    if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                        tbl = a0.value
                    else:
                        tbl = "<非字面:" + _callee_name_short(a0) + ">"
                out.append({
                    "key": f"TO_SQL@{tbl}@{rel}:{node.lineno}",
                    "text": f"{rel}:{node.lineno}  to_sql -> {tbl}   (在 "
                            f"{_parent_def(tree, node.lineno)})",
                })
                continue
            # ③ f-string 插值表名: 只看 execute/executescript 的首个实参
            if not (isinstance(f, ast.Attribute)
                    and f.attr in ("execute", "executescript")):
                continue
            if not node.args:
                continue
            a0 = node.args[0]
            if not isinstance(a0, ast.JoinedStr):
                continue
            tmpl = _fstring_template(a0)
            m = DYN_TABLE_RE.search(tmpl)
            if not m:
                continue
            verb = m.group(1).upper().replace(" ", "_")
            out.append({
                "key": f"DYNTABLE@{verb}@{rel}:{node.lineno}",
                "text": f"{rel}:{node.lineno}  {verb} 的表名是 f-string 插值 "
                        f"(运行期才定)   (在 {_parent_def(tree, node.lineno)})",
            })
    return out


def _callee_name_short(node) -> str:
    try:
        return ast.unparse(node)[:40]
    except Exception:
        return "?"


def _parent_def(tree, lineno: int) -> str:
    scopes = [n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
              and n.lineno <= lineno <= (n.end_lineno or lineno)]
    if not scopes:
        return "<module>"
    return min(scopes, key=lambda n: (n.end_lineno or 0) - n.lineno).name


def _structural_gate_check() -> dict:
    """结构判定(自动): 闸(FAST_TRACK_READ_ONLY)是否在 PaperBroker.place_order 方法内、
    且先于 execute_buy/sell 调用——这是「place_order 的 sqlite3 分支经闸」的结构前提。
    注意: 这只证明「闸在 place_order 内」; 「每个 broker.place_order 调用点的 broker 是
    PaperBroker」(调用链判定)仍属人肉。"""
    p = ROOT / "src" / "simulation" / "paper_broker.py"
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {"ok": False, "def": None, "gate": None, "buy": None, "sell": None}
    def_line = gate_line = buy_line = sell_line = None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith("def place_order(") and def_line is None:
            def_line = i
        if "FAST_TRACK_READ_ONLY" in ln and "in FAST_TRACK_ACCOUNTS" in ln and gate_line is None:
            gate_line = i
        if "self.portfolio.execute_buy(" in ln and buy_line is None:
            buy_line = i
        if "self.portfolio.execute_sell(" in ln and sell_line is None:
            sell_line = i
    ok = all(x is not None for x in (def_line, gate_line, buy_line, sell_line)) and \
        def_line < gate_line < buy_line and def_line < gate_line < sell_line
    return {"ok": ok, "def": def_line, "gate": gate_line, "buy": buy_line, "sell": sell_line}


def _find_scope(tree, lineno):
    """找包含 lineno 的最内层函数/类节点, 无则返回模块 tree。"""
    scopes = [n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
              and n.lineno <= lineno <= (n.end_lineno or lineno)]
    if not scopes:
        return tree
    return min(scopes, key=lambda n: (n.end_lineno or 0) - n.lineno)


def _assigns_paperbroker(scope, name):
    """作用域内是否有 name = PaperBroker(...) 赋值。"""
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) \
                and value.func.id == "PaperBroker":
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                return True
    return False


def _callee_name(node):
    """Call 节点的被调函数名: Name 调用→id; Attribute 调用→attr。"""
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def _func_params(node):
    """FunctionDef 的位置参数名列表(忽略 vararg/kwarg)。"""
    return [a.arg for a in list(node.args.posonlyargs) + list(node.args.args)]


def _ast_callgraph():
    """调用链判定(ast 静态回溯, 跨函数参数传递): 对每个 X.place_order( 调用点, 回溯 X 是否
    PaperBroker 实例 → 经闸。规则: (1) 作用域内 X=PaperBroker(...) → 经闸; (2) X 是函数参数
    → 找该函数(同文件)的调用点, 取对应位置实参继续回溯(深度≤4); (3) 跨文件/查不到 → 未判定
    (需人肉)。仅此一个 Broker 类(PaperBroker), 无多态无动态 dispatch(③④⑤ 0 命中)。
    绝不当「未经闸」误报——查不到一律「未判定」。docstring 示例天然排除(ast 不解字符串)。"""
    trees = {}
    for p in _core_files():
        try:
            trees[_rel(p)] = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue

    # 同文件内 (rel, func_name) -> 调用点列表(实参)
    call_sites = {}
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fname = _callee_name(node)
                if fname:
                    call_sites.setdefault((rel, fname), []).append(node)

    def resolve(rel, name, scope, depth):
        if depth > 4:
            return None
        if _assigns_paperbroker(scope, name):
            return "经闸"
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params = _func_params(scope)
            if name in params:
                pos = params.index(name)
                for call in call_sites.get((rel, scope.name), []):
                    if pos < len(call.args):
                        arg = call.args[pos]
                        if isinstance(arg, ast.Name):
                            caller_scope = _find_scope(trees[rel], call.lineno)
                            r = resolve(rel, arg.id, caller_scope, depth + 1)
                            if r:
                                return r
        return None

    results = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "place_order"):
                continue
            var = node.func.value
            if not isinstance(var, ast.Name):
                results.append({"file": rel, "line": node.lineno,
                                "var": ast.unparse(var), "verdict": "未判定(非 Name 对象)"})
                continue
            scope = _find_scope(tree, node.lineno)
            r = resolve(rel, var.id, scope, 0)
            verdict = r if r == "经闸" else "未判定(回溯不到 PaperBroker, 需人肉)"
            results.append({"file": rel, "line": node.lineno, "var": var.id, "verdict": verdict})
    return results


# ---- 快照 + diff ------------------------------------------------------------

def _load_prev() -> dict | None:
    """读上次快照(优先 HEAD 提交版本, 保证 diff 基准 = HEAD 而非被本地落盘污染的工作区文件)。
    无 HEAD 基准(首次提交前)返回 None, 由调用方 fail-loud 提示「无基准, diff 跳过」。
    ⚠ 绝不回退工作区文件: 否则 HEAD 无快照时自己比自己, diff 恒空=自欺(假阴性)。"""
    import subprocess
    try:
        out = subprocess.run(
            ["git", "show", f"HEAD:{SNAPSHOT.relative_to(ROOT).as_posix()}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=ROOT, timeout=10,
        )
        if out.stdout is None:  # 自检: text=True 解码失败会把 stdout 静默变 None(GBK 坑), 必须 fail-loud
            raise RuntimeError("git show stdout 为 None —— 子进程解码失败被吞。显式 encoding/errors 缺失。")
        if out.returncode == 0 and out.stdout.strip():
            return json.loads(out.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        pass
    return None


# 快照里的**元数据**键(每次运行都会变, 不参与 diff); 其余键一律视为「维度」自动纳入 diff。
_META_KEYS = {"generated_at", "audit_version", "note", "judgment"}


def _print_diff(prev: dict, cur: dict) -> bool:
    """打印 ADD/REMOVE, 返回「是否有变化」。

    ⚠ 2026-09-20 (#69 连带修): 原实现把维度名**硬编码成一张清单**。加第 ⑧ 步时,
    若只往 snap 写新键而忘了往那张清单里加 ⇒ 新维度的 key **永远不出现在 diff 里**
    ⇒ hook 的 `grep '^  [+-] '` 永远不匹配 ⇒ **新守卫一上线就是哑的**。这正是本文件
    反复警告的「守卫没人跑 == 没有守卫」的同族, 只是换成了「守卫跑了但结果被丢掉」。
    改为**反向枚举**: 除 _META_KEYS 外所有键都参与 diff(新增维度自动生效, 无需登记)。
    过滤掉非 list 值, 防未来新增标量字段把 diff 撑成恒真。
    """
    print("\n" + "=" * 70)
    print("DIFF (vs 上次快照) — 新增/删除的调用点/触发器/线程等")
    print("=" * 70)
    changed = False
    dims = sorted((set(prev) | set(cur)) - _META_KEYS)
    for dim in dims:
        pv, cv = prev.get(dim, []), cur.get(dim, [])
        if not isinstance(pv, list) or not isinstance(cv, list):
            continue        # 非清单值(未来新增的标量字段)不参与 diff
        p, c = set(pv), set(cv)
        added = sorted(c - p)
        removed = sorted(p - c)
        if added or removed:
            changed = True
            print(f"\n[{dim}]")
            for a in added:
                print(f"  + {a}")
            for r in removed:
                print(f"  - {r}")
    if not changed:
        print("\n(无变化)")
    return changed


def _print_report(steps: dict[str, list], counts: dict[str, int]):
    titles = {
        "call_sites": "② 调用图核对(枚举; 经闸判定需人肉调用链分析)",
        "write_surface": "① 写面穷举(写动词×目标表)",
        "dynamic": "③ 动态调用检查",
        "triggers": "④ 触发器/ORM 钩子",
        "threads": "⑤ 后台线程/异步",
        "ops_scripts": "⑥ 运维脚本直写目标表(全量)",
        "config_refs": "⑦ 配置文件函数名字符串",
        "write_surface_ext": "⑧ to_sql + f-string 插值表名(AST; 行正则结构上抓不到)",
    }
    for dim, items in steps.items():
        print(f"\n{'─' * 70}")
        print(f"{titles[dim]}  [{counts[dim]} 处]")
        print("─" * 70)
        for it in items:
            print("  " + it["text"])
        if not items:
            print("  (无)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-diff", action="store_true", help="跳过与上次快照的 diff")
    ap.add_argument("--no-save", action="store_true", help="不落快照(干跑)")
    args = ap.parse_args()

    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")

    core = _core_files()
    ops = _ops_files()

    steps = {
        "write_surface": step1_write_surface(core),
        "call_sites": step2_call_sites(core),
        "dynamic": step3_dynamic(core),
        "triggers": step4_triggers(core),
        "threads": step5_threads(core),
        "ops_scripts": step6_ops_scripts(ops),
        "config_refs": step7_config_refs(),
        # ⑧ (#69): to_sql + f-string 插值表名 —— 必须覆盖 core **和** ops:
        #    实测两个已知实例都在 ops 脚本里(_backtest_chase.py DROP VIEW /
        #    _fix_timestamps.py 生产库 DELETE), 只扫 core 会把它们漏掉。
        "write_surface_ext": step8_dynamic_writes(core + ops),
    }
    counts = {d: len(v) for d, v in steps.items()}

    print(f"核心代码扫描: {len(core)} 个 src/*.py; 运维脚本扫描: {len(ops)} 个(根目录+scripts, 直写目标表才列)")
    print(f"目标表: {ALL_TABLES}")
    _print_report(steps, counts)

    gate = _structural_gate_check()
    print(f"\n{'─' * 70}")
    print("结构判定(自动): 闸是否在 place_order 内且先于 execute_buy/sell")
    print("─" * 70)
    if gate["ok"]:
        print(f"  PASS: def place_order@{gate['def']} < 闸@{gate['gate']} < "
              f"execute_buy@{gate['buy']} / execute_sell@{gate['sell']}")
    else:
        print(f"  FAIL: def={gate['def']} gate={gate['gate']} "
              f"buy={gate['buy']} sell={gate['sell']}")
    print("  ⚠ 结构判定只证明闸在 place_order 内; 每个调用点的 broker 类型绑定见下方 ast 调用链")

    chain = _ast_callgraph()
    print(f"\n{'─' * 70}")
    print(f"调用链判定(ast 静态回溯)  [{len(chain)} 处 place_order 调用]")
    print("─" * 70)
    for r in chain:
        if r["verdict"] == "经闸":
            print(f"  经闸    {r['file']}:{r['line']}  {r['var']}.place_order")
        else:
            print(f"  ⚠未判定  {r['file']}:{r['line']}  {r['var']}.place_order → {r['verdict']}")
    if not chain:
        print("  (无)")

    snap = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "audit_version": 3,
        "note": "七步法机器清单, 见 scripts/audit_write_paths.py; diff 用 key 集合",
        "judgment": {
            "structural_gate": "自动(闸在 place_order 内且先于 execute_buy/sell)",
            "call_chain": "ast 静态回溯(经闸/未判定需人肉), 见 callgraph 维度",
            "method": "枚举自动 + 结构判定自动 + 调用链 ast 半自动(未判定仍需人肉)",
        },
    }
    for dim in steps:
        snap[dim] = [it["key"] for it in steps[dim]]
    snap["callgraph"] = [f"{r['verdict']}::{r['file']}:{r['line']}::{r['var']}" for r in chain]

    no_baseline = False
    if not args.no_diff:
        prev = _load_prev()
        if prev:
            _print_diff(prev, snap)
        else:
            # ⚠ backlog #66 洞①(2026-09-20 修): 这里原本只 print 一行警告就
            #   `return 0`, 而 pre-commit hook 的放行判据是
            #   `grep -qE '^  [+-] '` —— 无基准时 diff 一行都不打印 ⇒ 匹配不到
            #   ⇒ **exit 0 放行**。于是一个 `git rm --cached docs/write-path-audit.snapshot.json`
            #   就把全仓库的写面闸门永久关掉, 且没有任何提交会被拦。
            #   本函数自己的 docstring 早就写明这条路径要「fail-loud」:
            #   `_load_prev` 的注释是「由调用方 fail-loud 提示「无基准, diff 跳过」」——
            #   实现与它声明的设计相反 ⇒ 按**缺陷**处理(不是「设计如此」)。
            #   修法: 返回独立退出码 3, 由 hook 判「无法判定 ⇒ 拦」。
            #   保留可读提示(人直接跑脚本时仍看得懂怎么建基准)。
            print("\n⚠ 无 HEAD 基准(快照尚未 commit) — diff **无法计算** ⇒ 退出码 3。")
            print("  本次落盘快照即建立基准; 之后改动才会被 pre-commit hook 真对比。")
            print("  (若此刻并非首次, 说明快照文件未被 git 跟踪, 需 git add + commit 建立基准)")
            print("  建基准的正确流程(与 hook 顶部注释一致):")
            print("    python scripts/audit_write_paths.py --no-diff   # 落盘新基准")
            print("    git add docs/write-path-audit.snapshot.json")
            print("    git commit --no-verify                          # 快照单独提交")
            no_baseline = True

    if not args.no_save:
        # ⚠ 2026-09-20 **重切基线的前置判据**（采纳 `fix-data-layer` 的提议，team-lead 落地）
        #   若「被扫路径」有**未提交改动**，此刻写快照会把它**吃进基线**
        #   ⇒ 那部分改动之后**再也无法被本闸门发现**（基线已经 bless 了它）。
        #   ⚠ 真实先例：09-20 13:38:36 的重切跑在别人 #107 改动**还在工作区**时 ——
        #     那次**良性**（那人当时已改完；提交后重扫与 HEAD 基线逐 key 相同），
        #     但**机制上**它可以把「半成品」固化成基线。
        #   ⇒ 本条**只警告不阻断**：有时确实需要在脏工作区刷新（如刚改完还没提交），
        #     判断权留给执行者；但**必须让它知道自己在 bless 什么**。
        try:
            import subprocess as _sp
            _p = _sp.run(["git", "status", "--porcelain"], cwd=str(ROOT),
                         capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=20).stdout
            _dirty = []
            for _l in _p.splitlines():
                _path = _l[3:].strip().strip('"')
                if (_path.startswith(("src/", "scripts/", "tests/"))
                        or ("/" not in _path and _path.endswith(".py"))):
                    _dirty.append(_l)
            if _dirty:
                print(f"\n⚠ **前置判据不满足**：被扫路径有 **{len(_dirty)}** 个未提交改动 ——")
                print("   此刻写快照会**把它们一起 bless 进基线**；那部分改动之后本闸门发现不了。")
                print("   建议：先提交它们；或在**确认已定版**后再刷。")
                for _l in _dirty[:8]:
                    print(f"     {_l}")
                if len(_dirty) > 8:
                    print(f"     … 另 {len(_dirty) - 8} 项")
                print("   （只警告不阻断 —— 判断权在执行者。）")
        except Exception:
            pass                      # 判据本身失败不阻断刷新（保守：与改动前一致）
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n快照已写: {SNAPSHOT}")
    return 3 if no_baseline else 0


if __name__ == "__main__":
    sys.exit(main())
