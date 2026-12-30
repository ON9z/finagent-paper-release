# -*- coding: utf-8 -*-
"""`check_summary_consistency.py` 的「新增因子未分类」守卫（2026-09-19）。

## 修的缺陷：守卫被自己的下游击穿

`main()` 早就**正确地检测**了「新增因子未分类」：

```python
undim = factors - set(DIMENSIONS)
if undim:
    errors.append(f"维度缺失(新增因子未分类): {sorted(undim)}")   # ← 已经 append 了
dim_cnt = Counter(DIMENSIONS[f] for f in factors)                # ← 紧接着无条件执行
```

⇒ 第二行 `KeyError` 在**错误已被 append 之后**炸掉 ⇒ 用户看到的是 traceback，
**不是**那条清晰的「维度缺失」消息。**错误信息写好了，却永远到不了用户眼前。**

实测触发（09-19 登记 11 个研究轨因子后）：
```
$ python scripts/check_summary_consistency.py
KeyError: 'idio_vol'
```

⇒ 修：改 `.get(f, "未分类")`。未知维度落进独立桶，加总仍 `== n`，
错误照走 `errors` 列表 —— **报告输出了，退出码也对了**。

## 为什么本测试必须存在

`work-style-guard-must-fail-on-known-bad`：「新写的守卫必须拿**已知坏版本**喂一遍
证明它会 FAIL」。这个 self-check **从没被喂过**「新增因子未分类」的场景，
所以没人发现它会崩而不是报错 —— 一个从未被打过靶子的守卫，等于没有。

本文件就是那个靶子：**下面的测试就是「新增因子未分类」这个已知坏版本本身。**
"""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "check_summary_consistency", _ROOT / "scripts" / "check_summary_consistency.py")
csc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(csc)


def test_missing_dimension_reports_error_instead_of_crashing(monkeypatch, capsys):
    """**已知坏版本**：抽掉一个已登记因子的维度 ⇒ 必须**报错**，不得 `KeyError`。

    修复前：`Counter(DIMENSIONS[f] ...)` 抛 `KeyError: 'ret'` ⇒ 测试 FAIL（正是要抓的）。
    修复后：`rc == 1` 且输出里含那条「维度缺失」消息。
    """
    monkeypatch.delitem(csc.DIMENSIONS, "ret", raising=False)

    rc = csc.main()                      # ← 修复前这里抛 KeyError
    out = capsys.readouterr().out

    assert "维度缺失(新增因子未分类)" in out, \
        f"未分类因子没被报出来（守卫又被下游击穿了？）:\n{out[-600:]}"
    assert "'ret'" in out, f"错误消息里没点名 'ret':\n{out[-600:]}"
    assert rc == 1, f"有未分类因子却返回 rc={rc}（应 1）"


def test_dimension_buckets_always_sum_to_factor_total(monkeypatch, capsys):
    """**不变量**：不管有没有未分类因子，维度桶加总恒 `== len(FACTORS)`。

    `dim_cnt` 的加总断言是「维度分类不漏不重」的核心 —— 若未分类因子被静默丢弃
    （而不是落进「未分类」桶），加总会 < n，这条硬闸会**误报 PASS**。
    """
    from src.agent.factor_library import FACTORS
    monkeypatch.delitem(csc.DIMENSIONS, "ret", raising=False)
    monkeypatch.delitem(csc.DIMENSIONS, "size", raising=False)

    csc.main()
    out = capsys.readouterr().out

    assert f"合计={len(FACTORS)}" in out, \
        f"维度桶加总 != {len(FACTORS)} ⇒ 未分类因子被静默丢了:\n{out[-600:]}"
    assert "未分类': 2" in out or '"未分类": 2' in out, \
        f"两个被抽掉维度的因子没落进「未分类」桶:\n{out[-600:]}"


def test_no_missing_dimension_when_map_is_complete(capsys):
    """对照：映射完整时**不得**报「维度缺失」（防我把守卫写成恒报错）。"""
    from src.agent.factor_library import FACTORS
    assert set(FACTORS) <= set(csc.DIMENSIONS), \
        f"FACTORS 里有因子没登记维度: {sorted(set(FACTORS) - set(csc.DIMENSIONS))}"
    csc.main()
    out = capsys.readouterr().out
    assert "维度缺失" not in out, f"映射完整却报了维度缺失:\n{out[-600:]}"
    assert "维度孤儿" not in out, f"有孤儿维度:\n{out[-600:]}"


