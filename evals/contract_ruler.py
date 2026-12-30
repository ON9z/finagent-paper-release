# -*- coding: utf-8 -*-
"""输出**契约**判据（严格版）—— `evals/run.py:_score_format` 的补强，⛔ 不动 run.py。

## 为什么要有这一件
`_score_format`（run.py:193）只查**键存在 + 顶层类型**：
- 值是什么**不看**；枚举**不看**；数组长度**不看**；嵌套**不递归**。
实测后果（`scripts/_scorer_strength.py`）：`S7_format` **18/18 把叶子值全清空仍判对**
⇒ 那条判据**不含任何内容证据**。

本件按 `docs/audit-20261023/output-contract-axis-20261023.md` §4.3 的规格实现严格版。

## ⭐ 一条硬不变式（本件存在的理由）
**任何一道题，把叶子值全部清空（同类型空值）后，⛔ 必须判错。**
若某个 spec 允许空白通过 ⇒ 那个 spec 没读内容 ⇒ 它在生成时就被拒绝（见 `assert_spec_strict`）。

## spec 形状
```python
{
  "required": {<键>: <field>},
  "allow_extra": False,        # 默认拒绝多余键
}
field = {
  "type": "string"|"number"|"integer"|"boolean"|"object"|"array",
  "enum": [...],               # 可选：值必须在其中
  "value": <标量>,             # 可选：精确匹配（用 run._norm 归一）
  "min_len": int,              # 可选：string 的字符数 / array 的元素数
  "max_len": int,
  "min": num, "max": num,      # 可选：number 范围
  "fields": {...},             # object 专用（递归）
  "allow_extra": bool,         # object 专用
  "items": <field>,            # array 专用
}
```

⚠ `bool` 是 `int` 的子类 ⇒ **必须先判 bool**（`scripts/_scorer_strength.py` 踩过）。
"""
from __future__ import annotations

import pathlib
import sys

try:  # 唯一事实源：归一函数**不复制**（准则 32）
    from run import _norm
except ImportError:  # 从仓根 import 本模块时
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from run import _norm

PY = {"string": str, "number": (int, float), "integer": int, "boolean": bool,
      "object": dict, "array": list, "null": type(None)}


def _type_ok(v, t: str) -> bool:
    if t == "null":
        return v is None
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "boolean":
        return isinstance(v, bool)
    py = PY.get(t)
    return py is not None and isinstance(v, py)


def _check_field(v, f: dict, path: str, errs: list) -> None:
    t = f.get("type")
    if t not in PY:
        errs.append(f"{path}: spec 里未知类型 {t!r}（⛔ 拒绝静默放行）")
        return
    if not _type_ok(v, t):
        errs.append(f"{path}: 类型错 期望 {t} 实得 {type(v).__name__}")
        return
    if "enum" in f and v not in f["enum"]:
        errs.append(f"{path}: 值不在枚举内 {v!r} ∉ {f['enum']}")
    if "value" in f:
        if t == "array":
            # ⚠ 逐元素比：`_norm(list)` 会退化成 `str(list)`，
            #   于是 `11.3` 与 `11.30`（数值同一个数）被判不等 —— 那是**假**的类型巧合。
            exp = f["value"]
            if len(v) != len(exp):
                errs.append(f"{path}: 元素数 {len(v)} ≠ 期望 {len(exp)}")
            else:
                for i, (a, b) in enumerate(zip(v, exp)):
                    if _norm(a) != _norm(b):
                        errs.append(f"{path}[{i}]: 值错 期望 {b!r} 实得 {a!r}")
                        break
        elif _norm(v) != _norm(f["value"]):
            errs.append(f"{path}: 值错 期望 {f['value']!r} 实得 {v!r}")
    if t == "number" or t == "integer":
        if "min" in f and v < f["min"]:
            errs.append(f"{path}: {v} < min {f['min']}")
        if "max" in f and v > f["max"]:
            errs.append(f"{path}: {v} > max {f['max']}")
    if t in ("string", "array"):
        n = len(v)
        if "min_len" in f and n < f["min_len"]:
            errs.append(f"{path}: 长度 {n} < min_len {f['min_len']}")
        if "max_len" in f and n > f["max_len"]:
            errs.append(f"{path}: 长度 {n} > max_len {f['max_len']}")
    if t == "array" and "items" in f:
        for i, x in enumerate(v):
            _check_field(x, f["items"], f"{path}[{i}]", errs)
    if t == "object":
        sub = f.get("fields") or {}
        for k, sf in sub.items():
            if k not in v:
                errs.append(f"{path}.{k}: 缺字段")
            else:
                _check_field(v[k], sf, f"{path}.{k}", errs)
        if not f.get("allow_extra", False):
            extra = sorted(set(v) - set(sub))
            if extra:
                errs.append(f"{path}: 多了不该有的字段 {extra}")


