# -*- coding: utf-8 -*-
"""Z8 · **订正 Z7（§10.7）**：我给「可接受集」少算了一层（2026-11-03）。

## 错在哪
Z7 判「学生答的是不是有效行业名」时，只看了 `criteria.args / args_any`。
⚠ 而本仓记忆 `work-style-accepted-set-is-a-triple-intersection` 逐字写着：
    **真契约 = args ∩ 工具词表 ∩ `exec_check.allowed`；少一层就得到「0 死金标」这种干净假结论。**
我就少算了第三层。补上之后：

| 口径 | 死金标 | 学生 | 老师 H |
|---|---:|---:|---:|
| Z7 用的两层 | 603 | — | — |
| **三层（真契约）** | **11** | 649/685 = 94.7% | 676/685 = 98.7% |

⭐ 11 这个数**独立命中了账本 `A148`**（「tc1095 有 11 道 A 类死金标」）—— 这是本订正最硬的一条旁证。

## 被推翻的那两句
1. ⛔「学生的错 97.9% 是同一个机制（过度归一）」→ 实为两瓣：**11 道死金标**（谁按契约答都过不了）
   + **36 道映射错**（答了一个一级名，但不是可接受集里那个）。
2. ⛔「若学生照抄原名 ⇒ 695 → 反超只需 28 道」→ **无效**。
   那 36 道里照抄原名（如 `农药`）**能过判分器**（`args_any` 里有它），
   但**真工具查不到**（`industry_sw_l1='农药'` 0 行）⇒ 抄原名是**骗判分器**，不是答对。

## 本件做什么
只做**订正**：把正确的分解算出来，append 到论文 §10.8 与 `_z13_…md` §5。
⛔ 不改任何判据/阈值/冻结件；⛔ 不改前面已写的行（留证）。
"""
from __future__ import annotations

import collections
import datetime
import json
import pathlib
import re
import sqlite3

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
H = R / "logs/holdout/tc1095_run_20261026"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z7MD = M / "_z13_contract_conflict_20261103.md"
DB = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

GOT = re.compile(r"实得 '([^']+)'|实得 \{'industry': '([^']+)'\}")


def l1() -> set[str]:
    con = sqlite3.connect(DB, uri=True)
    try:
        return {r[0] for r in con.execute(
            "SELECT DISTINCT industry_sw_l1 FROM stocks "
            "WHERE industry_sw_l1 IS NOT NULL AND industry_sw_l1<>'待分类'")}
    finally:
        con.close()


def rows(p: pathlib.Path) -> dict[str, dict]:
    d = json.loads(p.read_text(encoding="utf-8"))
    rs = d if isinstance(d, list) else (d.get("recs") or d.get("rows"))
    return {r["id"]: r for r in rs}


def raw_golds(c: dict) -> list[str]:
    if c.get("args") and "industry" in c["args"]:
        return [c["args"]["industry"]]
    return [a["industry"] for a in (c.get("args_any") or []) if "industry" in a]


def accepted(c: dict, L1: set[str]) -> set[str]:
    """真契约：args ∪ args_any → ∩ 工具词表 → ∩ exec_check.allowed。"""
    s = {x for x in raw_golds(c) if x in L1}
    ec = c.get("exec_check") or {}
    if ec.get("allowed"):
        s &= set(ec["allowed"])
    return s


def append(path: pathlib.Path, block: str, label: str) -> None:
    pre = path.read_bytes()
    bare = lambda b: b.count(b"\n") - b.count(b"\r\n")
    is_lf = bare(pre) == pre.count(b"\n")
    is_crlf = bare(pre) == 0
    if not (is_lf or is_crlf):
        raise SystemExit("⛔ %s 换行混杂" % path.name)
    body = block.replace("\r\n", "\n")
    if is_crlf:
        body = body.replace("\n", "\r\n")
    bb = body.encode("utf-8")
    already = pre.endswith(bb)
    if not already:
        with open(path, "ab") as f:
            f.write(bb)
    post = path.read_bytes()
    inv = {"endswith": post.endswith(bb), "prefix_intact": post[:len(pre)] == pre,
           "style_uniform": (bare(post) == post.count(b"\n")) if is_lf else (bare(post) == 0),
           "delta==len": already or (len(post) - len(pre)) == len(bb)}
    print("[%s] already=%s inv=%s %d → %d B" % (label, already, inv, len(pre), len(post)))
    if not all(inv.values()):
        raise SystemExit("⛔ 不变量未全绿：%s" % label)


