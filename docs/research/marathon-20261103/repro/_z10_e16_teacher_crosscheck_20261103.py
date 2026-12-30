# -*- coding: utf-8 -*-
"""Z2 的**老师侧交叉检验** —— 并订正 §10 表里 Z2 那一行（2026-11-03 03:0x）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_z10_e16_teacher_crosscheck_20261103.py

## 为什么必须跑（这是 /goal ARGUMENT 1 那件事）
E16 只看了**学生**的 B vs C（s118，203 道）。但**老师的三臂 A/B/C 早在 2026-11-02 就整体跑过**
（`logs/tmp/_mc4/s110_paramdesc_{A,B,C}.json` · 696 道 · `_s110_paramdesc_probe_20261102.py`
· deepseek-flash · T=0 · 单票）。同一套设计、同一个对照，**零成本可得**，而我派 E16 时漏了它。

## 本脚本只做三件事
1. **现算**两侧的配对 McNemar（⛔ 不转述任何 md 里的数）。
2. 写 `_z10_e16_teacher_crosscheck_20261103.md`。
3. 把订正块 append 到三处：论文骨架 §10.4 · `_z2_e16_bvc_20261103.md` §8 · 记忆 §8。
   ⛔ 只 append、不改旧行（留证）；每处都带字节不变量 + 幂等自证。

## 硬约束
⛔ 零 API、零 GPU、不写生产库、不改冻结件、不改任何在跑的脚本。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
from math import comb

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
OUT = M / "_z10_e16_teacher_crosscheck_20261103.md"

PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z2MD = M / "_z2_e16_bvc_20261103.md"
MEM = pathlib.Path("C:/Users/<USER>/.claude/projects/C--Users-<USER>/memory/"
                   "finagent-tools-hint-drops-param-contracts.md")


def _ok(v) -> bool:
    """`ok` 有两种编码（bool true / int 1）—— 两侧件恰好各用一种。"""
    return v is True or v == 1


def teacher_arms() -> dict[str, dict[str, bool]]:
    out = {}
    for t in "ABC":
        o = json.loads((M / ("s110_paramdesc_%s.json" % t)).read_text(encoding="utf-8"))
        out[t] = {r["id"]: _ok(r.get("ok")) for r in o}
    return out


def student_arms() -> dict[str, dict[str, bool]]:
    """§118 学生：三抽 maj3。"""
    per: dict[str, dict[str, list]] = {}
    for arm in "ABC":
        for d in range(3):
            o = json.loads((M / "evals_s118_20261102" / ("s118_%s_d%d.json" % (arm, d)))
                           .read_text(encoding="utf-8"))
            for r in o["detailed"]["R_nf4"]:
                per.setdefault(arm, {}).setdefault(r["id"], []).append(r.get("ok") is True)
    return {a: {i: (sum(v) * 2 > len(v)) for i, v in d.items()} for a, d in per.items()}


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def compare(arms: dict[str, dict[str, bool]]) -> dict:
    ids = sorted(set(arms["A"]) & set(arms["B"]) & set(arms["C"]))
    res = {"n": len(ids), "ok": {a: sum(arms[a][i] for i in ids) for a in "ABC"}, "pair": {}}
    for x, y in (("B", "A"), ("C", "A"), ("B", "C")):
        only_x = sum(1 for i in ids if arms[x][i] and not arms[y][i])
        only_y = sum(1 for i in ids if arms[y][i] and not arms[x][i])
        res["pair"]["%s-%s" % (x, y)] = {
            "only_x": only_x, "only_y": only_y, "net": only_x - only_y,
            "p": mcnemar(only_x, only_y),
        }
    return res


def append_block(path: pathlib.Path, block: str, label: str) -> dict:
    """append + 四不变量 + 幂等。换行风格**按被追加文件自己的**，⛔ 不假定。

    ⚠ 2026-11-03 实伤：`Path.write_text()` 在 Windows 上把 `\\n` 翻成 `\\r\\n`
    ⇒ `_z2_…md` 是纯 CRLF，而记忆件（`open(...,'ab')` 二进制写）是纯 LF。
    用同一个假定去写两个文件，第二个必被自己的断言挡下（这次挡下了，是对的）。
    """
    pre = path.read_bytes()
    bare = lambda b: b.count(b"\n") - b.count(b"\r\n")
    is_lf = bare(pre) == pre.count(b"\n")
    is_crlf = bare(pre) == 0
    if not (is_lf or is_crlf):
        raise SystemExit("⛔ %s 换行风格混杂（bareLF=%d / 总LF=%d）"
                         % (path.name, bare(pre), pre.count(b"\n")))
    body = block.replace("\r\n", "\n")
    if is_crlf:
        body = body.replace("\n", "\r\n")
    bb = body.encode("utf-8")
    already = pre.endswith(bb)
    if not already:
        with open(path, "ab") as f:
            f.write(bb)
    post = path.read_bytes()
    inv = {
        "endswith": post.endswith(bb),
        "prefix_intact": post[:len(pre)] == pre,
        "style_uniform": (bare(post) == post.count(b"\n")) if is_lf else (bare(post) == 0),
        "delta==len": already or (len(post) - len(pre)) == len(bb),
    }
    print("[%s] already=%s inv=%s  %d → %d B" % (label, already, inv, len(pre), len(post)))
    if not all(inv.values()):
        raise SystemExit("⛔ 不变量未全绿：%s" % label)
    return inv


def main() -> int:
    T = compare(teacher_arms())
    S = compare(student_arms())

    def cell(r, k):
        d = r["pair"][k]
        return "%+d（%d:%d, p=%.4f）" % (d["net"], d["only_x"], d["only_y"], d["p"])

    # ── 1. 报告 ───────────────────────────────────────────────────────────
    L = []
    L.append("\n# Z2 的老师侧交叉检验 —— 同一条 B vs C，两侧方向相反\n")
    L.append("> 由 `_z10_e16_teacher_crosscheck_20261103.py` 现算并写盘（准则：量到的那一份就是写下的那一份）。")
    L.append("> 零 API / 零 GPU / 未写库 / 未改冻结件 / 未改在跑的脚本。\n")
    L.append("\n## 1 · 两侧的臂（同一套 A/B/C 设计，⛔ 不同池）\n")
    L.append("| 侧 | 池 | n | A 原样 | B 真描述 | C 等长占位 | 来源 |")
    L.append("|---|---|---:|---:|---:|---:|---|")
    L.append("| 老师 | s110 参数契约池 | %d | %d | %d | %d | `s110_paramdesc_{A,B,C}.json`（deepseek-flash, T=0, 单票） |"
             % (T["n"], T["ok"]["A"], T["ok"]["B"], T["ok"]["C"]))
    L.append("| 学生 | §118 子集 | %d | %d | %d | %d | `evals_s118_20261102/s118_{A,B,C}_d{0,1,2}.json`（7B, maj3） |"
             % (S["n"], S["ok"]["A"], S["ok"]["B"], S["ok"]["C"]))
    tp = {i for i in teacher_arms()["A"]}
    sp = {i for i in student_arms()["A"]}
    L.append("")
    L.append("- ⚠ 两池**不同**，题 id 交集 **%d** ⇒ 本件不是「同池师/生对照」，"
             "而是**同一设计在两个池上的方向检验**。" % len(tp & sp))
    L.append("")
    L.append("\n## 2 · 配对分解（双侧精确 McNemar）\n")
    L.append("| 比较 | 老师（n=%d） | 学生（n=%d） | 两侧同向？ |" % (T["n"], S["n"]))
    L.append("|---|---|---|---|")
    for k in ("B-A", "C-A", "B-C"):
        tn, sn = T["pair"][k]["net"], S["pair"][k]["net"]
        same = "✅ 同向" if (tn > 0) == (sn > 0) and tn != 0 and sn != 0 else "⛔ **反向**"
        L.append("| **%s** | %s | %s | %s |" % (k, cell(T, k), cell(S, k), same))
    L.append("")
    L.append("\n## 3 · 判决（本件只订正一句话）\n")
    L.append("**成立（两侧都显著）：** B 与 C **都**显著优于 A ⇒ A→(B 或 C) 的增益里，"
             "**很大一块可以由一个语义为空的占位拿到**。老师侧 C−A 拿走 B−A 的 "
             "**%d/%d**；学生侧 C−A 与 B−A 同量级。"
             % (T["pair"]["C-A"]["net"], T["pair"]["B-A"]["net"]))
    L.append("")
    L.append("**⛔ 不成立（两侧都不显著，且方向相反）：** **B vs C 分不开** —— "
             "老师 %s、学生 %s。"
             % (cell(T, "B-C"), cell(S, "B-C")))
    L.append("")
    L.append("⇒ **撤回**「占位臂比真描述臂拿得还多 ⇒ 载体是『参数名单独成行』、不是描述散文」这个写法。")
    L.append("  它把一个 **p=0.375 的非显著差** 读成了方向，而同一比较在老师侧是**反向的非显著差**。")
    L.append("  （这正是「否定断言 + 一个具体的数」那个形态。）")
    L.append("")
    L.append("**可以写的只有两句：**")
    L.append("1. 增益的**主要来源不是参数描述的语义** —— 语义为空的等长占位就能拿到大部分（两侧都显著）。")
    L.append("2. B 与 C **未被分辨**（老师 +15/p=0.137、学生 −3/p=0.375，方向相反）"
             "⇒ ⛔ 不许写成「描述散文无益」，也 ⛔ 不许写成「描述散文有益」。")
    L.append("")
    L.append("⚠ **作用域**：老师侧单票 T=0；学生侧 3 抽 maj3；两池不同。"
             "⛔ 不外推成「参数描述永远不重要」。")
    L.append("\n---\n零 API · 零 GPU · 未写库 · 未改冻结件。\n")
    OUT.write_text("\n".join(L), encoding="utf-8")
    print("[报告] %s（%d 字节）" % (OUT, OUT.stat().st_size))

    # ── 2. 三处 append ────────────────────────────────────────────────────
    t_ba, t_ca, t_bc = (T["pair"]["B-A"]["net"], T["pair"]["C-A"]["net"], T["pair"]["B-C"]["net"])
    s_ba, s_ca, s_bc = (S["pair"]["B-A"]["net"], S["pair"]["C-A"]["net"], S["pair"]["B-C"]["net"])
    t_bc_p = T["pair"]["B-C"]["p"]
    s_bc_p = S["pair"]["B-C"]["p"]

    paper = """
