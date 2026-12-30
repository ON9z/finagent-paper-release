# -*- coding: utf-8 -*-
"""因子沙箱【白名单审计模式】—— **只记录，不阻塞**（2026-09-24，第一阶段）。

## 它是什么，不是什么

⚠ **是**：一个**纯审计**验证器 —— 对**已经写出来的因子代码**判「若启用白名单会不会被拒」，
   并把结论**记进日志**，⛔ **绝不改变任何执行结果**。

⛔ **不是**：执行前的硬验证。⚠ **那是【第二阶段】**，且**必须先有本阶段累积的误杀率**
   （⚠ 用户 09-24 定的：<10% 才切；⚠ 且**4 周内样本 <50 则不做第二阶段决策**）。

⚠⚠ **表述纪律（用户 09-24 订正）**：⛔ 不要写「**零行为影响**」——
   ✅ 正确说法是「**对【生产执行路径】零影响**」。
   ⚠ 因为它**耗计算资源、产日志**，而且**可能影响开发者行为**（看到日志去改代码）。

## 四条规则（**实测得来，见 `docs/sandbox-whitelist-draft-20260924.md`**）

| # | 规则 | 实测依据 |
|---|---|---|
| **①** | **属性链深度必须 = 1** | 11 样本深度分布 `{1: 187}`，深度≥2 的 **0 个** ⇒ 0 误杀 |
| **②** | **属性名不以 `_` 开头** | 下划线开头的属性/调用 **0 个** ⇒ 0 误杀 |
| **③** | **import 限 `{pandas, numpy}`** | ⚠ 实测 **11/11 都要 `pandas`/`numpy`** ⇒ 「拒绝 import」是错的 |
| **④** | **调用目标 ∈ 名单 A** | 实测 20 个（见下）|

⚠⚠ **①② 合起来挡的是属性链绕过**（`pd.io.common.os.system(...)` —— 中间属性全不以 `_` 开头，
   而**深度 ≥2 就超出 `pd`** 了）。⚠ **而 ①② 挡不住 `pd.read_csv`（深度 1）** ⇒ **③④ 缺一不可。**

## ⚠⚠ 本文件的一条实伤（2026-09-24，**由本模块自己的测试抓到**）

`classes` 第一版是这么派生的：
```python
for k, v in _MARK.items():
    if r.startswith(k) or r.startswith("危险目标"):   # ⚠ 这个 or 挂在【每个】k 上
        seen.append(v); break                        # ⇒ 字典第一个键 "①" 就短路 → 取到 "B"
```
⇒ ⚠ **凡不以 `①②③④` 开头的原因串，全被归进 `B`。** 实测 `eval("1")` ⇒
   `reason_class="C"`（对）**而** `classes=["B"]`（错）—— ⚠ **两个字段说的不是一回事，而人是看不出的**
   （⚠ 而 `classes` 正是「拒绝原因分布」那个**第二阶段唯一决策依据**的量）。
⚠ **根因形状**：① 同一真相写在 **6 个赋值点** ⇒ 必然漂移；② 修正只挂在**一条**原因串上（半个修复）。
✅ **修法**：`_MARK_TO_CLASS` **一张表** + `_finalize()` **一个出口** + 认不出标记的记 **`"?"`**
   （⚠ **默认拒绝**：⛔ 不许静默丢进任何一类）。

## ⚠⚠ `allowed` 是**三值**，⛔ 不是布尔

| 值 | 含义 | 何时 |
|---|---|---|
| `True` | **确定可放** | 无任何原因串 |
| `False` | **确定该拒** | 有原因串（含语法错）|
| `None` | **判不了** | **验证器自己出错 / 超时** |

⚠ **为什么必须分开后两者**：把它记成 `False` ⇒ 会被「**误杀率**」算成一次误杀 ——
   ⚠ **而误杀率是第二阶段【唯一】决策依据（用户 09-24）**
   ⇒ **验证器的失败会污染它自己的准入门槛**（⚠ 且是**往"该切换"的方向**偏，最坏的一种）。

## 接线（第一阶段）

⚠ 由 `src/agent/factor_generator.py::FactorGenerator._wl_probe` 在**每条生成候选**上调用一次，
   结论写进 `rec["wl_audit"]`（落在既有的 `generation_audit.jsonl`）—— ⛔ **不参与任何判定**。
⚠ 消费方 = `scripts/wl_audit_metrics.py`（⚠ **没有消费者 = 死代码**，而注释会持续说谎）。

## ⚠ 本模块**不做**的
- ⛔ **不防库漏洞**（pandas/numpy CVE）—— 那需 OS 级隔离（seccomp/namespaces），**另一量级工程**
- ⛔ **不判语义**（未来函数是 `ast_scan_future` 的事，两者维度不同）
"""

