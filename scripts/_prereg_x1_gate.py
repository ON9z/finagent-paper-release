# -*- coding: utf-8 -*-
"""X1 预注册闸：把「有没有靶子」从**散文 grep** 改成**按规则算**。

⚠ 为什么要改（台账 A169 · 2026-11-01 实测）：
  `logs/tmp/_mc4/_queue_gpu_stock_20261023.sh:50` 的原判据是
      if ! grep -q 'X1 ⭐ 有靶子' "$PROBE/stock_all.json"; then 不训; exit 0; fi
  而该字串在 `logs/tmp/_mc4/probe_stock/stock_all.json` 里出现 **0 次**
  （实测：`'X1 ⭐ 有靶子'` 0 · `'有靶子'` 1 · `'X1'` 2）⇒ `grep -q` 恒假 ⇒ `!` 恒真
  ⇒ **永远走「不训」并 `exit 0`** —— 动作看起来成功，训练永远不会发生。
  ⭐ 这正是「闸只挡我见过的那一脚」：它挡住了「没有靶子」这一半，而对「字符串变了」完全失明。

规则**不是我发明的**，是 probe 自己的 `prereg` 字段写的：
    X1  N_single<=0.70 有靶子；>=0.85 判死；0.70-0.85 不判
⇒ 本件从 **同一个 `prereg` 字段**里把两个阈值解析出来（原文改了，这里跟着变），
  再拿 `arms.N_single.acc` 去比。⛔ 阈值不许在代码里写死第二份（准则 32）。

stdout **只打一个 token**（供 shell `case` 分支）：TARGET / DEAD / UNDECIDED / PARSE_FAIL
理由与读数一律走 stderr（进日志，⛔ 不参与分支判断）。

退出码：0 = 判出来了（含 DEAD/UNDECIDED）；2 = 判不了（文件缺失 / 解析失败 ⇒ 调用方必须 rc≠0 停下）
"""
from __future__ import annotations

import json
import re
import sys


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("PARSE_FAIL")
        print("⛔ 用法：_prereg_x1_gate.py <probe.json>", file=sys.stderr)
        return 2
    try:
        d = json.loads(open(argv[1], encoding="utf-8").read())
    except Exception as e:  # noqa: BLE001
        print("PARSE_FAIL")
        print("⛔ 读不了 probe：%r" % (e,), file=sys.stderr)
        return 2

    pre = d.get("prereg") or ""
    m_lo = re.search(r"N_single\s*<=\s*([0-9.]+)", pre)
    m_hi = re.search(r">=\s*([0-9.]+)\s*判死", pre)
    if not (m_lo and m_hi):
        print("PARSE_FAIL")
        print("⛔ prereg 里找不到 X1 的两个阈值（要有 'N_single<=x' 与 '>=y 判死'）；原文：%r" % pre,
              file=sys.stderr)
        return 2
    lo, hi = float(m_lo.group(1)), float(m_hi.group(1))

    arm = (d.get("arms") or {}).get("N_single")
    if not isinstance(arm, dict) or "acc" not in arm:
        print("PARSE_FAIL")
        print("⛔ arms.N_single.acc 缺失", file=sys.stderr)
        return 2
    acc = float(arm["acc"])
    k, n = arm.get("k"), arm.get("n")

    # ⚠ 阈值按**分数**比（0.70/0.85），读数按 acc；把两个都打出来，⛔ 只打结论
    print("X1 读数：N_single acc=%.4f（%s/%s）· 有靶子线 %.2f · 判死线 %.2f"
          % (acc, k, n, lo, hi), file=sys.stderr)
    if acc <= lo:
        print("TARGET")
        print("⇒ 有靶子（acc <= %.2f）" % lo, file=sys.stderr)
    elif acc >= hi:
        print("DEAD")
        print("⇒ 判死（acc >= %.2f）：模型在这把尺子上已经封顶，⛔ 不是「可以再训」" % hi, file=sys.stderr)
    else:
        print("UNDECIDED")
        print("⇒ 不判（%.2f < acc < %.2f）：预注册没给这一带的处置 ⇒ ⛔ 不许当靶子用" % (lo, hi),
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