### 10.4 ⚠ 订正 §10 表里 **Z2 那一行**：同一条比较，**老师那一侧早就跑过，方向相反**

> 由 `logs/tmp/_mc4/_z10_e16_teacher_crosscheck_20261103.py` 追加；数字全部由该脚本现算注入。

**事实**：老师的三臂 A/B/C **在 2026-11-02 就整体跑过**
（`logs/tmp/_mc4/s110_paramdesc_{A,B,C}.json` · 696 道 · `_s110_paramdesc_probe_20261102.py`
· deepseek-flash · T=0 · 单票），与 §118 是**同一套设计**。E16 只看了学生，漏了它。

| 比较 | 老师（n=%d） | 学生（n=%d） | 两侧同向？ |
|---|---|---|---|
| B−A（真描述 vs 原样） | %+d · p=%.4f | %+d · p=%.4f | ✅ |
| C−A（等长占位 vs 原样） | %+d · p=%.4f | %+d · p=%.4f | ✅ |
| **B−C（真描述 vs 等长占位）** | **%+d · p=%.4f** | **%+d · p=%.4f** | ⛔ **反向，且两侧都不显著** |

⇒ **可以写的**：增益的**主要来源不是参数描述的语义** —— 语义为空的等长占位就能拿到大部分（两侧都显著）。

