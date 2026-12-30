# -*- coding: utf-8 -*-
"""未收口项的**全账本**成分量具 —— 「这 134 条各自在等什么」。

## 存在理由（2026-10-05）

仓里【已有】两把相关的尺子，但**域都不是全账本**：

| 尺子 | 域 | 2026-10-05 实测 |
|---|---|---|
| `scripts/backlog_status.py` | **全账本 571** | `open = 134`（本脚本的**人口**来源）|
| `scripts/check_pending.py` 的「按它等什么」分组 | **只 🚧 活动挂起项那一节**（129 行）| 域内 42 ⇒ 等你 30 / 等条件 10 / 说不清 2 |
| `docs/OPEN-FOR-YOU-34-REAL-20261005.md` | 同上（🚧 节）| 真·待点头 34 |

⇒ ⭐ **134 里的 93 条（69%）住在另外 33 个小节里**，从未进过「一次点头裁一片」那个视图。
本脚本把这 134 条**全部**按同一把尺子分桶，并**当场自校准**（⛔ 不靠自证）。

## ⛔ 三件必须先知道的事（都实测过）

1. ⚠ **`--json` 的 `desc` 是【截断的】**：`backlog_status.parse()` 里
   `desc = _clean(cells[1])[:110]` ⇒ ⛔ **不能拿来作文本分类**。
   实测（134 条）：用截断 desc 分得 **83/38/13**，用**完整单元格**分得 **83/41/10**，
   **3 条**改变分类（`A66`/`A112`/`#210`，全是 `说不清→等条件`）。
   ⇒ ⭐ 本脚本**从账本原文取完整单元格**，并与 `--json` **逐条配对**（配对不上就停）。
2. ⚠ **节标题会被改写**：`parse()` 把 `## 🚧 活动挂起项（09-17 收工前必须回到这里…）`
   裁成节 `🚧 活动挂起项` ⇒ ⛔ **按节标题配对 134/134 全不中**。改用「(归一 id, desc 前 50 字)」做内容锚。
3. ⚠ **输出是【候选集】，⛔ 不是义务计数**：`blob` = 整格（状态格是 append 累积的），
   所以「一格里提到了『待裁』」不等于「这一条就是在等人裁」。
   判据粒度粗于事实粒度 ⇒ 只能输出候选（准则 29）。⚠ 与 `check_pending` 同款、同因。

## 用法

    python -X utf8 scripts/backlog_open_composition.py            # 全量报告
    python -X utf8 scripts/backlog_open_composition.py --json      # 机器可读（给 hook / 分身）
"""
from __future__ import annotations

import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from backlog_status import _cells, _clean, _state_of  # noqa: E402

LEDGER = ROOT / "docs" / "backlog-master-20260917.md"

# ⭐ **只有一份**尺子：ASK/COND 直接**从 `check_pending.py` 的源码里取**（⛔ 不复制）。
#   ⚠ 为什么（2026-10-05）：仓里已经有**两份**副本（`check_pending.py:890-891` 与
#     `_ask_deepseek_recluster_20260929.py:29 ASK_SRC`，后者自带「逐字相同」自检）。
#     ⛔ 再抄第三份 = 又一条会各自漂移的路径（准则 17：半个修复 / 准则 23：判据该用在哪几处）。
#   ⇒ ⭐ 改成**读源码**：找不到就**炸**（⛔ 不静默退化成空正则 —— 空正则会恒真）。
_SRC = (ROOT / "scripts" / "check_pending.py").read_text(encoding="utf-8")


def _regex_from_check_pending(name: str) -> re.Pattern:
    m = re.search(r"^\s*%s = re\.compile\(r\"([^\"]+)\"\)" % name, _SRC, re.M)
    if not m:                     # ⛔ 「没找到」≠「通过」
        raise SystemExit("⛔ 在 scripts/check_pending.py 里找不到 `%s = re.compile(r\"…\")` "
                         "⇒ 尺子取不到，停（⛔ 不退化成空正则）" % name)
    return re.compile(m.group(1))


ASK = _regex_from_check_pending("ASK")
COND = _regex_from_check_pending("COND")
COND_MINE = ("未核", "待核", "未验证", "待部署", "未实现", "零对象")
COND_OBS = ("观察", "持续跟踪")

_bare = lambda x: re.sub(r"[\s*~#]", "", str(x))


