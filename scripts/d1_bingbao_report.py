# -*- coding: utf-8 -*-
"""D1「并报」8 条的**只读并报脚本**（用户 2026-11-01 逐字裁决：「D1 并报批的 8 条允许落一条只读并报脚本（⛔ 不入钩子），解冻范围仅此」）。

## 它是/不是

* **是**：一条**只读**脚本 —— 把 8 条账本行的「并报义务」各换成**一个可复跑的谓词**，
  跑一遍就把**候选**打出来给人读。⛔ 不写盘、⛔ 不改账本、⛔ 不建闸。
* **不是**：闸 / 钩子 / 告警 / 自动动作。**⛔ 任何测试或钩子都不许 import 它**
  （2026-09-29 纪律：本段不新增任何守卫/钩子/告警/自动动作 —— 本件是用户唯一解冻的那一件）。

## 为什么它输出的是【候选集】而不是【计数】（准则 29）

MD 面的 5 条要的都是**口径义务**（「并报哪几个数」「必须带哪个定语」），触发形状是自然语言
⇒ 谓词比事实宽 ⇒ 产出**候选**。⛔ 任何一处都**不许**把 `len(cands)` 写成「违规 N 处」。
⚠ 例外：`A140`（逐字段扫描）与 `A148`（逐 id 点名）是**结构化读出**，那两个数是计数。

## 8 条是哪 8 条（⚠ 与 2026-11-01 报告里的「12 条」不同 —— 已复核）

**8 = A140 A141 A146 A148 A149 A158 A159 A161**：这 8 行的状态格首句逐字带
「未上任何自动通路 / 没有任何自动通路在守 / 无自动通路」。
⚠ 报告里多出的 4 条（`A137` · `A114` · `127` · `106`）是**子串误收**：它们的「自动」是
「SQLite **自动** checkpoint」「**自动**重试」这类**另一件事**（准则：子串匹配把容器也匹配进来）。

## 三条在动手前改过口径的地方（每条都是实伤，⛔ 不是风格）

1. **`A140` 的扫描面必须递归**：第一版用 `logs/tmp/_mc4/*.json`（非递归）跑出「0 处」，
   而活实例住在 `_mc4/v5_experiment_20261026/`，比 glob 再深一层 ⇒
   「glob 的空结果被读成『不存在』」第 N 次复发。
2. **`p` 这个键名有两种作用**：`_stock_runs/*.json` 的 `student.p` 是**比例**（`k=0,n=50`），
   ⛔ 不是 p 值占位。判据 ⛔ 不靠猜，用产物自己的兄弟字段复算 `|p − k/n| < 1e-12` 分开。
3. **`A148` 的补救已被它自己推翻**：格内【补救】写「给每个受约束参数配 `enum`」，而同一行
   2026-11-01 08:46 裁定 **「⛔ enum 不进生产 `registry.py`」**，新补救 = 「这 71 道补
   `args_any` + `exec_check`」。⇒ 本件⛔ 不去数「缺 enum 的题」（那是在检验一个已撤回的方案），
   改为**逐 id 读出这 11 道（+`pv6_tc_06`）的判据形状**。

## 判不了 ≠ 没做（准则 08）

`A149`（条款分桶互斥）**没有可扫的桶表** ⇒ 照实打 `判不了` + 账本原句，⛔ 不假装绿。

## 用法

    python -X utf8 scripts/d1_bingbao_report.py             # 全跑
    python -X utf8 scripts/d1_bingbao_report.py --selftest  # 自证：已知坏必红、已知好必静
    python -X utf8 scripts/d1_bingbao_report.py --only A146 --max 5

退出码：0 = 报告跑完（**⛔ 不代表绿**）· 2 = **没跑**（扫描面为空 ⇒ 「没跑」不等于「通过」）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
TASKS = REPO / "logs/holdout/tc1095_run_20261026/tasks.jsonl"

# ── 扫描面：现行 docs 面，⛔ 排除审计件/账本/handoff/长锚点（沿用 `A158` 那一行自己声明的口径：
#    「在『audit/账本/handoff 之外』的现行 docs 里」）
EXCLUDE_PARTS = ("audit-", "anchor", "backlog-master", "AUTONOMOUS-BRIEF",
                 "_digest", ".bak", "node_modules", "__pycache__")

CALIBER = {
    "A140": "`p` 出现字面 `0.0` 时须并报（非数守卫对浮点占位失明）",
    "A141": "写 `−12` 必带「含口径罚分」定语；能力差写 `−29`",
    "A146": "把 906 当 `n` 用时固定并报 906／837／86（去重率只作诊断）",
    "A148": "11 道具名缺陷题：⛔ enum（已撤回）· 现补救 = 补 `args_any` + `exec_check`",
    "A149": "条款分桶必须互斥 + 必给「不带该条款的对照」",
    "A158": "判决句固定三句：vs 老师含预算不对称 · vs 自身 A/A · 集中度",
    "A159": "探索读数一律带「探索」标签 + 下一次的确认性预注册",
    "A161": "引用该轴必须并报两个数（语义 13/14 · 字面 8/14）",
}


def md_files(root: pathlib.Path, pattern: str) -> list[pathlib.Path]:
    return [p for p in sorted(root.glob(pattern))
            if p.is_file() and not any(x in p.as_posix() for x in EXCLUDE_PARTS)]


def lines_of(files: list[pathlib.Path]):
    for p in files:
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for n, l in enumerate(t.split("\n"), 1):
            yield p, n, l


# ══════════════════════════════════════════════════════════════════════
# 每条义务 = **它自己那个读数的专有形状**（⛔ 不是一个字符类的通式）
# ⚠ 2026-11-01 实伤：宽式谓词给出 872 / 448 / 57 条，全是 `09-12` / `:1906` / `0.9067`
#   这类普通数字 ⇒ **谓词比事实粗 = 候选集淹没信号**，等于没报。
# ══════════════════════════════════════════════════════════════════════

#
# 每条拆成**两半**：`subj`（这一行是否在说那个读数）+ `ok`（是否带齐它该并报的东西）。
# ⭐ 为什么要拆：只给「候选 N 条」，N=0 时**分不清**「全都合规」与「这个读数根本没出现」
# （准则 06：判据会不会恒真）。拆开后每一行都落在 触发 / 合规 / 候选 三格里，且
# **触发 = 0 ⇒ 打「没跑」，⛔ 不打「0 违规」**。

def subj_a141(l: str) -> bool:
    """A141 主体：**D 组**的那个 −12（⛔ 不是任何 −12）。"""
    if not re.search(r"(?<![\d.])[−\-]12(?![\d.])", l):
        return False
    return bool(re.search(r"D ?组|pr4_p3|只差\s*12|12\s*题", l))


def ok_a141(l: str) -> bool:
    return "含口径罚分" in l


def loose_a141(l: str) -> bool:
    """宽式：任何 −12。⚠ 粗 grep 命中数百行（绝大多数是普通负数）—— 仅示数量边界。"""
    return bool(re.search(r"[−\-]12\b", l))


def subj_a146(l: str) -> bool:
    """A146 主体：906 被当成 **n / 独立样本量 / 功效** 用。

    ⚠⛔ **`906` 在本仓有两个**：K 集 906 题（题集面）与 K-906 的**行数** 906（去重面 837/86）。
    本条只管**后者被当成 n 用**的地方 ⇒ 必须带**统计用法**标记，否则会收进前者的全部出现。
    """
    if not re.search(r"(?<![\d.])906(?![\d.])", l):
        return False
    return bool(re.search(r"\bn\s*[=:≈]\s*906|906\s*(?:个)?独立|独立样本|样本量|功效|置信区间|"
                          r"\bpower\b|\bMDE\b|自由度", l))


def ok_a146(l: str) -> bool:
    return "837" in l and bool(re.search(r"(?<![\d.])86(?![\d.])", l))


def subj_a158(l: str) -> bool:
    """A158 主体：v3 格 D 的 `p=0.320281` 这一读数。"""
    return "0.320281" in l


def ok_a158(l: str) -> bool:
    return "vs 老师" in l or "A/A" in l or "集中" in l


def subj_a159(l: str) -> bool:
    """A159 主体：v6-p1 的 `p=0.00739`。"""
    return "0.00739" in l


def ok_a159(l: str) -> bool:
    return "探索" in l


def subj_a161(l: str) -> bool:
    """A161 主体：该轴的「落后 **8** 题」。

    ⚠⛔ 只收 8：`落后 39 题` 是 K 集那条轴、`落后 18 题` 是 96 面那条轴 —— 不同轴同一句式，
    不按数字分开就会把它们全收进来（同 id ≠ 同题面）。
    """
    return bool(re.search(r"落后\s*8\s*题", l))


def ok_a161(l: str) -> bool:
    return "语义" in l and "字面" in l


# id -> (subj, ok, 宽式谓词或 None)
MD_PROBES = {
    "A141": (subj_a141, ok_a141, loose_a141),
    "A146": (subj_a146, ok_a146, None),
    "A158": (subj_a158, ok_a158, None),
    "A159": (subj_a159, ok_a159, None),
    "A161": (subj_a161, ok_a161, None),
}


# ══════════════════════════════════════════════════════════════════════
# A140 —— 逐字段扫描（结构化 ⇒ 计数）
# ══════════════════════════════════════════════════════════════════════

def probe_a140(roots=(("_mc4", "logs/tmp/_mc4"),
                      ("evals", "evals"),
                      ("_mc4", "<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101"))):
    """A140：字面 `0.0` 的 `p*`。

    ⚠ `<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101` 是 `_mc4` 的镜像 ⇒ roots 用 `(逻辑名, 路径)`，
    **副本按逻辑名去重**，⛔ 不许把「12 = 6 × 2」当成 12 个缺陷。只读访问（⛔ 不写、⛔ 不改）。

    返回 `(recs, n_files, missing_roots)`；recs = dict(logical, file, field, kind)。
    """
    recs, n_files, missing = [], 0, []
    for label, r in roots:
        root = pathlib.Path(r)
        if not root.exists():
            missing.append(r)
            continue
        for p in root.rglob("*.json"):
            n_files += 1
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            stack = [("", d)]
            while stack:
                path, o = stack.pop()
                if isinstance(o, dict):
                    kk, nn = o.get("k"), o.get("n")
                    for k, v in o.items():
                        np = f"{path}/{k}"
                        if isinstance(v, (dict, list)):
                            stack.append((np, v))
                        elif isinstance(v, (int, float)) and not isinstance(v, bool) \
                                and float(v) == 0.0 and re.match(r"p(_|$)", str(k)):
                            kind = "占位"
                            if isinstance(kk, (int, float)) and isinstance(nn, (int, float)) \
                                    and nn and abs(float(kk) / float(nn)) < 1e-12:
                                kind = "比例"
                            recs.append(dict(logical=f"{label}/{p.relative_to(root).as_posix()}",
                                             file=p.as_posix(), field=np, kind=kind))
                elif isinstance(o, list):
                    for i, v in enumerate(o):
                        if isinstance(v, (dict, list)):
                            stack.append((f"{path}[{i}]", v))
    return recs, n_files, missing


# ══════════════════════════════════════════════════════════════════════
# A148 —— 逐 id 点名（结构化 ⇒ 计数）
# ══════════════════════════════════════════════════════════════════════

A148_IDS = ["hc0007", "hc0008", "hc0036", "hc0037", "hc0044", "hc0045",
            "hc0046", "hc0056", "hc0064", "hc0065", "pr4_p5_08", "pv6_tc_06"]


def read_a148(tasks_p: pathlib.Path | None = None):
    """读出这 12 个具名 id 的**判据形状**（⛔ 不是「缺 enum 的题数」—— 那个方案已撤回）。

    返回 `(rows, n_tasks, n_ta_shape)`；rows = [(id, keys, has_exec, has_any, found)]。
    """
    tasks_p = tasks_p or TASKS
    if not tasks_p.exists():
        return None, 0, 0
    rows: dict[str, dict] = {}
    for l in tasks_p.read_text(encoding="utf-8", errors="replace").split("\n"):
        if not l.strip():
            continue
        try:
            o = json.loads(l)
        except Exception:
            continue
        rows[o.get("id")] = o
    out = []
    for i in A148_IDS:
        o = rows.get(i)
        if o is None:
            out.append((i, [], False, False, False))
            continue
        c = o.get("criteria") or {}
        out.append((i, sorted(c.keys()), "exec_check" in c, "args_any" in c, True))
    # 对照：判据**恰好**只有 {tool, args} 的题（⚠ 与账本「这 71 道」⛔ 未必同一口径，只作陪衬）
    n_ta = sum(1 for o in rows.values()
               if sorted((o.get("criteria") or {}).keys()) == ["args", "tool"])
    return out, len(rows), n_ta


# ══════════════════════════════════════════════════════════════════════
# main
# ══════════════════════════════════════════════════════════════════════

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="docs/**/*.md")
    ap.add_argument("--only", default=None)
    ap.add_argument("--max", type=int, default=8, help="每个 id 最多打印几条候选")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    ids = [a.only] if a.only else list(CALIBER)
    if a.only and a.only not in CALIBER:
        print("⛔ 未知 id：%s（已知：%s）" % (a.only, " ".join(CALIBER)))
        return 2

    sub = a.glob.split("docs/", 1)[-1]
    files = md_files(REPO / "docs", sub)
    print("扫描面 = docs/%s ⇒ **%d 个 md**（⛔ 已排除 audit-/anchor/账本/长锚点/_digest）"
          % (sub, len(files)))
    if not files:
        print("⛔ 扫描面为空 ⇒ **没跑**（「没跑」不等于「通过」）")
        return 2
    print("⚠ 本件的产出是【候选集】，⛔ 任何数都不是违规计数（准则 29）；⛔ 未写盘、⛔ 未建闸。\n")

    hits: dict[str, list[str]] = {k: [] for k in MD_PROBES}
    n_subj = {k: 0 for k in MD_PROBES}
    n_ok = {k: 0 for k in MD_PROBES}
    loose_n: dict[str, int] = {}
    for p, n, l in lines_of(files):
        short = p.as_posix().replace((REPO / "docs").as_posix() + "/", "")
        for k, (subj, ok, lf) in MD_PROBES.items():
            if not subj(l):
                if lf is not None and lf(l):
                    loose_n[k] = loose_n.get(k, 0) + 1
                continue
            n_subj[k] += 1
            if ok(l):
                n_ok[k] += 1
            else:
                hits[k].append(f"{short}:{n} · {l.strip()[:180]}")

    for k in ids:
        print("─" * 78)
        print("【%s】口径：%s" % (k, CALIBER[k]))

        if k == "A140":
            recs, nf, missing = probe_a140()
            print("   量法：递归读产物 json 的 `p*` == 0.0，再用**产物自己的兄弟 `k`/`n` 复算**"
                  "区分【比例】与【占位】")
            print("   扫描 %d 个 json（⚠ 递归；非递归面 2026-11-01 曾把 2 处漏成 0）" % nf)
            for m in missing:
                print("   ⚠ 扫描根不存在：%s（⛔ 不是「0 处」）" % m)
            if nf == 0:
                print("   ⛔ 扫描面为空 ⇒ **没跑**（「没跑」不等于「0 处」）")
                return 2
            groups: dict[tuple, list[str]] = {}
            for r in recs:
                groups.setdefault((r["logical"], r["field"], r["kind"]), []).append(r["file"])
            ph = sorted(g for g in groups if g[2] == "占位")
            pr = sorted(g for g in groups if g[2] != "占位")
            print("   **逻辑处 = %d**（占位 %d · 比例 %d）· 含镜像副本共命中 %d 次"
                  % (len(groups), len(ph), len(pr), len(recs)))
            for g in ph:
                print("     · [占位] %s%s  ×%d 副本" % (g[0], g[1], len(groups[g])))
            for g in pr:
                print("     · [比例] %s%s  ×%d 副本（⚠ 名字叫 `p`，作用不是 p 值）"
                      % (g[0], g[1], len(groups[g])))
            print("   ⚠ 逐字段实测 ⇒ 这个数**是计数，不是候选集**；⚠ 它 ⛔ 不等于账本记的 2"
                  "（账本只扫了 `ARM_VERDICT_V5.json`）")
            continue

        if k == "A148":
            rows, n_tasks, n_ta = read_a148()
            if rows is None:
                print("   ⛔ 输入缺失（%s）⇒ **没跑**" % TASKS.as_posix())
                return 2
            print("   量法：在 `tasks.jsonl`（%d 题）里**逐 id** 读这 12 道的判据形状" % n_tasks)
            print("   ⚠⛔ 本项**不数「缺 enum 的题」** —— 那一版补救已被本行 2026-11-01 08:46 撤回：")
            print("     「裁定：⛔ enum 不进生产 `registry.py`」「新补救形状 = 给下一版尺子的这 71 道"
                  "补 `args_any` + `exec_check`（与已健康的 532 道同形）」")
            miss = [r[0] for r in rows if not r[4]]
            for i, keys, he, ha, found in rows:
                if not found:
                    print("     · %-11s ⛔ **不在 tasks.jsonl**" % i)
                    continue
                print("     · %-11s 判据键=%-22s exec_check=%s args_any=%s"
                      % (i, ",".join(keys), "Y" if he else "n", "Y" if ha else "n"))
            ok = [r for r in rows if r[4]]
            print("   计数：具名 %d 道 · 盘上找到 %d · 缺 `exec_check` %d/%d · 缺 `args_any` %d/%d"
                  % (len(A148_IDS), len(ok),
                     sum(1 for r in ok if not r[2]), len(ok),
                     sum(1 for r in ok if not r[3]), len(ok)))
            if miss:
                print("   ⚠ **找不到的**：%s ⇒ ⛔ 不是「没有缺陷」，是这一道**没法判**" % " ".join(miss))
            print("   对照（⚠ 不同口径，⛔ 不可与「71 道」相减）：判据恰好只有 {tool, args} 的题 = %d 道"
                  % n_ta)
            continue

        if k in MD_PROBES:
            cands = hits[k]
            print("   量法：docs 面逐行谓词（**严式** = 这一条义务的专有读数形状）")
            if k in loose_n:
                print("   对照：宽式命中 **%d** 行 —— ⚠ 粗谓词，仅示数量边界，⛔ 不可用"
                      % loose_n[k])
            print("   三格：触发（在说这个读数）**%d** · 已合规 **%d** · 候选 **%d**"
                  % (n_subj[k], n_ok[k], len(cands)))
            if n_subj[k] == 0:
                print("   ⛔ **触发串在扫描面 0 次 ⇒ 本项没跑**（⛔ 不是「0 违规」；"
                      "这个读数可能只住在 audit/账本里，见 A158 的账本口径）")
                continue
        else:  # A149
            print("   ⚠ **判不了**（账本原句：『对象是「条款分桶不可相加」这一统计口径，"
                  "坏实例 = 某份报告用了非互斥桶；本仓没有可扫的桶表』）"
                  "⇒ ⛔ 不假装绿，也不建谓词")
            continue

        print("   候选 %d 条（⛔ 不是违规计数）：" % len(cands))
        for c in cands[: a.max]:
            print("     ·", c)
        if len(cands) > a.max:
            print("     … 另有 %d 条未打印（--max %d；⚠ 未打印 ≠ 不存在）"
                  % (len(cands) - a.max, a.max))

    print("\n" + "=" * 78)
    print("⚠ 本件 rc=0 只表示**报告跑完了**，⛔ 不表示任何一条已收口。")
    return 0


# ══════════════════════════════════════════════════════════════════════
# 自证（准则 10：已知坏必红 + 负控必静；⚠ 收紧谓词时必须同步收紧夹具，
#       否则自测会**静默失去覆盖** —— 2026-11-01 本轮实伤）
# ══════════════════════════════════════════════════════════════════════

BAD = {
    "A141": "D 组 402 题净 −12。",
    "A146": "n = 906，据此算功效。",
    "A158": "格 D 判决 p=0.320281，未达标。",
    "A159": "v6-p1 证明该机制（p=0.00739）。",
    "A161": "D1 对老师落后 8 题。",
}
GOOD = {
    "A141": "D 组 402 题净 −12（含口径罚分）· 能力差 −29。",
    "A146": "n = 906 行（去重 837 行 · 86 个 skeleton），据此算功效。",
    "A158": "格 D 判决 vs 老师含预算不对称：p=0.320281。",
    "A159": "探索：v6-p1 p=0.00739，⛔ 不是判决。",
    "A161": "D1 落后 8 题（语义 13/14 · 字面 8/14）。",
}


def selftest() -> int:
    print("=== 双向夹逼（准则 05）：坏样本必红 **且** 好样本必被认作主体且合规 ===")
    print("    ⚠ 只验「坏的红 / 好的静」不够 —— 那对**看不见主体**的谓词也全绿；")
    print("      故同时断言 `subj(GOOD) == True`：证明谓词**真的看得见**这个读数。")
    ok = True
    for k, (subj, okl, _) in MD_PROBES.items():
        bs, bo = subj(BAD[k]), okl(BAD[k])
        gs, go = subj(GOOD[k]), okl(GOOD[k])
        good = bs and not bo and gs and go
        print("  %s  坏: 主体=%s 合规=%s ⇒ 红=%s · 好: 主体=%s 合规=%s ⇒ 静=%s  %s"
              % (k, bs, bo, bs and not bo, gs, go, gs and go, "✓" if good else "⛔"))
        ok &= good

    recs, nf, missing = probe_a140()
    groups: dict[tuple, list[str]] = {}
    for r in recs:
        groups.setdefault((r["logical"], r["field"], r["kind"]), []).append(r["file"])
    ph = [g for g in groups if g[2] == "占位"]
    print("  A140 递归 %d 个 json（缺根 %d） ⇒ 逻辑处 %d（占位 %d · 比例 %d）· 含副本 %d 次"
          % (nf, len(missing), len(groups), len(ph), len(groups) - len(ph), len(recs)))
    # ⚠ 准则 32：镜像是否真的字节相同 —— **实测**，⛔ 不预测
    multi = [g for g, f in groups.items() if len(f) > 1]
    bad_mirror = 0
    for g in multi:
        hs = {hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest() for f in groups[g]}
        if len(hs) != 1:
            bad_mirror += 1
            print("     ⚠ [%s] %d 份副本**字节不同** ⇒ ⛔ 不是镜像：%s"
                  % (g[0], len(groups[g]), g[1]))
    print("  镜像一致性：%d 组多副本，字节不一致 %d 组" % (len(multi), bad_mirror))
    for g in ph:
        print("     · [占位] %s%s" % (g[0], g[1]))
    print("  ⚠ A140 缺根时**必须红**：本项缺根 %d ⇒ %s"
          % (len(missing), "红" if missing else "（本机无缺根）"))

    rows, n_tasks, n_ta = read_a148()
    if rows is None:
        print("  A148 ⛔ 输入缺失 ⇒ 没跑")
        ok = False
    else:
        found = [r for r in rows if r[4]]
        print("  A148 具名 %d 道 ⇒ 盘上找到 %d 道 · 缺 exec_check %d · 缺 args_any %d · 陪衬 {tool,args}=%d"
              % (len(A148_IDS), len(found),
                 sum(1 for r in found if not r[2]), sum(1 for r in found if not r[3]), n_ta))
        ok &= len(found) == len(A148_IDS)

    print("RESULT:", "SELFTEST PASS（5/5 谓词双向 + A140/A148 结构化读出）" if ok
          else "SELFTEST FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
