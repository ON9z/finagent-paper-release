# -*- coding: utf-8 -*-
"""普查：今天我说「发现了 / 找到了 / 原来是」的东西，**有多少真的落盘了**。

## 为什么（用户 2026-09-23 的原始投诉）

> 「之前 MiMO 那个之前为什么不挂…**我们辛苦找到学到等一些东西，当垃圾丢了？**」

⇒ 病名 = **产出与消费脱节**（[[work-style-collect-without-consume]]「买菜不做饭」）。
⇒ 本脚本是**机械普查**，不靠回忆（[[work-style-coverage-by-count]]：覆盖靠数不靠回忆）。

判据（**不是**「我记得我挂过」，是**去文件里数命中**）：
  对每条含新颖性措辞的消息，取它的**关键词**，去
    ① `docs/backlog-master-20260917.md`  ② 记忆库 `~/.claude/projects/*/memory/*.md`
  里搜；命中 ⇒ 记「已落盘」，全不命中 ⇒ 记「**只活在对话里**」。
⚠ 关键词是**启发式**（会漏），所以输出是**候选**，需人读。
"""
from __future__ import annotations

import json
import pathlib as P
import re
import sys

sys.path.insert(0, str(P.Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TR = P.Path.home() / ".claude" / "projects" / "C--Users-<USER>"
MEM = TR / "memory"
BL = P.Path(__file__).resolve().parent.parent / "docs" / "backlog-master-20260917.md"
TODAY = "2026-09-23"

MARKERS = ("全貌出来了", "发现了", "查出来了", "原来是", "找到了", "推翻了",
           "真结论", "答案出来了", "读到了", "搞明白", "搞清楚了", "让我意外",
           "出人意料", "没想到", "这才发现", "挖出")


def _texts(path: P.Path) -> list[tuple[str, str]]:
    out = []
    with path.open(encoding="utf-8", errors="replace") as f:
        for ln in f:
            try:
                d = json.loads(ln)
            except Exception:
                continue
            if d.get("type") != "assistant":
                continue
            c = (d.get("message") or {}).get("content")
            if not isinstance(c, list):
                continue
            t = "".join(x.get("text", "") for x in c
                        if isinstance(x, dict) and x.get("type") == "text")
            if t.strip():
                out.append(((d.get("timestamp") or "")[:19], t))
    return out


def _keywords(text: str) -> list[str]:
    """抽关键词 = 反引号里的标识符 + 长英文串 + 中文 4-8 字专名候选。"""
    kws = set()
    kws |= set(re.findall(r"`([A-Za-z0-9_\-\./]{4,40})`", text))
    kws |= set(re.findall(r"\b([A-Za-z][A-Za-z0-9_\-]{4,30})\b", text))
    # 中文：取 `X.md` / 《…》 / 「…」 里的，以及形如 A\d+ / #\d+ 的编号
    kws |= set(re.findall(r"[A-Z]\d{1,3}\b", text))
    kws |= set(re.findall(r"#[A-Za-z0-9_\-]{3,30}", text))
    return sorted(k for k in kws if not k.startswith("_"))


def main() -> int:
    msgs = [x for x in _texts(TR / "bdd4595b-9561-420f-9cba-37ab9ac2257e.jsonl")
            if x[0].startswith(TODAY)]
    bl = BL.read_text(encoding="utf-8", errors="replace") if BL.exists() else ""
    mem = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                    for p in MEM.glob("*.md"))

    hits = [(ts, t) for ts, t in msgs if any(k in t for k in MARKERS)]
    print(f"今天助手文本 {len(msgs)} 条；含新颖性措辞 {len(hits)} 条")
    print("=" * 78)
    unlanded = 0
    undecidable = 0
    for ts, t in hits:
        kws = _keywords(t)
        # ⚠⚠ 2026-09-23 **修空满足**：关键词为 0 时「全不命中」是**恒真**的
        #   （零输入下任何「都没命中」都成立）⇒ 那不是「未落盘」，是**判不了**。
        #   ⚠ 我当天写了一整天「空满足」，转头自己造了一个 —— 实测 4 条候选里 3 条是这种。
        if len(kws) < 3:
            undecidable += 1
            print(f"\n⚠ 判不了（关键词仅 {len(kws)} 个 ⇒ 判据在此输入上恒真）  [{ts}]")
            print(f"   {t[:140]}".replace("\n", " "))
            continue
        in_bl = [k for k in kws if k in bl]
        in_mem = [k for k in kws if k in mem]
        if in_bl or in_mem:
            continue                      # 至少一处落盘 ⇒ 跳过（不刷屏）
        unlanded += 1
        print(f"\n⚠ 只活在对话里  [{ts}]  关键词 {len(kws)} 个，**全不命中**")
        print(f"   {t[:200]}".replace("\n", " "))
        if kws:
            print(f"   抽样关键词：{kws[:12]}")
    print("\n" + "=" * 78)
    print(f"⇒ 候选「发现了但全不落盘」= {unlanded} / {len(hits)}"
          f"（另有 **判不了** {undecidable} 条 —— 关键词不足，判据在那类输入上恒真）")
    print("⚠ 关键词是启发式 ⇒ 这是**候选**不是判决；且「命中」也可能是碰巧同词。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