def id_key(x) -> str:
    """片集 / 覆盖比对的 id 归一 —— ⚠ 只剥【装饰】(空白 / `*` / `~`)。

    ⛔ **不剥 `#`** —— `#131` 是 id 本身的一部分（实测：账本 571 个 id 里 **61 个**以 `#` 开头）。
    ⚠ 与上面的 `_bare`（**会**剥 `#`）**不许混用**：那个是给 `load()` 与账本原文配对用的。
    """
    return re.sub(r"[\s*~]", "", str(x))


def labels(items) -> list:
    """「等你」组的**跨轮稳定**标签 —— ⚠ 裸 id 撞号的那一组加【节名@id】限定。

    ⚠ 为什么必须**共享**（2026-10-05）：生成者 `_ask_deepseek_recluster_*.py` 与
      消费者 `check_pending.py` 若各写一份 ⇒ 两处手打副本必然分叉，而分叉的症状是
      **静默落选 / 假破裂**（准则 32：量到的那一份必须就是写下的那一份）。
    ⚠ 为什么不用 `backlog_status` 的 `uid`：`backlog_status.py:347-370` 逐字警告它带
      **出现序**、插一行就漂、「**不是引用标识符**」，而这是**跨轮持久工件**。
    """
    cnt = collections.Counter(id_key(x["id"]) for x in items)
    return [label_one(x, cnt) for x in items]


def label_one(x, cnt) -> str:
    """单条标签 —— ⚠ 参数化 `cnt` 是**故意的**：两把尺子若各自重算计数，
    撞号标签就可能不等，而那种不等会伪装成「口径不一致」（准则 32）。"""
    b = id_key(x["id"])
    return b if cnt.get(b, 0) <= 1 else "%s@%s" % (b, x["sec"].split("（")[0].strip())


def classify(blob: str) -> str:
    return "等你" if ASK.search(blob) else "等条件" if COND.search(blob) else "说不清"


def load():
    """→ (population, sections) ；population 的域 = `_state_of(status) == 'open'`。"""
    full, by_id = {}, {}
    for ln in LEDGER.read_text(encoding="utf-8", errors="replace").splitlines():
        c = _cells(ln)
        if len(c) < 2 or c[0] in ("#", "ID", "优先级", "陷阱", "") or set(c[0]) <= set("-: "):
            continue
        t = _clean(c[1])
        full.setdefault((_clean(c[0]), t[:50]), t)
        by_id.setdefault(_clean(c[0]), []).append(t)

    import subprocess
    raw = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "backlog_status.py"), "--json"],
                         cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8").stdout
    d = json.loads(raw)

    pop, allit, miss = [], [], []
    for s in d["sections"]:
        for i in s["items"]:
            st = _state_of(i["status"])
            k = (re.sub(r"[\s*~]", "", str(i["id"])), _clean(i["desc"])[:50])
            if k not in full:
                # ⚠ 兜底（⛔ 不静默丢）：同一 id 在本账本里可能有多行（重号），
                #   而 `parse()` 的 id 归一规则与本脚本的 `_clean` 可能差一个字符。
                #   ⭐ 只在【唯一候选】或【唯一前缀吻合】时采用，⛔ 否则算未配对（宁可停）。
                cand = [z for z in by_id.get(_clean(str(i["id"])), []) if z.startswith(_clean(i["desc"])[:30])]
                if len(cand) == 1:
                    full[k] = cand[0]
                else:
                    miss.append((s["title"], i["id"]))
                    continue
            rec = {"id": i["id"], "kind": i.get("kind"), "sec": s["title"],
                   "status": i["status"], "st": st, "cell": full[k]}
            allit.append(rec)
            if st == "open":
                pop.append(rec)
    if miss:                      # ⛔ 静默丢 = 假绿；口径没对齐就停
        raise SystemExit("⛔ 有 %d 条未与账本原文配对（前 5：%s）⇒ 口径没对齐，停" % (len(miss), miss[:5]))
    return {"total": d.get("total"), "open": d.get("open"),
            "census": collections.Counter(x["st"] for x in allit)}, pop, allit


def composition(pop):
    g = collections.defaultdict(list)
    for x in pop:
        g[classify(x["cell"] + x["status"])].append(x)
    return g


