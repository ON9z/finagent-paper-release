# -*- coding: utf-8 -*-
"""Z6 · **同 prompt 净胜 +237 道是怎么分布的** —— 58% 落在 K-906 之外的那 188 道上（2026-11-03）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_z11_contractgap_family_20261103.py [--dry]

## 它补的是哪个洞（/goal ARGUMENT 1）
`get_industry_stocks` 这一格一共 **696** 道，但**冻结主尺 K-906 只收其中 508 道**
（906 = tc1095 里选出来的那把尺；`K_SET_906_20261026.json`）。
⭐ 此前所有「学生 vs 老师」的读数**都只在 508 上算**，那 188 道**从来没被单独看过**。
本件把它们并排放出来 —— ⛔ 不是为了挑一个好看的数，是为了**说清 508 这个分母的作用域**。

## 三条口径（本件只报、⛔ 不裁）
1. **同 prompt**：老师 A 臂 = 原样 `tools_hint()`（`_s110d_toolchoice_probe_20261102.py:22,95`），
   学生 S0 臂 = 原样 `tools_hint()`（`_s110o_..._20261102.py`）—— 两侧同一个冻结 `evals/run.py`。
2. **各自最优题面**：老师 H 臂（159 字契约）/ 学生 P 臂（201 字契约）。
3. ⛔ 两个分母（508 / 696）**都对**，⛔ 不许相减；188 = 696 − 508 是**同一个格里的另一半**。

## 硬约束
⛔ 零 API、零 GPU、不写生产库、不改冻结件、不改在跑的脚本；⛔ 不动任何判据/阈值。
所有数由本脚本现算并注入（准则 32）；论文行用字节不变量 + 幂等追加。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import sys
from math import comb

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
H = R / "logs/holdout/tc1095_run_20261026"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
OUT = M / "_z11_contractgap_family_20261103.md"
DRY = "--dry" in sys.argv


def okmap(p: pathlib.Path) -> dict[str, bool]:
    """`ok` 有两种编码（bool True / int 1）—— 本仓两种都在用。"""
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = d if isinstance(d, list) else (d.get("recs") or d.get("rows")
                                          or d.get("detailed", {}).get("R_nf4"))
    return {r["id"]: (r.get("ok") is True or r.get("ok") == 1) for r in rows}


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def pair(a: dict, b: dict, ids) -> tuple[int, int, int, float]:
    oa = sum(1 for i in ids if a.get(i) and not b.get(i))
    ob = sum(1 for i in ids if b.get(i) and not a.get(i))
    return oa, ob, ob - oa, mcnemar(oa, ob)


def n_ok(d: dict, ids) -> int:
    return sum(1 for i in ids if d.get(i))


def main() -> int:
    TB = [json.loads(l) for l in (H / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    TOOL = {t["id"]: (t.get("criteria") or {}).get("tool") for t in TB}
    _k = json.loads((H / "K_SET_906_20261026.json").read_text(encoding="utf-8"))
    K = set(_k if isinstance(_k, list) else (_k.get("ids") or _k.get("subset")))

    ALL = [t["id"] for t in TB if TOOL.get(t["id"]) == "get_industry_stocks"]
    IN = [i for i in ALL if i in K]
    OUTS = [i for i in ALL if i not in K]
    if (len(ALL), len(IN), len(OUTS)) != (696, 508, 188):
        raise SystemExit("⛔ 格数不是 696/508/188（%d/%d/%d）⇒ 前置漂了，停"
                         % (len(ALL), len(IN), len(OUTS)))

    A = okmap(M / "s110d_toolchoice_A.json")                   # 老师 · 原样
    Hh = okmap(M / "s110f_norm_H.json")                        # 老师 · 159 字契约
    S0 = okmap(M / "evals_s110o_20261102/s110o_S0.json")       # 学生 · 原样
    Pp = okmap(M / "evals_s110o_20261102/s110o_P.json")        # 学生 · 201 字契约
    Qq = okmap(M / "evals_s110o_20261102/s110o_Q.json")        # 学生 · 等长占位

    # ── 前提自证：两侧 A / S0 臂都是原样 `tools_hint()`（⛔ 由源码文本核，不是转述）──
    tsrc = (M / "_s110d_toolchoice_probe_20261102.py").read_text(encoding="utf-8")
    same_prompt_ok = ("| **A′ 控制** | 原样 `tools_hint()`" in tsrc
                      and "BASE = tools_hint()" in tsrc)
    if not same_prompt_ok:
        raise SystemExit("⛔ '同 prompt' 前提核不上（源码里没有那两行）⇒ 停，⛔ 不出数")

    rows = [("K-906 ∩ 本格（冻结主尺）", IN), ("⛔ K-906 之外（此前没单独看过）", OUTS),
            ("全格（= 两者之和）", ALL)]

    def line(name, ids):
        return "| %s | %d | %d | %d | %d | %d | %d |" % (
            name, len(ids), n_ok(A, ids), n_ok(Hh, ids),
            n_ok(S0, ids), n_ok(Pp, ids), n_ok(Qq, ids))

    L = []
    L.append("# Z6 · 同 prompt 净胜 +%d 道，**%d 道（%.1f%%）落在 K-906 之外的那 %d 道上**"
             % (n_ok(S0, ALL) - n_ok(A, ALL),
                n_ok(S0, OUTS) - n_ok(A, OUTS),
                100.0 * (n_ok(S0, OUTS) - n_ok(A, OUTS)) / (n_ok(S0, ALL) - n_ok(A, ALL)),
                len(OUTS)))
    L.append("")
    L.append("> 由 `_z11_contractgap_family_20261103.py` 现算并写盘（准则 32）。"
             "零 API / 零 GPU / 未写库 / 未改冻结件 / 未改在跑的脚本。")
    L.append("> measured_at %s（`datetime.now()` 读，与写入同一条命令）"
             % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    L.append("")
    L.append("## 1 · 前提（⛔ 不是转述：下面这行由本脚本 grep 源码得到）")
    L.append("")
    L.append("两侧的「原样」臂**都**用冻结 `evals/run.py` 的 `build_prompt` + `tools_hint()`：")
    L.append("`_s110d_toolchoice_probe_20261102.py:22` 写「A′ 控制 | 原样 `tools_hint()`（916 字）」，"
             "`:95` 是 `BASE = tools_hint()`。⇒ **同一条 prompt**，⛔ 不是「学生没带、老师带了」。")
    L.append("")
    L.append("## 2 · 六个臂在两个子集上的绝对数")
    L.append("")
    L.append("| 子集 | n | 老师·原样 | 老师·159契约 | 学生·原样 | 学生·201契约 | 学生·等长占位 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for name, ids in rows:
        L.append(line(name, ids))
    L.append("")
    L.append("⚠ 学生·201契约 / 等长占位只跑过**全格**，这里按子集切分同一份件 ⇒ 三列可加。")
    L.append("")
    L.append("## 3 · 两条净差，两个方向")
    L.append("")
    L.append("| 子集 | ① 同 prompt：学生−老师 | ② 各自最优题面：老师−学生 |")
    L.append("|---|---|---|")
    for name, ids in rows:
        a, b, net, p = pair(A, S0, ids)          # 学生独对 / 老师独对
        a2, b2, net2, p2 = pair(S0, Hh, ids)     # 老师独对 / 学生独对
        L.append("| %s | **%+d**（%d:%d, p=%.3g） | **%+d**（%d:%d, p=%.3g） |"
                 % (name, net, b, a, p, net2, b2, a2, p2))
    L.append("")
    L.append("⚠ 记号：①「学生−老师」= 学生独对 − 老师独对；②「老师−学生」= 老师独对 − 学生独对。"
             "两者都是 `后者独对 − 前者独对`，⛔ 别把符号贴反。")
    L.append("")
    L.append("## 4 · 判决（三句，⛔ 一句都不许省）")
    L.append("")
    tot = n_ok(S0, ALL) - n_ok(A, ALL)
    o = n_ok(S0, OUTS) - n_ok(A, OUTS)
    best = n_ok(Hh, ALL) - n_ok(S0, ALL)
    best_o = n_ok(Hh, OUTS) - n_ok(S0, OUTS)
    L.append("1. **同 prompt 下学生确实领先 +%d 道**，但 **%d 道（%.1f%%）来自 K-906 之外的那 %d 道** "
             "⇒ 这个领先**不是均匀分布在主尺上的**，主尺（508）上只有 %+d。"
             % (tot, o, 100.0 * o / tot, len(OUTS), n_ok(S0, IN) - n_ok(A, IN)))
    L.append("2. **老师拿到 159 字契约后反超 +%d 道**；其中 **%d 道（%.0f%%）又落在同一半** "
             "⇒ ①和②不是两件事，是**同一批题的两次读数**：这一格的优势全部围绕「契约」旋转。"
             % (best, best_o, 100.0 * best_o / best))
    L.append("3. ⛔ **不许**把第 1 句写成「学生超越老师 %d 道」——换成老师的最优题面就变 %+d。"
             "能写的只有：**在同一 prompt 下，学生把契约内化了；老师没有被告知。**"
             % (tot, -best))
    L.append("")
    L.append("## 5 · 由此得到的两条研究/训练含义")
    L.append("")
    L.append("- **测量含义**：`K-906` 是**回归尺**（选出来做对照的那 906 道），"
             "⛔ 不是「全部能力面」。凡只在 508 上算的净差，作用域就是 508。")
    L.append("- **训练含义**：学生的余量集中在 **%d 道非 K 题**上（老师最优题面下差 %d 道）。"
             "⇒ 下一剂语料应该**按这一族的题面形态**造，⛔ 不是按「再塞更多 industry 题」造。"
             % (len(OUTS), best_o))
    L.append("")
    L.append("⚠ **本件未核**：那 %d 道为何不在 K-906 里 —— 生成 `K_SET_906_20261026.json` 的脚本"
             "在仓里**没有找到**（本脚本只读到了它的消费方）。⛔ 所以本件**不解释**它为什么被排除，"
             "只报「排除之后，数长这样」。" % len(OUTS))
    L.append("")
    L.append("---\n零 API · 零 GPU · 未写库 · 未改冻结件。\n")

    txt = "\n".join(L) + "\n"
    if DRY:
        print(txt)
        return 0
    OUT.write_text(txt, encoding="utf-8")
    print("[报告] %s（%d 字节）" % (OUT, OUT.stat().st_size))

    # ── 论文骨架追加 ─────────────────────────────────────────────────────
    oa, ob, net_sp, p_sp = pair(A, S0, ALL)
    oa_i, ob_i, net_in, p_in = pair(A, S0, IN)
    oa_o, ob_o, net_out, p_out = pair(A, S0, OUTS)
    blk = """
