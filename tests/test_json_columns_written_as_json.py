# -*- coding: utf-8 -*-
"""守卫**类别**：凡以 `_json` 结尾的列/字段，⛔ 不许用 `str(...)` 落库（那是 Python repr，不是 JSON）。

## 为什么有它

`W48` 由分片报出**一列**（`entities_json`，非法 1,823/2,711）。我按本仓准则
「**修『一类』要全文复查**」做普查 ⇒ 实的是一**类**：`src/data/pipeline.py` **5 处**
（`:977 tags_json` · `:1033 keywords_json` · `:1034 entities_json` · `:1055/:1056 affected_*_json`），
且**分片没报的那一列更糟** —— `keywords_json` **2,711/2,711（100%）非法**。
⇒ 只修被报的那一列就是「**半个修复**：把看得见的噪声换成看不见的污染」。

## 为什么用 AST 而不是正则

本项目已实测：「**守卫『类别』而非『形状』—— 正则扫写法形状换个拼写就失效**」。
⇒ 这里按 **AST** 看**语法结构**（关键字实参 / 赋值 / 字典键），
⛔ 不匹配字符串形状 ⇒ 换空格、换引号、换换行都照样命中。

## 自证

`test_guard_is_not_vacuous` 拿**已知坏样本**（合成源码）喂一遍 ⇒ 必须报出来。
⛔ 否则「零命中」与「守卫没跑」不可区分。
"""
import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _is_str_call(node) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "str"


def offenders(tree) -> list[tuple[int, str]]:
    """返回 `(行号, 名字)` —— 凡 `<名字以 _json 结尾> = str(...)` 的三类写法。"""
    bad = []
    for n in ast.walk(tree):
        # ① 关键字实参:  f(tags_json=str(x))
        if isinstance(n, ast.Call):
            for kw in n.keywords:
                if kw.arg and kw.arg.endswith("_json") and _is_str_call(kw.value):
                    bad.append((kw.value.lineno, kw.arg))
        # ② 赋值:  tags_json = str(x)
        if isinstance(n, ast.Assign):
            for t in n.targets:
                name = getattr(t, "id", None) or getattr(t, "attr", None)
                if name and name.endswith("_json") and _is_str_call(n.value):
                    bad.append((n.value.lineno, name))
        # ③ 字典字面量:  {"tags_json": str(x)}
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str) \
                        and k.value.endswith("_json") and _is_str_call(v):
                    bad.append((v.lineno, k.value))
    return bad


def test_no_json_column_is_written_with_str():
    """⛔ 主判据：`src/` 下不许有 `*_json = str(...)`。"""
    all_bad = []
    for p in sorted(SRC.rglob("*.py")):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue                      # 语法错的文件不归本闸管（另有编译闸）
        for lineno, name in offenders(tree):
            all_bad.append("%s:%d  %s = str(...)" % (p.relative_to(ROOT).as_posix(), lineno, name))
    assert not all_bad, (
        "以下位置把 `*_json` 用 `str()` 落库（那是 Python repr，⛔ 不是 JSON ⇒ 任何 `json.loads` 必抛）：\n  "
        + "\n  ".join(all_bad)
        + "\n⇒ 改成 `json.dumps(x, ensure_ascii=False)`（⛔ 别加 `default=str`：那会静默字符串化）。")


def test_guard_is_not_vacuous():
    """⚠ **自证**：拿已知坏样本喂一遍 ⇒ 三类写法**都**必须被报出来。"""
    bad_src = (
        "f(tags_json=str(x))\n"
        "entities_json = str(y)\n"
        "d = {'keywords_json': str(z)}\n"
        "ok_json = json.dumps(w)          # 正例：不许误报（值是 json.dumps）\n"
        "other_name = str(v)              # 正例：名字不以 _json 结尾 ⇒ 不归本闸管\n"
    )
    found = {name for _, name in offenders(ast.parse(bad_src))}
    # ⚠ 我第一版这里写的是 `not_json = str(v)` 当「不归本闸管」的正例 —— **自相矛盾**：
    #   `not_json` 也是以 `_json` 结尾 ⇒ 闸**报它是对的**，错的是我的期望值。
    #   ⇒ 正例必须用一个**真的不以 `_json` 结尾**的名字。
    assert found == {"tags_json", "entities_json", "keywords_json"}, (
        "自证失败：三类写法未全被报出（实际 %r）" % found)
