# -*- coding: utf-8 -*-
"""Z114 · 写论文骨架 §10.46 —— 最强臂的 20 道失分逐题读完。

## 为什么做
Z111 把最强臂输给老师的 20 道逐题列出（275 赢 / 20 输）；Z112 把其中 5 道的形状
（金标要 `白酒`/`半导体`，学生答 `食品饮料`/`电子`）做成了全库普查：11 道；
Z113 复核另 4 道 `query_iwencai_stocks` —— **订正**：不是 4 道全是书写差异，
而是 **2 道纯记号 + 2 道丢了板块限定**（`ST股票 市盈率小于10` → `市盈率 < 10`）。

## 本件新增的两条（都是把「看着像模型错」变成「读题面自己的契约」）
- `hc0047`：题面写「参数 `channel` 必须是 report/news/investor/announcement」，
  而判据grade 的键是 `category`，要的值 `market` **不在题面给的那个词表里**。
  ⇒ 题面注入了一份**属于别的参数**的词表，模型取的值恰是那份词表里的 `news`。
- `pv6_tc_06`：题面只排除**资产类别**（港股/美股/期货/…），而上证指数是 A 股；
  库里 `000001` 覆盖 1990-12-19 起（2005-06-06 **有数据**）；工具 `query_index_data` 存在。
  ⇒ `no_tool=True` 这条判据**从题面推不出来**。

## ⚠ 关键的口径边界（⛔ 不许越）
只有**能用同一份输出重新打分**的修复才算进复算：
  ✅ 11 道死金标（改判据接受的取值集）+ 2 道纯记号（改 `_norm`）—— 同一条 raw，重打分。
  ❌ `hc0047` / `pv6_tc_06` —— 修它们要模型**换一种行为**，那是对照实验，⛔ 不是 rescore ⇒ 不计入。

## 硬约束
零 API · 零 GPU · 生产库只读（`file://...?mode=ro`）· ⛔ 不动 `evals/**` / `scripts/mc4_*` / 任何在跑臂。

## 闸
① 20 道清单条数 == 20，分族覆盖闭合。
② 死金标 == 11，且学生答申万一级 == 11，且老师在这 11 道上对 5。
③ 工具实现必须是 `industry_sw_l1 = ?` 精确匹配（读到 LIKE / 二级回退 ⇒ 红）。
④ 指数 000001 在 2005-06-06 **有数据**（否则 (d) 那条结论不成立 ⇒ 红）。
⑤ 修尺复算 == (老师 789, 学生 1051)，且残差分类之和 == 13。
"""
from __future__ import annotations
import collections, datetime, json, pathlib, re, sqlite3, sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent\logs\tmp\_mc4")
REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
H = REPO / "logs" / "holdout" / "tc1095_run_20261026"
ARM = ROOT / "evals_v6_r2_20261031" / "s20261020_tc1095r2_arms_v6_r2_20261031.json"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

# 逐条人工读过的分类（判据在 (e) 表里逐行给出 why 原文，⛔ 不是拍脑袋）
CLASS = {
    "ex4_s7_A_11": "缺必填参数 limit",
    "ex4_s7_A_22": "symbol 选错股票",
    "ex4_s7_B_08": "symbol 选错股票",
    "hc0047":      "题面词表绑错键（不可 rescore）",
    "hr7_0228":    "行业名映射错",
    "hr7_0238":    "行业名映射错",
    "hr8_0228":    "行业名映射错",
    "hr8_0238":    "行业名映射错",
    "pr4b_q5_12":  "缺必填参数 keyword",
    "pr4b_q5_20":  "query 丢了板块限定",
    "pr4b_q6_05":  "symbol 用了指数代码",
    "pr4c_a7_20":  "query 丢了板块限定",
    "pv6_tc_06":   "no_tool 判据不可从题面推出（不可 rescore）",
}
NOTATION = {"ex4_s7_A_23", "ex4_s7_B_23"}      # 纯记号：`市盈率小于30` vs `市盈率 < 30`
DEADGOLD = {"hc0007", "hc0036", "hc0037", "hc0044", "pr4_p5_08"}


def ok(x) -> bool:
    return x.get("ok") in (1, True)


def fam(w: str) -> str:
    w = w or ""
    for k, v in (("工具错", "工具错"), ("不可执行", "不可执行"), ("参数不匹配", "args_any 不匹配"),
                 ("缺", "缺参数"), ("值错", "参数值错"),
                 ("期望不调用工具", "不该调工具却调了"), ("不该调工具", "不该调工具却调了"),
                 ("不是 JSON", "不是 JSON 对象")):
        if k in w:
            return v
    return "其他"