from __future__ import annotations

import ast
import threading
import time

# ⚠ 名单 A：调用目标（实测 20 个 + 用户 09-24 指出的同类常见）
LIST_A_CALLS = {
    # 实测出现的 20 个
    "Series", "arange", "clip", "copy", "ewm", "fillna", "groupby", "len", "mean",
    "pct_change", "rank", "replace", "reset_index", "rolling", "shift",
    "sort_values", "std", "sum", "transform", "where",
    # 用户 09-24 指名纳入的同类常见（⚠ 未实测，标此）
    "quantile", "cumsum", "expanding", "diff", "abs", "agg", "apply",
}
# ⚠ 名单 D：import 白名单（⚠ 实测 11/11 都要这两个）
LIST_D_IMPORTS = {"pandas", "numpy"}

# ⚠ 名单 C：危险目标（**按能力分类**，⛔ 不按名字 —— 按名字列举=与黑名单同病）
#   ⚠ 这里只列【最容易撞上】的几类；⚠ 完整分类见 docs/sandbox-whitelist-draft-20260924.md §三
LIST_C_DANGER = {
    "open", "exec", "eval", "compile", "__import__", "getattr", "setattr",
    "vars", "globals", "locals", "input", "breakpoint",
}
TIMEOUT_MS = 500

# ⚠⚠ **标记 → 类 的【唯一】映射表** —— 每写一条 reason，**必须**以一个标记开头。
#   ⛔ 这张表是 `classes` / `reason_class` 的**唯一**来源（⚠ 别在别处再赋一次类）。
_MARK_TO_CLASS: tuple[tuple[str, str], ...] = (
    ("①", "B"), ("②", "B"), ("③", "D"), ("④", "A"), ("危险目标", "C"),
    ("语法错误", "syntax"), ("验证超时", "timeout"), ("验证器错误", "verifier_error"),
)
# ⚠ 认不出标记时的类 —— **默认拒绝**：⛔ 不许静默归入既有类（⚠ 那正是第一版的病）
CLASS_UNKNOWN = "?"


def _deepest_chain(node: ast.Attribute) -> tuple[int, str]:
    """返回 (属性链深度, 链形字符串)。"""
    parts, cur, d = [], node, 0
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
        d += 1
    base = cur.id if isinstance(cur, ast.Name) else "?"
    return d, base + "." + ".".join(reversed(parts))


