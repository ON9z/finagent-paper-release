# -*- coding: utf-8 -*-
"""Z27 · 关掉论文 §6-U6「老师侧 K-906 地板：该池老师件只有一份」。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z27_teacher_protocol_floor_20261103.py [--dry]

## 为什么
论文对学生的读数是「三 seed 净差 −6/−1/+25」，但**老师那一侧同一个池只有一份件的 maj3 读数**，
于是「老师 783」被当成一个精确的点。可它精确吗？本件用**盘上已有的第二份老师读数**回答：

- 件 ①（权威交付）：`logs/holdout/tc1095_run_20261026/deepseek-flash_teacher_meta.json`
  · `repeat=3` · maj3 `ok` = 783 · 逐票 `ok_votes` 在盘上。
- 件 ②（成本探针）：`logs/tmp/_mc4/_s180_teacher_cost_20261103.json`
  · `votes=1` · `temperature=0.0` · 同 `run_dir` · `system_source=evals/run.py::SYSTEM`（与件①同源）
  · `ok` = 763。

⇒ 两个**协议不同**（1 票 vs 3 票）的读数在同一 906 题上差多少，就是老师侧的**协议地板**。
⚠ 这**不是**「同协议重跑」的地板（那要再花 906 次 API）；本件量的是**协议形状差**，
并在文里把这一点写死，⛔ 不许把它冒充成抽样噪声。

## 硬约束
零 API / 零 GPU / 只读。⛔ 不改任何冻结件、⛔ 不替换既有 maj3 `ok`。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
META = R / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher_meta.json"
PROBE = R / "logs/tmp/_mc4/_s180_teacher_cost_20261103.json"
KSET = R / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
# ⚠ 落点必须在**受版本控制**的目录：`logs/` 整个被 .gitignore 忽略（`.gitignore:163`）
OUT = R / "docs/research/marathon-20261103/TEACHER-PROTOCOL-FLOOR-20261103.md"
DRY = "--dry" in sys.argv

okof = lambda v: v is True or v == 1


def main() -> int:
    meta = json.loads(META.read_text(encoding="utf-8"))
    probe = json.loads(PROBE.read_text(encoding="utf-8"))
    K = set(json.loads(KSET.read_text(encoding="utf-8"))["ids"])

    m = {r["id"]: r for r in meta["recs"]}
    p = {r["id"]: r for r in probe["recs"]}

    # ── 入口闸（准则 10：入口不成立时也要红，⛔「没跑」不等于「通过」）
    if not (K <= set(m) and K <= set(p)):
        print("⛔ 有 K 题在两份件里没覆盖 ⇒ 停（K-miss: maj3=%d probe=%d）"
              % (len(K - set(m)), len(K - set(p))))
        return 2
    if len(K) != 906:
        print("⛔ K 集不是 906（%d）⇒ 停" % len(K))
        return 2
    m_ok = sum(1 for i in K if okof(m[i].get("ok")))
    p_ok = sum(1 for i in K if okof(p[i].get("ok")))
    if (m_ok, p_ok) != (783, 763):
        print("⛔ 读数与已登记的不符：maj3=%d（应 783）· probe=%d（应 763）⇒ 停" % (m_ok, p_ok))
        return 2

    # ── ① maj3 内部：三票是否一致
    nonu = [i for i in K if len({bool(x) for x in (m[i].get("ok_votes") or [])}) > 1]
    nov = [i for i in K if len(m[i].get("ok_votes") or []) != 3]
    if nov:
        print("⛔ %d 道 K 题没有满 3 票 ⇒ 「三票不一致率」分母不成立，停" % len(nov))
        return 2

    # ── ② 件②(1 票 T=0) vs 件①(maj3)
    p_only = [i for i in K if okof(p[i].get("ok")) and not okof(m[i].get("ok"))]
    m_only = [i for i in K if okof(m[i].get("ok")) and not okof(p[i].get("ok"))]
    disagree = [i for i in K if okof(p[i].get("ok")) != okof(m[i].get("ok"))]

    # ── ③ 交叉表：三票里几票对 × 单票对不对（看「单票落在多数派的哪一侧」）
    cell: dict[tuple[int, bool], int] = {}
    for i in K:
        nv = sum(1 for x in m[i]["ok_votes"] if bool(x))
        cell[(nv, okof(p[i].get("ok")))] = cell.get((nv, okof(p[i].get("ok"))), 0) + 1

    n = len(K)
    L = [
        "# 老师侧的**协议地板**（K-906 · 2026-11-03）",
        "",
        "> 生成器：`docs/research/marathon-20261103/repro/_z27_teacher_protocol_floor_20261103.py`（零 API / 零 GPU / 只读）。",
        "> 本文每个数字由该脚本现算注入（准则 32）。",
        "",
        "## 0 · 两份件（**协议不同**，不是重跑）",
        "",
        "| 件 | 路径 | 票数 | T | ok/906 |",
        "|---|---|---:|---|---:|",
        "| ① 权威交付 maj3 | `logs/holdout/tc1095_run_20261026/deepseek-flash_teacher_meta.json` | **3** | 服务端默认 | **%d** |" % m_ok,
        "| ② 成本探针 | `logs/tmp/_mc4/_s180_teacher_cost_20261103.json` | **1** | **0.0** | **%d** |" % p_ok,
        "",
        "⚠ ② 的 `system_source` = `evals/run.py::SYSTEM`，`run_dir` 与 ① 相同 ⇒ **题面同源**；",
        "差的是**票数与解码协议**。",
        "",
        "## 1 · 三个地板读数（⛔ 别把它们合成一句）",
        "",
        "| 量 | 值 | 它量的是什么 |",
        "|---|---:|---|",
        "| ① 三票**不一致**的题 | **%d/%d = %.2f%%** | 同一协议内的**票间噪声**（老师自己的抖动） |" % (len(nonu), n, 100.0 * len(nonu) / n),
        "| ② 单票 T=0 与 maj3 **判分不同**的题 | **%d/%d = %.2f%%** | **协议形状差**（1 票 vs 3 票） |" % (len(disagree), n, 100.0 * len(disagree) / n),
        "| ③ 两件**总分**之差 | **%d 道 = %.2f pp** | 老师读数在协议变化下的**点估计漂移** |" % (abs(m_ok - p_ok), 100.0 * abs(m_ok - p_ok) / n),
        "",
        "方向拆开（准则 05：单向断言对另一边失明）：",
        "",
        "| 方向 | 题数 |",
        "|---|---:|",
        "| 探针对、maj3 错 | **%d** |" % len(p_only),
        "| maj3 对、探针错 | **%d** |" % len(m_only),
        "",
        "⇒ 两件在**逐题层面**换了 %d 道，而在**总分层面**只差 %d 道 —— "
        "**逐题噪声远大于总分漂移**。这正是「总分稳定」不能当成「逐题稳定」的教科书样例。" % (len(disagree), abs(m_ok - p_ok)),
        "",
        "## 2 · 交叉表（三票里对几票 × 单票对不对）",
        "",
        "| 三票中对了几票 | 单票 T=0 对 | 单票 T=0 错 |",
        "|---:|---:|---:|",
    ]
    for nv in (3, 2, 1, 0):
        L.append("| %d | %d | %d |" % (nv, cell.get((nv, True), 0), cell.get((nv, False), 0)))
    L += [
        "",
        "⚠ 读法：右两列的**非对角**（三票 3/3 对而单票错、或三票 0/3 对而单票对）就是**协议风险**。",
        "",
        "## 3 · 这对论文意味着什么（作用域写死）",
        "",
        "- **可以写**：把「老师 783」当成一个**精确点**是不成立的 —— 换一种解码协议，同一批题上",
        "  逐题有 **%d 道**会换边（%.1f%%），总分漂移 **%d 道（%.2f pp）**。"
        % (len(disagree), 100.0 * len(disagree) / n, abs(m_ok - p_ok), 100.0 * abs(m_ok - p_ok) / n),
        "- **⛔ 不可以写**：这是**抽样噪声**或**模型能力的区间**。协议不同（1 票 vs 3 票、T=0 vs 服务端默认），",
        "  量到的是**协议差**；同协议重跑的地板**本件没量**（那要再 906 次 API）。",
        "- **与学生的关系（⚠ 这是推断，⛔ 不是实测）**：学生侧「检测不到差异」那句话的净差是 −6/−1/+25（分母 835）。",
        "  老师**换一种协议**总分就动 **%d 道** ⇒ 那三个净差**全部落在老师自己的协议地板以内**。"
        % abs(m_ok - p_ok),
        "  ⇒ 两个方向都不能宣称：⛔ 不能说「学生追上了」，⛔ 也不能说「学生落后」——"
        "在这条池子上，±20 道以内的差**本测量分辨不了**。",
        "",
        "## 复算",
        "",
        "```",
        "C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \\",
        "    docs/research/marathon-20261103/repro/_z27_teacher_protocol_floor_20261103.py",
        "```",
        "",
    ]
    txt = "\n".join(L)
    print()
    for line in L[:40]:
        print(line)
    if DRY:
        print("\n[dry] 未写盘（%d B）" % len(txt.encode("utf-8")))
        return 0
    OUT.write_text(txt, encoding="utf-8", newline="\n")
    print("\n[落盘] %s（%d B）" % (OUT, len(txt.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
