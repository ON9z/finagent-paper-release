# -*- coding: utf-8 -*-
"""S14 · 「同语料 · 只差 seed」臂对普查（纯只读；零 GPU / 零 API / 零写库）

team-lead 的需求逐字（teammate-message，2026-11-02 §五）：
  「(i) 把仓里**所有**「同语料、只差 seed」的臂对**列出来**（**候选集，逐条列 id 与 σ 估计，
    ⛔ 不要只给计数**）——v3 的四 seed、v6 的 r1/r2/n3、v5 的 n2/n3 都在嫌疑名单里；
   (ii) 若它们**异质**（很可能）⇒ ⭐ **那么「单一 σ 后验」这个模型本身就错了**，
    答案是**加 seed 复本（买 df）**，不是加温度点（买 leg）。」
  「这一条 ⛔ 不是让你现在跑新训练 —— 只要求先用已有产出的臂做这个普查。」

本脚本只做普查，⛔ 不估计任何新量、⛔ 不下载状、⛔ 不动任何臂目录。

返回码：
   0  = 普查完成，所有控制到位
  20  = 量具失效（join 控制没走到位）⇒ 下面的分组**不得**当作结论
  30  = 扫描面为空（⛔ 「没扫到」≠「不存在」—— 空结果必须显式报错而不是报 0）
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import pathlib
import sys
import time
from fractions import Fraction

import numpy as np

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
ROOTS = [REPO / "logs/tmp/_mc4", pathlib.Path(r"<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101")]

rc_tool = 0
notes: list[str] = []


def head(t: str) -> None:
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


def check(name: str, ok: bool, got, want: str) -> bool:
    print(f"  {'✓' if ok else '⛔'} {name:<56} 期望 {want:<24} 复算 {got}")
    if not ok:
        global rc_tool
        rc_tool = 20
        notes.append(name)
    return ok


def real(p: pathlib.Path) -> pathlib.Path:
    try:
        return pathlib.Path(p).resolve()
    except OSError:
        return pathlib.Path(p)


def main() -> int:
    t0 = time.time()
    head("§0  扫描面（⛔ 先列名字，再 grep —— 空结果不许读成「不存在」）")
    # ⚠ 参数 F 要 scipy ⇒ 只有 3.11.9 有；用 3.14 跑会静默跳过那一行（⛔ 那会被读成「没有参数版」）
    print(f"  解释器 {sys.version.split()[0]} · {sys.executable}")
    for r in ROOTS:
        print(f"  根 {r.as_posix():50s} 存在={r.exists()}")
    st_paths, ev_paths = [], []
    for r in ROOTS:
        if not r.exists():
            continue
        st_paths += sorted(r.glob("arms_*/s*/_ckpt/STATE.json"))
        st_paths += sorted(r.glob("_arms_7b/s*/_ckpt/STATE.json"))
        ev_paths += sorted(r.glob("evals_*/*.json"))
    # 去重：D 盘归档与仓内软链可能指向同一份 ⇒ 按 resolve() 后的真实路径去重
    def dedupe(ps):
        seen, out = {}, []
        for p in ps:
            k = real(p)
            if k in seen:
                continue
            seen[k] = p
            out.append(p)
        return out
    st_paths, ev_paths = dedupe(st_paths), dedupe(ev_paths)
    print(f"  STATE.json 去重后 {len(st_paths)} 份 · eval json 去重后 {len(ev_paths)} 份")
    if not st_paths or not ev_paths:
        print("  ⛔ 扫描面为空 ⇒ ⛔ 不许把 0 写成「没有这类臂」")
        print(f"RESULT: EMPTY-SCAN  rc=30   耗时 {time.time()-t0:.1f} s")
        return 30

    # ---------------------------------------------------------------- §1 腿表
    head("§1  腿表（seed / 语料 sha / n_train / 配置指纹，全部从它自己的 STATE.json 读）")
    ARMS = {}
    for p in st_paths:
        d = json.loads(p.read_text(encoding="utf-8"))
        key = d.get("key") or {}
        cfg = {q: v for q, v in (key.get("config") or {}).items() if q != "seed"}
        adapter = real(p.parent.parent)
        sha = (key.get("corpus_sha256") or {}).get("tasks.jsonl", "")
        cfgh = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:8]
        ARMS[str(adapter)] = {
            "adapter": adapter,
            "dir": p.parent.parent.name,
            "seed": key.get("seed"),
            "sha": sha,
            "n_train": key.get("n_train"),
            "steps": key.get("total_opt_steps"),
            "cfgh": cfgh,
            "cfg_seed": (key.get("config") or {}).get("seed"),
        }
    for a in sorted(ARMS.values(), key=lambda x: (x["sha"], x["seed"], x["dir"])):
        print(f"  {a['dir']:26s} seed={a['seed']} 语料={a['sha'][:12]} n_train={a['n_train']:<5} "
              f"steps={a['steps']:<4} cfg={a['cfgh']}")
    # 自洽：config 里的 seed 与本条 key.seed 必须一致（⛔ 否则我拿错了字段）
    bad_seed = [a["dir"] for a in ARMS.values() if a["cfg_seed"] is not None and a["cfg_seed"] != a["seed"]]
    check("每条腿 config.seed == key.seed", not bad_seed, bad_seed or "全部一致", "全部一致")

    # ---------------------------------------------------------------- §2 评测件 join
    head("§2  评测件 join（用 json 自己的 `adapter` 字段，⛔ 不用文件名猜）")
    # ⚠ 准入规则（⛔ 不是「看着像就丢」）：只有名字符合落地评测链的规范命名 `<seed>_tc1095…`
    #   才算「同一条腿在 1095 面上的 greedy 读数」。别的实验族（如 evals_s3_20261102 的
    #   温度剂量臂）用的是**同一个 adapter** 但**不同解码/剂量**，逐题读数不同 ——
    #   ⛔ 若按 adapter 硬 join，会把剂量臂当成同一条腿（本脚本第一版就是这么错的，见控制A）。
    ADMIT = __import__("re").compile(r"^s\d{8}_tc1095")
    EV, excluded = [], []
    for p in ev_paths:
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("corpus_n") != 1095:
            continue
        det = d.get("detailed") or {}
        if not det:
            continue
        if not ADMIT.match(p.stem):
            excluded.append((p, d))
            continue
        a0 = list(det)[0]
        rows = det[a0]
        ok = sum(1 for r in rows if r.get("ok"))
        EV.append({
            "path": p,
            "adapter": real(pathlib.Path(str(d.get("adapter", "")))),
            "n": len(rows),
            "ok": ok,
            "acc": 100.0 * ok / len(rows),
            "ids": frozenset(r["id"] for r in rows),
            "finished": d.get("finished_at"),
        })
    print(f"  准入规则：文件名匹配 `^s\\d{{8}}_tc1095` ⇒ 准入 {len(EV)} 份，排除 {len(excluded)} 份")
    for p, d in excluded:
        sib = (p.parent / "_controls.json")
        ev_txt = ""
        if sib.exists():
            cc = json.loads(sib.read_text(encoding="utf-8"))
            ev_txt = f" · 同目录 _controls.json 记 temps={cc.get('temps')}（剂量实验自己的记录）"
        print(f"    ⛔ 排除 {p.name}（adapter 相同但不同解码/剂量）{ev_txt}")
    ev_by_adapter = {}
    for e in EV:
        ev_by_adapter.setdefault(str(e["adapter"]), []).append(e)
    joined = [a for a in ARMS if a in ev_by_adapter]
    # ⭐ 把 acc **挂到腿上**（⛔ 不在 §4 再按位置去取）—— 位置取值正是本脚本第一版的错源
    for k in joined:
        ARMS[k]["acc"] = ev_by_adapter[k][0]["acc"]
    print(f"  1095 面评测件 {len(EV)} 份 · 腿 {len(ARMS)} 条 · 成功 join 上评测的 {len(joined)} 条")
    for e in sorted(EV, key=lambda x: str(x["adapter"])):
        print(f"  {e['path'].name[:64]:66s} acc={e['acc']:7.3f}% ({e['ok']}/{e['n']}) "
              f"finished={e['finished']}")
    # 控制 A：同一个 adapter 被多个评测件评过 ⇒ 逐题必须完全相同（不同 ⇒ 我 join 错了或件被换过）
    dup_bad = []
    for k, es in ev_by_adapter.items():
        if len(es) > 1:
            same = all(x["ids"] == es[0]["ids"] and x["ok"] == es[0]["ok"] for x in es)
            print(f"  [控制A] 同一 adapter 被 {len(es)} 份评测件评过 ⇒ 逐题一致={same}")
            if not same:
                dup_bad.append(k)
    check("同 adapter 的多份评测件逐题一致", not dup_bad, dup_bad or "无冲突", "无冲突")
    # 控制 B：join 上的腿，其评测件 id 集必须都等于同一套 1095
    id_sets = {frozenset(e["ids"]) for e in EV}
    check("所有评测件的题号集相同", len(id_sets) == 1, f"{len(id_sets)} 种", "1 种")

    # ---------------------------------------------------------------- §3 同语料组
    head("§3  同语料·只差 seed 的组（分组键 = 语料 sha + n_train + 配置指纹；⛔ 不含 seed）")
    groups: dict[tuple, list] = {}
    for k in joined:
        a = ARMS[k]
        groups.setdefault((a["sha"], a["n_train"], a["cfgh"]), []).append(a)
    multi = {g: v for g, v in groups.items() if len({a["seed"] for a in v}) >= 2}
    print(f"  分组总数 {len(groups)}；其中组内 ≥2 个不同 seed 的 {len(multi)} 组")
    # ⚠ 透明性：join 不上的腿 与 只有 1 个 seed 的组 —— ⛔ 不许静默丢（丢掉的会被读成「不存在」）
    for k in ARMS:
        if k not in ev_by_adapter:
            a = ARMS[k]
            print(f"  ⚠ 未 join 上 1095 评测：{a['dir']} · 语料={a['sha'][:12]} · seed={a['seed']} "
                  f"· n_train={a['n_train']}")
    for g, arms in sorted(groups.items()):
        if len({a["seed"] for a in arms}) >= 2:
            continue
        print(f"  ⚠ 单 seed 组（⛔ 给不出 σ）：语料={g[0][:12]} · n_train={g[1]} · "
              f"{len(arms)} 条腿 · seeds={sorted({a['seed'] for a in arms})} "
              f"⇒ {[a['dir'] for a in arms]}")
    if not multi:
        print("  ⚠ 没有任何一组同语料异 seed ⇒ 本条普查给不出 σ ⇒ ⛔ 不许把它写成「σ=0」")
    candidates = []
    for g, arms in sorted(multi.items(), key=lambda kv: -len(kv[1])):
        arms = sorted(arms, key=lambda a: (a["seed"], a["dir"]))
        print()
        print(f"  ── 组：语料 {g[0][:12]} · n_train={g[1]} · cfg={g[2]} · {len(arms)} 条腿")
        for a in arms:
            e = ev_by_adapter[str(a["adapter"])][0]
            print(f"       {a['dir']:26s} seed={a['seed']}  acc={e['acc']:7.3f}%  ({e['ok']}/1095)")
        for x, y in itertools.combinations(arms, 2):
            ex, ey = ev_by_adapter[str(x["adapter"])][0], ev_by_adapter[str(y["adapter"])][0]
            d = ey["acc"] - ex["acc"]
            same_seed = x["seed"] == y["seed"]
            sigma_pair = abs(d) / math.sqrt(2)
            tag = "同 seed 复本（⛔ 不是 seed 效应）" if same_seed else "异 seed"
            print(f"       {x['dir'][:22]:24s} vs {y['dir'][:22]:24s}  Δ={d:+7.3f} pt  "
                  f"|Δ|/√2={sigma_pair:6.3f} pt  {tag}")
            candidates.append({
                "group": g, "a": x["dir"], "b": y["dir"], "seed_a": x["seed"], "seed_b": y["seed"],
                "same_seed": same_seed, "delta": d, "sigma_pair": sigma_pair,
                "acc_a": ex["acc"], "acc_b": ey["acc"],
            })

    # ---------------------------------------------------------------- §4 异质性
    head("§4  异质性：每组的块间 sd，与「单一 σ」假设的张力")
    se_rows = [c for c in candidates if not c["same_seed"]]
    per_group = {}
    for g, arms in multi.items():
        # ⛔ 取值必须与排序**同一个循环**：第一版先按 arms 原序取 accs、再 zip 排序后的 arms
        #   ⇒ 数值与腿错位，去重时把 91.233 那条当成了重复的 92.146（v6 组 sd 1.529 而真值 1.850）。
        #   实测抓法：拿 3 个 acc 手算 stdev 对不上打印值。
        seen, uniq = set(), []
        for a in sorted(arms, key=lambda a: (a["seed"], a["dir"])):
            if a["seed"] in seen:
                continue
            seen.add(a["seed"])
            uniq.append(a["acc"])
        if len(uniq) < 2:
            continue
        arr = np.array(uniq, dtype=float)
        sd = float(arr.std(ddof=1))
        per_group[g] = {"sd_block": sd, "df": len(arr) - 1, "n_seed": len(arr),
                        "accs": uniq, "sigma_single_arm": sd / math.sqrt(2)}
        print(f"  组 {g[0][:12]}：{len(uniq)} 个 seed · acc={['%.2f' % v for v in uniq]} · "
              f"块间 sd={sd:.3f} pt（df={len(arr)-1}）⇒ 单臂 σ 估计={sd/math.sqrt(2):.3f} pt")
        # 控制C：块间 sd 走**另一条通路**复算（恒等式 Σ_{i<j}(xi−xj)² = n·Σ(xi−x̄)²）
        #   ⇒ 若取值与腿错位，两条通路会给出不同的 sd（本脚本第一版正是这样错的：1.529 vs 1.850）
        pd = [abs(x - y) for x, y in itertools.combinations(uniq, 2)]
        sd_alt = math.sqrt(sum(d * d for d in pd) / (len(uniq) * (len(uniq) - 1)))
        check(f"块间 sd 两条通路一致（语料 {g[0][:8]}）", abs(sd - sd_alt) <= 1e-9,
              f"{sd:.6f} vs {sd_alt:.6f}", "相等")
        # 控制D：同一个 seed 的多条腿必须给出同一个 acc（⛔ 不同 ⇒ adapter 撞了或件被换过）
        per_seed = {}
        for a in arms:
            per_seed.setdefault(a["seed"], set()).add(round(a["acc"], 6))
        clash = {s: v for s, v in per_seed.items() if len(v) > 1}
        check(f"同 seed 复本读数一致（语料 {g[0][:8]}）", not clash, clash or "全部一致", "全部一致")
    keys = list(per_group)
    if len(keys) >= 2:
        (g1, g2) = keys[0], keys[1]
        s1, s2 = per_group[g1]["sd_block"], per_group[g2]["sd_block"]
        r = (max(s1, s2) / min(s1, s2)) ** 2
        print(f"\n  最大两组块间 sd：{s1:.3f} vs {s2:.3f} pt ⇒ 方差比 F = {r:.1f}")
        # 精确置换：把两组的 acc 混在一起，枚举全部 C(n,k) 种「哪 k 个归第一组」
        def f_stat(values, idx):
            """把 values 按 idx 分两组，返回双侧方差比 max(F, 1/F)。"""
            A_ = [values[i] for i in idx]
            B_ = [values[i] for i in range(len(values)) if i not in idx]
            if len(A_) < 2 or len(B_) < 2:
                return math.inf
            va, vb = float(np.var(A_, ddof=1)), float(np.var(B_, ddof=1))
            if va <= 0 or vb <= 0:
                return math.inf
            return max(va / vb, vb / va)

        def perm_p_stat(values, idx_obs):
            """枚举全部 C(n, n1) 种分组，返回 (p, 地板, 观测统计量)。"""
            obs = f_stat(values, idx_obs)
            stats = [f_stat(values, idx) for idx in itertools.combinations(range(len(values)),
                                                                           len(idx_obs))]
            hits_ = sum(1 for s_ in stats if s_ >= obs - 1e-12)
            # 统计量是 max(F,1/F) ⇒ 每个分组与它的补集给出同一个值 ⇒ 可达的最小 p = 2/格数
            return Fraction(hits_, len(stats)), Fraction(2, len(stats)), obs

        pool = list(per_group[g1]["accs"]) + list(per_group[g2]["accs"])
        n1 = len(per_group[g1]["accs"])
        idx_obs = tuple(range(n1))          # 观测分组 = 前 n1 个就是第一组
        p_perm, p_floor, obs_stat = perm_p_stat(pool, idx_obs)
        tot = math.comb(len(pool), n1)
        print(f"  [精确置换·块间方差比] 观测 F={obs_stat:.1f}；{tot} 种分组中 ≥ 它的 "
              f"{p_perm * tot} 种 ⇒ p = {p_perm} = {float(p_perm):.4f}   "
              f"（该检验的 p 地板 = 2/{tot} = {float(p_floor):.4f}）")
        print(f"  ⚠ 3+3 的置换检验**结构上够不到 0.05**（p 地板 {float(p_floor):.3f}，"
              f"与 M.1 那条 2/2^k 同族）⇒ 「异质」与「同质」在这个样本上都**判不了**，"
              f"⛔ 不许二选一写成结论，⛔ 也不许把 p>{0.05} 读成「同质」。")
        # 参数 F（⛔ 正态假设）：与上面的置换版口径不同，两个都报
        try:
            from scipy.stats import f as fdist
            pF = float(fdist.sf(r, per_group[g1]["df"], per_group[g2]["df"]))
            print(f"  [参数 F·df={per_group[g1]['df']},{per_group[g2]['df']}] F={r:.1f} ⇒ p={pF:.4f}"
                  f"   （⚠ 依赖正态；与上面的置换版是两个口径，⛔ 别混引）")
        except Exception as e:  # pragma: no cover
            print(f"  [参数 F] 跳过：{e}")
        # ⚠ 控制必须按【这个检验自己的判据】做：拒绝域是 p ≤ 它自己的地板（2/20 = 0.10），
        #   ⛔ 不是参数 F 的 19.0 分位 —— 我第一版用 19.0 当阈值，量的是另一个检验的尺寸。
        #   双向：H0 下报警率必须 ≈ 地板（不是 0、也不是 1）；H1 下必须明显高于地板。
        rng = np.random.default_rng(20261102)
        R = 2000
        lvl = float(p_floor)

        def rate_null(scales):
            hit = 0
            for _ in range(R):
                vals = [float(x) for x in rng.normal(0, scales[0], 3)] + \
                       [float(x) for x in rng.normal(0, scales[1], 3)]
                p_, _, _ = perm_p_stat(vals, (0, 1, 2))
                if float(p_) <= lvl + 1e-12:
                    hit += 1
            return hit / R

        hom = rate_null((1.0, 1.0))
        het3 = rate_null((1.0, 3.0))       # 敏感度（观测到的 27 倍方差比那一档的弱版本）
        het10 = rate_null((1.0, 10.0))     # 已知坏样本（100× 方差比）
        print(f"  [控制A·同质 H0] 3+3 同分布 ⇒ 报警率 = {hom:.4f}（该检验可达到的水平 = {lvl:.3f}）")
        print(f"  [控制A·敏感度] 3+3 尺度 1× vs 3× ⇒ 报警率 = {het3:.4f}")
        print(f"  [控制A·已知坏] 3+3 尺度 1× vs 10×（方差比 100×）⇒ 报警率 = {het10:.4f}")
        print(f"    ⚠ 即使在 100× 方差比下，3+3 的置换检验也只有 {het10:.2f} 的检出率 —— "
              f"⭐ **这不是检验坏了，是 20 种分组里只有 2 种算「最极端」**（p 地板 0.10）。")
        check("3+3 同质控制不是恒红（H0 报警率 ≈ 地板）", 0.4 * lvl <= hom <= 1.6 * lvl,
              f"{hom:.4f}", f"[{0.4*lvl:.3f}, {1.6*lvl:.3f}]")

        # 控制B：同样一台机器，换到 n=12+12（随机置换 MC），已知坏样本必须几乎必红
        #   ⇒ 证明「3+3 判不了」是样本量的事实，⛔ 不是我的统计量写错了
        def rate_null_mc(n1n2, scales, R2=1500, B=400):
            hit = 0
            for _ in range(R2):
                v = ([float(x) for x in rng.normal(0, scales[0], n1n2)]
                     + [float(x) for x in rng.normal(0, scales[1], n1n2)])
                obs_ = f_stat(v, tuple(range(n1n2)))
                ge = 0
                for _b in range(B):
                    perm = list(rng.permutation(len(v)))
                    if f_stat(v, tuple(perm[:n1n2])) >= obs_ - 1e-12:
                        ge += 1
                if (ge + 1) / (B + 1) <= 0.05:
                    hit += 1
            return hit / R2

        hom12 = rate_null_mc(12, (1.0, 1.0))
        het12 = rate_null_mc(12, (1.0, 10.0))
        print(f"  [控制B·n=12+12] H0 报警率 = {hom12:.4f}（名义 0.05）· 已知坏 10× ⇒ {het12:.4f}")
        check("控制B：12+12 上已知坏样本几乎必红", het12 >= 0.90, f"{het12:.4f}", "≥0.90")
        check("控制B：12+12 上 H0 不恒红", hom12 <= 0.10, f"{hom12:.4f}", "≤0.10")

    # ---------------------------------------------------------------- §5 结论
    head("§5  结论（由上面的数算出来；⛔ 本脚本不选设计）")
    print(f"  候选集条数：同语料异 seed 对 {len(se_rows)} 条（逐条在上面列过，⛔ 这里只是计数）")
    if rc_tool != 0:
        print()
        print("  ⛔ 量具失效：下面的推断不得使用。")
        for n in notes:
            print(f"      - 未到位：{n}")
        print(f"RESULT: INSTRUMENT-INVALID  rc=20   耗时 {time.time()-t0:.1f} s")
        return 20
    print(f"RESULT: CENSUS-OK  候选对={len(se_rows)}  组={len(multi)}  rc=0   耗时 {time.time()-t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
