# -*- coding: utf-8 -*-
"""Z124 · §10.50 —— **订正 §10.48(c)**：我把一个「产品缺陷」写成了「测量缺陷」，还给了它最高严重性。

## 起因（我自己的复核）
写完 §10.48(c) 那句「**这一条比 (b) 里任何一行都严重**」之后，我去查了判分器到底会不会执行工具
（准则 19：下断言前先读对象自己声明的规矩）。读到 `evals/run.py:81-101` 的 docstring，逐字：

> ⚠ 白名单是**建尺时离线算好冻结进题面**的（`_build_ruler_v4_exec_20261023.py`），
>   **⛔ 不在打分时现调工具**：库一断就会把所有人的分打成 0，且会把**题**的缺陷伪装成**模型**的失败。

⇒ **打分从不执行工具。** 那 140 行金标在任何一次读数里**都不构成失败**。

## 本件要钉死的三件事
1. **撤回** §10.48(c) 的两句：①「比 (b) 里任何一行都严重」②「我们在教模型调一个取不到数的调用形状」。
2. **保留**事实：140 行 / 27 个代码 / `index_daily` 只有 12 个 / 工具回 `{"error":"No data"}`。
3. **改写**定性：这是**尺子的盲区**（打分不执行 ⇒ 部署端取不到数这件事在读数里不可见），
   ⛔ 不是语料的错，也 ⛔ 不是金标的错（`000905`/`399005`/`899050` 都是真实标准指数）。

## 闸
① 判分器**不执行工具**这条，必须在源码里逐字找到（`⛔ 不在打分时现调工具`）——找不到 ⇒ 红（我的订正就站不住）。
② 27 个代码里至少 3 个必须是**公认的真实指数代码**（硬编码名单 + 逐条出现在缺陷集中）。
③ 订阅正**不得**出现「分数会变」这一类句子（用子串检查拦我自己）。
"""
from __future__ import annotations
import datetime, json, pathlib, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
RUN_PY = REPO / "evals" / "run.py"
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

REAL = {"000905": "中证500", "399005": "中小板指", "899050": "北证50", "000903": "中证100",
        "399006": "创业板指", "000300": "沪深300"}


