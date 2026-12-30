# -*- coding: utf-8 -*-
"""P-2 · 单步拆解探针（I-D 给和问平均 / I-E 给表问和）—— 只读冻结面，⛔ 不改它。

预注册：`docs/research/marathon-20261103/PREREG-SINGLE-STEP-DIVIDE-20261107.md`
（判据、分母、阈值、2×2 识别规则全部写死在那份里；本件只执行。）

    python -X utf8 scripts/_s804_single_step_divide_20261107.py --selftest
    python -X utf8 scripts/_s804_single_step_divide_20261107.py --dry
    python -X utf8 scripts/_s804_single_step_divide_20261107.py --go --arm both --workers 8

⛔ 题只从冻结面**派生**（不改冻结件、不新增面、产物不进 `evals/frozen/`、永不进训练语料）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))

from run import SCORERS, build_prompt                            # noqa: E402
from _quiet_hours import gate, peak_now                          # noqa: E402
import mc4_compute_teacher_20261103 as TT                        # noqa: E402  ⭐ 同一条 API 通路

TASKS = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
OUT = REPO / "logs/tmp/_mc4/s804_single_step_divide_teacher.json"
OUT_TASKS = REPO / "logs/tmp/_mc4/s804_single_step_divide_tasks.jsonl"

Q_AVG = ("这 20 个交易日的**平均收盘价**是多少？\n"
         "公式：平均收盘价 = （20 个收盘价之和）÷ 20。保留 2 位小数（四舍五入）。")

# 预注册 §3（写死）
N_EXPECT = 121
T_MIN = 111          # 老师闸（≥111/121）
PASS_MIN = 61        # 单臂「过」
FAIL_MAX = 24        # 单臂「不过」

_D = Decimal


def q2(x) -> str:
    from decimal import ROUND_HALF_UP
    return str(_D(x).quantize(_D("0.01"), rounding=ROUND_HALF_UP))


def parse_closes(inp: str):
    """从**渲染后的题面字符串**里读收盘价（⛔ 不从 DB、⛔ 不从内存 float 列表）。"""
    out = []
    for m in re.finditer(r"^\| (\d{4}-\d{2}-\d{2}) \| ([-\d.]+) \| ([-\d.]+) \|$", inp, re.M):
        out.append(m.group(3))
    return out


def load_tasks():
    ts = [json.loads(x) for x in TASKS.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [t for t in ts if t["slots"]["agg"] == "avg_close"]


def derive(t: dict, arm: str) -> dict:
    """arm D：给和、问平均（隔离最后一步）；arm E：只给表、问和（隔离求和）。"""
    closes = parse_closes(t["input"])
    s = q2(sum(_D(c) for c in closes))
    base = t["input"]
    if base.count(Q_AVG) != 1:
        raise AssertionError("%s: 原问句出现 %d 次（≠1）" % (t["id"], base.count(Q_AVG)))
    if arm == "D":
        newq = ("这 20 个交易日的**收盘价之和**已给出：%s。\n"
                "请计算这 20 个交易日的**平均收盘价** = 和 ÷ 20。保留 2 位小数（四舍五入）。" % s)
        gold = t["criteria"]["fields"]["answer"]
        tid = "s804D_%s" % t["slots"]["code"]
    elif arm == "E":
        newq = ("这 20 个交易日的**收盘价之和**是多少？\n"
                "定义：和 = 20 个收盘价相加。保留 2 位小数。")
        gold = s
        tid = "s804E_%s" % t["slots"]["code"]
    else:
        raise ValueError(arm)
    inp = base.replace(Q_AVG, newq)
    return {"id": tid, "type": "extract", "input": inp,
            "criteria": {"fields": {"answer": gold}},
            "skeleton_id": "sk_compute_avg_close",
            "slots": {"code": t["slots"]["code"], "agg": "avg_close",
                      "asof": t["slots"]["asof"], "window": t["slots"]["window"],
                      "arm": arm, "sum": s}}


def arm_verdict(okn: int, n: int) -> str:
    if okn >= PASS_MIN:
        return "过"
    if okn <= FAIL_MAX:
        return "不过"
    return "不可判定"


def identify(d: str, e: str) -> str:
    """预注册 §1 订正节的 2×2（写死）。"""
    if "不可判定" in (d, e):
        return "不可判定（至少一臂落在 25–60 带内）"
    if d == "过" and e == "不过":
        return "H2 成立：断点在【求和】"
    if d == "不过" and e == "过":
        return "H2' 成立：断点在【最后一步】"
    if d == "过" and e == "过":
        return "两件都不是断点 ⇒ 原题面 0/121 的原因在别处（读表/选公式/契约）"
    return "双失败 ⇒ 算术整体不过关，本探针分不开求和与除法"


# ─────────────────────────── 自证 ───────────────────────────
def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-56s got=%-14s want=%-14s %s"
              % (name, str(got)[:14], str(want)[:14], "OK" if ok else "⛔FAIL"))

    ts = load_tasks()
    print("── 1. 分母")
    chk("avg_close 题数", len(ts), N_EXPECT)
    chk("全部是同面同窗口", {(t["slots"]["asof"], t["slots"]["window"]) for t in ts},
        {("2026-10-23", 20)})

    print("── 2. 从**渲染后的题面**读数：每题必须恰好 20 个收盘价")
    chk("每题行数集合", sorted({len(parse_closes(t["input"])) for t in ts}), [20])

    print("── 3. ⭐ 复现闸：q2(Σ/20) == 冻结金标（必须 121/121）")
    hit = 0
    for t in ts:
        closes = parse_closes(t["input"])
        if q2(sum(_D(c) for c in closes) / _D(20)) == t["criteria"]["fields"]["answer"]:
            hit += 1
    chk("复现", "%d/%d" % (hit, len(ts)), "%d/%d" % (N_EXPECT, N_EXPECT))

    print("── 4. 已知坏样本：把和改一个数字，复现闸必须红")
    t0 = ts[0]
    c0 = parse_closes(t0["input"])
    s0 = sum(_D(c) for c in c0)
    # ⚠ 实测：Σ 只加 0.01 ⇒ 平均只变 0.0005 ⇒ 被四舍五入吃掉，**闸不会红**。
    #   ⇒ 复现闸在「和」上的**分辨率是 0.20**（0.20/20 = 0.01，刚好挪动一位）。
    #   ⇒ 已知坏样本必须用 ≥0.20 的扰动，否则这条检查是**恒真**的（准则 10）。
    chk("Σ 加 0.01 时闸**不**红（记录分辨率，不是缺陷）",
        q2((s0 + _D("0.01")) / _D(20)) == t0["criteria"]["fields"]["answer"], True)
    chk("Σ 改 +0.20 后复现闸红",
        q2((s0 + _D("0.20")) / _D(20)) == t0["criteria"]["fields"]["answer"], False)
    chk("Σ/20 未舍入 ≠ 金标（证明闸不是恒真）",
        str(s0 / _D(20)) == t0["criteria"]["fields"]["answer"], False)

    print("── 5. 两臂产物：问句替换唯一、表原样、I-E 金标 == I-D 的 SUM")
    for arm in ("D", "E"):
        ds = [derive(t, arm) for t in ts]
        chk("arm %s 题数" % arm, len(ds), N_EXPECT)
        chk("arm %s 原问句已消失" % arm,
            all(Q_AVG not in x["input"] for x in ds), True)
        # 表 = 表头 1 行 + 20 数据行 ⇒ "\n| " 计数 21（⛔ 不是 20）
        chk("arm %s 表行数仍 21(=表头+20)" % arm,
            sorted({x["input"].count("\n| ") for x in ds}), [21])
        chk("arm %s id 唯一" % arm, len({x["id"] for x in ds}), len(ds))
        chk("arm %s 金标自评全绿" % arm,
            sum(SCORERS["extract"]({"fields": {"answer": x["criteria"]["fields"]["answer"]}},
                                   x["criteria"])[0] for x in ds), N_EXPECT)
        if arm == "D":
            chk("arm D 题面里出现 '之和已给出'", all("收盘价之和**已给出" in x["input"] for x in ds), True)
        else:
            chk("arm E 题面里**不**出现 '已给出'", any("已给出" in x["input"] for x in ds), False)
    dmap = {x["slots"]["code"]: x for x in (derive(t, "D") for t in ts)}
    emap = {x["slots"]["code"]: x for x in (derive(t, "E") for t in ts)}
    chk("I-E 金标 == I-D 的 SUM（同一次 Decimal 求和）",
        sum(1 for k in dmap if emap[k]["criteria"]["fields"]["answer"] == dmap[k]["slots"]["sum"]),
        N_EXPECT)

    print("── 6. 判分器两个方向都红")
    chk("接受正确", SCORERS["extract"]({"fields": {"answer": "11.40"}},
                                       {"fields": {"answer": "11.40"}})[0], True)
    chk("拒绝差 0.01", SCORERS["extract"]({"fields": {"answer": "11.41"}},
                                          {"fields": {"answer": "11.40"}})[0], False)
    chk("拒绝多余字段", SCORERS["extract"]({"fields": {"answer": "11.40", "z": 1}},
                                           {"fields": {"answer": "11.40"}})[0], False)

    print("── 7. 阈值与 2×2：双侧夹逼 + 四种组合全覆盖")
    for n_ok, want in [(121, "过"), (61, "过"), (60, "不可判定"), (25, "不可判定"),
                       (24, "不过"), (0, "不过")]:
        chk("arm_verdict(%d/121)" % n_ok, arm_verdict(n_ok, 121), want)
    for d, e, want in [("过", "不过", "H2 成立：断点在【求和】"),
                       ("不过", "过", "H2' 成立：断点在【最后一步】"),
                       ("过", "过", "两件都不是断点 ⇒ 原题面 0/121 的原因在别处（读表/选公式/契约）"),
                       ("不过", "不过", "双失败 ⇒ 算术整体不过关，本探针分不开求和与除法")]:
        chk("identify(%s,%s)" % (d, e), identify(d, e), want)
    chk("identify 带「不可判定」必须传播",
        identify("过", "不可判定").startswith("不可判定"), True)

    print("── 8. 产物不落进冻结面")
    chk("OUT 不在 evals/frozen", "evals/frozen" in str(OUT), False)
    chk("OUT_TASKS 不在 evals/frozen", "evals/frozen" in str(OUT_TASKS), False)

    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


# ─────────────────────────── 主流程 ───────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--arm", choices=["D", "E", "both"], default="both")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    ts = load_tasks()
    arms = ["D", "E"] if a.arm == "both" else [a.arm]
    tasks = []
    for arm in arms:
        tasks.extend(derive(t, arm) for t in ts)

    # 复现闸（每次运行都跑，⛔ 不信上一次的结果）
    hit = sum(1 for t in ts
              if q2(sum(_D(c) for c in parse_closes(t["input"])) / _D(20))
              == t["criteria"]["fields"]["answer"])
    print("复现闸 q2(Σ/20) == 冻结金标：%d/%d" % (hit, len(ts)))
    if hit != len(ts):
        print("⛔ 复现闸红 ⇒ 中止，⛔ 不出任何判决")
        return 3
    print("题数 = %d（臂 %s）" % (len(tasks), ",".join(arms)))

    OUT_TASKS.parent.mkdir(parents=True, exist_ok=True)
    OUT_TASKS.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n",
                         encoding="utf-8")
    print("→", OUT_TASKS)
    if a.dry or not a.go:
        print("（--dry / 未给 --go ⇒ 不调 API）")
        return 0

    key = TT._key()
    print("key_len =", len(key), " (⛔ 不打印值)")
    if not key:
        return 2
    pk = peak_now()
    print("peak_now =", pk)
    if gate(allow_peak=False, calls=len(tasks), who="s804_single_step") is not None:
        print("⛔ 静默时段闸拒绝 —— 不跑")
        return 2

    def one(t):
        r = TT.one(t, key)
        raw = r.get("raw") or ""
        r["text_before_json"] = bool(raw.find("{") > 0)
        r["arm"] = t["slots"]["arm"]
        r["sum"] = t["slots"]["sum"]
        # 预注册 §3.2 副读数（⛔ 不参与主判）
        ans = r.get("answer")
        r["copied_sum"] = (str(ans).strip() == t["slots"]["sum"])
        try:
            unrounded = _D(str(t["slots"]["sum"])) / _D(20)
            r["unrounded_echo"] = (str(ans).strip() == str(unrounded))
        except Exception:                                    # noqa: BLE001
            r["unrounded_echo"] = False
        return r

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(one, tasks))

    cells = {}
    for r in recs:
        d = cells.setdefault(r["arm"], [0, 0])
        d[0] += 1
        d[1] += 1 if r.get("ok") is True else 0
    print("\n══ 三臂读数（分母各自 121）══")
    for arm in arms:
        c, o = cells.get(arm, [0, 0])
        print("arm %s  老师 %3d/%3d = %6.2f%%  ⇒ %s（闸 ≥%d）"
              % (arm, o, c, 100 * o / max(c, 1), "绿" if o >= T_MIN else "⛔红", T_MIN))

    verdict_map = {arm: arm_verdict(cells.get(arm, [0, 0])[1], cells.get(arm, [0, 0])[0])
                   for arm in arms}
    print("单臂判定：", verdict_map)
    if len(arms) == 2:
        print("⭐ 2×2 结论：", identify(verdict_map["D"], verdict_map["E"]))

    for arm in arms:
        sub = [r for r in recs if r["arm"] == arm]
        print("\n── arm %s 副读数 ──" % arm)
        print("  抄和(=SUM) %d · 未舍入回显 %d · JSON 前有文本 %d/%d"
              % (sum(r["copied_sum"] for r in sub), sum(r["unrounded_echo"] for r in sub),
                 sum(r["text_before_json"] for r in sub), len(sub)))
        toks = sorted((r.get("completion_tokens") or 0) for r in sub)
        print("  completion 中位数 %d · 均值 %.0f"
              % (toks[len(toks) // 2], sum(toks) / max(len(toks), 1)))

    gate_green = all(cells.get(arm, [0, 0])[1] >= T_MIN for arm in arms)
    out = {"meta": {"probe": "s804_single_step_divide", "model": TT.MODEL,
                    "max_tokens": TT.MAXTOK, "temperature": 0.0, "n": len(recs),
                    "arms": arms, "n_per_arm": len(ts), "peak_now": pk, "gated": True,
                    "reproduction_gate": "%d/%d" % (hit, len(ts)),
                    "teacher_gate": {"min": T_MIN, "green": gate_green},
                    "prereg": "docs/research/marathon-20261103/"
                              "PREREG-SINGLE-STEP-DIVIDE-20261107.md"},
           "cells": {k: {"ok": v[1], "n": v[0], "verdict": arm_verdict(v[1], v[0])}
                     for k, v in cells.items()},
           "identification": identify(verdict_map["D"], verdict_map["E"])
                             if len(arms) == 2 else None,
           "recs": recs}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("\n→", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