# ─────────────────────────────────────────────────────────────────────────────
# 账本条目 `10` 的**接线**守卫（2026-10-06 接入调度器）。
#
# ⚠ 为什么它必须存在：本条目的整个事故是「**没有任何东西会去跑这个检查**」——
#   而那个状态**没有任何症状**（跑与不跑，别处看起来一模一样）。⇒ 「已接线」
#   必须变成一条**会红的断言**，否则下一个人把分支删掉时没有任何东西会响。
#   同族：[[work-style-a-rule-not-on-a-path-is-not-a-rule]]。
#
# ⚠ 断言的对象是**分支的正文**，⛔ 不只是「分支存在」：一个**空分支**也能让
#   `test_schedule_dispatch_coverage.py` 的集合相等成立 ⇒ 那是**假绿**。
# ─────────────────────────────────────────────────────────────────────────────

def _wired_facts(src: str, event: str) -> dict:
    """用 **AST** 从 `web_server.py` 的源码里取出 `event_name == "<event>"` 分支的
    **代码事实**（⛔ 不看注释 —— 注释也能"命中"，见下）。

    ⚠⚠ 为什么必须走 AST（2026-10-06 实测抓到的假绿）：本测试第一版是字符串探针
      (`"raise" in body` / `"check_summary_consistency.py" in body`)，而**喂已知坏样本
      时它没有变红** —— 因为那段分支**注释里**逐字写着「⇒ **raise**（⇒ failed…」，
      于是**把 `raise` 语句删掉、只留注释，探针照样通过**。
      ⇒ 这正是 [[work-style-grep-hit-may-be-a-comment]]「grep 命中 ≠ 代码存在」；
      同族 [[work-style-scope-resolution-must-use-ast]]：判「A 在不在 B 里」只读结构。
    """
    tree = ast.parse(src)
    parent = {}
    for node in ast.walk(tree):
        for ch in ast.iter_child_nodes(node):
            parent[ch] = node

    def _is_event_test(t) -> bool:
        return (isinstance(t, ast.Compare)
                and isinstance(t.left, ast.Name) and t.left.id == "event_name"
                and len(t.comparators) == 1
                and isinstance(t.comparators[0], ast.Constant)
                and t.comparators[0].value == event)

    body = None
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        # `elif` 在 AST 里就是嵌在 orelse 里的 If ⇒ 递归找即可
        t = node.test
        while isinstance(t, ast.BoolOp) and t.values:      # 防御: `a == b or ...`
            t = t.values[0]
        if _is_event_test(t):
            body = node.body
            break
    if body is None:
        return {"found": False}

    calls = []
    names = set()
    raises = 0
    run_names = set()          # ⭐ 只收 `subprocess.run(...)` **调用实参里**出现的名字
    for st in ast.walk(ast.Module(body=body, type_ignores=[])):
        if isinstance(st, ast.Call) and isinstance(st.func, ast.Attribute):
            calls.append(st.func.attr)
            if st.func.attr == "run":
                for sub in ast.walk(st):
                    if isinstance(sub, ast.Name):
                        run_names.add(sub.id)
        if isinstance(st, ast.Name):
            names.add(st.id)
        if isinstance(st, ast.Raise):
            raises += 1
    return {
        "found": True,
        "calls": calls,
        "names": names,
        "run_names": run_names,
        "raises": raises,
    }


_WEB_SRC = (_ROOT / "src" / "web_server.py").read_text(encoding="utf-8", errors="replace")


