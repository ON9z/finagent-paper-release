# -*- coding: utf-8 -*-
"""Z130 · 把「修正件 2」落成论文 §10.49(f)，同步复现件，并订正 §10.51 里那行已过期的哈希。

## 为什么必须做（三条都是我自己造的账）
① 修正件 2 是**前置条件**，预注册体系要求它**可被读者核** ⇒ 必须进论文正文，⛔ 不能只住在 `logs/`。
② `_z122` 被改过 ⇒ `repro/` 里的副本**已过期**（Z126 当时核过哈希，之后文件变了）。
   ⚠ 这正是「修了生成器 ≠ 冻结件修了」的反面：**归档件与源件必须逐字节相同**。
③ §10.51 的表里 `_z122` 那行写着旧字节数与旧哈希 ⇒ 读者按它核会**核不过**，而表本身不会报错。

## 闸
① 插入锚点 `\\r\\n## §10.50 ` 必须**恰好 1 处**；`### (f)` 不得已存在（幂等）。
② 复制的 5 件必须 `sha256(源) == sha256(目标)`。
③ §10.51 里 `_z122` 那一行必须**恰好 1 行**，且旧值（5845 / 7b6f506ccb6faa13）逐字命中后写回新值。
④ 追加/替换后：`after - before == 预期增量`；孤立 LF 数不得变化。
"""
from __future__ import annotations
import hashlib, pathlib, shutil, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"

FILES = [
    ("_z122_run183_20261103.py", "§10.49 的执行件（⚠ 修正件 2 后：limit 100/200 → 1000/1000）"),
    ("_z127_sec1052_results_20261103.py", "§10.52 结果成文（判决映射写死于结果之前）"),
    ("_z128_prereg_amend2_limits_20261103.md", "修正件 2 全文（截断把判决锁死）"),
    ("_z129_nc_z122_20261103.py", "§10.49(f) 的三条反控 + 一条正控"),
    ("_z130_sec1049f_amend2_20261103.py", "本件（自指：把修正件 2 写进论文）"),
]
OLD_ROW = ("| `_z122_run183_20261103.py` | §10.49 的执行件（18:01 后跑） | 5845 | `7b6f506ccb6faa13` |"
           ).encode("utf-8")
