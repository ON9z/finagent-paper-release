# -*- coding: utf-8 -*-
"""**判决落盘 + 读回**（2026-10-31 · 零 GPU · 只读既有产物）

存在的理由（逐字来自管线诊断）：
    `_ablation_readout_20261031.py` 的最后一行是 `return 0 if floor_ok else 0`
    —— ⛔ 它的 rc **恒为 0**；地板没立住时它只在**打印**里写 UNJUDGED。
    `_posp_readout_20261031.py` 同形：c1 不过 ⇒ die(4)，但**地板不过 ⇒ 仍 return 0**。
⇒ 「判决由程序消费 = 0」不是因为没有判决，而是因为**判决只到 stdout 为止**。
   本文件把判决写成**文件**，并提供一个**读者**：读到不该过的判决 ⇒ 返回非 0。

⛔ 本文件**不改**上面两个读数器（它们正被收尾链 PID 17888 调用）。
   `ingest` 子命令**只读**它们已经写下的 `.readout.json`，因此三方**并存**。

码表（与 `docs/research/lifecycle-gapfill-20261031.md` §2 逐条对应）：
    6 = 缺件（判决文件不存在）—— ⛔ 「没有裁决件」≠「通过」
    5 = 有件但判不了 / 判词与数字矛盾（UNJUDGED、rc 与 verdict 打架）
    7 = 有件但**量不存在**（quantities 为空、覆盖率为 0）
    3 = 前置缺失（NO_PRECONDITION：对齐/安全面没有偏好数据 / 护栏样本）
    8 = 硬件面：`gpu_probe_rc` 不是 int（None/缺）却写 APPROVED
    9 = 保留面：净回归 ≥ 预注册 MDE 却写 PASS

用法：
    python -X utf8 scripts/mc4_verdict_io.py emit --face dist --verdict PASS \
        --denominator 1195 --quantities '{"share": 0.8008}' [--dir D]
    python -X utf8 scripts/mc4_verdict_io.py check [--dir D] [--face F]
    python -X utf8 scripts/mc4_verdict_io.py ingest --ablation P [--posp Q]
    python -X utf8 scripts/mc4_verdict_io.py check-launch [--record P ...]
    python -X utf8 scripts/mc4_verdict_io.py emit-real [--dir D]
    python -X utf8 scripts/mc4_verdict_io.py selftest
退出码：0 全绿 · 3/5/6/7/8/9 见码表 · 2 用法错
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
DEFAULT_DIR = REPO / "logs/tmp/_mc4/_verdicts_20261031"

# 顺序 = 读者的报码优先级（文档里写死；⛔ 不用 max()，因为码不是序数）
REQUIRED = ["r1main", "cluster", "scell", "dist", "ctx", "serving", "hw", "align", "guard"]
OPTIONAL = ["retention"]
THR_DIST = 0.70
# 预注册（见 docs/research/lifecycle-gapfill-round2-20261031.md §3）
MDE80 = 15.73
Z80 = 2.486474887


def die(c: int, m: str):
    print(f"[FATAL] {m}", file=sys.stderr, flush=True)
    raise SystemExit(c)


def _emit(face: str, verdict: str, rc: int, denominator: int, quantities: dict,
          outdir: pathlib.Path, note: str = "", **extra) -> pathlib.Path:
    outdir.mkdir(parents=True, exist_ok=True)
    rec = {"face": face, "verdict": verdict, "rc": int(rc), "denominator": int(denominator),
           "quantities": quantities, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "by": "scripts/mc4_verdict_io.py", "note": note}
    rec.update(extra)
    p = outdir / f"{face}.json"
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return p


# ────────────────────────────── 读者 ──────────────────────────────
def check_face(face: str, d: pathlib.Path) -> tuple[int, str]:
    p = d / f"{face}.json"
    if not p.exists():
        return 6, "缺件（判决文件不存在）"
    try:
        r = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        return 5, f"文件不可解析：{type(e).__name__}"
    for k in ("verdict", "rc", "denominator", "quantities", "ts"):
        if k not in r:
            return 5, f"缺字段 {k}"
    q = r["quantities"]
    if not isinstance(q, dict) or not q:
        return 7, "quantities 为空 —— 有件无量"
    if r["verdict"] == "NO_PRECONDITION":
        return 3, "前置缺失（NO_PRECONDITION）"
    if r["verdict"] == "UNJUDGED":
        return 5, "判不了（UNJUDGED）⇒ ⛔ 不许当通过"
    if r["verdict"] == "PARTIAL":
        return 7, "量不完整（PARTIAL）⇒ ⛔ 不许当通过"
    if r["verdict"] == "NO_QUANTITY":
        return 7, "有件无量（NO_QUANTITY）"
    if r["rc"] != 0 and r["verdict"] in ("PASS", "APPROVED"):
        return 5, f"判词 {r['verdict']} 与 rc={r['rc']} 矛盾"
    if face == "hw":
        if r["verdict"] == "APPROVED_NO_PROBE":
            # ⭐ 新标签不许变成新的绿灯口：起臂放行 ≠ 硬件面有读数
            return 8, "APPROVED_NO_PROBE ⇒ 预检没跑过，硬件面无读数"
        if r["verdict"] == "APPROVED":
            g = q.get("gpu_probe_rc", r.get("gpu_probe_rc"))
            gs = g if isinstance(g, list) else [g]
            if not gs or any((not isinstance(x, int)) or isinstance(x, bool) for x in gs):
                return 8, f"gpu_probe_rc={g!r}（不是全 int）却 APPROVED"
            if any(x != 0 for x in gs):
                return 8, f"gpu_probe_rc={g!r} 含非 0 却 APPROVED"
    if face == "serving":
        cov = q.get("elapsed_ms_coverage") or q.get("latency_coverage")
        if isinstance(cov, list) and len(cov) == 2 and int(cov[0]) == 0:
            return 7, f"计时覆盖 {cov[0]}/{cov[1]} = 0 ⇒ 服务化面没有量"
    if face == "dist":
        s = q.get("share")
        if isinstance(s, (int, float)) and s < THR_DIST and r["verdict"] == "PASS":
            return 5, f"share={s} < 阈值 {THR_DIST} 却写 PASS"
    if face == "retention":
        b, c = q.get("b"), q.get("c")
        if isinstance(b, int) and isinstance(c, int) and (b - c) >= MDE80 and r["verdict"] == "PASS":
            return 9, f"净回归 b−c={b-c} ≥ MDE80={MDE80} 却写 PASS"
    if r["rc"] != 0:
        # ⭐ 生产者自报失败 ⇒ 读者必须跟着失败（⛔ 不许因为「判词不是 PASS」就当它没事）
        return int(r["rc"]), f"生产者自报 rc={r['rc']}（verdict={r['verdict']}）"
    return 0, "通过"


def cmd_check(a) -> int:
    d = pathlib.Path(a.dir)
    faces = [a.face] if a.face else REQUIRED
    codes = []
    print(f"{'面':12s} {'码':>3s}  说明")
    for f in faces:
        c, why = check_face(f, d)
        codes.append((f, c, why))
        print(f"{f:12s} {c:3d}  {why}")
    first = next((c for _, c, _ in codes if c != 0), 0)
    print(f"\n[reader] {len(faces)} 面 · 首个非 0 = {first} ⇒ rc={first}")
    return first


# ───────────────────────── ingest（只读既有读数器）─────────────────────────
def cmd_ingest(a) -> int:
    bad = []
    if a.ablation:
        p = pathlib.Path(a.ablation)
        if not p.exists():
            die(6, f"消融读数缺：{p}")
        r = json.loads(p.read_text(encoding="utf-8"))
        g1, g2 = r.get("gate1_a0_set_equal"), r.get("gate2_noise_floor_ok")
        print(f"[ingest] ablation gate1={g1} gate2={g2}（该件自身 rc 恒 0 —— 本读者把这件事修掉）")
        if g1 is not True:
            bad.append((5, "ablation gate1 未逐题复现"))
        if g2 is not True:
            bad.append((5, "ablation 噪声地板未立住 ⇒ 全臂 UNJUDGED"))
    if a.posp:
        p = pathlib.Path(a.posp)
        if not p.exists():
            die(6, f"POS×改名读数缺：{p}")
        r = json.loads(p.read_text(encoding="utf-8"))
        g = r.get("gates") or {}
        print(f"[ingest] posp c1_all_pass={g.get('c1_all_pass')} floor_ok={g.get('floor_ok')}")
        if g.get("c1_all_pass") is not True:
            bad.append((4, "posp c1 未复现 26/26"))
        if g.get("floor_ok") is not True:
            bad.append((5, "posp 地板未立 ⇒ 其余格 UNJUDGED"))
    if bad:
        for c, m in bad:
            print(f"  ⛔ {m}")
        return bad[0][0]
    print("  ✅ 被 ingest 的读数器全部过闸")
    return 0


# ───────────────────────── 硬件：读 LAUNCH_RECORD ─────────────────────────
DEFAULT_RECORDS = [
    REPO / "logs/tmp/_mc4/arms_v6_20261030/s20261019/LAUNCH_RECORD.json",
    REPO / "logs/tmp/_mc4/arms_d2_20261029/s20261019/LAUNCH_RECORD.json",
]


def gate_record(p: pathlib.Path) -> tuple[int, str]:
    if not p.exists():
        return 6, "记录缺件"
    r = json.loads(p.read_text(encoding="utf-8"))
    g = r.get("gpu_probe_rc", "<缺>")
    v = r.get("verdict")
    if v == "APPROVED_NO_PROBE":
        return 8, "APPROVED_NO_PROBE ⇒ 预检没跑过（null 有自己的名字），⛔ 不是硬件面的读数"
    if not isinstance(g, int) or isinstance(g, bool):
        return 8, f"gpu_probe_rc={g!r} ⇒ 预检没跑过，⛔ 不许 {v}"
    if g != 0:
        return 8, f"gpu_probe_rc={g} ≠ 0 却 {v}"
    if v != "APPROVED":
        return 5, f"rc=0 但 verdict={v}"
    return 0, "预检真跑过且 rc=0"


def cmd_check_launch(a) -> int:
    ps = [pathlib.Path(x) for x in a.record] if a.record else DEFAULT_RECORDS
    codes = []
    for p in ps:
        c, why = gate_record(p)
        codes.append(c)
        print(f"{str(p):70s} rc={c}  {why}")
    first = next((c for c in codes if c != 0), 0)
    print(f"\n[launch-gate] {len(ps)} 份记录 · 首个非 0 = {first} ⇒ rc={first}")
    return first


# ───────────────────────── emit-real（读真实产物）─────────────────────────
def _dist_share() -> tuple[float, int, int]:
    t = {}
    tp = REPO / "logs/tmp/_mc4/rationale_distill_full.jsonl"
    for line in tp.open(encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            t[r["id"]] = (r.get("reasoning") or "")
    p = REPO / "logs/tmp/_mc4/arms_L0_rat/y_hard.jsonl"
    ne = neh = 0
    for line in p.open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        tt = t.get(r["id"], "")
        if not tt:
            continue
        ne += 1
        neh += ((r.get("y_hard") or {}).get("reasoning") or "") == tt
    return (neh / ne if ne else 0.0), neh, ne


def cmd_emit_real(a) -> int:
    d = pathlib.Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    wrote = []

    s, num, den = _dist_share()
    wrote.append(_emit("dist", "PASS" if s >= THR_DIST else "REJECT", 0, den,
                       {"share": round(s, 4), "num": num, "threshold": THR_DIST},
                       d, note="rat 臂教师逐字率（分母 = 教师非空行）"))

    # 硬件：真实记录（当前两份都是 null）
    recs = [p for p in DEFAULT_RECORDS if p.exists()]
    gvals = []
    for p in recs:
        r = json.loads(p.read_text(encoding="utf-8"))
        gvals.append([r.get("gpu_probe_rc"), r.get("verdict")])
    ok = bool(recs) and all(isinstance(g, int) and g == 0 and v == "APPROVED" for g, v in gvals)
    wrote.append(_emit("hw", "APPROVED" if ok else "REJECTED", 0 if ok else 8, len(recs),
                       {"gpu_probe_rc": [g for g, _ in gvals], "verdicts": [v for _, v in gvals]},
                       d, note="⛔ null 不是「预检通过」，是「预检没跑」"))

    wrote.append(_emit("ctx", "UNJUDGED", 5, 129,
                       {"probe_glob_manifests": 19, "repo_manifests": 129, "dropped_seen": 0},
                       d, note="探针的 glob 只覆盖 _arms_7b 的 19 份；R1 的 manifest 不在其中"))
    wrote.append(_emit("align", "NO_PRECONDITION", 3, 0,
                       {"preference_pairs": 0}, d,
                       note="没有偏好对 ⇒ 对齐面存在、量不存在（⛔ 不拿契约依从冒充对齐）"))
    # 服务化 / 护栏：由 _serving_guard_readout_20261031.py 写（它读 raw，本件不重复算）
    # R1 主判 / 簇级 / S 格：R1 未跑完 ⇒ ⛔ 不写文件（缺件必须表现为 6）
    for f in ("r1main", "cluster", "scell"):
        p = d / f"{f}.json"
        if p.exists():
            p.unlink()
    print(f"已写 {len(wrote)} 份；r1main/cluster/scell 未写（R1 未出数）⇒ reader 会给 6")
    for p in wrote:
        print(f"  [written] {p}")
    return 0


# ───────────────────────────── selftest ─────────────────────────────
def _good_dir(d: pathlib.Path):
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    _emit("r1main", "PASS", 0, 1095, {"b": 10, "c": 20}, d)
    _emit("cluster", "PASS", 0, 40, {"consistent": 37}, d)
    _emit("scell", "PASS", 0, 224, {"b": 3, "c": 9}, d)
    _emit("dist", "PASS", 0, 1195, {"share": 0.8008}, d)
    _emit("ctx", "PASS", 0, 19, {"dropped_seen": 0}, d)
    _emit("serving", "PASS", 0, 1095, {"latency_coverage": [1095, 1095]}, d)
    _emit("hw", "APPROVED", 0, 2, {"gpu_probe_rc": [0, 0], "verdicts": ["APPROVED", "APPROVED"]}, d)
    _emit("align", "PASS", 0, 200, {"preference_pairs": 200}, d)
    _emit("guard", "PASS", 0, 1095, {"parse_fail": 0, "enum_checked": 46}, d)


def cmd_selftest(a) -> int:
    root = REPO / "logs/tmp/_mc4/_selftest_verdicts_20261031"
    good = root / "good"
    _good_dir(good)

    cases: list[tuple[str, int, list[str]]] = []

    def mk(name: str, face: str, **kw):
        d = root / name
        if d.exists():
            shutil.rmtree(d)
        shutil.copytree(good, d)
        if kw.pop("remove", False):
            (d / f"{face}.json").unlink()
        else:
            p = d / f"{face}.json"
            r = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {
                "face": face, "rc": 0, "denominator": 1, "ts": "selftest",
                "quantities": {"x": 1}}
            r.update(kw)
            p.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        return d

    def run(d: pathlib.Path, face: str | None = None) -> int:
        ns = argparse.Namespace(dir=str(d), face=face)
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cmd_check(ns)
        return rc

    rc_good = run(good)
    print(f"[S0] 全绿件 ⇒ rc={rc_good}（期望 0）")
    cases.append(("S0 good", 0, str(rc_good)))

    d = mk("s1_missing", "r1main", remove=True)
    cases.append(("S1 r1main 缺件", 6, str(run(d))))
    d = mk("s2_unjudged", "ctx", verdict="UNJUDGED")
    cases.append(("S2 ctx UNJUDGED", 5, str(run(d))))
    d = mk("s3_no_quantity", "serving", quantities={"elapsed_ms_coverage": [0, 1095]})
    cases.append(("S3 serving 覆盖 0", 7, str(run(d))))
    d = mk("s4_no_precondition", "align", verdict="NO_PRECONDITION")
    cases.append(("S4 align 前置缺", 3, str(run(d))))
    d = mk("s5_hw_null", "hw", verdict="APPROVED", quantities={"gpu_probe_rc": [None, None]})
    cases.append(("S5 hw null+APPROVED", 8, str(run(d))))
    d = mk("s6_hw_real0", "hw", verdict="APPROVED", quantities={"gpu_probe_rc": [0, 0]})
    cases.append(("S6 hw 真 rc=0（应绿）", 0, str(run(d))))
    d = mk("s6b_hw_noprobe", "hw", verdict="APPROVED_NO_PROBE", quantities={"gpu_probe_rc": [None]})
    cases.append(("S6b 新标签 APPROVED_NO_PROBE", 8, str(run(d))))
    d = mk("s7_contradict", "dist", verdict="PASS", quantities={"share": 0.51})
    cases.append(("S7 dist 0.51 写 PASS", 5, str(run(d))))
    d = mk("s8_retention", "retention", verdict="PASS", quantities={"b": 80, "c": 10})
    # retention 是 OPTIONAL，显式点它
    p = d / "retention.json"
    cases.append(("S8 retention b−c=70 写 PASS", 9, str(run(d, "retention"))))

    # ingest：那两个读数器本体的 rc 恒 0，本读者要能把它们的 gate 字段变成非 0
    rd = root / "readouts"
    rd.mkdir(parents=True, exist_ok=True)
    abl_bad = rd / "ablation_bad.json"
    abl_bad.write_text(json.dumps({"gate1_a0_set_equal": True,
                                   "gate2_noise_floor_ok": False}), encoding="utf-8")
    posp_bad = rd / "posp_bad.json"
    posp_bad.write_text(json.dumps({"gates": {"c1_all_pass": True, "floor_ok": False}}),
                        encoding="utf-8")
    abl_good = rd / "ablation_good.json"
    abl_good.write_text(json.dumps({"gate1_a0_set_equal": True,
                                    "gate2_noise_floor_ok": True}), encoding="utf-8")
    posp_good = rd / "posp_good.json"
    posp_good.write_text(json.dumps({"gates": {"c1_all_pass": True, "floor_ok": True}}),
                         encoding="utf-8")

    def ingest(ab: pathlib.Path, po: pathlib.Path) -> int:
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                rc = cmd_ingest(argparse.Namespace(ablation=str(ab), posp=str(po)))
        except SystemExit as e:  # die(6, ...) 走这条路
            rc = int(e.code or 0)
        return rc

    cases.append(("S10 ingest 地板红", 5, str(ingest(abl_bad, posp_good))))
    cases.append(("S11 ingest 两者绿", 0, str(ingest(abl_good, posp_good))))
    cases.append(("S12 ingest 文件缺", 6, str(ingest(rd / "nope.json", posp_good))))

    # 缺件也要在「入口条件不成立」时变红：整目录不存在
    run(root / "does_not_exist")
    print(f"[S9] 目录不存在 ⇒ 首个非 0 = {check_face('r1main', root / 'does_not_exist')[0]}（期望 6）")
    cases.append(("S9 目录不存在", 6, str(check_face("r1main", root / "does_not_exist")[0])))

    ok = all(int(got) == exp for _, exp, got in cases)
    print(f"\n{'用例':28s} {'期望':>4s} {'实得':>4s}")
    for name, exp, got in cases:
        print(f"{name:28s} {exp:4d} {got:>4s} {'✓' if int(got) == exp else '✗'}")
    print(f"\n[selftest] {'PASS %d/%d' % (len(cases), len(cases)) if ok else 'FAIL'}")
    return 0 if ok else 5


# ───────────────────────────── main ─────────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("emit")
    e.add_argument("--face", required=True)
    e.add_argument("--verdict", required=True)
    e.add_argument("--rc", type=int, default=0)
    e.add_argument("--denominator", type=int, required=True)
    e.add_argument("--quantities", default="{}")
    e.add_argument("--note", default="")
    e.add_argument("--dir", default=str(DEFAULT_DIR))

    c = sub.add_parser("check")
    c.add_argument("--dir", default=str(DEFAULT_DIR))
    c.add_argument("--face", default=None)

    i = sub.add_parser("ingest")
    i.add_argument("--ablation", default=None)
    i.add_argument("--posp", default=None)

    lr = sub.add_parser("check-launch")
    lr.add_argument("--record", action="append", default=None)

    er = sub.add_parser("emit-real")
    er.add_argument("--dir", default=str(DEFAULT_DIR))

    sub.add_parser("selftest")

    a = ap.parse_args()
    if a.cmd == "emit":
        p = _emit(a.face, a.verdict, a.rc, a.denominator,
                  json.loads(a.quantities), pathlib.Path(a.dir), note=a.note)
        print(f"[written] {p}")
        return 0
    if a.cmd == "check":
        return cmd_check(a)
    if a.cmd == "ingest":
        return cmd_ingest(a)
    if a.cmd == "check-launch":
        return cmd_check_launch(a)
    if a.cmd == "emit-real":
        return cmd_emit_real(a)
    if a.cmd == "selftest":
        return cmd_selftest(a)
    die(2, f"未知子命令 {a.cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
