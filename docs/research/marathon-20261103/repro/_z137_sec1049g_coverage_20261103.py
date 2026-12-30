# -*- coding: utf-8 -*-
"""Z137 · 把「13 个词覆盖 183 道的 61.7%」写进论文 §10.49(g) —— **在 18:01 那次跑之前**。

## 为什么现在写、而不是出结果之后写
§10.49 的判决要用 13 个词去代表 183 道题。这条**代表性前提**不依赖今晚的数据，
   ⇒ 现在量是「补前置条件」，出结果之后再量就是「事后挑口径」。
⚠ 本件**不改任何判决阈值**，也**不评价** Jaccard 会是多少。

## 数字来源（准则 32）
本件 `import` `_z136_sec1052_representativeness_20261103.compute()` ——
  「量到的那个数」与「写下的那个数」由**同一个函数**产出，
  ⛔ 不是两处各自算一遍再「预测」它们相等。

## 闸
① 锚点 `\\r\\n## §10.50 ` 必须恰好 1 处（插入点 = 它前面）。
② 论文里不得已有 `### (g) 跑之前补量`（幂等）。
③ 写进去的每个数必须来自 `compute()` 的返回值（逐个断言出现）。
④ 孤立 LF 不变；写入走临时文件 + `os.replace`（⛔ 不留中间态）。
"""
from __future__ import annotations
import datetime
import os
import pathlib
import shutil
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
ANCHOR = "\r\n## §10.50 "
TITLE = "### (g) 跑之前补量：那 13 个词只覆盖 183 道里的"
SELF = pathlib.Path(__file__)

sys.path.insert(0, str(SRC))
import _z136_sec1052_representativeness_20261103 as Z136          # noqa: E402


def main() -> int:
    try:
        d = Z136.compute()
    except Z136.GateFail as e:
        print(e, flush=True)
        return 2
    m, cov, tot = d["modes"], d["cover"], d["total_err"]
    pct = lambda a, b: "%.1f%%" % (100.0 * a / b)                  # noqa: E731

    t = PAPER.read_bytes().decode("utf-8")
    if t.count(ANCHOR) != 1:                                                   # ── 闸①
        print("⛔ 闸① 锚点 %r 命中 %d 次 ≠ 1" % (ANCHOR, t.count(ANCHOR)), flush=True)
        return 2
    if TITLE in t:                                                             # ── 闸②
        print("✅ 闸② 本节已存在 ⇒ 幂等退出", flush=True)
        return 0

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [TITLE + " **%d 道**（%s）" % (cov["换工具"], pct(cov["换工具"], m["换工具"])),
         "",
         "> %s · 生成器 `repro/_z136_sec1052_representativeness_20261103.py`"
         "（只读 · 零 API · 零 GPU · 五道入口闸）。**写在 18:01 那次跑之前。**" % now,
         "> 本节量的是 §10.49 自己的**前置条件**（13 个词能不能代表那 183 道），"
         "⛔ 不评价 Jaccard，⛔ 不改任何判决阈值。",
         "",
         "**为什么不直接从 `INDUSTRY-VOCAB-41-20261103.md` 的表里加总**：那张表的失败方式列"
         "是**每个词的主导方式**（`_z95` 里取的是 `m.most_common(1)`），"
         "41 行的主导数加总只有 **216** 道，而 §10.41(c) 登记的是 **%d** 道（%d + %d + %d）"
         "⇒ 从文档加总会得到一个**偏小且偏差非随机**的分子"
         "（哪个词的次要方式多，哪个词就被少算）。"
         "⇒ 本节改为直接读上游 `logs/holdout/tc1095_run_20261026` 逐题判方式，"
         "判定逻辑与 `_z95` 逐字相同。" % (tot, m["换工具"], m["没映射"], m["映射错"]),
         "",
         "| 失败方式 | 落在 13 个词上 | 同族全部 | 覆盖 |",
         "|---|---:|---:|---:|"]
    for k in ("换工具", "没映射", "映射错"):
        L.append("| %s | %d | %d | **%s** |" % (k, cov[k], m[k], pct(cov[k], m[k])))
    L += ["| **合计** | **%d** | **%d** | **%s** |" % (cov_total_ := d["cover_total"], tot,
                                                       pct(cov_total_, tot)),
          "",
          "**读法（⛔ 三条越界）**",
          "",
          "1. 这 13 个词是**按老师对率升序取的头 13 行**（13 个词的对率全是 0%%），"
          "⛔ **不是随机抽样** ⇒ 「覆盖 %s」只回答「今晚那个数**管住多少道**」，"
          "⛔ 不回答「**没管住的那 %d 道**（%d − %d）会怎样」。它们**系统性偏向**老师最不熟的词，"
          "而「越不熟的词越可能换工具」正是 §10.41(b) 已测的 r = −0.513 那条。"
          # ⚠ 2026-11-03 16:0x 订正：初版这里**手写了「45 道」**（183 − 113 实际是 70）。
          #   ⭐ 这就是「注入的数是算的，句子里的数字是我手写的」那次的原样复发 ⇒ 现在**算出来**。
          % (pct(cov["换工具"], m["换工具"]),
             m["换工具"] - cov["换工具"], m["换工具"], cov["换工具"]),
          "2. 分子分母都是**老师的**错题（§10.41(h)：这 41 个词是老师的缺口，⛔ 不是学生的待办）。",
          "3. ⛔ **不许**拿本节的百分比去乘 Jaccard 凑一个「改判道数」 —— "
          "百分比的分母是 183 道题，Jaccard 的分母是某个词的股票集合，**两个不同的分母**。",
          ""]
    block = "\r\n".join(L) + "\r\n"

    new = t.replace(ANCHOR, "\r\n" + block + ANCHOR, 1)
    reg_i = new.find(TITLE)
    reg = new[reg_i:new.find("\r\n## §10.50 ", reg_i)]
    for tok in (str(m["换工具"]), str(cov["换工具"]), str(tot), pct(cov["换工具"], m["换工具"])):   # ── 闸③
        if tok not in reg:
            print("⛔ 闸③ 写进去的区域里找不到 %r ⇒ 数字没落到位" % tok, flush=True)
            return 2
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:                                                         # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1), flush=True)
        return 2

    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAPER)
    b1 = PAPER.read_bytes()
    print("→ §10.49(g) 已插入：%d → %d B（%+d）· 孤立 LF %d"
          % (len(b0), len(b1), len(b1) - len(b0), lone1))

    shutil.copyfile(SELF, DST / SELF.name)
    src136 = SRC / "_z136_sec1052_representativeness_20261103.py"
    shutil.copyfile(src136, DST / src136.name)
    print("→ repro/ 同步 _z136 + _z137")
    return 0


if __name__ == "__main__":
    sys.exit(main())
