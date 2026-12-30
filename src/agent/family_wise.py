"""跨假设 family-wise 多重检验总闸.

动机 ([[finagent-negative-claim-gate]] 反向 + [[finagent-factor-decision-gap-closure]]):
  factor_backtester 的 PASS 是**逐假设**的(置换 p<0.05 + NW t>=2 + DSR), 从不算「全库总共试了
  多少次」。LLM 研究员化 + param_tuner 反复 propose, 试 N 次总有一个碰运气 p<0.05 —— 这是隐式
  多重检验。本模块把 factor_hypotheses 全库当一个实验注册表, 对「活」结论做跨假设 BH/Bonferroni。

家族定义(三档, 各自回答不同问题):
  档A(主): 按 (factor, direction) 取组内 min p 作代表, 跨 K 个家族跑 BH FDR —— 测了 K 个因子
           有几个是真。组内(同因子换 horizon/param)膨胀已由 DSR trial_count 覆盖, 这里不重复计。
  档B(敏感度): 全局 BH 跨所有带 p 的假设 —— 「整个搜索是一个大家族」的保守下界。
  档C(绝对保守): Bonferroni 0.05/N 参考值。

口径铁律:
  - 只统计「真正掷过置换检验骰子」的假设(metrics 含 p_value_permuted, 即过了 |t|>=1.5 预筛)。
    rejected/schema 非法/作弊拦截的假设不产生 p, 不进家族(注记它们消耗搜索预算但不掷骰)。
  - 组合(composite)假设剔除(组合 p 非独立因子主张)。
  - 置换 p 已固定 seed + N_PERM=1000(见 factor_backtester #217) → 可复现且粒度 0.001;
    p 是条件于 |t|>=1.5 预筛的, BH 在条件 p 上是近似。
  - observe-first: 只产出报告 + flag, 不自动降级 PASS(人审定夺)。

用法:
  python -m src.agent.family_wise            # 打印 + 写 docs/family-wise-multiple-testing.md
  python -m src.agent.family_wise --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys

from src.agent import backtest_overfit as bo

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ALPHA = 0.05
MD_PATH = os.path.join("docs", "family-wise-multiple-testing.md")


def _load_records(db: str = DB) -> list[dict]:
    """读所有带 metrics 的假设, 只保留「有置换 p 值」的单因子假设记录。

    剔除: 组合(factor=='composite')、metrics 非 dict、无 p_value_permuted(没过 |t| 预筛)。
    """
    c = sqlite3.connect(db)
    c.execute("PRAGMA busy_timeout=5000")
    try:
        rows = c.execute(
            "SELECT id,name,factor,direction,horizon_days,status,metrics "
            "FROM factor_hypotheses WHERE metrics IS NOT NULL ORDER BY id").fetchall()
    finally:
        c.close()
    recs = []
    for rid, name, f, d, hd, st, m in rows:
        if f == "composite":
            continue
        try:
            mm = json.loads(m)
        except Exception:
            continue
        if not isinstance(mm, dict):
            continue
        p = mm.get("p_value_permuted")
        if p is None:
            continue
        _vraw = mm.get("verdict")
        vd = _vraw if isinstance(_vraw, dict) else {}   # 裸串形状下没有 dsr/trial_count, 取空
        try:
            pv = float(p)
        except (TypeError, ValueError):
            continue
        recs.append({"id": rid, "name": name, "factor": f, "direction": d,
                     "horizon": hd, "status": st, "p": pv,
                     "verdict": verdict_str(mm), "dsr": vd.get("dsr"),
                     "trial_count": vd.get("trial_count")})
    return recs


def verdict_str(mm) -> str | None:
    """从 metrics dict 里安全取出 verdict 字符串。

    ⚠ 实库存有**两种历史形状**（09-17 实测 17 条: 6 dict / 8 裸串 / 3 None）:
      新: {"verdict": "FAIL", "failed_gates": [...], ...}
      旧: "FAIL"                       ← 裸字符串
    凡 `(mm.get("verdict") or {}).get("verdict")` 的写法在**裸串**上都会抛
    AttributeError: 'str' object has no attribute 'get' —— 这就是 `--report` 崩溃的根因。
    本函数是**唯一**取值入口, 消费方不要再自己 `.get("verdict").get(...)`。
    """
    if not isinstance(mm, dict):
        return None
    v = mm.get("verdict")
    if isinstance(v, dict):
        return v.get("verdict")
    return v if isinstance(v, str) else None


def _count_metrics(db: str = DB) -> int:
    """累计回测条数(含组合/无 p 的, 供上下文口径)。"""
    c = sqlite3.connect(db)
    c.execute("PRAGMA busy_timeout=5000")
    try:
        return int(c.execute(
            "SELECT COUNT(*) FROM factor_hypotheses WHERE metrics IS NOT NULL").fetchone()[0])
    finally:
        c.close()


def adjust(db: str = DB, alpha: float = ALPHA) -> dict:
    """三档 family-wise 校正。返回 dict(见 render)。"""
    recs = _load_records(db)
    n_metrics = _count_metrics(db)
    n_hyp = len(recs)

    fam_map: dict[tuple[str, str], list[dict]] = {}
    for r in recs:
        fam_map.setdefault((r["factor"], r["direction"]), []).append(r)
    fam_keys = sorted(fam_map.keys())
    min_p = [min(r["p"] for r in fam_map[k]) for k in fam_keys]
    fam_bh = bo.bh_adjust(min_p, alpha)
    n_fam = len(fam_keys)
    bonf_fam = alpha / n_fam if n_fam else float("inf")

    all_p = [r["p"] for r in recs]
    hyp_bh = bo.bh_adjust(all_p, alpha)
    bonf_hyp = alpha / n_hyp if n_hyp else float("inf")

    families = []
    for i, k in enumerate(fam_keys):
        rs = fam_map[k]
        best = min(rs, key=lambda r: r["p"])
        families.append({
            "factor": k[0], "direction": k[1], "n_hyp": len(rs), "min_p": min_p[i],
            "n_pass": sum(1 for r in rs if r["verdict"] == "PASS"),
            "best_id": best["id"], "best_name": best["name"],
            "best_verdict": best["verdict"], "best_dsr": best["dsr"],
            "bh_sig": bool(fam_bh[i]), "bonf_sig": min_p[i] <= bonf_fam,
        })

    pass_hyps = []
    for j, r in enumerate(recs):
        if r["verdict"] != "PASS":
            continue
        fam_i = fam_keys.index((r["factor"], r["direction"]))
        fam_sig = bool(fam_bh[fam_i])
        hyp_sig = bool(hyp_bh[j])
        if fam_sig and hyp_sig:
            flag = "稳健(跨因子+全局 BH 均显著)"
        elif fam_sig:
            flag = "家族显著(个体 p 全局 BH 边缘)"
        elif hyp_sig:
            flag = "⚠ 家族不显著(该因子多次试仅本次碰运气)"
        else:
            flag = "⚠ 多重检验假阳性风险(跨因子+全局 BH 均不显著)"
        pass_hyps.append({**r, "fam_bh_sig": fam_sig, "hyp_bh_sig": hyp_sig,
                          "bonf_sig": r["p"] <= bonf_hyp, "flag": flag})
    pass_hyps.sort(key=lambda r: r["p"])

    return {
        "n_metrics": n_metrics, "n_with_p": n_hyp, "n_pass": len(pass_hyps),
        "n_families": n_fam, "expected_fp": round(alpha * n_hyp, 2),
        "bonf_hyp": bonf_hyp, "bonf_fam": bonf_fam,
        "families": sorted(families, key=lambda x: x["min_p"]),
        "pass_hyps": pass_hyps,
    }


def render(d: dict) -> str:
    """markdown 渲染三档总账(不含 H1 标题, 由调用方补)。"""
    L = [f"累计回测 **{d['n_metrics']}** 条, 其中 **{d['n_with_p']}** 条过了 |t|>=1.5 预筛并掷置换骰子"
         f"(产生 p 值), 期望假阳性 ≈ **{d['expected_fp']}** 条。当前 verdict=PASS 的 **{d['n_pass']}** 条, "
         f"分布在 **{d['n_families']}** 个 (因子×方向) 家族。"]
    L.append("")

    if d["n_with_p"] == 0:
        L.append("**暂无带 p 值的假设** —— 回测器尚未对任何已注册假设掷置换骰子(须 test |t|>=1.5 才跑置换)。"
                 "本总账已就位, 待 factor_hypotheses 注册表积累带 p 的假设后自动产出跨因子 BH 判决。")
        L.append("")
        L.append("### 口径与 caveat")
        L.append("- 只统计掷过置换骰子的假设(metrics 含 `p_value_permuted`); rejected/作弊拦截/composite 不进家族。")
        L.append("- **范围边界**: 本总账只覆盖 `factor_hypotheses`(LLM 研究员化注册表)。约束干预侧有独立全局 "
                 "Bonferroni(k=288, 见 `constraint_judge`); 28 因子基础库/param_tuner 的置换 p 尚未入注册表"
                 "(后续 #211 扩展点)。")
        L.append("- **observe-first**: 本总账只 flag, 不自动降级 PASS, 人审定夺。")
        return "\n".join(L)

    if d["families"]:
        L.append("### 档A(主): 跨因子 BH FDR (K = 家族数)")
        L.append("")
        L.append("| 因子 | 方向 | 试过n次 | 代表p(min) | PASS数 | 跨因子BH | Bonf(0.05/K) | 最佳假设 |")
        L.append("|---|---|---|---|---|---|---|---|")
        for f in d["families"]:
            bh = "✅" if f["bh_sig"] else "—"
            bf = "✅" if f["bonf_sig"] else "—"
            L.append(f"| `{f['factor']}` | {f['direction']} | {f['n_hyp']} | {f['min_p']:.4g} "
                     f"| {f['n_pass']} | {bh} | {bf} | [{f['best_id']}] {f['best_name']}"
                     f" ({f['best_verdict']}, DSR={f['best_dsr'] if f['best_dsr'] is not None else '—'}) |")
    else:
        L.append("(暂无带 p 值的假设)")
    L.append("")

    if d["pass_hyps"]:
        L.append("### 当前 PASS 假设的 family-wise 判决")
        L.append("")
        L.append("| id | 名称 | 因子 | 方向 | h | p | DSR | 家族BH | 全局BH | Bonf | 判决flag |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for h in d["pass_hyps"]:
            L.append(f"| {h['id']} | {h['name']} | `{h['factor']}` | {h['direction']} | {h['horizon']} "
                     f"| {h['p']:.4g} | {h['dsr'] if h['dsr'] is not None else '—'} "
                     f"| {'✅' if h['fam_bh_sig'] else '—'} | {'✅' if h['hyp_bh_sig'] else '—'} "
                     f"| {'✅' if h['bonf_sig'] else '—'} | {h['flag']} |")
    L.append("")

    L.append("### 档B(敏感度): 全局 BH (跨所有带 p 的假设)")
    L.append(f"- 把整个搜索当一个大家族, 所有 **{d['n_with_p']}** 条假设的 p 一起做 BH FDR。"
             f"单条 p 需低于对应的 BH 阈值链才算显著。")
    L.append("")
    L.append("### 档C(绝对保守): Bonferroni")
    L.append(f"- 单条 p < **{d['bonf_hyp']:.5g}**(= 0.05/{d['n_with_p']}) 才过绝对保守关; "
             f"家族代表 p < **{d['bonf_fam']:.5g}**(= 0.05/{d['n_families']})。")
    L.append("")
    L.append("### 口径与 caveat")
    L.append("- 只统计掷过置换骰子的假设(metrics 含 `p_value_permuted`); rejected/作弊拦截/composite 不进家族。")
    L.append("- 置换 p 已固定 seed + N_PERM=1000(#217) → 可复现且粒度 0.001; p 仍是条件于 |t|>=1.5 预筛的近似。")
    L.append("- 组内(同因子换 horizon/param)膨胀由 DSR trial_count 覆盖, 本总账只做跨因子校正, 不重复计。")
    L.append("- **范围边界**: 本总账只覆盖 `factor_hypotheses`(LLM 研究员化注册表)。约束干预侧有独立全局 "
             "Bonferroni(k=288, 见 `constraint_judge`); 28 因子基础库/param_tuner 的置换 p 尚未入注册表"
             "(后续 #211 扩展点)。")
    L.append("- **observe-first**: 本总账只 flag, 不自动降级 PASS, 人审定夺。")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="跨假设 family-wise 多重检验总账")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--no-write", action="store_true", help="只打印不写 docs 文件")
    args = ap.parse_args()
    if args.self_test:
        _self_test()
        return
    d = adjust()
    md = "# 全局多重检验总账 (family-wise)\n\n" + render(d)
    print(md)
    if not args.no_write:
        with open(MD_PATH, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"\n已写 {MD_PATH}")


def _self_test() -> None:
    """合成数据自检: 30 家族(3 真信号 + 27 噪声), 跨因子 BH 应只放 3 个真信号。"""
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        c = sqlite3.connect(path)
        c.execute("""CREATE TABLE factor_hypotheses (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, factor TEXT,
            direction TEXT, horizon_days INTEGER, status TEXT DEFAULT 'pending',
            metrics TEXT)""")
        rows = []
        for i in range(3):
            rows.append((f"sig{i}", f"f{i}", "high", 20, json.dumps(
                {"p_value_permuted": 0.001 * (i + 1),
                 "verdict": {"verdict": "PASS", "dsr": 0.99}})))
        for i in range(27):
            rows.append((f"noise{i}", f"n{i}", "high", 20, json.dumps(
                {"p_value_permuted": 0.30 + i * 0.02, "verdict": {"verdict": "FAIL"}})))
        c.executemany(
            "INSERT INTO factor_hypotheses (name,factor,direction,horizon_days,metrics) "
            "VALUES (?,?,?,?,?)", rows)
        c.commit()
        c.close()

        d = adjust(db=path)
        assert d["n_families"] == 30, f"应 30 家族, 得 {d['n_families']}"
        assert d["n_pass"] == 3, f"应 3 PASS, 得 {d['n_pass']}"
        sig = [f for f in d["families"] if f["factor"].startswith("f")]
        noise = [f for f in d["families"] if f["factor"].startswith("n")]
        assert all(f["bh_sig"] for f in sig), "3 真信号应跨因子 BH 显著"
        assert not any(f["bh_sig"] for f in noise), "27 噪声应跨因子 BH 不显著"
        assert all("稳健" in h["flag"] for h in d["pass_hyps"]), \
            f"PASS 假设应标稳健, 得 {[h['flag'] for h in d['pass_hyps']]}"
        print("✅ family_wise 自检过: 30 家族(3 真信号+27 噪声) 跨因子 BH 只放 3 真信号 / 3 PASS 标稳健")
    finally:
        os.remove(path)


if __name__ == "__main__":
    main()
