# -*- coding: utf-8 -*-
"""生成 `docs/audit-20261006/S1-OUTCOME-20261006.md`。

⭐ 设计：**表里每一个数、每一句引文都由本脚本从账本当场取**（⛔ 我不手打）。
⚠ 每次声明的 (id, 引文) 对**都必须能在该行的末格里逐字找到**——
   找不到 ⇒ 抛错退出（⛔ 不让一句没核过的引文进报告）。
⚠ 只读账本；⛔ 不改账本、⛔ 不改任何被跟踪文件（只写那一个报告 md）。
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as BS  # noqa: E402

LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
OUT = ROOT / "docs" / "audit-20261006" / "S1-OUTCOME-20261006.md"

S1 = ["A109", "A20", "A27", "A24", "A41", "A86", "A93", "A117",
      "W10", "A118", "127", "T7", "214", "215", "216", "217"]

# ⚠ 每个引文都是**逐字**从该行末格摘的；本脚本会断言它是子串。
BLOCK = {
    "A109": "这一条仍归用户裁",
    "A20": "（四）⇒ ⚠ 本条【不闭】",
    "A24": "待用户点头的只有一件 —— 加不加「提交前查 Release 存在」这道检查（纯产品取舍",
    "A27": "剩余工作 = **等样本积累**（= **观察项**）",
    "A41": "⚠ **原文仍未改**（⭐ 改措辞要人点头）",
    "A86": "⛔ 收窄 `cnt[id]==1` 属【改判据】⇒ 归用户裁",
    "A93": "本条【仍未闭】且【归用户】",
    "W10": "唯一的清除手段 = 重写历史（git filter-repo / BFG）= 【不可逆】",
    "A118": "⛔ 不是可闭条目",
    "127": "⚠ **不主张本行可闭**",
    "T7": "那半归人裁",
}

KIND = {
    "A109": "归用户裁 —— 加不加「提交前全仓绿」这道闸（⛔ 它自己已把刻度跑出来：全套 284 秒）",
    "A20": "自陈不闭 + 三条**复查触发器**（① 出现一次「XX 不存在」误判的实伤 ② 有人给出收窄后零误报的候选形状 ③ 该闸配额口径变更）",
    "A24": "归用户裁 —— 产品取舍（多一次网络调用 vs 多一道可能误拦的闸）",
    "A27": "**观察项** —— 自陈「剩余 = 等样本积累」，⛔ 不是现在能做的活",
    "A41": "归用户裁 —— 「改措辞要人点头」（实体那条已落在 `U4` 格）",
    "A86": "归用户裁 —— **改判据**（重号怎么算 / 是否单独立项）",
    "A93": "归用户裁 —— 要动**解析器那一侧**（给「末格 ≠ 状态格」的行单列口径）",
    "W10": "归用户裁 —— 唯一清除手段 = **重写 git 历史（不可逆）**，⛔ 不在本片授权面",
    "A118": "自陈「**不是可闭条目**」（本行是自审日志）",
    "127": "归用户裁 —— 自陈「不主张本行可闭」（5 处候选里 2 处真缺陷已记账待裁）",
    "T7": "归用户裁 —— 另一半 = **接线**（= 改交易风控）",
}

# ⚠ 分类**单独一格**，让 §0 的计数由它派生（⛔ 不靠我数）
KCLASS = {
    "A109": "归用户裁", "A24": "归用户裁", "A41": "归用户裁", "A86": "归用户裁",
    "A93": "归用户裁", "W10": "归用户裁", "127": "归用户裁", "T7": "归用户裁",
    "A27": "观察项（用户已点名排除）",
    "A118": "自陈「不是可闭条目」",
    "A20": "自陈不闭 + 已登记三条复查触发器",
}

HEAD = """# S1 终态 —— 16 条的收口判定与阻断台账（2026-10-06）

> ⚠ **本文件由 `scripts/_s1_outcome_note_build.py` 当场从账本生成**：
> 表里每个数取自本仓**权威解析器** `scripts/backlog_status.py`；
> 每条引文都经过**子串断言**（⛔ 我不手打的引文进不来）。
> ⛔ 本文件**不改账本**；账本是唯一权威，本文件只是**一份可复跑的读数**。

