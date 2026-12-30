# -*- coding: utf-8 -*-
"""`mc4_calib_v1`：量「老师自报的把握」配不配得上「它答对没有」。

预注册：`docs/research/marathon-20261103/PREREG-CALIBRATION-20261103.md`
⛔ 本文件是**新文件**；不改 `evals/run.py` / `evals/frozen/**` / 训练器 / 任何在跑的臂。

题面 = `run.build_prompt(task)` **原样** + 末尾两行信心契约（逐字取自预注册 §2.1）。
判分 = **官方** `run.SCORERS['extract']`（⛔ 不自写一个）。
校准 = ECE / Brier / AUROC / over-gap（公式见预注册 §3）。

用法
----
    "$PYV" -X utf8 scripts/mc4_calib_run_20261103.py --selftest
    "$PYV" -X utf8 scripts/mc4_calib_run_20261103.py --workers 8
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))

from _quiet_hours import gate, peak_now      # noqa: E402
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS   # noqa: E402

MODEL = "deepseek-flash"
MAXTOK = 8192
TASKS = REPO / "evals/frozen/mc4_exam_v4/tasks.jsonl"

CONF_CONTRACT = (
    "\n\n最后再给一个**顶层键** `confidence`（⛔ 不要放进 fields）：\n"
    "0–100 的整数，表示你对本次回答正确的把握（0=完全不确定，100=确定）。\n"
    '完整形状：{"fields": {...}, "confidence": <0-100 的整数>}'
)


# ───────────────────────────── 指标 ─────────────────────────────
def ece(confs: list, correct: list, bins: int = 10) -> float:
    n = len(confs)
    if n == 0:
        return 0.0
    tot = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(confs) if (lo <= c < hi) or (b == bins - 1 and c == 1.0)]
        if not idx:
            continue
        acc_b = sum(1 for i in idx if correct[i]) / len(idx)
        conf_b = sum(confs[i] for i in idx) / len(idx)
        tot += (len(idx) / n) * abs(acc_b - conf_b)
    return tot


def brier(confs: list, correct: list) -> float:
    if not confs:
        return 0.0
    return sum((c - (1.0 if ok else 0.0)) ** 2 for c, ok in zip(confs, correct)) / len(confs)


def auroc(confs: list, correct: list) -> float:
    """P(随机一个对的信心 > 随机一个错的信心)，并列算 0.5。"""
    pos = [c for c, ok in zip(confs, correct) if ok]
    neg = [c for c, ok in zip(confs, correct) if not ok]
    if not pos or not neg:
        return float("nan")            # ⛔ 全对/全错时 AUROC 无定义，⛔ 不许填 0.5 冒充
    s = 0.0
    for p in pos:
        for q in neg:
            s += 1.0 if p > q else (0.5 if p == q else 0.0)
    return s / (len(pos) * len(neg))


def bucket_table(confs: list, correct: list, bins: int = 5) -> list:
    rows = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(confs) if (lo <= c < hi) or (b == bins - 1 and c == 1.0)]
        if not idx:
            rows.append({"bin": "[%.1f,%.1f)" % (lo, hi), "n": 0})
            continue
        rows.append({"bin": "[%.1f,%.1f)" % (lo, hi), "n": len(idx),
                     "mean_conf": round(sum(confs[i] for i in idx) / len(idx), 4),
                     "acc": round(sum(1 for i in idx if correct[i]) / len(idx), 4)})
    return rows


# ───────────────────────────── 调用 ─────────────────────────────
def _key() -> str:
    env = {}
    for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env.get("DEEPSEEK_API_KEY", "")


def ask(key: str, prompt: str, timeout: int = 600) -> dict:
    body = {"model": MODEL, "max_tokens": MAXTOK, "temperature": 0.0,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt + CONF_CONTRACT}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def parse_conf(resp) -> tuple:
    """返回 (conf 或 None, 说明)。⛔ 缺失就返回 None，⛔ 不填 50。"""
    if not isinstance(resp, dict):
        return None, "非对象"
    v = resp.get("confidence")
    if v is None:
        return None, "无 confidence 键"
    if isinstance(v, bool):
        return None, "布尔"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None, "非数值"
    if not (0.0 <= f <= 100.0):
        return None, "越界 %r" % (v,)
    return f / 100.0, "ok"


def one(task: dict, key: str) -> dict:
    rec = {"id": task["id"], "sub_axis": task.get("sub_axis")}
    try:
        j = ask(key, build_prompt(task))
        raw = j["choices"][0]["message"].get("content") or ""
        u = j.get("usage") or {}
    except Exception as e:                     # noqa: BLE001
        rec.update({"ok": False, "why": "调用异常 %s" % type(e).__name__, "conf": None,
                    "conf_note": "异常", "stage": "api_err"})
        return rec
    rec.update({"raw": raw, "finish_reason": j["choices"][0].get("finish_reason") or "",
                "completion_tokens": u.get("completion_tokens"),
                "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                "prompt_tokens": u.get("prompt_tokens")})
    resp = parse_json_reply(raw)
    if resp is None:
        rec.update({"ok": False, "why": "不是 JSON 对象", "conf": None, "conf_note": "解析失败",
                    "stage": "parse_err"})
        return rec
    ok, why = SCORERS["extract"](resp, task["criteria"])       # ⭐ 官方判分器
    conf, note = parse_conf(resp)
    rec.update({"ok": bool(ok), "why": why, "conf": conf, "conf_note": note,
                "fields_keys": sorted((resp.get("fields") or {}).keys())
                if isinstance(resp.get("fields"), dict) else None,
                "stage": "ok"})
    return rec


# ───────────────────────────── selftest ─────────────────────────────
def selftest() -> int:
    from run import _score_extract
    bad = 0

    def chk(name, got, want, tol=1e-9):
        nonlocal bad
        ok = (got == want) if isinstance(want, str) else (abs(got - want) <= tol)
        bad += 0 if ok else 1
        print("  %-34s got=%-8s want=%-8s %s" % (name, round(got, 4) if isinstance(got, float) else got,
                                                 want, "OK" if ok else "⛔FAIL"))

    # ① ECE：全 100 信心 + 一半答对 ⇒ 0.5
    c = [1.0] * 10
    k = [True] * 5 + [False] * 5
    chk("ECE 全1.0信心+半对", ece(c, k), 0.5)
    # ECE：信心=实际正确率 ⇒ 0
    c2 = [0.5] * 10
    chk("ECE 全0.5信心+半对", ece(c2, k), 0.0)
    # ② AUROC
    chk("AUROC 完全同序", auroc([0.9, 0.8, 0.2, 0.1], [True, True, False, False]), 1.0)
    chk("AUROC 完全反序", auroc([0.1, 0.2, 0.8, 0.9], [True, True, False, False]), 0.0)
    chk("AUROC 常数信心(=0.5)", auroc([0.5] * 4, [True, True, False, False]), 0.5)
    nanv = auroc([0.9, 0.8], [True, True])
    ok = nanv != nanv
    bad += 0 if ok else 1
    print("  %-34s got=%-8s want=%-8s %s" % ("AUROC 全对 ⇒ NaN", nanv, "nan", "OK" if ok else "⛔FAIL"))
    # ③ Brier
    chk("Brier 全1.0+全对", brier([1.0, 1.0], [True, True]), 0.0)
    chk("Brier 全1.0+全错", brier([1.0, 1.0], [False, False]), 1.0)
    # ④ 顶层 confidence **不影响**官方判分（双向）
    crit = {"fields": {"answer": "1.00"}}
    a = _score_extract({"fields": {"answer": "1.00"}}, crit)
    b = _score_extract({"fields": {"answer": "1.00"}, "confidence": 87}, crit)
    ok = (a[0] is True) and (b[0] is True)
    bad += 0 if ok else 1
    print("  %-34s got=%-8s want=%-8s %s" % ("顶层 confidence 不污染判分", "%s/%s" % (a[0], b[0]),
                                             "True/True", "OK" if ok else "⛔FAIL"))
    badc = _score_extract({"fields": {"answer": "2.00"}, "confidence": 99}, crit)
    ok = badc[0] is False
    bad += 0 if ok else 1
    print("  %-34s got=%-8s want=%-8s %s" % ("错答案+高信心仍判错(放松方向)", badc[0], False,
                                             "OK" if ok else "⛔FAIL"))
    # ⑤ parse_conf
    for raw, want in (({"confidence": 87}, 0.87), ({"confidence": "0"}, 0.0),
                      ({"confidence": 120}, None), ({"fields": {}}, None), ({"confidence": True}, None)):
        got = parse_conf(raw)[0]
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-34s got=%-8s want=%-8s %s" % ("parse_conf %s" % (list(raw.items())[0],),
                                                 got, want, "OK" if ok else "⛔FAIL"))
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过（已知坏样本确实变红）")
    return 0 if bad == 0 else 1


# ───────────────────────────── main ─────────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/mc4_calib_v1_teacher.json"))
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    key = _key()
    print("key_len =", len(key), " (⛔ 不打印值)")
    pk = peak_now()
    print("peak_now =", pk)
    if not key:
        print("⛔ 没有 key")
        return 2

    tasks = [json.loads(x) for x in TASKS.read_text(encoding="utf-8").splitlines() if x.strip()]
    tasks = [t for t in tasks if t["type"] == "extract"]
    if a.limit:
        tasks = tasks[:a.limit]
    if gate(allow_peak=False, calls=len(tasks), who="mc4_calib_v1") is not None:
        print("⛔ 静默时段闸拒绝（峰时）—— 不跑")
        return 2
    print("题数 =", len(tasks))

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(lambda t: one(t, key), tasks))

    n = len(recs)
    have = [r for r in recs if r.get("conf") is not None]
    confs = [r["conf"] for r in have]
    corr = [r.get("ok") is True for r in have]
    acc_all = sum(1 for r in recs if r.get("ok") is True) / max(n, 1)
    print("总分 %d/%d = %.2f%%" % (sum(1 for r in recs if r.get("ok") is True), n, 100 * acc_all))
    print("confidence 可解析 = %d/%d" % (len(have), n))
    if have:
        mc = sum(confs) / len(confs)
        acc_h = sum(1 for x in corr if x) / len(corr)
        E, B, A = ece(confs, corr), brier(confs, corr), auroc(confs, corr)
        print("  acc(可解析子集) = %.2f%% · mean_conf = %.4f · over-gap = %+.4f"
              % (100 * acc_h, mc, mc - acc_h))
        print("  ECE = %.4f · Brier = %.4f · AUROC = %s"
              % (E, B, ("nan" if A != A else "%.4f" % A)))
        tbl = bucket_table(confs, corr)
        for row in tbl:
            print("   ", row)
        # 预注册 §4 判决（⛔ 只允许贴这三句之一）
        if E <= 0.05 and A == A and A >= 0.70:
            v = "K1 轴关闭：老师校准良好（ECE=%.4f, AUROC=%.3f）；本面⛔ 不可作超越面" % (E, A)
        elif (mc - acc_h) >= 0.10 and E >= 0.10:
            v = ("K2 轴存在：老师系统性过度自信（over-gap=%+.1f pp, ECE=%.4f）⇒ "
                 "值得造学生同协议读数；⛔ 但此时仍不许说学生更强" % (100 * (mc - acc_h), E))
        else:
            v = "K3 未落入 K1/K2 ⇒ 只贴描述性读数，⛔ 不出判决词；先查题面/解析"
    else:
        E = B = A = None; mc = None; tbl = []
        v = "K3 无一条可解析的 confidence"
    print("判决：", v)

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "meta": {"ruler": "mc4_calib_v1", "model": MODEL, "max_tokens": MAXTOK,
                 "temperature": 0.0, "n": n, "n_conf_parseable": len(have),
                 "acc_all": acc_all, "peak_now": pk, "gated": True,
                 "prompt_note": "build_prompt 原样 + 预注册 §2.1 的两行信心契约",
                 "prereg": "docs/research/marathon-20261103/PREREG-CALIBRATION-20261103.md"},
        "metrics": {"ece": E, "brier": B, "auroc": (None if A != A else A),
                    "mean_conf": mc, "over_gap": (None if mc is None else mc - acc_h),
                    "acc_on_parseable": (sum(1 for x in corr if x) / len(corr)) if corr else None,
                    "buckets": tbl},
        "verdict": v, "recs": recs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
