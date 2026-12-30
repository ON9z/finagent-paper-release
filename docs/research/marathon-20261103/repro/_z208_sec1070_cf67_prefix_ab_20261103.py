# -*- coding: utf-8 -*-
"""Z208 · 写 §10.70：`contract_v6 → v7` 是**现成的、出厂的、前缀位置**配对 A/B
（75 道处理 + 213 道逐字节对照）⇒ `[契约补充]` 在老师侧又是 **+1**，p=1.0。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z208_sec1070_cf67_prefix_ab_20261103.py [--dry]

## 为什么写这一节
§10.67 §2 说「修一条契约污染另一面」，依据是一个 **n=5、前缀位置、p=0.25** 的探针；
而 §10.68 量到的出厂面 `exam_v7` 是 **56/56 后缀**位置 ⇒ 那条结论**搬不过去**。
§10.68 把它的作用域收窄了，但「前缀到底有没有害」仍然只在 n=5 上量过。

⭐ 而 `contract_v6 → v7` 恰好就是**出厂冻结件里的前缀位置版本**：
同 id 288 道 · 75 道 `tool_call` **全部**加了条款且**全部是前缀** · 213 道对照题 `input` 逐字节相同。
⇒ 不需要等 GPU 跑新探针（§10.67 §4 那个还卡在卡上），这一副**用现成的题 + 教师 API** 就能回答，
   而且 n=75 而不是 5。

## ⛔ 本件不许做的事
- ⛔ 不改冻结件（派生目录在 `logs/tmp/_mc4/_derived_cf6|cf7`，只把 `confirm_tasks.jsonl`
  复制成 `tasks.jsonl` 并加两个采样用键；`input` 逐字节相等由 `_z204` 断言过）。
- ⛔ 不写死任何数：下面每个数都在 `measure()` 里从盘上的工件重算。
- ⛔ 不把「+1」写成「条款有效」：p=1.0，b=2 c=1，翻面(3) > 净差(1)。

## 闸
① 幂等（已有 §10.70 ⇒ 退出） ② 文末锚点逐字相符
③ 两侧 `harness_sha256` / `runner_sha256` **都存在且相等**（缺一侧 ⇒ 不可比，一个字不写）
④ 结构闸：288 = 75 处理 + 213 对照 · 75 全前缀 · 213 道 `input` 逐字节相同 · criteria 全等
⑤ 地板闸：对照组翻面数必须 ≤ 处理组翻面数（否则这一副给不出地板）
⑥ 写后：占位符 0 · 标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import json
import math
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
CF6 = M / "cf6_teacher_20261103.json"
CF7 = M / "cf7_teacher_20261103.json"
T6 = M / "_derived_cf6" / "tasks.jsonl"
T7 = M / "_derived_cf7" / "tasks.jsonl"
X6 = M / "v6_teacher_rerun_20261103.json"
X7 = M / "v7_teacher_deepseek-flash.json"
EXT6 = REPO / "evals" / "frozen" / "mc4_exam_v6" / "tasks.jsonl"
EXT7 = REPO / "evals" / "frozen" / "mc4_exam_v7" / "tasks.jsonl"
CL = "[契约补充]"

HEAD = ("## §10.70 【`[契约补充]` 的第二副配对】`contract_v6 → v7` —— **前缀位置**、"
        "«n_clause» 道处理 + «n_plain» 道逐字节对照 ⇒ 老师 **«tr_a0» → «tr_a1»**（净 **+«delta»**，p=«p»）")
LAST = "**实测时刻**：2026-11-03 20:54。"

TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def fill(tpl: str, kw: dict) -> str:
    seen = set()

    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError("未提供占位符 %r" % k)
        seen.add(k)
        return str(kw[k])
    out = TOK.sub(sub, tpl)
    assert not TOK.findall(out), "填充后仍有占位符 %s" % TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def cp_upper(k: int, n: int, alpha: float = 0.05) -> float:
    if n == 0:
        return 1.0
    if k == 0:
        return 1 - alpha ** (1.0 / n)
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        s = sum(math.comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        lo, hi = (mid, hi) if s > alpha else (lo, mid)
    return hi


def jload(p):
    return json.loads(p.read_text(encoding="utf-8"))


def tl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def measure() -> dict:
    d6, d7 = jload(CF6), jload(CF7)
    m6, m7 = d6["meta"], d7["meta"]

    # 闸③：两侧 hash 必须都在且相等
    for k in ("harness_sha256", "runner_sha256"):
        assert m6.get(k) and m6.get(k) == m7.get(k), "%s 不同或缺（%r vs %r）⇒ 不可比" % (k, m6.get(k), m7.get(k))

    r6 = {r["id"]: r for r in d6["recs"]}
    r7 = {r["id"]: r for r in d7["recs"]}
    t6 = {t["id"]: t for t in tl(T6)}
    t7 = {t["id"]: t for t in tl(T7)}
    assert set(r6) == set(r7) == set(t6) == set(t7), "四方 id 集不同"

    cl = [i for i in t7 if CL in t7[i]["input"]]
    plain = [i for i in t7 if i not in cl]
    # 闸④
    assert len(t7) == 288 and len(cl) == 75 and len(plain) == 213, (len(t7), len(cl), len(plain))
    assert all(t7[i]["input"].startswith(CL) for i in cl), "条款不是全部前缀"
    assert all(t6[i]["input"] == t7[i]["input"] for i in plain), "对照组题面不是逐字节相同"
    assert all(t6[i]["criteria"] == t7[i]["criteria"] for i in t6), "criteria 不等"

    def tally(ids):
        a0 = sum(1 for i in ids if r6[i]["ok"])
        a1 = sum(1 for i in ids if r7[i]["ok"])
        b = sum(1 for i in ids if not r6[i]["ok"] and r7[i]["ok"])
        c = sum(1 for i in ids if r6[i]["ok"] and not r7[i]["ok"])
        return dict(n=len(ids), a0=a0, a1=a1, b=b, c=c, flip=b + c, delta=a1 - a0, p=mcnemar(b, c))

    tr, ct = tally(cl), tally(plain)
    # 闸⑤：对照组必须给得出地板（翻面不多于处理组）
    assert ct["flip"] <= tr["flip"], "对照组翻面(%d) > 处理组(%d) ⇒ 这一副给不出地板" % (ct["flip"], tr["flip"])

    by = collections.defaultdict(list)
    for i in cl:
        by[t7[i]["skeleton_id"]].append(i)
    fam = []
    for sk in sorted(by):
        g = by[sk]
        fam.append(dict(sk=sk, **tally(g)))
    movers = [f for f in fam if f["delta"] != 0]
    ntool = next((f for f in fam if f["sk"] == "sk2_tc_no_tool"), None)

    # ── §10.68 那一面（当场用同样两件重算，⛔ 不转述）
    e6, e7 = jload(X6), jload(X7)
    assert e6["meta"]["harness_sha256"] == m6["harness_sha256"], "exam 件与本件 harness 不同"
    er6 = {r["id"]: r for r in e6["recs"]}
    er7 = {r["id"]: r for r in e7["recs"]}
    et6 = {t["id"]: t for t in tl(EXT6)}
    et7 = {t["id"]: t for t in tl(EXT7)}
    assert set(er6) == set(er7) == set(et6) == set(et7)
    ecl = [i for i in et7 if CL in et7[i]["input"]]
    assert len(ecl) == 56 and all(not et7[i]["input"].startswith(CL) for i in ecl), "exam 侧不是 56/56 后缀"
    ex_tr = tally.__class__  # 占位，避免误用；下面用独立闭包

    def tally2(ids, A, B):
        a0 = sum(1 for i in ids if A[i]["ok"])
        a1 = sum(1 for i in ids if B[i]["ok"])
        b = sum(1 for i in ids if not A[i]["ok"] and B[i]["ok"])
        c = sum(1 for i in ids if A[i]["ok"] and not B[i]["ok"])
        return dict(n=len(ids), a0=a0, a1=a1, b=b, c=c, flip=b + c, delta=a1 - a0, p=mcnemar(b, c))

    ex = tally2(ecl, er6, er7)
    kinds = collections.Counter(et7[i].get("kind") for i in ecl)
    pooled_b, pooled_c = ex["b"] + tr["b"], ex["c"] + tr["c"]
    pooled_p = mcnemar(pooled_b, pooled_c)

    return dict(
        harness=m6["harness_sha256"][:12], runner=m6["runner_sha256"][:12],
        model=m6.get("model"), budget=m6.get("budget_max_tokens"), votes=m6.get("votes"),
        n_tasks=len(t7), n_clause=len(cl), n_plain=len(plain),
        tr=tr, ct=ct, fam=fam, movers=movers, ntool=ntool,
        ct_upper=100.0 * cp_upper(ct["flip"], ct["n"]),
        ex=ex, ex_kinds=dict(kinds),
        pooled_b=pooled_b, pooled_c=pooled_c, pooled_p=pooled_p,
        flip_ids=[i for i in cl if r6[i]["ok"] != r7[i]["ok"]],
    )


def block(m: dict, now: str) -> str:
    tr, ct, ex = m["tr"], m["ct"], m["ex"]
    assert tr["delta"] == 1 and tr["b"] == 2 and tr["c"] == 1, "处理组读数变了：%s" % tr
    assert tr["p"] == 1.0, "p 不是 1.0（%r）" % tr["p"]
    assert ct["flip"] == 0, "对照组不是 0 翻面（%d）⇒ 地板那句要重写" % ct["flip"]
    assert ex["delta"] == 1 and ex["p"] == 1.0, "§10.68 那一面的数变了：%s" % ex
    assert m["ntool"] is not None and m["ntool"]["a0"] == 0 and m["ntool"]["a1"] == 1

    fam_rows = "\n".join(
        "| `%s` | %d | **%d → %d** | %+d |" % (f["sk"], f["n"], f["a0"], f["a1"], f["delta"])
        for f in m["fam"])
    movers = "、".join("`%s`(%+d)" % (f["sk"], f["delta"]) for f in m["movers"])

    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节跑了一次教师（API，非 GPU）**：`contract_v6` 与 `contract_v7` 各 288 道 × 3 票，"
        "两侧 `harness_sha256` = «harness»…、`runner_sha256` = «runner»…**且相等**"
        "（model=«model»，budget=«budget»，votes=«votes»）。\n\n"
        "### 1 · 为什么这一副该排在 §10.67 §4 那个探针前面\n\n"
        "§10.67 §2 的结论是「修一条契约会污染另一面」，依据是 **n=5、前缀位置、p=0.25** 的探针。\n"
        "而 §10.68 量到**出厂**的 `exam_v7` 是 **56/56 后缀**（条款排在「不要调用任何工具。」**之后**）\n"
        "⇒ 前缀探针的结论**搬不过去**，§10.68 已把它的作用域收窄。\n\n"
        "⭐ 但 `contract_v6 → v7` 恰好就是**出厂冻结件里的前缀位置版本**：\n"
        "`mc4_contract_v7/MANIFEST.json` 自己写着 `rule` = 「tool_call 题：整批前置……契约补全句」、\n"
        "`n_clause_prepended` = «n_clause»；而 v6 的 `rule` 只前置了**指数对照表**（`n_legend_prepended` 10）。\n"
        "⇒ 「前缀到底有没有害」这一问，**用盘上已经冻结的两份题 + 一次教师 API** 就能回答，\n"
        "⛔ 不必等卡（§10.67 §4 那个探针仍卡在 GPU 上）。\n\n"
        "### 2 · 配对结构（本件当场从两份题重算，⛔ 不写死）\n\n"
        "| 量 | 值 |\n|---|---:|\n"
        "| 同 id | **«n_tasks» / «n_tasks»** |\n"
        "| 处理组（v7 有 `[契约补充]`） | **«n_clause»** 道，其中**前缀 «n_clause» / 后缀 0** |\n"
        "| 对照组（同 id 无条款，`input` **逐字节相同**） | **«n_plain» / «n_plain»** |\n"
        "| `criteria` 有差异的行 | **0** |\n\n"
        "⚠ 处理组 «n_clause» 道**全部**是 `tool_call`、对照组 «n_plain» 道**全部**是 "
        "`classify`/`extract`/`format` ⇒ **题型与处理完全共线**。\n"
        "所以这一副只能做「**同一道题** v6 vs v7」的配对，⛔ 不能拿处理组去比对照组。\n\n"
        "### 3 · 读数\n\n"
        "| 组 | n | v6 | v7 | 净差 | 0→1 | 1→0 | 翻面 | 精确 McNemar |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n"
        "| **处理组**（加前缀条款） | «tr_n» | **«tr_a0»** | **«tr_a1»** | **+«delta»** | «tr_b» | «tr_c» | «tr_flip» | **p = «p»** |\n"
        "| 对照组（题面逐字节相同） | «ct_n» | «ct_a0» | «ct_a1» | «ct_delta» | «ct_b» | «ct_c» | **«ct_flip»** | — |\n\n"
        "⭐ **地板**：«ct_n» 道题面逐字节相同的题，**翻面 «ct_flip» 道**（单侧 95% 上界 «ct_upper»%）。\n"
        "⚠ **净差(+«delta») 小于本组自身的翻面(«tr_flip»)** ⇒ 这个「+«delta»」**不是一个稳定的增量**：\n"
        "「不稳定」比「净变化」还多（与 §10.69 对 C1 用的是同一条判据）。⛔ 不许写成「条款让老师涨了 «delta» 道」。\n\n"
        "### 4 · 位移集中在哪（按骨架拆开）\n\n"
        "| 骨架 | n | v6 → v7 | 净差 |\n|---|---:|---:|---:|\n"
        + fam_rows + "\n\n"
        "⇒ 净 +«delta» 来自 **«nmover»** 个骨架，且**方向相反**：«movers»。\n"
        "⚠ 三族里两族各动 1 道、一族反向动 1 道 —— 这是**翻面**的形状，不是**效应**的形状。\n\n"
        "⭐⭐ **`sk2_tc_no_tool` 这一族正是 §10.67 §2 说被污染的那一族**：实测 **«nt_a0»/«nt_n» → «nt_a1»/«nt_n»**。\n"
        "它**没有变差**，而且两端都在**地板**上（两臂都是 0 或 1 道）⇒ 这一族在这里**判不了**任何方向。\n"
        "⚠ 这**不是**「§10.67 §2 被推翻」：那一问在两处的 n 都是 «nt_n»，方向相反的两个 n=«nt_n» 读数\n"
        "**合起来仍然只是零信号**。本节能说的只有一条：**「前缀污染 no_tool」在出厂冻结件上没有复现**。\n\n"
        "### 5 · 与 §10.68 合起来：**两种位置、两个池，都是 +1**\n\n"
        "| 面 | 位置 | 处理题数 | v6 | v7 | 净差 | b | c | p |\n"
        "|---|---|---:|---:|---:|---:|---:|---:|---:|\n"
        "| `exam_v6→v7`（§10.68） | **后缀** | «ex_n» | «ex_a0» | «ex_a1» | +«ex_delta» | «ex_b» | «ex_c» | «ex_p» |\n"
        "| `contract_v6→v7`（本节） | **前缀** | «tr_n» | «tr_a0» | «tr_a1» | +«delta» | «tr_b» | «tr_c» | «p» |\n"
        "| **合并** | — | «pooled_n» | — | — | — | **«pooled_b»** | **«pooled_c»** | **«pooled_p»** |\n\n"
        "⇒ 两副独立的配对 A/B（不同池、不同位置、不同题族），**各自 +1**，合并后的不一致对是 "
        "«pooled_b»:«pooled_c» ⇒ **p = «pooled_p»**。\n"
        "⭐ 也就是说：**这 62 字的条款在两边都读不出效应**，与它在前面还是后面无关。\n"
        "⚠ ⛔ 不许反过来写成「位置无关已被证明」—— 本节只否证了「前缀有害」，"
        "**没有**检验「前缀 vs 后缀哪一个更好」（那需要同一批题、两种位置，本节没有）。\n\n"
        "### 6 · 作用域\n\n"
        "· 一池（`contract_v7` 288 道）· 一份题面生成器 · 一个老师（«model»）· 3 票 · max_tokens «budget»。\n"
        "· 处理组 v6 基线 = «tr_a0»/«tr_n» ≈ «trapct»% ⇒ 天花板不在，**但地板也可能在**：\n"
        "  见 §10.71 —— 这 «tr_n» 道里有 **20% 是跨臂常量**，本节的有效 n 小于 «tr_n»。\n"
        "· ⛔ 不外推到学生侧：本节**只跑老师**。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "harness": m["harness"], "runner": m["runner"], "model": m["model"],
        "budget": m["budget"], "votes": m["votes"],
        "n_tasks": m["n_tasks"], "n_clause": m["n_clause"], "n_plain": m["n_plain"],
        "tr_n": tr["n"], "tr_a0": tr["a0"], "tr_a1": tr["a1"], "tr_b": tr["b"], "tr_c": tr["c"],
        "tr_flip": tr["flip"], "delta": tr["delta"], "p": tr["p"],
        "trapct": "%.0f" % (100.0 * tr["a0"] / tr["n"]),
        "ct_n": ct["n"], "ct_a0": ct["a0"], "ct_a1": ct["a1"], "ct_b": ct["b"], "ct_c": ct["c"],
        "ct_flip": ct["flip"], "ct_delta": "%+d" % ct["delta"],
        "ct_upper": "%.2f" % m["ct_upper"],
        "nmover": len(m["movers"]), "movers": movers,
        "nt_a0": m["ntool"]["a0"], "nt_a1": m["ntool"]["a1"], "nt_n": m["ntool"]["n"],
        "ex_n": ex["n"], "ex_a0": ex["a0"], "ex_a1": ex["a1"], "ex_b": ex["b"], "ex_c": ex["c"],
        "ex_delta": ex["delta"], "ex_p": ex["p"],
        "pooled_n": ex["n"] + tr["n"], "pooled_b": m["pooled_b"], "pooled_c": m["pooled_c"],
        "pooled_p": m["pooled_p"],
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.70") for ln in t.split("\r\n")):
        print("✅ 已有 §10.70 ⇒ 幂等退出")
        return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>"))
        return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 ⇒ 一个字不写：%s" % e)
        return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留")
        return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.70")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处")
        return 2
    if (t.count("\n") - t.count("\r\n")) != (out.count("\n") - out.count("\r\n")):
        print("⛔ 闸⑥ 孤立 LF 变了")
        return 2
    b0, b1 = path.read_bytes(), out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符")
        return 2
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(b1)
    os.replace(tmp, path)
    print("→ 写入 §10.70：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if "--dry" in sys.argv:
        mm = measure()
        print(json.dumps({k: v for k, v in mm.items() if k not in ("fam",)}, ensure_ascii=False,
                         indent=2, default=str))
        print("\n--- BLOCK ---\n")
        print(block(mm, now))
        raise SystemExit(0)
    raise SystemExit(run(PAPER, now))