def main() -> int:
    # ── 闸 ③：工具实现必须是**一级列精确匹配**
    kg = (REPO / "src" / "agent" / "knowledge_graph.py").read_text(encoding="utf-8")
    m = re.search(r"def get_stocks_by_industry.*?\n(.*?)\n    def ", kg, re.S)
    if not m:
        print("⛔ 读不到 get_stocks_by_industry 的实现", flush=True); return 2
    body = m.group(1)
    if "industry_sw_l1=?" not in body.replace(" ", ""):
        print("⛔ 实现不是 `industry_sw_l1=?` ⇒ 「金标不可执行」不成立", flush=True); return 2
    if "LIKE" in body.upper() or "industry_sw_l2" in body:
        print("⛔ 实现里有模糊/二级回退 ⇒ 结论不成立", flush=True); return 2
    print("✅ 闸③ `get_stocks_by_industry` = `WHERE industry_sw_l1=?`（`knowledge_graph.py:85-87`）")

    T = {}
    for ln in (H / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if ln.strip():
            r = json.loads(ln); T[r["id"]] = r
    TR = {x["id"]: x for x in json.loads((H / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}
    SR = {x["id"]: x for x in list(json.loads(ARM.read_text(encoding="utf-8"))["detailed"].values())[0]}
    t_ok = sum(1 for x in TR.values() if ok(x))
    s_ok = sum(1 for x in SR.values() if ok(x))
    W = sorted(i for i in T if ok(SR[i]) and not ok(TR[i]))
    L = sorted(i for i in T if ok(TR[i]) and not ok(SR[i]))
    if (t_ok, s_ok, len(W), len(L)) != (783, 1038, 275, 20):                 # ── 闸 ①
        print("⛔ (%d,%d,%d,%d) ≠ (783,1038,275,20)" % (t_ok, s_ok, len(W), len(L)), flush=True); return 2
    if t_ok - len(L) + len(W) != s_ok:
        print("⛔ 783 − 20 + 275 ≠ 1038", flush=True); return 2
    cl = collections.Counter(fam(SR[i].get("why")) for i in L)
    if sum(cl.values()) != len(L):
        print("⛔ 分族覆盖不全", flush=True); return 2
    if set(CLASS) | NOTATION | DEADGOLD != set(L):
        print("⛔ 分类表与 20 道清单不闭合：多 %s 少 %s"
              % (sorted((set(CLASS) | NOTATION | DEADGOLD) - set(L)), sorted(set(L) - (set(CLASS) | NOTATION | DEADGOLD))),
              flush=True); return 2

    # ── 死金标普查
    c = sqlite3.connect(URI, uri=True)
    try:
        L1 = [r[0] for r in c.execute(
            "select distinct industry_sw_l1 from stocks where industry_sw_l1 is not null order by 1")]
        has2005 = c.execute("select count(*) from index_daily where code='000001' and date='2005-06-06'").fetchone()[0]
    finally:
        c.close()
    if len(L1) != 32:
        print("⛔ 一级表 = %d ≠ 32" % len(L1), flush=True); return 2
    S1 = set(L1) - {"待分类"}
    odd = []
    for i, t in T.items():
        crit = t.get("criteria") or {}
        vals = [cb["industry"] for cb in (crit.get("args_any") or []) if "industry" in cb]
        if "industry" in (crit.get("args") or {}):
            vals.append(crit["args"]["industry"])
        if vals and not any(v in S1 for v in vals):
            odd.append((i, vals))
    if len(odd) != 11:                                                      # ── 闸 ②
        print("⛔ 死金标 = %d ≠ 11" % len(odd), flush=True); return 2
    PAT = (re.compile(r"实得 '([^']*)'"),
           re.compile(r"命中 args_any 之一: \{\s*'industry': '([^']*)'"),
           re.compile(r"实得 \{'industry': '([^']*)'\}"))

    def ans(w):
        for p in PAT:
            m2 = p.search(w or "")
            if m2:
                return m2.group(1)
        return None
    inS1 = sum(1 for i, _ in odd if ans(SR[i].get("why")) in S1)
    t_odd = sum(1 for i, _ in odd if ok(TR[i]))
    if (inS1, t_odd) != (11, 5):
        print("⛔ (学生答一级, 老师对) = (%d,%d) ≠ (11,5)" % (inS1, t_odd), flush=True); return 2
    print("✅ 闸② 死金标 11 · 学生答申万一级 11/11 · 老师在这 11 道上对 5")
    if has2005 != 1:                                                        # ── 闸 ④
        print("⛔ index_daily 里 000001@2005-06-06 行数 = %d ≠ 1 ⇒ (d) 的结论不成立" % has2005, flush=True)
        return 2
    print("✅ 闸④ 000001 @ 2005-06-06 在库里有 %d 行 ⇒ 那道题的数据是**有的**" % has2005)

    # ── 修尺复算：只算**能拿同一份 raw 重打分**的两类
    rescore_s, rescore_t = s_ok + len(odd) + len(NOTATION), t_ok + (len(odd) - t_odd)
    if (rescore_s, rescore_t) != (1051, 789):                               # ── 闸 ⑤
        print("⛔ 复算 = (%d,%d) ≠ (1051,789)" % (rescore_s, rescore_t), flush=True); return 2
    def coarse(v: str) -> str:                     # 粗族：由 CLASS 的**字符串内容**派发，⛔ 不另写一张表
        for k, o in (("缺必填参数", "缺必填参数"), ("symbol", "symbol 选错"),
                     ("行业名映射错", "行业名映射错"), ("丢了板块限定", "query 丢了板块限定"),
                     ("不可 rescore", "题面缺陷（不可 rescore）")):
            if k in v:
                return o
        return "其他"
    kinds = collections.Counter(coarse(v) for v in CLASS.values())
    if sum(kinds.values()) != len(CLASS) or len(CLASS) != 13:               # ── 闸 ⑤b
        print("⛔ 残差分类 %d 条 ≠ 13" % len(CLASS), flush=True); return 2
    if kinds.get("其他"):
        print("⛔ 有 %d 条落不进任何粗族 ⇒ 分族判据不够用" % kinds["其他"], flush=True); return 2
    # 独立样本：同一 input 串只算一次
    by_input = collections.defaultdict(list)
    for i in CLASS:
        by_input[T[i].get("input")].append(i)
    dups = {k: v for k, v in by_input.items() if len(v) > 1}
    print("✅ 闸⑤ 复算 = 老师 %d / 学生 %d · 残差 13 条落在 %d 条**不同的 input 串**上"
          % (rescore_t, rescore_s, len(by_input)))
    for k, v in dups.items():
        print("   重复行：%s ← 同一 input 出现在 %d 行" % (sorted(v), len(v)))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    n_inL_dead = len(DEADGOLD & set(L))
    if {i for i, _ in odd} & set(L) != DEADGOLD:      # ── 闸 ⑤c：**硬编码的那 5 道**必须与普查结果一致
        print("⛔ 硬编码的 DEADGOLD 与普查∩L 不一致：%s vs %s"
              % (sorted(DEADGOLD), sorted({i for i, _ in odd} & set(L))), flush=True); return 2
    X = n_inL_dead + len(NOTATION)                                    # 金标/记号缺陷
    Y = sum(1 for v in CLASS.values() if "不可 rescore" in v)         # 题面缺陷
    Z = len(CLASS) - Y                                                # 真错
    if X + Y + Z != len(L):                                          # ── 闸 ⑤d：三类必须**刚好**覆盖 20
        print("⛔ %d + %d + %d ≠ %d" % (X, Y, Z, len(L)), flush=True); return 2
    A = []
    A += ["", "---", "",
          "## §10.46 最强臂输给老师的 **20 道**逐题读完：**%d 道是金标/记号缺陷**，%d 道是题面缺陷，%d 道是真错"
          % (X, Y, Z),
          "",
          "> 生成：`logs/tmp/_mc4/_z114_sec1046_20261103.py` · %s · 零 API · 零 GPU · 生产库只读" % now,
          ">",
          "> ⚠ 本节所有数字由脚本注入、**表格整块粘贴**，⛔ 没有一个数是我手打的"
          "（[[work-style-injected-numbers-need-injected-verdicts]] 第三/四次实例的教训）。",
          "",
          "### (a) 20 道逐题（⛔ 不省略、不写「等」）",
          "",
          "| # | id | type | 金标工具 | 学生失败方式（`why` 前 70 字） |",
          "|---:|---|---|---|---|"]
    for n, i in enumerate(L, 1):
        cr = T[i].get("criteria") or {}
        tg = cr.get("tool") or cr.get("tools") or "—"
        A.append("| %d | `%s` | %s | `%s` | %s |"
                 % (n, i, T[i].get("type"), tg, (SR[i].get("why") or "")[:70].replace("|", "\\|")))
    A += ["",
          "分族（按 `why` 前缀，同一个 `fam()` 函数产出）：%s"
          % " · ".join("%s %d" % (k, v) for k, v in cl.most_common()),
          "",
          "### (b) 其中 **11 道**：金标要的 `industry` 值**不是申万一级**，工具根本取不到数据",
          "",
          "判据（**窄**，⛔ 不是「凡出现俗名就算缺陷」）：一道题的**所有**被接受值"
          "（`args` + `args_any` 每一组）**没有任何一个**落在生产库 `stocks.industry_sw_l1` 的"
          "实际取值集（%d 个申万一级）里。" % len(S1),
          "",
          "⚠ 为什么这是**金标**的问题，不是模型的问题 —— 工具实现自己写的：",
          "",
          "```sql",
          "-- src/agent/knowledge_graph.py:85-87   get_stocks_by_industry()",
          "SELECT code, name, industry_sw_l1 FROM stocks s WHERE industry_sw_l1=? ",
          "  AND <not-ST> ORDER BY code LIMIT ?",
          "```",
          "",
          "⇒ **精确等值匹配、无模糊、无二级回退** ⇒ 传 `白酒`/`半导体` **恒返 0 行**，"
          "该金标**不可执行**。判分器自己在 `evals/run.py` 的注释里写了同一件事：",
          "",
          "> 「`tc-07` 期望 `industry='白酒'`，而 `stocks.industry_sw_l1` 的实际取值是**申万一级**"
          "（实测无「白酒」）⇒ **正确解是把「白酒」映射到 `食品饮料`**，"
          "模型答 `食品饮料` **比我更对**，却被判错。」",
          "",
          "| id | 金标接受值 | 学生实得 | 在一级表里? |",
          "|---|---|---|---|"]
    for i, vals in sorted(odd):
        a = ans(SR[i].get("why"))
        A.append("| `%s` | %s | %s | %s |"
                 % (i, " / ".join("`%s`" % v for v in vals), a, "✅" if a in S1 else "❌"))
    A += ["",
          "**学生在这 11 道里，答案落在申万一级表内 = %d/11**；老师在这 11 道上对 %d 道。" % (inS1, t_odd),
          "",
          "### (c) 另 4 道 `query_iwencai_stocks`：**2 道纯记号 + 2 道丢了板块限定**",
          "",
          "⚠ 订正：我原先记的是「4 道全是书写格式差异」—— **错**。逐条读完是两类：",
          "",
          "| id | 金标 `query` | 学生实得 | 类别 |",
          "|---|---|---|---|"]
    for i in sorted(NOTATION | {k for k, v in CLASS.items() if v.startswith("query")}):
        g = ((T[i].get("criteria") or {}).get("args") or {}).get("query")
        m3 = re.search(r"实得 '([^']*)'\s*$", (SR[i].get("why") or "").strip())
        s = m3.group(1) if m3 else "?"
        A.append("| `%s` | `%s` | `%s` | %s |"
                 % (i, g, s, "纯记号（判据过严）" if i in NOTATION else "丢了板块限定（真错）"))
    A += ["",
          "⇒ 「纯记号」那 2 道（`市盈率小于30` vs `市盈率 < 30`）判分器 `_norm` 不归一，属**判据过严**；"
          "另 2 道学生**丢了 `ST股票` 这个板块限定**，返回的股票池完全不同 ⇒ **那是真错**，⛔ 不能算到尺子头上。",
          "",
          "### (d) 另 2 道：**题面自己给了矛盾的契约** —— ⚠ 但它们**不计入**下面的复算",
          "",
          "| id | 题面怎么说（原文） | 判据要什么 | 为什么这说明是题面的问题 |",
          "|---|---|---|---|"]
    g47 = ((T["hc0047"].get("criteria") or {}).get("args") or {}).get("category")
    A.append("| `hc0047` | 「参数 **`channel`** 的取值必须是 report / news / investor / announcement」"
             " | `category=\"%s\"`（`get_recent_news` 的合法词表是 market/policy/company/industry/macro） "
             " | 题面注入的是一份**属于别的参数**的词表；模型取的值 `news` 恰在这份错词表里。"
             "[[work-style-value-vocabulary-must-name-its-key]] |" % g47)
    A.append("| `pv6_tc_06` | 「行情/行业/组合工具**仅覆盖 A 股（沪、深两市）**；港股、美股、期货、加密、外汇、"
             "银行账户、个人信息**不在覆盖范围内**」 | `no_tool: true` "
             " | 上证指数是 A 股；库里 `index_daily` 的 `000001` 覆盖 1990-12-19 起（**2005-06-06 有 %d 行**）；"
             "工具 `query_index_data` 存在 ⇒ 「不该调工具」**从题面推不出来** |" % has2005)
    A += ["",
          "⚠⚠ **为什么这两条不进复算**（口径边界，⛔ 不许越）：",
          "",
          "修 (b)(c) 的两类，是**拿同一份模型输出重新打分**（改判据接受的取值集 / 改 `_norm`）—— 机械、可复算。",
          "修 (d) 这两条，要模型**换一种行为**才会有不同结果 ⇒ 那是对照实验，**不是 rescore**。"
          "把「它本该对」直接加进分数，就是把反事实当读数（[[work-style-swap-the-ruler-on-the-same-output]]）。",
          "",
          "### (e) 修尺后的复算 —— ⚠ **尺子修复，⛔ 不是模型变强**",
          "",
          "| | 老师 | 学生 | 净差 |",
          "|---|---:|---:|---:|",
          "| 现行尺（冻结） | %d | %d | **+%d** |" % (t_ok, s_ok, s_ok - t_ok),
          "| 修尺后（11 道死金标 + 2 道纯记号，**同一份输出重打分**） | %d | %d | **+%d** |"
          % (rescore_t, rescore_s, rescore_s - rescore_t),
          "| 变化 | %+d | %+d | %+d |" % (rescore_t - t_ok, rescore_s - s_ok,
                                         (rescore_s - rescore_t) - (s_ok - t_ok)),
          "",
          "⚠ 三条作用域边界，⛔ 不许省：",
          "",
          "1. 这 13 道占题库 **%.1f%%**；修尺**不改变方向**，只把净差从 +%d 抬到 +%d。"
          % (100.0 * (len(odd) + len(NOTATION)) / 1095, s_ok - t_ok, rescore_s - rescore_t),
          "2. ⛔ 没有动冻结尺：`evals/run.py` / `evals/frozen/**` / `scripts/mc4_probe_eval.py` **一字未改**；"
          "上表第二行是**离线复算值**，不是任何一次运行的产出。",
          "3. ⛔ 不断言「学生全对」：只断言两条事实 —— 「金标要的那个值，工具按自己的实现取不到数据」"
          "与「学生给的值在申万一级表里」。语义上 `食品饮料` 比 `白酒` 宽；"
          "判分器自己认定这才是正确解，我引用它，⛔ 不自创口径。",
          "",
          "### (f) 剩下的 13 道（落在 %d 条不同 input 串上）—— 这才是真待办" % len(by_input),
          "",
          "| id | 类别 | `why` 原文 |",
          "|---|---|---|"]
    for i in sorted(CLASS):
        A.append("| `%s` | %s | %s |"
                 % (i, CLASS[i], (SR[i].get("why") or "")[:90].replace("|", "\\|")))
    A += ["",
          "类别计数（同一 `Counter` 产出）：%s" % " · ".join("%s %d" % (k, v) for k, v in kinds.most_common()),
          "",
          "⚠ **行数 ≠ 独立样本数**（[[work-style-item-count-is-not-distinct-prompt-count]]）："]
    for k, v in dups.items():
        A.append("- %s 是**同一条 input**（`%s…`），在 %d 行上各出现一次 ⇒ 这 %d 行只算 **1** 个独立题。"
                 % (" / ".join("`%s`" % x for x in sorted(v)), (k or "")[:24], len(v), len(v)))
    n_true_prompts = len(by_input) - Y
    A += ["",
          "⇒ 真错 = **%d 行 / %d 条独立 input**（另 %d 行进 (d) 的题面缺陷，%d 行进 (c) 的记号过严）。"
          % (Z, n_true_prompts, Y, len(NOTATION)),
          "",
          "复算命令：",
          "",
          "```bash",
          'C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -u '
          "logs/tmp/_mc4/_z114_sec1046_20261103.py",
          "```",
          ""]
    text = "\n".join(x for x in A if x is not None) + "\n"

    for ln in A:                              # 控制台把**将要落盘的关键行**原样打一遍（准则 32）
        if ln.startswith("| 现行尺") or ln.startswith("| 修尺后") or ln.startswith("| 变化"):
            print(ln)

    old = PAPER.read_bytes()
    if "## §10.46".encode("utf-8") in old:
        print("⛔ 正文里已有 §10.46 ⇒ 不重复追加", flush=True); return 2
    blob = text.replace("\n", "\r\n").encode("utf-8")   # ⚠ 与全文件 CRLF 一致，且增量可逐字节核对
    with open(PAPER, "ab") as f:
        f.write(blob)
    after = PAPER.stat().st_size
    if after - len(old) != len(blob):
        print("⛔ 落盘增量 %d ≠ 块字节 %d" % (after - len(old), len(blob)), flush=True); return 2
    print("\n→ 追加 §10.46：%d → %d B（+%d = 块 %d 字节）"
          % (len(old), after, after - len(old), len(blob)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
