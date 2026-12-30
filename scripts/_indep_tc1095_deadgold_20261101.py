#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""独立复现：tc1095 的「金标调不动」+ 双向下错 + 分数订正。

⚠ 本件**不读任何他人量具、不引用任何现成数字**。全部读数由本文件现场算出：
   语料（冻结，只读） + 真工具实现（`src/agent/`） + **官方**解析器/判分器（`evals/run.py`）

## 判据（我自己定的，写在这里以便被反驳）

**「金标调用实跑返回 0 行」**：判据 `criteria` 自己声明的那个金标调用，
用**仓里的真实现**打一次（⛔ 不自造 SQL），按被 eval 的工具语义数结果行：

| 工具 | 行数怎么数 |
|---|---|
| `get_industry_stocks` / `get_related_stocks` / `get_industry_distribution` | `len(返回的 list)` |
| `get_stock_industry` | `industry is None → 0 行` |
| `query_market_data` / `query_index_data` | `len(result["data"])` |
| 网络/外部（iwencai / news / portfolio） | **判不了** —— 随当天外部状态变，⛔ 不计入任何一类 |

**被判据「接受为对」的取值**（由官方 `_score_tool_call` 的语义直接读出，⛔ 不是我加的）：
- 有 `args_any` ⇒ 接受 `args_any` 里**任一** combo 的取值；有 `exec_check` 时再被 `allowed` 收窄
- 否则 ⇒ 只接受 `args` 的**精确等值**

## 三类缺陷（定义是「判据接受了一个跑不出数据的取值」，即官方 `_exec_check` 想治的那件事）

| 类 | 形状 | 后果（方向） |
|---|---|---|
| **D1 无兜底死金标** | 只有 `args`，该取值 0 行，无 `args_any`/`exec_check` | **双向**：照抄题面判对、归一成真名判错 |
| **D2 可照抄的死别名** | 有 `args_any`，其中含 0 行取值，但**无** `exec_check` | **单向**：照抄白得分（不会误伤归一，因为 `args_any` 也收了真名） |
| **D3 白名单陈旧** | `exec_check.allowed` 里含 0 行取值 | **单向**：做对的被拒 |

⚠ `args_any` **带** `exec_check` = 正确设计（「这是合理读法，但跑不出东西」）⇒ ⛔ 不算缺陷。

## 订正口径（Policy P，**先写死再看结果**）

判据**健全** ⟺ (a) 它接受为对的每个取值都真能取到 ≥1 行；(b) 至少还接受一个可执行取值。
订正 = 把不健全的题改成语料里 **532 道已经健康的题**所用的同一形状：
`args_any = [原取值..., 可执行取值...]` + `exec_check{arg, min_rows:1, allowed=[可执行取值...]}`。
⛔ 不改 `tasks.jsonl`（冻结 + 评测在飞）；订正只在内存里作用。

用法：
    Python311\\python.exe -X utf8 scripts/_indep_tc1095_deadgold_20261101.py --selftest
    Python311\\python.exe -X utf8 scripts/_indep_tc1095_deadgold_20261101.py --census
    Python311\\python.exe -X utf8 scripts/_indep_tc1095_deadgold_20261101.py --score [--arm <dir>]
rc：0 正常 · 2 读件错 · 4 仪器自证失败
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

CORPUS = REPO / "logs/holdout/tc1095_run_20261026/tasks.jsonl"
RAWROOT = REPO / "logs/tmp/_mc4/_raw"

# ── 工具语义：数结果行 ──
DB_TOOLS = {
    "get_industry_stocks", "get_related_stocks", "get_industry_distribution",
    "get_stock_industry", "query_market_data", "query_index_data",
}
NET_TOOLS = {
    "query_iwencai_stocks", "search_iwencai", "search_news", "get_recent_news",
    "get_latest_policies", "get_portfolio_status", "get_portfolio_history",
}

_cache: dict[tuple, int | None] = {}


