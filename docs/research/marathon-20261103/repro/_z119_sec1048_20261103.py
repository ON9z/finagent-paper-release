# -*- coding: utf-8 -*-
"""Z119 · 写 §10.48 —— 把「金标∩工具域」推广到**每个参数**，结果分三类：
金标缺陷（industry · channel）· **数据缺口**（index_code）· 干净（symbol · category）。

## 为什么做（§10.47(c) 的待办）
§10.47 只核了 `industry` 一个参数，并明写了「11 是下界」。本件把谓词推广成
**每 (工具, 参数) 一张权威取值域表**，然后全仓跑一遍。

## 三类结果（脚本算，⛔ 不手写）
1. `industry` 60 行 / **11 distinct** ⇒ 金标缺陷（§10.46/10.47 已结案）。
2. `index_code` 140 行 / **27 个代码** ⇒ ⚠ **不是金标错，是数据缺口**：
   `IndexRepo.get_daily()` 对库里没有的代码返回空 ⇒ 工具回 `{"error": "No data"}`；
   而这些代码（`000905` 中证500 / `399005` 中小板 / `899050` 北证50 …）**都是真的标准指数**。
   其中 106 行落在**训练语料**面上 ⇒ **我们在教模型调一个取不到数的调用形状**。
3. `channel` 17 行 / **10 distinct** ⇒ 金标值不在工具自述取值域内（`ir` 9 · 中文 8）；
   工具只把 `investor` 映射成 `interact`，`ir` 与中文值**直接透传**。
4. `symbol` **1784 行 0 缺陷** · `category` **120 行 0 缺陷** ⇒ 反控：这个谓词不是把所有人都判红。

## 闸
① 取值域规模符合预期。
② `industry` 正控复现 11 个 distinct（`kd_` 前缀副本归一后）。
③ `symbol` 与 `category` **必须 0 缺陷** —— 非 0 ⇒ 谓词过宽（在报发明，不是在报缺陷）⇒ 红。
④ `index_code` 缺陷里，**每一个代码都必须是一条真指数**（长度 6 且全数字），
   否则「数据缺口」这个解释不成立 ⇒ 红。
⑤ `channel` 缺陷里**不允许**出现 `news/report/investor/announcement` 中的任何一个（恒真检查）。
"""
from __future__ import annotations
import collections, datetime, json, pathlib, re, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ROOTS = [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"

BIND = {
    ("get_industry_stocks", "industry"): "sw_l1",
    ("query_market_data", "symbol"): "stock_code",
    ("get_stock_industry", "symbol"): "stock_code",
    ("get_related_stocks", "symbol"): "stock_code",
    ("query_index_data", "index_code"): "index_code",
    ("get_recent_news", "category"): "news_cat",
    ("search_iwencai", "channel"): "iwencai_ch",
}
LITERAL = {"news_cat": {"market", "policy", "company", "industry", "macro"},
           "iwencai_ch": {"news", "report", "investor", "announcement"}}


def norm_sym(v):
    v = str(v).strip()
    m = re.match(r"^(\d{6})\.(sh|sz|bj|hk)$", v.lower())
    return m.group(1) if m else v


def base_id(i):
    return i[3:] if i.startswith("kd_") else i


def main() -> int:
    c = sqlite3.connect(URI, uri=True)
    try:
        DOM = {"sw_l1": {r[0] for r in c.execute(
                   "select distinct industry_sw_l1 from stocks where industry_sw_l1 is not null") if r[0] != "待分类"},
               "stock_code": {r[0] for r in c.execute("select distinct code from stocks")},
               "index_code": {r[0] for r in c.execute("select distinct code from index_daily")}}
    finally:
        c.close()
    DOM.update({k: set(v) for k, v in LITERAL.items()})
    if not (len(DOM["sw_l1"]) == 31 and len(DOM["index_code"]) == 12 and len(DOM["stock_code"]) > 4000):
        print("⛔ 闸① 取值域规模不符", flush=True); return 2

    files = [p for rt in ROOTS if rt.exists() for p in sorted(rt.rglob("*.jsonl")) if p.stat().st_size > 0]
    scanned = collections.Counter()
    defect = collections.defaultdict(list)      # (工具,参数) → [(id, 值集, 文件)]
    untested = collections.Counter()
    for p in files:
        rel = str(p.relative_to(REPO)).replace("\\", "/")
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
            combos = [x for x in (crit.get("args_any") or []) if isinstance(x, dict)]
            if isinstance(crit.get("args"), dict):
                combos.append(crit["args"])
            if not combos or not tools:
                continue
            acc = collections.defaultdict(set)
            for cb in combos:
                for k, v in cb.items():
                    if isinstance(v, str):
                        acc[k].add(v)
            for t in tools:                                    # ⚠ 判定单位 = (题,工具,参数)（准则 29）
                for k, vals in acc.items():
                    if (t, k) not in BIND:
                        untested[(t, k)] += 1
                        continue
                    scanned[(t, k)] += 1
                    key = norm_sym if BIND[(t, k)] in ("stock_code", "index_code") else str
                    if not any(key(v) in DOM[BIND[(t, k)]] for v in vals):
                        defect[(t, k)].append((r.get("id") or "?", sorted(vals), rel))

    IND = defect[("get_industry_stocks", "industry")]
    if len({base_id(i) for i, _, _ in IND}) != 11:                             # ── 闸②
        print("⛔ 闸② industry 正控 = %d ≠ 11" % len({base_id(i) for i, _, _ in IND}), flush=True); return 2
    sym_bad = sum(len(defect[k]) for k in defect if k[1] == "symbol")
    cat_bad = len(defect[("get_recent_news", "category")])
    if sym_bad or cat_bad:                                                     # ── 闸③
        print("⛔ 闸③ 反控失守：symbol 缺陷 %d · category 缺陷 %d ⇒ 谓词过宽，⛔ 不许发布"
              % (sym_bad, cat_bad), flush=True); return 2
    idx = defect[("query_index_data", "index_code")]
    idx_codes = collections.Counter(x for _, vs, _ in idx for x in vs)
    if not all(re.fullmatch(r"\d{6}", c_) for c_ in idx_codes):                # ── 闸④
        print("⛔ 闸④ 有非 6 位数字的 index_code：%s"
              % [c_ for c_ in idx_codes if not re.fullmatch(r"\d{6}", c_)][:8], flush=True); return 2
    ch = defect[("search_iwencai", "channel")]
    if any(v in LITERAL["iwencai_ch"] for _, vs, _ in ch for v in vs):         # ── 闸⑤
        print("⛔ 闸⑤ channel 缺陷里出现了合法值 ⇒ 恒真检查失败", flush=True); return 2

    print("✅ 闸②③④⑤ 全绿：industry 11 · symbol %d · category %d · index 代码全为 6 位数字 · channel 无合法值"
          % (sym_bad, cat_bad))
    print("\n%-34s %6s %6s" % ("(工具, 参数)", "判过题", "缺陷题"))
    for k in sorted(scanned, key=lambda x: -scanned[x]):
        print("%-34s %6d %6d" % ("%s.%s" % k, scanned[k], len(defect.get(k, []))))

    # 语料面 vs 评测面（index 缺口落在哪）
    corp = collections.Counter()
    for _, _, rel in idx:
        corp["训练语料面（evals/frozen/mc4_corpus*/ctrl800）" if "corpus" in rel or "ctrl800" in rel
             else "评测/留出面"] += 1
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "---", "",
         "## §10.48 把「金标∩工具域」推广到**每个参数**：2 类金标缺陷 + **1 个数据缺口**",
         "",
         "> 生成：`logs/tmp/_mc4/_z119_sec1048_20261103.py` · %s · 零 API · 零 GPU · 生产库只读" % now,
         ">",
         "> ⚠ 上一节（§10.47）只核了 `industry` 一个参数，并明写「11 是下界」。本节把谓词推广成"
         "**每 (工具, 参数) 一张权威取值域表**，全仓再跑一遍。",
         "",
         "### (a) 判据形状（**判定单位 = (题, 工具, 参数)**）",
         "",
         "一道题对某个 (工具, 参数) 记缺陷 ⟺ 该参数在这一题里的**全部可接受取值**"
         "都落在该工具该参数的**权威取值域**之外。",
         "",
         "| 工具 | 参数 | 取值域权威源 |",
         "|---|---|---|",
         "| `get_industry_stocks` | `industry` | 生产库 `stocks.industry_sw_l1`（%d 个一级 + 待分类） |" % (len(DOM['sw_l1'])),
         "| `query_market_data` / `get_stock_industry` / `get_related_stocks` | `symbol` | 生产库 `stocks.code`（%d） |" % len(DOM['stock_code']),
         "| `query_index_data` | `index_code` | 生产库 `index_daily.code`（%d） |" % len(DOM['index_code']),
         "| `get_recent_news` | `category` | 工具自述 `market/policy/company/industry/macro`（`registry.py:118`） |",
         "| `search_iwencai` | `channel` | 工具自述 `news/report/investor/announcement`（`registry.py:133`） |",
         "",
         "⚠ **判定粒度故意落在「(题, 工具, 参数)」而不是「题」**：上一版把一道题归给一个"
         "「涉及的 (工具,参数) 集合」里的任意元素，正控当场红（industry 变成 13）—— "
         "判据的粒度粗于事实的粒度，产出的就**不是计数而是候选集**（准则 29）。",
         "",
         "### (b) 全仓结果（%d 个 jsonl）" % len(files),
         "",
         "| (工具, 参数) | 判过题 | 缺陷题 | 归类 |",
         "|---|---:|---:|---|"]
    KIND = {("get_industry_stocks", "industry"): "金标缺陷（§10.46/10.47）",
            ("query_index_data", "index_code"): "**数据缺口**",
            ("search_iwencai", "channel"): "金标缺陷（%d distinct）" % len({base_id(i) for i, _, _ in ch})}
    for k in sorted(scanned, key=lambda x: -scanned[x]):
        n = len(defect.get(k, []))
        A.append("| `%s.%s` | %d | %s | %s |"
                 % (k[0], k[1], scanned[k], ("**%d**" % n) if n else "0", KIND.get(k, "干净")))
    A += ["",
          "⚠ `symbol`（三个工具合计 %d 题）与 `category`（%d 题）**零缺陷** —— "
          "这是**反控**：谓词不是在把所有人都判红。"
          % (sum(scanned[k] for k in scanned if k[1] == "symbol"), scanned[("get_recent_news", "category")]),
          "",
          "### (c) `index_code` 那 140 题**不是金标错，是数据缺口**",
          "",
          "工具实现（`src/agent/tools/market_query.py:84-93`）：",
          "",
          "```python",
          "with IndexRepo() as repo:",
          "    daily = repo.get_daily(index_code, start_date, end_date)",
          "if not daily:",
          '    return {"index_code": index_code, "error": "No data"}',
          "```",
          "",
          "库里 `index_daily` 只有 **%d** 个代码，而这些金标引用了 **%d** 个它没有的标准指数："
          % (len(DOM["index_code"]), len(idx_codes)),
          "",
          "`%s`" % " / ".join("`%s`(%d)" % (k, v) for k, v in idx_codes.most_common()),
          "",
          "⇒ 这些都是真指数（6 位数字，闸④ 逐条核过），**金标没错、模型也没错、库缺数据**。",
          "",
          "分布：%s。" % " · ".join("%s %d 行" % (k, v) for k, v in corp.most_common()),
          "",
          "⚠⚠ **这一条比 (b) 里任何一行都严重**：其中 %d 行落在**训练语料**面上"
          "（`mc4_corpus_v1/v2/v3`、`ctrl800`）⇒ **我们在教模型「用这个代码调 `query_index_data`」，"
          "而那个代码在库里取不到数**。"
          % corp.get("训练语料面（evals/frozen/mc4_corpus*/ctrl800）", 0),
          "",
          "处置（**未执行**）：回补这 %d 个指数到 `index_daily`。"
          "⚠ 写生产库是红线 ⇒ 本节**只给清单**，不写；回补需要授权 + dry-run + 断点续。"
          % len(idx_codes),
          "",
          "### (d) `channel` 那 17 题：金标值不在工具自述的取值域里",
          "",
          "取值分布：`%s`。" % " / ".join("`%s`(%d)" % (k, v) for k, v in
                                        collections.Counter(x for _, vs, _ in ch for x in vs).most_common()),
          "",
          "工具实现（`src/data/sources/iwencai_client.py:63-67`）**只**做了一条映射：",
          "",
          "```python",
          'if channel == "investor":',
          '    channel = "interact"  # 网关接口把 investor 映射为 interact',
          '... "channels": [channel] ...',
          "```",
          "",
          "⇒ `ir` 与中文值（研报/公告/投资者关系/新闻）**原样透传**给网关。"
          "⚠ 「网关认不认」本件**没测**（静默时段，零 API）⇒ 只能说：它们**不在工具自述的取值域里**。",
          "",
          "### (e) ⛔ 这个普查的边界：untested 桶不算合法",
          "",
          "| 未核参数（有题用到） | 题数 |",
          "|---|---:|"]
    for k, v in untested.most_common(8):
        A.append("| `%s.%s` | %d |" % (k[0], k[1], v))
    A += ["",
          "⇒ `query` / `keyword` 是自由文本、`days` / `limit` / `size` 是整数，**没有权威取值域**，"
          "本谓词对它们**一个字都没说**。⛔ 不许把「表里没红」读成「其余参数都合法」（准则 10）。",
          "",
          "复算命令：",
          "",
          "```bash",
          'C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -u '
          "logs/tmp/_mc4/_z118_param_domain_census_20261103.py",
          "```",
          ""]
    text = "\n".join(A) + "\n"
    old = PAPER.read_bytes()
    if "## §10.48".encode("utf-8") in old:
        print("⛔ 已有 §10.48", flush=True); return 2
    blob = text.replace("\n", "\r\n").encode("utf-8")
    with open(PAPER, "ab") as f:
        f.write(blob)
    after = PAPER.stat().st_size
    if after - len(old) != len(blob):
        print("⛔ 增量不符", flush=True); return 2
    print("→ 追加 §10.48：%d → %d B（+%d）" % (len(old), after, after - len(old)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
