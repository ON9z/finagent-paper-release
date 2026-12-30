"""#216 一次性 spike:「死」结论反向 regime 对称性复验。

审计动机(负面结论闸门 [[negative-claim-gate]] 的 regime 维度): 我们下「因子 X 已死(无 alpha)」
的结论时, 大多看的是**全样本** t≈0 / 负超额 —— 但全样本均值会把「牛正熊负」或「只在单 regime 有
alpha」平均成 0, 从而把一个 regime 因子误判成「死」。本脚本对每个已登记 dead 的因子, 按 MA200
牛熊(规范默认 D1 regime, shift(1) 无前视)反向切成两段, 用 NW t 判每段是否有 alpha, 再判:

  「死」是否 regime 对称 —— none=牛熊都无信号(对称死, 结论成立) / one_sided=只在单边有信号
  / sign_flip=两边反向显著(regime 因子, 净抵消才显「死」) / robust=两边同号显著(死结论矛盾)。

铁律对齐 [[finagent-regime-dependence-verdict]]: 即使 one_sided/sign_flip 暴露了单 regime 有 alpha,
那也只是 **regime 顺风**, 不是结构性 —— 正确出口是走「环境条件化/deadzone」机制, 而非无条件复活。
本脚本只负责**把不对称的死结论挖出来**, 不复活任何因子。

用法: python -m scripts._spike_dead_symmetry   (输出 → docs/dead-factor-regime-symmetry.md)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_library as fl
from src.agent import factor_registry as fr
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri

H = 20  # 规范持有期(judge/NW 重验主 horizon, 与「死」结论口径一致)

# 对称性分级(对 dead 因子)
# 死结论 = 「无可用正 alpha(做多)」。对称性 = 这个否定结论是否在每段 regime 都成立。
# 分级(以「是否任一 regime 有显著正 alpha」为准, 而非 ri verdict 字符串):
#   symmetric_none  无任何显著段          → 死结论对称(纯无信号)
#   symmetric_neg   有显著负、无显著正    → 死结论对称(且一致负 = 反转/彩票溢价, 更强)
#   one_sided_pos   部分 regime 显著正    → ⚠ 死结论不对称(单 regime 有正 alpha)
#   robust_pos      全部 regime 显著正    → 🚨 死结论矛盾(该因子其实活着)
#   sign_flip       正负两段都显著        → ⚠ regime 因子(全样本平均才显「死」)
#   insufficient    regime 段样本不足     → 判不了
ASYMMETRIC = {"one_sided_pos", "sign_flip"}
CONTRADICT = {"robust_pos"}


def classify(a: dict) -> str:
    """死结论 regime 对称性分级(sign-aware)。

    关键教训: ri 的 verdict 'robust' 只表「各段同号且显著」, 对 dead 因子它通常是
    「各段一致显著**负**」= 对称死(还更强), 不是「矛盾」。所以必须按各段均值的正负重算,
    不能套用 ri verdict 字符串。n_insufficient>=1 时 analyze 会把 verdict 硬编码 none,
    那是「判不了」不是「对称死」。"""
    segs = a["per_regime"]
    if a["n_insufficient"] >= 1:
        return "insufficient"
    sig_pos = [p for p in segs if p["mean"] > 0 and abs(p["nw_t"]) >= ri.SIG_T]
    sig_neg = [p for p in segs if p["mean"] < 0 and abs(p["nw_t"]) >= ri.SIG_T]
    n_reg = len(segs)
    if sig_pos and sig_neg:
        return "sign_flip"
    if sig_pos:
        return "robust_pos" if len(sig_pos) == n_reg else "one_sided_pos"
    if sig_neg:
        return "symmetric_neg"
    return "symmetric_none"


def _regime_split(net, dates):
    """MA200 牛熊(2 段, 主) + 回撤深度(3 段, 次)。都 shift(1) 无前视。"""
    market = ri.load_market_close()
    ma200 = ri.ma200_regime(dates, market)
    a_ma = ri.analyze(dates, net, regime=ma200, lags=H)
    # 回撤深度 3 段: crisis/adjust/high —— pt._prep_inputs 的 regime(dd shift(1) 无前视)
    inp = pt._prep_inputs(net, dates, market, H)
    dd_reg = np.array([pt.REGIME_NAMES[i] for i in inp["regime"]])
    a_dd = ri.analyze(dates, net, regime=dd_reg, lags=H)
    return a_ma, a_dd


def _fmt_seg(p: dict) -> str:
    if p.get("insufficient_data"):
        return f"{p['label']} n={p['n']}(不足)"
    return f"{p['label']} {p['mean']:+.2%}/t={p['nw_t']:+.2f}"


# ── 周度快照 + diff(盲区②假阴性周度复验) ─────────────────────────────────────
# 一次性 #216 升级成周度复验: 每次跑完把每因子两轴 grade 持久化, 下次跑 diff 出
# 「死结论被新数据推翻」的变化(假阴性浮现), 而非只看静态全量表。
_SNAPSHOT_PATH = "docs/dead-factor-regime-symmetry.snapshot.json"
_SYMMETRIC = {"symmetric_none", "symmetric_neg"}
_ASYMMETRIC = ASYMMETRIC | CONTRADICT  # one_sided_pos/sign_flip/robust_pos
_AX_LABEL = {"ma": "牛熊", "dd": "回撤"}


def _load_snapshot() -> dict[str, dict]:
    try:
        with open(_SNAPSHOT_PATH, "r", encoding="utf-8") as f:
            return json.load(f).get("grades", {})
    except (FileNotFoundError, ValueError, OSError):
        return {}


def _diff_weekly(cur: dict[str, dict], prev: dict[str, dict]) -> list[str]:
    """对比上周快照, 输出 grade 变化行(重点标「假阴性浮现」= symmetric→asymmetric)。"""
    out = []
    for name in sorted(cur):
        p = prev.get(name)
        for ax, label in _AX_LABEL.items():
            cg = cur[name].get(ax)
            pg = p.get(ax) if p else None
            if pg is None or cg == pg:
                continue
            if pg in _SYMMETRIC and cg in _ASYMMETRIC:
                out.append(f"- ⚠️ **假阴性浮现** `{name}` {label}: {pg} → {cg}"
                           f"(死结论在单 regime 被推翻, 走环境条件化复验)")
            elif pg in _ASYMMETRIC and cg in _SYMMETRIC:
                out.append(f"- ✅ 假阴性消除 `{name}` {label}: {pg} → {cg}"
                           f"(上期不对称消失, 死结论坐实)")
            else:
                out.append(f"- 变化 `{name}` {label}: {pg} → {cg}")
    return out


def main() -> str:
    states = fr.states()  # {factor: {state, note, ...}}
    market = ri.load_market_close()  # 预热缓存

    rows = []
    for name in fl.FACTORS:
        direction = fl.factor_direction(name)
        try:
            net, dates, _m, static = pt._backtest_factor(name, direction, H)
        except Exception as e:
            rows.append((name, None, None, f"回测失败 {type(e).__name__}: {e}"))
            continue
        net = np.asarray(net, dtype=float)
        if len(net) < 2 or np.all(np.isnan(net)):
            rows.append((name, None, None, "无有效序列"))
            continue
        dates = list(dates)
        a_ma, a_dd = _regime_split(net, dates)
        st = states.get(name, {}).get("state", "unregistered")
        rows.append((name, st, a_ma, a_dd))

    # 周度快照 + diff(盲区②): 每因子两轴 grade 持久化, 与上周对比
    grades = {name: {"ma": classify(a_ma), "dd": classify(a_dd)}
              for name, st, a_ma, a_dd in rows if a_ma is not None}
    prev = _load_snapshot()
    changes = _diff_weekly(grades, prev)

    # ── 渲染 ──
    GRADE_MARK = {"symmetric_none": "✅ 无信号(对称)", "symmetric_neg": "✅ 一致负(对称)",
                  "one_sided_pos": "⚠️ 单边正(不对称)", "robust_pos": "🚨 全正(矛盾)",
                  "sign_flip": "⚠️ 翻号(不对称)", "insufficient": "·样本不足"}
    L = ["# 「死」结论反向 regime 对称性复验 (#216)", "",
         f"持有期 h={H} · 逐日扣费净超额(excess_net)· NW t(lags={H}) · regime 全部 shift(1) 无前视。",
         "反向 regime = MA200 牛熊(规范 D1); 次轴 = 回撤深度(危机/调整/高位, P5-P6 口径)。",
         "分级以「是否任一 regime 有显著正 alpha」为准(sign-aware): 显著负也算死(且是更强的一致负), "
         "不算不对称。", ""]

    L.append("## 周度变化 (vs 上周快照)")
    L.append("")
    if not prev:
        L.append("(首次运行, 无历史快照 —— 下周起显示 grade 变化)")
    elif changes:
        L.extend(changes)
    else:
        L.append("无变化 —— 所有「死」结论的 regime 对称性与上周一致。")
    L.append("")

    L.append("## 全因子 regime 对称性")
    L.append("")
    L.append("| 因子 | 登记态 | 整体 t | 牛熊分段 | 牛熊分级 | 回撤分段 | 回撤分级 |")
    L.append("|---|---|---|---|---|---|---|")
    flagged = []
    for name, st, a_ma, a_dd in rows:
        if a_ma is None:
            L.append(f"| `{name}` | {st} | — | — | — | — | ⚠ {a_dd} |")
            continue
        ov = a_ma["overall"]
        segs = " / ".join(_fmt_seg(p) for p in a_ma["per_regime"])
        dd_segs = " / ".join(_fmt_seg(p) for p in a_dd["per_regime"])
        g_ma = classify(a_ma)
        g_dd = classify(a_dd)
        L.append(f"| `{name}` | {st} | {ov['nw_t']:+.2f} | {segs} | {GRADE_MARK[g_ma]} "
                 f"| {dd_segs} | {GRADE_MARK[g_dd]} |")
        # ⚠⚠ 2026-09-25：**不要把 `dead` 写死** —— 加第 6 态 `filter`（账本 `W58`/原 `P0-G-1`）后，
        #   从 `dead` 挪进 `filter` 的因子曾会**静默掉出本复验**（这是本仓唯一一处 `state==dead` 消费者；
        #   `factor_registry.py` 的模块头一度自陈「没有任何行为消费者」，**漏的正是本处**，已订正）。
        #   ⇒ 凡「有证伪证据」的两态都进复验。⚠ 零行 `filter` 时行为与旧版逐字相同。
        if st in (fr.DEAD, fr.FILTER) and (g_ma in ASYMMETRIC | CONTRADICT or g_dd in ASYMMETRIC | CONTRADICT):
            flagged.append((name, g_ma, g_dd))

    L.append("")
    if flagged:
        L.append(f"## ⚠️ 死结论 regime 不对称的因子({len(flagged)} 个)")
        L.append("")
        for name, g_ma, g_dd in flagged:
            L.append(f"- `{name}`: 牛熊=`{g_ma}` / 回撤=`{g_dd}`")
        L.append("")
        L.append("这些因子的「死」是全样本平均出来的 —— 至少一个 regime 有显著正 alpha。")
        L.append("按 regime 铁律: 它们不是无条件复活候选, 而是**环境条件化/deadzone 机制**的候选")
        L.append("(把单 regime 的 alpha 抽出来当条件化因子, 再走六关审判, 且须过全局 Bonferroni k=288),")
        L.append("见 [[finagent-regime-dependence-verdict]] [[finagent-constraint-judge-p3]]。")
    else:
        L.append("**无 dead/filter 因子 regime 不对称** —— 所有「有证伪证据」的结论在牛熊+回撤两轴都对称成立。")
    L.append("")
    L.append("> 说明: observing/wired 因子(dt_inst_net/size/analyst_upside/insider_net/smart_analyst/"
             "dividend_lowvol/panic_extreme)不是「死」结论, 列出仅供对照; 分级只对 state ∈ {dead, filter} 有意义"
             "（`filter` = 作为排除/回避过滤器可用, ⛔ 不是正向可交易 α；见 `factor_registry.FILTER` 的注释）。")
    L.append("> unregistered 因子(sector_ret/sector_rel_ret/block_premium/block_inst_net)未入登记簿, "
             "视为铁律默认 dead, 一并复验。")
    try:
        os.makedirs(os.path.dirname(_SNAPSHOT_PATH), exist_ok=True)
        with open(_SNAPSHOT_PATH, "w", encoding="utf-8") as f:
            json.dump({"date": datetime.now().strftime("%Y-%m-%d"), "grades": grades},
                      f, ensure_ascii=False, indent=2)
    except OSError:
        pass
    return "\n".join(L)


if __name__ == "__main__":
    out = main()
    print(out, flush=True)
    with open("docs/dead-factor-regime-symmetry.md", "w", encoding="utf-8") as f:
        f.write(out + "\n")
    print("\n[written] docs/dead-factor-regime-symmetry.md", flush=True)