ANCHOR = "\r\n## §10.50 "


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    b0 = PAPER.read_bytes()
    if b0.count(ANCHOR.encode("utf-8")) != 1:
        print("⛔ 闸① 锚点 `## §10.50` 出现 %d 次 ≠ 1" % b0.count(ANCHOR.encode("utf-8")), flush=True); return 2
    # ⚠ 幂等锚点必须是**本节标题本身**，⛔ 不能是 `### (f) ` —— 本仓论文里 `### (f)` 有 7 处
    #   （388/2074/2196/2294/2370/2569…），用宽锚点会**恒真**（准则 06：这判据在什么输入下为假？答不出）。
    if "### (f) 修正件 2（**跑之前**写）".encode("utf-8") in b0:
        print("✅ 闸① 本节标题已存在 ⇒ 幂等退出"); return 0
    if b0.count(OLD_ROW) != 1:
        print("⛔ 闸③ §10.51 里 `_z122` 旧行命中 %d 次 ≠ 1" % b0.count(OLD_ROW), flush=True); return 2

    # ── 先复制（表里的哈希由**复制后的实际字节**算，⛔ 不是我先写好的数）
    rows = []
    for name, desc in FILES:
        s = SRC / name
        if not s.exists() or s.stat().st_size == 0:
            print("⛔ 闸② 源不存在或为空：%s" % name, flush=True); return 2
        d = DST / name
        if d.exists() and name != "_z130_sec1049f_amend2_20261103.py" and sha(d) != sha(s):
            pass                                        # 允许覆盖：本次就是来同步过期的
        shutil.copyfile(s, d)
        if sha(d) != sha(s):                                                   # ── 闸②
            print("⛔ 闸② 复制后哈希不符：%s" % name, flush=True); return 2
        rows.append((name, desc, s.stat().st_size, sha(s)[:16]))
    print("✅ 闸② %d 件逐字节同步进 repro/" % len(rows))

    A = ["\r\n### (f) 修正件 2（**跑之前**写）：两侧 limit 会把判决锁死在「≤6/13」",
         "\r\n",
         "\r\n> ⚠ 本小节写于 **2026-11-03 15:50，任何结果产生之前**。只改**前置条件**，⛔ 不动判决阈值。",
         "\r\n> 全文：`repro/_z128_prereg_amend2_limits_20261103.md`（sha256[:16] = `e1eff942138007c1`）。",
         "\r\n",
         "\r\n**缺陷（实测）**：执行件 v1 用 `limit=100`（换工具侧）/ `limit=200`（金标侧），",
         "\r\n而金标工具 `KnowledgeGraph.get_stocks_by_industry` 的 SQL 逐字是 `... ORDER BY code LIMIT ?` ⇒ **会截断**。",
         "\r\n用**金标工具自己的路径**（`limit=5000`）量这 13 个行业的真实规模：",
         "\r\n**>200 的有 3 个**（计算机 315 · 电力设备 364 · 基础化工 401），**>100 的有 7 个**。",
         "\r\n",
         "\r\n⚠ **这不是「少一点」，它把判决锁死了**：`|A∪B| ≥ 真实只数` 而 `|A| ≤ 100`",
         "\r\n⇒ 315 只的行业 `J ≤ 100/315 = 0.317`，**永远不可能 ≥ 0.8**；",
         "\r\n能过 0.8 的只有真实只数 ≤100 的 **6** 个行业 ⇒ 命中数**上限 = 6/13**，",
         "\r\n而预注册规则是「**≤6/13 ⇒ 模型错成立**」⇒ **判决与模型表现无关**。",
         "\r\n这是尺子的问题，⛔ 不是能力的问题（准则 05：单向断言对「放松」方向失明）。",
         "\r\n",
         "\r\n**修法**：两侧 limit → **1000**（> 最大真实规模 401）。依据已读源码逐个核过：",
         "\r\n`_query_miaoxiang` 用 `rows[:limit]`；`_query_local` → `local_screener.screen(query, limit=)`",
         "\r\n把 limit 直接拼进 `SQL ... LIMIT ?` —— **两层都没有内部封顶**。",
         "\r\n⛔ 判决阈值 / 13 个词 / 两种工具 / Jaccard ≥ 0.8，**一个字没改**。",
         "\r\n",
         "\r\n**反向自证**（`repro/_z129_nc_z122_20261103.py`，粘贴运行输出）：",
         "\r\n",
         "\r\n| 反控 | 造法 | 期望 | 实测 |",
         "\r\n|---|---|---|---|",
         "\r\n| NC1 | 代码 `ALT_LIMIT` 改回 100（文档仍写 1000） | 闸③b 红 | `⛔ 闸③ 代码 ALT_LIMIT=100 ≠ 修正件声明的 1000 ⇒ 截断缺陷没被修掉`（rc=2） |",
         "\r\n| NC2 | 登记哈希改成 `0000000000000000` | 闸③a 红 | `⛔ 闸③ 修正件 2 的 sha256 = e1eff942138007c1 ≠ 登记 0000000000000000`（rc=2） |",
         "\r\n| NC3 | 造一份**合法的**修正件把两个 limit 都写成 100，哈希也对上 | ③a/③b 绿、**④b 红** | `⛔ 闸④b 最大行业 基础化工=410 只 > limit 100 ⇒ 仍会截断，J 被压死`（rc=2） |",
         "\r\n| 正控 | 原件 | rc=0 | `✅ 闸③ 修正件 2 哈希一致 · limit = ALT 1000 / GOLD 1000` |",
         "\r\n",
         "\r\n⚠ **NC3 是最关键的那条**：它证明闸④b **不是恒绿** —— 它恰好在「截断又回来了」这个输入上红。",
         "\r\n",
         "\r\n**新增复现件**（已同步进 `repro/`，逐字节核过）：",
         "\r\n",
         "\r\n| 文件（均在 `repro/` 下） | 作用 | 字节 | sha256[:16] |",
         "\r\n|---|---|---:|---|"]
    for name, desc, size, h in rows:
        A.append("\r\n| `%s` | %s | %d | `%s` |" % (name, desc, size, h))
    A += ["\r\n",
          "\r\n⚠ **一条边界**：抬到 1000 判的是「**名称→股票集合**的保真度」，",
          "\r\n⛔ 不是「模型在真实题面里用的那个 limit 下能不能答对」。后者要另测，本节不回答。",
          ""]
    ins = "".join(A).encode("utf-8")

    i = b0.find(ANCHOR.encode("utf-8"))
    b1 = b0[:i] + ins + b0[i:]

    # ── 订正 §10.51 那行
    z122 = DST / "_z122_run183_20261103.py"
    new_row = ("| `_z122_run183_20261103.py` | §10.49 的执行件（⚠ 15:50 修正件 2 后重算："
               "limit 100/200 → 1000/1000；旧值 5845 B / 7b6f506ccb6faa13） | %d | `%s` |"
               % (z122.stat().st_size, sha(z122)[:16])).encode("utf-8")
    b2 = b1.replace(OLD_ROW, new_row)
    if b2.count(OLD_ROW) != 0 or b2.count(new_row) != 1:
        print("⛔ 闸③ 行替换失败", flush=True); return 2

    exp = (len(b2) - len(b0))
    PAPER.write_bytes(b2)
    a = PAPER.read_bytes()
    if len(a) - len(b0) != exp:                                                # ── 闸④
        print("⛔ 闸④ 增量 %d ≠ 预期 %d" % (len(a) - len(b0), exp), flush=True); return 2
    l0 = b0.count(b"\n") - b0.count(b"\r\n")
    l1 = a.count(b"\n") - a.count(b"\r\n")
    if l0 != l1:
        print("⛔ 闸④ 孤立 LF %d → %d" % (l0, l1), flush=True); return 2
    print("→ 论文 %d → %d B（+%d）· 孤立 LF 保持 %d · §10.51 的 _z122 行已订正为 %d B / %s"
          % (len(b0), len(a), len(a) - len(b0), l1, z122.stat().st_size, sha(z122)[:16]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# ⚠ 2026-11-03 15:52：本件写下的 §10.49(f) **第一版文本是错的** ——
#   它把「登记文本 (100,30) ⇒ 上限 2/13」与「v1 实跑 (100,200) ⇒ 上限 8/13」
#   混成了「上限 6/13」。⛔ 本件不要再跑；§10.49(f) 的正文由
#   `_z132_sec1049f_v2_20261103.py` 从 `_z128` 正文**逐字嵌入**。

# ⚠ 2026-11-03 15:52：本件写下的 §10.49(f) **第一版文本是错的** ——
#   它把「登记文本 (100,30) ⇒ 上限 2/13」与「v1 实跑 (100,200) ⇒ 上限 8/13」
#   混成了「上限 6/13」。⛔ 本件不要再跑；§10.49(f) 的正文由
#   `_z132_sec1049f_v2_20261103.py` 从 `_z128` 正文**逐字嵌入**。

# ⚠ 2026-11-03 15:53：本件写下的 §10.49(f) **第一版文本是错的** ——
#   它把「登记文本 (100,30) ⇒ 上限 2/13」与「v1 实跑 (100,200) ⇒ 上限 8/13」
#   混成了「上限 6/13」。⛔ 本件不要再跑；§10.49(f) 的正文由
#   `_z132_sec1049f_v2_20261103.py` 从 `_z128` 正文**逐字嵌入**。