def n_rows(tool: str, args: dict) -> int | None:
    """真跑一次被评工具，数结果行。None = 判不了（网络/外部）。"""
    key = (tool, json.dumps(args, ensure_ascii=False, sort_keys=True))
    if key in _cache:
        return _cache[key]
    if tool not in DB_TOOLS:
        _cache[key] = None
        return None
    try:
        if tool == "get_industry_stocks":
            from src.agent.tools.knowledge_query import get_industry_stocks
            v = len(get_industry_stocks(args["industry"]))
        elif tool == "get_related_stocks":
            from src.agent.tools.knowledge_query import get_related_stocks
            v = len(get_related_stocks(args["symbol"]))
        elif tool == "get_industry_distribution":
            from src.agent.tools.knowledge_query import get_industry_distribution
            v = len(get_industry_distribution())
        elif tool == "get_stock_industry":
            from src.agent.tools.knowledge_query import get_stock_industry
            v = 0 if get_stock_industry(args["symbol"]).get("industry") is None else 1
        elif tool == "query_market_data":
            from src.agent.tools.market_query import query_market_data
            v = len(query_market_data(args["symbol"], int(args.get("days", 60))).get("data") or [])
        elif tool == "query_index_data":
            from src.agent.tools.market_query import query_index_data
            v = len(query_index_data(args.get("index_code", "000300"),
                                     int(args.get("days", 20))).get("data") or [])
        else:
            v = None
    except KeyError as e:                     # 判据缺必填参数 ⇒ 该题自己判不了
        v = None
    except Exception as e:                    # ⛔ 别把「我这边炸了」当成「金标 0 行」
        print("   ⚠ n_rows 异常 %s %s: %s: %s" % (tool, args, type(e).__name__, e))
        v = None
    _cache[key] = v
    return v


def accepted_values(crit: dict) -> list[dict]:
    """判据「接受为对」的取值集合（由官方 _score_tool_call 语义直接读出）。"""
    if crit.get("args_any"):
        return [dict(c) for c in crit["args_any"]]
    if crit.get("args"):
        return [dict(crit["args"])]
    return []                                  # 只有 tool / no_tool ⇒ 无参数判据


def classify(tasks: list[dict]) -> dict:
    """三类缺陷 + 全量可执行性。"""
    out = {"D1": [], "D2": [], "D3": [], "net": [], "ok": [], "other": []}
    for t in tasks:
        c = t.get("criteria") or {}
        if c.get("no_tool"):
            continue
        tool = c.get("tool") or (c.get("tools") or [None])[0]
        if not tool:
            out["other"].append((t["id"], "无 tool"))
            continue
        vals = accepted_values(c)
        if not vals:
            out["other"].append((t["id"], "无参数判据 tool=%s" % tool))
            continue
        if tool in NET_TOOLS:
            out["net"].append((t["id"], tool, len(vals)))
            continue
        rows = [(v, n_rows(tool, v)) for v in vals]
        if any(r is None for _, r in rows):
            out["other"].append((t["id"], "取值判不了 %s" % rows))
            continue
        ex = c.get("exec_check")
        has_any, has_ex = bool(c.get("args_any")), bool(ex)
        live = [v for v, r in rows if r > 0]
        dead = [v for v, r in rows if r == 0]
        if has_ex:
            al = (ex.get("allowed") or [])
            bad_al = [x for x in al if n_rows(tool, {ex.get("arg"): x}) == 0]
            if bad_al:
                out["D3"].append((t["id"], tool, bad_al))
            else:
                out["ok"].append((t["id"], tool, live, dead))
            continue
        if dead and not has_any:
            out["D1"].append((t["id"], tool, dead, live))
        elif dead and has_any:
            out["D2"].append((t["id"], tool, dead, live))
        else:
            out["ok"].append((t["id"], tool, live, dead))
    return out


# ── 订正 ──
_L1_CACHE: dict[str, str | None] = {}


def l1_of(name: str) -> str | None:
    """把跑不出数据的那个名字当作**申万二级名**，从库里的 `stocks` 推它的一级父名。

    口径（按序，⛔ 不跳步、⛔ 不猜）：
      1. `industry_sw_l2` 精确等值 ⇒ 取持股数最多的那个一级名，且要求 ≥ 亚军 2 倍
      2. 精确无命中 ⇒ 试 `name + 'Ⅱ'`（申万二级的规范带后缀写法）
      3. 仍无 ⇒ None（判不了）
    ⚠ 只从**库**推，⛔ 不用语料自己的 `slots` 兜底（那等于拿被检对象给自己定标）。
    """
    if name in _L1_CACHE:
        return _L1_CACHE[name]
    import sqlite3
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    try:
        out = None
        for cand in (name, name + "Ⅱ"):
            rows = con.execute(
                "SELECT industry_sw_l1, COUNT(*) FROM stocks "
                "WHERE industry_sw_l2=? AND industry_sw_l1 IS NOT NULL "
                "GROUP BY 1 ORDER BY 2 DESC", (cand,)).fetchall()
            if not rows:
                continue
            if len(rows) == 1 or rows[0][1] >= 2 * rows[1][1]:
                out = rows[0][0]
            break
    finally:
        con.close()
    _L1_CACHE[name] = out
    return out


