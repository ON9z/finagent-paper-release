# -*- coding: utf-8 -*-
"""Z184 · 写 §10.61：**唯一一条训过的 rationale 臂，训练目标里有 255 条错答案**（官方判分器 0/255）。

## 怎么走到的（记下来，因为中途差点写反）
最初的说法是「这份 957 条语料**从没被训练过**」——**那是错的**（准则 2：转述必须复算）。
实测：2026-10-20 训过一条 `arms_L0_rat`，语料 = `arms_L0_rat/`（sha256 与 `TRAIN_MANIFEST` 逐字节相等），
**1212 行全进去了**，其中 957 行带 `{answer, reasoning}`，**255 行只带纯答案**。
而这 255 条用官方 `SCORERS` 重判：**0 条通过**（本件现算）。
⇒ 那条臂的负结果（exam_v3 274/390 vs 同 seed 基线 304/390）**被污染混淆**，
而**干净的 957 条**从没单独训过。

## 闸
① 语料的 sha256 == `TRAIN_MANIFEST.corpus_sha256`（⛔ 不靠目录名认亲）
② 957 保留行官方自评 == 957 · 255 剔除行官方自评 == 0（两个方向都成立）
③ 255 条**确实在**那条臂的 `y_hard` 里（否则「被污染」不成立）
④ 两条臂除目标外同配方：同 seed · 同 n_train · 同 steps · 同评测集 · 同 max_new
⑤ 与 exam_v4/v5 的 prompt 逐字交集 == 0
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
RAT = M / "rationale_distill_full.jsonl"
ARM = M / "arms_L0_rat"
MAN = M / "_arms_7b" / "arms_L0_rat" / "s20261019" / "TRAIN_MANIFEST.json"
MAN0 = M / "_arms_7b" / "arms_L0" / "s20261019" / "TRAIN_MANIFEST.json"
RUN_RAT = M / "_ruler_runs" / "s20261019_v3exam_arms_L0_rat.json"
RUN_L0 = M / "_ruler_runs" / "s20261019_v3exam_arms_L0.json"
HEAD = ("## §10.61 唯一一条训过的 `rationale` 臂：训练目标里 **255 条错答案**（官方判分器 **0/255** 通过）"
        " —— 它的负结果被污染混淆")
LAST = ("**实测时刻**：2026-11-03 19:06。")   # 2026-11-03 19:2x 从论文【末行实测】读的，⛔ 不按上一节开写时的时刻猜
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
    assert not TOK.findall(out), TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def _scorer():
    sys.path.insert(0, str(REPO / "evals"))
    import run as RUN
    return RUN


def measure() -> dict:
    RUN = _scorer()
    rows = [json.loads(x) for x in RAT.read_text(encoding="utf-8").splitlines() if x.strip()]
    want = {r["id"] for r in rows}
    pool = {}
    for p in list(M.glob("**/tasks.jsonl")) + list((REPO / "evals" / "frozen").glob("**/tasks.jsonl")):
        try:
            ts = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        except (OSError, ValueError):
            continue
        if not any(t.get("id") in want for t in ts):
            continue
        for t in ts:
            if t.get("id") in want:
                pool.setdefault(RUN.build_prompt(t), t)
    assert all(r["prompt"] in pool for r in rows), "配对不全"

    def score(rs):
        ok = 0
        bad = collections.Counter()
        for r in rs:
            t = pool[r["prompt"]]
            if not isinstance(r["answer"], dict):
                bad["无答案"] += 1
                continue
            g, why = RUN.SCORERS[t["type"]](r["answer"], t["criteria"])
            if g:
                ok += 1
            else:
                bad[str(why)[:26]] += 1
        return ok, bad

    kept = [r for r in rows if r.get("answer_ok") and r.get("keep")]
    rej = [r for r in rows if not (r.get("answer_ok") and r.get("keep"))]
    ok_k, _ = score(kept)
    ok_r, bad_r = score(rej)

    arm = {o["id"]: o for o in
           (json.loads(x) for x in (ARM / "y_hard.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())}
    rej_in = sum(1 for r in rej if r["id"] in arm)
    rej_plain = sum(1 for r in rej
                    if isinstance(arm.get(r["id"], {}).get("y_hard"), dict)
                    and "reasoning" not in arm[r["id"]]["y_hard"])

    man = json.loads(MAN.read_text(encoding="utf-8"))
    man0 = json.loads(MAN0.read_text(encoding="utf-8"))
    sha_ok = all(hashlib.sha256((ARM / f).read_bytes()).hexdigest() == h
                 for f, h in man["corpus_sha256"].items() if (ARM / f).is_file())

    def run_of(p):
        d = json.loads(p.read_text(encoding="utf-8"))
        rows_ = list(d["detailed"].values())[0]
        return {"ok": sum(1 for r in rows_ if r.get("ok")), "n": len(rows_),
                "corpus": d.get("corpus"), "max_new": d.get("max_new_tokens"),
                "decoding": d.get("decoding")}

    r_rat, r_l0 = run_of(RUN_RAT), run_of(RUN_L0)

    kp = {r["prompt"] for r in kept}
    leak = {}
    for name in ("mc4_exam_v4", "mc4_exam_v5"):
        f = REPO / "evals" / "frozen" / name / "tasks.jsonl"
        ps = {RUN.build_prompt(t) for t in
              (json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip())}
        leak[name] = (len(ps), len(ps & kp))

    return {"n": len(rows), "kept": len(kept), "rej": len(rej),
            "ok_k": ok_k, "ok_r": ok_r, "bad_r": bad_r.most_common(3),
            "rej_in": rej_in, "rej_plain": rej_plain, "sha_ok": sha_ok,
            "n_train": man.get("n_train"), "n_train0": man0.get("n_train"),
            "seed": (man.get("config") or {}).get("seed"), "seed0": (man0.get("config") or {}).get("seed"),
            "steps": man.get("total_opt_steps"), "steps0": man0.get("total_opt_steps"),
            "r_rat": r_rat, "r_l0": r_l0, "leak": leak}


def block(m: dict, now: str) -> str:
    assert m["kept"] == 957 and m["rej"] == 255, (m["kept"], m["rej"])
    assert m["ok_k"] == 957, "957 条里有 %d 条判分器不通过 ⇒ 前提不成立" % (957 - m["ok_k"])
    assert m["ok_r"] == 0, "255 条里有 %d 条其实是对的 ⇒ 「全错」不成立" % m["ok_r"]
    assert m["rej_in"] == 255 and m["rej_plain"] == 255, (
        "255 条在臂里只找到 %d（其中纯答案 %d）⇒ 「被污染」不成立" % (m["rej_in"], m["rej_plain"]))
    assert m["sha_ok"], "语料 sha256 与 TRAIN_MANIFEST 不符 ⇒ 认错语料了"
    a, b = m["r_rat"], m["r_l0"]
    assert (m["seed"], m["n_train"], m["steps"]) == (m["seed0"], m["n_train0"], m["steps0"]), (
        "两臂配方不同：%s vs %s" % ((m["seed"], m["n_train"], m["steps"]), (m["seed0"], m["n_train0"], m["steps0"])))
    assert a["corpus"] == b["corpus"] and a["max_new"] == b["max_new"] and a["decoding"] == b["decoding"], (
        "评测条件不同：%s vs %s" % (a, b))
    assert all(v[1] == 0 for v in m["leak"].values()), "与评测集题面重合：%s" % m["leak"]

    tpl = (
        "\n" + HEAD + "\n\n"
        "**先纠正我自己一条记错的结论**：这份语料**不是**「从没训练过」。2026-10-20 训过一条 `arms_L0_rat`，"
        "而它的语料 `«armdir»/` 的 `y_hard.jsonl` **sha256 与 `TRAIN_MANIFEST.corpus_sha256` 逐字节相等**"
        "（本件断言过）—— 所以下面这些不是「也许」，是**那条臂真的吃进去的东西**。\n\n"
        "### 一、语料自己分两半，而且分得很干净\n\n"
        "| 子集 | 行数 | 官方 `SCORERS` 自评 | 在训练目标里 |\n|---|---:|---:|---|\n"
        "| `answer_ok ∧ keep` | «kept» | **«okk»/«kept»** | 带 `{answer, reasoning}` |\n"
        "| 其余（判错/无答案） | «rej» | **«okr»/«rej»** | **纯答案**（无 reasoning） |\n\n"
        "⚠ 「其余」那 255 条最集中的失败是 «badr»。\n"
        "⭐ 两个方向都成立：保留的全部判过、剔除的**一条都判不过** —— 不是「差不多」，是**全错**。\n\n"
        "### 二、那条臂把 255 条全吃进去了\n\n"
        "`n_train = «ntr»`（语料 1212 行**一行没少**），其中 **«rejin»/255** 条剔除行在 `y_hard` 里，且 **«rejplain»/255** 条"
        "只剩纯答案（没有 `reasoning`）⇒ 它们**没有被过滤掉**，只是**丢了过程、留下了错答案**。\n\n"
        "### 三、负结果 = 304 vs 274，但**不能归给「reasoning 有害」**\n\n"
        "| 臂 | 训练目标 | n_train | steps | seed | exam_v3 |\n|---|---|---:|---:|---:|---:|\n"
        "| `arms_L0`（纯答案） | 答案 | «ntr0» | «st0» | «sd0» | **«l0ok»/«l0n»** |\n"
        "| `arms_L0_rat` | 答案 + 过程 | «ntr» | «st» | «sd» | **«raok»/«ran»** |\n\n"
        "两臂**除目标外同配方**（同 seed · 同 n_train · 同 steps · 同评测集 `«corp»` · 同 max_new «mn» · 同 «dec»，"
        "本件断言过）。差 = **«diff» 道**。\n"
        "⚠ **但这条差被 255 条错目标（«rej»/«ntr» = «pct»）混淆** ⇒ "
        "⛔ **不许**把它读成「过程监督降低能力」。它只说明：**这一臂的配方把 21% 的错误答案当成了金标。**\n\n"
        "### 四、干净的那一半从没单独训过，而且它可以被干净地评测\n\n"
        "«kept» 条与 `mc4_exam_v4`（«v4n» 题）/`mc4_exam_v5`（«v5n» 题）的 **prompt 逐字交集都是 0**"
        "（本件断言过）⇒ 拿它们训练出来的臂，可以在那两把冻结尺上**不泄漏地**量。\n"
        "⚠ 本节⛔ 不预测那条臂会涨还是会跌 —— 它没跑过，任何方向的话都是编的。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "armdir": "arms_L0_rat", "kept": m["kept"], "okk": m["ok_k"], "rej": m["rej"], "okr": m["ok_r"],
        "badr": "；".join("`%s` ×%d" % (k, v) for k, v in m["bad_r"]),
        "ntr": m["n_train"], "rejin": m["rej_in"], "rejplain": m["rej_plain"],
        "ntr0": m["n_train0"], "st": m["steps"], "st0": m["steps0"], "sd": m["seed"], "sd0": m["seed0"],
        "l0ok": m["r_l0"]["ok"], "l0n": m["r_l0"]["n"],
        "raok": m["r_rat"]["ok"], "ran": m["r_rat"]["n"],
        "diff": m["r_rat"]["ok"] - m["r_l0"]["ok"],
        "pct": "%.1f%%" % (100.0 * m["rej"] / m["n_train"]),
        "corp": m["r_rat"]["corpus"], "mn": m["r_rat"]["max_new"], "dec": m["r_rat"]["decoding"],
        "v4n": m["leak"]["mc4_exam_v4"][0], "v5n": m["leak"]["mc4_exam_v5"][0], "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.61") for ln in t.split("\r\n")):
        print("✅ 已有 §10.61 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸⑥ 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.61")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑥ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.61：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        b = block(mm, "2026-11-03 19:20")
        print("块 %d B · 占位符 %d" % (len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