def score(resp, spec: dict) -> tuple[bool, str]:
    """→ (ok, why)。`resp` 是**顶层 JSON 对象**（已解析）。"""
    if not isinstance(resp, dict):
        return False, "顶层的输出不是 JSON 对象"
    errs: list = []
    req = spec.get("required") or {}
    for k, f in req.items():
        if k not in resp:
            errs.append(f"$.{k}: 缺必填键")
        else:
            _check_field(resp[k], f, f"$.{k}", errs)
    if not spec.get("allow_extra", False):
        extra = sorted(set(resp) - set(req))
        if extra:
            errs.append(f"$: 多了不该有的键 {extra}")
    if errs:
        return False, errs[0] + (f"（共 {len(errs)} 处）" if len(errs) > 1 else "")
    return True, "契约全对"


# ─────────────────────────── 生成期不变式 ───────────────────────────
def blank_leaves(x):
    """同类型空值；键全保留。⚠ bool 是 int 的子类，必须先判 bool。"""
    if isinstance(x, dict):
        return {k: blank_leaves(v) for k, v in x.items()}
    if isinstance(x, list):
        return []
    if isinstance(x, bool):
        return False
    if isinstance(x, (int, float)):
        return 0
    if isinstance(x, str):
        return ""
    return None


def skeleton(spec_field: dict):
    """按 spec 造一个**全清空**的应答，用来验「清空必须判错」。"""
    t = spec_field.get("type")
    if t == "object":
        return {k: skeleton(f) for k, f in (spec_field.get("fields") or {}).items()}
    if t == "array":
        return []
    if t == "boolean":
        return False
    if t in ("number", "integer"):
        return 0
    return ""


def assert_spec_strict(spec: dict, tid: str = "?") -> None:
    """⭐ 硬不变式：**把叶子全清空后必须判错**。否则这个 spec 不读内容 ⇒ 拒绝。

    ⚠ 只对「整份应答被清空」这一种突变；不替代逐题的 `_scorer_strength` 突变测试。
    """
    blank = {k: skeleton(f) for k, f in (spec.get("required") or {}).items()}
    ok, why = score(blank, spec)
    if ok:
        raise SystemExit(f"⛔ {tid}: 全清空后仍判**对** ⇒ 这个 spec 不读内容（S7_format 同病）")


