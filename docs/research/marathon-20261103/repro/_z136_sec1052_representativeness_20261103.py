# -*- coding: utf-8 -*-
"""Z136 · **跑之前**量 §10.52 那条前提：那 13 个词对 183 道「换工具」到底覆盖多少。

## 为什么要在结果产生之前量
§10.49 用 13 个词去回答「183 道换工具是不是尺子过严」。论文自己在作用域一栏写着：
「前提是这 13 个词是那 183 道的代表性抽样；**该前提本身没有被本表检验**」。
⇒ 这个前提**不依赖今晚的结果**，现在就能量；而**看过结果之后再挑代表性** = 事后挑口径。
⇒ 本件只回答一件事：**那 183 道里有多少道落在这 13 个词上**。
   ⛔ 不评价 Jaccard、⛔ 不改判决阈值、⛔ 不判断「代不代表」。

## ⚠ 为什么不能直接从 `INDUSTRY-VOCAB-41-20261103.md` 的表里加总
那张表的失败方式列是**每个词的【主导】失败方式**（`_z95` 的 `m.most_common(1)`），
⛔ 不是该词该方式的**全部**道数。实测（2026-11-03 16:2x）：41 行主导数加总 = **216**，
而 §10.41(c) 登记的三种方式合计 = **274** ⇒ 差 **58** 道分散在各词的次要方式里
（⚠ 这 58 道是我**算出来**的：274 − 216；⛔ 不是我数过的）。
⇒ 从文档加总会得到一个**偏小的分子，且偏差不是随机的**（哪个词次要方式多，哪个词就被少算）。
⇒ 本件改走**上游**：直接读 `logs/holdout/tc1095_run_20261026`，逐题判方式
   （判定逻辑与 `logs/tmp/_mc4/_z95_industry_vocab41_20261103.py:60-68` **逐字相同**，含同一个 `TOOL` 常量）。

## 判据单位（准则 29）
事实的最小单位 = **一道错题**；词表一行的对象 = **一个俗名** ⇒ 一对多。
⇒ 本件给的是**覆盖计数**，⛔ 不是「代表性检验」的 p 值。

## 闸
① 题数必须 1095 / 1095（题面与老师结果各一份）。
② 分组必须复现已知的 (**667**, **20**)，且「不需映射」那 20 道老师全对。
③ 词表必须恰好 **41** 种。
④ 三种失败方式必须合计 **274**（183 / 71 / 20），且「其他」桶必须为 **0**
   （⛔ 不为 0 就说明我的 mode() 与写论文那一次不是同一把尺子 ⇒ 停下核）。
⑤ 13 个词必须**逐个**在词表里。

⚠ 结构：`compute()` 出数、`main()` 只打印。写论文的 `_z137` **import 本文件的 compute()**
   ⇒ 「量到的那个数」与「写下的那个数」由**同一个函数**产出（准则 32）。
"""
from __future__ import annotations
import collections
import json
import pathlib
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
H = REPO / "logs" / "holdout" / "tc1095_run_20261026"
TOOL = "工具错: 期望 ['get_industry_stocks']"          # ⚠ 与 _z95 逐字相同
EXPECT_MODES = {"换工具": 183, "没映射": 71, "映射错": 20}   # §10.41(c)
THIRTEEN = ["信创", "锂电", "固废", "游戏", "燃气", "特钢", "化妆品", "光模块",
            "农药", "城商行", "多元化企业", "炼化", "生猪"]        # 逐字 = `_z122` 的 TERMS


class GateFail(RuntimeError):
    """闸红了。`main()` 负责打印并返回 2。"""


def ok(x) -> bool:
    return x.get("ok") in (1, True)


def mode(w: str) -> str:
    w = w or ""
    if w.startswith(TOOL):
        return "换工具"
    if "不可执行" in w:
        return "没映射"
    if w.startswith("参数不匹配 args_any"):
        return "映射错"
    return "其他:" + w[:16]


