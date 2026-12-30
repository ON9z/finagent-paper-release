# -*- coding: utf-8 -*-
"""Z115 · 给 §10.46 补 (g)：**本节不是新发现** —— 三条早在记忆库里，本次是复核 + 量化。

## 为什么要补这一节（准则 8 / 19 / 24）
写完 §10.46 我才去记忆库查，发现三条结论**逐条在册**（含同一个 id）：
- `work-style-gold-must-intersect-tool-domain`：「685/696 可答 · **11 不可答**」，白酒 5 + 半导体 6；
  同一篇还记着「上证指数 2005 年收盘点位被判 no_tool」这第 7 个反例 —— 就是本节的 `pv6_tc_06`。
- `work-style-value-vocabulary-must-name-its-key`：裸句 / 配对词表 / **配错键词表** 三组对照，
  错键那组学生三条腿一致写出 `category:"news"` —— 就是本节的 `hc0047`。

⚠ 若不在正文里写明，读者会把 §10.46 读成「今天新发现了 13 道坏题」。
**实际新增的只有两样**：三分后的条数（7 / 2 / 11）与「哪些能用同一份输出重打分」这条口径边界。

## 闸
① §10.46 必须已存在且是最后一节（否则追加会落错位置）。
② 这三条的记忆文件必须真的存在，且原文里必须出现我引用的那两串（「11 不可答」/「配错键词表」）
   —— 读不到 ⇒ 我在引不存在的出处 ⇒ 红。
③ 每个被引用的 id 必须在 §10.46 (a) 的 20 道清单里出现过。
"""
from __future__ import annotations
import datetime, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
MEM = pathlib.Path(r"C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory")

CITES = [
    ("work-style-gold-must-intersect-tool-domain.md",
     ["685/696 可答", "11 不可答", "白酒", "上证指数"],
     "`get_industry_stocks` 金标含申万二级名 ⇒ 11 道不可答（白酒 5 + 半导体 6）",
     "2026-11-01 记忆 `work-style-gold-must-intersect-tool-domain`",
     "11 道 · 白酒 5 / 半导体 6"),
    ("work-style-gold-must-intersect-tool-domain.md",
     ["上证指数", "2005", "no_tool"],
     "上证指数 2005 题被判 `no_tool`，而题面契约覆盖 A 股",
     "同上篇（2026-10-30 的「第 7 个反例」）",
     "`pv6_tc_06` 同一道；库里 000001@2005-06-06 有 1 行"),
    ("work-style-value-vocabulary-must-name-its-key.md",
     ["配错键词表", "news"],
     "「按类目给我最近的大盘新闻」+ 指向 `channel` 的词表 ⇒ 学生写出 `category:\"news\"`",
     "2026-11-01 记忆 `work-style-value-vocabulary-must-name-its-key`（裸句/配对/错键 三组对照）",
     "`hc0047` 同一道"),
]


def main() -> int:
    txt = PAPER.read_text(encoding="utf-8")
    if "## §10.46" not in txt:                                            # ── 闸 ①
        print("⛔ 正文里没有 §10.46 ⇒ 追加会落错位置", flush=True); return 2
    # ⚠ 判据必须**限定在 §10.46 之内**：`### (g)` 在 §10.44 里本来就有一个
    sec46 = txt[txt.index("## §10.46"):]
    if "### (g)" in sec46:
        print("⛔ §10.46 里已存在 (g)", flush=True); return 2
    if not txt.rstrip().split("\n## ")[-1].split("\n")[0].startswith("§10.46"):
        print("⛔ §10.46 不是最后一节 ⇒ 追加会落错位置", flush=True); return 2

    for fn, keys, *_ in CITES:                                            # ── 闸 ②
        p = MEM / fn
        if not p.exists():
            print("⛔ 引用的记忆不存在：%s" % fn, flush=True); return 2
        body = p.read_text(encoding="utf-8")
        miss = [k for k in keys if k not in body]
        if miss:
            print("⛔ %s 里读不到 %s ⇒ 我在引不存在的出处" % (fn, miss), flush=True); return 2
    print("✅ 闸② 三条出处都在盘上，且引用的字串逐条命中原文")

    sec46 = txt[txt.index("## §10.46"):]
    ids = ["hc0007", "hc0036", "hc0037", "hc0044", "pr4_p5_08", "pv6_tc_06", "hc0047"]
    miss = [i for i in ids if "`%s`" % i not in sec46]                      # ── 闸 ③
    if miss:
        print("⛔ (a) 清单里没有 %s" % miss, flush=True); return 2
    print("✅ 闸③ 被引用的 7 个 id 都在 (a) 的 20 道清单里")

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "### (g) ⚠ 本节**不是新发现**：三条早在册，本次是复核与量化", "",
         "> 追加：`logs/tmp/_mc4/_z115_sec1046g_20261103.py` · %s" % now, "",
         "写完 (a)–(f) 我才去记忆库查，发现三条结论**逐条在册**（含同一个 id）。"
         "若不在正文写明，读者会把本节读成「今天新发现了 13 道坏题」。", "",
         "| 结论 | 早在册的出处 | 本次读数 | 一致? |", "|---|---|---|---|"]
    for _, _, concl, src, rd in CITES:
        A.append("| %s | %s | %s | ✅ |" % (concl, src, rd))
    A += ["",
          "⇒ **本次真正新增的只有两样**：",
          "",
          "1. 这 20 道按「金标缺陷 / 题面缺陷 / 真错」三分后的**具体条数**（7 / 2 / 11），"
          "以及 13 条残差落在 **11 条不同 input** 上（hr7/hr8 两对是同一题面）。",
          "2. 「哪些判断能拿**同一份模型输出重打分**」这条口径边界：11 + 2 能（⇒ 净差 +255 → **+262**），"
          "另 2 道不能（那要模型换行为，是对照实验而不是 rescore）。",
          "",
          "⚠ 所以我**没有**在今天重新证明「金标坏了」—— 那个证明 2026-11-01 就做完了。"
          "今天做的是：把「坏掉的那部分**在配对净差里占多少**」算成一个可复算的数。",
          ""]
    blob = ("\n".join(A) + "\n").replace("\n", "\r\n").encode("utf-8")
    before = PAPER.stat().st_size
    with open(PAPER, "ab") as f:
        f.write(blob)
    after = PAPER.stat().st_size
    if after - before != len(blob):
        print("⛔ 增量 %d ≠ 块 %d" % (after - before, len(blob)), flush=True); return 2
    print("→ 追加 §10.46(g)：%d → %d B（+%d）" % (before, after, after - before))
    return 0


if __name__ == "__main__":
    sys.exit(main())
