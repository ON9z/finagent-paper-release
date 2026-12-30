# -*- coding: utf-8 -*-
"""S815 —— **正在跑的 `_s763` T 臂**给每个族到底提供了多少「可学的串行步」？

⛔ 零 GPU、零 API、零新训练；只读盘上 `_s318_teacher_traces.jsonl`（200 条老师真链）。

## 为什么必须现在量
`_s763_pair_train_seq2048.sh:79` 的 T 臂 = `mc4_corpus_v9dose_teacher200_20261106`
（C 臂 = 同 1412 行、同超参、同种子，只把这 200 行的 `y_hard` 换成老师真链）。
它跑完 40 h 之后唯一的合法读法是「**过程监督在这块面上有没有用**」。

⚠ 但「过程监督」不是一族一个量：五个族的老师链**串行步数差一个数量级**。
⇒ 若某族的老师链里根本没有中间步，那这个族上 **T − C 只能来自格式/答案面**，
  ⛔ 不能被读成「串行深度学不会」。

## 判据（跑前写死）
- **恒真闸**：`equals` 计数的函数必须能输出 >0 与 ==0 两种值；若全 200 行都为 0 ⇒ 正则错，本件作废。
- **双向闸**：对 `avg_close`，每条链的 `equals` 必须 ≈ 行数−1（running sum），
  少于 行数//2 就说明链没有逐步累加 ⇒ 读数按「无 scratchpad」记，⛔ 不按「有」记。

## ⚠ 第一版的判据粒度错了（本文件第一版实测后当场改，准则 29）
第一版只数 `=`。实测 `up_streak` 中位 **0**，差点写成「该族没有 scratchpad」。
**看一条真链就破了**：`v8cmp_002232_up_streak` 写的是
`9/28 16.28 | 9/29 17.15 (up 1) | 9/30 16.48 down | …` ——
**逐日走查，一天一个判定**，只是用 `up/down` 而不是 `a+b=c` 表达。
⇒ ⭐ 事实的最小单位是「**这一天有没有被单独处理**」，不是「有没有等号」。
⇒ 本件改用**行覆盖率**：该题表里的收盘价，有多少个**逐字**出现在链里。
   这是族无关的，且直接对上「串行深度有没有被搬进输出通道」。

## 量什么（准则 32：量与写同一份）
⛔ 不重算金标、⛔ 不改 y_hard。`equals` 只作辅助交叉；主指标 = **行覆盖率**。
"""
from __future__ import annotations

import json
import pathlib
import statistics
import sys

REPO = pathlib.Path("C:/Users/<USER>/finagent")
TRACES = REPO / "logs/tmp/_mc4/_s318_teacher_traces.jsonl"
CORPUS_T = REPO / "logs/tmp/_mc4/mc4_corpus_v9dose_teacher200_20261106"
FAMILY_ORDER = ("avg_close", "med_close", "max_dd", "max_drop", "up_streak")


def fam(tid: str) -> str:
    """与 `_s813` / 评测面同一条切片规则（⛔ 不另写一个）。"""
    return "_".join(tid.rsplit("_", 2)[-2:])


def closes_from_prompt(prompt: str):
    """从题面的三列表格里取【收盘】列。⚠ 按表头名找列，⛔ 不按位置。"""
    lines = [l.strip() for l in prompt.splitlines() if l.strip().startswith("|")]
    if not lines:
        return []
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    try:
        ci = head.index("收盘")
    except ValueError:
        return []
    out = []
    for l in lines[2:]:                       # lines[1] 是分隔行
        cells = [c.strip() for c in l.strip("|").split("|")]
        if len(cells) > ci:
            out.append(cells[ci])
    return out