def compute() -> dict:
    T = {}
    for ln in (H / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln:
            r = json.loads(ln)
            T[r["id"]] = r
    TR = {x["id"]: x for x in json.loads(
        (H / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}
    if len(T) != 1095 or len(TR) != 1095:                                     # ── 闸①
        raise GateFail("⛔ 闸① 题数 %d / %d ≠ 1095" % (len(T), len(TR)))

    rows = []
    for i, t in T.items():
        s = t.get("slots") or {}
        if not s.get("industry") or not s.get("sw"):
            continue
        rows.append((i, s["industry"], s["sw"], TR[i]))
    need = [r for r in rows if r[1] != r[2]]
    same = [r for r in rows if r[1] == r[2]]
    if (len(need), len(same)) != (667, 20):                                   # ── 闸②
        raise GateFail("⛔ 闸② 需映射 %d / 不需 %d ≠ (667, 20)" % (len(need), len(same)))
    if sum(1 for r in same if ok(r[3])) != 20:
        raise GateFail("⛔ 闸② 「不需要映射」的 20 道里老师没有全对")

    words = collections.defaultdict(set)
    for i, ind, sw, r in need:
        words[ind].add(sw)
    if len(words) != 41:                                                      # ── 闸③
        raise GateFail("⛔ 闸③ 词表 %d 种 ≠ 41" % len(words))

    errs = [(ind, mode(r.get("why") or "")) for i, ind, sw, r in need if not ok(r)]
    cnt = collections.Counter(m for _, m in errs)
    other = {k: v for k, v in cnt.items() if k.startswith("其他")}            # ── 闸④
    got = {k: cnt.get(k, 0) for k in EXPECT_MODES}
    if got != EXPECT_MODES or other:
        raise GateFail("⛔ 闸④ 三种方式 %r ≠ %r · 其他桶 %r ⇒ 先核 mode() 是不是同一把尺子"
                       % (got, EXPECT_MODES, other))

    miss = [t for t in THIRTEEN if t not in words]                            # ── 闸⑤
    if miss:
        raise GateFail("⛔ 闸⑤ 不在词表里：%s" % "、".join(miss))

    S = set(THIRTEEN)
    cov = {k: sum(1 for ind, m in errs if m == k and ind in S) for k in EXPECT_MODES}
    return dict(modes=got, total_err=sum(got.values()), cover=cov,
                cover_total=sum(cov.values()), n_words=len(words),
                n_need=len(need), n_same=len(same))


def main() -> int:
    try:
        d = compute()
    except GateFail as e:
        print(e)
        return 2
    m, tot = d["modes"], d["total_err"]
    print("老师错题 %d 道 = 换工具 %d + 没映射 %d + 映射错 %d（与 §10.41(c) 逐字一致）"
          % (tot, m["换工具"], m["没映射"], m["映射错"]))
    print("\n覆盖（分子 = 落在这 13 个词上的错题；分母 = 同族全部错题）：")
    for k in ("换工具", "没映射", "映射错"):
        print("  · %-4s %3d / %3d = %5.1f%%"
              % (k, d["cover"][k], m[k], 100.0 * d["cover"][k] / m[k]))
    print("  · 合计 %3d / %d = %5.1f%%"
          % (d["cover_total"], tot, 100.0 * d["cover_total"] / tot))
    print("\n⚠ 读数口径（⛔ 别越界）：")
    print("  ① 13 个词是**按老师对率升序取的头 13 行**（全为 0%），⛔ 不是随机抽样")
    print("     ⇒ 「覆盖 X%」回答「今晚那个数管住多少道」，⛔ 不回答「没管住的那部分会怎样」。")
    print("  ② 分子分母都是**老师的**错题（§10.41(h)：这 41 个词是老师的缺口，⛔ 不是学生的待办）。")
    print("  ③ ⛔ 不许拿本表的百分比去和 Jaccard 相乘凑出一个「改判道数」—— 那是两个不同的分母。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
