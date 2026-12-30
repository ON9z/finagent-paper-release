# -*- coding: utf-8 -*-
"""Z123 · 把 `query_index_data.index_code` 的缺陷行**原样打出来读一遍**（⛔ 不下结论，先看对象）。

动机：Z118 报了 140 行，但我在 `mc4_corpus_v1/tasks.jsonl` 里按字符串搜 `000905` **没搜到**。
⇒ 要么归纳 (工具,参数) 时把别的东西算进来了，要么文件名/取值形状与我的想象不同。
⭐ 准则 24/25：**先把它自己的样子打出来**，再谈「严重不严重」。
"""
from __future__ import annotations
import collections, json, pathlib, re, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ROOTS = [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"


def main() -> int:
    c = sqlite3.connect(URI, uri=True)
    try:
        DOM = {r[0] for r in c.execute("select distinct code from index_daily")}
    finally:
        c.close()
    print("index_daily 代码数 =", len(DOM))

    hits = []
    for rt in ROOTS:
        if not rt.exists():
            continue
        for p in sorted(rt.rglob("*.jsonl")):
            if p.stat().st_size == 0:
                continue
            rel = str(p.relative_to(REPO)).replace("\\", "/")
            for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if not ln.strip():
                    continue
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                c_ = r.get("criteria") if isinstance(r, dict) else None
                if not isinstance(c_, dict):
                    continue
                tools = c_.get("tools") or ([c_["tool"]] if c_.get("tool") else [])
                if "query_index_data" not in tools:
                    continue
                combos = [x for x in (c_.get("args_any") or []) if isinstance(x, dict)]
                if isinstance(c_.get("args"), dict):
                    combos.append(c_["args"])
                for cb in combos:
                    v = cb.get("index_code")
                    if v is None:
                        continue
                    if str(v) not in DOM:
                        hits.append((rel, r.get("id"), cb))
    print("命中（原始，按 combo 计）= %d" % len(hits))
    byfile = collections.Counter(h[0] for h in hits)
    for f, n in byfile.most_common():
        print("  %-58s %d" % (f, n))
    print("\n前 12 条原样：")
    for rel, i, cb in hits[:12]:
        print("  %-52s %-14s %s" % (rel.split('/')[-2] + "/" + rel.split('/')[-1], i, json.dumps(cb, ensure_ascii=False)))
    vals = collections.Counter(str(h[2].get("index_code")) for h in hits)
    print("\n取值分布（全部 %d 种）：%s" % (len(vals), dict(vals.most_common())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
