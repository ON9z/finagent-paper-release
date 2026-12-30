# -*- coding: utf-8 -*-
"""别名阶梯（L1 / L2a / L2b）的**读数器** —— 零 GPU，只读已落盘的产物。

口径唯一来源：`docs/alias-ladder-prereg-20261018.md`（§4 终点 · §6 自证）。
⛔ 本件不是闸、不改任何判决、不写任何臂目录；它只把产物读成预注册里那几行。

═══ 输入 ═══
· L0 基线 = S3 产物 `logs/tmp/_mc4/_sentence_runs/s{seed}_sentence_only.json`（臂 `A`）
  ⚠ 它就是 `distill_v2_magnet_v2_arm_7b` 在尺子 72 题上的读数 —— 预注册 §1 的「L0 逐格状态」同源。
· L1/L2 = `logs/tmp/_mc4/alias_ladder_runs/s{seed}_{arm}.json`（`_eval_alias_ladder_arm.py` 的产物）。

═══ 两根轴（⛔ 不另写尺子）═══
· 归一化 = 冻结 `evals/run.py:_norm` / `parse_json_reply`（逐字 import）。
· 工具轴 = 冻结 `_score_tool_call` 的 tool 分支；名称轴 = 它的 `args_any` 分支。
· **一致性闸**：冻结 scorer 的全判 ⟺ 两轴合成（`tool_ok and name_ok`）必须**逐格相等**，
  不相等 ⇒ ⛔ 口径不一致，**归因与主读数作废**（rc=2）。

═══ 预注册 §6 的两条自证（⛔ 必须在任何 L1/L2 读数之前跑过）═══
  ① L0 的（A, A）⇒ 净修复 **恰好 0** · 改坏 **恰好 0** · 分母 360。
     ⚠ 它只验**配对对齐**（id 集、seed 循环、臂标签）—— ⛔ 它验不了轴定义（恒等式，准则 06）。
  ② L0 的（A, T）⇒ 必须复现 **净修复 10 · 改坏 1 · 分母 360**（S3 已实测）：

跑法： python -X utf8 scripts/_alias_ladder_read_20261018.py
       python -X utf8 scripts/_alias_ladder_read_20261018.py --selftest-only
退出码：0 = 自证过 且（有产物时）一致性闸过；2 = 自证/一致性闸不过；3 = 自证过但 L1/L2 产物还没有。
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import random
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
D = REPO / "logs/tmp/_mc4"
SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019]

sys.path.insert(0, str(REPO / "evals"))
import run as EV                                                # noqa: E402

TEMPLATES = ["{W}行业有哪些股票？", "列出{W}行业的所有成分股。",
             "{W}这个行业包含哪些标的？", "{W}行业下的所有个股。"]
PH_NAMES = ["P1", "P2", "P3", "P4"]
INJECTED = {"P1", "P2"}          # 训练注入过的句式（§4.3）

MAIN_WORDS = {"面板": ("电子", "name"), "信创": ("计算机", "joint")}
GUARD_WORDS = {"白酒": "食品饮料", "芯片": "电子", "地产": "房地产", "家电": "家用电器"}
# §4.1：L0 基线（实测，写进预注册；本件**重算**后必须与它相等，⛔ 不许直接抄）
L0_EXPECT = {"面板": 2, "信创": 8, "白酒": 20, "芯片": 20, "地产": 20, "家电": 20}


# ── 尺子的题面元数据（词 / 句式 / 目标名）────────────────────────────────
def load_ruler(ruler_path) -> dict:
    out = {}
    for ln in ruler_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        t = json.loads(ln)
        tail = t["input"].strip().splitlines()[-1]
        ph = None
        for i, tpl in enumerate(TEMPLATES):
            pre, post = tpl.split("{W}")
            if tail.startswith(pre) and tail.endswith(post):
                ph = PH_NAMES[i]
                break
        assert ph is not None, "认不出句式：%r" % tail
        word = t["slots"]["industry"]
        tgt = t["criteria"]["args_any"][0]["industry"]
        assert tgt == t["slots"]["sw"], (t["id"], tgt, t["slots"]["sw"])
        out[t["id"]] = {"task": t, "word": word, "ph": ph, "target": tgt}
    assert len(out) == 72, len(out)
    return out


def axes(task, raw):
    """→ (tool_ok, name_ok)。⚠ 工具错时名称轴**不可观测** ⇒ 记 False（保守，⛔ 不猜）。"""
    resp = EV.parse_json_reply(raw) if isinstance(raw, str) else None
    if not isinstance(resp, dict):
        return False, False
    crit = task["criteria"]
    tool = resp.get("tool")
    accepted = crit.get("tools") or [crit["tool"]]
    tool_ok = isinstance(tool, str) and EV._norm(tool) in {EV._norm(x) for x in accepted}
    args = resp.get("args") if isinstance(resp.get("args"), dict) else {}
    name_ok = all(k in args and EV._norm(args[k]) == EV._norm(v)
                  for k, v in crit["args_any"][0].items())
    return tool_ok, name_ok


def pair(ok_a: dict, ok_b: dict):
    assert set(ok_a) == set(ok_b), "两臂的 id 集合不同"
    fix = sum(1 for i in ok_a if not ok_a[i] and ok_b[i])
    reg = sum(1 for i in ok_a if ok_a[i] and not ok_b[i])
    return fix, reg, len(ok_a)


def boot_ci(vals_by_seed: dict, reps: int = 10000, seed: int = 20261018):
    """按 seed 分块的 bootstrap（重抽 5 个 seed 块）。返回 (点估计, lo, hi)。"""
    keys = sorted(vals_by_seed)
    allv = [v for k in keys for v in vals_by_seed[k]]
    point = sum(allv) / len(allv) if allv else float("nan")
    rng = random.Random(seed)
    means = []
    for _ in range(reps):
        draw = [rng.choice(keys) for _ in keys]
        pool = [v for k in draw for v in vals_by_seed[k]]
        means.append(sum(pool) / len(pool))
    means.sort()
    return point, means[int(0.025 * reps)], means[int(0.975 * reps) - 1]


def _state(t, n):
    return ("T" if t else "F") + ("T" if n else "F")


def verdict_and_guards(A2, word_cells, verdicts):
    """→ (判决那一行文本, [守卫行文本…])。

    ⚠ 为什么单独成函数（2026-10-20 22:3x）：预注册 §4.1 守卫行逐字
    「任一下降 ⇒ 报回归，**不许吞**」。原实现在判决行**之后**另起一行打守卫，
    而引判决的人（`grep L1_PASS` 就停）会把它吞掉 ⇒ 守卫回归与 L1_PASS 可以并存而不被看见。
    现在守卫**先算**、回归**并进判决那一行**；单独成函数是为了能被已知坏样本直接喂靶
    （准则 10：没喂过坏样本的守卫不算验证过）。
    """
    guard = {}
    for w, tgt in GUARD_WORDS.items():
        cells = word_cells(w)
        val = sum(1 for s in sorted(A2["L1"]) for i in cells
                  if A2["L1"][s][i][0] and A2["L1"][s][i][1]) if A2["L1"] else 0
        n = len(A2["L1"]) * len(cells) if A2["L1"] else 0
        guard[w] = (tgt, val, n)
    gdrop = ["%s %d/%d（L0 20/20）" % (w, val, n)
             for w, (_t, val, n) in guard.items() if n and val != n]
    line = "  ⇒ 判决 = %s%s" % (
        "L1_PASS" if all(v == "成功" for v in verdicts.values())
        else ("L1_PARTIAL" if any(v == "成功" for v in verdicts.values()) else "L1_FAIL"),
        ("  ⛔ 但守卫回归（预注册 §4.1「任一下降 ⇒ 报回归，不许吞」）：" + " · ".join(gdrop))
        if gdrop else "")
    glines = ["  [守卫] %-4s → %-6s L1 联合 %d/%d %s"
              % (w, tgt, val, n, "✓" if val == n else "⛔ 回归，不许吞")
              for w, (tgt, val, n) in guard.items()]
    return line, glines


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest-only", action="store_true")
    ap.add_argument("--boot-reps", type=int, default=10000)
    ap.add_argument("--mc4-dir", default=str(D),
                    help="只给负控用：指向 `_sentence_runs/` 与 `alias_ladder_runs/` 的父目录")
    a = ap.parse_args()

    d = pathlib.Path(a.mc4_dir).resolve()
    runs = d / "_sentence_runs"
    ladder = d / "alias_ladder_runs"
    ruler_p = runs / "corpus" / "contract_collq" / "tasks.jsonl"
    print("[根] %s" % d)
    ruler = load_ruler(ruler_p)
    fails = 0

    # ── 载入 L0（S3）─────────────────────────────────────────────────────
    l0 = {}
    for s in SEEDS:
        p = runs / ("s%d_sentence_only.json" % s)
        if not p.exists():
            print("⛔ 缺 L0 产物 %s" % p)
            return 2
        l0[s] = json.loads(p.read_text(encoding="utf-8"))
    ids = sorted(ruler)
    for s in SEEDS:
        assert sorted(l0[s]["items"]["A"]) == ids, "seed %d 的 id 集与尺子不同" % s

    # 两轴重算（L0 的 A / T 两臂）
    ax = {s: {arm: {} for arm in ("A", "T")} for s in SEEDS}
    mismatch = 0
    for s in SEEDS:
        for arm in ("A", "T"):
            for i in ids:
                x = l0[s]["items"][arm][i]
                t_ok, n_ok = axes(ruler[i]["task"], x["raw"])
                ax[s][arm][i] = (t_ok, n_ok)
                if bool(x["ok"]) != (t_ok and n_ok):
                    mismatch += 1
    n_cell = len(SEEDS) * 72
    print("[一致性闸] 冻结 scorer 全判 vs 两轴重算（L0 的 A+T 两臂）：相等 %d / %d %s"
          % (2 * n_cell - mismatch, 2 * n_cell, "✓" if mismatch == 0 else "⛔"))
    if mismatch:
        print("  ⛔ 口径不一致 ⇒ 下面的读数与归因一律作废（rc=2）")
        fails += 1

    okA = {s: {i: bool(l0[s]["items"]["A"][i]["ok"]) for i in ids} for s in SEEDS}
    okT = {s: {i: bool(l0[s]["items"]["T"][i]["ok"]) for i in ids} for s in SEEDS}

    # ── §6 自证 ①：(A, A) ⇒ 0 / 0 / 360 ─────────────────────────────────
    f1 = r1 = c1 = 0
    for s in SEEDS:
        f, r, c = pair(okA[s], okA[s])
        f1 += f; r1 += r; c1 += c
    st1 = (f1 == 0 and r1 == 0 and c1 == 360)
    print("\n[自证①] L0（A, A）⇒ 净修复 %d · 改坏 %d · 分母 %d ⇒ %s"
          % (f1, r1, c1, "PASS" if st1 else "⛔ FAIL"))
    print("  ⚠ 它按预注册原文写成 (A, A)，而这在结构上是**恒等式** ⇒ 只验「配对逐层对齐」"
          "（id 集 / seed 循环 / 臂标签），⛔ 验不了轴定义。")
    fails += 0 if st1 else 1

    # ── §6 自证 ①b：跨源「什么都没动」—— L0 产物 vs 冻结件的存盘读数 ──────
    #   ⭐ ①a 是恒等式（准则 06：它不会为假）⇒ 另加这条**可失败**的同一件事：
    #      同一批 72 题，S3 产物说 ok，而全尺跑的存盘件（`_ruler_runs/`）也说了 ok 吗？
    #   实测（2026-10-18 02:5x）5 seed 逐题 72/72 全等；任一条翻面 ⇒ 这条会红。
    run_dir = d / "_ruler_runs"
    mag = "distill_v2_magnet_v2_arm_7b"
    agree_x = tot_x = 0
    for s in SEEDS:
        p = run_dir / ("s%d_ruler2_%s.json" % (s, mag))
        if not p.exists():
            print("  ⛔ 缺跨源存盘件 %s" % p)
            fails += 1
            continue
        sd = json.loads(p.read_text(encoding="utf-8"))
        stored = {x["id"]: bool(x["ok"]) for x in sd["detailed"]["R_nf4"] if x["id"] in ruler}
        n = sum(1 for i in ruler if stored.get(i) == okA[s][i])
        agree_x += n; tot_x += len(ruler)
        print("  s%d 跨源逐题一致 %d/%d" % (s, n, len(ruler)))
    st1b = (tot_x == 360 and agree_x == 360)
    print("[自证①b] L0 产物 vs 冻结存盘件：%d/%d ⇒ %s"
          % (agree_x, tot_x, "PASS" if st1b else "⛔ FAIL（两份读数不是同一件事）"))
    fails += 0 if st1b else 1

    # ── §6 自证 ②：(A, T) ⇒ 10 / 1 / 360 ────────────────────────────────
    f2 = r2 = c2 = 0
    for s in SEEDS:
        f, r, c = pair(okA[s], okT[s])
        f2 += f; r2 += r; c2 += c
    st2 = (f2 == 10 and r2 == 1 and c2 == 360)
    print("[自证②] L0（A, T）⇒ 净修复 %d · 改坏 %d · 分母 %d ⇒ %s（预注册要求 10 / 1 / 360）"
          % (f2, r2, c2, "PASS" if st2 else "⛔ FAIL"))
    fails += 0 if st2 else 1

    if fails:
        print("\n⛔ 自证/一致性闸不过 ⇒ ⛔ 不许拿本件读 L1/L2。rc=2")
        return 2
    if a.selftest_only:
        print("\n[自证] 两条都过（--selftest-only ⇒ 不读主读数）")
        return 0

    # ── L0 逐词重算（⛔ 不抄预注册）──────────────────────────────────────
    print("\n[L0 基线] 逐词重算（20 格/词 = 4 句式 × 5 seed）")
    l0_axis = {}
    for w, (tgt, kind) in MAIN_WORDS.items():
        cells = [i for i in ids if ruler[i]["word"] == w]
        assert len(cells) == 4
        for s in SEEDS:
            pass
        tt = sum(1 for s in SEEDS for i in cells if ax[s]["A"][i][0])
        nn = sum(1 for s in SEEDS for i in cells if ax[s]["A"][i][1])
        jj = sum(1 for s in SEEDS for i in cells if ax[s]["A"][i][0] and ax[s]["A"][i][1])
        val = nn if kind == "name" else jj
        l0_axis[w] = (tt, nn, jj)
        print("  %-4s → %-6s 工具轴 %2d/20 · 名称轴 %2d/20 · 联合 %2d/20 ⇒ 预注册记 %d %s"
              % (w, tgt, tt, nn, jj, L0_EXPECT[w],
                 "✓" if val == L0_EXPECT[w] else "⛔ 与预注册不符（口径漂了）"))
        fails += 0 if val == L0_EXPECT[w] else 1
    for w, tgt in GUARD_WORDS.items():
        cells = [i for i in ids if ruler[i]["word"] == w]
        jj = sum(1 for s in SEEDS for i in cells if ax[s]["A"][i][0] and ax[s]["A"][i][1])
        print("  %-4s → %-6s 联合 %2d/20 ⇒ 预注册记 %d %s"
              % (w, tgt, jj, L0_EXPECT[w], "✓" if jj == L0_EXPECT[w] else "⛔"))
        fails += 0 if jj == L0_EXPECT[w] else 1
    if fails:
        print("\n⛔ L0 重算与预注册不符 ⇒ 口径漂了，⛔ 不读 L1/L2。rc=2")
        return 2

    # ── 主读数：有产物才读 ───────────────────────────────────────────────
    have = {}
    for arm in ("L1", "L2a", "L2b"):
        got, miss = {}, []
        for s in SEEDS:
            p = ladder / ("s%d_%s.json" % (s, arm))
            if p.exists():
                got[s] = json.loads(p.read_text(encoding="utf-8"))
            else:
                miss.append(s)
        have[arm] = (got, miss)
        print("\n[产物] %-4s 在盘 %d/5 seed %s" % (arm, len(got), ("缺 %s" % miss) if miss else ""))

    if not any(have[x][0] for x in have):
        print("\n⇒ 自证两条都过；L1/L2 产物**还没有**（零成本，等训练）。rc=3")
        return 3

    def arm_axes(art, s):
        out = {}
        for i in ids:
            x = art["items"][i]
            t_ok, n_ok = axes(ruler[i]["task"], x["raw"])
            if bool(x["ok"]) != (t_ok and n_ok):
                return None
            out[i] = (t_ok, n_ok)
        return out

    A2 = {}
    for arm in ("L1", "L2a", "L2b"):
        got, miss = have[arm]
        A2[arm] = {}
        for s, art in got.items():
            z = arm_axes(art, s)
            if z is None:
                print("  ⛔ %s seed %d 的两轴重算与冻结 scorer 不一致 ⇒ 该臂归因作废" % (arm, s))
                fails += 1
            else:
                A2[arm][s] = z

    def word_cells(w):
        return [i for i in ids if ruler[i]["word"] == w]

    # ── 分母钉死（预注册 §4.1：20 格/词 = 5 seed × 4 句式）─────────────────
    #   原实现把阈值（≥16 / ≥10）钉死，却让分母 `n = len(A2[arm]) * 4` 随**在盘的 seed 数**缩水：
    #   只到 2/5 seed ⇒ n=8 ⇒「≥16」结构上不可达 ⇒ 输出成「不生效 ⇒ L1_FAIL」，
    #   读起来像一次真失败，而它是一次**【没跑完】**（⭐ 准则：「剔失败项出判据域 ⇒ 判据变恒假」）。
    #   预注册 §4.5 对同类不全的裁决逐字是「不可判读（不是失败、不是作废，是**判不了**）」
    #   ⇒ 把同一口径用在分母上。⛔ 不改任何阈值；只拒绝在分母 ≠ 20 时出**判决**。
    short = {arm: sorted(A2[arm]) for arm in ("L1", "L2a", "L2b")
             if 0 < len(A2[arm]) < len(SEEDS)}

    def _why(arm):
        """⚠ 两种「不到 5」必须分开说：文件**没在盘** vs 在盘但两轴重算不一致（后者上面已打 ⛔）。"""
        miss = have[arm][1]
        return ("缺 seed %s" % miss) if miss else \
               ("在盘 %d/5，但其中 %d 个 seed 两轴重算与冻结 scorer 不一致（见上 ⛔）"
                % (len(have[arm][0]), len(have[arm][0]) - len(A2[arm])))

    if "L1" in short:
        print("\n⛔ L1 产物只到 %d/%d seed（可用 seed %s · %s）⇒ 分母 ≠ 5 seed × 4 句式 = 20 格/词"
              "（预注册 §4.1 定死）" % (len(A2["L1"]), len(SEEDS), short["L1"], _why("L1")))
        print("   ⇒ **判不了**（rc=3）—— ⛔ 不是「不生效」、⛔ 不是蒸馏失败。补齐缺失 seed 再读。")
        return 3
    for arm in short:
        print("  ⚠ %s 只到 %d/%d seed ⇒ 该臂的 §4.4/L2 读数一律 **判不了**"
              "（⛔ 不缩小分母去算）" % (arm, len(A2[arm]), len(SEEDS)))

    def arm_val(arm, s, i, kind):
        t_ok, n_ok = A2[arm][s][i]
        return n_ok if kind == "name" else (t_ok and n_ok)

    # ── §4.1 阳性对照（L1）──────────────────────────────────────────────
    verdicts = {}
    if A2["L1"]:
        ss = sorted(A2["L1"])
        print("\n[§4.1 阳性对照 · L1] 分母 = %d seed × 4 句式 = %d 格/词" % (len(ss), 4 * len(ss)))
        for w, (tgt, kind) in MAIN_WORDS.items():
            cells = word_cells(w)
            n = len(ss) * len(cells)
            val = sum(1 for s in ss for i in cells if arm_val("L1", s, i, kind))
            l0v = sum(1 for s in ss for i in cells
                      if (ax[s]["A"][i][1] if kind == "name" else (ax[s]["A"][i][0] and ax[s]["A"][i][1])))
            reg = sum(1 for s in ss for i in cells
                      if (ax[s]["A"][i][1] if kind == "name" else (ax[s]["A"][i][0] and ax[s]["A"][i][1]))
                      and not arm_val("L1", s, i, kind))
            tool_ok_n = sum(1 for s in ss for i in cells if A2["L1"][s][i][0])
            if val >= 16 and reg == 0:
                v = "成功"
            elif val >= 16:
                # ⚠ 预注册的「成功」是合取（≥16 **且** 改坏=0）⇒ 这一格落在表的缝里。
                #   ⛔ 不擅自判成功；按「部分」记并**在这一行显式写出原因**。
                v = "部分（≥16 但改坏 %d > 0 ⇒ 按预注册不能算成功）" % reg
            elif val >= 10:
                v = "部分"
            else:
                v = "不生效"
            verdicts[w] = v
            print("  %-4s（%s轴）L0 %2d/%d → L1 %2d/%d · 改坏 %d · 工具轴可观测 %d/%d ⇒ **%s**"
                  % (w, kind, l0v, n, val, n, reg, tool_ok_n, n, v))
        # 守卫词 —— ⚠ **先算**，并把回归**并进判决那一行**。
        #   预注册 §4.1 守卫行逐字：「任一下降 ⇒ 报回归，**不许吞**」。
        #   原来它只在判决**之后**独立打一行 ⇒ 引判决的人（grep `L1_PASS` 就停）会把它吞掉。
        line, glines = verdict_and_guards(A2, word_cells, verdicts)
        print(line)
        for g in glines:
            print(g)

    # ── §4.2 配对净修复 + 区间（两词合并）────────────────────────────────
    if A2["L1"]:
        ss = sorted(A2["L1"])
        per_seed = {}
        for s in ss:
            per_seed[s] = []
            for w, (tgt, kind) in MAIN_WORDS.items():
                for i in word_cells(w):
                    b = (ax[s]["A"][i][1] if kind == "name"
                         else (ax[s]["A"][i][0] and ax[s]["A"][i][1]))
                    per_seed[s].append(int(arm_val("L1", s, i, kind)) - int(b))
        pt, lo, hi = boot_ci(per_seed, reps=a.boot_reps)
        print("\n[§4.2 主终点] 两词合并的配对净修复（L1 − L0）= %+.4f · 95%% 区间 [%+.4f, %+.4f]"
              % (pt, lo, hi))
        print("  ⚠ n=5 的符号检验地板 = 1/32（单侧）⇒ ⛔ 不报 p 值、⛔ 不写「显著」")

        # ── §4.3 句式桶 ──────────────────────────────────────────────────
        print("\n[§4.3 机制拆分] 注入桶 P1/P2 vs 未注入桶 P3/P4（每词各 10 格/桶）")
        for w, (tgt, kind) in MAIN_WORDS.items():
            for label, phs in (("注入 P1/P2", INJECTED), ("未注入 P3/P4", {"P3", "P4"})):
                cells = [i for i in word_cells(w) if ruler[i]["ph"] in phs]
                d = sum(1 for s in ss for i in cells
                        if arm_val("L1", s, i, kind)
                        and not (ax[s]["A"][i][1] if kind == "name"
                                 else (ax[s]["A"][i][0] and ax[s]["A"][i][1])))
                print("  %-4s %-12s 净修复 %d / %d 格" % (w, label, d, len(ss) * len(cells)))
        tot_in = sum(1 for w, (tgt, kind) in MAIN_WORDS.items() for s in ss
                     for i in word_cells(w) if ruler[i]["ph"] in INJECTED
                     and arm_val("L1", s, i, kind)
                     and not (ax[s]["A"][i][1] if kind == "name"
                              else (ax[s]["A"][i][0] and ax[s]["A"][i][1])))
        tot_out = sum(1 for w, (tgt, kind) in MAIN_WORDS.items() for s in ss
                      for i in word_cells(w) if ruler[i]["ph"] not in INJECTED
                      and arm_val("L1", s, i, kind)
                      and not (ax[s]["A"][i][1] if kind == "name"
                               else (ax[s]["A"][i][0] and ax[s]["A"][i][1])))
        tot = tot_in + tot_out
        if tot:
            frac_in = tot_in / tot
            mech = ("模板匹配" if frac_in >= 0.80 else ("映射" if (1 - frac_in) >= 0.50 else "机制未定"))
            print("  ⇒ 净修复合计 %d：注入桶 %d（%.0f%%）· 未注入桶 %d ⇒ **%s**"
                  % (tot, tot_in, 100 * frac_in, tot_out, mech))
        else:
            print("  ⇒ 净修复合计 0 ⇒ 机制**判不了**（⛔ 不写成「映射失败」）")

    # ── §4.4 L2a − L2b（唯一可读量）──────────────────────────────────────
    if A2["L2a"] and A2["L2b"] and "L2a" not in short and "L2b" not in short:
        ss = sorted(set(A2["L2a"]) & set(A2["L2b"]))
        print("\n[§4.4 别名臂] 唯一可读量 = L2a − L2b（同标签 vs 异标签）· seed 交集 %d/5" % len(ss))
        for w, (tgt, kind) in MAIN_WORDS.items():
            per_seed = {}
            for s in ss:
                per_seed[s] = [int(arm_val("L2a", s, i, kind)) - int(arm_val("L2b", s, i, kind))
                               for i in word_cells(w)]
            pt, lo, hi = boot_ci(per_seed, reps=a.boot_reps)
            print("  %-4s（%s轴）L2a − L2b = %+.4f · 95%% 区间 [%+.4f, %+.4f]"
                  % (w, kind, pt, lo, hi))
        print("  ⚠ 探索性：⛔ 不设成功阈值、⛔ 不二选一报")
    else:
        print("\n[§4.4] L2a / L2b 产物不全 ⇒ 别名臂读数**不可判读**（不是失败）"
              + ("（该臂 seed 不全 ⇒ 分母 ≠ 20）" if short else ""))

    # ── §4.5 操纵检查（8 个探针）─────────────────────────────────────────
    print("\n[§4.5 操纵检查] 每个别名：名称轴在 ≥4/5 个 seed 上对 ⇒ 学会了")
    for arm in ("L2a", "L2b"):
        got = have[arm][0]
        if not got:
            continue
        print("  %s" % arm)
        by_word = collections.defaultdict(dict)
        for s, art in got.items():
            for pid, x in art.get("probes", {}).items():
                t_ok, n_ok = axes({"criteria": {"tool": "get_industry_stocks",
                                                "args_any": [{"industry": x["industry"]}]}},
                                  x["raw"])
                by_word[x["word"]][s] = n_ok
        for w, d in sorted(by_word.items()):
            npass = sum(1 for v in d.values() if v)
            if len(d) < len(SEEDS):
                # §4.5 逐字「≥4/5 个 seed ⇒ 学会了」⇒ 分母是 5。2/2 也叫「学会了」是本件自己的假阳性。
                print("    %-6s 名称轴 %d/%d seed ⇒ ⛔ 判不了（seed 不全，§4.5 的分母是 5）"
                      % (w, npass, len(d)))
                continue
            print("    %-6s 名称轴 %d/%d seed ⇒ %s"
                  % (w, npass, len(d), "学会了" if npass >= 4 else "⛔ 不可判读（不是失败）"))
    print("  ⛔ 探针不进主终点")

    if fails:
        print("\n⛔ 有 %d 处不一致 ⇒ 上面受影响的部分作废。rc=2" % fails)
        return 2
    print("\n⇒ 自证两条过 · 一致性闸过 · 读数见上。rc=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