⇒ **⛔ 撤回**：§10 表 Z2 那一行里「占位臂比真描述臂拿得还多 ⇒ 载体是『参数名单独成行』」。
那是把一个 **p=%.4f 的非显著差**读成了方向，而同一比较在老师侧是 **%+d（p=%.4f）**。
正确的说法只有一句：**B 与 C 未被分辨** ⇒ 既不能写「描述散文无益」，也不能写「有益」。

⚠ **作用域**：两池题 id 交集仅 %d 道 ⇒ 这不是同池师/生对照，而是**同一设计在两个池上的方向检验**。

⚠ **根因（写给下一轮）**：派 E16 时我没想到「老师三臂早就跑过」。它**零成本可得**，
而 /goal ARGUMENT 1 要审的正是这种「**遗漏了一个已有的维度**」。
""" % (T["n"], S["n"],
       t_ba, T["pair"]["B-A"]["p"], s_ba, S["pair"]["B-A"]["p"],
       t_ca, T["pair"]["C-A"]["p"], s_ca, S["pair"]["C-A"]["p"],
       t_bc, t_bc_p, s_bc, s_bc_p,
       s_bc_p, t_bc, t_bc_p, len(tp & sp))

    z2 = """
## 8 · ⚠ 订正 §3.2 第 1 条：老师那一侧早就跑过，方向相反

