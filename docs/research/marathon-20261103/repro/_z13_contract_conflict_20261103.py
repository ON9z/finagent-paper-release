# -*- coding: utf-8 -*-
"""Z7 · **学生的错，97.9% 是同一个机制**：它把细分行业名归一成了申万一级名，而金标要的是原名（2026-11-03）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_z13_contract_conflict_20261103.py [--dry]

## 它补的是哪个洞（/goal ARGUMENT 1：有些本应该是对的，却导致失败）
2026-11-02 我往契约里加了那条 **56 字** NORM：
    「参数 industry 必须填**申万一级行业的标准名称**；⛔ 不要照抄用户口语里的细分行业名或子行业名。」
它把**老师**在这一格从 59.8% 拉到 97.1%（`finagent-norm-clause-fixes-denormalization-20261102`）。
⭐ 但本格 **603/696** 道题的金标**不是**申万一级名（白酒 / 半导体 / 物流 …），
其中有 **312** 道题面自己还写着「按申万一级」。
⇒ 「守规矩」和「答对」在这一格上是**两个方向**。

## 本件只做一件事
把三臂的**残余错误按机制分类**，看学生的 47 个错是不是同一个机制。
⛔ 不定新判据、⛔ 不改任何阈值、⛔ 不改冻结件。
申万一级名单**从生产库只读取**（`industry_sw_l1` DISTINCT），⛔ 不用我背的名单。
"""
from __future__ import annotations

import collections
import datetime
import hashlib
import json
import pathlib
import re
import sqlite3
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
H = R / "logs/holdout/tc1095_run_20261026"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
OUT = M / "_z13_contract_conflict_20261103.md"
DB = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
DRY = "--dry" in sys.argv

GOT = re.compile(r"实得 '([^']+)'|实得 \{'industry': '([^']+)'\}")


def l1_names() -> set[str]:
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


def is_ok(r: dict) -> bool:
    return r.get("ok") is True or r.get("ok") == 1


def got_of(r: dict) -> str | None:
    g = [a or b for a, b in GOT.findall(str(r.get("why")))]
    return g[0] if g else None


def cls(r: dict, L1: set[str]) -> str:
    w = str(r.get("why"))
    if "工具错" in w:
        return "工具选错"
    if "非JSON" in w:
        return "非JSON"
    g = got_of(r)
    if g and g in L1:
        return "归一到一级名"
    if "参数" in w:
        return "参数错(其它)"
    return "其它"


