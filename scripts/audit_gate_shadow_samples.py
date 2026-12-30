# -*- coding: utf-8 -*-
"""抽样审计 `defect_claim_gate` 的**【已放行】样本** —— 账本 `A27` 的已裁决下一步（⚠ 本笔新建）。

## 为什么有它（⚠ 出处逐字）

`defect_claim_gate._record_decision` 的 docstring 逐字记着 DeepSeek 对 `A27` 的裁定第 ⑤ 条：
> 「**误拦有痛感、漏放无痛感** ⇒ 所以『打形状补丁』会**系统性只治误拦**；
>   必须**抽样审计『已放行』样本**，否则**闸会在静默中退化**」

⭐ 而 `_record_decision` **只做记录**（2026-09-28 落）⇒ ⭐ **读取器当时没写** ⇒ 本文件就是那一步 ✓

## 它报什么

`would_have_blocked = True` = **主闸命中了缺陷词，却被放行**（= **漏放样本**）。
⭐ 字段是**派生的**（`decision == "pass" and claimed_n > 0`），⛔ 不是靠枚举 `code`
   —— ⚠ 记录器自己的 docstring 记着第一版枚举 `code` 时**漏了第三条放行路径** `pass_quit_noref` ✓

## ⚠⚠ 三条硬纪律（⛔ 别越界）

1. ⛔ **本脚本只读** —— ⛔ 不改闸、⛔ 不写库、⛔ 不改日志。
2. ⭐ **必须断言【下界】**：若一行都没解析出来 ⇒ **报错退出**，⛔ **不许输出「没有漏放样本」**
   —— ⚠ 「读不到」与「没有」是两件事（本仓准则 07/09 的形状）。
3. ⚠ **结论的作用域要小**：这些样本来自**本机本会话集**，⚠ 样本量小
   ⇒ ⭐ **⛔ 不许拿它当「漏放率」的估计**（那是分母不明的量）；它只用于**看漏掉的是什么**。

用法:
    python -X utf8 scripts/audit_gate_shadow_samples.py            # 报全部漏放样本
    python -X utf8 scripts/audit_gate_shadow_samples.py --all      # 连放行分布一起报
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_LOG = ROOT / "logs" / "defect_claim_gate_decisions.jsonl"
MIN_ROWS = 1          # ⚠ 下界：解析出的行数不得少于这个（⛔ 防「读不到」被读成「没有」）


def load(path: pathlib.Path) -> tuple[list[dict], int]:
    """返回 (可解析的记录, 原始行数)。⛔ 读不到就抛，⛔ 不返回空表。"""
    if not path.exists():
        raise SystemExit(
            "⛔ 日志不存在：%s\n"
            "   ⇒ ⚠ **「读不到」⛔ 不等于「没有漏放样本」** —— 先确认闸有没有在跑"
            "（它只在 Stop 钩子上写，且 `FCG_REC_PATH` 可覆盖路径）" % path)
    raw = path.read_text(encoding="utf-8", errors="replace").splitlines()
    rows = []
    for ln in raw:
        ln = ln.strip()
        if not ln:
            continue
        try:
            rows.append(json.loads(ln))
        except Exception:
            pass
    if len(rows) < MIN_ROWS:
        raise SystemExit(
            "⛔ 日志有 %d 行、但**一行都没解析出来** ⇒ ⚠ 格式变了或文件坏了\n"
            "   ⇒ ⛔ 不许据此报「没有漏放样本」（那是把「读不到」写成「没有」）" % len(raw))
    return rows, len(raw)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    ap.add_argument("--all", action="store_true", help="连放行/拦截的分布一起报")
    a = ap.parse_args()

    rows, raw_n = load(pathlib.Path(a.log))
    print("日志 = %s" % a.log)
    print("原始行 = %d · 可解析 = %d   ← ⭐【下界断言通过】" % (raw_n, len(rows)))
    print()

    by_code = collections.Counter((r.get("decision"), r.get("code")) for r in rows)
    if a.all:
        print("── 判定分布 ──")
        for (dec, code), n in by_code.most_common():
            print("   %-6s %-18s %d" % (dec, code, n))
        print()

    passed = [r for r in rows if r.get("decision") == "pass"]
    leaked = [r for r in passed if r.get("would_have_blocked")]
    print("── ⭐ 漏放样本（`would_have_blocked=True`）──")
    print("   放行 %d 条中，**主闸命中过缺陷词却放行**的 = **%d** 条" % (len(passed), len(leaked)))
    print()
    if not leaked:
        print("   （本批 0 条 —— ⚠ 这是**本批实测为 0**，⛔ 不是「不存在」；"
              "它只说明这批日志里没有）")
        return 0

    # ⭐ 按【放行路径】分组 —— ⚠ 看的不是「拦了多少」，是「从哪条路漏出去的」
    by_path = collections.Counter(r.get("code") for r in leaked)
    print("   ⭐ 它们从哪些放行路径漏出去：")
    for code, n in by_path.most_common():
        print("      %-18s %d" % (code, n))
    print()

    # ⭐ 词频 —— 这是 `A27` 说的「用审计结果定义『断言字段』」的**输入**
    wf = collections.Counter(w for r in leaked for w in (r.get("words") or []))
    print("   ⭐ 命中的缺陷词频（= 定义『断言字段』的输入）：")
    for w, n in wf.most_common():
        print("      %-10s %d" % (w, n))
    print()

    print("── 逐条（⚠ 只截 `head`，全文本不在日志里）──")
    for r in leaked:
        print("   %s  [%s] 词=%s" % (r.get("ts"), r.get("code"), ",".join(r.get("words") or [])))
        print("      %s" % (r.get("head") or "")[:150])
    print()
    print("⚠ 作用域：这是**本机本会话集**的样本，⚠ 样本量小 ⇒ ⭐ **⛔ 不许当「漏放率」用**；"
          "它只回答「**漏掉的是什么**」 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
