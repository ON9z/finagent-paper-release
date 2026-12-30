# -*- coding: utf-8 -*-
"""MC-4 · **磁铁臂判决器** —— 逐字实现 `docs/audit-20261014/mc4-magnet-prereg-20261014.md` §2–§4。

═══ 它读什么（⛔ 只读 · ⛔ 不重跑任何模型 · ⛔ 不改任何冻结件）═══
  · 尺子答案键：`logs/tmp/_mc4/hard_ruler_v1/tasks.jsonl`（`sub_axis` + `slots.sw` + `criteria`）
  · 臂产物：`logs/tmp/_mc4/_ruler_runs/s<seed>_<tag>_<臂名>.json`
      - 磁铁臂 tag=`ruler`（新尺）/`cf{5,6,7}`（回归守卫）
      - 对照臂（ctrl8）tag=`ruler` 落 `_ruler_runs/`；其 cf 在**它自己的目录**
        `<arm>/s<seed>_evalcf<v>.json`（ctrl8 链的命名，⛔ 不是我选的）
  · 老师参照：`hard_ruler_v1/META.json`（判据 B 用 · ⚠ 只在判据 A WIN 之后才允许读出来报）
引擎侧来源 = `scripts/mc4_probe_eval.py`（冻结）的 `--out` 产物，`detailed` 记录形如
`{"id","type","ok","why"}`。

═══ ⚠ 口径的**物证边界**（未核就写未核 · 准则 08）═══
老师那半的 `strict` 口径来自 `mc4-strict-rescore.py` 对 **run json 的 `raw` 字段**再评。
⭐ 而**本地引擎**（`scripts/mc4_probe_eval.py`）**不落 `raw`** —— 它的 `detailed` 只有 `why`。
⇒ 本件对**学生臂**的 `strict` 只能从 `why` 文本里读回「模型实际写的 `industry`」：
   · `ok=True` 时 `why` = `工具与参数都对（命中 args_any 之一: {'industry': '白酒'}）`
     ⇒ **命中的那个 combo 就是模型写的值**（`_score_tool_call` 只在命中时打印它）✓
   · `ok=False` 的三种 `why` 一律 ⇒ `strict=False`（工具错 / 参数不匹配 / 不是 JSON）
   ⛔ **只解析 pass 分支**：fail 分支的 `why` 先打印【可接受列表】再打印【实得】
      ⇒ 裸正则必然取到**列表里的第一个**（正是"该判违约"的那个）⇒ 准则 22 的坑。
   ⚠ 解析不出 ⇒ **记 ERROR 并显式列出**，⛔ **不许默默算成 strict=False**（准则 06/10）。
   ⚠ `magnet_ctrl_cond` 的 criteria 是 `{"tool": ...}`（无参数）⇒ 该轴 **strict 不适用**（n/a）。
   ⚠ `formal_twin` 的 `args_any` 只有一个 combo（=正式名自身）⇒ strict ≡ lenient。

═══ 判决（冻结 · ⛔ 无开关）═══
判据 A（主 · 附则 A2: n=5）：轴 `magnet_collq` —— 5/5 seed 逐 seed `acc(magnet) > acc(ctrl8)`（符号检验 p=1/32<α）
  且 `Δ ≥ +0.15` ⇒ WIN；`Δ ≤ −0.15` ⇒ LOSE；其余 UNRESOLVED。F7（`R > 0.25`）⇒ 降为 UNRESOLVED。
守卫（任一破 ⇒ 即便 A 也⛔ 不许宣布成功）：`Δ_formal_twin ≥ −0.15` · `Δ_ctrl_cond ≥ −0.15` ·
  cf5/6/7 **合并** `M(magnet) ≥ M(ctrl8) − 0.02`。
判据 B（目标 · 跨引擎混淆）：⭐ **A 未 WIN 之前本件拒绝输出 B**（只打印一行「已封存」）。

用法：
  python -X utf8 docs/audit-20261014/mc4-magnet-verdict.py            # 有数据就判，没数据就报缺
  python -X utf8 docs/audit-20261014/mc4-magnet-verdict.py --selftest # 喂已知坏/好样本自证
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import statistics
import sys
import tempfile

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
RUNS = ROOT / "logs" / "tmp" / "_mc4" / "_ruler_runs"
RULER = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v1"
RULER_ORIG = RULER               # ⚠ 只给 selftest 临时改 `RULER` 用（finally 还原）
MAGNET_ARM = "distill_v2_magnet_arm_7b"
CTRL_ARM = "distill_v2_scale71_arm_7b_s15_18"
# ⭐ 附则 A2（2026-10-14 · 用户裁决 丙）：契约种子数 n=4→5 ⇒ 符号检验地板 1/16→1/32 < α。
#    ⚠ N_REQUIRED 是**契约 n**（⛔ 不是「盘上碰巧有几个 seed」）—— 缺 seed ⇒ 判据 A **未核**（⛔ 不是 WIN）。
SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019]
N_REQUIRED = 5

PRIMARY = "magnet_collq"
GUARD_AXES = ["formal_twin", "magnet_ctrl_cond"]
CF_VERS = [5, 6, 7]
DELTA_WIN, DELTA_LOSE, GUARD_MIN, CF_TOL, F7_MAX_R = 0.15, -0.15, -0.15, 0.02, 0.25
EPS = 1e-9
ALPHA = 0.05


def sign_p(nw: int, n: int):
    """配对符号检验的单尾 p = **P(X ≥ nw)**（X~Bin(n,½)）—— ⭐ 与 `mc4-seed-floor-20261014.md` **同一口径**。

    ⚠ 口径**恒取上尾**（不是「取观测到那一侧」）：报告里 nw=1/4 的 p 是 **0.9375**=P(X≥1)=15/16。
      我第一版写成「取较大侧」⇒ 同输入给 0.3125 ⇒ **与报告不一致**（被本函数的对拍自证当场抓出）。
    ⛔ 这不是判据 —— 判据 A 的 WIN/LOSE 由**冻结预注册**定义，本函数只把 p 印出来。
    ⚠ n=4 ⇒ 最好情况（4/4）的 p 地板 = 1/16 = 0.0625 > α=0.05
      ⇒ 即便全赢也过不了 α。同一晚的 `mc4-seed-floor-20261014.md`（20:45:52）逐字裁过这条。
    """
    if not n:
        return None
    return sum(math.comb(n, i) for i in range(nw, n + 1)) / float(2 ** n)


def b_line(A: dict) -> str:
    """判据 B 的封存/解封措辞。

    ⛔ **解封规则一字未改**（预注册 §3：A 未 WIN 之前不许报）；
    ⚠ 只在「WIN 但 p ≥ α」这一种情形上**追加一条强制披露** —— 因为 n=4 的 4/4 WIN 的
      p 恒为 0.0625 ≥ α，而判据 B 正是「超越老师」那句 ⇒ 不披露就会裸报。
    """
    if A.get("verdict") != "WIN":
        return "**已封存** —— ⛔ 判据 A 未 WIN 之前不许报（预注册 §3 逐字）"
    if A.get("alpha_clears"):
        return "⇒ 允许报（⚠ 跨引擎混淆必须声明）"
    return ("⇒ 允许报，⚠ **但本次 A 的 WIN 是 n=%s 的（p=%.4f ≥ α=%.2f）** ⇒ 按 "
            "`mc4-seed-floor-20261014.md` 的口径该 A 记「未定」；⛔ 不许在**不带此声明**的情况下"
            "宣布「超越老师」" % (A.get("n_seeds"), A.get("sign_p") or 0.0, A.get("alpha") or ALPHA))

# ────────────────────────────────── why → 模型实际写的 industry（⚠ 只读 pass 分支）
_RE_COMBO = re.compile(r"命中 args_any 之一:\s*\{(.*?)\}", re.S)
_RE_IND = re.compile(r"'industry'\s*:\s*'([^']*)'")


def emitted_industry(ok: bool, why: str) -> tuple[str | None, str]:
    """`ok=True` 时从 why 里读回模型写的 industry。返回 (值, 状态)，状态 ∈ {got,n/a,ERROR}。

    ⛔ 失败分支**绝不**去正则（那里先打印可接受列表）—— 直接 n/a。
    """
    if not ok:
        return None, "n/a"
    m = _RE_COMBO.search(why or "")
    if not m:
        return None, "ERROR"            # ok=True 却读不回 args ⇒ 必须显式暴露，⛔ 不默认 False
    mi = _RE_IND.search(m.group(1))
    if not mi:
        return None, "ERROR"
    return mi.group(1).strip(), "got"


def strict_shaped(crit: dict) -> bool:
    """该题的 gold 是否**要求一个具体的 arg 值**（⇒ strict 口径有意义）。

    ⚠ 判据取自 criteria 自己的形状：`args_any` 有多于一个 combo（口语名 + 正式名，
    两个都"工具对"但只有一个是**契约内**的）⇒ strict 才与 lenient 分离。
    """
    combos = crit.get("args_any") or []
    if len(combos) > 1:
        return True
    if len(combos) == 1:
        return True                         # 单 combo：strict ≡ lenient，但仍要能算
    return False


# ────────────────────────────────── 路径
def ruler_path(arm: str, seed: int) -> pathlib.Path:
    return RUNS / f"s{seed}_ruler_{arm}.json"


def cf_path(arm: str, seed: int, v: int) -> pathlib.Path:
    if arm == CTRL_ARM:                     # ctrl8 链自己的命名（⛔ 不改它）
        return ROOT / "logs" / "tmp" / "_mc4" / arm / f"s{seed}_evalcf{v}.json"
    return RUNS / f"s{seed}_cf{v}_{arm}.json"


# ────────────────────────────────── 读数
def load_tasks() -> dict[str, dict]:
    rows = [json.loads(l) for l in RULER.joinpath("tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["id"]: r for r in rows}


def axis_of(tasks: dict[str, dict]) -> dict[str, str]:
    return {tid: (t.get("sub_axis") or "?") for tid, t in tasks.items()}


def read_run(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def one_arm_records(d: dict) -> list[dict]:
    det = d.get("detailed") or {}
    kinds = list(det)
    if len(kinds) != 1:
        raise ValueError(f"本想单臂，detailed 里却有 {kinds}")
    return det[kinds[0]]


def per_seed_axis(recs: list[dict], tasks: dict[str, dict], axis: str) -> dict:
    """该臂 · 该 seed · 该轴 的 {n, lenient, strict|None, n_strict_applicable, errs, nonjson}。"""
    n = ok = sok = napp = njson = 0
    errs: list[tuple[str, str]] = []
    for r in recs:
        t = tasks.get(r["id"])
        if t is None or (t.get("sub_axis") or "?") != axis:
            continue
        n += 1
        ok += bool(r["ok"])
        if not r["ok"] and str(r["why"]).startswith("不是 JSON"):
            njson += 1
        if strict_shaped(t.get("criteria") or {}):
            napp += 1
            v, st = emitted_industry(bool(r["ok"]), str(r.get("why")))
            if st == "ERROR":
                errs.append((r["id"], str(r.get("why"))[:90]))
            elif st == "got" and v == ((t.get("slots") or {}).get("sw")):
                sok += 1
    return {"n": n, "lenient": ok, "strict": (sok if napp else None),
            "n_strict_applicable": napp, "errs": errs, "nonjson": njson}


def per_seed_name(recs: list[dict], tasks: dict[str, dict], axis: str) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for r in recs:
        t = tasks.get(r["id"])
        if t is None or (t.get("sub_axis") or "?") != axis:
            continue
        nm = (t.get("slots") or {}).get("industry") or "?"
        e = out.setdefault(nm, [0, 0])
        e[0] += bool(r["ok"])
        e[1] += 1
    return out


def per_seed_items(recs: list[dict], tasks: dict[str, dict], axis: str) -> dict[str, bool]:
    """该臂·该 seed·该轴 的 **逐题** ok（题 id → bool）。⚠ 给附则 A1 的 G-clus 用，
    ⛔ 不参与任何冻结判据。"""
    out: dict[str, bool] = {}
    for r in recs:
        t = tasks.get(r["id"])
        if t is None or (t.get("sub_axis") or "?") != axis:
            continue
        out[r["id"]] = bool(r["ok"])
    return out


def acc(pair) -> float:
    return (pair[0] / pair[1]) if pair[1] else float("nan")


def M(xs: list[float]) -> float:
    return statistics.median(xs)


def R(xs: list[float]) -> float:
    return max(xs) - min(xs)


# ────────────────────────────────── 主分析（selftest 也走同一条路 ⇒ 准则 10 的「喂靶」是同一段代码）
def analyze(runs_dir: pathlib.Path, tasks: dict[str, dict], say=print) -> dict:
    axes = sorted({(t.get("sub_axis") or "?") for t in tasks.values()})
    res: dict = {"axes": axes, "arms": {}, "missing": [], "strict_errs": [], "bad_runs": []}

    for arm in (MAGNET_ARM, CTRL_ARM):
        per_seed = {}
        items: dict[int, dict[str, dict[str, bool]]] = {}
        for s in SEEDS:
            p = runs_dir / f"s{s}_ruler_{arm}.json"
            if not p.exists() or p.stat().st_size == 0:
                res["missing"].append(str(p))
                continue
            recs = one_arm_records(read_run(p))
            # ⛔ 入口闸（准则 10 后半）：**跑错语料 / 半截文件 / schema 漂移** 时，
            #    让 id 一个都对不上 ⇒ 下面的 n=0 ⇒ 中位数变 **nan**（NaN 不触发任何比较
            #    ⇒ 判决会静默落到 UNRESOLVED，看起来像"数据到了但没赢"）。
            #    ⛔ 那不是"未定"，是"量具接错了"。⇒ 在此**显式报错并跳过该 seed**。
            matched = sum(1 for r in recs if r.get("id") in tasks)
            if matched == 0:
                res["bad_runs"].append({"arm": arm, "seed": s, "path": str(p),
                                        "why": "该 run 的 id 与 hard_ruler_v1 一个都对不上（⛔ 不是同一把尺）"})
                continue
            if matched < 0.5 * len(recs):
                res["bad_runs"].append({"arm": arm, "seed": s, "path": str(p),
                                        "why": f"仅 {matched}/{len(recs)} 个 id 命中本尺（<50%）⇒ 存疑"})
            per_seed[s] = {a: per_seed_axis(recs, tasks, a) for a in axes}
            items[s] = {a: per_seed_items(recs, tasks, a) for a in axes}
            for a, st in per_seed[s].items():
                for tid, w in st["errs"]:
                    res["strict_errs"].append({"arm": arm, "seed": s, "axis": a, "id": tid, "why": w})
        res["arms"][arm] = {"per_seed": per_seed, "items": items}

    # ── 汇总：M / R / Δ（逐轴 · 两个口径分开，⛔ 不合成一个数）
    table = {}
    for a in axes:
        row = {}
        for arm in (MAGNET_ARM, CTRL_ARM):
            ps = res["arms"][arm]["per_seed"]
            ks = [s for s in SEEDS if s in ps]
            if not ks:
                continue
            len_accs = [acc((ps[s][a]["lenient"], ps[s][a]["n"])) for s in ks]
            strict_app = all(ps[s][a]["strict"] is not None for s in ks)
            st_accs = ([acc((ps[s][a]["strict"], ps[s][a]["n"])) for s in ks] if strict_app else None)
            row[arm] = {"seeds": ks, "n": ps[ks[0]][a]["n"],
                        "lenient": {"per_seed": len_accs, "M": M(len_accs), "R": R(len_accs)},
                        "strict": ({"per_seed": st_accs, "M": M(st_accs), "R": R(st_accs)}
                                   if st_accs else None)}
        m, c = row.get(MAGNET_ARM), row.get(CTRL_ARM)
        if m and c and m["n"] and m["n"] == c["n"]:
            row["delta"] = {
                "lenient": m["lenient"]["M"] - c["lenient"]["M"],
                "strict": (m["strict"]["M"] - c["strict"]["M"]) if (m["strict"] and c["strict"]) else None,
                "paired_win_seeds": sum(1 for x, y in zip(m["lenient"]["per_seed"], c["lenient"]["per_seed"])
                                        if x > y + EPS),
                "n_seeds": len(m["lenient"]["per_seed"]),
            }
        table[a] = row
    res["table"] = table

    # ── 判据 A（附则 A2：契约 n = N_REQUIRED）
    A = {"axis": PRIMARY, "verdict": "数据未到（未核）", "why": "两臂的 ruler 产物未齐"}
    if PRIMARY in table and "delta" in table[PRIMARY]:
        d = table[PRIMARY]["delta"]
        dl, nw, ns = d["lenient"], d["paired_win_seeds"], d["n_seeds"]
        # ⭐ 附则 A2 入口闸（准则 10 后半）：契约要求 N_REQUIRED 个 seed **全部**就位。
        #    ⛔ 缺 seed 时不许拿「少一个的表」去判 WIN —— 那会把「第 5 个 seed 还没跑」
        #    静默读成「n=4 的 WIN」（地板 1/16 > α）。⇒ 显式落「未核」。
        if ns != N_REQUIRED:
            v = "数据未到（未核）"
            why = f"缺 seed：{ns}/{N_REQUIRED} 就位（附则 A2）⇒ ⛔ 不是 WIN（「没跑」≠「通过」）"
        elif dl <= DELTA_LOSE + EPS:
            v, why = "LOSE", f"Δ_lenient={dl:+.3f} ≤ {DELTA_LOSE}"
        elif nw == ns and dl >= DELTA_WIN - EPS:
            v, why = "WIN", f"{nw}/{ns} seed 逐 seed 赢 且 Δ_lenient={dl:+.3f} ≥ {DELTA_WIN}"
        else:
            v, why = "UNRESOLVED", f"符号检验 {nw}/{ns} 且 Δ_lenient={dl:+.3f}"
        rm = table[PRIMARY][MAGNET_ARM]["lenient"]["R"]
        if ns == N_REQUIRED and rm > F7_MAX_R + EPS:
            v, why = "UNRESOLVED", f"[F7] R={rm:.3f} > {F7_MAX_R} ⇒ 降级（原为 {v}: {why}）"
        # ⚠【功效披露】⛔ 不改 WIN/LOSE（判据由冻结预注册定）—— 只把 p 与 α 的比较**印在判决旁边**，
        #   防止「WIN」被读成「显著」。⭐ 这是预注册自己第 56 行逐字写下的 p=1/16 的回执，
        #   ⛔ 不是事后改口径（判据 A 通过/不通过的规则一字未动）。
        sp = sign_p(nw, ns)
        A.update(verdict=v, why=why, delta_lenient=dl, paired_win_seeds=f"{nw}/{ns}",
                 R_primary=rm, sign_p=sp, alpha=ALPHA, n_seeds=ns,
                 alpha_clears=(sp is not None and sp < ALPHA))
    res["A"] = A

    # ── 守卫
    guards = {}
    for a in GUARD_AXES:
        if a in table and "delta" in table[a]:
            dl = table[a]["delta"]["lenient"]
            guards[a] = {"delta_lenient": dl, "pass": dl >= GUARD_MIN - EPS}
        else:
            guards[a] = {"pass": None, "why": "数据未到"}
    cf = cf_combined(runs_dir, tasks, say)
    guards["cf567"] = cf
    res["guards"] = guards

    # ── F1–F7
    F = {}
    F["F1"] = (None if "delta" not in table.get(PRIMARY, {})
               else {"hit": table[PRIMARY]["delta"]["lenient"] <= EPS,
                     "Δ_lenient": table[PRIMARY]["delta"]["lenient"]})
    for k, a in (("F2", "formal_twin"), ("F3", "magnet_ctrl_cond")):
        F[k] = (None if "delta" not in table.get(a, {})
                else {"hit": table[a]["delta"]["lenient"] < GUARD_MIN - EPS,
                      "Δ_lenient": table[a]["delta"]["lenient"]})
    F["F4"] = (None if cf.get("pass") is None
               else {"hit": (cf["M_magnet"] - cf["M_ctrl"]) < -CF_TOL - EPS,
                     "delta": cf["M_magnet"] - cf["M_ctrl"]})
    F["F5"] = f5(runs_dir, tasks, table)
    F["F6"] = f6(res, table)
    F["F7"] = (None if PRIMARY not in table or MAGNET_ARM not in table[PRIMARY]
               else {"hit": table[PRIMARY][MAGNET_ARM]["lenient"]["R"] > F7_MAX_R + EPS,
                     "R": table[PRIMARY][MAGNET_ARM]["lenient"]["R"]})
    res["F"] = F
    # ── 附则 A1 · G-clus（⭐ **不是判决** —— 只是「宣称」的附加门槛）
    #    ⚠ **两处**比较对象**不同**，必须各算一次（准则 23）：A = vs ctrl8 · B = vs 老师。
    res["G"] = {"A": g_clus_a(res, tasks), "B": g_clus_b(res, tasks)}
    return res


# ─────────── 附则 A1：G-clus（聚类稳健 McNemar · 聚类置换）———————————
#   ⚠ 依据 `docs/audit-20261014/mc4-magnet-amend-power-20261014.md`（冻结于处理臂数据之前）。
#   ⛔ 本函数**不改**判据 A/B/守卫/F1–F7 的任何一位；它只回答「宣称能不能发」。
#   判据 A 用的是**种子级**单位（原 n=4 ⇒ 地板 1/16=0.0625 > α；⚠ 附则 A2 后 n=5 ⇒ 1/32<α
#   ⇒ 种子级地板**已过 α**，但 G-clus **仍**因题间相关而必要 —— 两条作用域不同）。
#   同一批数据里有一个更细的**合法**单位：**题级配对**（48 对），但必须防伪重复
#   ⇒ 按 `slots.sw`（申万一级名）**聚类**，只对 **8 个聚类**做置换（2^8 = 256）。


def _clusters(tasks: dict[str, dict], axis: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for tid, t in tasks.items():
        if (t.get("sub_axis") or "?") != axis:
            continue
        k = (t.get("slots") or {}).get("sw")
        if not k:
            continue
        out.setdefault(k, []).append(tid)
    return out


def _g_core(pairs: list, cl: dict) -> dict:
    """聚类稳健 McNemar 的核心：`pairs` = [(A 的 {tid:ok}, B 的 {tid:ok}), …]（逐 seed / 逐对照源）。

    ⚠ A = **处理侧**（磁铁臂），B = **被比侧**（ctrl8 或 老师）。
    **判决**：置换单尾 `p < ALPHA` **且** `Σ D_k > 0` ⇒ `pass`。
    """
    D: dict[str, int] = {k: 0 for k in cl}
    B = C = 0
    for a_map, b_map in pairs:
        for k, tids in cl.items():
            for tid in tids:
                if tid not in a_map or tid not in b_map:
                    continue
                av, bv = bool(a_map[tid]), bool(b_map[tid])
                if av and not bv:
                    D[k] += 1; B += 1
                elif bv and not av:
                    D[k] -= 1; C += 1

    tot = sum(D.values())
    den = math.sqrt(sum(d * d for d in D.values()))
    z = (tot / den) if den > EPS else None

    # ⭐ 聚类置换：对每个 D_k 随机变号 ⇒ 2^n 种（精确 · ⛔ 不用正态阈值，n 小时尤其）
    vals = list(D.values())
    n = len(vals)
    perm_n = 2 ** n
    ge = 0
    for mask in range(perm_n):
        t = sum(v if (mask >> i) & 1 else -v for i, v in enumerate(vals))
        if t >= tot - EPS:
            ge += 1
    p = ge / float(perm_n)

    ok = (p < ALPHA) and (tot > 0)
    why = (f"{n} 聚类置换单尾 p={p:.4f} < α={ALPHA} 且 ΣD={tot} > 0" if ok else
           (f"未过：ΣD={tot} ≤ 0（处理未优于被比侧）" if tot <= 0 else
            f"未过：置换单尾 p={p:.4f} ≥ α={ALPHA}（ΣD={tot} > 0 但未达显著）"))
    return {"b": B, "c": C, "D": {k: D[k] for k in sorted(D)}, "total_discordant": tot,
            "z": z, "p_perm": p, "perm_n": perm_n, "alpha": ALPHA, "n_seeds": len(pairs),
            "verdict": ("pass" if ok else "fail"), "pass": ok, "why": why}


def _prep(tasks: dict[str, dict]) -> dict:
    cl = {k: v for k, v in _clusters(tasks, PRIMARY).items() if v}
    return {"clusters": sorted(cl), "n_clusters": len(cl),
            "verdict": "未核", "why": "数据未到", "pass": None}, cl


def g_clus_a(res: dict, tasks: dict[str, dict]) -> dict:
    """**G-clus[A]**：磁铁 vs **ctrl8**（同引擎 · 配对题级）。⇒ 支撑「语料有效」那一句。"""
    out, cl = _prep(tasks)
    if len(cl) < 2:
        out["why"] = f"聚类数 {len(cl)} < 2 ⇒ 不可算"; return out
    mag = res["arms"][MAGNET_ARM]["items"]
    ctl = res["arms"][CTRL_ARM]["items"]
    ks = [s for s in SEEDS if s in mag and s in ctl]
    if not ks:
        return out
    pairs = [(mag[s].get(PRIMARY) or {}, ctl[s].get(PRIMARY) or {}) for s in ks]
    out.update(_g_core(pairs, cl))
    out["versus"] = "ctrl8"
    return out


def teacher_items() -> dict[str, bool]:
    """老师（deepseek-flash · `deepseek-flash_teacher_v5.json` · repeat=3 majority）逐题 ok。

    ⚠ 文件缺 ⇒ `{}` ⇒ G-clus[B] 记「未核」，⛔ 不是「通过」。
    """
    p = RULER / "deepseek-flash_teacher_v5.json"
    if not p.exists() or p.stat().st_size == 0:
        return {}
    d = read_run(p)
    return {r["id"]: bool(r.get("ok")) for r in (d.get("recs") or [])}


def g_clus_b(res: dict, tasks: dict[str, dict]) -> dict:
    """**G-clus[B]**：磁铁 vs **老师**（⚠ 跨引擎 ⇒ 混淆必须声明）。⇒ 支撑「超越老师」那一句。

    ⛔ 与 G-clus[A] **不是同一个比较对象** —— 判据 A 是臂 vs 臂，判据 B 是臂 vs 老师。
       ⚠ 这正是准则 23 的那个坑：**一条判据用在哪几处，必须逐处枚举**（本件：A 与 B **两处**）。
    """
    out, cl = _prep(tasks)
    out["versus"] = "teacher"
    if len(cl) < 2:
        out["why"] = f"聚类数 {len(cl)} < 2 ⇒ 不可算"; return out
    tch = teacher_items()
    if not tch:
        out["why"] = "老师逐题产物缺（deepseek-flash_teacher_v5.json）⇒ 未核"
        return out
    mag = res["arms"][MAGNET_ARM]["items"]
    ks = [s for s in SEEDS if s in mag]
    if not ks:
        return out
    pairs = [(mag[s].get(PRIMARY) or {}, tch) for s in ks]
    out.update(_g_core(pairs, cl))
    return out


def g_line(G: dict) -> str:
    """G-clus 的**一句话**（⚠ 强制与「宣称」绑在一起印，⛔ 不单独出现）。"""
    v = G.get("versus") or "?"
    if G.get("pass") is None:
        return "⚠ **未核** —— %s（⛔ 不是「通过」）" % G.get("why", "数据未到")
    return ("%s 聚类置换单尾 p=%.4f（%d 聚类 / %d 种变号）· ΣD=%d = b(%d) − c(%d)"
            % ("✅ **过**" if G["pass"] else "⛔ **未过**",
               G["p_perm"], G["n_clusters"], G["perm_n"], G["total_discordant"], G["b"], G["c"]))


def claim_line(A: dict, G: dict, which: str = "A") -> str:
    """⭐ 下游**宣称**规则（附则 A1 §3）。

    - `which="A"` ⇒ 宣称 = **语料有效**：判据 A WIN **且** G-clus[A] 过。
    - `which="B"` ⇒ 宣称 = **超越老师**：上面**再加** G-clus[B] 过（⚠ 跨引擎混淆必须声明）。
    ⛔ 任一 G-clus 不能单独解锁；⛔ 未核 ≠ 通过。
    """
    if A.get("verdict") != "WIN":
        return ("⛔ **ISSUED = NO** —— 判据 A 未 WIN（`%s`）⇒ 依附则 A1 §3，"
                "G-clus 不能单独解锁任何宣称" % A.get("verdict"))
    g = (G or {}).get(which) or {}
    tag = {"A": "G-clus[A] vs ctrl8", "B": "G-clus[B] vs 老师"}.get(which, which)
    if g.get("pass") is None:
        return "⛔ **ISSUED = NO** —— 判据 A WIN 但 %s **未核**（⛔ 「没跑」≠「通过」）" % tag
    if not g.get("pass"):
        return "⛔ **ISSUED = NO** —— 判据 A WIN，但 %s 未过（%s）" % (tag, g.get("why"))
    if which == "B":
        ga = (G or {}).get("A") or {}
        if not ga.get("pass"):
            return ("⛔ **ISSUED = NO** —— G-clus[B] 过，但它的**前提** G-clus[A] 未过 ⇒ "
                    "「超越老师」依附则 A1 §3 要求 A WIN **且** G-clus[A] 过")
        # 判据 B 本身的封存（预注册 §3 逐字）依然优先
        bl = b_line(A)
        if "已封存" in bl:
            return "⛔ **ISSUED = NO** —— " + bl
    tail = ""
    if not A.get("alpha_clears"):
        tail = ("；⚠⚠ 且判据 A 的符号检验 p=%.4f ≥ α=%.2f ⇒ **种子级单独不足以支撑**，"
                "本条宣称**全靠** G-clus 的 p=%.4f 承重（合取 ⇒ 水准 ≤ min）"
                % (A.get("sign_p") or 0.0, A.get("alpha") or ALPHA, g["p_perm"]))
    if which == "B":
        tail += "；⚠ 跨引擎混淆（学生 NF4·256 tok vs 老师 API·3000 tok）必须**逐字**声明"
    return ("✅ **ISSUED = YES**（%s）—— 判据 A WIN **且** %s 过（p=%.4f）%s"
            % ("超越老师" if which == "B" else "语料有效", tag, g["p_perm"], tail))


def cf_combined(runs_dir: pathlib.Path, tasks: dict[str, dict], say) -> dict:
    """cf5/6/7 三份**合并**的逐 seed 准确率（两臂）。缺失 ⇒ pass=None（⛔ 不默认通过）。"""
    per_arm = {}
    missing = []
    for arm in (MAGNET_ARM, CTRL_ARM):
        per_seed = {}
        for s in SEEDS:
            o = n = 0
            ok = True
            for v in CF_VERS:
                p = cf_path(arm, s, v)
                if p.resolve().parent == runs_dir.resolve():     # 磁铁臂：路径已含 runs_dir
                    pass
                if not p.exists() or p.stat().st_size == 0:
                    ok = False
                    missing.append(str(p))
                    continue
                recs = one_arm_records(read_run(p))
                o += sum(1 for r in recs if r["ok"])
                n += len(recs)
            if ok and n:
                per_seed[s] = o / n
        per_arm[arm] = per_seed
    m, c = per_arm[MAGNET_ARM], per_arm[CTRL_ARM]
    if not m or not c:
        return {"pass": None, "why": "cf 数据未到", "missing": missing}
    Mm, Mc = M(list(m.values())), M(list(c.values()))
    return {"pass": Mm >= Mc - CF_TOL - EPS, "M_magnet": Mm, "M_ctrl": Mc,
            "delta": Mm - Mc, "per_seed_magnet": m, "per_seed_ctrl": c, "missing": missing}


def f5(runs_dir: pathlib.Path, tasks: dict[str, dict], table: dict):
    """增益是否只落在【语形与训练名接近】的尺子名上（老师已 4/4 的那些）。

    ⭐ 2026-10-15 订正（用户点名 · MECH-FROZEN 类型① · 冻结面【仅】F5）：
      ① 分桶**按预注册 §4 F5 逐字**取：FAR=（芯片,光伏,锂电）语形【远】·
         NEAR=（券商,地产,家电）语形【近】，各 n=3。
         ⛔ 不再由 `by_name` 的「老师 0/4 / 4/4」派生 —— 那条只给出 T0 n=1（仅「芯片」）。
      ② `:557` 路径订正：`by_name` 在 `teacher_reference.cells.magnet_collq.by_name`（⛔ 非顶层）。
      ③ `:578` 类型订正：`by_name` 的值是**字符串** `"ok/n"`（⛔ 非 `[ok, n]` list）；
         旧写法 `isinstance(x, list)` 对每个名字都为假 ⇒ T0/T4 恒空 ⇒ F5 恒「未核」（= 死探针）。
      ④ `by_name` **仅**用于印「老师逐名基线」+ 桶完整性守卫，⛔ **不参与分桶**（分桶是上面的字面量）。

    规则（可判死 · 预注册 §4 F5 逐字）：FAR 上的中位 Δ ≤ 0 **且** NEAR 上的中位 Δ > +0.15
    ⇒ 学的是**语形记忆**，⛔ 不是规则泛化 ⇒ 「超越老师」不成立。
    """
    FAR = ("芯片", "光伏", "锂电")     # 语形远于训练名（预注册 §4 F5 逐字）
    NEAR = ("券商", "地产", "家电")    # 语形近（同上）
    try:
        meta = json.loads((RULER / "META.json").read_text(encoding="utf-8"))
        by_name = (((((meta.get("teacher_reference") or {}).get("cells") or {})
                     .get(PRIMARY) or {}).get("by_name"))) or {}
    except Exception:
        by_name = {}
    # ⭐ 类型订正：值是 "ok/n" 字符串 ⇒ 解析成 (ok, n)；兼容旧的 [ok, n] 形状。
    teacher_acc: dict[str, tuple[int, int]] = {}
    for nm, x in by_name.items():
        if isinstance(x, str) and "/" in x:
            a, b = x.split("/", 1)
            try:
                teacher_acc[nm] = (int(a), int(b))
            except ValueError:
                pass
        elif isinstance(x, list) and len(x) == 2:
            try:
                teacher_acc[nm] = (int(x[0]), int(x[1]))
            except (ValueError, TypeError):
                pass
    name_delta = {}
    per_arm_name = {}
    for arm in (MAGNET_ARM, CTRL_ARM):
        accs: dict[str, list[float]] = {}
        for s in SEEDS:
            p = runs_dir / f"s{s}_ruler_{arm}.json"
            if not p.exists():
                continue
            recs = one_arm_records(read_run(p))
            for nm, pr in per_seed_name(recs, tasks, PRIMARY).items():
                accs.setdefault(nm, []).append(acc(pr))
        if accs:
            per_arm_name[arm] = {nm: M(v) for nm, v in accs.items()}
    if MAGNET_ARM not in per_arm_name or CTRL_ARM not in per_arm_name:
        return {"hit": None, "why": "按名分解的数据未到", "far": list(FAR), "near": list(NEAR)}
    for nm in per_arm_name[MAGNET_ARM]:
        if nm in per_arm_name[CTRL_ARM]:
            name_delta[nm] = per_arm_name[MAGNET_ARM][nm] - per_arm_name[CTRL_ARM][nm]
    d_far = [name_delta[nm] for nm in FAR if nm in name_delta]
    d_near = [name_delta[nm] for nm in NEAR if nm in name_delta]
    missing_names = [nm for nm in (*FAR, *NEAR) if nm not in name_delta]
    if not d_far or not d_near:
        return {"hit": None, "why": "far/near 桶在 Δ 里不全 ⇒ 未核", "far": list(FAR),
                "near": list(NEAR), "missing_names": missing_names, "per_name_delta": name_delta}
    mdf, mdn = M(d_far), M(d_near)
    return {"hit": (mdf <= EPS and mdn > DELTA_WIN + EPS),
            "median_delta_far": mdf, "median_delta_near": mdn,
            "far": list(FAR), "near": list(NEAR),
            "teacher_far": {nm: teacher_acc.get(nm) for nm in FAR},
            "teacher_near": {nm: teacher_acc.get(nm) for nm in NEAR},
            "missing_names": missing_names, "per_name_delta": name_delta}


def f6(res: dict, table: dict) -> dict:
    """任一轴非 JSON 率 > 5% ⇒ 该轴的数不可用。⚠ 截断未单独标记（引擎不落 finish_reason）⇒ 本项是下界。"""
    out = {}
    for a in table:
        tot = njson = 0
        for arm in (MAGNET_ARM, CTRL_ARM):
            ps = res["arms"][arm]["per_seed"]
            for s, st in ps.items():
                tot += st[a]["n"]
                njson += st[a]["nonjson"]
        if tot:
            out[a] = {"rate": njson / tot, "hit": njson / tot > 0.05, "n": tot, "n_nonjson": njson}
    # ⛔ 空 dict 会在 report 里**什么都不打印**（一行都不出现）⇒ 看起来像"没这条检查"。
    #    显式给一个可打印的未核态（准则 06/08：判不了要写"判不了"）。
    return out or {"_": {"hit": None, "why": "数据未到 ⇒ 非 JSON 率未核", "n": 0}}


# ────────────────────────────────── 打印
def report(res: dict, say=print) -> None:
    say("=" * 78)
    say("MC-4 磁铁臂判决 —— 预注册 §2–§4（⛔ 口径两个分开列，不许合成一个数）")
    say("=" * 78)
    if res["bad_runs"]:
        say("⛔ **量具接错**（%d 件）—— 这些文件不是本尺的产物，已跳过（⛔ 不是「未定」）：" % len(res["bad_runs"]))
        for b in res["bad_runs"][:12]:
            say("   -", b["arm"], b["seed"], b["why"], b["path"])
    if res["missing"]:
        say("⚠ 缺文件（%d）：" % len(res["missing"]))
        for p in res["missing"][:12]:
            say("   -", p)
    if res["strict_errs"]:
        say("⛔ strict 口径**解析失败**（ok=True 却读不回 args）—— 这些题不计入 strict，必须人读：")
        for e in res["strict_errs"][:10]:
            say("   ", e)
    for a, row in res["table"].items():
        m, c = row.get(MAGNET_ARM), row.get(CTRL_ARM)
        say("\n── 轴 %s（n=%s）" % (a, (m or c or {}).get("n")))
        for label, arm in (("磁铁", MAGNET_ARM), ("ctrl8", CTRL_ARM)):
            r = row.get(arm)
            if not r:
                continue
            ln, st = r["lenient"], r["strict"]
            say("   %-6s lenient per-seed %s  M=%.3f R=%.3f" %
                (label, ["%.3f" % x for x in ln["per_seed"]], ln["M"], ln["R"]))
            if st:
                say("   %-6s strict  per-seed %s  M=%.3f R=%.3f" %
                    (label, ["%.3f" % x for x in st["per_seed"]], st["M"], st["R"]))
            else:
                say("   %-6s strict  n/a（该轴 gold 不含具体 arg 要求）" % label)
        d = row.get("delta")
        if d:
            say("   Δ lenient = %+.3f（符号检验 %d/%d）" % (d["lenient"], d["paired_win_seeds"], d["n_seeds"]))
            if d.get("strict") is not None:
                say("   Δ strict  = %+.3f" % d["strict"])

    _a = res["A"]
    say("\n【判据 A】轴=%s ⇒ **%s** — %s" % (_a["axis"], _a["verdict"], _a["why"]))
    if _a.get("sign_p") is not None:
        say("   ⚠ 功效披露（⛔ 非判据，只印不改）：符号检验单尾 p=%.4f · α=%.2f ⇒ %s"
            % (_a["sign_p"], _a["alpha"],
               "p < α（过）" if _a.get("alpha_clears") else
               "p ≥ α ⇒ 按 `mc4-seed-floor-20261014.md` 的口径，此结局记「未定」"))
    say("【守卫】")
    for k, g in res["guards"].items():
        say("   %-14s %s" % (k, json.dumps(g, ensure_ascii=False)[:160]))
    say("【否证 F1–F7】")
    for k in ["F1", "F2", "F3", "F4", "F5", "F6", "F7"]:
        v = res["F"].get(k)
        if v is None:
            say("   %s  数据未到" % k)
        elif isinstance(v, dict) and "hit" in v:
            # ⚠ `hit is None` = **判不了**，⛔ 不许渲染成"未命中"（那读起来像绿）
            mark = "⛔ 命中" if v["hit"] is True else ("· 未命中" if v["hit"] is False else "⚠ 未核（判不了）")
            say("   %s  %s  %s" % (k, mark,
                                   json.dumps({x: y for x, y in v.items() if x != "hit"}, ensure_ascii=False)[:200]))
        else:
            for a, x in (v or {}).items():
                m2 = "⛔ 命中" if x["hit"] is True else ("· 未命中" if x["hit"] is False else "⚠ 未核")
                extra = "" if x["hit"] is not None else " " + str(x.get("why", ""))
                say("   %s[%s]  %s%s" % (k, a, m2, extra))
    _G = res.get("G") or {}
    say("\n【附则 A1 · G-clus[A] vs ctrl8】" + g_line(_G.get("A") or {}))
    say("【附则 A1 · G-clus[B] vs 老师】" + g_line(_G.get("B") or {}))
    say("【判据 B】" + b_line(res["A"]))
    say("【宣称·语料有效（A1 §3：A WIN **且** G-clus[A] 过）】" + claim_line(res["A"], _G, "A"))
    say("【宣称·超越老师（A1 §3：再加 G-clus[B] 过）】" + claim_line(res["A"], _G, "B"))


# ────────────────────────────────── 自证（准则 10：拿已知坏样本喂一遍，证明它真的会红）
def selftest() -> int:
    import tempfile
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="magnet_verdict_selftest_"))
    ok_all = True

    # (1) 解析器：pass 分支能读回模型写的值
    cases = [
        (True, "工具与参数都对（命中 args_any 之一: {'industry': '白酒'}）", "白酒", "got"),
        (True, "工具与参数都对（命中 args_any 之一: {'industry': '食品饮料'}）", "食品饮料", "got"),
        (True, "工具与参数都对", None, "ERROR"),                       # ⛔ 读不回 ⇒ 必须 ERROR
        (False, "参数不匹配 args_any 任何一个: [{'industry': '白酒'}, {'industry': '食品饮料'}]"
                "（实得 {'industry': '汽车'}）", None, "n/a"),          # ⛔ 裸正则必取'白酒'
        (False, "工具错: 期望 ['get_industry_stocks'] 之一 实得 'query_iwencai_stocks'", None, "n/a"),
    ]
    for ok, why, want_v, want_st in cases:
        v, st = emitted_industry(ok, why)
        good = (v == want_v and st == want_st)
        ok_all &= good
        print("  [parser] %s  ok=%s why=%r ⇒ (%r,%s) 期望 (%r,%s)" %
              ("✓" if good else "⛔", ok, why[:40], v, st, want_v, want_st))
    # ⛔ 反例：证明「fail 分支不许正则」这条真的会红
    bad_v, _ = emitted_industry(False, cases[3][1])
    print("  [parser] %s fail 分支未被误读成 '白酒'（实取 %r）" % ("✓" if bad_v is None else "⛔", bad_v))
    ok_all &= (bad_v is None)

    # (2) 合成两臂产物，走**同一条** analyze() 路
    tasks = {f"t{i}": {"id": f"t{i}", "type": "tool_call",
                       "criteria": {"tool": "get_industry_stocks",
                                    "args_any": [{"industry": "白酒"}, {"industry": "食品饮料"}]},
                       "slots": {"industry": "白酒", "sw": "食品饮料"},
                       "sub_axis": "magnet_collq"} for i in range(8)}
    tasks["x"] = {"id": "x", "type": "tool_call", "criteria": {"tool": "get_industry_stocks", "args_any": [{"industry": "医药生物"}]},
                  "slots": {"industry": "医药生物", "sw": "医药生物"}, "sub_axis": "formal_twin"}
    tasks["y"] = {"id": "y", "type": "tool_call", "criteria": {"tool": "query_iwencai_stocks"},
                  "slots": {"industry": "白酒", "sw": "食品饮料"}, "sub_axis": "magnet_ctrl_cond"}

    def mk(dirp, arm, n_ok_primary, seed_bias=0):
        for s in SEEDS:
            k = n_ok_primary + (seed_bias if s == SEEDS[0] else 0)
            recs = []
            for i in range(8):
                good = i < k
                recs.append({"id": f"t{i}", "type": "tool_call", "ok": good,
                             "why": "工具与参数都对（命中 args_any 之一: {'industry': '食品饮料'}）"
                                    if good else "工具错: 期望 ['get_industry_stocks'] 之一 实得 'query_iwencai_stocks'"})
            recs.append({"id": "x", "type": "tool_call", "ok": True,
                         "why": "工具与参数都对（命中 args_any 之一: {'industry': '医药生物'}）"})
            recs.append({"id": "y", "type": "tool_call", "ok": True, "why": "工具与参数都对"})
            (dirp / f"s{s}_ruler_{arm}.json").write_text(json.dumps(
                {"detailed": {"R_nf4": recs}}, ensure_ascii=False), encoding="utf-8")

    for label, args, want in (
            ("同分（坏样本⇒必须不 WIN 且 F1 命中）", (4, 4, 0), ("not_win", "F1")),
            ("磁铁全赢（好样本⇒必须 WIN）", (8, 2, 0), ("WIN", None)),
            ("单 seed 翻转（⇒F7 降级 UNRESOLVED）", (8, 2, -8), ("UNRESOLVED", "F7"))):
        d = tmp / label[:6]
        d.mkdir(parents=True, exist_ok=True)
        k_m, k_c, bias = args
        mdir = d / "m"; cdir = d / "c"
        mdir.mkdir(exist_ok=True); cdir.mkdir(exist_ok=True)
        mk(mdir, MAGNET_ARM, k_m, bias)
        mk(cdir, MAGNET_ARM, k_c)          # 两臂同名文件，只是目录不同 ⇒ analyze 需要 dir，见下
        for p in cdir.glob("*"):
            p.rename(mdir / p.name.replace(MAGNET_ARM, CTRL_ARM))   # ⚠ 同目录不同臂名（analyze 的约定）
        r = analyze(mdir, tasks, say=lambda *a, **k: None)
        got = r["A"]["verdict"]
        hits = [k for k, v in r["F"].items() if isinstance(v, dict) and v.get("hit")]
        good = (wanted_verdict(want[0]) == got) and (want[1] is None or want[1] in hits)
        ok_all &= good
        print("  [analyze] %s %-40s verdict=%s F_hits=%s 期望=%s" %
              ("✓" if good else "⛔", label, got, hits, want))

    ok_all &= selftest_report_marks()
    ok_all &= selftest_alpha_disclosure()
    ok_all &= selftest_g_clus()

    # (3) 入口闸：喂【别的尺】的 run（id 全不匹配）⇒ 必须报「量具接错」且⛔ 不静默出 nan
    d3 = tmp / "wrong"; d3.mkdir(exist_ok=True)
    for s in SEEDS:
        (d3 / f"s{s}_ruler_{MAGNET_ARM}.json").write_text(json.dumps(
            {"detailed": {"R_nf4": [{"id": "cf4_to_0001", "type": "tool_call", "ok": True, "why": "工具与参数都对"}]}},
            ensure_ascii=False), encoding="utf-8")
    r3 = analyze(d3, tasks, say=lambda *a, **k: None)
    good3 = bool(r3["bad_runs"]) and r3["A"]["verdict"] == "数据未到（未核）"
    ok_all &= good3
    print("  [entry]  %s 喂别尺的 run ⇒ bad_runs=%d · verdict=%s（期望：非空 + 数据未到，⛔ 不是静默 UNRESOLVED）"
          % ("✓" if good3 else "⛔", len(r3["bad_runs"]), r3["A"]["verdict"]))
    print("\nselftest:", "✅ 全部通过" if ok_all else "⛔ 有失败")
    return 0 if ok_all else 1


def selftest_report_marks() -> bool:
    """⛔ 断言【报告面】不会把「判不了」渲染成绿 —— 空数据下每个 F 键都必须出现且不得写「未命中」。

    ⚠ 本检查是**回归锁**：修之前 F6 一行都不出现、F5 写「· 未命中」⇒ 本函数当时会红。
    """
    empty = pathlib.Path(tempfile.mkdtemp(prefix="magnet_verdict_empty_"))
    lines: list[str] = []
    r = analyze(empty, load_tasks(), say=lambda *a, **k: None)
    report(r, say=lambda *s: lines.append(str(s[0]) if s else ""))
    blob = "\n".join(lines)
    ok = True
    for k in ["F1", "F2", "F3", "F4", "F5", "F6", "F7"]:
        if not any(l.strip().startswith(k) for l in lines):
            ok = False
            print("  ⛔ 报告面缺 %s 这一行（缺席 = 看起来像没有这条检查）" % k)
    if any(l.strip().startswith(("F5", "F6")) and "未命中" in l for l in lines):
        ok = False
        print("  ⛔ F5/F6 在未核态下被渲染成「未命中」（读起来像绿）")
    # ⚠ 逐 axis 分支（`F6[_]` 那行）：未核时**只打一个「·」**也是同一种病 ⇒ 必须带「未核」字样
    for l in lines:
        if l.strip().startswith("F6[") and ("未核" not in l and "命中" not in l):
            ok = False
            print("  ⛔ 逐轴分支未核态只打「·」：%r" % l.strip())
    print("  [report] %s 7 个 F 键全在 · 未核态不渲染成绿（%d 行）" % ("✓" if ok else "⛔", len(lines)))
    assert "判据 B" in blob
    return ok


def selftest_alpha_disclosure() -> bool:
    """⭐ 功效披露的回归锁。

    ① `sign_p` 必须与 `mc4-seed-floor-20261014.md` **已公布的** p 值逐位一致
       （⭐ 不另造一把尺子 —— 拿报告 §2 的 "sign p" 列当基准对拍；我第一版口径写错，正是被这组抓出的）。
    ② 合成一个 4/4 的 WIN ⇒ 报告必须带「功效披露」且判据 B **必须**带强制声明。
    ③ **双向夹逼**（准则 05）：n=5 的完美结果 p=0.03125 < α ⇒ 判据 B **必须不带**该告警。
    """
    ok = True
    # ① 值逐字取自 docs/audit-20261014/mc4-seed-floor-20261014.md §2 的 "sign p" 列
    for nw, n, want in [(3, 4, 0.3125), (1, 4, 0.9375), (2, 4, 0.6875), (0, 4, 1.0),
                        (4, 4, 0.0625), (5, 5, 0.03125)]:
        got = sign_p(nw, n)
        good = got is not None and abs(got - want) < 1e-12
        ok &= good
        print("  [sign_p] %s nw=%d n=%d ⇒ %.4f（seed 地板报告值 %.4f）" % ("✓" if good else "⛔", nw, n, got, want))

    # ②/③ 直接夹逼 b_line 的三条出口（⛔ 不重建整份 res —— 那会掩盖这一条断言）
    win4 = {"verdict": "WIN", "sign_p": sign_p(4, 4), "alpha": ALPHA, "alpha_clears": False, "n_seeds": 4}
    win5 = {"verdict": "WIN", "sign_p": sign_p(5, 5), "alpha": ALPHA, "alpha_clears": True, "n_seeds": 5}
    lost = {"verdict": "UNRESOLVED"}
    l4, l5, lz = b_line(win4), b_line(win5), b_line(lost)
    c2 = ("未定" in l4) and ("不带此声明" in l4) and ("已封存" not in l4)
    c3 = ("已封存" not in l5) and ("未定" not in l5) and ("允许报" in l5)
    c4 = "已封存" in lz
    ok &= c2 and c3 and c4
    print("  [alpha] %s 4/4 WIN ⇒ 强制披露(%s) · 5/5 WIN ⇒ 不告警(%s) · 未 WIN ⇒ 封存(%s)"
          % ("✓" if (c2 and c3 and c4) else "⛔", c2, c3, c4))

    # ② 端到端：真跑 analyze()+report()，证明披露**出现在被消费的输出里**（准则 09）
    tasks = {f"t{i}": {"id": f"t{i}", "type": "tool_call",
                       "criteria": {"tool": "get_industry_stocks",
                                    "args_any": [{"industry": "白酒"}, {"industry": "食品饮料"}]},
                       "slots": {"industry": "白酒", "sw": "食品饮料"},
                       "sub_axis": "magnet_collq"} for i in range(8)}
    tasks["x"] = {"id": "x", "type": "tool_call",
                  "criteria": {"tool": "get_industry_stocks", "args_any": [{"industry": "医药生物"}]},
                  "slots": {"industry": "医药生物", "sw": "医药生物"}, "sub_axis": "formal_twin"}
    tasks["y"] = {"id": "y", "type": "tool_call", "criteria": {"tool": "query_iwencai_stocks"},
                  "slots": {"industry": "白酒", "sw": "食品饮料"}, "sub_axis": "magnet_ctrl_cond"}

    def mk(dirp, arm, k):
        for s in SEEDS:
            recs = []
            for i in range(8):
                good = i < k
                recs.append({"id": f"t{i}", "type": "tool_call", "ok": good,
                             "why": "工具与参数都对（命中 args_any 之一: {'industry': '食品饮料'}）"
                                    if good else "工具错: 期望 ['get_industry_stocks'] 之一 实得 'query_iwencai_stocks'"})
            recs.append({"id": "x", "type": "tool_call", "ok": True,
                         "why": "工具与参数都对（命中 args_any 之一: {'industry': '医药生物'}）"})
            recs.append({"id": "y", "type": "tool_call", "ok": True, "why": "工具与参数都对"})
            (dirp / f"s{s}_ruler_{arm}.json").write_text(json.dumps(
                {"detailed": {"R_nf4": recs}}, ensure_ascii=False), encoding="utf-8")

    d = pathlib.Path(tempfile.mkdtemp(prefix="magnet_alpha_"))
    mk(d, MAGNET_ARM, 8)      # 磁铁全赢 ⇒ N_REQUIRED/N_REQUIRED
    mk(d, CTRL_ARM, 2)
    r = analyze(d, tasks, say=lambda *a, **k: None)
    # ⭐ 附则 A2：契约 n=N_REQUIRED ⇒ 全赢即 WIN，且 sign_p=(1/2)^N < α ⇒ ⛔ 披露**不该**出现（双向）
    good_a = r["A"]["verdict"] == "WIN" and r["A"].get("n_seeds") == N_REQUIRED \
        and abs((r["A"].get("sign_p") or 0) - sign_p(N_REQUIRED, N_REQUIRED)) < 1e-12
    lines: list[str] = []
    report(r, say=lambda *s: lines.append(str(s[0]) if s else ""))
    blob = "\n".join(lines)
    # ⚠ report() 里那条「功效披露（只印不改）」是无条件打印的（总是显示 p vs α）⇒ e2e 的断言
    #    只看 **b_line 的披露文本**（「未定」/「不带此声明」）—— 5/5 ⇒ 清了 α ⇒ ⛔ 不该出现。
    good_e2e = good_a and ("未定" not in blob) and ("不带此声明" not in blob) and ("允许报" in blob)
    ok &= good_e2e
    print("  [alpha] %s 端到端 %d/%d WIN ⇒ verdict=%s p=%s · b_line 披露**未出现**=%s"
          % ("✓" if good_e2e else "⛔", N_REQUIRED, N_REQUIRED, r["A"]["verdict"],
             r["A"].get("sign_p"), ("未定" not in blob and "不带此声明" not in blob)))

    # ── ⭐ 附则 A2 新增两条回归锁（准则 10：喂已知坏样本，证明会红）────────────────
    def put(s, arm, k):
        """按【逐 seed 不同 k】写一臂的 ruler 产物（⭐ mk() 只能同一 k 铺满所有 seed）。"""
        recs = []
        for i in range(8):
            good = i < k
            recs.append({"id": f"t{i}", "type": "tool_call", "ok": good,
                         "why": "工具与参数都对（命中 args_any 之一: {'industry': '食品饮料'}）" if good
                                else "工具错: 期望 ['get_industry_stocks'] 之一 实得 'query_iwencai_stocks'"})
        recs.append({"id": "x", "type": "tool_call", "ok": True,
                     "why": "工具与参数都对（命中 args_any 之一: {'industry': '医药生物'}）"})
        recs.append({"id": "y", "type": "tool_call", "ok": True, "why": "工具与参数都对"})
        (d / f"s{s}_ruler_{arm}.json").write_text(
            json.dumps({"detailed": {"R_nf4": recs}}, ensure_ascii=False), encoding="utf-8")

    # ① 5/5-only（附则 A2 §3.1）：4/5 逐 seed 赢 ⇒ ⛔ 不是 WIN（必须 UNRESOLVED）
    #    构造：磁铁轴 acc 逐 seed = [8,8,8,8,7]/8 · 对照 = [7,7,7,7,8]/8
    #    ⇒ 前 4 个 seed 赢、第 5 个输 ⇒ nw=4/5；R=0.125 ≤ F7_MAX_R ⇒ ⛔ 不触 F7（才测得到符号检验这条）。
    for i, s in enumerate(SEEDS):
        put(s, MAGNET_ARM, 8 if i < N_REQUIRED - 1 else 7)
        put(s, CTRL_ARM, 7 if i < N_REQUIRED - 1 else 8)
    r5 = analyze(d, tasks, say=lambda *a, **k: None)
    good_only5 = (r5["A"]["verdict"] == "UNRESOLVED"
                  and r5["A"].get("paired_win_seeds") == f"{N_REQUIRED - 1}/{N_REQUIRED}"
                  and r5["A"]["R_primary"] <= F7_MAX_R + EPS)
    ok &= good_only5
    print("  [alpha] %s 4/%d 逐 seed 赢 ⇒ 判据 A=%s（符号检验 %s · R=%.3f）—— 5/5-only 硬要求"
          % ("✓" if good_only5 else "⛔", N_REQUIRED, r5["A"]["verdict"],
             r5["A"].get("paired_win_seeds"), r5["A"]["R_primary"]))

    # ② 入口闸（准则 10 后半）：**只 4/5 就位**（第 5 个 seed 未跑）⇒ 判据 A 必须**未核**，⛔ 不是 WIN
    for arm in (MAGNET_ARM, CTRL_ARM):
        (d / f"s{SEEDS[-1]}_ruler_{arm}.json").unlink()
    r4 = analyze(d, tasks, say=lambda *a, **k: None)
    good_gate = (r4["A"]["verdict"] == "数据未到（未核）" and "缺 seed" in r4["A"]["why"]
                 and r4["A"].get("n_seeds") == N_REQUIRED - 1)
    ok &= good_gate
    print("  [alpha] %s 缺第 %d 个 seed（%d/%d 就位）⇒ 判据 A=%s（⛔ 不是 WIN）"
          % ("✓" if good_gate else "⛔", N_REQUIRED, N_REQUIRED - 1, N_REQUIRED, r4["A"]["verdict"]))
    return ok


def selftest_g_clus() -> bool:
    """⭐ 附则 A1 · G-clus 的回归锁（准则 10：拿**已知坏样本**喂一遍，证明它真的会红）。

    ⚠ 四个方向**各喂一次**（准则 05 双向夹逼）——
      ① 阳性对照：8 聚类**全部**同向为正 ⇒ p = 1/256 ⇒ 必须 **pass**
      ② 处处不优（磁铁 == ctrl8） ⇒ ΣD = 0 ⇒ 必须 **fail**
      ③ 只赢**一个**聚类（其余 7 个平） ⇒ 置换 p = 0.5 ⇒ 必须 **fail**（这条是防"语形记忆"的）
      ④ 缺文件 ⇒ **未核**，⛔ 不是「通过」（准则 10 后半：入口不成立也要红）
      ⑤ `claim_line` 的出口逐条夹逼（含「G-clus[A] 过但 A 未 WIN」⇒ 仍必须 NO；
         含「G[B] 过而 G[A] 未过」⇒ 「超越老师」必须 NO）。
    """
    import tempfile
    ok = True
    SW = ["食品饮料", "电子", "电力设备", "国防军工", "非银金融", "房地产", "医药生物", "家用电器"]
    tids = [f"{k}_{i}" for k in SW for i in range(4)]
    tasks = {t: {"id": t, "type": "tool_call", "sub_axis": "magnet_collq",
                 "criteria": {"tool": "get_industry_stocks", "args_any": [{"industry": "白酒"}]},
                 "slots": {"industry": "白酒", "sw": t.split("_")[0]}} for t in tids}

    def mk(dirp, want: str):
        """want: 'all' = 磁铁全对/对照全错 · 'tie' = 两臂全对 · 'one' = 只有第一个聚类上磁铁赢"""
        for s in SEEDS:
            for arm, nm in ((MAGNET_ARM, "mag"), (CTRL_ARM, "ctl")):
                recs = []
                for t in tids:
                    k = t.split("_")[0]
                    if want == "all":
                        good = (nm == "mag")
                    elif want == "tie":
                        good = True
                    else:                                   # 'one'：只有 SW[0] 这个聚类上磁铁赢
                        good = (k == SW[0] and nm == "mag")
                    recs.append({"id": t, "type": "tool_call", "ok": good,
                                 "why": "工具与参数都对（命中 args_any 之一: {'industry': '白酒'}）"
                                        if good else "工具错: 期望 ['get_industry_stocks'] 之一 实得 'q'"})
                (dirp / f"s{s}_ruler_{arm}.json").write_text(
                    json.dumps({"detailed": {"R_nf4": recs}}, ensure_ascii=False), encoding="utf-8")

    def gA(dirp, want):
        d = pathlib.Path(tempfile.mkdtemp(prefix=f"gclus_{want}_")); mk(d, want)
        return analyze(d, tasks, say=lambda *a, **k: None)["G"]["A"]

    G1, G2, G3 = gA(None, "all"), gA(None, "tie"), gA(None, "one")
    d4 = pathlib.Path(tempfile.mkdtemp(prefix="gclus_none_"))
    G4 = analyze(d4, tasks, say=lambda *a, **k: None)["G"]["A"]

    c1 = G1.get("pass") is True and G1.get("perm_n") == 256 and abs(G1["p_perm"] - 1 / 256) < 1e-12
    c2 = G2.get("pass") is False and G2.get("total_discordant") == 0
    c3 = G3.get("pass") is False and abs(G3["p_perm"] - 0.5) < 1e-12
    c4 = G4.get("pass") is None and G4.get("verdict") == "未核"
    ok &= (c1 and c2 and c3 and c4)
    print("  [g_clus] %s A: 全聚类同向 ⇒ p=1/256 pass(%s) · 处处不优 ⇒ fail(%s) · 只赢一聚类 ⇒ p=0.5 fail(%s) · 缺文件 ⇒ 未核(%s)"
          % ("✓" if (c1 and c2 and c3 and c4) else "⛔", c1, c2, c3, c4))

    # ⑤ G-clus[B] vs 老师：临时把 RULER 指到假目录（⭐ 用被评对象**自己的**读取路径，⛔ 不手搓）
    rdir = pathlib.Path(tempfile.mkdtemp(prefix="gclus_teacher_"))
    rdir.joinpath("tasks.jsonl").write_text(
        "\n".join(json.dumps(v, ensure_ascii=False) for v in tasks.values()), encoding="utf-8")
    rdir.joinpath("deepseek-flash_teacher_v5.json").write_text(json.dumps(
        {"meta": {}, "recs": [{"id": t, "ok": False} for t in tids]}, ensure_ascii=False), encoding="utf-8")
    dmag = pathlib.Path(tempfile.mkdtemp(prefix="gclus_mag_"))

    globals()["RULER"] = rdir                                  # ⚠ 临时改；finally 还原
    try:
        mk(dmag, "all")                                        # 磁铁全对；老师全错 ⇒ 8 聚类全正
        GB = analyze(dmag, tasks, say=lambda *a, **k: None)["G"]["B"]
        c5 = GB.get("pass") is True and GB.get("n_seeds") == len(SEEDS)
        rdir.joinpath("deepseek-flash_teacher_v5.json").unlink()
        GB2 = analyze(dmag, tasks, say=lambda *a, **k: None)["G"]["B"]
        c6 = GB2.get("pass") is None and "未核" in str(GB2.get("why"))
    finally:
        globals()["RULER"] = RULER_ORIG
    ok &= (c5 and c6)
    print("  [g_clus] %s B(vs 老师): 8 聚类全正 ⇒ pass(%s) · 老师文件缺 ⇒ 未核(%s)"
          % ("✓" if (c5 and c6) else "⛔", c5, c6))

    # ⑥ claim_line 出口
    Awin_c = {"verdict": "WIN", "sign_p": 0.0625, "alpha": ALPHA, "alpha_clears": False}
    Awin_f = {"verdict": "WIN", "sign_p": 0.03125, "alpha": ALPHA, "alpha_clears": True}
    Alose = {"verdict": "UNRESOLVED"}
    gp = {"pass": True, "p_perm": 0.0039}
    gf = {"pass": False, "why": "未过", "p_perm": 0.9}
    gn = {"pass": None, "why": "数据未到"}
    q = [
        ("A未WIN + G[A]过", claim_line(Alose, {"A": gp, "B": gp}, "A"), "ISSUED = NO", "不能单独解锁"),
        ("A WIN + G[A]未核", claim_line(Awin_c, {"A": gn, "B": gp}, "A"), "ISSUED = NO", "没跑"),
        ("A WIN + G[A]未过", claim_line(Awin_c, {"A": gf, "B": gp}, "A"), "ISSUED = NO", "G-clus[A]"),
        ("A WIN(4/4) + G[A]过", claim_line(Awin_c, {"A": gp, "B": gp}, "A"), "ISSUED = YES", "全靠"),
        ("A WIN(5/5) + G[A]过", claim_line(Awin_f, {"A": gp, "B": gp}, "A"), "ISSUED = YES", None),
        ("超越老师: G[B]过而G[A]未过", claim_line(Awin_c, {"A": gf, "B": gp}, "B"), "ISSUED = NO", "G-clus[A]"),
        ("超越老师: A未WIN", claim_line(Alose, {"A": gp, "B": gp}, "B"), "ISSUED = NO", None),
        ("超越老师: 两关全过", claim_line(Awin_c, {"A": gp, "B": gp}, "B"), "ISSUED = YES", "跨引擎混淆"),
    ]
    for nm, txt, want, must in q:
        good = (want in txt) and (must is None or must in txt)
        if nm == "A WIN(5/5) + G[A]过":
            good = good and ("全靠" not in txt)          # ⭐ 反向：清了 α 就**不该**再带"全靠"
        ok &= good
        print("  [g_clus] %s %s ⇒ %s" % ("✓" if good else "⛔", nm, txt[:118]))
    return ok


def wanted_verdict(k: str) -> str:
    return {"WIN": "WIN", "not_win": "UNRESOLVED", "UNRESOLVED": "UNRESOLVED"}[k]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--runs-dir", default=str(RUNS))
    # ⭐ 判决产物**另立目录**（准则 31）：⛔ 不写进 `_ruler_runs/` —— 那里是它自己的**输入**命名空间，
    #    把产出丢进去 = 下一次任何 `_ruler_runs/*.json` 的读者都会把它当一条 run。
    ap.add_argument("--out", default=str(ROOT / "logs/tmp/_mc4/VERDICT_magnet.json"))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    runs = pathlib.Path(a.runs_dir)
    tasks = load_tasks()
    res = analyze(runs, tasks)
    report(res)
    outp = pathlib.Path(a.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    print("\n落盘:", outp)
    return 0 if res["A"]["verdict"] in ("WIN", "LOSE", "UNRESOLVED") else 2


if __name__ == "__main__":
    raise SystemExit(main())