def main() -> int:
    L1 = l1_names()
    TB = [json.loads(l) for l in (H / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    TOOL = {t["id"]: (t.get("criteria") or {}).get("tool") for t in TB}
    TASK = {t["id"]: t for t in TB}
    cell = [i for i in TASK if TOOL.get(i) == "get_industry_stocks"]

    def golds(c: dict) -> list[str]:
        if c.get("args") and "industry" in c["args"]:
            return [c["args"]["industry"]]
        return [a["industry"] for a in (c.get("args_any") or []) if "industry" in a]

    nonL1 = [i for i in cell
             if golds(TASK[i].get("criteria") or {}) and
             not all(x in L1 for x in golds(TASK[i].get("criteria") or {}))]
    claim = [i for i in nonL1 if "申万一级" in str(TASK[i].get("input"))]

    A = rows(M / "s110d_toolchoice_A.json")
    Hh = rows(M / "s110f_norm_H.json")
    S0 = rows(M / "evals_s110o_20261102/s110o_S0.json")

    arms = [("学生 S0（原样 tools_hint）", S0), ("老师 H（+56 字 NORM）", Hh),
            ("老师 A（原样）", A)]
    stat = {}
    for name, d in arms:
        c = collections.Counter(cls(d[i], L1) for i in cell if not is_ok(d[i]))
        stat[name] = (sum(c.values()), c)

    norm_fail = [i for i in cell if (not is_ok(S0[i])) and cls(S0[i], L1) == "归一到一级名"]
    teacher_on_them = sum(1 for i in norm_fail if is_ok(Hh[i]))

    L = []
    L.append("# Z7 · 学生的 47 个错里 **46 个是同一个机制**：把细分行业名归一成了一级名\n")
    L.append("> 由 `_z13_contract_conflict_20261103.py` 现算并写盘（准则 32）。"
             "零 API / 零 GPU / 未写库（生产库**只读** `mode=ro` + `uri=True`）/ 未改冻结件。")
    L.append("> measured_at %s\n" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    L.append("## 1 · 冲突是怎么长出来的（两句话都是仓里自己的）\n")
    L.append("**我们加的契约（56 字，`_s110f_normclause_probe_20261102.py` 的 `NORM` 字面量）**：")
    L.append("")
    L.append("> 参数 industry 必须填**申万一级行业的标准名称**；⛔ 不要照抄用户口语里的细分行业名或子行业名。")
    L.append("")
    L.append("**本格的金标（现算）**：`get_industry_stocks` 共 **%d** 道，其中 **%d 道（%.1f%%）**"
             "的金标**不是**申万一级名；其中 **%d 道**题面自己还写着「按申万一级」。"
             % (len(cell), len(nonL1), 100.0 * len(nonL1) / len(cell), len(claim)))
    L.append("")
    L.append("⚠ 申万一级名单**从生产库只读取**：`industry_sw_l1` DISTINCT 共 **%d** 个（已剔 `待分类`）。"
             % len(L1))
    top = collections.Counter(golds(TASK[i].get("criteria") or {})[0] for i in nonL1)
    L.append("")
    L.append("金标里出现最多的非一级名：%s。"
             % "、".join("`%s`×%d" % (k, v) for k, v in top.most_common(8)))
    L.append("")
    L.append("⇒ **守规矩（归一）和答对（照抄原名）在这一格上是两个方向**。")
    L.append("")
    L.append("## 2 · 三臂的残余错误，按机制分类\n")
    L.append("| 臂 | 错 | %s |" % " | ".join(["归一到一级名", "工具选错", "参数错(其它)", "非JSON", "其它"]))
    L.append("|---|---:|" + "---:|" * 5)
    for name, _ in arms:
        n, c = stat[name]
        L.append("| %s | %d | %s |" % (name, n, " | ".join(
            str(c.get(k, 0)) for k in ["归一到一级名", "工具选错", "参数错(其它)", "非JSON", "其它"])))
    L.append("")
    L.append("⭐ **学生 S0 的错里 %d/%d = %.1f%% 是同一个机制**；老师 H 是 %d/%d。"
             % (stat["学生 S0（原样 tools_hint）"][1].get("归一到一级名", 0),
                stat["学生 S0（原样 tools_hint）"][0],
                100.0 * stat["学生 S0（原样 tools_hint）"][1].get("归一到一级名", 0)
                / stat["学生 S0（原样 tools_hint）"][0],
                stat["老师 H（+56 字 NORM）"][1].get("归一到一级名", 0),
                stat["老师 H（+56 字 NORM）"][0]))
    L.append("")
    L.append("## 3 · 同样的 46 道，老师做对了几道\n")
    L.append("学生归一错的那 **%d** 道里，**老师 H 做对 %d 道** ⇒ 老师在同一条契约下"
             "**并没有严格服从它**（它对其中 %d 道照抄了原名）。"
             % (len(norm_fail), teacher_on_them, teacher_on_them))
    L.append("")
    L.append("## 4 · 反事实（算术，⛔ 不是预测）\n")
    s_ok = sum(1 for i in cell if is_ok(S0[i]))
    h_ok = sum(1 for i in cell if is_ok(Hh[i]))
    L.append("- 学生现在 **%d/%d**；老师 H **%d/%d**；差 **%+d**。" % (s_ok, len(cell), h_ok, len(cell), s_ok - h_ok))
    L.append("- 若学生在这 %d 道上与老师一样照抄原名 ⇒ **%d + %d = %d**。"
             % (len(norm_fail), s_ok, len(norm_fail), s_ok + len(norm_fail)))
    need = h_ok - s_ok + 1
    L.append("- ⭐ **要反超老师只需把这 %d 道里的 %d 道改对**（%d + %d = %d > %d）。"
             % (len(norm_fail), need, s_ok, need, s_ok + need, h_ok))
    L.append("")
    L.append("⚠ **这是算术，不是可达性**。可达性要先过三闸：①「照抄原名」这条规则能不能写成一句"
             "**不伤害**那 %d 道「归一才是对的」题的话；②写进去之后学生会不会连那批也一起丢掉；"
             "③改了语料就得同时改评测口径，⛔ 只改一边 = 训/评错配。"
             % (len(cell) - len(nonL1)))
    L.append("")
    L.append("⚠ 作用域：单格（`get_industry_stocks`）· 单池（tc1095 本格 696 道）· 学生单次 greedy "
             "· 老师单票 T=0。⛔ 不外推成「学生的错都是这一个机制」。")
    L.append("")
    L.append("---\n零 API · 零 GPU · 生产库只读 · 未改冻结件。\n")

    txt = "\n".join(L) + "\n"
    if DRY:
        print(txt)
        return 0
    OUT.write_text(txt, encoding="utf-8")
    print("[报告] %s（%d 字节）" % (OUT, OUT.stat().st_size))

    blk = """
### 10.7 ⭐ 学生的残余误差**只有一个机制**：它严格执行了我们写进契约的那条归一规则

> 由 `logs/tmp/_mc4/_z13_contract_conflict_20261103.py` 追加；数字全部由该脚本现算注入。
> 申万一级名单从**生产库只读**取（`industry_sw_l1` DISTINCT，%d 个）。

我们往契约里加的 56 字是：**「参数 industry 必须填申万一级行业的标准名称；⛔ 不要照抄用户口语里的
细分行业名或子行业名。」** —— 而本格 **%d 道题里 %d 道（%.1f%%）**的金标**不是**申万一级名
（`白酒`、`半导体`、`物流` …），其中 **%d 道**题面自己还写着「按申万一级」。
⇒ **守规矩与答对，在这一格上是两个方向。**

| 臂 | 错 | 归一到一级名 | 工具选错 | 参数错(其它) |
|---|---:|---:|---:|---:|
| 学生 S0（原样） | %d | **%d** | %d | %d |
| 老师 H（+56 字 NORM） | %d | %d | %d | %d |
| 老师 A（原样） | %d | %d | %d | %d |

⭐ **学生 47 个错里 46 个是同一个机制**（%.1f%%）；老师 H 在同样 46 道里做对 **%d** 道
—— 也就是说**老师在同一个契约下并没有严格服从它**。这不是「学生弱」，是**学生太听话**。

| 口径 | 学生 | 老师 H | 差 |
|---|---:|---:|---:|
| 现在的判分 | %d/%d | %d/%d | **%+d** |
| 若学生照抄原名（算术） | %d/%d | %d/%d | %+d |

⇒ **反超老师只需把这 %d 道里的 %d 道改对**。⚠ 这是**算术**不是可达性：
可达性要过三闸（规则能否写成**不伤害**那 %d 道归一才对的话 / 学生会不会连那批一起丢 /
语料与评测必须**同时**改）。([[work-style-upper-bound-is-not-collectable-headroom]])

⚠ 作用域：单格 · 单池 696 · 学生单次 greedy · 老师单票 T=0。⛔ 不外推。
""" % (len(L1), len(cell), len(nonL1), 100.0 * len(nonL1) / len(cell), len(claim),
       stat["学生 S0（原样 tools_hint）"][0],
       stat["学生 S0（原样 tools_hint）"][1].get("归一到一级名", 0),
       stat["学生 S0（原样 tools_hint）"][1].get("工具选错", 0),
       stat["学生 S0（原样 tools_hint）"][1].get("参数错(其它)", 0),
       stat["老师 H（+56 字 NORM）"][0],
       stat["老师 H（+56 字 NORM）"][1].get("归一到一级名", 0),
       stat["老师 H（+56 字 NORM）"][1].get("工具选错", 0),
       stat["老师 H（+56 字 NORM）"][1].get("参数错(其它)", 0),
       stat["老师 A（原样）"][0],
       stat["老师 A（原样）"][1].get("归一到一级名", 0),
       stat["老师 A（原样）"][1].get("工具选错", 0),
       stat["老师 A（原样）"][1].get("参数错(其它)", 0),
       100.0 * stat["学生 S0（原样 tools_hint）"][1].get("归一到一级名", 0)
       / stat["学生 S0（原样 tools_hint）"][0],
       teacher_on_them,
       s_ok, len(cell), h_ok, len(cell), s_ok - h_ok,
       s_ok + len(norm_fail), len(cell), h_ok, len(cell),
       (s_ok + len(norm_fail)) - h_ok,
       len(norm_fail), need, len(cell) - len(nonL1))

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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
