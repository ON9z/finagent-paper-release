"""09-07 NW t + regime 不变性重跑: 28 因子旧判决(裸 t) vs 新判决(Newey-West t)。

动机: _summ 原用裸 t 判显著, 但逐日超额序列有重叠窗口自相关(h=5/10/20 实测裸 t 夸大
2.0x/2.5x/3.9x, 见 [[finagent-regime-dependence-verdict]])。factor_backtester 已把
excess_t/excess_net_t 换成 NW t(保留 excess_t_naive/excess_net_t_naive 透明对照),
并新增 regime_stability + regime_warning(软告警, 不进闸门)。

本脚本重跑全部 28 因子, 逐个打印 net naive t → net NW t, 标出「旧 PASS→新 FAIL 翻号」的
因子, 附 regime 不变性判决(MA200牛熊/逐年 双轨)。

断点续跑 + 逐条落盘: 每完成一条立即追加到 scripts/_nw_t_rerun_results.jsonl; 重启时读
jsonl 跳过已完成 (factor,direction,h), 被杀(笔记本睡眠)不丢进度。

用法:
  python scripts/reverify_nw_t.py                    # 全量(5 observing + 28 dead 各 h=5/10/20 = 99 条)
  python scripts/reverify_nw_t.py --only live        # 只跑 5 个 observing 因子 h=5/10/20(15 条, 快)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_backtester as fb
from src.agent import factor_flip as ff
from src.agent import factor_library as fl

# 各因子「做多方向」— 单一事实源 factor_library.FACTOR_DIRECTION(fl.factor_direction)。
# 原 DIRECTION dict(09-07)是 FACTOR_DIRECTION 的过期副本, 缺 5 因子(sector_ret/sector_rel_ret/
# block_premium/block_inst_net/holder_change); #366 改用 fl.factor_direction() 消除过期副本。

# 观察层 5 因子(单一事实源 factor_registry.seed 的 observing; 原 LIVE=3 是 09-07 过期快照,
# 缺 insider_net/smart_analyst)。#366 改为 5, 让 5 observing 都跑 h=5/10/20 三档。
LIVE = ["size", "analyst_upside", "dt_inst_net", "insider_net", "smart_analyst"]
H_STRESS = 20  # 全因子压力测试持有期(自相关最强, 裸 t 夸大 ~4x)

JSONL = "scripts/_nw_t_rerun_results.jsonl"

# ★ #107: 本脚本调 `bt.backtest(...)` **不传** dynamic_cost/cost_scale ⇒ 用 fb 的默认值。
#   把「实际生效的值」显式写成常量并落进行里, 否则签名尾巴(client 端)与行(数据端)对不上。
#   ⚠ 将来真要跑成本敏感性(#260), 必须**同时**改这里和 `bt.backtest(...)` 的调用,
#     否则行里记的是默认值、实际跑的是敏感值 = 又一处写读不对称。
_DYN_COST = True
_COST_SCALE = 1.0


def _f(v, nd=3):
    return "NA" if v is None else round(float(v), nd)


def one(bt, factor, direction, h):
    res = bt.backtest(factor, None, direction=direction, horizon=h)
    te = res.get("test", {}) or {}
    vd = res.get("verdict", {}) or {}
    rs = res.get("regime_stability", {}) or {}
    net = te.get("excess_net_per_horizon")
    t_nw = te.get("excess_net_t")
    t_naive = te.get("excess_net_t_naive")
    # ⚠ 本行的 `flip` 是**方法变化**(naive t→NW t), 不是 §0-§4 的 A/B/C 口径翻转。
    #   §7 写死「两类翻转不混计」, 故同时落 `flip_class` 语义标记, 让下游**无法**误读。
    mtf = ff.method_t_flip(t_naive, t_nw, net)
    # 真 §0 B/C: 同口径两测点。本脚本只有单点测量 ⇒ 零对象(不是「测了没翻」)。
    bc = ff.same_caliber_flip(old_net=None, new_net=net, old_t=None, new_t=t_nw)
    return {
        "factor": factor, "direction": direction, "h": h,
        "caliber": "nw_t",                        # 三口径之一(NW-t), 见 factor-flip-abc-rules.md §6
        "data_source": "market_data.db",
        # ★ #107: 口径块由 `row_cost_model()` 生成 —— 与 `_caliber_key()` 同源。
        #   修前这里**手写 5 个键**, 而签名侧要 10 项 ⇒ 写读不对称(见 row_cost_model docstring)。
        "cost_model": row_cost_model(),
        "split": fb.SPLIT_TUNE,                  # test 边界(train+tune=70%), 成本签名之外的另一口径轴
        "dynamic_cost": _DYN_COST,               # 本次调用实际用的成本模式(签名尾巴)
        "cost_scale": _COST_SCALE,               # 同上
        "net_per_horizon": round(net, 5) if net is not None else None,
        "net_t_nw": round(t_nw, 3) if t_nw is not None else None,
        "net_t_naive": round(t_naive, 3) if t_naive is not None else None,
        "verdict": vd.get("verdict"),
        "failed_gates": vd.get("failed_gates", []),
        "regime_warning": vd.get("regime_warning"),
        "regime_worst": rs.get("worst_verdict"),
        # ── 方法变化(§7 第二类; **不得**与 A/B/C 混计) ──
        "flip": bool(mtf["significance_flip"]),   # 向后兼容(旧字段, 语义=方法变化)
        "significance_flip": bool(mtf["significance_flip"]),  # ⚠ 旧字段名, 语义=方法变化非 C
        "method_t_flip": bool(mtf["significance_flip"]),      # 语义显式的正名
        "flip_class": mtf["status"],              # method_change / zero_object:*
        "sign_flip": False,                       # B: naive vs NW 只改 t 不改净超额, 符号恒不变
        "sign_flip_status": mtf.get("sign_flip_status"),
        # ── 真 §0 B/C(同口径两测点): 当前零对象 ──
        "same_caliber_sign_flip": bc["sign_flip"],
        "same_caliber_significance_flip": bc["significance_flip"],
        "bc_status": bc["status"],
        "bc_reason": bc["reason"],
        # ── §4 边际带归档(供 report 展示; 非翻转) ──
        "net_band": ff.classify_net_marginal(net),
        "t_band": ff.classify_t_marginal(t_nw),
    }


def _caliber_key() -> tuple:
    """当前口径签名 —— ★ #107: 改为调 `fb.cost_caliber_signature()`（**判据只有一份**）。

    修前是本函数自己手写的 6 项, 其 docstring 自认「#366 已知边界: 未含
    dynamic_cost / cost_scale, 成本敏感性重跑前必须扩签名, 否则误跳旧行」——
    也就是说这是一把**已上膛**的枪。现已扩到 `fb.COST_CALIBER_FIELDS` 全量
    + dynamic_cost + cost_scale, 且与 `param_tuner._recipe_suffix()` 同源。

    ⚠ **扩签名的代价（实测, 2026-09-20）**: 旧行只落了 5 个 cost 字段 + split,
      缺 ROUNDTRIP_COST/DEFAULT_NEUTRALIZE/dynamic_cost/cost_scale ⇒
      `_row_caliber_key` 对它们返回 None ⇒ 本 jsonl 里 **99 行**全部**强制重跑**。
      这是**安全方向**(重跑 > 静默跳过旧口径行), 但确实是成本 —— 见
      `scripts/backfill_caliber_fields.py` 的说明(在常量未变时可无损回填)。
    """
    return fb.cost_caliber_signature()


# canonical 字段名 → 行内 `cost_model` 的键。**与 `fb.COST_CALIBER_FIELDS` 一一对应**,
# 用来把「落盘的行」还原成与 `_caliber_key()` 同形状的 tuple。
_ROW_FIELD_MAP = {
    "BASE_COST_PRE": "pre", "BASE_COST": "post", "STAMP_DUTY_CUTOFF": "cutoff",
    "ILLIQ_COST": "illiq", "COST_CAP": "cap", "ROUNDTRIP_COST": "roundtrip",
    "DEFAULT_NEUTRALIZE": "neutralize",
}


def row_cost_model() -> dict:
    """本脚本**落盘用**的成本口径块。与 `_caliber_key()` 同源 ⇒ 写读永远对称。

    ⚠ 写读不对称是这类断点续跑最阴的 bug: 写了 5 个字段、读时比 10 个 ⇒ 永远不匹配
      ⇒ 要么永远重跑(浪费), 要么(若读时宽容)静默跳过旧口径行(错误结果)。
      抽成一个函数, 让「写」和「读」用同一张表。
    """
    return {_ROW_FIELD_MAP[k]: getattr(fb, k)
            for k in fb.COST_CALIBER_FIELDS if k in _ROW_FIELD_MAP}


def _row_caliber_key(r: dict):
    """行内口径签名。**缺任一项 → None**(不可确认同口径) ⇒ 强制重跑, 不默认假设。

    #107 扩签名后, 旧行(只有 5 个 cost 字段)会**如实**返回 None —— 这是设计:
    「无法确认」不假装成「同口径」, 与 `work-style-instrument-calibration-first`
    的「拿不准就拒绝」同一条原则。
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
    # 尾巴与 `_caliber_key()` 对称: dynamic_cost / cost_scale 也必须在行里
    out.append(r.get("dynamic_cost"))
    out.append(r.get("cost_scale"))
    if any(v is None for v in out):
        return None
    return tuple(out)