def calibrate(pop_all):
    """在【🚧 节 + 域=`_state_of ∉ {done, not_todo}`】上重跑 —— 必须**逐字复现** `check_pending.py` 自报的三个数。

    ⚠ 域比本脚本的人口**宽**（多含 `unknown`），这正是 `check_pending.py:915` 自己声明的域
      ⇒ ⭐ 校准必须在**它那一套域**上比，⛔ 不是在本脚本的域上比。
    ⚠ 参考值不写死：从 `check_pending.py` 的**实际输出**里读（⛔ 不抄文档、⛔ 不抄记忆）。
    """
    import subprocess
    raw = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "check_pending.py")],
                         cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
                         errors="replace").stdout
    want = {}
    for key in ("等你", "等条件", "说不清"):
        m = re.search(r"%s\s+(\d+) 条" % key, raw)
        want[key] = int(m.group(1)) if m else None
    if any(v is None for v in want.values()):      # ⛔ 「没读到」≠「通过」（准则 10）
        raise SystemExit("⛔ 从 check_pending 输出里读不到三个组数 ⇒ 校准未运行，停（原输出前 2000 字）：\n%s"
                         % raw[:2000])
    my = collections.Counter(classify(x["cell"] + x["status"]) for x in pop_all
                             if x["sec"] == "🚧 活动挂起项" and x["st"] not in ("done", "not_todo"))
    return tuple(my[k] for k in ("等你", "等条件", "说不清")), tuple(want[k] for k in ("等你", "等条件", "说不清"))


def main() -> int:
    meta, pop, allit = load()
    g = composition(pop)
    mine, want = calibrate(allit)

    ok = mine == want
    if "--json" in sys.argv:
        print(json.dumps({"open": len(pop), "total": meta["total"],
                          "census": dict(meta["census"]),
                          "composition": {k: [str(x["id"]) for x in g[k]] for k in g},
                          "calibration": {"mine_cal_domain": list(mine),
                                          "check_pending": list(want), "ok": ok}},
                         ensure_ascii=False))
        return 0 if ok else 2

    print("全账本 总项=%s  未收口=%d（域 = `_state_of=='open'`）" % (meta["total"], len(pop)))
    print("  四值普查：%s" % dict(meta["census"]))
    print()
    print("=== ⭐ 自校准：🚧 节 + 域=`_state_of ∉ {done,not_todo}` ⇒ 必须逐字复现 check_pending 自报数 ===")
    print("  我   = 等你 %d / 等条件 %d / 说不清 %d" % mine)
    print("  仓里 = 等你 %d / 等条件 %d / 说不清 %d" % want)
    # ⚠ 校准比【全 3 元组】，⛔ 不是只比「等你」—— 只比一个数 = 单向断言（准则 05）。
    if not ok:
        print("  ⛔⛔ **校准失败** ⇒ 我的实现与仓里不是同一把尺子，下面的数⛔ 不可用")
        return 2
    print("  ✅ 逐字复现 ⇒ 同一把尺子")
    print()
    print("=== 未收口 %d 条按「它等什么」（⛔ 候选集，非义务计数）===" % len(pop))
    for k in ("等你", "等条件", "说不清"):
        print("  %-6s %3d" % (k, len(g[k])))
    tot = sum(len(v) for v in g.values())
    print("  覆盖闭合 %d == %d ⇒ %s" % (tot, len(pop), "OK" if tot == len(pop) else "⛔红"))
    if tot != len(pop):
        return 2
    print()
    n_mine = sum(1 for x in g["等条件"] if any(w in x["cell"] + x["status"] for w in COND_MINE))
    n_obs = sum(1 for x in g["等条件"] if any(w in x["cell"] + x["status"] for w in COND_OBS))
    print("  等条件里：含我方可动型词（%s）= %d ；含观察型词（%s，⚠ 用户已点名排除）= %d"
          % ("/".join(COND_MINE), n_mine, "/".join(COND_OBS), n_obs))
    print()
    per = collections.Counter(x["sec"] for x in pop)
    k_act = per.get("🚧 活动挂起项", 0)
    print("=== 这 %d 条住在哪（⚠ 「一次点头裁一片」那个视图只覆盖🚧节）===" % len(pop))
    print("  🚧 活动挂起项 = %d 条（%.0f%%）｜**另 %d 条（%.0f%%）在其外 %d 个小节**"
          % (k_act, 100.0 * k_act / len(pop), len(pop) - k_act,
             100.0 * (len(pop) - k_act) / len(pop), len(per) - 1))
    for t, k in per.most_common(6):
        if t != "🚧 活动挂起项":
            print("      %3d  %s" % (k, t[:60]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