def main() -> int:
    rows = [json.loads(l) for l in TRACES.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("件：%s" % TRACES.name)
    print("行：%d" % len(rows))
    ok_n = sum(1 for r in rows if r.get("ok") is True or r.get("ok") == 1)
    print("老师 ok：%d / %d" % (ok_n, len(rows)))

    by = {}
    for r in rows:
        s = r.get("reasoning") or ""
        by.setdefault(fam(r["id"]), []).append({
            "id": r["id"],
            "eq": s.count("="),
            "semi": s.count(";"),
            "chars": len(s),
            "rtok": r.get("reasoning_tokens"),
        })

    print("\n" + "=" * 78)
    print("%-12s %4s %8s %8s %8s %8s %8s" %
          ("族", "n", "eq中位", "eq最小", "eq最大", "eq=0条", "字符中位"))
    print("-" * 78)
    total0 = 0
    for f in FAMILY_ORDER:
        a = by.get(f, [])
        if not a:
            print("%-12s %4d  ⚠ 本族一条老师链都没有" % (f, 0))
            continue
        eq = sorted(x["eq"] for x in a)
        z = sum(1 for x in eq if x == 0)
        total0 += z
        print("%-12s %4d %8d %8d %8d %8d %8d" %
              (f, len(a), statistics.median(eq), eq[0], eq[-1], z,
               statistics.median(x["chars"] for x in a)))
    print("-" * 78)
    print("未在 FAMILY_ORDER 里的族：%s" %
          ([k for k in by if k not in FAMILY_ORDER] or "无"))

    # ── 恒真闸：全 0 ⇒ 正则/字段错，作废
    if total0 == len(rows):
        print("\n⛔ 恒真闸未过：200 行 equals 全为 0 ⇒ 计数函数在本数据上恒假，本件作废")
        return 5

    # ── 双向闸：avg_close 的 equals 必须 ≈ 行数-1
    a_avg = by.get("avg_close", [])
    if a_avg:
        med = statistics.median(x["eq"] for x in a_avg)
        need = 20 // 2
        print("\n✓ 恒真闸通过：%d/%d 行 equals > 0" % (len(rows) - total0, len(rows)))
        if med < need:
            print("⚠ 双向闸：avg_close 的 equals 中位 %d < %d（行数//2）⇒ 本族按「无 scratchpad」记"
                  % (med, need))
        else:
            print("✓ 双向闸通过：avg_close equals 中位 %d ≥ %d（≈ 行长−1 的 running sum）"
                  % (med, need))

    # ── 主指标：行覆盖率（该表有多少个收盘价【逐字】出现在链里）
    prompts = {json.loads(l)["id"]: json.loads(l)["prompt"]
               for l in (CORPUS_T / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines()
               if l.strip()}
    print("\n" + "=" * 78)
    print("主指标 · 行覆盖率（收盘价逐字出现在 reasoning 里的比例）")
    print("%-12s %4s %10s %10s %10s %10s" % ("族", "n", "覆盖中位", "覆盖最小", "=100%条", "=0%条"))
    print("-" * 78)
    cov_by = {}
    for r in rows:
        p = prompts.get(r["id"])
        if not p:
            continue
        cl = closes_from_prompt(p)
        if not cl:
            continue
        s = r.get("reasoning") or ""
        hit = sum(1 for v in cl if v in s)
        cov_by.setdefault(fam(r["id"]), []).append((hit / len(cl), len(cl), hit))
    for f in FAMILY_ORDER:
        a = cov_by.get(f, [])
        if not a:
            print("%-12s %4d  ⚠ 未取到题面（本族不计）" % (f, 0))
            continue
        c = sorted(x[0] for x in a)
        print("%-12s %4d %9.1f%% %9.1f%% %10d %10d"
              % (f, len(a), 100 * statistics.median(c), 100 * c[0],
                 sum(1 for x in c if x >= 0.999), sum(1 for x in c if x == 0)))
    print("-" * 78)
    allc = [x[0] for v in cov_by.values() for x in v]
    if allc:
        print("全 200 行覆盖率中位 %.1f%% · 表长中位 %d 行"
              % (100 * statistics.median(allc),
                 statistics.median(x[1] for v in cov_by.values() for x in v)))

    # ── 对照：T 臂语料里那 200 行的 y_hard 到底带不带 reasoning
    print("\n" + "=" * 78)
    ys = [json.loads(l) for l in (CORPUS_T / "y_hard.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    with_r = [y for y in ys if isinstance(y.get("y_hard"), dict)
              and ("reasoning" in y["y_hard"] or "steps" in y["y_hard"])]
    print("T 臂 y_hard：%d 行总数 · %d 行带过程字段" % (len(ys), len(with_r)))
    byc = {}
    for y in with_r:
        byc.setdefault(fam(y["id"]), []).append(y)
    print("%-12s %4s %10s" % ("族", "n", "答案字符中位"))
    for f in FAMILY_ORDER:
        a = byc.get(f, [])
        if not a:
            print("%-12s %4d  ⛔ 本族在 T 臂里【零条带过程的行】" % (f, 0))
            continue
        print("%-12s %4d %10d" % (f, len(a),
                                  statistics.median(len(json.dumps(x["y_hard"], ensure_ascii=False))
                                                    for x in a)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
