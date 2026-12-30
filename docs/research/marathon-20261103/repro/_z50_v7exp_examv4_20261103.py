# -*- coding: utf-8 -*-
"""Z50 · v7exp 在 `mc4_exam_v4`（384 道，**完全未教**的一面）上的配对读数。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z50_v7exp_examv4_20261103.py [--dry]

## 为什么这一面重要
`exam_v5` 的 14 族是 K01–K10 的**同族**（教过）与 K11–K14（未教）。
`exam_v4` 的 8 个轴（S1..S8）与 v7exp 的训练语料**没有任何族级重叠** ⇒
它是「零迁移」这个主张的一块**更大的、完全独立的未教面**（384 道 vs U 桶的 108 道）。

## 读数（现算）
· v6 基线 **54/384** · v7exp **54/384** ⇒ **Δ = 0**。
· ⚠ 但 **b = 8、c = 8** ⇒ **Δ = 0 是「有来有回」的 0，⛔ 不是「一动没动」的 0**。
  这正是 [[work-style-flip-count-is-noise-diff-is-effect]]：只报净差会把两者压成同一个数。
· 唯一非零的轴是 `S7_tool` **+5（b=5, c=0）**；`S1_arith`（48 道纯算术）**两臂都是 0/48**。

## ⛔ 本件不主张什么
⛔ 不把这 16 次翻面读成「能力」或「退化」—— 它们是同一臂同一 prompt 下的解码/采样波动，
没有被设计成有功效的对照（见 `FINDING-V7EXP-H1-20261103.md` 的噪声地板讨论）。
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
TESTS = R / "evals/frozen/mc4_exam_v4/tasks.jsonl"
V6 = M / "evals_exam45_20261102/mc4_exam_v4.json"
V7 = M / "s116_v7exp_mc4_exam_v4.json"
CORPUS = M / "mc4_corpus_v7exp_mixed_20261102/tasks.jsonl"
OUT = R / "docs/research/marathon-20261103/FINDING-V7EXP-EXAMV4-20261103.md"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
PAPER_MARK = "### 10.17 v7exp × `exam_v4`"
DRY = "--dry" in sys.argv

RESULT: dict = {}
ok = lambda v: v is True or v == 1  # noqa: E731
ax = lambda r: str(r.get("sub_axis") or "?")  # noqa: E731


def arm(p):
    d = json.loads(p.read_text(encoding="utf-8"))
    m = d.get("meta") or {}
    if m.get("done") is not True or m.get("n_done") != m.get("n_total"):
        raise SystemExit("⛔ %s 没写完（done=%r %r/%r）⇒ 停"
                         % (p.name, m.get("done"), m.get("n_done"), m.get("n_total")))
    recs = d.get("recs") or d["detailed"]["R_nf4"]
    return {str(r["id"]): r for r in recs}


def main() -> int:
    T = [json.loads(x) for x in TESTS.read_text(encoding="utf-8").splitlines() if x.strip()]
    b6, b7 = arm(V6), arm(V7)
    if len(T) != 384 or len(b6) != 384 or len(b7) != 384:
        raise SystemExit("⛔ 题数不是 384 ⇒ 停")

    # ⭐ 前提：这一面与训练语料的族**零重叠**（否则「未教面」这句话不成立）
    C = [json.loads(x) for x in CORPUS.read_text(encoding="utf-8").splitlines() if x.strip()]
    taught_axes = {str(r.get("sub_axis") or "") for r in C if str(r.get("sub_axis") or "").startswith("K")}
    here = {ax(r) for r in T}
    if taught_axes & here:
        raise SystemExit("⛔ exam_v4 与语料的族有重叠 %s ⇒ 「完全未教」不成立 ⇒ 停" % sorted(taught_axes & here))
    if not here <= {a for a in here if a.startswith("S")}:
        raise SystemExit("⛔ exam_v4 的轴不全是 S* ⇒ 停")

    rows = []
    tb = tc = 0
    for s in sorted(here):
        ids = [r["id"] for r in T if ax(r) == s]
        a = sum(1 for i in ids if ok(b6[i].get("ok")))
        z = sum(1 for i in ids if ok(b7[i].get("ok")))
        b = sum(1 for i in ids if ok(b7[i].get("ok")) and not ok(b6[i].get("ok")))
        c = sum(1 for i in ids if ok(b6[i].get("ok")) and not ok(b7[i].get("ok")))
        if z - a != b - c:
            raise SystemExit("⛔ %s 的账不平：Δ=%d 而 b−c=%d ⇒ 停" % (s, z - a, b - c))
        rows.append((s, len(ids), a, z, z - a, b, c))
        tb += b
        tc += c
    to6 = sum(1 for i in b6 if ok(b6[i].get("ok")))
    to7 = sum(1 for i in b7 if ok(b7[i].get("ok")))
    if to7 - to6 != tb - tc:
        raise SystemExit("⛔ 总账不平 ⇒ 停")

    # ⭐ 本节的**核心**：净零不是「没动」
    if not (to7 == to6 and tb > 0 and tb == tc):
        raise SystemExit("⛔ 形状变了（%d→%d，b=%d c=%d）⇒ 「Δ=0 但是有来有回」这句会变假 ⇒ 停"
                         % (to6, to7, tb, tc))
    pos = [r for r in rows if r[4] > 0]
    if len(pos) != 1 or pos[0][0] != "S7_tool":
        raise SystemExit("⛔ 唯一正增益的轴不是 S7_tool（%s）⇒ 停" % [(r[0], r[4]) for r in pos])
    s1 = next(r for r in rows if r[0] == "S1_arith")
    if s1[2] != 0 or s1[3] != 0:
        raise SystemExit("⛔ S1_arith 两臂不是 0 ⇒ 「纯算术两臂皆 0」会变假 ⇒ 停")

    RESULT.update(dict(rows=rows, to6=to6, to7=to7, tb=tb, tc=tc, n=len(T), pos=pos[0], s1=s1))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    L = []
    A = L.append
    A("# v7exp × `exam_v4`：**净零，但那是有来有回的净零**")
    A("")
    A("> 由 `repro/_z50_v7exp_examv4_20261103.py` 现算并写盘（准则 32）。零 API。measured_at %s。" % now)
    A("> 这一面（8 轴 × 48 = %d 道）与 v7exp 训练语料**零族级重叠**，是一块完全独立的未教面。" % len(T))
    A("")
    A("## 1 · 总账")
    A("")
    A("| 臂 | 正确 | 占比 |")
    A("|---|---:|---:|")
    A("| v6 基线 | **%d/%d** | %.1f%% |" % (to6, len(T), 100.0 * to6 / len(T)))
    A("| v7exp | **%d/%d** | %.1f%% |" % (to7, len(T), 100.0 * to7 / len(T)))
    A("| **配对净差 Δ = b − c** | **%+d** | |" % (to7 - to6))
    A("| b（新对旧错） | **%d** | |" % tb)
    A("| c（旧对新错） | **%d** | |" % tc)
    A("")
    A("⭐ **Δ = 0，但 b = c = %d** ⇒ 这一面**有 %d 道题翻面**（%d 上 / %d 下）。" % (tb, tb + tc, tb, tc))
    A("⚠ 所以「v7exp 在 exam_v4 上没有任何变化」是**错的**；正确的说法是"
      "**「净变化为零、两个方向各发生 %d 次」**。只报净差会把「真零」与「有来有回」压成同一个数。" % tb)
    A("⚠ 同样地，⛔ 也**不能**说「v7exp 变差了某几道」—— 这 %d 次翻面在没有重复测量的情况下"
      "分辨不出是能力还是解码噪声。" % (tb + tc))
    A("")
    A("## 2 · 逐轴")
    A("")
    A("| 轴 | n | v6 | v7exp | Δ | b | c |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for s, n, a, z, d, b, c in rows:
        A("| `%s` | %d | %d | %d | **%+d** | %d | %d |" % (s, n, a, z, d, b, c))
    A("")
    A("· **唯一正增益**：`%s` **%+d**（b=%d, c=%d）—— 工具调用族，而它**没被教过**。"
      % (pos[0][0], pos[0][4], pos[0][5], pos[0][6]))
    A("· **`%s`（纯算术，%d 道）两臂都是 %d/%d** —— 与 `exam_v5` 上「高复杂度族 ≈ 0」同向。"
      % (s1[0], s1[1], s1[2], s1[1]))
    A("")
    A("## 3 · 限制")
    A("")
    A("① 单 seed、单臂；⛔ 不外推到 tc1095 / K-906。")
    A("② `exam_v4` 有**已知的题面缺陷**（5 道「母公司口径」自相矛盾，见"
      "`work-style-generator-fixed-is-not-artifact-fixed`）⇒ 本件 ⛔ 不做缺陷剔除，"
      "因为那 5 道**两臂同受影响**，是常量，不改变差值的解读。")
    A("③ ⭐ 本面的真实价值：它把「零迁移」从 `exam_v5` U 桶的 108 道，扩到**另一个完全未教面的 384 道** —— "
      "**方向一致（净零），但 b/c 的形状不同**（U 桶 b=0，本面 b=%d）。" % tb)
    A("")
    A("## 4 · 复算")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\')
    A("    docs/research/marathon-20261103/repro/_z50_v7exp_examv4_20261103.py")
    A("```")
    A("")
    A("入口闸：两份件 `meta.done` + 各 384 题 · exam_v4 的轴与训练语料的 K 族**零重叠** · "
      "逐轴 `Δ == b − c` 且总账也平 · 形状**恰为** %d→%d 且 b=c>0 · 唯一正增益轴恰为 `S7_tool` · "
      "`S1_arith` 两臂恰为 0。" % (to6, to7))
    md = "\n".join(L) + "\n"
    if not DRY:
        OUT.write_bytes(md.encode("utf-8"))

    P = []
    B = P.append
    B("")
    B("---")
    B("")
    B(PAPER_MARK + "：**净零，但那是有来有回的净零**")
    B("")
    B("> 由 `repro/_z50_v7exp_examv4_20261103.py` 追加（纯 LF · 幂等）。"
      "详细件 `FINDING-V7EXP-EXAMV4-20261103.md`。measured_at %s。" % now)
    B("")
    B("`mc4_exam_v4`（8 轴 × 48 = %d 道）与 v7exp 的训练语料**零族级重叠**，"
      "是「零迁移」这个主张的一块**完全独立、更大的未教面**。读数：" % len(T))
    B("")
    B("| 臂 | 正确 |")
    B("|---|---:|")
    B("| v6 基线 | **%d/%d = %.1f%%** |" % (to6, len(T), 100.0 * to6 / len(T)))
    B("| v7exp | **%d/%d = %.1f%%** |" % (to7, len(T), 100.0 * to7 / len(T)))
    B("| Δ = b − c | **%+d**（b = **%d**, c = **%d**） |" % (to7 - to6, tb, tc))
    B("")
    B("⭐ **Δ = 0 但 b = c = %d** ⇒ 这一面有 **%d 道题翻面**（%d 上 / %d 下）。"
      % (tb, tb + tc, tb, tc))
    B("⇒ 「v7exp 在 `exam_v4` 上没有任何变化」是**错的**；正确说法是**「净变化为零、两个方向各 %d 次」**。"
      % tb)
    B("⚠ 也⛔ 不能说「变差了某几道」—— 这 %d 次翻面在无重复测量时分不清能力与解码噪声。"
      % (tb + tc))
    B("")
    B("**逐轴**：唯一正增益是 `%s` **%+d**（b=%d, c=%d，且**未被教过**）；"
      "`%s`（纯算术 %d 道）**两臂都是 %d/%d** —— 与 `exam_v5` 上「高复杂度族 ≈ 0」同向。"
      % (pos[0][0], pos[0][4], pos[0][5], pos[0][6], s1[0], s1[1], s1[2], s1[1]))
    B("")
    B("⚠ 限制：单 seed 单臂；`exam_v4` 有 5 道已知「母公司口径」自相矛盾题，但**两臂同受影响**（常量），"
      "不改变差值解读。⭐ 本节把「零迁移」从 U 桶的 108 道扩到另一未教面的 384 道："
      "**方向一致（净零），b/c 形状不同**（U 桶 b=0，本面 b=%d）。" % tb)
    B("")
    B("> 本块由 `repro/_z50_v7exp_examv4_20261103.py` 追加（纯 LF · 幂等）· measured_at %s" % now)
    block = "\n".join(P) + "\n"

    if not DRY:
        b = PAPER.read_bytes()
        if b.count(b"\r\n"):
            raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
        t = b.decode("utf-8")
        if PAPER_MARK not in t:
            out = (t.rstrip("\n") + "\n" + block).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            PAPER.write_bytes(out)
            print("paper: %d B -> %d B" % (len(b), len(out)))
        else:
            i = t.find(PAPER_MARK)
            if t.count(PAPER_MARK) != 1:
                raise SystemExit("⛔ 标记出现 %d 次 ⇒ 停" % t.count(PAPER_MARK))
            j = t.rfind("\n---\n", 0, i)
            if j < 0:
                raise SystemExit("⛔ 找不到 §10.17 前的分隔线 ⇒ 停")
            k = t.find("\n---\n", i)
            tail = t[k:] if k >= 0 else ""
            out = (t[:j] + block + tail).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            if tail and not out.endswith(tail.encode("utf-8")):
                raise SystemExit("⛔ 替换后 §10.17 之后的正文被改动了 ⇒ 停")
            if out == b:
                print("paper: 幂等跳过（逐字节相同）")
            else:
                PAPER.write_bytes(out)
                print("paper: §10.17 段重写 %d B -> %d B" % (len(b), len(out)))

    print("v6 %d/%d → v7exp %d/%d  Δ=%+d  b=%d c=%d" % (to6, len(T), to7, len(T), to7 - to6, tb, tc))
    print("唯一正增益轴: %s %+d (b=%d c=%d) | S1_arith %d/%d 与 %d/%d"
          % (pos[0][0], pos[0][4], pos[0][5], pos[0][6], s1[2], s1[1], s1[3], s1[1]))
    if DRY:
        print(md)
    else:
        print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