def selftest() -> int:
    bad = 0
    n = 0

    def chk(name, cond, extra=""):
        nonlocal bad, n
        n += 1
        print(("  ✓ " if cond else "  ✗ ") + name + ("  " + extra if extra else ""))
        if not cond:
            bad += 1

    S = {"required": {
        "name": {"type": "string", "value": "贵州茅台", "min_len": 2},
        "yoy": {"type": "number", "value": 43.56, "min": -100, "max": 1000},
        "flag": {"type": "boolean", "value": True},
        "tags": {"type": "array", "min_len": 2, "items": {"type": "string", "enum": ["白酒", "消费"]}},
        "meta": {"type": "object", "fields": {"n": {"type": "integer", "value": 3}}},
    }}

    good = {"name": "贵州茅台", "yoy": 43.56, "flag": True,
            "tags": ["白酒", "消费"], "meta": {"n": 3}}
    chk("① 全对 ⇒ 过", score(good, S)[0])
    # ② 是**契约本意**，⛔ 不是宽松项：`build_prompt` 对 extract 明写「数值字段只填数字，
    #    不要带 % 或单位」⇒ number 字段给 "43.56%" 是**违约**，必须红。
    chk("② number 字段给 '43.56%' ⇒ 红（契约要求纯数字）", not score(dict(good, yoy="43.56%"), S)[0])
    chk("②b number 字段给数值字符串 '43.56' ⇒ 也红（类型就是类型）",
        not score(dict(good, yoy="43.56"), S)[0])
    # ②c 归一的**实际边界**（照 `run.py:58` 的冻结行为写，⛔ 不美化）：
    #     `.strip("　")` 只剥两端、`.replace(" ","")` 只剥 ASCII 空格
    #     ⇒ **正文里的全角空格不折**。这是已知限制，⛔ 不改冻结文件。
    S_norm = {"required": {"k": {"type": "string", "value": "Net Outflow"}}}
    chk("②c string 字段容忍 ASCII 空格与大小写（_norm 的用处）",
        score({"k": "  net outflow "}, S_norm)[0])
    chk("②d 正文含全角空格 ⇒ 冻结点判**红**（已知限制，照实断言）",
        not score({"k": "net　outflow"}, S_norm)[0])
    chk("③ 值错 ⇒ 红", not score(dict(good, name="五粮液"), S)[0])
    chk("④ 枚举外 ⇒ 红", not score(dict(good, tags=["白酒", "电子"]), S)[0])
    chk("⑤ 数组太短 ⇒ 红", not score(dict(good, tags=["白酒"]), S)[0])
    chk("⑥ 多余顶层键 ⇒ 红", not score(dict(good, extra=1), S)[0])
    chk("⑦ 嵌套里值错 ⇒ 红", not score(dict(good, meta={"n": 4}), S)[0])
    chk("⑧ bool 冒充 number ⇒ 红", not score(dict(good, yoy=True), S)[0])
    chk("⑨ number 当 boolean ⇒ 红", not score(dict(good, flag=1), S)[0])
    chk("⑩ 非对象 ⇒ 红", not score(["x"], S)[0])
    chk("⑪ 全清空 ⇒ 红（本件的存在理由）", not score(blank_leaves(good), S)[0])

    # ⑪b/⑪c 数组**逐元素**归一（⛔ 不是 str(list)）
    SA = {"required": {"xs": {"type": "array", "value": [1.0, 2.5], "min_len": 2}}}
    chk("⑪b 数组 1 与 1.0 / 2.5 与 2.50 视为同一个数 ⇒ 过",
        score({"xs": [1, 2.50]}, SA)[0])
    chk("⑪c 数组元素值错 ⇒ 红", not score({"xs": [1, 2.6]}, SA)[0])
    chk("⑪d 数组顺序错 ⇒ 红", not score({"xs": [2.5, 1.0]}, SA)[0])

    # ⑫ 反向自证：一个**故意放水**的 spec（只有键、无内容约束）必须被 assert_spec_strict 拒
    loose = {"required": {"a": {"type": "string"}}}
    try:
        assert_spec_strict(loose, "LOOSE")
        chk("⑫ 放水 spec 被拒", False, "⛔ 没被拒 —— 不变式失效")
    except SystemExit:
        chk("⑫ 放水 spec 被拒", True)
    # ⑬ 正向自证：严格 spec 不被拒
    try:
        assert_spec_strict(S, "STRICT")
        chk("⑬ 严格 spec 通过生成闸", True)
    except SystemExit as e:
        chk("⑬ 严格 spec 通过生成闸", False, str(e))

    print("\n自测 %d 项 · 失败 %d" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