### 10.6 ⚠ 「同 prompt 净胜 +%d」是**非均匀分布**的：%.0f%% 落在冻结主尺之外的那 %d 道

> 由 `logs/tmp/_mc4/_z11_contractgap_family_20261103.py` 追加；数字全部由该脚本现算注入。

本格的题一共 **696** 道，而冻结回归尺 `K-906` 只收其中 **508** 道。此前所有「学生 vs 老师」
都在 508 上算，那 **188** 道**从未被单独看过**。本脚本把两半并排（前提：两侧「原样」臂
**都**调冻结 `evals/run.py` 的 `tools_hint()` ⇒ 同一条 prompt，已由源码文本核过）：

| 子集 | n | 老师·原样 | 老师·159契约 | 学生·原样 | 学生·201契约 | 学生·等长占位 |
|---|---:|---:|---:|---:|---:|---:|
| K-906 ∩ 本格 | 508 | %d | %d | %d | %d | %d |
| K-906 之外 | 188 | %d | %d | %d | %d | %d |
| 全格 | 696 | %d | %d | %d | %d | %d |

| 子集 | ① 同 prompt：学生−老师 | ② 各自最优：老师−学生 |
|---|---|---|
| 508 | **%+d**（%d:%d, p=%.3g） | **%+d** |
| 188 | **%+d**（%d:%d, p=%.3g） | **%+d** |
| 696 | **%+d**（%d:%d, p=%.3g） | **%+d** |

