# -*- coding: utf-8 -*-
"""L4 经验层 — 死亡/复活事件 → 贝叶斯先验 + 生存分析 (P4, record-only)。

把「观察层死区带判死」从「永久黑名单」升级为「会遗忘、可复活的经验先验」:

- 死亡证结构化: 每次 BROKEN 记 (factor, axis, bucket, n_bets, oos_sr, cause, 复活条件)。
- 经验 = 贝叶斯先验(Beta-Binomial + 指数遗忘半衰期), 不是硬闸门:
    P(该桶下 alive) ~ Beta(α, β), 死亡 → β+=w, 复活 → α+=w, w=0.5^(age/half_life)。
    「此因子 2024 危机死过」只下调危机桶的 intervenable 后验, 不永久拉黑; 新证据(复活)可克服。
- 生存分析: Kaplan-Meier 估「判死风险」, 环境桶作分层; Cox/层次贝叶斯后置(需 ≥2 死亡事件, 当前 0)。
- 复活审判: 新样本 + 机制变化 + 预注册 → record_resurrect(人审 approver 落日志)。

铁律: record-only —— 只写 docs/observation-experience.json, 不碰任何执行账本、不 gate 任何东西。

spec: docs/dynamic-constraint-evolution.md §9 (L4 经验层) / §8.5 (分级授权 T0-T4)。
关联: [[finagent-deadzone-live-control]] [[finagent-constraint-judge-p3]] [[finagent-dynamic-constraint-design]]。
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from typing import Any

import numpy as np

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import DB

_EXP_JSON = "docs/observation-experience.json"
ENV_DEADZONE_TABLE = "observation_deadzone_env_state"   # 供 survival_summary 读当前存亡态
CONFIG_PATH = "docs/observation-tracker-config.json"

# 遗忘半衰期: 死亡记忆权重 0.5^(age/half_life)。市场结构会变, 永久黑名单扼杀复活 alpha。
DEFAULT_HALF_LIFE_DAYS = 365
# Beta 先验: α0=β0=1(均匀/中性), 让「无经验」= P(alive)=0.5, 而非 0 或 1。
PRIOR_ALPHA = 1.0
PRIOR_BETA = 1.0


# ── 事件日志(JSON, 幂等追加, record-only) ──────────────────────────────────
def _load() -> list:
    if not os.path.exists(_EXP_JSON):
        return []
    try:
        with open(_EXP_JSON, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _append(events: list) -> None:
    existing = _load()
    # 幂等: 同一 (factor, axis, bucket, event, occurred_at) 不重复写
    seen = {(e.get("factor"), e.get("axis"), e.get("bucket"),
             e.get("event"), e.get("occurred_at")) for e in existing if isinstance(e, dict)}
    for e in events:
        key = (e.get("factor"), e.get("axis"), e.get("bucket"),
               e.get("event"), e.get("occurred_at"))
        if key in seen:
            continue
        existing.append(e)
    with open(_EXP_JSON, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2, default=str)


def record_deaths(deaths: list) -> None:
    """条件化死区 BROKEN → 落结构化死亡证(axis/bucket/复活条件)。record-only。"""
    today = date.today().isoformat()
    events = []
    for d in deaths:
        events.append({
            "factor": d["factor"], "axis": d["axis"], "bucket": d["bucket"],
            "event": "death", "occurred_at": today,
            "n_bets": d.get("n_bets"), "oos_sr": d.get("oos_sr"), "oos_se": d.get("oos_se"),
            "anchor": d.get("anchor"),
            "cause": d.get("cause") or d.get("reason"),
            "resurrect_condition": "连续 min_bets=20 下界CI>floor, 或 机制变化+预注册重验",
            "approver": None,
        })
    if events:
        _append(events)


def record_resurrect(factor: str, axis: str, bucket: str, reason: str,
                     approver: str, occurred_at: str | None = None) -> None:
    """复活审判: 新样本 + 机制变化 + 预注册 → 人审 approver 落复活事件。record-only。"""
    assert approver and approver.strip(), "复活审判须 approver(双人复核之一)"
    _append([{
        "factor": factor, "axis": axis, "bucket": bucket,
        "event": "resurrect", "occurred_at": occurred_at or date.today().isoformat(),
        "n_bets": None, "oos_sr": None, "oos_se": None, "anchor": None,
        "cause": reason, "resurrect_condition": None, "approver": approver,
    }])


# ── 遗忘权重 ────────────────────────────────────────────────────────────────
def forget_weight(days_since: float, half_life_days: float = DEFAULT_HALF_LIFE_DAYS) -> float:
    """指数遗忘: 0.5^(age/half_life)。age<0(未来事件, 防御)钳到 1.0。"""
    if days_since < 0:
        return 1.0
    return float(0.5 ** (days_since / half_life_days))


# ── 经验先验(贝叶斯 Beta + 遗忘) ───────────────────────────────────────────
def experience_prior(factor: str, axis: str, bucket: str, asof: str | None = None,
                     half_life_days: float = DEFAULT_HALF_LIFE_DAYS) -> dict:
    """该 (factor, axis, bucket) 的「alive 后验」—— 经验作为先验, 非黑名单。

    P(alive) ~ Beta(α, β): 死亡事件 → β+=w(下调 intervenable 后验), 复活事件 → α+=w(上调)。
    w = 0.5^(age/half_life) 让旧记忆衰减。strength = α+β-2 = 有效事件数(供人审判断先验可信度)。
    """
    alpha, beta = PRIOR_ALPHA, PRIOR_BETA
    asof_d = date.fromisoformat(asof) if asof else date.today()
    n_deaths = n_res = 0
    eff_w = 0.0
    for e in _load():
        if not (e.get("factor") == factor and e.get("axis") == axis and e.get("bucket") == bucket):
            continue
        try:
            d = date.fromisoformat(e["occurred_at"])
        except (KeyError, ValueError):
            continue
        w = forget_weight((asof_d - d).days, half_life_days)
        eff_w += w
        if e.get("event") == "death":
            beta += w
            n_deaths += 1
        elif e.get("event") == "resurrect":
            alpha += w
            n_res += 1
    p_alive = alpha / (alpha + beta)
    if p_alive < 0.45:
        verdict = "先验下调(该桶 intervenable 后验降低, 非永久拉黑)"
    elif p_alive > 0.55:
        verdict = "先验上调(复活后恢复)"
    else:
        verdict = "中性(无经验或已平衡)"
    return {
        "factor": factor, "axis": axis, "bucket": bucket,
        "p_alive": round(p_alive, 4),
        "alpha": round(alpha, 3), "beta": round(beta, 3),
        "n_deaths": n_deaths, "n_resurrections": n_res,
        "effective_weight": round(eff_w, 3),
        "strength": round(alpha + beta - PRIOR_ALPHA - PRIOR_BETA, 3),
        "half_life_days": half_life_days,
        "verdict": verdict,
    }


# ── 生存分析(Kaplan-Meier, 手写 product-limit) ─────────────────────────────
def _kaplan_meier(times: np.ndarray, event_flags: np.ndarray) -> list:
    """KM 乘积限估计: 返回 [(time, survival)] 降序时间点。纯函数(可合成数据自检)。

    times = 至事件/删失的天数(≥0), event_flags = 1(死亡)/0(删失)。空输入返回 [(0.0, 1.0)]。
    """
    t = np.asarray(times, dtype=float)
    e = np.asarray(event_flags, dtype=float)
    if len(t) == 0:
        return [(0.0, 1.0)]
    order = np.argsort(t)
    t, e = t[order], e[order]
    at_risk = len(t)
    surv = 1.0
    out = [(0.0, 1.0)]
    i = 0
    while i < len(t):
        time_i = t[i]
        # 同时间点的死亡数 + 删失数
        j = i
        n_death = 0
        while j < len(t) and t[j] == time_i:
            if e[j] == 1:
                n_death += 1
            j += 1
        if n_death > 0:
            surv *= (1.0 - n_death / at_risk)
        out.append((float(time_i), float(surv)))
        at_risk -= (j - i)
        i = j
    return out


def survival_summary(factor: str, asof: str | None = None) -> dict:
    """该因子的判死风险: KM 生存曲线 + 每桶粗 hazard。环境桶作分层(Cox 后置)。

    死亡时间 = occurred_at − freeze(因子 OOS 起点代理); 删失 = 非 BROKEN 桶在 asof 的存活时长。
    当前 OOS ~1 月 → 0 死亡事件 → KM 恒 1.0(诚实退化)。Cox/层次贝叶斯需 ≥2 死亡事件, 后置。
    """
    events = [e for e in _load() if e.get("factor") == factor and e.get("event") == "death"]
    asof_d = date.fromisoformat(asof) if asof else date.today()

    freeze = None
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                freeze = json.load(f).get("freeze_signal_date")
        except (json.JSONDecodeError, OSError):
            freeze = None

    def _days_since_freeze(iso: str) -> float:
        d = date.fromisoformat(iso)
        if freeze:
            try:
                return max(0.0, (d - date.fromisoformat(freeze)).days)
            except ValueError:
                pass
        return 0.0

    death_times = [max(_days_since_freeze(e["occurred_at"]), 1.0) for e in events]
    death_flags = [1.0] * len(events)

    # 删失桶: 从条件化死区状态表读「仍存活」的桶(非 BROKEN), 作为 KM 的 censored 观测。
    censored_times: list = []
    n_cells_by_bucket: dict = {}
    n_dead_by_bucket: dict = {}
    try:
        import sqlite3
        c = sqlite3.connect(DB)
        try:
            rows = c.execute(
                f"SELECT axis, bucket, state FROM {ENV_DEADZONE_TABLE} WHERE factor=?",
                (factor,)).fetchall()
            for axis, bucket, state in rows:
                key = f"{axis}|{bucket}"
                n_cells_by_bucket[key] = n_cells_by_bucket.get(key, 0) + 1
                if state == "BROKEN":
                    n_dead_by_bucket[key] = n_dead_by_bucket.get(key, 0) + 1
                else:
                    censored_times.append(max(_days_since_freeze(asof_d.isoformat()), 1.0))
        finally:
            c.close()
    except Exception:
        censored_times = []

    km = _kaplan_meier(np.array(death_times + censored_times, dtype=float),
                       np.array(death_flags + [0.0] * len(censored_times), dtype=float))
    final_surv = km[-1][1] if km else 1.0

    # 每桶粗 hazard = 死亡桶数 / 桶总数(粗计数, 非 Cox 风险比)
    hazard = {
        key: {"n_cells": n_cells_by_bucket[key],
              "n_dead": n_dead_by_bucket.get(key, 0),
              "crude_death_rate": round(n_dead_by_bucket.get(key, 0) / n_cells_by_bucket[key], 4)}
        for key in n_cells_by_bucket
    }

    n_deaths = len(events)
    note = (f"无死亡事件 → 生存分析退化(判死风险=0), Cox/层次贝叶斯需 ≥2 死亡事件"
            if n_deaths == 0 else
            f"{n_deaths} 死亡事件, KM 终值存活率={final_surv:.3f}")
    return {"factor": factor, "n_deaths": n_deaths, "km_survival_final": round(final_surv, 4),
            "km_curve": km, "hazard_by_bucket": hazard, "note": note}


# ── 渲染 / CLI ──────────────────────────────────────────────────────────────
def render_prior(p: dict) -> str:
    return (f"{p['factor']} [{p['axis']}|{p['bucket']}]  "
            f"P(alive)={p['p_alive']}  α={p['alpha']} β={p['beta']}  "
            f"死亡{p['n_deaths']}/复活{p['n_resurrections']}  有效事件={p['strength']}  "
            f"→ {p['verdict']}")


def render(res: dict) -> str:
    if "km_survival_final" in res:
        s = res
        lines = [f"生存分析: {s['factor']} 死亡事件={s['n_deaths']}  KM终值存活率={s['km_survival_final']}"]
        for key, h in sorted(s["hazard_by_bucket"].items()):
            lines.append(f"  {key:<24} cells={h['n_cells']} dead={h['n_dead']} "
                         f"粗死亡率={h['crude_death_rate']}")
        lines.append(f"  {s['note']}")
        return "\n".join(lines)
    return render_prior(res)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        _self_test()
    elif cmd == "prior":
        # python -m src.agent.constraint_experience prior <factor> <axis> <bucket> [asof]
        f, a, b = sys.argv[2], sys.argv[3], sys.argv[4]
        asof = sys.argv[5] if len(sys.argv) > 5 else None
        print(render(experience_prior(f, a, b, asof=asof)), flush=True)
    elif cmd == "survival":
        f = sys.argv[2]
        print(render(survival_summary(f)), flush=True)
    elif cmd == "resurrect":
        # python -m src.agent.constraint_experience resurrect <factor> <axis> <bucket> <approver> <reason>
        f, a, b, approver = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
        reason = sys.argv[6] if len(sys.argv) > 6 else "机制变化+预注册重验"
        record_resurrect(f, a, b, reason, approver)
        print(f"已落复活事件: {f} [{a}|{b}] approver={approver}", flush=True)
    else:
        print("unknown cmd: selftest|prior|survival|resurrect", flush=True)


# ── 自检 ────────────────────────────────────────────────────────────────────
def _self_test() -> None:
    import tempfile
    global _EXP_JSON
    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    _EXP_JSON = tmp  # 切临时日志, 不污染真实 docs/observation-experience.json

    # ① 中性: 无事件 → P(alive)=0.5
    p = experience_prior("F", "trend", "bull", asof="2026-09-11")
    assert abs(p["p_alive"] - 0.5) < 1e-6, f"① 无事件应 0.5, 得 {p['p_alive']}"

    # ② 一次死亡 → P(alive) 下调(<0.5), 非 0(非永久黑名单)
    _append([{"factor": "F", "axis": "trend", "bucket": "bull", "event": "death",
              "occurred_at": "2026-09-10"}])
    p = experience_prior("F", "trend", "bull", asof="2026-09-11")
    assert 0 < p["p_alive"] < 0.5, f"② 死亡后应 0<P<0.5, 得 {p['p_alive']}"

    # ③ 复活 → 恢复回 ≈0.5(新证据可克服先验; 死亡1天遗忘权重 0.9981≈1 故残留 <0.01)
    _append([{"factor": "F", "axis": "trend", "bucket": "bull", "event": "resurrect",
              "occurred_at": "2026-09-11"}])
    p = experience_prior("F", "trend", "bull", asof="2026-09-11")
    assert abs(p["p_alive"] - 0.5) < 0.01, f"③ 死亡+复活应回 ≈0.5, 得 {p['p_alive']}"

    # ④ 遗忘半衰期: 很久以前的死亡权重≈0 → P(alive) 趋近中性(另一桶, 无近期事件)
    _append([{"factor": "G", "axis": "drawdown", "bucket": "危机",
              "event": "death", "occurred_at": "2010-01-01"}])
    p = experience_prior("G", "drawdown", "危机", asof="2026-09-11")
    assert p["p_alive"] > 0.45, f"④ 远古死亡应被遗忘趋近中性, 得 {p['p_alive']}"

    # ⑤ KM: 合成数据 → 单调不增、起点 1.0、终值 = product-limit 手算
    times = np.array([2.0, 2.0, 3.0, 5.0, 5.0], dtype=float)
    flags = np.array([1.0, 1.0, 0.0, 1.0, 1.0], dtype=float)
    km = _kaplan_meier(times, flags)
    survs = [s for _, s in km]
    assert all(survs[i] >= survs[i + 1] - 1e-12 for i in range(len(survs) - 1)), "⑤ KM 应单调不增"
    assert abs(survs[0] - 1.0) < 1e-12, "⑤ KM 起点应 1.0"
    # t=2: 2死亡/5风险 → 0.6; t=3 删失无死亡; t=5: 2死亡/2风险 → 0.6*(1-1)=0
    assert abs(survs[1] - 0.6) < 1e-9 and abs(survs[-1]) < 1e-12, \
        f"⑤ KM 手算不符: {km}"

    # ⑥ 幂等: 同 (factor,axis,bucket,event,date) 重复 _append 不重复
    before = len(_load())
    _append([{"factor": "F", "axis": "trend", "bucket": "bull", "event": "death",
              "occurred_at": "2026-09-10"}])
    after = len(_load())
    assert after == before, f"⑥ 幂等失败: {before} → {after}"

    os.remove(tmp)
    print("✅ constraint_experience 自检 6 项全过(中性先验/死亡下调/复活恢复/遗忘/")
    print("   KM 单调+手算/事件幂等)")
    print("   经验=贝叶斯先验(非黑名单): 死亡→β+=w 下调, 复活→α+=w 恢复, w=0.5^(age/365)")


if __name__ == "__main__":
    main()