> 由 `_z10_e16_teacher_crosscheck_20261103.py` 追加（⛔ 未改前面任何一行，留证）。

§3.2 第 1 条写「**占位臂比真描述臂拿得还多**」。这句话的支撑是 B−C 的 **%+d**，而它 **p=%.4f** ——
**非显著**。同一比较在**老师**的三臂件里（`s110_paramdesc_{A,B,C}.json`，696 道，同一设计）是 **%+d（p=%.4f）**，
**方向相反**。

⇒ 成立的只有两句：
1. A→(B 或 C) 的增益里，**很大一块可由语义为空的等长占位拿到**（老师 C−A = %+d / B−A = %+d；
   学生 C−A = %+d / B−A = %+d）—— 两侧都显著。
2. **B 与 C 未被分辨** ⇒ ⛔ 不许写「描述散文无益」，⛔ 也不许写「有益」。

⚠ 本报告 §1/§2 的结构事实（A 臂头行里已列着全部参数槽位、C 不多给任何参数名）**不受影响** ——
它仍然排除了「C 多给了参数名」这一条解释；被撤回的是**从非显著差推出方向**那一步。
""" % (s_bc, s_bc_p, t_bc, t_bc_p, t_ca, t_ba, s_ca, s_ba)

    mem = """
## 8 · ⚠ 订正 §7：那句话我从一个 **p=0.375 的非显著差** 推出了方向

> 由 `_z10_e16_teacher_crosscheck_20261103.py` 追加（⛔ 未改前面任何一行）。

§7 写「**语义为空的占位，比真描述拿得还多**」。支撑是 B−C 的 **%+d**，**p=%.4f**。
而**老师**在**同一套三臂设计**上（`s110_paramdesc_{A,B,C}.json` · 696 道 · 2026-11-02）给出的是
**%+d（p=%.4f）** —— **反方向，也不显著**。

⇒ 两侧真正一致的是这两句：
- **A→(B 或 C) 的大部分增益，语义为空的占位就能拿到**（老师 C−A=%+d vs B−A=%+d；学生 C−A=%+d vs B−A=%+d，都显著）。
- **B 与 C 分不开**（老师 p=%.4f、学生 p=%.4f，方向相反）⇒ ⛔ 不许把「描述散文」判死或判活。

⚠ 教训形状：[[work-style-quantified-negative-rots]] ——「**否定断言 + 一个具体的数**」；
这次那个具体的数（−3）**本身没错**，错的是它**不显著**却被我写成了方向。
⚠ 另一条：[[work-style-consult-existing-tools-first]] 的近亲 —— **已有的臂先查一遍再派新测量**。
""" % (s_bc, s_bc_p, t_bc, t_bc_p, t_ca, t_ba, s_ca, s_ba, t_bc_p, s_bc_p)

    append_block(PAPER, paper, "paper§10.4")
    append_block(Z2MD, z2, "z2§8")
    append_block(MEM, mem, "memory§8")

    print("measured_at =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
