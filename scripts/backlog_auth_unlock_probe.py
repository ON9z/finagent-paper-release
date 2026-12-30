# -*- coding: utf-8 -*-
"""问：未收口里，有没有【只因为授权类词】才被判开的？

## 它回答什么

2026-10-05 用户把授权面扩到「含关记录」之后，唯一**可能**因此解锁的，是那一批
「**事已做完 / 不再需要人点头，而格首只因为一个授权类词才判开**」的条目。
本脚本把这一批**从 134 条里挑出来**（⛔ 不裁决，只挑候选 —— 裁决必须读整格）。

⚠⚠ **这一批有【两类】，而本脚本第一版只挑了一类**（2026-10-05 实测，见下反面教材）：

  类① 首标记**不**判开 ∧ 正文含授权词（例如 `🟡 待用户裁…`）
  类② 首标记**自己就是**授权词（例如 `⛔ 未授权 …` · `⏳ 待用户裁决 …`）

⚠ 第一版漏了类②，理由是我写了一句推论「首标记自己就判开 ⇒ 与授权无关」——
  **它对 ⏳ 多半成立，对 `⛔ 未授权` 恰好是反的**：那一格的首标记【就是】授权词本身。
  实测（logs 侧一次性量）：134 条 open 里类②有 **2** 条（`A3` · `A97`）—— 两条都不在类①里。
  ⇒ ⭐ 判据：**「首标记判开」不等于「首标记判的是别的事」** —— ⛔ 别用「谁判开的」代替「判的是什么」。

⚠⚠ **修完类②我又漏了第三批，成因不同**：我拿 `AUTH_WORDS`（一个**白名单**）去 head 上找，以为齐了 ——
  而白名单**天生会漏**：`⏳ 待裁（需用户点名）` 一个词都不命中。改用**宽模式** `HEAD_BROAD`
  在同一窗口上跑，结果 ⭐ **两个 head 探测面各漏各的**（白名单漏 A129/W41/W42 · 宽模式漏 A3）。
  ⇒ ⭐ 判据：**词表报的数是【下界】不是【全量】**（`work-style-guard-shape-default-deny`）；
  ⛔ 把词表扩长不算换通路 —— 要**两个形状不同的探测面各跑一遍、看差集**（本脚本已把它打进输出）。

## 口径（⛔ 全部取自 `backlog_status` 自己，⛔ 不自编尺子）

    open  ≡  _state_of(status) == STATE_OPEN          （四值：done/open/unknown/not_todo）

⚠ **本脚本第一版量错过一次，留在这里当反面教材**：初版写成
`_state_of ∉ {done, not_todo}` ⇒ 得 **266**，而真值是 **134**
—— 差在**把 132 条 `unknown`（格内无标记）一起算进来了**（266 = 134 + 132）。
⇒ 判据：报一个计数之前，先问「它和权威口径**是不是同一个谓词**」。
（权威 = `python -X utf8 scripts/backlog_status.py` 头部那一行。）

## 下界（⭐ 数出来的闸必须断言下界，否则它塌到 0 也全绿）

`data['open']` 与 `_state_of==open` 的计数**必须相等**（⚠ 2026-10-31 起：前者已扣掉第三态
⇒ 等式改为「未收口 + 第三态里判 open 的 == 四值 open 总数」，见下面 `_third_open`）；
不等 ⇒ 打印「⛔ 口径分歧」并退 2（⛔ 不静默给一个数）。

⚠ **下界只放在【稳定量】`total` 上**（`TOTAL_FLOOR`）。原来的「open ≥ 100」已废弃 ——
它对一个**会向下漂**的量放定值下界，`A93` 裁决把第三态摘出 `open` 之后它**恒红**
（⛔ 红的原因不是账本坏了，是尺子被挪了）。⇒ 判据：**漂移量只断言恒等式，不断言绝对值。**
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import scripts.backlog_status as bs  # noqa: E402

AUTH_WORDS = ("未授权", "等授权", "待授权", "等用户", "待用户", "等点头", "待点头", "等裁决")
TOTAL_FLOOR = 400  # ⚠ 只拦【总项塌陷】；⛔ 不再对 `open` 放定值下界（见 docstring）
HEAD = 20  # 类② 的判据窗口：授权词是否落在【首标记附近】

# ⚠ AUTH_WORDS 是【白名单】⇒ 它报的数是【下界】（见 docstring）。第二条形状不同的通路：
#   宽模式，专门捞白名单形状覆盖不到的写法（如「需用户点名」）。
HEAD_BROAD = re.compile(r"(等|待|需|请|归)[^，。；·|]{0,6}(用户|点头|裁决|授权)")


def main() -> int:
    rep = bs.parse()
    dist: collections.Counter = collections.Counter()
    rows = []
    for sec in rep["sections"]:
        for it in sec["items"]:
            st = str(it.get("status") or "")
            state = bs._state_of(st)
            dist[state] += 1
            # ⭐ 2026-10-31（`A93` 落地后的接线半）：第三态**不计未收口** ——
            #   `dist` 仍按四值全量统计（`sum(dist) == total` 那条断言不变），
            #   但 `rows`（= 本脚本口中的「未收口」）必须与 `parse()['open']` 同尺。
            if bs._is_third_state(it):
                continue
            if state != bs.STATE_OPEN:
                continue
            rows.append((str(it["id"]).lstrip("#"), bs._lead_mark(st),
                         [w for w in AUTH_WORDS if w in st],
                         [w for w in AUTH_WORDS if w in st[:HEAD]], st[:HEAD], sec["title"]))

    print("四值分布:", dict(dist), " sum=", sum(dist.values()), " total=", rep["total"])
    print("未收口 (_state_of==open) =", len(rows), "   data['open'] =", rep["open"])

    # ⭐ 下界 + 口径一致性（双向）
    # ⭐ 恒等式（不随人口漂移）：未收口 + 第三态里判 open 的 == 四值 open 总数。
    #   漏算（漏把第三态摘出去）与重复算（两边都算）**两个方向**都会红。
    _third_open = sum(
        1 for sec in rep["sections"] for it in sec["items"]
        if bs._is_third_state(it)
        and bs._state_of(str(it.get("status") or "")) == bs.STATE_OPEN)
    if (len(rows) != rep["open"] or sum(dist.values()) != rep["total"]
            or len(rows) + _third_open != dist[bs.STATE_OPEN]
            or rep["total"] < TOTAL_FLOOR):
        print("⛔⛔ 口径分歧 —— 本脚本的 open 谓词与 backlog_status 不一致，或账本/解析器坏了。")
        print("     ⛔ 本脚本的计数【不可用】（别信上面的数）。")
        return 2

    lead_open = [r for r in rows if r[1] in bs._LEAD_OPEN]
    cls1 = [r for r in rows if r[1] not in bs._LEAD_OPEN and r[2]]     # 首标记不判开 ∧ 全格含白名单词
    clsB = [r for r in rows if r[3]]                                    # head 上 白名单 命中
    clsC = [r for r in rows if HEAD_BROAD.search(r[4])]                 # head 上 宽模式 命中
    ids = {r[0] for r in cls1} | {r[0] for r in clsB} | {r[0] for r in clsC}
    print("  首标记 ∈ _LEAD_OPEN =", len(lead_open))
    print("  正文含授权类词（不论首标记） =", sum(1 for r in rows if r[2]))
    print()
    for tag, lst, idx in (("类① 首标记【不】判开 ∧ 全格含白名单词", cls1, 2),
                          ("类B head(%d) 上白名单命中" % HEAD, clsB, 3),
                          ("类C head(%d) 上【宽模式】命中" % HEAD, clsC, None)):
        print("⭐ %s : %d" % (tag, len(lst)))
        for r in lst:
            extra = r[4] if idx is None else " ".join(r[4].split())
            print("   %-7s lead=%-3s  %s" % (r[0], r[1], extra[:60]))
    onlyB = {r[0] for r in clsB} - {r[0] for r in clsC}
    onlyC = {r[0] for r in clsC} - {r[0] for r in clsB}
    print()
    print("⚠⬆ 两个 head 探测面【各漏各的】：仅 B 命中 =", sorted(onlyB), " · 仅 C 命中 =", sorted(onlyC))
    print("⭐ 逐条读整格的候选集 = 类① ∪ 类B ∪ 类C =", len(ids))
    print("   ", sorted(ids))
    print("⚠ 候选集到此为止 —— 判「能不能关」必须【读整格】，⛔ 不是看这一行。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