def test_item_10_the_checker_is_wired_into_the_scheduler():
    """账本 `10`：一致性检查必须**真的挂在**进程内调度器上，且失败**响亮**。"""
    from src.agent import scheduler as S

    names = [e for (e, _t, _d) in S.SCHEDULE]
    assert "summary_consistency" in names, (
        "账本 10：一致性检查没有进 `SCHEDULE` ⇒ 仍然没有任何东西会跑它（本条要防的正是这个）")
    # 与交易日无关：它查的是「代码侧清单 vs DB 登记表」的静态账，周末/假期照样会漂移
    assert "summary_consistency" not in S._TRADING_DAY_EVENTS, (
        "账本 10：被归进了交易日专属 —— 而漂移与「今天开不开市」无关")
    assert "summary_consistency" in S.EVENT_BUDGET_MIN, (
        "账本 10：没有登记事件预算 ⇒ 会落到 `STUCK_AFTER_MIN_DEFAULT`，预算表失去自解释性")

    f = _wired_facts(_WEB_SRC, "summary_consistency")
    assert f["found"], "账本 10：`web_server.py` 里没有该事件的 `elif` 分支 ⇒ 事件不会被派发"
    assert "run" in f["calls"], (
        "账本 10：分支里没有 `subprocess.run` ⇒ 检查器根本没被跑起来"
        "（空分支也能让集合相等成立 ⇒ 假绿）")
    assert "_scpy" in f["run_names"], (
        "账本 10：`subprocess.run` 的实参里没有那个检查器的路径变量 `_scpy` "
        "⇒ 跑的可能不是它（⚠ 第一版我判的是「分支里出现过该文件名」，"
        "而**赋值语句**也能满足它 ⇒ 假绿）")
    assert f["raises"] >= 1, (
        "账本 10：rc!=0 时不上抛 ⇒ 真矛盾会被判 `empty`，而 `empty` **不告警** "
        "⇒ 正是 A16 要消灭的「把真矛盾静默成 0 产出」")
    assert "OUTCOME_NO_COUNT" in f["names"], (
        "账本 10：成功路径没有按 A16 契约声明产出（不声明 ⇒ `unverified`）")


def test_item_10_GUARD_goes_red_on_a_known_bad_source():
    """⚠ 本文件的真·自证（准则 10）：拿**已知坏版本**喂上面那道闸，证明它**真的会红**。

    ⚠ 为什么非有不可：上面那条第一版（字符串探针）**在这一步没有变红** ——
      注释里那句「⇒ **raise**」把它骗过去了。若没有这条自证，我会以为它在守着东西。
    ⚠ 全程只在**字符串**上做手术，⛔ 不碰任何生产文件。
    """
    good = _wired_facts(_WEB_SRC, "summary_consistency")
    assert good["found"] and good["raises"] >= 1, "前提不成立：真源码上取不到分支/上抛"

    # ⚠ 手术**限定在本分支的切片内**（⛔ 不对全文做 replace —— 那会连带改掉别的事件，
    #   于是「证明这道闸会红」这件事就掺进了与本条无关的改动）。
    key = 'event_name == "summary_consistency"'
    i = _WEB_SRC.find(key)
    assert i >= 0, "找不到本事件的分支起点"
    j = _WEB_SRC.find("elif event_name ==", i + len(key))
    assert j > i, "找不到本分支的终点（下一个 elif）"
    branch = _WEB_SRC[i:j]
    # ⚠ 换 `raise RuntimeError(` 为 `_ = (`：**必须保持语法有效** —— 第一版换成
    #   `pass  # (` 让后面的续行成了 `IndentationError`，于是「喂靶」喂进去的其实是
    #   **语法级破坏**，红的原因不是我想证的那条（[[work-style-feed-test-syntax-error-masquerades-as-red]]）。
    bad_branch = (branch
                  .replace('[py, "-X", "utf8", str(_scpy)],', "[py],")
                  .replace("raise RuntimeError(", "_ = (")
                  .replace('"produced": OUTCOME_NO_COUNT,', '"produced": 0,'))
    assert bad_branch != branch, "没能改动本分支 ⇒ 这条自证**没有真的构造出坏样本**（自己空转了）"
    bad_src = _WEB_SRC[:i] + bad_branch + _WEB_SRC[j:]
    bad = _wired_facts(bad_src, "summary_consistency")
    assert bad["found"], "挖坏之后分支都没了 ⇒ 手术做过头了，换一个"
    assert "_scpy" not in bad["run_names"], \
        "挖掉调用点后仍取到 `_scpy` ⇒ 上面那条断言守不住东西"
    assert bad["raises"] == 0, "挖掉 `raise` 后仍数到上抛 ⇒ 数错了"
    assert "OUTCOME_NO_COUNT" not in bad["names"], "挖掉声明后仍取到它 ⇒ 数错了"