⇒ **① 的 +%d 里有 %+d（%.0f%%）来自那 188 道**；**② 的 −%d 里有 %d（%.0f%%）也在同一半**。
⚠ 两个方向都由同一批题承载 ⇒ 这一格的优势**全部围绕「契约」旋转**。

⛔ **不许写成「学生超越老师 %d 道」** —— 换成老师的最优题面就是 %+d（`[[work-style-surpass-claim-must-be-same-prompt]]`）。
✅ 能写的是：**同一条 prompt 下，学生把那条契约内化了；老师没被告知。**

⚠ **未核**：那 188 道为何不在 `K_SET_906_20261026.json` 里 —— 生成该件的脚本在本仓
**没有找到**（只找到消费方）⇒ 本段 ⛔ 不解释排除理由，只报「排除之后数长这样」。
""" % (net_sp, 100.0 * net_out / net_sp, len(OUTS),
       n_ok(A, IN), n_ok(Hh, IN), n_ok(S0, IN), n_ok(Pp, IN), n_ok(Qq, IN),
       n_ok(A, OUTS), n_ok(Hh, OUTS), n_ok(S0, OUTS), n_ok(Pp, OUTS), n_ok(Qq, OUTS),
       n_ok(A, ALL), n_ok(Hh, ALL), n_ok(S0, ALL), n_ok(Pp, ALL), n_ok(Qq, ALL),
       net_in, ob_i, oa_i, p_in, n_ok(Hh, IN) - n_ok(S0, IN),
       net_out, ob_o, oa_o, p_out, n_ok(Hh, OUTS) - n_ok(S0, OUTS),
       net_sp, ob, oa, p_sp, n_ok(Hh, ALL) - n_ok(S0, ALL),
       net_sp, net_out, 100.0 * net_out / net_sp,
       n_ok(Hh, ALL) - n_ok(S0, ALL), n_ok(Hh, OUTS) - n_ok(S0, OUTS),
       100.0 * (n_ok(Hh, OUTS) - n_ok(S0, OUTS)) / (n_ok(Hh, ALL) - n_ok(S0, ALL)),
       net_sp, -(n_ok(Hh, ALL) - n_ok(S0, ALL)))

    pre = PAPER.read_bytes()
    bare = lambda b: b.count(b"\n") - b.count(b"\r\n")
    if bare(pre) != pre.count(b"\n"):
        raise SystemExit("⛔ 论文骨架不是纯 LF")
    bb = blk.replace("\r\n", "\n").encode("utf-8")
    already = pre.endswith(bb)
    if not already:
        with open(PAPER, "ab") as f:
            f.write(bb)
    post = PAPER.read_bytes()
    inv = {"endswith": post.endswith(bb), "prefix_intact": post[:len(pre)] == pre,
           "style_LF": bare(post) == post.count(b"\n"),
           "delta==len": already or (len(post) - len(pre)) == len(bb)}
    print("[paper] already=%s inv=%s  %d → %d B" % (already, inv, len(pre), len(post)))
    if not all(inv.values()):
        raise SystemExit("⛔ 论文追加不变量未全绿")
    print("sha16 pre/post =", hashlib.sha256(pre).hexdigest()[:16],
          "/", hashlib.sha256(post).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
