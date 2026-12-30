# -*- coding: utf-8 -*-
"""Z141 · 给论文 §10.45(e) 补一段**今日进展**：A27 与 16 已经在当天做掉了。

## 为什么必须改
§10.45(e) 那张表今天下午写着：
  · A27 = 「4 样本夹具**还没开工** —— 卡在「我」」
  · 16  = 「缺「复核命令」列与人读表」
⚠ 这两句**现在是假的**（同一篇稿子里留下「已做完的还写着待做」= 仓里反复吃过的那个错）。
⇒ 本节**不改那张表的历史字**（⛔ 不伪造当时的状态），而是**在其下追加一节带日期的进展**，
   并把「假在哪里」写清楚（准则 19：先读对象自己的声明，再改）。

## 数字来源（准则 32 —— 量到的 == 写下的）
本件**当场跑**两样东西，把它们的输出当成论文里的数：
  ① `scripts/_a27_exit_samples.py` 的结论行（`结果：N/M …`）
  ② `python -m pytest tests/test_defect_claim_gate.py -q` 的 `N passed`
⛔ 任何一个拿不到 / 与预期不符 ⇒ 一个字都不写。

## 闸
① 锚点 `—— 类 B 的 2 条（A20 / #80）要动钩子或自动通路 ⇒ 等点名。` 恰好 1 处。
② 幂等：`### (f) 本条三行的今日进展` 已在 ⇒ 退出 0。
③ 两个外部读数都必须拿到，且 A27 = 6/6、pytest 全绿（⛔ 不许把红写成绿）。
④ 先验后写：孤立 LF 会变 ⇒ 不写；写入走 tmp + os.replace。
"""
from __future__ import annotations

import datetime
import os
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PY = r"C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe"
ANCHOR = "类 B 的 2 条（A20 / #80）要动钩子或自动通路 ⇒ 等点名。"
TITLE = "### (f) 本条三行的**今日进展**"


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return (p.stdout or "") + (p.returncode != 0) * ("\n[rc=%d]\n" % p.returncode) + (p.stderr or "")


def main() -> int:
    a27 = run([PY, "-X", "utf8", "scripts/_a27_exit_samples.py"])
    m = re.search(r"结果：(\d+)/(\d+)", a27)
    if not m:
        print("⛔ 闸③ 拿不到 A27 结论行 ⇒ 不写"); print(a27[-800:]); return 2
    ok_n, all_n = m.group(1), m.group(2)
    if (ok_n, all_n) != ("6", "6"):
        print("⛔ 闸③ A27 = %s/%s ≠ 6/6 ⇒ 不写" % (ok_n, all_n)); return 2

    pt = run([PY, "-X", "utf8", "-m", "pytest", "tests/test_defect_claim_gate.py", "-q"])
    mp = re.search(r"(\d+) passed", pt)
    if not mp or "failed" in pt:
        print("⛔ 闸③ pytest 不是全绿 ⇒ 不写"); print(pt[-800:]); return 2
    n_passed = mp.group(1)

    t = PAPER.read_bytes().decode("utf-8")
    if t.count(ANCHOR) != 1:                                                   # ── 闸①
        print("⛔ 闸① 锚点命中 %d 次 ≠ 1" % t.count(ANCHOR)); return 2
    if TITLE in t:                                                             # ── 闸②
        print("✅ 闸② 本节已存在 ⇒ 幂等退出"); return 0

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    B = [
        "",
        TITLE,
        "",
        "> %s · 生成器 `logs/tmp/_mc4/_z141_sec1045e_update_20261103.py`（零 API · 零 GPU · 只读库）。"
        "⚠ **不改上表的历史字** —— 那张表记的是**当时**的状态；本节只记**今天之后**的事实。" % now,
        "",
        "| 编号 | 上表写的 | 今天实测 | 状态 |",
        "|---|---|---|---|",
        "| **A27** | 4 样本夹具**还没开工**，卡在「我」 | 夹具 `scripts/_a27_exit_samples.py` **当场跑出 %s/%s**；"
        "`tests/test_defect_claim_gate.py` **%s passed** | ⚠ **开工了，但本条仍不收口**（见下） |"
        % (ok_n, all_n, n_passed),
        "| **16** | 缺「复核命令」列与人读表 | 人读表已落 `docs/OBSERVATION-CADENCE-REGISTRY-20261103.md`，"
        "**表数 14 == 登记行数 14**；`python -X utf8 scripts/_obs_cadence_registry_20261103.py` 可复跑 | "
        "⚠ **落盘了，收口等 18:40 那一读数**（见下） |",
        "| **W62** | ②③④ 三个产物的 `generated_at` 字段还没落 | ⛔ **今天没动** | ⏳ 仍卡在「我」 |",
        "",
        "**(f-1) A27 为什么还不收口**：两个出口都是**定义性**的 ——",
        "`_freeze_path_component()` 认的是「前接 `/`·`\\` 且后接 `/`·`.`·`*`」的**路径组件**"
        "（一个路径组件**定义上**不可能是「某进程冻结了」这类断言）；"
        "`_uniq_quoted()` 要求**整条短语在 `「」`/`『』` 内** **且** ±20 字内有转述标记，两条**同时**成立。",
        "⇒ 它们减的是**噪声**，⛔ 不是「引用 vs 断言」的一般解："
        "「我引的那句」照样漏、`frozen_loader.py` 后面跟 `_` 时故意不豁免。",
        "",
        "**(f-2) 16 为什么还不收口**：16:1x 那一读数里 **6 张** DAILY 表记「是（超期）」，"
        "但其中 **4 张的写者排在 18:30**（`scheduler.py` 的 `zzshare_semantic`）⇒ 那是**还没到点**，"
        "⛔ 不是停摆；另 3 张（`short_term_sentiment` 系）由 `factor_researcher` 触发、无固定时刻。"
        "⇒ **已排 18:40 复跑**；⚠ 把「还没到点」记成「通过」与记成「停摆」**一样错**。",
        "",
        "**(f-3) 一条顺手算出来的**：登记表的『依据』列是哨兵 WHY 的原文照录，"
        "逐行比对「WHY 里写的 max」与「今天实测的 max」⇒ **1 条对不上**"
        "（`observation_policy_events`：WHY 写 `2026-09-30`，实测 `2026-11-03`）⇒ 那句注释已过期。"
        "⛔ 未改哨兵（机制文件）。",
        "",
    ]
    block = "\r\n".join(B).rstrip("\r\n") + "\r\n"

    new = t.replace(ANCHOR, ANCHOR + "\r\n" + block, 1)
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:                                                         # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    if TITLE not in new or new.count(ANCHOR) != 1:
        print("⛔ 闸④ 结构没落到位"); return 2

    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAPER)
    print("→ §10.45(f) 已插入：%d → %d B（%+d）· A27 %s/%s · pytest %s passed"
          % (len(b0), PAPER.stat().st_size, PAPER.stat().st_size - len(b0), ok_n, all_n, n_passed))
    import shutil
    shutil.copyfile(pathlib.Path(__file__), REPO / "docs" / "research" / "marathon-20261103"
                    / "repro" / pathlib.Path(__file__).name)
    print("→ repro/ 同步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
