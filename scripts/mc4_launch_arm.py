# -*- coding: utf-8 -*-
"""**起臂的唯一入口（launcher）** —— 2026-10-28 新建。

## 它修的是什么（实伤，⛔ 不是预防性设计）

D1 起跑时按「快态」估 ETA = 03:36，实际 **33 h**（台账 §43/§46）。代价 = **一整天的 GPU**。
更糟的是：`scripts/mc4_preflight_gate.py` 与 `scripts/mc4_eta_model.py` 都已经建好、
**都通过了自己的双向自证**，但 ⛔ **没有任何一条起跑路径经过它们** ——
按本仓的规矩，那就是**等于不存在**（记忆 `work-style-a-rule-not-on-a-path-is-not-a-rule`）。
⇒ 本文件把「过闸」变成**起跑这个动作本身**：不过闸就**没有**训练进程。

## 闸（⛔ 任一不成立 ⇒ rc=2，且**不 spawn**）

  L1 **投影 ≤ 预算**：投影来自 `mc4_eta_model.py --project`（按行长的三档速率 × 本语料的行长分布）。
     ⚠ 速率表带 provenance（base/seq/accum/epochs/语料）。**基底或 seq 或 accum 不一致 ⇒ 直接拒绝**，
       ⛔ 不许「差不多能借用」—— 3B 与 7B 的速率不是一个东西。
  L2 **语料三件一致 + 题面逐字节等于 build_prompt**：由 `load_corpus()` 自己断言（它本来就会）。
  L3 **产物目录不许已存在非空**（⛔ 防覆盖别人的臂）；`--resume` 时才允许。
  L5 **功效闸：这个 n 能不能分辨要测的 δ**（2026-10-29 夜加，见台账 §128.5）。
     配对 McNemar 的 `MDE = Z_SUM_AEFF · sqrt(π / n)`，常数**从生产者读**
     （`docs/marathon/a5_llm_instantiation.py`），⛔ 不在这里重写公式。
     π 默认取 coupling 界 `min(p+q, 2−p−q)`，可用 `--pi-max` 显式覆盖（会被记进记录）。
     ⛔ **没给 `--eval-n/--baseline-rate/--expected-effect` ⇒ 直接拒绝**：
        「没跑」不等于「通过」（准则 10 的入口条件那一脚）。
     ⚠ 性能臂（如 F2′）的「效应」不是准确率差，本闸套不上 ⇒ 那种臂**另立判据**，
       ⛔ 不许走本闸的默认值蒙混过关。
  L4（`--with-gpu-probe` 才开）**显存/漂移探针**：`mc4_preflight_gate.py` rc=0。
     ⚠ 默认**关**：探针要占用 GPU，而本机常年只有一张卡；⛔ 但**不跑的闸要打出来**（见 §TODO 行）。

## 落地证据

起臂成功会在 `--out/LAUNCH_RECORD.json` 写一份**字段**（不是散文）：
投影小时数 · 预算 · 三档步数 · 语料三件的 sha256 · 速率表 provenance · 命令 · 时间。
⇒ 事后任何人可以复核「它当时是被哪条判据放行的」。

## 用法
    python -X utf8 scripts/mc4_launch_arm.py --corpus <dir> --out <dir> --budget-h 24 \\
        --rates-log <某次同基底训练的 log> [--with-gpu-probe] [--dry-run]
    python -X utf8 scripts/mc4_launch_arm.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import pathlib
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
PY = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
# ⚠ 本机实测：`DETACHED_PROCESS (0x8)` 会让 PowerShell / 部分进程**静默空转**；
#   用 CREATE_NO_WINDOW | CREATE_BREAKAWAY_FROM_JOB 起后台长跑（2026-10-28 实伤，见记忆）。
DETACHED = 0x08000000 | 0x01000000


def _sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _die(msg: str, fails: list[str], code: int = 2):
    print("⛔ " + msg)
    for f in fails:
        print("   - " + f)
    return code


def project(corpus: pathlib.Path, rates_log: pathlib.Path, base: str, seq: int, accum: int, epochs: int):
    """调 mc4_eta_model 做投影，读它的 JSON。⛔ 本文件**不另算一个尺子**。"""
    tmp = REPO / ("logs/tmp/_mc4/_launch_eta_%d.json" % int(time.time()))
    tmp.parent.mkdir(parents=True, exist_ok=True)
    cmd = [PY, "-X", "utf8", "scripts/mc4_eta_model.py",
           "--log", str(rates_log), "--corpus-dir", str(rates_log.parent if False else corpus),
           "--project", str(corpus), "--base", base,
           "--seq", str(seq), "--accum", str(accum), "--epochs", str(epochs),
           "--out", str(tmp)]
    r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if not tmp.exists():
        return None, (r.stdout or "") + "\n" + (r.stderr or "")
    d = json.loads(tmp.read_text(encoding="utf-8"))
    return d, (r.stdout or "")[-2000:]


_MDE_PRODUCER = REPO / "docs/marathon/a5_llm_instantiation.py"


def _mde_constants() -> dict:
    """⭐ 常数从**生产者**读（`a5_llm_instantiation.py`），⛔ 不在这里重写公式。

    ⚠ 2026-10-29 实伤：我曾在台账里「复算」这个 MDE，用的是
      `(1.96+1.28)·sqrt(2·0.25/240)` —— 数值碰上了 0.1479，但**不是**同一个式子
      （那个取 π=0.5 且根号里多一个 2）。⇒ 常数与公式**只能来自生产者**（台账 §129.1）。
    """
    spec = importlib.util.spec_from_file_location("_a5_mde_producer", _MDE_PRODUCER)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m          # ⚠ 先注册再 exec，否则 dataclass/typing 类会炸
    spec.loader.exec_module(m)
    return {"z_sum": m.Z_SUM_AEFF, "pi_max_decl": m.PI_MAX, "pi_max_source": m.PI_MAX_SOURCE,
            "producer": str(_MDE_PRODUCER)}


def power_check(n: int, p_base: float, delta: float, pi_max: float | None = None) -> dict:
    """配对 McNemar 的 MDE = `Z_SUM_AEFF · sqrt(π / n)`；π = 不一致率 (b+c)/N。

    π 的上界用 coupling 界 `min(p+q, 2−p−q)`（q = p+δ 为**目标**臂的准确率）。
    ⚠ 这是**上界**：实际 π 可能更小 ⇒ 同一 n 的 MDE 也可能更小。
      所以本闸只回答「在最坏 π 下能不能分辨」，⛔ 不回答「实际可分辨吗」。
    """
    c = _mde_constants()
    q = p_base + delta
    pi_bound = min(p_base + q, 2.0 - p_base - q)
    pi_used = pi_bound if pi_max is None else pi_max
    mde = c["z_sum"] * math.sqrt(pi_used / n)
    # ⚠ 第二个口径：尺自己发布 MDE 时用的 π（当前 = 2/3，来自 48 题主尺）。
    #   ⛔ 两个口径必须并摆、⛔ 不许只报一个 —— 台账 §129.3 实测：同一句
    #   「观测差低于 MDE」在一个 π 上成立、在另一个 π 上**反过来**。
    mde_at_producer_pi = c["z_sum"] * math.sqrt(c["pi_max_decl"] / n)
    return {"n": n, "p_base": p_base, "delta": delta, "q_target": q,
            "pi_coupling_bound": pi_bound,
            "pi_used": pi_used,
            "pi_used_source": ("--pi-max 显式给出" if pi_max is not None
                               else "coupling 界 min(p+q, 2−p−q)"),
            "z_sum_aeff": c["z_sum"],
            "mde": mde,
            "mde_at_producer_pi_max": mde_at_producer_pi,
            "producer_pi_max": c["pi_max_decl"],
            "producer_pi_max_source": c["pi_max_source"],
            "delta_ge_mde": delta >= mde,
            "producer": c["producer"]}


def _l5_validate(n, p_base, delta, pi_max) -> list[str]:
    """入口条件不成立 ⇒ 返回失败理由。⛔ 不许「缺输入就当通过」。"""
    bad = []
    miss = [name for name, v in (("--eval-n", n), ("--baseline-rate", p_base),
                                 ("--expected-effect", delta)) if v is None]
    if miss:
        bad.append("L5 缺 %s ⇒ **判不了功效** ⇒ ⛔ 不起臂"
                   "（「没跑」≠「通过」）" % " ".join(miss))
        return bad
    if n <= 0:
        bad.append("L5 --eval-n=%r 非法（须 > 0）" % n)
    if not (0.0 < p_base < 1.0):
        bad.append("L5 --baseline-rate=%r 非法（须在 (0,1) 内）" % p_base)
    if not (0.0 < delta < 1.0 - p_base):
        bad.append("L5 --expected-effect=%r 非法（须在 (0, 1−基线率) 内）" % delta)
    if pi_max is not None and not (0.0 < pi_max <= 1.0):
        bad.append("L5 --pi-max=%r 非法（须在 (0,1] 内）" % pi_max)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--base", default="7b")
    ap.add_argument("--seed", default="20261019")
    ap.add_argument("--seq", type=int, default=1024)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--budget-h", type=float, default=24.0)
    ap.add_argument("--rates-log", default="", help="同基底、同 seq/accum 的一次训练日志（速率表来源）")
    ap.add_argument("--with-gpu-probe", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--ckpt-every", type=int, default=20)
    # ── L5 功效闸的三个必需输入（⛔ 缺任一 ⇒ 拒绝，见 _l5_validate）
    ap.add_argument("--eval-n", type=int, default=None,
                    help="判据所用评测集的题数（⛔ 不是训练题数）")
    ap.add_argument("--baseline-rate", type=float, default=None,
                    help="对照臂在该评测集上的既有准确率 p")
    ap.add_argument("--expected-effect", type=float, default=None,
                    help="预注册声明要检测的 δ（准确率绝对差）")
    ap.add_argument("--pi-max", type=float, default=None,
                    help="显式覆盖 π 上界（默认 coupling 界 min(p+q,2−p−q)）；会被记进记录")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()

    fails: list[str] = []
    rec: dict = {"_what": "起臂记录（字段）", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "argv": sys.argv[1:]}

    # ── L1 语料存在
    corpus = pathlib.Path(a.corpus)
    out = pathlib.Path(a.out)
    if not corpus.is_dir():
        fails.append("L1 语料目录不存在：%s" % corpus)
    if not a.rates_log or not pathlib.Path(a.rates_log).exists():
        fails.append("L1 缺 --rates-log（⛔ 没有速率表就没有投影，就没有闸）")
    if fails:
        return _die("起臂被拒（入口条件不成立）", fails)

    # ── L3 产物目录
    if out.exists() and any(out.iterdir()) and not a.resume:
        fails.append("L3 产物目录已存在非空：%s（⛔ 防覆盖别人的臂；确实要续跑就加 --resume）" % out)

    # ── L2 + L1 投影
    d, log = project(corpus, pathlib.Path(a.rates_log), a.base, a.seq, a.accum, a.epochs)
    if d is None:
        print(log)
        fails.append("L1 投影失败或被拒（真实原因见上面 mc4_eta_model 的输出；"
                     "常见：跨基底借速率表 / seq·accum·epochs 不一致 / 缺日志头）")
        return _die("起臂被拒", fails)
    prov = d.get("_provenance") or {}
    bad = []
    if prov.get("base") != a.base:
        bad.append("base：速率表 %r ≠ 本次 %r" % (prov.get("base"), a.base))
    if prov.get("seq") != a.seq:
        bad.append("seq：速率表 %r ≠ 本次 %r" % (prov.get("seq"), a.seq))
    if prov.get("accum") != a.accum:
        bad.append("accum：速率表 %r ≠ 本次 %r" % (prov.get("accum"), a.accum))
    if d.get("_verdict") != "可用":
        bad.append("速率表本身没过 F2（verdict=%r）" % d.get("_verdict"))
    if bad:
        fails.extend("L1 " + b for b in bad)
        return _die("起臂被拒（速率表不可借用）", fails)

    proj_h = (d.get("_projection") or {}).get("projected_h")

    # ── L1b 速率表必须覆盖【投影语料里真实出现的每一档】
    # ⚠ 2026-10-29 实测的 fail-open：`mc4_eta_model` 的主表对每档要求 `len(v) >= 5`，
    #   不足就**根本不放进 `rate`**，而 `--project` 分支用的是 `rate.get(c, 0.0)`
    #   ⇒ 缺档按 **0 秒**计，投影**偏小**，于是"投影 ≤ 预算"这道闸反而更容易放行。
    #   d2_mix 实测：S/M/L = 53/172/161 步，token 占比 3.5% / 34.4% / **62.1%**，
    #   而 **L 档首次出现在步 76**（行序固定）⇒ 20–30 步的标定日志必然没有 L 速率
    #   ⇒ 62% 的墙钟被记成 0（36.4 h 会被投影成 ~14 h）。⛔ 这条不是"过严"，是堵 fail-open。
    proj_counts = (d.get("_projection") or {}).get("class_counts") or {}
    have_rate = d.get("_rate_s_per_kTok") or {}
    missing_cls = [c for c in sorted(proj_counts) if proj_counts[c] > 0 and c not in have_rate]
    if missing_cls:
        fails.append(
            "L1 速率表缺档 %s：投影语料里这些档共 %s 步（%s），但速率表里没有它们的速率 "
            "⇒ mc4_eta_model 会按 0 秒计 ⇒ 投影偏小 ⇒ 预算闸被绕过。"
            "换一份**至少覆盖这些档各 5 步**的日志（d2_mix 的 L 档第 5 次在步 80 ⇒ 标定至少跑到 ~100 步）。"
            % (missing_cls,
               sum(proj_counts[c] for c in missing_cls),
               {c: proj_counts[c] for c in missing_cls}))
    else:
        print("✅ L1b 速率表覆盖投影语料的全部档：%s" % {c: proj_counts.get(c, 0) for c in sorted(proj_counts)})

    # ── L5 功效闸：这个 n 能不能分辨要测的 δ（台账 §128.5 / §129.1）
    l5bad = _l5_validate(a.eval_n, a.baseline_rate, a.expected_effect, a.pi_max)
    if l5bad:
        fails.extend(l5bad)
    else:
        pc = power_check(a.eval_n, a.baseline_rate, a.expected_effect, a.pi_max)
        rec["power"] = pc
        print("L5 功效：n=%d · 基线 p=%.4f · 目标 q=%.4f · δ=%.4f · π=%s(%.6f) ⇒ MDE=%.6f"
              % (pc["n"], pc["p_base"], pc["q_target"], pc["delta"],
                 "显式" if a.pi_max is not None else "coupling界",
                 pc["pi_used"], pc["mde"]))
        if a.pi_max is None:
            print("   ⚠ 第二个口径（⛔ 必须并摆）：尺发布时用的 π=%.6f（%s）⇒ MDE=%.6f"
                  % (pc["producer_pi_max"], pc["producer_pi_max_source"],
                     pc["mde_at_producer_pi_max"]))
        if not pc["delta_ge_mde"]:
            fails.append(
                "L5 δ=%.6f < MDE=%.6f（n=%d, π=%.6f, %s ⇒ MDE 小于 δ 才可判）"
                "—— 这个 n 在最坏 π 下**分辨不了**声明要测的效应；"
                "要么扩大 n，要么把声明改成 ≥%.6f 的效应"
                % (pc["delta"], pc["mde"], pc["n"], pc["pi_used"],
                   pc["pi_used_source"], pc["mde"]))
        else:
            print("✅ L5 δ=%.6f ≥ MDE=%.6f ⇒ 该 n 分辨得了声明的效应"
                  "（⚠ 只是**上界口径**：π 更小时 MDE 更小，⛔ 不保证实测一定显著）"
                  % (pc["delta"], pc["mde"]))

    rec.update({"base": a.base, "seed": a.seed, "seq": a.seq, "accum": a.accum, "epochs": a.epochs,
                "corpus": str(corpus), "out": str(out), "budget_h": a.budget_h,
                "projected_h": proj_h,
                "projection_class_counts": (d.get("_projection") or {}).get("class_counts"),
                "rate_s_per_kTok": d.get("_rate_s_per_kTok"),
                "rate_provenance": prov,
                "rates_log": a.rates_log,
                "corpus_sha256": {p.name: _sha(p) for p in sorted(corpus.glob("*.jsonl"))}})
    print("投影 = %.1f h · 预算 = %.1f h · 分档 %s"
          % (proj_h, a.budget_h, rec["projection_class_counts"]))
    if proj_h is None or proj_h > a.budget_h:
        fails.append("L1 投影 %.1f h > 预算 %.1f h" % (proj_h or -1, a.budget_h))

    # ── L4（可选）显存/漂移探针
    if a.with_gpu_probe:
        r = subprocess.run([PY, "-X", "utf8", "scripts/mc4_preflight_gate.py",
                            "--corpus-dir", str(corpus), "--budget-h", str(a.budget_h)],
                           cwd=str(REPO), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        print((r.stdout or "")[-1200:])
        if r.returncode != 0:
            fails.append("L4 预检探针 rc=%d" % r.returncode)
        rec["gpu_probe_rc"] = r.returncode
    else:
        # ⛔ 不跑的闸必须**说出来**，不许让它看起来像跑过了
        print("⚠ L4 探针**未跑**（没给 --with-gpu-probe）⇒ 本闸只做了墙钟投影，⛔ 不保证不 OOM/不漂")
        rec["gpu_probe_rc"] = None
        rec["verdict_note"] = "NO_HW_PROBE"   # ← null 有自己的名字，⛔ 不许被读成「探针跑过且绿」

    if fails:
        rec["verdict"] = "REJECTED"
        rec["fails"] = fails
        if a.dry_run:
            print("（--dry-run ⇒ 不写记录）")
        return _die("起臂被拒", fails)

    # ⭐ 两值都算「通过」，但 null 必须有自己的名字：`APPROVED` 只能表示「探针真跑过且 rc=0」
    _g = rec.get("gpu_probe_rc")
    rec["verdict"] = ("APPROVED" if (isinstance(_g, int) and not isinstance(_g, bool))
                      else "APPROVED_NO_PROBE")
    if a.dry_run:
        print("✅ 过闸（--dry-run ⇒ 不起进程、不写记录）")
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        return 0

    # ── 起进程
    out.mkdir(parents=True, exist_ok=True)
    logp = out / "train.log"
    cmd = [PY, "-X", "utf8", "scripts/mc4_qlora_train.py",
           "--corpus", str(corpus), "--out", str(out),
           "--config", "full", "--seed", str(a.seed), "--base", a.base,
           "--epochs", str(a.epochs), "--ckpt-every", str(a.ckpt_every)]
    if a.resume:
        cmd.append("--resume")
    env = dict(os.environ)
    env["CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    fh = open(logp, "ab")
    p = subprocess.Popen(cmd, cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=fh,
                         stderr=subprocess.STDOUT, creationflags=DETACHED, close_fds=True, env=env)
    rec["pid"] = p.pid
    rec["cmd"] = cmd
    (out / "LAUNCH_RECORD.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✅ 已起 pid=%d · 日志 %s · 记录 %s" % (p.pid, logp, out / "LAUNCH_RECORD.json"))
    return 0


def _selftest() -> int:
    """四向自证。⛔ 单一方向不算；⭐ 入口条件不成立那一脚也必须变红。"""
    corpus = REPO / "logs/tmp/_mc4/r2_corpus_20261027/d1_mix"
    log = REPO / "logs/tmp/_mc4/r2_d1_20261028/detached_d1_train.log"
    if not corpus.is_dir() or not log.exists():
        print("⚠ 缺自证素材（语料或日志）⇒ 判不了，⛔ 不是通过")
        return 2

    PI = 2.0 / 3.0
    L5_OK = ["--eval-n", "240", "--baseline-rate", repr(PI), "--expected-effect", "0.15"]

    def run(budget, extra):
        argv = sys.argv
        try:
            sys.argv = (["x", "--corpus", str(corpus),
                         "--out", str(REPO / "logs/tmp/_mc4/_selftest_out"),
                         "--rates-log", str(log), "--budget-h", str(budget), "--dry-run"] + extra)
            return main()
        finally:
            sys.argv = argv

    print("── 自证 A：预算 999 h · L5 齐全（应放行）")
    rc_ok = run(999, L5_OK)
    print("── 自证 B：预算 0.01 h · L5 齐全（应被 L1 拒）")
    rc_bad = run(0.01, L5_OK)
    print("── 自证 C：预算 999 h · n=48 同 δ=0.15（应被 L5 拒）")
    rc_l5 = run(999, ["--eval-n", "48", "--baseline-rate", repr(PI), "--expected-effect", "0.15",
                      "--pi-max", repr(PI)])
    print("── 自证 D：预算 999 h · **不给** L5 三输入（应被 L5 拒：入口条件不成立）")
    rc_missing = run(999, [])
    print("── 自证 E：L5 与尺自己的发布值对拍（π=2/3）")
    m240 = power_check(240, PI, 0.15, PI)["mde"]
    m48 = power_check(48, PI, 0.15, PI)["mde"]
    print("   MDE(240)=%.6f（预注册 :87 发布值 0.147657）· MDE(48)=%.6f（发布值 0.330170）"
          % (m240, m48))
    e_ok = (round(m240, 6) == 0.147657 and round(m48, 6) == 0.330170)

    ok = (rc_ok == 0 and rc_bad == 2 and rc_l5 == 2 and rc_missing == 2 and e_ok)
    print("\n[selftest] 放行 rc=%d（期望 0）· 预算拒 rc=%d（期望 2）· 功效拒 rc=%d（期望 2）"
          "· 缺输入拒 rc=%d（期望 2）· 常数对拍 %s ⇒ %s"
          % (rc_ok, rc_bad, rc_l5, rc_missing, "✅" if e_ok else "⛔",
             "✅ 四向成立 + 常数与发布值逐位相同" if ok else "⛔ 闸没有区分度"))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
