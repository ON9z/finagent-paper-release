# -*- coding: utf-8 -*-
"""MC-4 · **磁铁臂 v2**判决器 —— 逐字执行 `docs/mc4-magnet-v2-prereg-20261016.md` §3–§5。

═══ 它自己的规矩（准则 19：先读对象自己声明的约束）═══
· ⛔ 只读产物（`_ruler_runs/*.json` + `hard_ruler_v2/tasks.jsonl`）；⛔ 不重跑任何模型。
· ⛔ 无开关、无参数 —— 口径**由冻结的预注册文件决定**（加开关 = 制造事后挑口径的空间）。
· ⭐ 主判 = `contract_collq`（`args_any=[{申万一级名}]`，回显口语名不得分），
  次判 = `lenient_collq`（**只报**，⛔ 不得推翻主判）。
· ⭐ **判据 B（超越老师）**：**仅当**下面的 §4 闸开（A WIN **且** 守卫全过 **且** 无否证）时才**算、才报**
  （§4 逐字「⛔ 判据 A 未 WIN 之前不许**报**判据 B」·§6.1「WIN ⇒ 才允许进判据 B」）。
  老师 bar = `hard_ruler_v2/deepseek-flash_teacher.json`（deepseek-flash · temp0 · max_tokens3000 · 多数票 3）；
  「超越」= `M(magnet_v2, contract_collq) > 老师同口径值`。⚠ 学生 NF4·256tok / 老师 API·3000tok ⇒ **非同条件**（§4 已声明）。
  ⛔ 缺老师 bar ⇒ 报「不可测」，**⛔ 不改 A 的判决**。
· ⭐ 单位 = **18 名**（名字内 4 句式不独立）⇒ 逐题 micro 之外**同时**报 per-name macro，
  并以 18 名为单位做配对稳健性复核；⛔ 不拿 72 当 N。
· rc：数据齐 ⇒ 0（判决文本在输出里）；缺**主判数据** ⇒ 2 并列缺失文件。

⭐ `--fixture <dir>`：**只**把**整个输入树**换掉（喂靶专用 · 准则 10），
   ⛔ **不动任何口径/阈值/轴定义** —— 它不是「挑口径的开关」（那种开关已被判为错的形状）。
   目录形状同 `logs/tmp/_mc4`：`_ruler_runs/` · `<CTRL_ARM>/` · `hard_ruler_v2/tasks.jsonl`。

用法：`python -X utf8 docs/mc4-magnet-v2-verdict.py`（喂靶加 `--fixture <dir>`）
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics as st
from math import comb

ROOT = pathlib.Path(__file__).resolve().parent.parent
CTRL_ARM = "distill_v2_scale71_arm_7b_s15_18"
MAG_ARM = "distill_v2_magnet_v2_arm_7b"
SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019]
ALPHA = 0.05
DELTA_WIN = 0.15          # §4 字面
CF_MARGIN = 0.02          # §4 守卫：M(mag) >= M(ctrl8) - 0.02
# ⚠ 下面两条是【本器取值】—— 冻结文本只写「显著」。它们只在**远离边界**时才触发，
#    目的是别把 1/40 的一次手滑判成「口径污染」/别把 1 次巧合判成「暴露在教映射」。
F8_LINE = 0.90            # 「正式名孪生…显著低于 100%」⇒ 本器把「显著」落成 <0.90
F9_MULT = 2.0             # 「显著 > 底模 v1 尺 1/48」⇒ 本器落成 >2×

# ── 轴定义（§2/§4，字面）───────────────────────────────────────────────
PRIMARY = "contract_collq"
SECONDARY = "lenient_collq"
GUARD_AXES = ("magnet_ctrl_cond", "formal_twin")

R = RUNS = RULER = None   # 由 _bind() 按 fixture 一次性绑定


def _bind(root: pathlib.Path) -> None:
    global R, RUNS, RULER
    R = root
    RUNS = root / "_ruler_runs"
    RULER = root / "hard_ruler_v2" / "tasks.jsonl"


# ══ 读尺：id → (sub_axis, slots) ══
def load_ruler() -> dict[str, dict]:
    out = {}
    for ln in RULER.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            t = json.loads(ln)
            out[t["id"]] = t
    return out


def arm_of(run: dict, arm_key: str) -> dict | None:
    a = (run.get("arms") or {}).get(arm_key)
    return a if isinstance(a, dict) else None


def per_axis(run: dict, arm_key: str, ruler: dict[str, dict]) -> dict[str, list[bool]]:
    """把该次运行的 `detailed` 逐条挂回尺的 sub_axis ⇒ {axis: [ok,...]}。"""
    acc: dict[str, list[bool]] = {}
    for rec in (run.get("detailed") or {}).get(arm_key) or []:
        tid = rec.get("id")
        t = ruler.get(tid)
        if t is None:
            continue
        acc.setdefault(t.get("sub_axis") or "?", []).append(bool(rec.get("ok")))
    return acc


def rate(oks: list[bool]) -> float | None:
    return (sum(1 for x in oks if x) / len(oks)) if oks else None


def read_json(p: pathlib.Path):
    if not p.exists() or p.stat().st_size == 0:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:                                  # noqa: BLE001
        print(f"  ⛔ 读不动 {p.name}: {e}")
        return None


def sign_p_one_sided(k: int, n: int) -> float:
    """P(X >= k), X~Bin(n, 1/2) —— 单侧符号检验。"""
    return sum(comb(n, i) for i in range(k, n + 1)) / (2 ** n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", default=None,
                    help="⭐ 喂靶专用：换掉【整个输入树】（⛔ 不动任何口径/阈值/轴定义）")
    a = ap.parse_args()
    _bind(pathlib.Path(a.fixture) if a.fixture else (ROOT / "logs" / "tmp" / "_mc4"))
    if not RULER.exists():
        print(f"⛔ 缺尺 {RULER}")
        return 2
    ruler = load_ruler()

    # ── 1. 收产物 ───────────────────────────────────────────────────
    missing: list[str] = []
    mag, ctrl, base = {}, {}, None
    for s in SEEDS:
        for tag, arm, store, tagdir in (
            ("ruler2", MAG_ARM, mag, RUNS),
            ("ruler2", CTRL_ARM, ctrl, RUNS),
        ):
            p = tagdir / f"s{s}_{tag}_{arm}.json"
            d = read_json(p)
            if d is None:
                missing.append(str(p))
            else:
                store[s] = d
    base = read_json(RUNS / "base_ruler2.json")

    mag_cf, ctrl_cf = {}, {}
    for s in SEEDS:
        for v in (5, 6, 7):
            p1 = RUNS / f"s{s}_cf{v}_{MAG_ARM}.json"
            d1 = read_json(p1)
            if d1 is None:
                missing.append(str(p1))
            else:
                mag_cf[(s, v)] = d1
            p2 = R / CTRL_ARM / f"s{s}_evalcf{v}.json"
            d2 = read_json(p2)
            if d2 is None:
                missing.append(str(p2))
            else:
                ctrl_cf[(s, v)] = d2

    if missing:
        print("⛔ 缺主判数据（rc=2）—— 列出待产文件：")
        for m in missing:
            print("   ", m)
        return 2

    # ── 2. 逐 seed 逐轴准确率 ────────────────────────────────────────
    def axis_acc(store, s, axis):
        run = store[s]
        m = per_axis(run, "R_nf4", ruler)
        return rate(m.get(axis) or [])

    def series(store, axis):
        return {s: axis_acc(store, s, axis) for s in SEEDS}

    def M(store, axis):
        return st.median(series(store, axis).values())

    def Rg(store, axis):
        v = list(series(store, axis).values())
        return max(v) - min(v)

    print("═" * 78)
    print("MC-4 · 磁铁臂 v2 判决（预注册 docs/mc4-magnet-v2-prereg-20261016.md §3–§5）")
    print("═" * 78)
    print(f"尺 = {RULER}  共 {len(ruler)} 题")
    for axis in (PRIMARY, SECONDARY, *GUARD_AXES, "clean", "control_easy"):
        n = sum(1 for t in ruler.values() if t.get("sub_axis") == axis)
        print(f"  轴 {axis:<18} n={n}")

    # ── 3. 主判：contract_collq ──────────────────────────────────────
    print("\n── §3 主判轴 contract_collq（契约口径 · 回显口语名不得分）──")
    ms, cs = series(mag, PRIMARY), series(ctrl, PRIMARY)
    print(f"{'seed':>10} {'magnet_v2':>10} {'ctrl8':>10} {'Δ':>8}  胜?")
    wins = 0
    for s in SEEDS:
        d = ms[s] - cs[s]
        w = ms[s] > cs[s]
        wins += w
        print(f"{s:>10} {ms[s]:>10.4f} {cs[s]:>10.4f} {d:>+8.4f}  {'★' if w else ''}")
    M_mag, M_ctrl = st.median(ms.values()), st.median(cs.values())
    D_contract = M_mag - M_ctrl
    p_sign = sign_p_one_sided(wins, len(SEEDS))
    print(f"{'M(median)':>10} {M_mag:>10.4f} {M_ctrl:>10.4f} {D_contract:>+8.4f}")
    print(f"  R(magnet)={Rg(mag, PRIMARY):.4f}  R(ctrl8)={Rg(ctrl, PRIMARY):.4f}")
    print(f"  逐 seed 配对：{wins}/{len(SEEDS)} seed 严格更优 ⇒ 单侧符号检验 p={p_sign:.5f}"
          f"（地板 {1/2**len(SEEDS):.5f}，α={ALPHA}）")

    # ── 3b. 单位=18 名 的 macro + 配对稳健性 ─────────────────────────
    names = sorted({t["slots"]["industry"] for t in ruler.values()
                    if t.get("sub_axis") == PRIMARY and t.get("slots")})

    def name_acc(store, s):
        """{口语名: 该名 4 句式的准确率}（只用 PRIMARY 轴）。"""
        idx = {r["id"]: r for r in (store[s].get("detailed") or {}).get("R_nf4") or []}
        byn: dict[str, list[bool]] = {}
        for t in ruler.values():
            if t.get("sub_axis") != PRIMARY:
                continue
            rec = idx.get(t["id"])
            if rec is None:
                continue
            byn.setdefault(t["slots"]["industry"], []).append(bool(rec.get("ok")))
        return {k: rate(v) for k, v in byn.items()}

    mag_n = {s: name_acc(mag, s) for s in SEEDS}
    ctrl_n = {s: name_acc(ctrl, s) for s in SEEDS}
    mean_by_name = lambda store_n, n: st.mean([store_n[s][n] for s in SEEDS])  # noqa: E731
    macro_m = st.mean(mean_by_name(mag_n, n) for n in names)
    macro_c = st.mean(mean_by_name(ctrl_n, n) for n in names)
    print(f"\n  ⭐ 单位={len(names)} 名（macro，名字内 4 句式等权）："
          f"magnet={macro_m:.4f}  ctrl8={macro_c:.4f}  Δ_macro={macro_m - macro_c:+.4f}")
    nm_pos = 0
    print(f"  {'名':<6} {'magnet':>8} {'ctrl8':>8} {'Δ':>8}   （⭐ F5/F9 要读这张表：增益在哪些名字上）")
    for n in names:
        a, b = mean_by_name(mag_n, n), mean_by_name(ctrl_n, n)
        nm_pos += a > b
        print(f"  {n:<6} {a:>8.3f} {b:>8.3f} {a - b:>+8.3f}")
    p_names = sign_p_one_sided(nm_pos, len(names))
    print(f"  逐名配对：{nm_pos}/{len(names)} 名更优 ⇒ p={p_names:.5f}"
          f"（⭐ 稳健性复核，⛔ 不用 72 当 N）")

    # ── 4. 次判（只报）──────────────────────────────────────────────
    print("\n── §2 次判轴 lenient_collq（= v1 口径 · ⛔ 只报，不得推翻主判）──")
    D_len = st.median(series(mag, SECONDARY).values()) - st.median(series(ctrl, SECONDARY).values())
    print(f"  M(magnet)={st.median(series(mag, SECONDARY).values()):.4f}"
          f"  M(ctrl8)={st.median(series(ctrl, SECONDARY).values()):.4f}  Δ_lenient={D_len:+.4f}")

    # ── 5. 守卫 ────────────────────────────────────────────────────
    print("\n── §4 守卫 ──")
    guards_broken = []
    for axis in GUARD_AXES:
        d = M(mag, axis) - M(ctrl, axis)
        bad = d < -DELTA_WIN
        guards_broken += [axis] if bad else []
        print(f"  Δ_{axis:<18} = {d:+.4f}  {'⛔ 破' if bad else '✓'}")
    merged = {}
    for s in SEEDS:
        om = sum(1 for v in (5, 6, 7) for r in (mag_cf[(s, v)].get("detailed") or {}).get("R_nf4") or []
                 if r.get("ok"))
        nm = sum(len((mag_cf[(s, v)].get("detailed") or {}).get("R_nf4") or []) for v in (5, 6, 7))
        oc = sum(1 for v in (5, 6, 7) for r in (ctrl_cf[(s, v)].get("detailed") or {}).get("R_nf4") or []
                 if r.get("ok"))
        nc = sum(len((ctrl_cf[(s, v)].get("detailed") or {}).get("R_nf4") or []) for v in (5, 6, 7))
        merged[s] = (om / nm, oc / nc, nm, nc)
    Mm = st.median(v[0] for v in merged.values())
    Mc = st.median(v[1] for v in merged.values())
    cf_bad = Mm < Mc - CF_MARGIN
    guards_broken += ["cf567_merged"] if cf_bad else []
    n_tot = next(iter(merged.values()))[2]
    print(f"  cf5/6/7 合并（n={n_tot}/seed）：M(magnet)={Mm:.4f}  M(ctrl8)={Mc:.4f}"
          f"  Δ={Mm - Mc:+.4f}  {'⛔ 破' if cf_bad else '✓'}（线 {Mc - CF_MARGIN:.4f}）")

    # ── 6. 否证 F1–F9 ──────────────────────────────────────────────
    print("\n── §5 否证 F1–F9 ──")
    fire = []
    def F(tag, cond, note):
        if cond:
            fire.append(tag)
        print(f"  {tag:<4} {'★命中' if cond else '未命中'}  {note}")
    F("F1", D_contract <= 0, f"Δ_contract_collq={D_contract:+.4f} ≤ 0 ⇒ 语料无效")
    F("F2", M(mag, "formal_twin") - M(ctrl, "formal_twin") < -DELTA_WIN,
      f"Δ_formal_twin={M(mag, 'formal_twin') - M(ctrl, 'formal_twin'):+.4f}")
    F("F3", M(mag, "magnet_ctrl_cond") - M(ctrl, "magnet_ctrl_cond") < -DELTA_WIN,
      f"Δ_magnet_ctrl_cond={M(mag, 'magnet_ctrl_cond') - M(ctrl, 'magnet_ctrl_cond'):+.4f}")
    F("F4", cf_bad, f"cf567 合并 Δ={Mm - Mc:+.4f} < -{CF_MARGIN}")
    F("F5", False, "⚠ 需人读上面 18 名表（增益是否只落在语形近的名字上）—— 本器【不判】")
    # F6 非 JSON / 截断率（定义：why 含「没有字符串 tool（实为 NoneType）」= 回复解析不出 tool）
    def parsefail(store, axis):
        tot = bad = 0
        for s in SEEDS:
            for rec in (store[s].get("detailed") or {}).get("R_nf4") or []:
                t = ruler.get(rec.get("id"))
                if not t or t.get("sub_axis") != axis:
                    continue
                tot += 1
                if "没有字符串 tool" in (rec.get("why") or ""):
                    bad += 1
        return (bad / tot) if tot else 0.0, bad, tot
    pf_m = parsefail(mag, PRIMARY)
    pf_c = parsefail(ctrl, PRIMARY)
    F("F6", pf_m[0] > 0.05 or pf_c[0] > 0.05,
      f"解析失败率 magnet={pf_m[0]:.3f}({pf_m[1]}/{pf_m[2]}) ctrl8={pf_c[0]:.3f}({pf_c[1]}/{pf_c[2]})"
      f"（判据 >5%）")
    F("F7", Rg(mag, PRIMARY) > 0.25, f"R(magnet,contract)={Rg(mag, PRIMARY):.4f} > 0.25 ⇒ seed 脆")
    F("F8", M(mag, "formal_twin") < F8_LINE,
      f"formal_twin 绝对水平 M(magnet)={M(mag, 'formal_twin'):.4f}"
      f"（冻结文本=「显著低于 100%」⇒ 本器落成 <{F8_LINE}，⚠ 实现取值，已声明）")
    if base is None:
        print("  F9   ⚠ 未核 —— 缺底模产物 base_ruler2.json（⛔ 不写成「未命中」）")
    else:
        bm = per_axis(base, "B_nf4", ruler)
        b_acc = rate(bm.get(PRIMARY) or [])
        F("F9", b_acc is not None and b_acc > (1 / 48.0) * F9_MULT,
          f"M(底模, contract_collq)={b_acc:.4f} vs v1 尺上底模 1/48={1 / 48:.4f}"
          f"（「显著 >」⇒ 本器落成 >{F9_MULT}×，⚠ 实现取值，已声明）")

    # ── 7. 判决 ────────────────────────────────────────────────────
    print("\n" + "═" * 78)
    if D_contract <= -DELTA_WIN:
        verdict = "LOSE"
    elif wins == len(SEEDS) and D_contract >= DELTA_WIN:
        verdict = "WIN"
    else:
        verdict = "UNRESOLVED"
    # ⚠ 2026-10-16 订正（喂靶抓出 · `_feed_verdict_v2.py` 场景 `win_f7`）：
    #   F7 的降级原先**只打印、不执行** ⇒ 头条写 `**WIN**`，而 §5 逐字要求
    #   「判据 A 的 WIN/LOSE **一律降为 UNRESOLVED**」。现把降级落到 `verdict` 本身。
    #   ⛔ 未动任何阈值/轴/单位 —— 只补执行冻结文本那**一句**（准则 09：接线≠生效）。
    f7_demoted = ("F7" in fire) and verdict in ("WIN", "LOSE")
    if f7_demoted:
        verdict = "UNRESOLVED"
    print(f"判据 A（主 · contract_collq）：**{verdict}**")
    if f7_demoted:
        print("  ⚠ 已按 §5 F7 降级：R(magnet, contract_collq) > 0.25 ⇒ seed 脆 ⇒"
              " WIN/LOSE 一律降为 UNRESOLVED")
    print(f"  Δ={D_contract:+.4f} · {wins}/{len(SEEDS)} seed 严格更优 · p={p_sign:.5f}")
    print(f"守卫：{'✅ 全过' if not guards_broken else '⛔ 破 ' + ','.join(guards_broken)}")
    print(f"否证命中：{fire if fire else '无'}")
    if verdict == "WIN" and not guards_broken and not fire:
        print("⇒ ✅ 语料有效（判据 A WIN + 守卫全过 + 无否证）⇒ **才允许**进判据 B（老师参照）")
        # ── 8. 判据 B（超越老师）· ⛔ 只在本闸开时算/报（§4「未 WIN 前不许报 B」· §6.1）──
        #    ⭐ 复用【同一个】`rate()` 与【同一个】id→ruler.sub_axis 的 join（准则 32：
        #    老师与学生的口径必须由**同一个函数**产出，⛔ 不另写一把尺子）。
        #    ⚠ `M_mag`（学生，5 seed 中位）在上面 :183 已算 ⇒ ⛔ 不重算。
        tf = read_json(R / "hard_ruler_v2" / "deepseek-flash_teacher.json")
        if tf is None:
            print("   判据 B：⛔ 缺老师 bar（hard_ruler_v2/deepseek-flash_teacher.json 未就绪）"
                  "⇒ **不可测**（⛔ 不改 A 的判决）")
        else:
            t_ok = [bool(rec.get("ok")) for rec in (tf.get("recs") or [])
                    if (ruler.get(rec.get("id")) or {}).get("sub_axis") == PRIMARY]
            t_acc = rate(t_ok)
            if t_acc is None:
                print("   判据 B：⛔ 老师 bar 的 recs 未挂上尺（id 对不上）⇒ **不可测**")
            else:
                b_win = M_mag > t_acc
                print(f"   判据 B（超越老师）：M(magnet_v2, contract_collq)={M_mag:.4f}"
                      f" vs 老师={t_acc:.4f}（n={len(t_ok)}）⇒ **{'WIN' if b_win else 'LOSE'}**")
                print("     ⚠ 非同条件：学生 NF4·256tok / 老师 API·3000tok·多数票3（§4 已声明）")
    elif verdict == "WIN":
        print("⇒ ⚠ A WIN 但守卫/否证有破口 ⇒ ⛔ 不许宣布「成功」（§4 字面）")
    elif verdict == "LOSE":
        print("⇒ ⛔ 语料无效 ⇒ 本杠杆收线（F1 若同时命中，即设计层面的别名/意图错）")
    else:
        print("⇒ ⚠ 未决 ⇒ 按 §6 收线或重设计，⛔ 不许事后改口径")
    print(f"⚠ 次判 lenient Δ={D_len:+.4f}（⛔ 只报，不得推翻主判）")
    if "F7" in fire and not f7_demoted:
        print("⚠ F7 命中（headline 原非 WIN/LOSE ⇒ 无需降级 · §5 字面已满足）")
    print("═" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