def _load_done() -> set:
    done = set()
    cur = _caliber_key()
    if os.path.exists(JSONL):
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "error" not in r and _row_caliber_key(r) == cur:
                    done.add((r.get("factor"), r.get("direction"), r.get("h")))
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["all", "live"], default="all")
    args = ap.parse_args()

    t0 = time.time()
    bt = FactorBacktester(horizon=H_STRESS)
    df = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(df)} | "
          f"{df['date'].min()} ~ {df['date'].max()} ==", flush=True)

    jobs = []
    if args.only == "live":
        for f in LIVE:
            for h in (5, 10, H_STRESS):
                jobs.append((f, fl.factor_direction(f), h))
    else:
        # 活因子排前(拿关键判决), 其余 dead 也跑 h=5/10/20 三档(统一基线):
        # 消除「dead 只在单一 horizon 判死、其他 horizon 未验」的盲区 —— dt_inst_net 已证明
        # 同因子不同 horizon 行为完全不同(见 factor-flip-abc-rules.md §7)。全量 = 5 observing×3h + 28 dead×3h = 99 条。
        for f in LIVE:
            for h in (5, 10, H_STRESS):
                jobs.append((f, fl.factor_direction(f), h))
        for f in fl.FACTORS:
            if f not in LIVE:
                for h in (5, 10, H_STRESS):
                    jobs.append((f, fl.factor_direction(f), h))

    done = _load_done()
    todo = [j for j in jobs if (j[0], j[1], j[2]) not in done]
    print(f"\n== 重跑 {len(todo)}/{len(jobs)} 条(旧裸 t vs 新 NW t; 已跳过 {len(jobs)-len(todo)} 条续跑) ==",
          flush=True)
    print(f"{'factor':14s} {'dir':4s} {'h':>2s} {'净超额':>8s} {'net_t_naive':>11s} "
          f"{'net_t_nw':>8s} {'flip':>4s} {'verdict':>6s} {'regime_worst':>12s} "
          f"{'warn':>4s}  failed_gates", flush=True)

    n_flip = 0
    with open(JSONL, "a", encoding="utf-8") as jf:
        for factor, direction, h in todo:
            try:
                r = one(bt, factor, direction, h)
            except Exception as e:
                r = {"factor": factor, "direction": direction, "h": h,
                     "error": f"{type(e).__name__}: {e}"}
                print(f"{factor:14s} {direction:4s} {h:>2d}  异常 {type(e).__name__}: {e}", flush=True)
                jf.write(json.dumps(r, ensure_ascii=False) + "\n"); jf.flush()
                continue
            jf.write(json.dumps(r, ensure_ascii=False) + "\n"); jf.flush()
            if r["flip"]:
                n_flip += 1
            fg = ", ".join(str(g) for g in r.get("failed_gates", [])[:2])
            print(f"{factor:14s} {direction:4s} {h:>2d} {_f(r['net_per_horizon']):>8} "
                  f"{_f(r['net_t_naive'],2):>11} {_f(r['net_t_nw'],2):>8} "
                  f"{'FLIP' if r['flip'] else '':>4s} {r['verdict']:>6s} "
                  f"{str(r['regime_worst']):>12s} {str(r['regime_warning']):>4s}  {fg}", flush=True)

    # 汇总(读全部 jsonl, 含续跑前的历史)
    rows = []
    if os.path.exists(JSONL):
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    flips = [r for r in rows if r.get("flip")]
    print(f"\n== 翻号(旧净闸门 PASS→新 FAIL) {len(flips)} 条 ==", flush=True)
    for r in flips:
        print(f"  {r['factor']:14s} {r['direction']:4s} h={r['h']}  "
              f"net={_f(r['net_per_horizon'])}  net_t {_f(r['net_t_naive'],2)}→{_f(r['net_t_nw'],2)}", flush=True)

    with open("scripts/_nw_t_rerun_results.json", "w", encoding="utf-8") as f:
        json.dump({"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "rows": rows, "flips": flips}, f, ensure_ascii=False, indent=2)
    print(f"\n结果落 scripts/_nw_t_rerun_results.jsonl / .json | 本轮 {len(todo)} 条 "
          f"耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
