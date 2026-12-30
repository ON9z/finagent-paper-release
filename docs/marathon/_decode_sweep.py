# -*- coding: utf-8 -*-
"""推理/解码面：把 `max_new_tokens` 变成**自变量** —— 薄包装，⛔ 不改任何冻结件。

背景：`docs/marathon/A5-llm-instantiation.md` §2.5.1f-补 的三条「未闭」理由之二 =
「**装置没有自变量入口**（`max_new_tokens` 在冻结评测器里是常量，没有可拨的旋钮）」。

本件的做法**不是**改冻结件，而是复用仓里**已有的先例**
（`logs/tmp/_mc4/_eval_magnet_arm.py`：`m.M.SNAP = ...` 后 `sys.argv = [...]` 再调 `m.M.main()`）：
把模块级全局 `MAX_NEW` 在**每次调用前重绑**成新的 k，再调**同一个** `main()`。
⇒ 解码常量成为同一次运行里的自变量，而 prompt/scorer/解码逻辑**一字未改**。

⛔ 判分 / prompt 构造 / 解码**全部**由冻结件自己做（本件 ⛔ 不重写 `build_prompt` / `SCORERS` /
   `generate` —— 记忆 `work-style-probe-must-use-the-objects-own-builder`：手搓 prompt 会漏契约句，
   造出的「假象」与真值方向相反）。
⛔ 产物写 `logs/tmp/_mc4/_decode_sweep/`，⛔ **不进** `_ruler_runs/` —— 那是
   `scripts/mc4_decode_guard.py` 的**扫描域**（准则 31：产物不得落进它自己的扫描范围，
   且那条闸要求「全部三元组逐字相同」，带不同 cap 的产物混进去会让它变红）。

⚠ **未跑过**（截至 2026-10-17 晚：单卡被四臂链占用 · ⛔ 不并 GPU）。`--plan` 只做**静态**接线自证，
   ⛔ 它**不证明**端到端生效（准则 09：接线 ≠ 生效；端到端要一次真跑）。

用法（要 GPU）：
  python -X utf8 docs/marathon/_decode_sweep.py --plan
  python -X utf8 docs/marathon/_decode_sweep.py \
      --adapter logs/tmp/_mc4/_arms_7b/arms_L0/s20261015 \
      --corpus logs/tmp/_mc4/hard_ruler_v1 --ks 16,24,32,48 --tag dec_L0

⭐ **逐 k 增量调用也合法**（2026-10-18 修）：`--ks 16` 单独一次只跑 k=16，并把**盘上同 tag 同 adapter**
   的全部 k 纳入汇总；只有 1 个 k 时报「中间态 ⇒ 不产出 acc(k)」（⚠ 那不是「绿」）。
   这条是为了让 `logs/tmp/_mc4/_wait_and_run_decode.sh`（逐 k 一个进程）真的能跑起来 ——
   ⚠ 该排队器原先每次调用都被本件的「≥2 个 k」入口条件打回 rc=2，产 0 件。

⭐⭐ **2026-10-19 · pre-data 订正：阶梯原为 `k∈{64,128,256}`，三个点全在【不绑定区】** ——
   实测量（912 条已生成输出，`logs/tmp/_mc4/_raw/*/details_raw.jsonl`，同一 `hard_ruler_v1` 语料族，
   Qwen2.5 tokenizer 逐条计数）：`p25=19 · p50=20 · p80=24 · p95=32 · max=39`（token）。
   ⇒ `k=64` / `k=128` / `k=256` **都不会截断任何一条** ⇒ 贪心解码下三次生成**逐字节相同** ⇒
   `acc(k)` **结构上必为常数** ⇒ 预注册的 `acc(64) < acc(256)` **不可能成立**（准则 06：判据恒真/恒假 =
   死闸），而它会被读成「诚实的 null ⇒ 该面收线」。⭐ 那不是实验结论，是**阶梯没进绑定区**。
   新阶梯按**机械规则**从同一分布导出（⛔ 不是看 acc 之后挑的；此时 `_decode_sweep/` **0 件**）：
   `k=p25→16` · `k=p80→24` · `k=p95→32` · `k=控制→ceil((max+8)/8)*8=48`（距观测 max 留 ≥8 token 余量）。
   截断率（同一分布实测）：`k=16 → 89.1%` · `24 → 18.6%` · `32 → 4.9%` · `48 → 0%`。
   复跑：见 `docs/goal1-negverdict-audit-20261016.md` §4.111 的表。
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
EVAL_SRC = REPO / "scripts/mc4_probe_eval.py"
SNAP_SRC = REPO / "logs/tmp/_mc4/_eval_scale71_arm_nf4.py"
DEFAULT_OUTDIR = "logs/tmp/_mc4/_decode_sweep"
FORBIDDEN = ("_ruler_runs", "_arms_7b", "distill_v2_magnet_arm_7b", "ctrl8")


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)          # ⚠ __name__ != "__main__" ⇒ 不自动跑它的 main()
    return m


def static_wiring() -> list[str]:
    """静态证明：`MAX_NEW` 是模块级全局，且 `generate(...)` 与产物字段都**读**它（⛔ 不是局部常量）。"""
    src = EVAL_SRC.read_text(encoding="utf-8")
    tree = ast.parse(src)
    reads, rebinds = 0, []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "generate":
            for kw in node.keywords:
                if kw.arg == "max_new_tokens" and isinstance(kw.value, ast.Name) \
                        and kw.value.id == "MAX_NEW":
                    reads += 1
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "MAX_NEW":
                    rebinds.append(getattr(node, "lineno", -1))
    mod_level = [ln for ln in rebinds if ln < 60]      # 模块级那一条
    msgs = [f"静态：generate(max_new_tokens=MAX_NEW) 读全局 = {reads} 处",
            f"静态：MAX_NEW 赋值行 = {rebinds}（模块级 {mod_level}）"]
    if reads != 1 or len(mod_level) != 1:
        msgs.append(f"⛔ 静态接线**不符预期**：reads={reads} 模块级赋值={mod_level}")
    else:
        msgs.append("✅ 静态接线成立（⛔ 静态 ≠ 生效；端到端要一次真跑）")
    return msgs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", help="adapter 目录（`--plan` 时可省）")
    ap.add_argument("--corpus", default="logs/tmp/_mc4/hard_ruler_v1")
    ap.add_argument("--ks", default="16,24,32,48",
                    help="逗号分隔的 max_new_tokens 取值（自变量）；⚠ 默认阶梯按 2026-10-19 输出长度分布定 "
                         "（p25/p80/p95/max+8 → 16/24/32/48），⛔ 三个点全在不绑定区就等于没做实验")
    ap.add_argument("--tag", default="dec", help="产物名前缀")
    ap.add_argument("--outdir", default=DEFAULT_OUTDIR)
    ap.add_argument("--plan", action="store_true", help="只打印计划 + 静态接线自证，⛔ 不加载模型")
    a = ap.parse_args()

    ks = [int(x) for x in a.ks.split(",") if x.strip()]
    if not ks:
        print("⛔ ks 为空", flush=True)
        return 2
    if len(set(ks)) != len(ks) or min(ks) <= 0:
        print(f"⛔ ks 非法：{ks}", flush=True)
        return 2

    outdir = (REPO / a.outdir)
    bad = [w for w in FORBIDDEN if w in outdir.as_posix()]
    if bad:
        print(f"⛔ outdir 落进禁用域 {bad}（准则 31 / 解码闸扫描域）：{outdir}", flush=True)
        return 2
    outdir.mkdir(parents=True, exist_ok=True)

    M = _load("mc4_probe_eval", EVAL_SRC)
    for line in static_wiring():
        print("[decode-sweep]", line, flush=True)
    print(f"[decode-sweep] 冻结件里的原值 MAX_NEW={M.MAX_NEW}（⛔ 不改文件，只重绑本进程里的模块属性）",
          flush=True)

    plan = []
    for k in ks:
        out = f"{a.outdir}/{a.tag}_k{k}.json"
        plan.append({"k": k, "out": out})
        print(f"[decode-sweep] 计划 k={k} ⇒ {out}", flush=True)

    if a.plan:
        M.MAX_NEW = ks[0]
        ok = (M.MAX_NEW == ks[0])
        print(f"[decode-sweep] 重绑自证：设 {ks[0]} ⇒ 读回 {M.MAX_NEW} ⇒ {'✅' if ok else '⛔'}", flush=True)
        print("[decode-sweep] --plan 结束（⛔ 未加载模型、⛔ 未产出任何评测件）", flush=True)
        return 0 if ok else 2

    if not a.adapter:
        print("⛔ 非 --plan 必须给 --adapter", flush=True)
        return 2
    ad = (REPO / a.adapter).resolve() if not pathlib.Path(a.adapter).is_absolute() \
        else pathlib.Path(a.adapter)
    if not (ad / "adapter_model.safetensors").exists():
        print(f"⛔ adapter 缺：{ad}", flush=True)
        return 2

    S = _load("_ev_scale71", SNAP_SRC)
    M.SNAP = S.resolve_snap()                    # ⭐ 与 _eval_magnet_arm 同一手法（7B snapshot）
    print(f"[decode-sweep] SNAP={M.SNAP}", flush=True)

    rcs = {}
    for row in plan:
        k = row["k"]
        M.MAX_NEW = k                            # ⭐ 唯一自变量
        target = REPO / row["out"]
        if target.exists() and target.stat().st_size > 0:
            print(f"[decode-sweep] skip k={k}（已在盘 {row['out']}）", flush=True)
            rcs[k] = 0
            continue
        sys.argv = ["mc4_probe_eval.py", "--adapter", str(ad), "--arms", "R_nf4",
                    "--corpus", a.corpus, "--out", row["out"]]
        print(f"[decode-sweep] ▶ k={k} MAX_NEW={M.MAX_NEW}", flush=True)
        rcs[k] = M.main()
        print(f"[decode-sweep] ◀ k={k} rc={rcs[k]} -> {row['out']}", flush=True)

    # ---- ⭐ 汇总口径 = 盘上【同 tag 且同 adapter】的**全部** k，⛔ 不是本进程的 `ks` ----
    # 存在理由（2026-10-18 15:2x 实测订正）：`logs/tmp/_mc4/_wait_and_run_decode.sh` 是**逐 k 起一个进程**
    #   （`--ks "$k"`，一次一个 ⇒ 中途死掉不丢已产的那几个），而本件原先把「≥2 个 k」当**入口**条件
    #   ⇒ 那个排队器**每一次调用都 rc=2 空转**：产 0 件、日志只留下「跑过 · rc=2」。
    #   实测判据（两条同形命令，只差 ks）：
    #     `--plan --ks 64`     → rc=2 `⛔ 自变量至少要 2 个取值`
    #     `--plan --ks 64,128` → rc=0
    #   ⇒ 「需要 ≥2 个 k」是**汇总**阶段的前提，⛔ 不是**入口**条件 ⇒ 挪到这里。
    #   ⚠ 只认 `^{tag}_k(\d+)\.json$`（准则 31：`{tag}_summary.json` 不被本扫描命中）。
    _pat = re.compile(rf"^{re.escape(a.tag)}_k(\d+)\.json$")
    splan, splan_skip = [], []
    for p in sorted(outdir.glob(f"{a.tag}_k*.json")):
        m = _pat.match(p.name)
        if not m:
            continue
        if p.stat().st_size <= 0:
            splan_skip.append((p.name, "空文件"))
            continue
        try:
            o = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:                     # noqa: BLE001
            splan_skip.append((p.name, f"读不了：{e}"))
            continue
        if str(o.get("adapter")) != str(ad):
            splan_skip.append((p.name, f"adapter 不同：{o.get('adapter')}"))
            continue
        splan.append({"k": int(m.group(1)), "out": p.relative_to(REPO).as_posix()})
    splan.sort(key=lambda r: r["k"])
    ksum = [r["k"] for r in splan]
    print(f"[decode-sweep] 汇总口径：盘上同 tag 同 adapter ⇒ {ksum}"
          + (f"（跳过 {splan_skip}）" if splan_skip else ""), flush=True)
    if len(splan) < 2:
        print(f"[decode-sweep] ⛔ 只有 {len(splan)} 个 k ⇒ **不产出 acc(k)/flips**"
              f"（逐 k 累积的中间态，⛔ 不是「绿」；要 ≥2 个 k 才有对比）", flush=True)
        return 0 if all(v == 0 for v in rcs.values()) else 2

    # ---- 汇总（只读产物，⛔ 不重算判分：ok 由冻结件写）----
    per = {}
    byid = {}
    for row in splan:
        p = REPO / row["out"]
        if not p.exists():
            print(f"[decode-sweep] ⛔ 缺产物 {row['out']} ⇒ 判不了", flush=True)
            return 2
        o = json.loads(p.read_text(encoding="utf-8"))
        det = o.get("detailed", {})
        items = [it for items in det.values() for it in items]
        n = len(items)
        ok = sum(1 for it in items if it.get("ok") is True)
        bt = {}
        for it in items:
            d = bt.setdefault(it.get("type", "?"), [0, 0])
            d[0] += 1
            d[1] += 1 if it.get("ok") is True else 0
        per[row["k"]] = {"n": n, "ok": ok, "acc": (ok / n if n else None),
                         "by_type": {t: {"n": v[0], "ok": v[1], "acc": (v[1] / v[0] if v[0] else None)}
                                     for t, v in sorted(bt.items())},
                         "max_new_tokens_field": o.get("max_new_tokens")}
        byid[row["k"]] = {it["id"]: (it.get("ok") is True) for it in items}

    print("\n[decode-sweep] === acc(k) ===", flush=True)
    for k in ksum:
        r = per[k]
        print(f"  k={k:>4}  acc={r['acc']:.4f}  ({r['ok']}/{r['n']})  "
              f"产物字段 max_new_tokens={r['max_new_tokens_field']}", flush=True)
        for t, v in r["by_type"].items():
            print(f"        {t:10s} {v['ok']}/{v['n']} = {v['acc']:.4f}", flush=True)

    flips = []
    for i in range(len(ksum) - 1):
        a1, a2 = ksum[i], ksum[i + 1]
        common = sorted(set(byid[a1]) & set(byid[a2]))
        up = [q for q in common if not byid[a1][q] and byid[a2][q]]
        dn = [q for q in common if byid[a1][q] and not byid[a2][q]]
        flips.append({"k_from": a1, "k_to": a2, "n_common": len(common),
                      "up": len(up), "down": len(dn), "up_ids": up, "down_ids": dn})
        print(f"[decode-sweep] {a1}→{a2}: 共 {len(common)} 条 · 转对 {len(up)} · 转错 {len(dn)}",
              flush=True)

    rc_bad = [k for k, v in rcs.items() if v != 0]
    summary = {"adapter": str(ad), "corpus": a.corpus, "ks": ksum, "plan": splan,
               "rcs": {str(k): v for k, v in rcs.items()}, "per_k": per, "flips": flips,
               "note": "判分由冻结件 scripts/mc4_probe_eval.py 写；本件只重绑 MAX_NEW 并汇总"}
    sp = outdir / f"{a.tag}_summary.json"
    sp.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[decode-sweep] summary -> {sp.relative_to(REPO).as_posix()}", flush=True)
    if rc_bad:
        print(f"[decode-sweep] ⛔ 有 k 的评测 rc≠0：{rc_bad}", flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