def main() -> int:
    L1 = l1()
    TB = [json.loads(l) for l in (H / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    cell = [t for t in TB if (t.get("criteria") or {}).get("tool") == "get_industry_stocks"]
    ACC = {t["id"]: accepted(t.get("criteria") or {}, L1) for t in cell}
    DEAD = [i for i in ACC if not ACC[i]]
    LIVE = [i for i in ACC if ACC[i]]

    S0 = rows(M / "evals_s110o_20261102/s110o_S0.json")
    Hh = rows(M / "s110f_norm_H.json")
    A = rows(M / "s110d_toolchoice_A.json")
    ok = lambda r: r.get("ok") is True or r.get("ok") == 1  # noqa: E731

    def got(r):
        g = [a or b for a, b in GOT.findall(str(r.get("why")))]
        return g[0] if g else None

    s_live = sum(1 for i in LIVE if ok(S0[i]))
    h_live = sum(1 for i in LIVE if ok(Hh[i]))
    a_dead = sum(1 for i in DEAD if ok(A[i]))
    s_live_err = [i for i in LIVE if not ok(S0[i])]
    h_live_err = [i for i in LIVE if not ok(Hh[i])]
    s_norm_wrong = sum(1 for i in s_live_err if got(S0[i]) in L1)
    fam = collections.Counter("/".join(sorted(ACC[i])) for i in s_live_err)
    hfam = collections.Counter("/".join(sorted(ACC[i])) for i in h_live_err)
    gap = h_live - s_live            # 老师领先的道数（正数 = 老师在前）
    need = gap + 1                   # 要反超，学生至少要多对的净道数
    top = fam.most_common()
    # 覆盖 need 至少要几个族（按族大小从大到小累加）
    cum2 = 0
    k_need = 0
    for _, v in top:
        cum2 += v
        k_need += 1
        if cum2 >= need:
            break

    corr = """
### 10.8 ⚠ **订正 §10.7**：我给「可接受集」**少算了一层**，因此那两句是错的

> 由 `logs/tmp/_mc4/_z14_z7_correction_20261103.py` 追加；数字全部由该脚本现算注入（⛔ 未改 §10.7 的任何一个字，留证）。

§10.7 判「学生答的是不是有效行业名」时只看了 `criteria.args / args_any`。
⚠ 而本仓自己的记忆 `work-style-accepted-set-is-a-triple-intersection` 逐字写着：
**真契约 = `args` ∩ 工具词表 ∩ `exec_check.allowed`；少一层就得到「0 死金标」这种干净假结论。**
我正好少了第三层。

| 口径 | 死金标 | 活金标 | 学生 | 老师 H | 差 |
|---|---:|---:|---:|---:|---:|
| §10.7 用的两层 | 603 | 93 | — | — | — |
| **三层（真契约）** | **%d** | **%d** | **%d/%d = %.1f%%** | **%d/%d = %.1f%%** | **%+d** |

⭐ **%d 这个数独立命中了账本 `A148`**（「tc1095 有 11 道 A 类死金标」）——
本订正**不是靠记忆对上的**：它是本脚本用三层口径现算出来的，两边独立得到同一个数。

**被推翻的两句（§10.7）**：
1. ⛔「学生的错 97.9%% 是同一个机制（过度归一）」→ 实为**两瓣**：
   **%d 道死金标**（谁按契约答都过不了；老师 A 靠照抄原话蒙过 %d 道）+ **%d 道映射错**。
2. ⛔「若学生照抄原名 ⇒ 695，所以反超只需 28 道」→ **无效**：
   那 %d 道里照抄原名（如 `农药`）**能过判分器**（`args_any` 里有它），
   但**真工具查不到**（`industry_sw_l1='农药'` 返回 0 行）⇒ 抄原名是**骗判分器**，不是答对。

**正确的分解（学生的 %d 个活金标错，按可接受集成族）**：
%s

老师 H 的 %d 个活金标错：%s —— **没有主力族**。

⇒ ⭐ **真正的判据是这句**：**判分器对 `args_any` 的宽松，让「照抄原名」与「正确归一」在分数上不可区分**；
而真工具只收申万一级名。学生那 **%d** 道真映射错，是把「细分名」映到了**另一个**一级名上
—— 判分器、真工具，**两头都不对**。
⚠ 老师领先 **%d** 道 ⇒ 学生要反超，需要改对至少 **%d** 道 —— 从大到小排，**至少要动 %d 个族**。
""" % (len(DEAD), len(LIVE), s_live, len(LIVE), 100.0 * s_live / len(LIVE),
       h_live, len(LIVE), 100.0 * h_live / len(LIVE), s_live - h_live,
       len(DEAD), len(DEAD), a_dead, s_norm_wrong,
       s_norm_wrong,                       # 「那 %d 道里照抄原名」= 学生真映射错的道数
       len(s_live_err),
       "\n".join("%d. `%s` ×%d" % (n + 1, k, v) for n, (k, v) in enumerate(top[:6])),
       len(h_live_err), "、".join("`%s`×%d" % (k, v) for k, v in hfam.most_common(5)),
       s_norm_wrong, gap, need, k_need)

    z7 = """
## 5 · ⚠ 订正 §1–§4：可接受集**少算了一层 `exec_check.allowed`**

> 由 `_z14_z7_correction_20261103.py` 追加（⛔ 未改前面任何一行）。

本件前面把「金标不是申万一级名」判成 **603 道**，那只用了 `args`/`args_any` 两层。
补上 `exec_check.allowed` 之后，**真契约下死金标只有 %d 道**（与账本 `A148` 的 11 道独立吻合），
活金标 **%d** 道。

| | 学生 | 老师 H |
|---|---:|---:|
| 活金标对 | %d/%d = %.1f%% | %d/%d = %.1f%% |

⇒ 学生在那 %d 道「答了一级名却错」的题里，**%d 道是真映射错**、**%d 道是死金标**。
⚠ 前面 §4 的算术（「照抄原名 ⇒ 695」）**作废**：抄原名能过判分器，但真工具 0 行。
""" % (len(DEAD), len(LIVE), s_live, len(LIVE), 100.0 * s_live / len(LIVE),
       h_live, len(LIVE), 100.0 * h_live / len(LIVE),
       s_norm_wrong + len(DEAD), s_norm_wrong, len(DEAD))

    append(Z7MD, z7, "z7§5")
    append(PAPER, corr, "paper§10.8")

    print("死金标=%d 活=%d | 学生 %d/%d | 老师H %d/%d | 需改对 %d 道 · 至少 %d 个族"
          % (len(DEAD), len(LIVE), s_live, len(LIVE), h_live, len(LIVE), need, k_need))
    print("学生活金标错按族:", dict(fam.most_common(8)))
    print("老师H活金标错按族:", dict(hfam.most_common(8)))
    print("measured_at =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
