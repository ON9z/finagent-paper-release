# -*- coding: utf-8 -*-
"""Z120 · 把 Z118 的 untested 桶里**能核的那部分**核掉：整数参数与自由文本参数。

## 为什么做（准则 23 / 10）
Z118 的 untested 桶 = {query, keyword, days, limit, size}，共 5 个参数名，
它被显式写成「未核，⛔ 不算合法」。其中 3 个是整数、2 个是自由文本：
它们**没有可枚举的取值域**，但**有可判的结构性缺陷**：

| 类别 | 判据 | 后果 |
|---|---|---|
| 整数 | 非 int / `<= 0` | `days=-5` ⇒ 起止日期倒挂 ⇒ 必然空；`limit=0` ⇒ 必然空 |
| 整数 | `> 1000` | 超出任何数据源单次上限 ⇒ 只可能是笔误 |
| 自由文本 | 非 str / 空或纯空白 | 检索必然空 |

⚠ 这只覆盖「结构性不可执行」，⛔ **不覆盖**「语义上问了个查不到的东西」——
后者没有权威源，本件**一个字都不说**。

## 附带：把**参数名的全域**列出来（准则 24：先列名字，再下「有无」）
全仓 criteria 里出现过的参数名只有 10 个 —— 本件把 10 个逐一对账：
7 个在 Z118 有权威取值域、3 个整数 + 2 个自由文本在本件按结构判。
⇒ 10 / 10 都被**某一条**判据覆盖过（⚠ 覆盖 ≠ 判干净，见上表）。

## 闸
① 参数名种数必须 == 10（若变了 ⇒ 有新的参数名没被任何判据覆盖 ⇒ 红）。
② 整数扫过 >= 1000 次、自由文本 >= 500 次（否则「扫过」是空话）。
③ 缺陷集合若非空，必须逐条打印（⛔ 不许只印计数）。
"""
from __future__ import annotations
import collections, json, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ROOTS = [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]
BOUND = {"industry", "symbol", "index_code", "category", "channel"}   # Z118 有权威域
INTK = {"days", "limit", "size"}
TXTK = {"query", "keyword"}


def main() -> int:
    files = [p for rt in ROOTS if rt.exists() for p in sorted(rt.rglob("*.jsonl")) if p.stat().st_size > 0]
    names = collections.Counter()
    seen = collections.Counter()
    bad = collections.defaultdict(list)
    for p in files:
        rel = str(p.relative_to(REPO)).replace("\\", "/")
        for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            c = r.get("criteria") if isinstance(r, dict) else None
            if not isinstance(c, dict):
                continue
            combos = [x for x in (c.get("args_any") or []) if isinstance(x, dict)]
            if isinstance(c.get("args"), dict):
                combos.append(c["args"])
            for cb in combos:
                for k, v in cb.items():
                    names[k] += 1
                    if k in INTK:
                        seen["int"] += 1
                        if not isinstance(v, int) or isinstance(v, bool):
                            bad["int:非整数"].append((rel, r.get("id"), k, repr(v)))
                        elif v <= 0:
                            bad["int:<=0"].append((rel, r.get("id"), k, v))
                        elif v > 1000:
                            bad["int:>1000"].append((rel, r.get("id"), k, v))
                    elif k in TXTK:
                        seen["txt"] += 1
                        if not isinstance(v, str):
                            bad["txt:非字符串"].append((rel, r.get("id"), k, repr(v)))
                        elif not v.strip():
                            bad["txt:空/纯空白"].append((rel, r.get("id"), k, repr(v)))

    print("参数名全域（%d 种）：" % len(names))
    for k, n in names.most_common():
        cover = "Z118 权威域" if k in BOUND else ("本件·整数结构" if k in INTK else
                                                  ("本件·文本非空" if k in TXTK else "⛔ 无人覆盖"))
        print("  %-12s %5d  %s" % (k, n, cover))
    if len(names) != 10:                                                      # ── 闸①
        print("⛔ 闸① 参数名种数 = %d ≠ 10 ⇒ 有新的参数名没被任何判据覆盖" % len(names), flush=True)
        return 2
    uncovered = [k for k in names if k not in BOUND and k not in INTK and k not in TXTK]
    if uncovered:                                                             # ── 闸①b
        print("⛔ 闸①b 未覆盖参数名：%s" % uncovered, flush=True); return 2
    if seen["int"] < 1000 or seen["txt"] < 500:                               # ── 闸②
        print("⛔ 闸② 扫过太少：int=%d txt=%d" % (seen["int"], seen["txt"]), flush=True); return 2
    print("\n扫过：整数 %d 次 · 自由文本 %d 次" % (seen["int"], seen["txt"]))
    if not bad:
        print("✅ 结构性缺陷 **0**：无空/纯空白文本 · 无非整数 · 无 ≤0 或 >1000 的整数")
        print("⚠ 这只说明「没有结构性不可执行的参数」；⛔ 不说明这些题问的东西查得到。")
        return 0
    for k, v in bad.items():                                                  # ── 闸③
        print("⚠ %s → %d 条" % (k, len(v)))
        for x in v[:20]:
            print("     ", x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