def corrected_crit(crit: dict, tool: str) -> dict:
    """Policy P：把判据改成「args_any 收所有读法 + exec_check 只放可执行的那些」。"""
    ex = crit.get("exec_check")
    if ex:                                     # D3：只删白名单里的死值
        arg = ex.get("arg")
        c = json.loads(json.dumps(crit, ensure_ascii=False))
        c["exec_check"] = dict(ex, allowed=[x for x in (ex.get("allowed") or [])
                                            if n_rows(tool, {arg: x}) > 0])
        return c
    vals = accepted_values(crit)
    live = [v for v in vals if n_rows(tool, v) > 0]
    dead = [v for v in vals if n_rows(tool, v) == 0]
    arg = list(vals[0].keys())[0]
    if not live:
        # 判据一个可执行取值都没有 ⇒ 这个死值是「二级名误当一级名」，从库推父名
        if len(vals) != 1 or len(dead) != 1:
            raise ValueError("多个死值且无可执行值 ⇒ 判不了")
        parent = l1_of(dead[0][arg])
        if parent is None or n_rows(tool, {arg: parent}) == 0:
            raise ValueError("推不出一级父名 ⇒ 判不了（⛔ 不许猜）")
        live = [{arg: parent}]
        vals = vals + live
    c = {k: v for k, v in crit.items() if k not in ("args",)}
    c["args_any"] = vals
    c["exec_check"] = {"tool": tool, "arg": arg, "min_rows": 1,
                       "allowed": [v[arg] for v in live]}
    return c


