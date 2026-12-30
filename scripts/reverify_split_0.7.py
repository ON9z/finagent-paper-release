# -*- coding: utf-8 -*-
"""09-16 三段切分(0.7 split)重验: 5 observing + 5 边缘死候选。

背景: 三段切分落地(SPLIT_TUNE 0.6→0.7, test=后 30% 而非 0.6 口径的后 40%)。
factor_registry.DEAD_EVIDENCE 是 0.6 split 口径证伪的, 边缘卡阈值者(backlog 判据)须在
0.7 split 下定向重跑, 看是否「边缘死翻号」。observing 5 因子则看判决是否升降级。

判据(backlog 写死):
  边缘死候选 = |test 超额 per horizon|∈[0,0.5%] OR |test NW-t|∈[1.5,2.5]
  翻号后否决 = 重跑翻号但 PBO>0.8 → 不复活(翻号是噪声概率高), 进人审。

本脚本读 test 段 raw 超额(excess_per_horizon + NW excess_t)对齐 DEAD_EVIDENCE 口径, 同时
读净额/PBO/regime 作翻号否决辅助。断点续跑: 逐条落 scripts/_split07_rerun_results.jsonl。

用法:
  python scripts/reverify_split_0.7.py
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb  # noqa: E402
from src.agent import factor_flip as ff  # noqa: E402
from src.agent.factor_backtester import FactorBacktester  # noqa: E402

H = 20
# (factor, direction, h) — 方向与 reverify_nw_t.DIRECTION 一致
JOBS = [
    # 5 observing(观察层跨截面信号)
    ("dt_inst_net", "high", H),
    ("size", "low", H),
    ("analyst_upside", "high", H),
    ("insider_net", "high", H),
    ("smart_analyst", "high", H),
    # 5 边缘死候选(0.6 口径卡阈值, 0.7 下定向抽查)
    ("pe_ttm", "low", H),
    ("pb", "low", H),
    ("rating_upgrade", "high", H),
    ("debt_to_asset", "low", H),
    ("sector_rel_ret", "high", H),
]

OBSERVING = {"dt_inst_net", "size", "analyst_upside", "insider_net", "smart_analyst"}
# 旧 0.6 口径 test 超额(从 DEAD_EVIDENCE 提取), 用于翻号判定
OLD_EXCESS = {
    "pe_ttm": -0.0034, "pb": -0.0031, "rating_upgrade": -0.0051,
    "debt_to_asset": +0.0010, "sector_rel_ret": -0.0069,
}
PBO_VETO = 0.8

JSONL = "scripts/_split07_rerun_results.jsonl"


def _p(v):
    return "NA" if v is None else f"{float(v) * 100:+.3f}%"


def _f(v, nd=2):
    return "NA" if v is None else round(float(v), nd)


def _flag(row: dict) -> str:
    """A 维度(verdict/符号)标签 + B/C 尾部标记(契约 §5)。

    A 段沿用原判据(OLD_EXCESS 是 0.6 口径, 故这里判的是**跨口径**的「边缘死翻号」,
    名字里的 FLIP 沿用 backlog 既有叫法; 真正的同口径 B/C 见 `ff.flag_suffix`)。
    """
    factor = row["factor"]
    if factor in OBSERVING:
        return f"obs:{row['verdict']}" + ff.flag_suffix(row.get("_bc"))
    old = OLD_EXCESS.get(factor, 0.0)
    new = row["test_excess"] or 0.0
    t = row["test_excess_t"] or 0.0
    pbo = row.get("pbo")
    suffix = ff.flag_suffix(row.get("_bc"))
    if old <= 0 < new and abs(t) >= 2:
        base = "FLIP(死→活)"
        if pbo is not None and pbo > PBO_VETO:
            return f"{base}+PBO否决({pbo})" + suffix
        return base + suffix
    if new > 0 and abs(t) >= 2:
        return f"STILL_ALIVE?t={_f(t)}" + suffix
    return "dead_hold" + suffix


def _caliber_sign_change(factor: str, new_excess):
    """⛔ **口径变化**(非 §0 B 翻转): 旧 0.6 口径 pre-cost 超额 vs 新 0.7 口径 pre-cost 超额。

    契约 §0 铁律一 / §7 三分类: 跨口径(split 0.6→0.7)重测导致值跨阈值 = 口径变化,
    **不是**翻转。故本函数**刻意不叫** `_sign_flip`, 输出字段也刻意不叫 `sign_flip`
    —— 名字一混, 就会出现 §7 警告的「两类翻转混计」。

    局限(保留原注记): 旧 0.6 口径只存 pre-cost 超额, 无 net → 连口径变化也只能在 pre-cost 上判。
    真正的 §2 净超额符号翻转须同口径两测点, 当前**零对象**(见 `_bc_fields`)。
    """
    old = OLD_EXCESS.get(factor)
    if old is None or new_excess is None:
        return None
    so = 1 if old > 0 else (-1 if old < 0 else 0)
    sn = 1 if new_excess > 0 else (-1 if new_excess < 0 else 0)
    return bool(so and sn and so != sn)


def _caliber_key() -> tuple:
    """当前口径签名 —— ★ #107: 改为调 `fb.cost_caliber_signature()`。

    ⚠ 修前此处**又抄了一遍** `reverify_nw_t` 的 6 项(docstring 还写「同构」来保证一致)——
      但「靠人抄得一样」本身就是漂移源(`work-style-flip-same-caliber`)。
      现在两个脚本 + `param_tuner` 三处**共用同一个函数**, 结构上不可能再漂。
    """
    return fb.cost_caliber_signature()


# canonical 字段名 → 行内 `cost_model` 的键(与 reverify_nw_t 同一张表)
_ROW_FIELD_MAP = {
    "BASE_COST_PRE": "pre", "BASE_COST": "post", "STAMP_DUTY_CUTOFF": "cutoff",
    "ILLIQ_COST": "illiq", "COST_CAP": "cap", "ROUNDTRIP_COST": "roundtrip",
    "DEFAULT_NEUTRALIZE": "neutralize",
}


def row_cost_model() -> dict:
    """本脚本落盘用的成本口径块。与 `_caliber_key()` 同源 ⇒ 写读永远对称。"""
    return {_ROW_FIELD_MAP[k]: getattr(fb, k)
            for k in fb.COST_CALIBER_FIELDS if k in _ROW_FIELD_MAP}


def _row_caliber_key(r: dict):
    """行内口径签名。缺任一字段 → None(不可确认同口径) ⇒ 强制重跑。

    #107 扩签名后, 旧行(只有 5 个 cost 字段)如实返回 None —— 这是设计, 不是 bug。
    """
    cm = r.get("cost_model") or {}
    if not cm or "split" not in r:
        return None
    out = []
    for k in fb.COST_CALIBER_FIELDS:
        if k == "SPLIT_TUNE":
            out.append(r.get("split"))
        else:
            out.append(cm.get(_ROW_FIELD_MAP[k]))
    out.append(r.get("dynamic_cost"))
    out.append(r.get("cost_scale"))
    if any(v is None for v in out):
        return None
    return tuple(out)


def _bc_fields(factor: str, te: dict) -> dict:
    """B/C 两维度的 jsonl 字段(契约 §5)。

    - `sign_flip` / `significance_flip` 走 `factor_flip.same_caliber_flip`, **只在同口径**下判定。
      当前每个 (factor, dir, h) 只有单点测量 ⇒ 必返回 `zero_object:no_same_caliber_baseline`
      且两字段为 `None`(**不是 False**) —— 契约 §0「真翻转零对象」的机器可读落地。
    - `gross_net_sign_change` 是**口径变化**(毛额→净额), 字段名与 sign_flip 严格区分(§7)。
    - `caliber_sign_change_precost` 是**口径变化**(0.6 split→0.7 split), 同上。
    """
    bc = ff.same_caliber_flip(
        old_net=None, new_net=te.get("excess_net_per_horizon"),   # 无同口径旧测点
        old_t=None, new_t=te.get("excess_net_t"))
    gnc = ff.gross_net_sign_change(te.get("excess_per_horizon"),
                                   te.get("excess_net_per_horizon"))
    return {
        "sign_flip": bc["sign_flip"],
        "significance_flip": bc["significance_flip"],
        "flip_status": bc["status"],
        "flip_reason": bc["reason"],
        "net_marginal": bc["net_marginal"],
        "t_marginal": bc["t_marginal"],
        "b_review_worthy": bc["b_review_worthy"],
        "c_review_worthy": bc["c_review_worthy"],
        "gross_net_sign_change": gnc["gross_net_sign_change"] if gnc else None,
        "caliber_sign_change_precost": _caliber_sign_change(
            factor, te.get("excess_per_horizon")),
        "_bc": bc,     # 供 _flag 用, 不落 jsonl
    }


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=H)
    df = bt._data()["df"]
    print(f"== 数据载入 {time.time() - t0:.0f}s | {len(df)} 行 "
          f"{df['date'].min()} ~ {df['date'].max()} ==", flush=True)
    print(f"== 切分 SPLIT_TRAIN={fb.SPLIT_TRAIN} SPLIT_TUNE={fb.SPLIT_TUNE} "
          f"(test=后 {1 - fb.SPLIT_TUNE:.0%}) ==", flush=True)

    # ── 续跑集合: **必须**同时满足「非 error」且「口径签名 == 当前」 ──
    # N3(09-19): 原判据只有 `"error" not in r` —— 于是 09-16 落盘的 10 行(无 cost_model/split)
    # 会被当成「已跑完」而**跳过**, 但它们的口径根本无法确认(既不知成本模型版本也不知 split)。
    # 这正是 #366 已在 `reverify_nw_t._row_caliber_key` 修过的坑, 本文件当时漏修。
    # 修法 = 签名缺失 ⇒ `_row_caliber_key` 返回 None ≠ cur ⇒ **不跳过, 强制重跑**(保守方向:
    # 宁可重跑, 不可把不可确认的行混进基线)。
    cur = _caliber_key()
    done = set()
    n_nosig = 0
    n_other_caliber = 0
    if os.path.exists(JSONL):
        for line in open(JSONL, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in r:
                continue
            rk = _row_caliber_key(r)
            if rk is None:
                n_nosig += 1
                continue
            if rk != cur:
                n_other_caliber += 1
                continue
            done.add((r.get("factor"), r.get("direction"), r.get("h")))
    if n_nosig:
        # 响亮告警: 这不是「已跑完」, 是「不可确认口径」——两者对基线的含义完全相反。
        print(f"⚠ {n_nosig} 行**缺口径签名**(无 cost_model/split) → 不视为已跑, 将强制重跑。"
              f" 该部分行**不可跨期比、不可作基线**(见 docs/evidence-20260919-factor-defects.md §N3)",
              flush=True)
    if n_other_caliber:
        print(f"⚠ {n_other_caliber} 行口径 ≠ 当前(旧成本/旧 split) → 不跳过, 将重跑", flush=True)

    todo = [j for j in JOBS if (j[0], j[1], j[2]) not in done]
    print(f"\n== 重跑 {len(todo)}/{len(JOBS)} 条(已跳过 {len(JOBS) - len(todo)} 续跑) ==", flush=True)
    print(f"{'factor':15s} {'dir':4s} {'test超额':>9s} {'NW t':>7s} {'net超额':>9s} "
          f"{'net t':>7s} {'PBO':>5s} {'verdict':>7s} {'regime_worst':>13s}  flag", flush=True)

    with open(JSONL, "a", encoding="utf-8") as jf:
        for factor, direction, h in todo:
            try:
                res = bt.backtest(factor, None, direction=direction, horizon=h)
                te = res.get("test", {}) or {}
                vd = res.get("verdict", {}) or {}
                rs = res.get("regime_stability", {}) or {}
                ov = res.get("overfit", {}) or {}
                row = {
                    "factor": factor, "direction": direction, "h": h,
                    "caliber": "split_0.7",       # 三口径之一, 见 factor-flip-abc-rules.md §6
                    "data_source": "market_data.db",
                    # N3: 口径签名 —— 续跑判据与跨期可比性的前提。旧 10 行缺此块。
                    # #107: 由 `row_cost_model()` 生成(与 `_caliber_key()` 同源, 写读对称)。
                    "cost_model": row_cost_model(),
                    "split": fb.SPLIT_TUNE,
                    "dynamic_cost": True,     # bt.backtest(...) 未传 ⇒ 用 fb 默认(见 reverify_nw_t 同款注释)
                    "cost_scale": 1.0,
                    "test_excess": te.get("excess_per_horizon"),
                    "test_excess_t": te.get("excess_t"),
                    "test_net": te.get("excess_net_per_horizon"),
                    "test_net_t": te.get("excess_net_t"),
                    "verdict": vd.get("verdict"),
                    "failed_gates": vd.get("failed_gates", []),
                    "pbo": ov.get("pbo") if isinstance(ov, dict) else None,
                    "regime_worst": rs.get("worst_verdict"),
                    "regime_warning": vd.get("regime_warning"),
                    "sign_flip": None,
                    "significance_flip": None,    # 由下方 _bc_fields 覆盖
                }
                row.update(_bc_fields(factor, te))
            except Exception as e:  # noqa: BLE001
                row = {"factor": factor, "direction": direction, "h": h,
                       "error": f"{type(e).__name__}: {e}"}
                print(f"{factor:15s} {direction:4s} 异常 {type(e).__name__}: {e}", flush=True)
                jf.write(json.dumps(row, ensure_ascii=False) + "\n")
                jf.flush()
                continue
            # `_bc` 只喂下面的 _flag, 不落 jsonl(以 `_` 前缀的内部键一律剔除, 防 schema 漂移)
            jf.write(json.dumps({k: v for k, v in row.items() if not k.startswith("_")},
                                ensure_ascii=False) + "\n")
            jf.flush()
            print(f"{factor:15s} {direction:4s} {_p(row['test_excess']):>9} "
                  f"{_f(row['test_excess_t']):>7} {_p(row['test_net']):>9} "
                  f"{_f(row['test_net_t']):>7} {_f(row['pbo']):>5} "
                  f"{str(row['verdict']):>7s} {str(row['regime_worst']):>13s}  {_flag(row)}",
                  flush=True)

    print(f"\n== 完成 {len(todo)} 条, 耗时 {time.time() - t0:.0f}s; 结果 {JSONL} ==", flush=True)


if __name__ == "__main__":
    main()