def _module_roots(tree: ast.AST) -> set[str]:
    """本文件里**绑定到模块的**名字（`import pandas as pd` ⇒ `pd`）。

    ⚠ 从代码**自己**的 import 语句导出，⛔ 不硬编码 `{"pd","np"}` ——
      硬编码等于假设「LLM 永远用这两个别名」，而那个假设没人看着。
    """
    roots: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                roots.add(a.asname or a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                roots.add(a.asname or a.name)
    return roots


def _finalize(out: dict, t0: float) -> dict:
    """⭐⭐ **所有 return 路径【必须】经过这里** —— ⛔ 不许有第二处设 `classes`/`allowed`。

    ⚠ 来历（2026-09-24 实伤）：`classes` 与 `reason_class` 曾各写各的，
      实测出现 `reason_class="C"` 而 `classes=["B"]` —— ⚠ **两个字段互相矛盾，且无人在看**。
      ⇒ 现在 `reason_class` 是 `classes[0]` 的**投影**，⛔ 不是独立赋值。
    """
    seen: list[str] = []
    for r in out["reasons"]:
        hit = ""
        for mark, cls in _MARK_TO_CLASS:
            if r.startswith(mark):
                hit = cls
                break
        if not hit:
            hit = CLASS_UNKNOWN      # ⚠ 默认拒绝：不认识的原因【必须可见】
        if hit not in seen:
            seen.append(hit)
    out["classes"] = seen
    out["reason_class"] = seen[0] if seen else ""
    # ⚠⚠ 三值：**验证器自己坏了 / 超时** ⇒ `allowed = None`（**判不了**），⛔ 不是 False。
    #   ⚠ 理由：记成 False 会被「误杀率」算成一次**误杀** —— 而误杀率是
    #     第二阶段【唯一】决策依据（用户 09-24）⇒ ⚠ **验证器的失败会污染它自己的准入门槛。**
    #   ⚠ 形状：`None`="我不确定" · `False`="我确定该拒" · `True`="我确定可放" —— ⛔ 不许合并前两者。
    _VERIFIER_FAILED = {"verifier_error", "timeout"}
    out["allowed"] = None if (out["verifier_error"] or (_VERIFIER_FAILED & set(seen))) \
        else (not out["reasons"])
    out["elapsed_ms"] = (time.perf_counter() - t0) * 1000
    return out


def audit(code: str, variant: str = "v2") -> dict:
    """判「若启用白名单会不会被拒」。**⛔ 从不抛异常** —— 任何问题都变成返回值。

    ⚠ 条件①（用户 09-24）：异常**不传播** ⇒ 记 `verifier_error`，⛔ 不冒泡。

    ## ⚠⚠ `variant` —— 规则① 的两套写法（2026-09-24 实测逼出来的）

    | variant | 规则① | 实测 |
    |---|---|---|
    | `"v1"` | **深度 > 1 一律拒** | ⚠⚠ **误杀 `df.close.abs()`**（它明明在名单 A 里）——`df.close.rolling(5).mean()` 深度 **3**，**整类杀死** |
    | `"v2"` | 深度 > 1 **且根是 import 别名** 才拒 | ✅ `df.close.abs()` 放（根 `df` 是数据变量）· ✅ `pd.io.common.os.system` 仍拒（根 `pd` 是模块）|

    ⚠ **v1 的来历**：11 个样本实测深度分布 `{1: 187}`、深度≥2 **0 个** ⇒ 我判定「一律拒深度>1，0 误杀」。
    ⚠⚠ **那个结论只在【那批样本的书写风格】上成立** —— 它们恰好全用 `df["close"]` **下标**写法；
       换成 `df.close` **属性**写法，同样的因子立刻变深度 2 ⇒ **被拒**。
    ⇒ ⚠ **规则① 的形状是照着样本长出来的，不是照着「安全代码」这个类（同族准则 18）。**
    ⚠ 而**新样本量不出真实频率**（11 个全是**被拒**文件，⛔ 不是"好因子代码"的样本）
    ⇒ ⭐ **所以【两套都算、都记】**：把「哪套规则对」这个设计争论，交给**真实样本**去回答，
       ⛔ 不由我按一批有偏样本拍板。
    """
    variant = "v1" if str(variant).lower() == "v1" else "v2"
    t0 = time.perf_counter()
    out: dict = {"allowed": False, "reasons": [], "classes": [], "reason_class": "",
                 "depth_max": 0, "verifier_error": "", "elapsed_ms": 0.0,
                 "variant": variant}
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        out["reasons"].append(f"语法错误: {e}")
        return _finalize(out, t0)
    except Exception as e:                                  # ⚠ 条件①：不传播
        out["reasons"].append(f"验证器错误: {type(e).__name__}: {e}")
        out["verifier_error"] = f"{type(e).__name__}: {e}"
        return _finalize(out, t0)

    mod_roots = _module_roots(tree)      # ⚠ v2 的规则① 要用：哪些名字是【模块】
    try:
        for n in ast.walk(tree):
            if (time.perf_counter() - t0) * 1000 > TIMEOUT_MS:
                out["reasons"].append(f"验证超时(>{TIMEOUT_MS}ms)")
                return _finalize(out, t0)

            # ③ import 白名单
            if isinstance(n, ast.Import):
                for a in n.names:
                    root = a.name.split(".")[0]
                    if root not in LIST_D_IMPORTS:
                        out["reasons"].append(f"③ import 不在白名单: {a.name}")
            elif isinstance(n, ast.ImportFrom):
                root = (n.module or "").split(".")[0]
                if root not in LIST_D_IMPORTS:
                    out["reasons"].append(f"③ from-import 不在白名单: {n.module}")

            elif isinstance(n, ast.Attribute):
                attr = n.attr
                if attr.startswith("_"):                       # ② dunder/私有
                    out["reasons"].append(f"② 下划线开头的属性: .{attr}")
                    continue
                d, chain = _deepest_chain(n)
                out["depth_max"] = max(out["depth_max"], d)
                # ⚠ ① 两套写法（见 docstring 的表）：v1 一律拒深度>1；v2 只拒【根是 import 别名】的
                root = chain.split(".")[0]
                if d > 1 and (variant == "v1" or root in mod_roots):
                    out["reasons"].append(f"① 属性链深度 {d}>1: {chain}")

            elif isinstance(n, ast.Call):
                fn = n.func
                nm = fn.id if isinstance(fn, ast.Name) else (
                    fn.attr if isinstance(fn, ast.Attribute) else None)
                if nm and nm in LIST_C_DANGER:                  # 名单 C
                    out["reasons"].append(f"危险目标(名单C): {nm}")
                elif nm and isinstance(fn, ast.Attribute) and nm not in LIST_A_CALLS:
                    out["reasons"].append(f"④ 调用目标不在名单A: .{nm}")
    except Exception as e:                                     # ⚠ 条件①：不传播
        out["reasons"].append(f"验证器错误: {type(e).__name__}: {e}")
        out["verifier_error"] = f"{type(e).__name__}: {e}"
        return _finalize(out, t0)

    return _finalize(out, t0)


def _blank(reason: str, cls: str, t0: float) -> dict:
    """造一个「验证器本身没跑成」的返回 —— ⚠ `allowed` 会是 `None`（判不了）。"""
    return _finalize({"allowed": False, "reasons": [reason], "classes": [],
                      "reason_class": cls, "depth_max": 0,
                      "verifier_error": reason if cls == "verifier_error" else "",
                      "elapsed_ms": 0.0, "variant": "?"}, t0)


def audit_nonblocking(code: str, variant: str = "v2", timeout_ms: int = TIMEOUT_MS) -> dict:
    """在**独立守护线程**里跑 `audit`；超时即返回「判不了」。**⛔ 从不抛异常**。

    ⚠ 用户 09-24 条件①（**完全隔离**）：审计器**卡住不许拖住生成管线** ——
      `audit()` 内部虽有 500ms 的**逐节点**检查，但那只覆盖遍历；
      ⚠ `ast.parse` 本身若卡住（超大/畸形输入），内部检查**一次也不会跑到**。
      ⇒ 线程级 join 是**兜外层**，两者不是重复（⚠ 一个管遍历、一个管解析）。

    ⚠ 为什么超时给 `allowed=None`：**「判不了」≠「拒绝」**（见 `_finalize` 的三值注释）。
    """
    t0 = time.perf_counter()
    box: dict = {}

    def _run() -> None:
        try:
            box["r"] = audit(code, variant=variant)
        except BaseException as e:          # ⚠ 含 SystemExit/KeyboardInterrupt：一律吞掉
            box["err"] = f"{type(e).__name__}: {e}"

    th = threading.Thread(target=_run, daemon=True, name="wl-audit")
    th.start()
    th.join(timeout_ms / 1000.0)
    if th.is_alive():
        # ⚠ 线程留着不管（daemon ⇒ 不挡退出）；⛔ 不 join 第二次（那正是我们要避免的阻塞）
        return _blank(f"验证超时(>{timeout_ms}ms 线程级)", "timeout", t0)
    if "err" in box:
        return _blank(f"验证器错误: {box['err']}", "verifier_error", t0)
    return box.get("r") or _blank("验证器未返回结果", "verifier_error", t0)
