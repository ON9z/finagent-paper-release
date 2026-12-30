# -*- coding: utf-8 -*-
r"""A/A 探针：判「同一对象 + 同一语料 + 同一问题 + greedy」**两次读数是否逐位相同**。

═══ 为什么非要有这一件（实测缺口，⛔ 不是设想）═══
2026-10-26 普查（`_stat_capability_trend_20261026.py`）在剔掉自家夹具后剩 **6 组「读数不一致」**，
逐组查写者自己声明的 tag 后，**没有一组是「同条件跑两次」**：
  · 4 组其实是 **3B vs 7B**（底模指纹 252 vs 196 层，被我压成一组）；
  · 5 件是 **5 条不同规则**（`rat_r3`/`ratrule3`/`student_rule_v3`/`student_rule_r2`/`echorule`）；
  · 其余是 `base/v1/v2` 与 `ruler3` / `labelArule3`。

⚠⚠ **订正（2026-10-26 16:0x）：我在这里先写过「greedy 可复现性一次都没被直接测过」—— 那是假的。**
盘上 8 天前就测过：`logs/tmp/_mc4/_sentence_runs/s2026101{5,6,7,8,9}_sentence_only.json`，
**5/5 seed × `same_raw 72/72` = `GREEDY_DETERMINISTIC`**，同一个 7B 学生 adapter、greedy、**逐字节**比。
生产者 `logs/tmp/_mc4/_student_v2_sentence_only.py:310` 的臂 `T2` 逐字就是「同 T 再跑一遍」。

⇒ **本件不是「第一次测决定论」，它只补上一个更窄的缺口：跨进程。**
那个已有测量是 `T` 与 `T2` 在**同一次运行、同一份已加载权重**上顺序跑完（`del model` 在所有臂之后，`:292`）
⇒ 它证明「两次**前向**相同」，⛔ 不证明「两次**独立进程**相同」（不同进程可有不同 kernel 选择/内存布局）。
本件 `--run` 调原装评测器**两次独立进程**，正是补这一格。
⚠ 且那个已有关键词**从未被喂过坏样本**（`grep selftest|negctl|已知坏` 只命中判断式本身）⇒ 它的绿**没被证过非平凡**；
  本件 `--selftest` 的三腿就是替这一类比较器补上「它会红」的证明。

═══ 判据（三值，⚠ 三值必须分开，⛔ 不许合并成红/绿）═══
- ✅ **IDENTICAL**：两件的 `detailed` 在同一臂上 **id 集合相同**，且每行的 `(ok, why)` **逐位相同**
- ⛔ **DIFFER**：id 集合相同，但有行的 `(ok, why)` 不同 ⇒ 列出前若干个差异题
- ?  **UNJUDGEABLE**：id 集合不同 / 臂对不上 / 文件读不了 ⇒ ⚠ **判不了 ≠ 通过**

⚠ 为什么比 `(ok, why)` 而不只比 acc：`acc` 相同可能掩盖**成对翻转互相抵消**
（一题由对变错、另一题由错变对 ⇒ 净差 0）。`why` 里带模型实际吐出的东西（`实得 'X'`），
所以它同时是「判决变没变」和「输出变没变」的粗证据。

═══ 两种用法 ═══
1. **比较已有产物**（⛔ 不需 GPU，可立刻自证）：
     python -X utf8 scripts/mc4_aa_probe.py --a <A.json> --b <B.json> [--arm R_nf4]
2. **真跑一次 A/A**（需**空闲** GPU；会调原装评测器两次）：
     python -X utf8 scripts/mc4_aa_probe.py --run --corpus evals/frozen/mc4_probe_v1 \
         --adapter logs/tmp/_mc4/_arms_7b/arms_L0/s20261019 --arms R_nf4 --allow-gpu
   ⭐ 探针**必须走被评对象的原装构造器**（同族记忆）：`--run` 只调 `scripts/mc4_probe_eval.py`，
     ⛔ 本件自己**不**加载模型、不自己判题。

rc: 0 = IDENTICAL · 1 = DIFFER · 2 = UNJUDGEABLE（⚠ 也非零：判不了不是通过）· 3 = 用法/环境错

═══ 自证（`--selftest`，⛔ 不需 GPU，3 腿三向夹逼）═══
1. 已知坏对（喂靶件 vs 基线，`ok` 被改 15 行）⇒ 必须 DIFFER（diff_ok=15 · diff_why=0）✅ 实测
2. 已知相同对（负控副本 vs 原件）⇒ 必须 IDENTICAL ✅ 实测
3. **只差 `why`** 对（现场造：基线改 1 行 `why`、`ok` 不动）⇒ 必须 DIFFER（diff_ok=0 · diff_why=1）✅ 实测
⭐ 三腿各堵一种退化比较器：**只看 `ok`** 的会漏掉第 3 腿（而「输出变了、判决没变」只有它能看见）；
   **恒 DIFFER** 的栽在第 2 腿；**恒 IDENTICAL** 的栽在第 1、3 腿。
⚠ 但**这三腿证明的是「比较器能红/能绿」，⛔ 不是「greedy 两次逐位相同」** —— 后者只能真跑 `--run`。
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
EVAL = REPO / "scripts" / "mc4_probe_eval.py"
TRAIN_PY = pathlib.Path(r"C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe")


def load(p: pathlib.Path) -> dict | None:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    return d if isinstance(d, dict) else None


def rows_of(d: dict, arm: str | None) -> tuple[str | None, dict[str, tuple[bool, str]]]:
    """取一臂的行。`arm=None` ⇒ 只在**恰好一个**臂时自动选它（⛔ 不猜）。"""
    det = d.get("detailed")
    if not isinstance(det, dict) or not det:
        det = d.get("details")
    if not isinstance(det, dict) or not det:
        return None, {}
    arms = [a for a, v in det.items() if isinstance(v, list) and v]
    if arm is None:
        if len(arms) != 1:
            return None, {}
        arm = arms[0]
    rows = det.get(arm)
    if not isinstance(rows, list):
        return None, {}
    per = {}
    for r in rows:
        if isinstance(r, dict) and r.get("id"):
            per[str(r["id"])] = (bool(r.get("ok")), str(r.get("why") or ""))
    return arm, per


def compare(a: pathlib.Path, b: pathlib.Path, arm: str | None) -> tuple[str, dict]:
    da, db = load(a), load(b)
    if da is None or db is None:
        return "UNJUDGEABLE", {"why": "有一件读不了或不是 JSON 对象：%s%s"
                                        % ("" if da else " A", "" if db else " B")}
    aa, pa = rows_of(da, arm)
    ab, pb = rows_of(db, arm)
    if not pa or not pb:
        return "UNJUDGEABLE", {"why": "取不到行（arm=%r / 文件里的臂=%s）"
                                        % (arm, sorted((da.get("detailed") or da.get("details") or {}).keys()))}
    if aa != ab:
        return "UNJUDGEABLE", {"why": "两次落在**不同臂**上：%r vs %r" % (aa, ab)}
    only_a = sorted(set(pa) - set(pb))
    only_b = sorted(set(pb) - set(pa))
    if only_a or only_b:
        return "UNJUDGEABLE", {"arm": aa, "only_a": only_a[:8], "only_b": only_b[:8],
                               "why": "id 集合不同（只在 A %d / 只在 B %d）⇒ ⛔ 不是「跑了一次两次」，"
                                      "是两个不同的题集" % (len(only_a), len(only_b))}
    common = sorted(set(pa) & set(pb))
    d_ok = [i for i in common if pa[i][0] != pb[i][0]]
    d_why = [i for i in common if pa[i][1] != pb[i][1]]
    rec = {"arm": aa, "n": len(common), "n_ok_a": sum(1 for i in common if pa[i][0]),
           "n_ok_b": sum(1 for i in common if pb[i][0]),
           "diff_ok": d_ok, "diff_why": d_why}
    if d_ok or d_why:
        return "DIFFER", rec
    return "IDENTICAL", rec


def selftest() -> int:
    """⭐ 自证：拿**已知坏样本**喂比较器，它必须红；拿**已知相同**的一对，它必须绿。

    ⚠ 这对样本是 2026-10 的（`_feed_echo_arm.py` 写的喂靶件 = 基线 run 改了 15 行 `ok`）。
      本函数的目的是证明**比较器会红**（准则 10），⛔ 不是断言这两个文件今天还在。
    """
    R = REPO / "logs" / "tmp" / "_mc4" / "_ruler_runs"
    bad_a = R / "_FEED_echo_arms_L0.json"
    bad_b = R / "s20261019_ruler3_arms_L0.json"
    same_b = REPO / "logs" / "tmp" / "_mc4" / "_negctl_alias_read" / "_ruler_runs" / \
        "s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json"
    same_a = REPO / "logs" / "tmp" / "_mc4" / "_ruler_runs" / \
        "s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json"
    cases = [("已知坏样本对（喂靶件 vs 基线，必须 DIFFER）", bad_a, bad_b, "R_nf4", "DIFFER"),
             ("已知相同对（负控副本 vs 原件，必须 IDENTICAL）", same_a, same_b, "R_nf4", "IDENTICAL")]
    fail = 0
    for label, a, b, arm, want in cases:
        if not a.exists() or not b.exists():
            print("⚠ 跳过（文件不在）：%s" % label)
            fail += 1
            continue
        got, rec = compare(a, b, arm)
        ok = got == want
        print("%s %-52s 期望=%-10s 实得=%-10s  差异题 ok=%d why=%d"
              % ("✅" if ok else "⛔", label, want, got,
                 len(rec.get("diff_ok") or []), len(rec.get("diff_why") or [])))
        if not ok:
            fail += 1

    # ── 第三条腿：**只改 `why`、⛔ 不动 `ok`** ⇒ 必须 DIFFER 且 diff_why≥1、diff_ok==0 ──
    # ⚠ 缺了这条腿，「`why` 变了也算不同」这句就**一次都没被喂过**：
    #   上面两对里第一对是 diff_ok=15/diff_why=0（喂靶件只改了 ok），第二对全同。
    #   ⇒ 若比较器**只看 ok**，上面 2/2 会全绿，而它恰好漏掉「输出变了但判决没变」那一半。
    # ⚠ 夹具写在 `_selftest/`（自家脚手架路径，非扫描面），⛔ 不写进 `_ruler_runs/`（准则 31）。
    leg3 = "已知「只差 why」对（改 1 行 why，ok 不变，必须 DIFFER）"
    if bad_b.exists():
        try:
            d = json.loads(bad_b.read_text(encoding="utf-8"))
            det = d.get("detailed") or {}
            rows = det.get("R_nf4") or []
            if rows:
                tgt = next((r for r in rows if r.get("ok")), rows[0])
                tgt["why"] = str(tgt.get("why") or "") + "【自证夹具：只改 why】"
                fix = REPO / "logs" / "tmp" / "_mc4" / "_selftest" / "_aa_why_only_variant.json"
                fix.parent.mkdir(parents=True, exist_ok=True)
                fix.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                got, rec = compare(bad_b, fix, "R_nf4")
                n_ok = len(rec.get("diff_ok") or [])
                n_why = len(rec.get("diff_why") or [])
                ok = got == "DIFFER" and n_why >= 1 and n_ok == 0
                print("%s %-52s 期望=%-10s 实得=%-10s  差异题 ok=%d why=%d  id=%s"
                      % ("✅" if ok else "⛔", leg3, "DIFFER", got, n_ok, n_why,
                         (rec.get("diff_why") or [None])[0]))
                if not ok:
                    fail += 1
            else:
                print("⚠ 跳过（基线里没行）：%s" % leg3)
                fail += 1
        except Exception as e:  # noqa: BLE001
            print("⚠ 跳过（造夹具失败 %s）：%s" % (type(e).__name__, leg3))
            fail += 1
    else:
        print("⚠ 跳过（基线不在）：%s" % leg3)
        fail += 1
    cases = cases + [(leg3, None, None, None, "DIFFER")]
    print("\n%s 自证 %d/%d" % ("✅" if fail == 0 else "⛔", len(cases) - fail, len(cases)))
    print("⚠ 措辞上限（2026-10-26 订正）：本次证明的只是「**比较器三向有牙**」。")
    print("   · 同进程决定论：**已被证**（`_sentence_runs/s2026101{5..9}` 5/5 × 72/72，逐字节）")
    print("   · **跨进程**决定论：**尚未**被证 —— 那才是 `--run` 要测的（需空闲 GPU）")
    return 0 if fail == 0 else 1


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--a")
    ap.add_argument("--b")
    ap.add_argument("--arm", default=None)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--allow-gpu", action="store_true")
    ap.add_argument("--corpus", default="evals/frozen/mc4_probe_v1")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--arms", default="R_nf4")
    # ⚠ 评测器必须用**训练 venv** 跑（`scripts/mc4_probe_eval.py` 自己 docstring 逐字「⛔ 用 venv 跑」）。
    #   ⛔ 别用 `sys.executable`：你若用系统 3.14 启动本件，它会把 3.14 传下去 ⇒ 没 torch ⇒ 白跑一次。
    ap.add_argument("--python", default=str(TRAIN_PY) if TRAIN_PY.exists() else sys.executable)
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.run:
        if not a.allow_gpu:
            print("⛔ 拒绝：`--run` 要占 GPU。先确认 GPU 空闲，再加 `--allow-gpu`。")
            return 3
        if not a.adapter:
            print("⛔ `--run` 需要 `--adapter`。")
            return 3
        tag = time.strftime("aa_%Y%m%d_%H%M%S")
        # ⛔ 必须落在 `_selftest/`（脚手架段，被 `mc4_identity.is_scaffold_relpath` 排除）：
        #    A/A 产物是**量具夹具，⛔ 不是能力读数**。若写在 `_mc4/` 根下，普查器会把它当学生产物扫进去，
        #    且它与真实运行**同 adapter / 同语料 / 同臂** ⇒ 直接并入同一组 —— 于是「探针自己」变成了证据
        #    （准则 31：输出物不得写进它自己的输入/扫描范围）。
        outdir = REPO / "logs" / "tmp" / "_mc4" / "_selftest"
        outdir.mkdir(parents=True, exist_ok=True)
        outs = [outdir / ("_aa_probe_%s_r%d.json" % (tag, i)) for i in (1, 2)]
        for i, out in enumerate(outs, 1):
            cmd = [a.python, "-X", "utf8", str(EVAL), "--corpus", a.corpus,
                   "--adapter", a.adapter, "--arms", a.arms, "--out", str(out)]
            print("[%d/2] 解释器 = %s" % (i, a.python), flush=True)
            print("      语料 = %s · 臂 = %s" % (a.corpus, a.arms), flush=True)
            rc = subprocess.call(cmd, cwd=str(REPO))
            print("     rc=%d（⚠ 这是 `%s` 的 rc）" % (rc, a.python))
            if rc != 0 or not out.exists():
                print("⛔ 第 %d 次没产出 ⇒ 判不了（⛔ 不算通过）" % i)
                return 2
        a.a, a.b = str(outs[0]), str(outs[1])

    if not (a.a and a.b):
        print("⛔ 用法：`--a/--b` 比较两件已有产物，或 `--run --adapter … --allow-gpu` 真跑两次，"
              "或 `--selftest`。")
        return 3

    verdict, rec = compare(pathlib.Path(a.a), pathlib.Path(a.b), a.arm)
    print("A = %s" % a.a)
    print("B = %s" % a.b)
    print("臂 = %s · n = %s · 答对数 A=%s B=%s" % (rec.get("arm", "?"), rec.get("n", "?"),
                                                rec.get("n_ok_a", "?"), rec.get("n_ok_b", "?")))
    print("判决 = **%s**" % verdict)
    if rec.get("why"):
        print("  理由：%s" % rec["why"])
    for k in ("only_a", "only_b"):
        if rec.get(k):
            print("  %s = %s" % (k, rec[k]))
    if rec.get("diff_ok"):
        print("  ⛔ (ok) 不同的题 %d 条：%s" % (len(rec["diff_ok"]), rec["diff_ok"][:12]))
    if rec.get("diff_why"):
        print("  ⚠ (why) 不同的题 %d 条：%s" % (len(rec["diff_why"]), rec["diff_why"][:12]))
    return {"IDENTICAL": 0, "DIFFER": 1}.get(verdict, 2)


if __name__ == "__main__":
    raise SystemExit(main())
