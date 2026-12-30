# -*- coding: utf-8 -*-
"""⭐ 给「外部否决」桶配一条**「看放行了什么」的通道**：逐条解出**它是靠哪个词进来的**。

## 为什么要有它（2026-10-02，账本 `A70` 复核时量出来的）

`triage_open_items.py` 只按**词表**把「未收口」分桶（`PATS[0]` = 外部否决）。
⚠ 而那张表是**召回型**的（宁可多收，别漏掉真等人点头的）—— 它的一个已知坏法逐字是：
**格里的【历史叙述】命中【现在时】的词**。实测（2026-10-02）：

```
外部否决桶 81 条 · 词频  待裁 39 · 归用户 37 · 用户点名 33 · 用户点头 32
                        待用户 16 · 等用户 11 · 请你裁 3 · 须先点名 2
⭐ 只靠【历史叙述向】两个词（用户点名 / 用户点头）进来的 = 13 条（16%）
   其中最大一批 = 2026-09-25 那批「（F 类，用户点头的「改格即可」）」
```

⚠⚠ **而反例就在同一批里**：`U8` 格内逐字「⛔ 不闭 …**留给你裁**」，却**只**命中「用户点头」
⇒ ⭐ **两个方向都会骗** ⇒ ⛔ **不许拿这 13 条去批量移出桶**（会把真归人的也移出去）✓

## ⛔ 本器只【报】，⛔ 不【关】、⛔ 不改 `PATS`

⭐ 口径**全部复用权威**（`backlog_status.parse()` 的 status 格 + `triage_open_items.PATS`）
—— ⛔ 不另写解析器副本（见记忆「权威源就在旁边，我自编了尺子」）✓

用法（项目根目录）：`python -X utf8 scripts/triage_bucket_words.py`
"""
from __future__ import annotations

import collections
import pathlib
import sys

# ⭐ 向上找仓根（⛔ 不假设自己住在 scripts/ 还是 logs/tmp/ —— 搬过家就静默变 0）
def _repo_root() -> pathlib.Path:
    p = pathlib.Path(__file__).resolve().parent
    for cand in [p, *p.parents]:
        if (cand / ".git").exists():
            return cand
    raise SystemExit("⛔ 找不到仓根（向上没有 .git）")


ROOT = _repo_root()
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as BS      # noqa: E402
import triage_open_items as T    # noqa: E402

# ⭐ 词的【性质】分类（⚠ 这是我的判断，⛔ 不是机器的）
LIVE = ["归用户", "待裁", "待用户", "等用户", "须先点名", "请你裁"]   # 现在就把决定权指向人
NARR = ["用户点名", "用户点头"]                                      # ⚠ 常作【历史叙述】出现

# ⭐ 下界（⚠ 塌了要红，⛔ 不能静默报 0）
MIN_BUCKET = 50
MIN_TOTAL = 400


def main() -> int:
    d = BS.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    open_items = [it for it in items if BS.is_open_item(it)]
    assert d["total"] >= MIN_TOTAL, "⛔ 总项 %s < 下界 %d ⇒ 解析器或文件出事了" % (d["total"], MIN_TOTAL)
    pat = T.PATS[0][1]
    ext = [it for it in open_items if pat.search(it.get("status") or "")]
    print("总 %s · 未收口 %s · 外部否决桶 %d（⭐ 分母就打在标题里）" % (d["total"], d["open"], len(ext)))
    # ⭐ 2026-10-31：原来是对**漂移量**放定值下界（`MIN_BUCKET=50`）—— `A93` 裁决把第三态
    #   摘出 `open` 后，open 87→75、本桶 50→39 ⇒ 它**恒红**（⛔ 不是解析器坏了）。
    #   ⇒ 改成两条**不随人口漂移**的约束：桶非空（防「静默塌成 0」）+ 桶 ⊆ open（防重复计）。
    assert 1 <= len(ext) <= d["open"], (
        "⛔ 桶 %d 条越界（open=%s）⇒ 桶必须非空且不得大于未收口人口" % (len(ext), d["open"]))

    word_hits = collections.Counter()
    by_word = collections.defaultdict(list)
    only_narr = []
    for it in ext:
        st = it.get("status") or ""
        hits = [w for w in (LIVE + NARR) if w in st]
        for w in hits:
            word_hits[w] += 1
            by_word[w].append(it.get("id"))
        if hits and all(w in NARR for w in hits):
            only_narr.append((it.get("id"), hits, st.strip()[:150]))

    print("\n== 各词命中次数（同一行可命中多个词）==")
    for w, n in word_hits.most_common():
        print("  %-8s %3d   %s" % (w, n, "【历史叙述向】" if w in NARR else ""))

    print("\n== ⭐ 只靠【历史叙述向】词进来的 = %d 条 / 分母 %d（%.0f%%）"
          "（⚠ 候选，⛔ 不等于都是假的 —— 反例见模块 docstring 里的 U8）=="
          % (len(only_narr), len(ext), 100.0 * len(only_narr) / max(1, len(ext))))
    for i, (id_, hits, prev) in enumerate(only_narr, 1):
        print("  %2d) %-8s %-16s %s" % (i, id_, ",".join(hits), prev))

    live_ids = {i for w in LIVE for i in by_word[w]}
    print("\n== 对照：靠【真·决定权】词进来的 = %d 条 ==" % len(live_ids))
    print("== ⚠ 两个集合【不是】互补的演示：只在【叙述词】里出现、却写着『留给你裁』的 = U8 这类 ==")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