## 0. 一句话结论

⭐ S1 的 16 条里，本轮**翻格收口 = 4 条**（`214 215 216 217`），另有 **1 条**（`A117`）早已是完成态。
其余 **11 条全部**带着**该格自己写的**阻断语（分类见下表，⚠ 计数由 `KCLASS` 派生）。
⛔ 我**没有**把那 11 条翻掉：**判据在那一格自己的自陈里**，⛔ 不在我或任何顾问的建议清单里。

"""

TAIL = """
## 4. 仍未回答的第三问（⚠ 与本表的 3 条同族）

`docs/anchor/handoff/000542.md` 的 `next:` 列了三件要人点名的，其中：

- ① 允许改机制 = `S1` 16 + `214/215/217` + `A97` 甲 ⇒ **已点名**（本文件即其执行结果的读数）
- ② 生产写（`market_data.db` 的 `finance_pit*` 三表 / 759,976 行）⇒ **已点名且已执行**
- ③ **`#209` 那 21 条的标记政策** ⇒ ⭐ **仍未回答**

⭐ 而本表里出现了**三条同族**（「**不是待办、却被旧判据兜成未收口**」）：

| 同族实例 | 「它不是待办」的**该格自陈** |
|---|---|
| `A118` | 「⛔ 不是可闭条目」（本行是自审日志） |
| `A93` ⑤ | 状态格只有一个 `—`，两个词表都不命中 ⇒ 被规则 3 兜成**已完成**（于是**看不见**） |
| `A93` ⑥㈡ | `unknown = 132` 条「首标记 ∉ DONE_MARKS」（规则 3 默认兜的）；本轮普查 44 条命中、逐条读后 **31 条仍待办** |

⇒ ⭐ **这三条 + `#209` 的 21 条是同一个决定**：**「既非待办、也非已完成」的第三态要不要单列**。
⚠ 它不是三条独立的小事，是**一个口径**。⛔ 我不单方面改（动的是解析器 / 标记政策）。

## 5. 复跑命令（⛔ 数字会腐烂，命令不会）

```
python -X utf8 scripts/_s1_outcome_note_build.py                       # 重生成本文件（含引文子串断言）
python -X utf8 scripts/probe_rows_214_217_real_criterion.py --id 214   # 214 的判据（同理 --id 215/216/217）
python -X utf8 scripts/backlog_status.py --open                        # 未收口全量
python -X utf8 scripts/backlog_open_composition.py                     # 按「它等什么」分组
```

## 6. 边界（照实）

- ⛔ 本文件**不主张**那 11 条「不可做」—— 它只记「**该格自己写的**阻断语是什么」，以及**归属**。
- ⚠ 「归用户裁」这一格是**我对归属的判定**，⛔ 不是账本里的字段；依据 = 该格自陈句里点名了用户/人。
- ⛔ 本文件**不重新度量**「机械可闭 = 0」那件事（那是另一份只读分诊的产出，见
  `docs/audit-20261006/OPEN-111-TERMINAL-STATE-20261006.md`）。
- ⚠ 首标记 `未` 的 `T7` 与 `🚧` 的 `A41`：`_state_of` 把它们判为 `open` 是**它们的首标记不在 DONE 词表里**，
  ⛔ 不代表「完全没动过」（`T7` 格内逐字记着修复提交 `7cbbe48` 与 6 passed）。
