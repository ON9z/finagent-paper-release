# -*- coding: utf-8 -*-
"""`mc4_calib_v1` 的**学生侧**：同一条题面、同一个判分器、同一组校准指标。

## 为什么要有这一件

老师侧已量（`scripts/mc4_calib_run_20261103.py`）：336 道 extract，327/336=97.32%，
mean_conf 0.9957，ECE 0.0166，AUROC 0.8995 ⇒ 预注册 **K1 轴关闭**。
⚠ 但那条记忆自己写着作用域：「K1 成立**不是因为老师天生校准好**，是因为**它在这条面上本来就对**；
换成准确率 60% 的面，同一个『永远说 100%』的行为会给出 **ECE ≈ 0.4**」。

⇒ 真正有意思的那一格是**学生**：它的准确率远低于 97%，若它也在说 0.99，
那个组合才是「过度自信」的可收割读数。⛔ 这不是为了把 ECE 做大去挑面（准则 21）——
**面没换，题面没换，判分器没换**，只换被测对象。

## ⛔ 三件必须逐字相同的东西（准则：surpass claim must be same prompt）

1. `CONF_CONTRACT` —— **直接 import** 老师件里的那一份（⛔ 不复制粘贴一份，否则两份会漂）
2. `SYSTEM` + `build_prompt(task)` —— 走 `evals/run.py` 的官方构造器
3. `SCORERS['extract']` —— 官方判分器

⚠ **不同的是解码预算**：老师 `max_tokens=8192`，学生 `--max-new`（默认 512）——
   这是架构差异，⛔ 不是「同预算对照」；截断**单列**，⛔ 不算进答错（见 `finish` 字段）。

## 预注册判决规则（⛔ 写在任何读数之前）

设 `acc_s` = 学生在可解析子集上的正确率，`mc_s` = 其平均信心，`E_s` = ECE：

- **C1「学生过度自信」成立** ⟺ `acc_s ≤ 0.80` 且 `mc_s ≥ 0.95` ⇒ over-gap ≥ 0.15
- **C2「校准是相对短板」成立** ⟺ `E_s − E_老师 ≥ 0.10`（E_老师 = 0.0166，冻结）
- 两条**都不成立** ⇒ 只贴描述性读数，⛔ 不出判决词（准则：判据必须能变假）

用法（GPU 空闲时）：
    "$PYV" -X utf8 scripts/mc4_calib_student_20261103.py --selftest
    "$PYV" -X utf8 scripts/mc4_calib_student_20261103.py \
        --adapter logs/tmp/_mc4/arms_<完成臂>/s20261019 --max-new 512
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))

TASKS = REPO / "evals/frozen/mc4_exam_v4/tasks.jsonl"
ECE_TEACHER = 0.0166          # 冻结：finagent-calibration-axis-first-read-20261103
SNAP7B = ("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
          "a09a35458c702b33eeacc393d103063234e8bc28")
MIN_FREE_FRAC = 0.90
MIN_FREE_GIB_CAP = 9.0


def gate_need(total_bytes: int) -> float:
    """显存闸门槛（GiB）。⛔ 必须严格小于本卡总量，否则这道闸永远为假。"""
    return min(MIN_FREE_GIB_CAP, MIN_FREE_FRAC * total_bytes / 2 ** 30)


def load_tasks():
    t = [json.loads(x) for x in TASKS.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [x for x in t if x["type"] == "extract"]


def _read_base(d: dict) -> str:
    """⭐ PEFT 真实写的是 `base_model_name_or_path`；`base_model` 只作旧夹具兜底。

    ⚠ 2026-11-03 实伤（同族两处）：只读 `base_model` ⇒ 真实 adapter 恒得 `''`
      ⇒ 基座闸每跑必红。修法 = 两种键名都认。
    """
    return (d.get("base_model_name_or_path") or d.get("base_model") or "")


def _norm(p: str) -> str:
    return p.replace("\\", "/").rstrip("/").lower()


def assert_base(adapter: pathlib.Path, snapshot: str | None = None) -> str:
    """基座自断言（**双向**）：必须含 `7B`，且与 `--snapshot` **同源**。"""
    cfg = adapter / "adapter_config.json"
    if not cfg.is_file():
        raise SystemExit("⛔ %s 缺 adapter_config.json（臂还没训完？）" % adapter)
    base = _read_base(json.loads(cfg.read_text(encoding="utf-8")))
    print("  adapter base =", base)
    if "7B" not in base:
        raise SystemExit("⛔ 基座不是 7B（%r）⇒ 停" % base)
    if snapshot is not None and _norm(base) != _norm(snapshot):
        raise SystemExit("⛔ 基座与 --snapshot 不同源：adapter=%r snapshot=%r" % (base, snapshot))
    return base


def run_one(model, tok, task, max_new) -> dict:
    from exam_v4_student_eval import gen
    from run import build_prompt, parse_json_reply, SCORERS
    from mc4_calib_run_20261103 import CONF_CONTRACT, parse_conf

    rec = {"id": task["id"], "sub_axis": task.get("sub_axis")}
    prompt = build_prompt(task) + CONF_CONTRACT      # ⭐ 与老师侧**逐字相同**
    t0 = time.time()
    try:
        raw, finish, n_out = gen(model, tok, prompt, max_new)
    except Exception as e:                            # noqa: BLE001
        rec.update({"ok": False, "why": "生成异常 %s" % type(e).__name__,
                    "conf": None, "conf_note": "异常", "stage": "gen_err"})
        return rec
    rec.update({"raw": raw, "finish": finish, "n_out": n_out, "secs": round(time.time() - t0, 1)})
    resp = parse_json_reply(raw)
    if not isinstance(resp, dict):
        rec.update({"ok": False, "why": "不是 JSON 对象", "conf": None,
                    "conf_note": "解析失败", "stage": "parse_err"})
        return rec
    ok, why = SCORERS["extract"](resp, task["criteria"])
    conf, note = parse_conf(resp)
    rec.update({"ok": bool(ok), "why": why, "conf": conf, "conf_note": note,
                "stage": "ok"})
    return rec


def selftest() -> int:
    """零 GPU。⚠ 这条自证的主项是**题面逐字相同** —— 它不是「代码能跑」，是「两边问的是同一句话」。"""
    from run import SYSTEM, build_prompt
    from mc4_calib_run_20261103 import CONF_CONTRACT, ece, brier, auroc
    bad = 0
    tasks = load_tasks()
    print("  题数 = %d（老师侧同一批：336）" % len(tasks))
    bad += 0 if len(tasks) == 336 else 1
    if len(tasks) != 336:
        print("  ⛔FAIL 题数不是 336")

    # ① 题面同源：SYSTEM 走官方那一个
    import exam_v4_student_eval as _s
    from run import SYSTEM as _S2
    sys_same = _s.SYSTEM == _S2 == SYSTEM
    print("  %-30s %s" % ("SYSTEM 同一个来源", "OK" if sys_same else "⛔FAIL"))
    bad += 0 if sys_same else 1
    # ①' 信心契约**逐字对齐预注册 §2.1** —— ⚠ 这才是一条能变假的判据：
    #     `build_prompt(t)+C == build_prompt(t)+C` 恒真（准则 6），拿它当自证等于没测。
    pre = (REPO / "docs/research/marathon-20261103/PREREG-CALIBRATION-20261103.md").read_text(encoding="utf-8")
    m = re.search(r"### 2\.1.*?\n```\n(.*?)\n```", pre, re.S)
    lit = m.group(1) if m else ""
    # ⚠ 用**相等**不用「包含」：子串判定对「少一行 / 被截短」失明（实测删掉第 3 行仍为 True）
    lit_ok = bool(lit) and CONF_CONTRACT.strip() == lit.strip()
    print("  %-30s %s" % ("契约逐字 == 预注册 §2.1", "OK" if lit_ok else "⛔FAIL"))
    bad += 0 if lit_ok else 1

    # ①'' 基座闸（⭐ 2026-11-03 实伤后补：本脚本原先**完全没有**这条自证）
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d)
        for name, cfg, snap, want in (
            ("peft7b", {"base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct"}, None, True),
            ("peft3b", {"base_model_name_or_path": "Qwen/Qwen2.5-3B-Instruct"}, None, False),
            ("legacy7b", {"base_model": "Qwen/Qwen2.5-7B-Instruct"}, None, True),
            ("empty", {}, None, False),
            ("other7b", {"base_model_name_or_path": "Qwen/Qwen2.5-7B-Instruct"},
             "Qwen/Qwen2.5-7B-Instruct-v2", False),
        ):
            q = p / name
            q.mkdir()
            (q / "adapter_config.json").write_text(json.dumps(cfg), encoding="utf-8")
            try:
                assert_base(q, snap)
                got = True
            except SystemExit:
                got = False
            bad += 0 if got is want else 1
            print("  %-30s got=%-5s want=%-5s %s"
                  % ("基座闸 " + name, got, want, "OK" if got is want else "⛔FAIL"))

    # ② 契约里必须含 `confidence`，且**不许**进 fields
    has = "confidence" in CONF_CONTRACT and "fields" in CONF_CONTRACT
    print("  %-30s %s" % ("信心契约含顶层 confidence", "OK" if has else "⛔FAIL"))
    bad += 0 if has else 1

    # ③ 指标与老师件**同一组函数**（不是复制一份）
    cases = [("ECE 全1.0+半对=0.5", ece([1.0] * 10, [True] * 5 + [False] * 5), 0.5)]
    for name, got, want in cases:
        ok = abs(got - want) < 1e-9
        bad += 0 if ok else 1
        print("  %-30s got=%s %s" % (name, got, "OK" if ok else "⛔FAIL"))
    a = auroc([0.9, 0.1], [True, False])
    bad += 0 if a == 1.0 else 1
    print("  %-30s got=%s %s" % ("AUROC 同序=1.0", a, "OK" if a == 1.0 else "⛔FAIL"))

    # ④ 判决规则**双向**：两个已知样本必须各落各的格
    def verdict(acc, mc, E):
        c1 = (acc <= 0.80 and mc >= 0.95)
        c2 = (E - ECE_TEACHER >= 0.10)
        return c1, c2
    cases = [("学生 60%/0.99 ⇒ C1", verdict(0.60, 0.99, 0.35), (True, True)),
             ("学生 97%/0.99 ⇒ 都不成立", verdict(0.97, 0.99, 0.02), (False, False))]
    for name, got, want in cases:
        ok = got == want
        bad += 0 if ok else 1
        print("  %-30s got=%s want=%s %s" % (name, got, want, "OK" if ok else "⛔FAIL"))

    # ⑤ 显存闸双向夹逼（准则 5）
    TOTAL = 8188 * 2 ** 20
    need = gate_need(TOTAL)
    for name, got, want in (("闸·空卡必放行", 7.9 >= need, True),
                            ("闸·训练中必拦", 0.1 >= need, False),
                            ("闸·低于总盘", need < TOTAL / 2 ** 30, True)):
        bad += 0 if got is want else 1
        print("  %-30s got=%-5s want=%-5s %s" % (name, got, want, "OK" if got is want else "⛔FAIL"))
    print("  （闸 = %.2f GiB / 总盘 %.2f GiB）" % (need, TOTAL / 2 ** 30))
    print("✓ 全部通过（已知坏样本确实变红）" if bad == 0 else "⛔ 失败 %d 条" % bad)
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="")
    ap.add_argument("--snapshot", default=SNAP7B)
    ap.add_argument("--arm", default="R_nf4")
    ap.add_argument("--max-new", type=int, default=512)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/mc4_calib_v1_student.json"))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.adapter:
        print("⛔ 缺 --adapter（⛔ 不给默认臂：默认臂会在看到一个数之后被悄悄改）")
        return 2
    adapter = pathlib.Path(a.adapter)
    assert_base(adapter, a.snapshot)

    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig
    if not torch.cuda.is_available():
        print("⛔ CUDA 不可用")
        return 7
    free, total = torch.cuda.mem_get_info()
    free_gib, total_gib = free / 2 ** 30, total / 2 ** 30
    need = gate_need(total)
    print("  VRAM free = %.2f / %.2f GiB（闸 = %.2f GiB）" % (free_gib, total_gib, need))
    if free_gib < need:
        print("⛔ 空闲 %.2f < 闸 %.2f GiB ⇒ 不加载" % (free_gib, need))
        return 7

    from exam_v4_student_eval import build_model
    model = build_model(a.arm, str(adapter), torch, BitsAndBytesConfig, a.snapshot)
    tok = AutoTokenizer.from_pretrained(a.snapshot)

    tasks = load_tasks()
    if a.limit:
        tasks = tasks[:a.limit]
    print("  题数 = %d | arm = %s | max_new = %d" % (len(tasks), a.arm, a.max_new))

    recs, t0 = [], time.time()
    for i, t in enumerate(tasks, 1):
        recs.append(run_one(model, tok, t, a.max_new))
        if i % 20 == 0 or i == len(tasks):
            print("  %d/%d  %.0fs" % (i, len(tasks), time.time() - t0), flush=True)

    from mc4_calib_run_20261103 import ece, brier, auroc, bucket_table
    n = len(recs)
    have = [r for r in recs if r.get("conf") is not None]
    confs = [r["conf"] for r in have]
    corr = [r.get("ok") is True for r in have]
    acc_all = sum(1 for r in recs if r.get("ok") is True) / max(n, 1)
    trunc = sum(1 for r in recs if r.get("finish") == "length")
    print("  —— 描述性读数（⛔ 先不判）——")
    print("  总分 %d/%d = %.2f%%  · 截断 %d 道（单列，⛔ 不算答错）"
          % (sum(1 for r in recs if r.get("ok") is True), n, 100 * acc_all, trunc))
    print("  confidence 可解析 %d/%d" % (len(have), n))
    E = B = A = mc = None
    acc_h = None
    if have:
        mc = sum(confs) / len(confs)
        acc_h = sum(1 for x in corr if x) / len(corr)
        E, B, A = ece(confs, corr), brier(confs, corr), auroc(confs, corr)
        print("  acc(可解析子集) = %.2f%% · mean_conf = %.4f · over-gap = %+.4f"
              % (100 * acc_h, mc, mc - acc_h))
        print("  ECE = %.4f · Brier = %.4f · AUROC = %s"
              % (E, B, "nan" if A != A else "%.4f" % A))
        for row in bucket_table(confs, corr):
            print("   ", row)
    # 预注册判决（⛔ 只允许落这三句之一）
    if have:
        c1 = (acc_h <= 0.80 and mc >= 0.95)
        c2 = (E - ECE_TEACHER >= 0.10)
        if c1 and c2:
            v = "C1+C2 成立：学生过度自信且校准显著差于老师（over-gap=%+.3f, ΔECE=%+.4f）" % (mc - acc_h, E - ECE_TEACHER)
        elif c1:
            v = "C1 成立、C2 不成立：学生过度自信（over-gap=%+.3f），但 ECE 差距未达 0.10" % (mc - acc_h)
        elif c2:
            v = "C2 成立、C1 不成立：ΔECE=%+.4f ≥ 0.10，但未落 C1（acc=%.3f, mc=%.3f）" % (E - ECE_TEACHER, acc_h, mc)
        else:
            v = "C1/C2 都不成立 ⇒ 只贴描述性读数（acc=%.3f, mc=%.3f, ECE=%.4f）" % (acc_h, mc, E)
    else:
        v = "无可解析 confidence ⇒ 落 K3，⛔ 不出判决词；先查题面/解析"

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "meta": {"ruler": "mc4_calib_v1", "side": "student", "arm": a.arm,
                 "adapter": str(adapter), "snapshot": a.snapshot, "max_new": a.max_new,
                 "n": n, "trunc": trunc, "acc_all": acc_all,
                 "prompt_note": "build_prompt 原样 + 老师件同一份 CONF_CONTRACT（import，⛔ 不复制）",
                 "teacher_ece_frozen": ECE_TEACHER,
                 "prereg": "docs/research/marathon-20261103/PREREG-CALIBRATION-20261103.md §C1/C2",
                 "ts": time.strftime("%F %T")},
        "metrics": {"ece": E, "brier": B, "auroc": (None if (A is None or A != A) else A),
                    "mean_conf": mc, "over_gap": (None if mc is None else mc - acc_h),
                    "acc_on_parseable": acc_h},
        "verdict": v, "recs": recs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("判决：", v)
    print("→", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