def read_rows(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def score_arm(raw_path: pathlib.Path, tasks_by_id, defect_ids, fixed: dict):
    """用**官方** parser + scorer 逐题重判：原判 / 订正后。"""
    from evals.run import parse_json_reply, SCORERS
    fn = SCORERS["tool_call"]
    n = ok0 = ok1 = 0
    flips_up, flips_down, affected = [], [], 0
    for line in raw_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        o = json.loads(line)
        tid = o["id"]
        t = tasks_by_id.get(tid)
        if t is None:
            continue
        n += 1
        crit = t.get("criteria") or {}
        resp = parse_json_reply(o.get("raw") or "")
        a = fn(resp, crit)[0] if resp is not None else False
        b = fn(resp, fixed[tid] if tid in fixed else crit)[0] if resp is not None else False
        ok0 += a
        ok1 += b
        if tid in defect_ids:
            affected += 1
            if not a and b:
                flips_up.append((tid, o.get("raw")))
            elif a and not b:
                flips_down.append((tid, o.get("raw")))
    return dict(n=n, ok0=ok0, ok1=ok1, up=flips_up, down=flips_down, affected=affected)


# ── 自证（准则 10：先拿已知坏样本喂一遍）──
def _selftest() -> int:
    cases = []
    # ① 已知坏样本：随便编一个跑不出数据的行业名 ⇒ 必须判 0 行
    cases.append(("坏样本：行业名不存在 ⇒ n_rows==0",
                  n_rows("get_industry_stocks", {"industry": "__NOPE__"}) == 0))
    # ② 反向控制：真一级名 ⇒ 必须 >0（否则 ① 恒真、仪器是瞎的）
    cases.append(("对照：食品饮料 ⇒ n_rows>0",
                  (n_rows("get_industry_stocks", {"industry": "食品饮料"}) or 0) > 0))
    cases.append(("对照：电子 ⇒ n_rows>0",
                  (n_rows("get_industry_stocks", {"industry": "电子"}) or 0) > 0))
    # ③ 网络工具 ⇒ 必须判不了（⛔ 不许把判不了算成 0 行）
    cases.append(("网络工具 ⇒ None（判不了）",
                  n_rows("search_news", {"keyword": "x"}) is None))
    # ④ 官方判分器：照抄死值在原判据下**为真**、在订正后**为假**
    from evals.run import SCORERS
    crit = {"tool": "get_industry_stocks", "args": {"industry": "白酒"}}
    fixed = corrected_crit(crit, "get_industry_stocks")
    copy = {"tool": "get_industry_stocks", "args": {"industry": "白酒"}}
    norm = {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}
    cases.append(("照抄死值：原判 True", SCORERS["tool_call"](copy, crit)[0] is True))
    cases.append(("照抄死值：订正后 False", SCORERS["tool_call"](copy, fixed)[0] is False))
    cases.append(("归一真名：原判 False", SCORERS["tool_call"](norm, crit)[0] is False))
    cases.append(("归一真名：订正后 True", SCORERS["tool_call"](norm, fixed)[0] is True))
    # ⑤ 恒真守卫检验：把 ④ 的坏样本喂给一个「什么都不判」的假订正 ⇒ 该条必须 FAIL
    broken = dict(crit)                        # 假订正 = 没订正
    cases.append(("假订正（不订正）⇒ 对照必须红",
                  SCORERS["tool_call"](norm, fixed)[0] is True
                  and SCORERS["tool_call"](norm, broken)[0] is False))
    n = 0
    for name, want in cases:
        print("  %-42s %s" % (name, "PASS" if want else "FAIL"))
        n += want
    print("\nselftest: %d/%d PASS" % (n, len(cases)))
    return 0 if n == len(cases) else 4


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--census", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--arm", action="append", default=[])
    ap.add_argument("--show", type=int, default=0, help="每臂打印前 N 条翻转动因")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()
    if not (a.census or a.score):
        ap.error("需要 --census / --score / --selftest 之一")

    tasks = read_rows(CORPUS)
    print("语料：%s · n=%d" % (CORPUS.relative_to(REPO), len(tasks)))
    cl = classify(tasks)
    print("可执行性分类：D1=%d · D2=%d · D3=%d · 健康=%d · 网络判不了=%d · 其它=%d"
          % (len(cl["D1"]), len(cl["D2"]), len(cl["D3"]), len(cl["ok"]),
             len(cl["net"]), len(cl["other"])))

    if a.census:
        for k in ("D1", "D2", "D3"):
            print("\n--- %s ---" % k)
            for row in cl[k]:
                print("   %s" % (row,))
        print("\n--- 判不了（网络/外部）%d 道，按工具分布 ---" % len(cl["net"]))
        agg: dict[str, int] = {}
        for _, tool, _ in cl["net"]:
            agg[tool] = agg.get(tool, 0) + 1
        for tool, c in sorted(agg.items(), key=lambda x: -x[1]):
            print("   %-26s %d" % (tool, c))
        print("\n--- 其它 %d 道 ---" % len(cl["other"]))
        for row in cl["other"][:20]:
            print("   %s" % (row,))

    if a.score:
        tasks_by_id = {t["id"]: t for t in tasks}
        defect_ids = {x[0] for x in cl["D1"]} | {x[0] for x in cl["D2"]} | {x[0] for x in cl["D3"]}
        fixed = {}
        for tid in defect_ids:
            crit = tasks_by_id[tid]["criteria"]
            tool = crit.get("tool") or (crit.get("tools") or [None])[0]
            try:
                fixed[tid] = corrected_crit(crit, tool)
            except ValueError as e:
                print("   ⛔ %s 订正不了：%s" % (tid, e))
        print("\n缺陷题共 %d 道（D1 %d + D2 %d + D3 %d），其中可订正 %d 道"
              % (len(defect_ids), len(cl["D1"]), len(cl["D2"]), len(cl["D3"]), len(fixed)))

        dirs = a.arm or sorted(p.parent for p in RAWROOT.glob("s20261019_tc1095_*/details_raw.jsonl"))
        print("\n%-58s %6s %8s %8s %7s %6s %6s" %
              ("臂目录", "n", "原判", "订正后", "Δ", "翻正", "翻负"))
        for d in dirs:
            p = pathlib.Path(d) / "details_raw.jsonl"
            if not p.exists():
                print("  ⛔ 缺 %s" % p)
                continue
            r = score_arm(p, tasks_by_id, defect_ids, fixed)
            print("%-58s %6d %8d %8d %+7d %6d %6d"
                  % (pathlib.Path(d).name, r["n"], r["ok0"], r["ok1"],
                     r["ok1"] - r["ok0"], len(r["up"]), len(r["down"])))
            if a.show:
                for tid, raw in r["up"][:a.show]:
                    print("      ⬆ %-12s %s" % (tid, (raw or "")[:110]))
                for tid, raw in r["down"][:a.show]:
                    print("      ⬇ %-12s %s" % (tid, (raw or "")[:110]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
