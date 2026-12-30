# -*- coding: utf-8 -*-
"""Z118 · 把 §10.47(c) 那条待办做掉：**每个参数一张权威取值域表**，然后全仓普查。

## 判据的形状（比 Z116 严格一档）
一道题记缺陷 ⟺ 它的**每一个**可接受的 (工具, 参数值) 组合，**都**落在该工具该参数的取值域之外。

⚠ 只核那些 **取值域有机器可读权威源** 的参数；其余进 `untested` 桶，⛔ **不并入合法**
（准则 10：「没跑」不等于「通过」）。

| 工具 | 参数 | 取值域权威源 |
|---|---|---|
| `get_industry_stocks` | `industry` | 生产库 `stocks.industry_sw_l1` 的非空取值 |
| `query_market_data` / `get_stock_industry` / `get_related_stocks` | `symbol` | 生产库 `stocks.code` |
| `query_index_data` | `index_code` | 生产库 `index_daily.code` |
| `get_recent_news` | `category` | 工具自述：`market/policy/company/industry/macro`（`registry.py:118`） |
| `search_iwencai` | `channel` | 工具自述：`news/report/investor/announcement`（`registry.py:133`） |

## 硬约束
零 API · 零 GPU · 生产库只读（`file://...?mode=ro`）· ⛔ 不写 `evals/**`。

## 闸
① 每个取值域都非空，且规模符合预期（l1=31 · 指数=12 · 股票 > 4000）。
② `industry` 那条必须复现 §10.47 的 **11 个 distinct id**（正控：判据没被改坏）。
③ 打印**每个谓词扫到多少题** —— 扫到 0 的谓词要显式标 `untested`，⛔ 不许显示成 0 缺陷。
④ 缺陷集合非空（否则今天什么也没证明）。
"""
from __future__ import annotations
import collections, json, pathlib, re, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ROOTS = [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

# (工具, 参数) → 取值域键
BIND = {
    ("get_industry_stocks", "industry"): "sw_l1",
    ("query_market_data", "symbol"): "stock_code",
    ("get_stock_industry", "symbol"): "stock_code",
    ("get_related_stocks", "symbol"): "stock_code",
    ("query_index_data", "index_code"): "index_code",
    ("get_recent_news", "category"): "news_cat",
    ("search_iwencai", "channel"): "iwencai_ch",
}

# 工具自述里的枚举（逐字抄自 registry.py 的 description 字符串，出处写进注释）
LITERAL = {
    "news_cat": {"market", "policy", "company", "industry", "macro"},      # registry.py:118
    "iwencai_ch": {"news", "report", "investor", "announcement"},          # registry.py:133
}


def norm_sym(v: str) -> str:
    v = str(v).strip()
    m = re.match(r"^(\d{6})\.(sh|sz|bj|hk)$", v.lower())
    return m.group(1) if m else v


def main() -> int:
    c = sqlite3.connect(URI, uri=True)
    try:
        DOM = {
            "sw_l1": {r[0] for r in c.execute(
                "select distinct industry_sw_l1 from stocks where industry_sw_l1 is not null")
                if r[0] != "待分类"},
            "stock_code": {r[0] for r in c.execute("select distinct code from stocks")},
            "index_code": {r[0] for r in c.execute("select distinct code from index_daily")},
            "news_cat": set(LITERAL["news_cat"]),
            "iwencai_ch": set(LITERAL["iwencai_ch"]),
        }
    finally:
        c.close()
    if not (len(DOM["sw_l1"]) == 31 and len(DOM["index_code"]) == 12 and len(DOM["stock_code"]) > 4000):
        print("⛔ 取值域规模不符：l1=%d 指数=%d 股票=%d"
              % (len(DOM["sw_l1"]), len(DOM["index_code"]), len(DOM["stock_code"])), flush=True)
        return 2
    print("✅ 闸① 取值域：申万一级 %d · 指数 %d · 股票 %d · news_cat %d · iwencai_ch %d"
          % (len(DOM["sw_l1"]), len(DOM["index_code"]), len(DOM["stock_code"]),
             len(DOM["news_cat"]), len(DOM["iwencai_ch"])))

    files = [p for rt in ROOTS if rt.exists() for p in sorted(rt.rglob("*.jsonl")) if p.stat().st_size > 0]
    print("扫描 %d 个 jsonl\n" % len(files))

    # ⚠ 判定单位 = **(题, 工具, 参数)**，⛔ 不是「题」。
    #   上一版把一道题归给 `list(involved)[0]`（一个 set 的任意元素）⇒ 跨工具的题会被**误归属**，
    #   正控当场红：industry 变成 13 而不是 11。这就是「判据的粒度粗于事实的粒度」（准则 29）。
    scanned = collections.Counter()          # (工具,参数) → 判过的题数
    untested = collections.Counter()         # (工具,参数) → 未核的题数
    defect = collections.defaultdict(list)   # (工具,参数) → [(id, 该参数的可接受值集合)]
    for p in files:
        for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            crit = r.get("criteria") if isinstance(r, dict) else None
            if not isinstance(crit, dict):
                continue
            tools = crit.get("tools") or ([crit["tool"]] if crit.get("tool") else [])
            combos = [cb for cb in (crit.get("args_any") or []) if isinstance(cb, dict)]
            if isinstance(crit.get("args"), dict):
                combos = combos + [crit["args"]]
            if not combos or not tools:
                continue
            # 某个参数的可接受值集合（跨所有 combo，只取字符串）
            acc = collections.defaultdict(set)
            for cb in combos:
                for k, v in cb.items():
                    if isinstance(v, str):
                        acc[k].add(v)
            for t in tools:
                for k, vals in acc.items():
                    if (t, k) not in BIND:
                        untested[(t, k)] += 1
                        continue
                    scanned[(t, k)] += 1
                    dom = DOM[BIND[(t, k)]]
                    key = (lambda x: norm_sym(x)) if BIND[(t, k)] in ("stock_code", "index_code") else str
                    if not any(key(v) in dom for v in vals):
                        defect[(t, k)].append((r.get("id") or "?", sorted(vals)))

    print("%-34s %6s %6s" % ("(工具, 参数)", "判过题", "缺陷题"))
    for k in sorted(scanned, key=lambda x: -scanned[x]):
        d = defect.get(k, [])
        flag = "  ← ⚠ 一道都没判过（untested，⛔ 不是 0 缺陷）" if scanned[k] == 0 else ""
        print("%-34s %6d %6d%s" % ("%s.%s" % k, scanned[k], len(d), flag))
    if untested:
        print("\n⚠ 参数出现但该工具**没有绑定权威取值域**（未核，⛔ 不算合法）：")
        for k, v in untested.most_common():
            print("   %-28s %5d 题" % ("%s.%s" % k, v))

    def base_id(i: str) -> str:
        # ⚠ `kuo_distract` 里的 `kd_hc0007` 是 `hc0007` 的**干扰项改写副本**（同一道题换了 id 前缀）
        return i[3:] if i.startswith("kd_") else i

    ind = defect.get(("get_industry_stocks", "industry"), [])
    raw = {i for i, _ in ind}
    uniq = {base_id(i) for i in raw}
    if len(uniq) != 11:                                                  # ── 闸 ②
        print("\n⛔ 正控失败：industry 缺陷 distinct id = %d ≠ 11（原始 id %d 个）"
              % (len(uniq), len(raw)), flush=True); return 2
    print("\n✅ 闸② 正控：industry 缺陷复现 11 个 distinct id（原始 id %d 个，含 kd_ 前缀副本）"
          % len(raw))
    other = {k: v for k, v in defect.items() if k != ("get_industry_stocks", "industry")}
    if not other:                                                        # ── 闸 ④
        print("✅ 闸④ 除 industry 外**没有任何参数**出现同型缺陷")
    else:
        print("\n【industry 之外的缺陷】")
        for k, v in sorted(other.items(), key=lambda kv: -len(kv[1])):
            print("  %s.%s → %d 题（distinct id %d）" % (k[0], k[1], len(v), len({i for i, _ in v})))
            vals = collections.Counter(x for _, vs in v for x in vs)
            print("     值分布（前 10）：%s" % dict(vals.most_common(10)))
            for i, vs in v[:6]:
                print("     %-14s %s" % (i, vs))
    print("\n⚠ 作用域：只核了 5 个取值域、7 个 (工具,参数) 组合；其余参数 = untested。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