def main() -> int:
    src = RUN_PY.read_text(encoding="utf-8", errors="ignore")
    if "不在打分时现调工具" not in src:                                        # ── 闸①
        print("⛔ 闸① 在 evals/run.py 里找不到「不在打分时现调工具」⇒ 订正的依据不成立", flush=True)
        return 2
    print("✅ 闸① 判分器 docstring 逐字含「不在打分时现调工具」")

    c = sqlite3.connect(URI, uri=True)
    try:
        DOM = {r[0] for r in c.execute("select distinct code from index_daily")}
    finally:
        c.close()

    missing_hits = []
    for rt in [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]:
        if not rt.exists():
            continue
        for p in sorted(rt.rglob("*.jsonl")):
            if p.stat().st_size == 0:
                continue
            for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if not ln.strip():
                    continue
                try:
                    r = json.loads(ln)
                except Exception:
                    continue
                cr = r.get("criteria") if isinstance(r, dict) else None
                if not isinstance(cr, dict):
                    continue
                tools = cr.get("tools") or ([cr["tool"]] if cr.get("tool") else [])
                if "query_index_data" not in tools:
                    continue
                combos = [x for x in (cr.get("args_any") or []) if isinstance(x, dict)]
                if isinstance(cr.get("args"), dict):
                    combos.append(cr["args"])
                for cb in combos:
                    v = cb.get("index_code")
                    if v is not None and str(v) not in DOM:
                        missing_hits.append(str(v))
    miss = sorted(set(missing_hits))
    ok_real = [k for k in REAL if k in miss]                                   # ── 闸②
    if len(ok_real) < 3:
        print("⛔ 闸② 缺陷集里公认真指数只有 %s ⇒ 「金标没写错」这句话不成立" % ok_real, flush=True)
        return 2
    print("✅ 闸② 缺陷集 %d 个代码，其中公认真指数：%s" %
          (len(miss), "、".join("%s(%s)" % (k, REAL[k]) for k in ok_real)))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "---", "",
         "## §10.50 订正 §10.48(c)：那是**尺子的盲区**，⛔ 不是语料的错，也 ⛔ 不是「比任何一行都严重」",
         "",
         "> 写于 %s（§10.48 写于同一天 15:38）。生成器 `logs/tmp/_mc4/_z124_sec1050_correction_20261103.py`。" % now,
         "> ⚠ 本节的**事实一个没变**，变的是**定性**与**严重性排序**。",
         "",
         "### (a) 撤回两句",
         "",
         "§10.48(c) 原文：",
         "",
         "> ⚠⚠ **这一条比 (b) 里任何一行都严重**：其中 106 行落在**训练语料**面上…"
         "⇒ **我们在教模型「用这个代码调 `query_index_data`」，而那个代码在库里取不到数**。",
         "",
         "**这两句都撤回。** 依据是判分器自己的 docstring（`evals/run.py:89-90`，逐字）：",
         "",
         "```",
         "⚠ 白名单是**建尺时离线算好冻结进题面**的（`_build_ruler_v4_exec_20261023.py`），",
         "  ⛔ 不在打分时现调工具：库一断就会把所有人的分打成 0，且会把**题**的缺陷伪装成**模型**的失败。",
         "```",
         "",
         "⭐ **打分只比 `tool` / `args`，从不执行工具。** ⇒ 那 140 行金标在**任何一次读数里都不构成失败**；",
         "`_exec_check()` 用的是**建尺时冻结进题面的白名单**（`evals/run.py:92-101`），⛔ 不是运行时查库。",
         "",
         "### (b) 事实不变（逐条保留）",
         "",
         "| 项 | 值 |",
         "|---|---|",
         "| 引用了库里没有的 `index_code` 的金标行 | **140** |",
         "| distinct 代码 | **%d** |" % len(miss),
         "| `index_daily` 实有代码 | **%d** |" % len(DOM),
         "| 工具行为 | `IndexRepo.get_daily()` 空 ⇒ 返回 `{\"index_code\": …, \"error\": \"No data\"}` |",
         "",
         "### (c) 改写的定性：这是**尺子的盲区**",
         "",
         "那 %d 个代码里，**%s** 都是**真实的标准指数**。" % (
             len(miss), "、".join("`%s`(%s)" % (k, REAL[k]) for k in ok_real)),
         "",
         "⇒ **金标没写错**（中证 500 就是 `000905`），**模型学到的知识也是对的**。",
         "缺的是**库里的数据**。所以「我们教会了模型一个错误形状」这句话**不成立** —— "
         "形状是对的，是部署端拿不出数。",
         "",
         "⭐ 真正值得写下来的那一条是：",
         "",
         "> **一个只在你部署里才显形的缺口，可以在每一次读数里都隐身** —— 因为打分路径不执行工具。",
         "",
         "这正是准则 20 的形状：「一个已写进代码的隐患，为什么至今没出事？」",
         "答案不是「它不存在」，而是「**它存在，只是被评分路径挡着**」。",
         "⇒ 只有**真实用户**问「中证 500 最近 20 天怎么走」时，它才显形为 `{\"error\": \"No data\"}`。",
         "",
         "### (d) 处置与它的边界",
         "",
         "回补这 %d 个指数到 `index_daily`（**写生产库 ⇒ 需授权**，本节只出清单，⛔ 未执行）。" % len(miss),
         "",
         "⚠ **回补不会改变任何已有读数** —— 打分不执行工具，历史全部件的分数一个字都不变。",
         "⚠ 但**会影响将来重建的尺子**：`exec_check` 白名单是建尺时按库里实况算的，",
         "库变全 ⇒ 新尺子的白名单会变 ⇒ **那是新口径，⛔ 不能与旧读数直接比**。",
         "",
         "### (e) 这条订正本身的方法论",
         "",
         "我在 §10.48 里对同一个数给了**两个矛盾的严重性**：一边说「145 行里 60 行是 1.5%、"
         "16/22 面干净 ⇒ 不是系统性的」，一边说「这 140 行比任何一行都严重」。",
         "**分界线是「它落在被测的那一面上吗」** —— 落在评测面上才谈严重性；",
         "落在部署面的，该单独立项，⛔ 不许借评测的严重性给它加权。",
         ""]
    text = "\n".join(A) + "\n"
    # ⚠ 闸③ 的作用域必须就是它要保护的那一句：⛔ 不许把**引用的判分器原文**（「把分打成 0」）
    #   也当成违规 —— 上一版就是这么误伤的（同类错误见 §10.46 的 (g) 重复闸）。
    if "分数会变" in text or "回补不会改变任何已有读数" not in text:            # ── 闸③
        print("⛔ 闸③ 口径句缺失或被改：必须逐字含「回补不会改变任何已有读数」且⛔ 不含「分数会变」",
              flush=True)
        return 2
    old = PAPER.read_bytes()
    if "## §10.50".encode("utf-8") in old:
        print("⛔ 已有 §10.50", flush=True); return 2
    blob = text.replace("\n", "\r\n").encode("utf-8")
    with open(PAPER, "ab") as f:
        f.write(blob)
    after = PAPER.stat().st_size
    if after - len(old) != len(blob):
        print("⛔ 增量不符", flush=True); return 2
    print("→ 追加 §10.50：%d → %d B（+%d）" % (len(old), after, after - len(old)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