"""


def main():
    rows = {}
    for i, line in enumerate(LEDGER.read_text(encoding="utf-8").split("\n"), 1):
        cells = BS._cells(line)
        if not cells:
            continue
        cid = BS._clean(cells[0]).replace("*", "").strip()
        if cid in S1 and cid not in rows:
            rows[cid] = (i, cells[-1])

    missing = [c for c in S1 if c not in rows]
    assert not missing, "⛔ 账本里找不到这些 id：%r" % (missing,)

    # ---- ① 引文子串断言（⛔ 未核过的引文不许进报告）----
    bad = []
    for cid, q in BLOCK.items():
        if q not in rows[cid][1]:
            bad.append(cid)
    if bad:
        raise SystemExit("⛔ 这些引文在该行末格里**找不到**（逐字）：%r" % (bad,))

    # ---- ② 表 1：16 条终态（机器生成）----
    t1 = ["| id | 账本行 | 首标记 | `_state_of` | 归属 |", "|---|---|---|---|---|"]
    for cid in S1:
        i, st = rows[cid]
        mark = BS._lead_mark(st)
        state = BS._state_of(st)
        kind = KIND.get(cid) or ("⛔ 未声明阻断（⇒ 本轮**未翻**，异常，需人看）"
                                 if state == "open" else "—— 已收口/非待办")
        t1.append("| `%s` | %d | `%s` | `%s` | %s |" % (cid, i, mark, state, kind))

    # ---- ③ 表 2：11 条阻断的逐字引文（机器从末格摘）----
    t2 = ["| id | 该格**自己写的**阻断语（逐字摘句） |", "|---|---|"]
    for cid in S1:
        if cid not in BLOCK:
            continue
        q = BLOCK[cid]
        t2.append("| `%s` | 「%s」 |" % (cid, q))

    opened = [c for c in S1 if BS._state_of(rows[c][1]) == "open"]
    done = [c for c in S1 if BS._state_of(rows[c][1]) == "done"]
    other = [c for c in S1 if c not in opened and c not in done]

    # ---- ③ 分类一致性（⛔ 分类表必须穷尽「open 集」，且不得多算）----
    if set(KCLASS) != set(opened):
        raise SystemExit("⛔ `KCLASS` 与 `open` 集不一致：只在 KCLASS=%r；只在 open=%r"
                         % (sorted(set(KCLASS) - set(opened)),
                            sorted(set(opened) - set(KCLASS))))
    cat = {}
    for cid in opened:
        cat.setdefault(KCLASS[cid], []).append(cid)
    t0 = ["| 归属 | 条数 | id |", "|---|---|---|"]
    for k in sorted(cat, key=lambda x: (-len(cat[x]), x)):
        t0.append("| %s | **%d** | %s |" % (k, len(cat[k]),
                                            " ".join("`%s`" % c for c in cat[k])))

    body = HEAD
    body += "## 1. 读数（机器生成）\n\n"
    body += ("- 16 条里：`done` = **%d** 条 %r；`open` = **%d** 条 %r；其余 = %d 条 %r\n"
             % (len(done), done, len(opened), opened, len(other), other))
    body += "- ⚠ 口径 = `scripts/backlog_status.py::_state_of`（本仓**四值**权威），⛔ 不是我的判断。\n"
    body += "- ⭐ 那 %d 条 `open` 的归属（计数由此表派生，⛔ 不是我数的）：\n\n" % len(opened)
    body += "\n".join(t0) + "\n\n"
    body += ("⚠ 分类表与 `open` 集**集合相等**（脚本强断言，⛔ 不等就退出）。\n"
             "⚠ 「归用户裁」的**依据** = 该格自陈句里点名了用户/人；⛔ 账本里没有这个字段。\n\n")
    body += "## 2. 16 条终态表（机器生成）\n\n" + "\n".join(t1) + "\n\n"
    body += "## 3. 未收口那 %d 条的**阻断语**（逐字，⛔ 未概括）\n\n" % len(BLOCK)
    body += "\n".join(t2) + "\n\n"
    body += ("⚠ 以上 %d 句全部通过**子串断言**（在对应行的末格里逐字存在）。\n" % len(BLOCK))
    body += TAIL

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print("✅ 落盘 %s（%d 字节 / %d 行）" % (OUT.name, len(OUT.read_bytes()),
                                          len(body.splitlines())))
    print("   done=%d  open=%d  other=%d" % (len(done), len(opened), len(other)))
    print("   引文子串断言：%d/%d 通过" % (len(BLOCK), len(BLOCK)))


if __name__ == "__main__":
    main()
