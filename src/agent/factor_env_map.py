# -*- coding: utf-8 -*-
"""P5 全因子环境分解 (L1 描述层全铺) + 面板回归 (跨因子 regime 效应普适性检验)。

spec: docs/dynamic-constraint-evolution.md §12 P5 + §6 L1 描述层。

动机 ([[finagent-regime-dependence-verdict]]): 单个因子的 regime 依赖可能是「个体顺风」;
把 32 因子 × 4 干预轴 × 桶的环境分解汇成一张表, 才能回答「regime 效应是系统性的(跨因子
普适) 还是因子特有的(个体顺风)」。这是 L1 描述层, record-only, 不 gate 任何东西(干预须走
L3 六关审判, 见 [[finagent-constraint-judge-p3]])。

面板回归(描述性, 非因果): ir ~ factor_FE + axis_FE + bucket_FE, 用 ΔR²(bucket 在因子身份
之上多解释的方差) 判断环境效应是否普适。层次贝叶斯/因果森林 CATE 按 spec §14.2 后置
(工具跑步机克制: 当前 0 T1、0 死亡事件, 建了也无样本可喂)。

用法:
  python -m src.agent.factor_env_map selftest   # 自检(dt_inst_net 单因子 + 合成面板)
  python -m src.agent.factor_env_map run        # 全铺因子 → docs/factor-environment-map.json + .md
  python -m src.agent.factor_env_map md         # ⭐ 只从 JSON 缓存重建 .md(⛔ 不重算因子)
  python -m src.agent.factor_env_map panel      # 面板回归(读 JSON 缓存)
  python -m src.agent.factor_env_map secular    # P6 secular 水平位移检测(record-only)

⚠ 账本 `N5`：MD 原先**只有** `run()` 会写，而 `run()` 会重算全部因子（重且可能 OOM）
  ⇒ 「JSON 新鲜、MD 陈旧」可长期并存而不报错。`md` 子命令补上「**从已落盘 JSON 重建**」
  这条入口（与 `panel`/`secular` 一样只读缓存）。
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ── 常量 ────────────────────────────────────────────────────────────────────
CANONICAL_HORIZON = 20          # 规范持有期(judge 默认 / NW-t 重验主 horizon)
JSON_PATH = "docs/factor-environment-map.json"
MD_PATH = "docs/factor-environment-map.md"
SECULAR_MD_PATH = "docs/factor-secular-trajectory.md"
MIN_BUCKET_N = 60               # 面板回归剔除的小样本桶(与 ri.MIN_OBS_PER_REGIME 对齐)

# 因子方向单一事实源 = factor_library.FACTOR_DIRECTION(与 FACTORS 同文件, 新增因子须登记方向)。
# 本模块不重复维护方向表(否则「以后的因子」会在这两处漂移, 见 factor_library.check_direction_complete)。

# 因子 → 机制大类(供「3-5 不同机制因子重点审」挑选 + 面板分组视角)
#
# ⚠ 2026-09-26 补登记（账本 `#151`）：原表 32 条，而 `factor_library.FACTORS` 有 44 个
#   ⇒ **缺 12 个**（现算：FACTORS 44 / 本表 32 / 差集 = 上面那句命令）。
#   ⭐ 本条的**修法不是「把 12 个都填上」**，而是先消掉一处**不对称**：
#   同一个 `env_map_one` 里，**方向漏登记会外传 `direction_defaulted`、机制漏登记却静默返回 ""**
#   ⇒ 那处不对称已由下面的 `mechanism_defaulted` 消掉（见该函数）——
#   ⭐ **所以「哪个没登记」从此【可见】**，⛔ 不依赖我这一次猜得准不准。
#
#   ⚠ **本次只补 6 个——依据是各因子 `description` 自己点名的机制**（⛔ 不是我按名字猜的）：
#     · `accrual_proxy`   → 基本面质量（desc 逐字「盈利质量/持续性」）
#     · `operating_margin`→ 基本面质量（desc 逐字「更干净的**盈利质量**测度」）
#     · `amihud_illiq`    → 流动性    （desc 逐字「**流动性第二维**」）
#     · `asset_growth`    → 成长      （desc「资产增长效应」）
#     · `equity_growth`   → 成长      （desc「净资产增速」）
#     · `updown_vol_ratio`→ 资金流    （desc 逐字「机制近 `dt_inst_net`(机构净买入)的公开价量近似」）
#
#   ⛔⛔ **另外 6 个我【故意没填】**，因为**它们的 description 自己说现有族不等价 / 无对应**：
#     · `current_ratio` / `quick_ratio`：desc 逐字「原库只有 `debt_to_asset` = **杠杆**维度，
#       两者**不等价**」⇒ ⚠ 填「杠杆」= **与它自己的描述矛盾**，是**写下一句假话**；
#     · `holder_change`：desc 是「股东户数 → 筹码集中度」（披露数据），最近的是「资金流」（成交额推导）⇒ **不同源**；
#     · `idio_skewness` / `idio_vol` / `max_ret_20`：desc 是**特质偏度/特质波动/MAX 异象**（彩票偏好族）⇒ 现有 17 族**无对应**。
#   ⇒ 处方说「⛔ 不新建族名」，而它们的描述说现有族不适用
#     ⇒ ⭐ **这处方与数据之间曾是一处「真冲突」，2026-09-26 已由用户裁决收口**（见下面裁定块）。
#     （⛔ 不为了凑齐 12 个而硬填 —— 那会把「不知道」写成「知道」—— ⭐ 这条裁定没有推翻它。）
MECHANISM_FAMILY: dict[str, str] = {
    "ret": "价格动量", "rel_ret": "相对动量", "turnover_avg": "流动性", "turnover_zscore": "流动性",
    "vol_ratio": "流动性", "close_pos": "价格动量", "ret_vol": "质量动量", "gap": "隔夜跳空",
    "sector_ret": "板块动量", "sector_rel_ret": "板块内相对强弱",
    "pe_ttm": "估值", "pb": "估值", "size": "市值", "ps_ttm": "估值", "pcf_ncf": "估值",
    "dt_inst_net": "机构事件", "insider_net": "产业资本", "block_premium": "机构事件", "block_inst_net": "机构事件",
    "main_net_flow": "资金流", "super_large_flow": "资金流", "moneyflow_surge": "资金流",
    "roe": "基本面质量", "roa": "基本面质量", "net_margin": "基本面质量",
    "revenue_growth": "成长", "profit_growth": "成长", "debt_to_asset": "杠杆",
    "analyst_rating": "分析师", "analyst_upside": "分析师", "rating_upgrade": "分析师",
    "smart_analyst": "交互(机构×分析师)",
    # ── 2026-09-26 补（`#151`，依据 = 各因子 description 自己点名的机制）──
    "accrual_proxy": "基本面质量", "operating_margin": "基本面质量",
    "amihud_illiq": "流动性",
    "asset_growth": "成长", "equity_growth": "成长",
    "updown_vol_ratio": "资金流",
    # ── 2026-09-26 补（A13 竞赛池）──
    # ⚠ 与 `#151` 那 6 个「故意不填」的不同: 这 4 个的 description 点名的机制就是
    #   **估值/价值**(价格÷账面、价格÷营收、EV÷EBIT), 而本表**已有**"估值"族 ⇒ 是**真匹配**,
    #   ⛔ 不是为凑齐而硬填(那 6 个是「现有 17 族无对应」才留空的)。
    "bm_ttm": "估值", "sp_ttm": "估值", "bm_lf": "估值", "ev_ebit_lyr": "估值",
}


# ══════════════════════════════════════════════════════════════════════════════
# ⭐⭐ 裁定块：那 6 个因子怎么办 —— **2026-09-26 用户裁决：维持未登记 + 候选标签**
# ══════════════════════════════════════════════════════════════════════════════
#
# ## 裁决（⚠ 逐字，⛔ 不是我推的）
#
# 用户 2026-09-26 的执行表：「**C-4b | 维持未登记 + 候选标签 | 彩票偏好与低波不同源，不硬复用**」
# ⭐ 外部意见（抽象化后问的，落盘）：`docs/audit-staleness-20260925/deepseek-verdict-c4b-family-names-20260926.md`
#   · 逐字「当前应**维持未登记**：不硬复用 17 族，也不正式新建 2 族。可在『待归类』中标注候选标签：
#     **彩票偏好**、**困境-偿债**；**股东户数变化率单列待定**」；
#   · 逐字「彩票偏好 ⋯ 与低波动 ⋯ **不等价** ⋯ **不是同一机制，不能互相替代，不应同族**」。
# ⇒ ⭐ **它否掉了本仓先前的候选①（复用 `lowvol`）** —— 那条是本仓按一条既有结论推的，
#   而 DeepSeek 的判据是**机制**（行为定价 vs 风险补偿）⇒ ⭐ 用户的裁定采纳了机制那一侧。
#
# ## ⚠⚠ 裁定之后，本仓多了一条**可举证**的理由（⛔ 不再是「判断」）—— 2026-09-26 实测
#
# `lowvol` 那套族（`scripts/backtest_factor_families.py` 的 `FAMILIES`）的代理逐字：
#     "lowvol": {"direction": "high", "proxies": ["ret_vol", "vol_ratio"]}
# ⚠ 而 **`vol_ratio`（量比）在本表上面被归到「流动性」** ⇒ ⭐ **`lowvol` 这个族自己就跨了两个语义**
#   ⇒ ⭐ 拿它去装 `idio_skewness`/`idio_vol`/`max_ret_20`（彩票偏好）**等于再扩到第三个语义**。
# ⇒ ⭐ 所以「不硬复用」在此**有独立于文献的仓内证据**，⛔ 不必只靠外部意见。
#
# ## ⛔ 本表【不是】族名表 —— 一句话说清它**不是**什么
#
# · ⛔ **不进 `MECHANISM_FAMILY`**：那 6 个的 `mechanism_family` **必须仍然是 `""`**、
#   `mechanism_defaulted` **必须仍然是 `True`**（⭐ 「维持未登记」的可测形式就是这两条）。
# · ⛔ **不是第 4 套族**：不参与任何分组/挑选/审阅（⚠ `#151` 的「⛔ 不新建族名」防的就是这个）。
# · ⛔ **不是新事实**：值的来源**逐条可追**（⚠ 2026-09-26 实测过，⛔ 不是我照名字猜的）：
#     · `idio_skewness` → 它自己的 `description` 逐字「正偏=**彩票属性**」✅
#     · `max_ret_20`    → 它自己的 `description` 逐字「高 MAX = **彩票偏好**」✅
#     · `current_ratio` → 它自己的 `description` 逐字「**困境维度**」✅
#     · `quick_ratio`   → 它自己的 `description` 逐字「更严的**困境**信号」✅
#     · `idio_vol`      → ⚠ **它的 description 里【没有】「彩票」二字**（逐字只有「散户投机 + 卖空受限」）
#       ⇒ ⭐ 这一条的标签来源**不是**它自己的描述，而是**上面那条裁定**：
#         DeepSeek 逐字把三件东西并成一族 ——「彩票偏好（**MAX、特质偏度、特质波动**）」
#       ⇒ ⚠ **两种来源必须分开写**：⛔ 不许把它写成「逐字抄自 description」（那会是一句假话）。
# · ⭐ 它**只是**一块「待归类」的便利贴：让「这 6 个当时被想过什么」**跟着对象走**，
#   ⛔ 而不是只躺在 `docs/pending-decisions-*.md` 里（⚠ 那类文件一旦裁完就该归档，
#   ⭐ 而它上面的信息会跟着那份文件一起失效 —— 这正是 `work-style-decided-but-still-flagged-pending`
#   说的那个病，本行在此就是为了让**同一个病不会再犯在这 6 个因子上**）。
#
# ## ⚠⚠ 2026-09-26 夜【订正】：我初版把一个值写成了**空串**，那是错的
#
# ⭐ 我初版：`"holder_change": ""`，再**靠一条测试**去区分「想过但待定」与「压根没考虑过」。
# ⛔ **DeepSeek 补问第 (2) 条**逐字否掉了它：
#   「空串方案不好。未考虑=无记录；想过但待定=显式 `status='pending'/'undecided'` ⋯
#    **测试只能兜底，不能承担语义。禁止空串作哨兵。**」
# ⇒ ⭐ **它对，我错了。** 我那版把**语义寄存在测试里** —— 而测试是**围栏**，⛔ 不是**数据**：
#   ⚠ 任何人读这张表都看不出「空串」是裁决还是漏填，⭐ 只有跑测试才知道。
#   ⭐ 同族教训：`work-style-guard-wrong-missing-value`（哨兵选错 ⇒ 守卫对真缺失值失明）。
# ⇒ ⭐ 现在：**待定也用显式值**（`PENDING_LABEL`），⛔ 不留空串。
#
# ⚠ **已知的短处（照实，DeepSeek 第 (1) 条点名）**：本表是**单值映射**
#   ⇒ ⚠ 若将来同一对象出现**第二个**候选，**会静默覆盖第一个**（丢失来源/批次/时间）。
#   ⭐ 它建议的稳态形状是**记录列表**（`对象, 候选, 来源, 状态, 时间`）。
#   ⭐ 本表**保留单值形状**的理由：裁决是「**维持未登记 + 候选标签**」= 一个**临时**状态，
#     而本表每条的**来源都写在上面的注释里**（逐条可追）⇒ 现在没有丢信息。
#   ⛔ 但**一旦真出现第二个候选，必须先把这个形状改成记录列表**，⛔ 不许往上加第二个值。
#   ⚠ 有一条测试钉住「一个对象只有一条」这件事（防止有人改成多值却不改形状）。
#: ⭐ 「单列待定」的**显式值**（⛔ 不许用空串当哨兵 —— 见上面 DeepSeek 第 (2) 条的订正）。
PENDING_LABEL = "待定"

#: ⚠ **复审到期日**（DeepSeek 补问第 (3) 条：无消费者的记录「若必须建，需有 owner、
#: **复审 TTL**、报告 diff/告警、清理规则」）。
#: ⭐ 它防的是：这张表**随时间变成永久垃圾**（⚠ 候选标签放着不动 = 看起来像结论）。
#: ⭐ 到这一天，要么把该归类的归类（→ 那时它有真消费者，是**裁决**不是便利贴），
#: 要么把本表整个删掉。⚠ 有一条测试会在**过期后**变红，⛔ 不让它静静地烂在那里。
CANDIDATE_REVIEW_BY = "2026-12-31"

CANDIDATE_FAMILY: dict[str, str] = {
    # 3 条 —— 候选标签「彩票偏好」（⚠ 值逐字取 DeepSeek 那条裁定的措辞）
    "idio_skewness": "候选:彩票偏好",
    "idio_vol": "候选:彩票偏好",
    "max_ret_20": "候选:彩票偏好",
    # 2 条 —— 候选标签「困境-偿债」
    "current_ratio": "候选:困境-偿债",
    "quick_ratio": "候选:困境-偿债",
    # 1 条 —— ⭐ 裁定逐字「**单列待定**」⇒ 用户**显式的状态值**（⛔ 不是空串）。
    #   ⚠ 它**不是**候选标签，所以前缀不是「候选:」——⭐ 它是**状态**，与候选是两类。
    "holder_change": PENDING_LABEL,
}


# ── 单因子环境分解 ──────────────────────────────────────────────────────────
def env_map_one(factor: str, horizon: int = CANONICAL_HORIZON) -> dict:
    """单因子 × 4 干预轴的环境分解。返回 {factor, direction, horizon, n_rows, axes, overall_nw_t, error}。

    axes[axis] = {verdict, per_regime:[{label,n,mean,ir,nw_t,insufficient_data}]}。
    overall_nw_t = 全样本(不分桶)的 NW t, 供「因子本身是否显著」对照。
    """
    from src.agent import constraint_judge as cj
    from src.agent import factor_library as fl
    from src.agent import regime_invariance as ri

    direction = fl.factor_direction(factor)
    direction_defaulted = factor not in fl.FACTOR_DIRECTION  # 新因子漏登记方向 → 显式标记
    # ★ #151（2026-09-26）：**消掉那处不对称** —— 原先「方向漏登记会外传标记、
    #   机制漏登记却静默返回 ""」⇒ 同一个 dict 里两种待遇。
    #   ⭐ `.get(factor, "")` **保留**（下游契约不变），**同时**把这个 marker 显式外传
    #   ⇒ ⭐ 从此「哪个因子没登记机制族」是**可见的**，⛔ 不依赖维护者记得补表。
    mechanism_defaulted = factor not in MECHANISM_FAMILY
    # ★ C-4b（2026-09-26 用户裁决「维持未登记 + 候选标签」）：**候选标签**外传。
    #   ⚠ 它和 `mechanism_family` 是**两个键**，⛔ 不是一个键的两种取值 ——
    #   ⭐ 「维持未登记」的可测形式就是：这 6 个的 `mechanism_family` 仍是 "" 且
    #     `mechanism_defaulted` 仍是 True，**而** `mechanism_candidate` 携带那块便利贴。
    mechanism_candidate = CANDIDATE_FAMILY.get(factor, "")
    out = {"factor": factor, "direction": direction, "horizon": horizon,
           "mechanism_family": MECHANISM_FAMILY.get(factor, ""), "axes": {},
           "direction_defaulted": direction_defaulted,
           "mechanism_defaulted": mechanism_defaulted,
           "mechanism_candidate": mechanism_candidate, "error": None}
    try:
        r, _market = cj._load_daily(factor, direction, horizon)
        if len(r) < 2:
            out["error"] = "no_data"
            return out
        res = ri.check_multiaxis(r, lags=horizon, excess_col="excess_net")
        out["n_rows"] = res["n_rows"]
        out["axes"] = res["axes"]
        out["overall_nw_t"] = ri.newey_west_t(
            r["excess_net"].to_numpy(dtype=float), horizon)[0]
    except Exception as e:  # 单因子失败不拖垮全铺
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def _worst_axis(axes: dict) -> str:
    from src.agent import regime_invariance as ri
    verdicts = [a["verdict"] for a in axes.values() if isinstance(a, dict) and a.get("verdict")]
    if not verdicts:
        return "none"
    return max(verdicts, key=lambda v: ri._SEVERITY.get(v, 0))


# ── 全铺 ────────────────────────────────────────────────────────────────────
def _load_json() -> dict:
    if os.path.exists(JSON_PATH):
        try:
            with open(JSON_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"factors": []}
    return {"factors": []}


def _save_json(data: dict) -> None:
    os.makedirs(os.path.dirname(JSON_PATH) or ".", exist_ok=True)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def run(factors: list[str] | None = None, horizon: int = CANONICAL_HORIZON) -> dict:
    """全铺环境分解(可续跑: JSON 里已成功的因子跳过)。返回 {factors:[...], n_ok, n_err}。"""
    from src.agent import factor_library as fl

    names = factors or list(fl.FACTORS)
    data = _load_json()
    done = {f["factor"] for f in data.get("factors", []) if not f.get("error")}
    results = data.get("factors", [])

    for i, f in enumerate(names, 1):
        if f in done:
            continue
        rec = env_map_one(f, horizon)
        results = [r for r in results if r["factor"] != f] + [rec]
        data["factors"] = results
        _save_json(data)  # 逐因子落盘, 中断可续
        err = rec["error"] or _worst_axis(rec.get("axes", {}))
        dflt = " ⚠方向默认" if rec.get("direction_defaulted") else ""
        print(f"[{i}/{len(names)}] {f:<18} dir={rec['direction']:<4}{dflt} "
              f"n={rec.get('n_rows', 0):>5} 最差轴={err}", flush=True)

    n_ok = sum(1 for r in results if not r.get("error"))
    n_err = sum(1 for r in results if r.get("error"))
    print(f"\n全铺完成: {n_ok} 成功 / {n_err} 失败 → {JSON_PATH}", flush=True)
    return data


# ── 面板回归(跨因子 regime 效应普适性) ───────────────────────────────────────
def _flatten_buckets(factors: list[dict]) -> pd.DataFrame:
    """把 JSON 长铺成面板行: [factor, axis, label, n, mean, ir, nw_t, insufficient]。"""
    rows = []
    for f in factors:
        if f.get("error") or not isinstance(f.get("axes"), dict):
            continue
        for axis, a in f["axes"].items():
            if not isinstance(a, dict):
                continue
            for p in a.get("per_regime", []):
                rows.append({"factor": f["factor"], "axis": axis, "label": p["label"],
                             "n": p["n"], "mean": p["mean"], "ir": p["ir"],
                             "nw_t": p["nw_t"], "insufficient": bool(p.get("insufficient_data"))})
    return pd.DataFrame(rows)


def _ols_r2(X: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """OLS R² + adjusted R²(含截距)。"""
    Xd = np.column_stack([np.ones(len(y)), X])
    coef, *_ = np.linalg.lstsq(Xd, y, rcond=None)
    yhat = Xd @ coef
    ss_res = float(((y - yhat) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 1e-12 else 0.0
    n, k = Xd.shape
    adj = 1 - (1 - r2) * (n - 1) / max(n - k - 1, 1)
    return r2, adj


def _ols_r2_weighted(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
    """加权 OLS R²(w=桶样本量 n, 逆方差代理)——小桶 IR 噪声大, 应降权而非等权。"""
    sw = np.sqrt(w)
    Xd = np.column_stack([np.ones(len(y)), X])
    Xw = sw[:, None] * Xd
    yw = sw * y
    coef, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
    yhat = Xd @ coef
    ss_res = float((w * (y - yhat) ** 2).sum())
    ybar = float((w * y).sum() / w.sum())
    ss_tot = float((w * (y - ybar) ** 2).sum())
    return 1 - ss_res / ss_tot if ss_tot > 1e-12 else 0.0


def _dummies(series: pd.Series) -> np.ndarray:
    """one-hot, 首类为参考(丢弃)。"""
    cats = list(pd.unique(series))
    ref = cats[0]
    return np.column_stack([(series == c).to_numpy(dtype=float) for c in cats[1:]]), cats, ref


def panel(factors: list[dict] | None = None) -> dict:
    """固定效应 OLS(描述性): ir ~ factor_FE vs ir ~ factor_FE + axis_FE + bucket_FE。

    ΔR² = R²_full − R²_factor = 环境桶在「因子身份」之上多解释的方差。
      ΔR² 大 → regime 效应系统(跨因子普适, 铁律成立);
      ΔR² ≈ 0 → regime 依赖是因子特有的(个体顺风, 不是普适规律)。
    返回 {n_rows, r2_factor, r2_full, delta_r2, bucket_coef, verdict}。
    """
    df = _flatten_buckets(factors)
    if len(df) < 10:
        return {"n_rows": len(df), "note": "面板样本不足"}
    df = df[(~df["insufficient"]) & (df["n"] >= MIN_BUCKET_N)].reset_index(drop=True)
    y = df["ir"].to_numpy(dtype=float)

    Xf, _, _ = _dummies(df["factor"])
    r2_factor, _ = _ols_r2(Xf, y)

    # 轴 + 桶(桶内嵌于轴): bucket 标签是轴专属的(bull/bear 属 trend, 高波/低波属 volatility),
    # 用全局 label 哑变量会让 trend:高 与 volatility:高 撞成同一列 → 无法分解「轴贡献 vs 桶内贡献」。
    # 改嵌套 axis:label 哑变量消碰撞, 从而把总 ΔR² 拆成 ΔR²_axis + ΔR²_bucket(#218 审计)。
    Xa, axis_cats, _ = _dummies(df["axis"])
    df = df.copy()
    df["axis_bucket"] = df["axis"].astype(str) + ":" + df["label"].astype(str)
    Xb, bucket_cats, bucket_ref = _dummies(df["axis_bucket"])

    # 中间模型(因子+轴, 不含桶) → 拆 ΔR²_axis
    Xa_only = np.column_stack([Xf, Xa])
    r2_axis, _ = _ols_r2(Xa_only, y)

    Xfull = np.column_stack([Xf, Xa, Xb])
    r2_full, adj_full = _ols_r2(Xfull, y)

    # bucket 系数(相对参考桶的 IR 偏移) + 简单 SE
    Xd = np.column_stack([np.ones(len(y)), Xfull])
    coef, _, _, _ = np.linalg.lstsq(Xd, y, rcond=None)
    resid = y - Xd @ coef
    dof = len(y) - Xd.shape[1]
    sigma2 = float((resid @ resid) / max(dof, 1))
    cov = sigma2 * np.linalg.pinv(Xd.T @ Xd)
    se = np.sqrt(np.diag(cov))
    bucket_start = 1 + Xf.shape[1] + Xa.shape[1]
    bucket_coef = []
    for j, cat in enumerate(bucket_cats[1:]):
        idx = bucket_start + j
        bucket_coef.append({"label": cat, "ref": bucket_ref, "coef": float(coef[idx]),
                            "se": float(se[idx])})

    # 总环境增量 + 分解: ΔR² = ΔR²_axis(哪个轴在起作用) + ΔR²_bucket(轴内部哪个桶)
    delta_r2 = r2_full - r2_factor
    delta_r2_axis = r2_axis - r2_factor
    delta_r2_bucket = r2_full - r2_axis

    # 加权对照(桶样本量 n 作逆方差代理): 小桶 IR 噪声大, 等权 OLS 会虚抬拟合度。
    w = df["n"].to_numpy(dtype=float)
    r2_factor_w = _ols_r2_weighted(Xf, y, w)
    r2_axis_w = _ols_r2_weighted(Xa_only, y, w)
    r2_full_w = _ols_r2_weighted(Xfull, y, w)
    delta_r2_w = r2_full_w - r2_factor_w
    delta_r2_axis_w = r2_axis_w - r2_factor_w
    delta_r2_bucket_w = r2_full_w - r2_axis_w
    spread = abs(delta_r2 - delta_r2_w)

    # 诚实 verdict: 描述性倾向, 非显著性判决; 以加权 ΔR² 为主(更稳健), 报两者。
    if delta_r2_w >= 0.10:
        verdict = "环境效应系统(regime 依赖跨因子普适)"
    elif delta_r2_w >= 0.03:
        verdict = "环境效应中等(部分普适)"
    else:
        verdict = "环境效应因子特有(regime 依赖是个体顺风, 非普适规律)"
    if 0.08 <= delta_r2_w < 0.10:
        verdict += "(贴边, 近系统性阈值, 阈值任意勿过度解读)"
    caveats = [
        f"轴 vs 桶已分解(嵌套 axis:label 哑变量, #218): ΔR²_axis={delta_r2_axis:.4f}"
        f"(哪个轴在起作用) + ΔR²_bucket={delta_r2_bucket:.4f}(轴内部哪个桶); "
        f"加权 ΔR²_axis_w={delta_r2_axis_w:.4f} + ΔR²_bucket_w={delta_r2_bucket_w:.4f}",
        f"异方差: 桶样本 n 从 60 到 500+ 不等, 等权 OLS 会被小桶噪声虚抬; "
        f"加权(n)对照 ΔR²_w={delta_r2_w:.4f}, 两者差 {spread:.4f}",
        "持有期单点: 仅 h=20 规范持有期; bucket 级 IR 丢日频信息 → 可能低估环境效应",
    ]
    return {"n_rows": int(len(df)), "r2_factor": round(r2_factor, 4),
            "r2_axis": round(r2_axis, 4), "r2_full": round(r2_full, 4),
            "r2_full_adj": round(adj_full, 4),
            "delta_r2": round(delta_r2, 4),
            "delta_r2_axis": round(delta_r2_axis, 4),
            "delta_r2_bucket": round(delta_r2_bucket, 4),
            "delta_r2_w": round(delta_r2_w, 4),
            "delta_r2_axis_w": round(delta_r2_axis_w, 4),
            "delta_r2_bucket_w": round(delta_r2_bucket_w, 4),
            "delta_r2_spread": round(spread, 4), "bucket_ref": bucket_ref,
            "bucket_coef": bucket_coef, "verdict": verdict, "caveats": caveats}


# ── 渲染报告 ────────────────────────────────────────────────────────────────
def _render_md(data: dict, panel_res: dict | None) -> str:
    from src.agent import regime_invariance as ri
    lines = ["# 全因子环境分解 (L1 描述层全铺)", ""]
    lines.append(f"> spec §12 P5 · 持有期 h={CANONICAL_HORIZON} · 逐因子 4 干预轴 NW-t 分解。")
    lines.append("> record-only 描述层, 不 gate 任何东西(干预须走 L3 六关审判)。")
    lines.append("> ⚠ `none(数据不足)` = 有效 regime < 2 ⇒ 该轴**没测成**（`analyze()` 兜底写 `none`），"
                 "⛔ 不是「测过且无信号」（判据：`verdict_basis == 'insufficient_regimes'`）。")
    lines.append("")
    fs = data.get("factors", [])
    lines.append("| 因子 | 方向 | 机制 | n | 全样本NWt | trend | drawdown | volatility | breadth | 最差轴 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for f in fs:
        axes = f.get("axes", {})
        if f.get("error"):
            lines.append(f"| {f['factor']} | {f['direction']} | {f.get('mechanism_family','')} | "
                         f"— | — | — | — | — | — | **{f['error']}** |")
            continue
        def _cell(a):
            """⭐ 2026-10-17：`none` 里那 6 格是【有效 regime<2 的兜底】⇒ 必须在人读的面上分开
            （`verdict_basis` 由 `regime_invariance.analyze()` 落盘；⛔ 不改判决值）。"""
            rec = axes.get(a)
            if not isinstance(rec, dict):
                return '—'
            vv = rec.get('verdict')
            if vv is not None and rec.get('verdict_basis') == 'insufficient_regimes':
                return f"{vv}(数据不足)"
            return vv
        v = {a: _cell(a) for a in ri.ENV_AXES}
        worst = _worst_axis(axes)
        nwt = f.get("overall_nw_t")
        nwt_s = f"{nwt:+.2f}" if isinstance(nwt, (int, float)) else "—"
        lines.append(f"| {f['factor']} | {f['direction']} | {f.get('mechanism_family','')} | "
                     f"{f.get('n_rows',0)} | {nwt_s} | {v['trend']} | {v['drawdown']} | "
                     f"{v['volatility']} | {v['breadth']} | **{worst}** |")
    lines.append("")
    if panel_res:
        lines.append("## 面板回归 (跨因子 regime 效应普适性)")
        lines.append("")
        lines.append(f"- 面板行数: {panel_res.get('n_rows')} (剔除 n<{MIN_BUCKET_N} 桶)")
        lines.append(f"- R²(仅因子身份): {panel_res.get('r2_factor')} · "
                     f"R²(+轴+桶): {panel_res.get('r2_full')} · "
                     f"**ΔR²(环境增量解释力): {panel_res.get('delta_r2')}**")
        dw = panel_res.get("delta_r2_w")
        if dw is not None:
            lines.append(f"- 加权(n)对照: **ΔR²_w = {dw}**"
                         f"(与等权差 {panel_res.get('delta_r2_spread')}); 以 ΔR²_w 为准判档")
        dax, dbk = panel_res.get("delta_r2_axis_w"), panel_res.get("delta_r2_bucket_w")
        if dax is not None and dbk is not None:
            lines.append(f"- 分解(加权): **ΔR²_axis = {dax}**(哪个轴在起作用) + "
                         f"**ΔR²_bucket = {dbk}**(轴内部哪个桶); 等权 "
                         f"{panel_res.get('delta_r2_axis')} + {panel_res.get('delta_r2_bucket')}")
        lines.append(f"- 结论: **{panel_res.get('verdict')}**")
        lines.append(f"- 桶系数(相对参考桶 `{panel_res.get('bucket_ref')}`):")
        for b in panel_res.get("bucket_coef", []):
            lines.append(f"  - {b['label']}: {b['coef']:+.4f} (se={b['se']:.4f})")
        for c in panel_res.get("caveats", []):
            lines.append(f"- ⚠ {c}")
        lines.append("")
    # 数据气候 + NWt 口径注记(不 gate, 诚实标注)
    lines.append("## 注记(数据气候 + NWt 口径)")
    lines.append("")
    short = [f["factor"] for f in data.get("factors", []) if f.get("n_rows", 0) < 2000]
    if short:
        lines.append(f"- **数据气候**: {', '.join(short)} 史短(n<2000, 10 年回补只落部分), "
                     f"早期 regime 桶贡献不足; 面板已按桶 n<{MIN_BUCKET_N} 剔除, 但覆盖不均仍影响桶系数。")
    lines.append("- **NWt 负值三重含义**: 高换手因子(ret/rel_ret/turnover_avg/vol_ratio)的负全样本 NWt "
                 "可能是净超额口径下成本拖累(毛 α 非零), 非「无溢价」; 若 FACTOR_DIRECTION 标反, "
                 "负值实为「方向反了」而非「死」。负 NWt ≠ 已死, 须逐因子拆这三重。")
    return "\n".join(lines)


# ── P6 唯一增量: secular 水平位移检测(record-only, 描述层) ──────────────────
def _secular_verdict(peak: float, cur: float) -> str:
    """长期窗均值 alpha 的 secular 分档(峰值 vs 当前)。

    长期窗(500d)均值把年尺度 regime 震荡平滑掉, 剩下的就是「secular 重定价」轨迹。
    先判死(峰值≤0 = 从未有 alpha; 当前≤0 = 已死转负), 再对「活」因子用衰减因子分档。
    阈值是启发式标签, 勿过度解读(同 P5-C 贴边阈值口径)。"""
    if peak <= 0:
        return "从未有 alpha(峰值≤0, 死)"
    if cur <= 0:
        return "已死(当前转负)"
    decay = cur / peak
    if decay >= 0.6:
        return "稳定(无显著 secular 衰减)"
    if decay >= 0.3:
        return "部分衰减(secular 水平下移 40~70%)"
    return "重定价候选(secular 水平下移 >70%, 不可逆)"


def _block_bootstrap_decay(y: np.ndarray, window: int, min_periods: int,
                           block: int = 20, n_boot: int = 200, seed: int = 42) -> dict:
    """衰减因子 decay=cur/peak 的 block bootstrap CI(#218: secular 的峰值/当前/衰减
    全是点估计, 无 CI)。块长=持有期 h=20 保留日频序列自相关; 重抽日频 y → 重算 rolling
    均值轨迹 → 每个 bootstrap 得 decay_b, 取 5/95 分位。用 pandas rolling 对齐原口径
    (min_periods 变窗)。返回 {decay_ci:[lo,hi], n_boot}; 样本不足或 peak≤0/cur≤0 返回 {}。"""
    rng = np.random.default_rng(seed)
    n = len(y)
    if n <= window:
        return {}
    n_blocks = int(np.ceil(n / block))
    decays = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        pos = 0
        for _ in range(n_blocks):
            start = int(rng.integers(0, n - block + 1))
            take = min(block, n - pos)
            idx[pos:pos + take] = np.arange(start, start + take)
            pos += take
            if pos >= n:
                break
        roll_b = pd.Series(y[idx]).rolling(window, min_periods=min_periods).mean().dropna()
        if len(roll_b) == 0:
            decays[b] = np.nan
            continue
        peak_b, cur_b = float(roll_b.max()), float(roll_b.iloc[-1])
        decays[b] = (cur_b / peak_b) if (peak_b > 0 and cur_b > 0) else np.nan
    decays = decays[~np.isnan(decays)]
    if len(decays) < 20:
        return {}
    return {"decay_ci": [round(float(np.percentile(decays, 5)), 3),
                         round(float(np.percentile(decays, 95)), 3)],
            "n_boot": int(len(decays))}


def secular(factors=None, window: int = 500, min_periods: int = 250) -> dict:
    """逐因子长期窗均值 alpha 轨迹 + 衰减因子, 显式区分「secular 重定价(不可逆)」
    vs「regime 震荡(可逆)」。record-only: 只读 npz 缓存, 不写任何表、不 gate。

    补 gate5(横截面跨桶 sign-flip) 与 deadzone(当前 OOS sharpe vs 经济 floor) 都没
    显式回答的问题: 「这个因子的 alpha 是临时弱(regime 可逆) 还是永久死(secular 重定价)」。
    spec §16.4 ([[finagent-constraint-p5]] P6 天敌层深挖定案)。
    """
    from src.agent import constraint_judge as cj
    from src.agent import factor_library as fl
    factors = factors or list(fl.FACTORS)
    rows = []
    for factor in factors:
        direction = fl.factor_direction(factor)
        try:
            r, _market = cj._load_daily(factor, direction, CANONICAL_HORIZON)
        except Exception:
            continue
        if r is None or len(r) < window:
            continue
        y = r["excess_net"].to_numpy(dtype=float)
        dates = pd.to_datetime(r["date"])
        roll = pd.Series(y, index=dates).rolling(window, min_periods=min_periods).mean()
        peak = float(roll.max())
        cur = float(roll.iloc[-1])
        decay = (cur / peak) if (peak > 0 and cur > 0) else None
        ci = _block_bootstrap_decay(y, window, min_periods)
        decay_ci = ci.get("decay_ci")
        # CI 跨 0.3 / 0.6 分档阈值 → 衰减分档不确定, 标边界(#218)
        boundary = (decay_ci is not None and decay is not None and
                    ((decay_ci[0] < 0.3 <= decay_ci[1]) or (decay_ci[0] < 0.6 <= decay_ci[1])))
        rows.append({
            "factor": factor, "direction": direction, "n": len(y),
            "peak_alpha": peak, "current_alpha": cur, "decay_factor": decay,
            "decay_ci": decay_ci, "boundary": boundary,
            "oscillation": float(roll.std()), "verdict": _secular_verdict(peak, cur),
        })
    # 活因子(当前>0)在前按衰减因子升序(重定价最重在前), 死因子(当前≤0)殿后
    rows.sort(key=lambda d: (0 if (d["current_alpha"] or 0) > 0 else 1,
                             d["decay_factor"] if d["decay_factor"] is not None else 999))
    return {"window": window, "factors": rows}


def _render_secular(data: dict) -> str:
    lines = ["# 全因子 secular 水平位移检测 (P6 唯一增量, record-only)", "",
             f"> 长期窗 {data['window']}d 均值 alpha(20d 前向超额收益) · 衰减因子 = 当前/峰值。",
             "> 长期窗把年尺度 regime 震荡平滑掉, 剩下「secular 重定价」轨迹 —— 区分「临时弱(regime 可逆) vs 永久死(secular 不可逆)」。",
             "> 震荡 = 长期窗均值自身的 std(年尺度波动幅度), 越大越像 regime 震荡器。", "",
             "| 因子 | 方向 | n | 峰值α | 当前α | 衰减因子 | 衰减CI(5-95%) | 震荡 | 判定 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for d in data["factors"]:
        dec = f"{d['decay_factor']:.2f}" if d["decay_factor"] is not None else "—"
        ci = d.get("decay_ci")
        ci_s = f"{ci[0]:.2f}~{ci[1]:.2f}" if ci else "—"
        bnd = " ⚠" if d.get("boundary") else ""
        lines.append(f"| {d['factor']} | {d['direction']} | {d['n']} "
                     f"| {d['peak_alpha']*100:.2f}% | {d['current_alpha']*100:.2f}% "
                     f"| {dec} | {ci_s} | {d['oscillation']*100:.2f}% | {d['verdict']}{bnd} |")
    lines += ["", "> ⚠ 峰值α在 2016-17 的因子, 衰减可能含早期数据质量/幸存者偏差成分"
              "([[finagent-dragon-tiger-seat-gap-fix]] / [[finagent-survivorship-bse-backfill]]),"
              " 不必然是真实 alpha 死亡 —— 此表只做「临时弱 vs 永久死」的候选分层, 不判死。",
              "> 衰减CI = block bootstrap(块长=持有期 20d, 200 次)对 decay 的 5-95 分位; "
              "⚠ = CI 跨 0.3/0.6 分档阈值, 衰减分档不确定(secular 点估计不够稳, 勿据单点下「重定价」判决)。"]
    return "\n".join(lines)


# ── 自检 ────────────────────────────────────────────────────────────────────
def _self_test() -> None:
    from src.agent import regime_invariance as ri

    # ① 单因子环境分解(dt_inst_net 有缓存, 快): 4 轴齐全, 每轴有 verdict
    rec = env_map_one("dt_inst_net")
    assert not rec["error"], f"dt_inst_net 环境分解应无错, 得 {rec['error']}"
    assert set(rec["axes"]) == set(ri.ENV_AXES), f"4 轴应齐全, 得 {list(rec['axes'])}"
    for a in ri.ENV_AXES:
        assert rec["axes"][a]["verdict"] in ri.VERDICT_LABEL, f"轴 {a} verdict 非法"
    assert isinstance(rec["overall_nw_t"], float)
    print(f"① dt_inst_net 环境分解: n={rec['n_rows']} 4轴={list(rec['axes'])} "
          f"全样本NWt={rec['overall_nw_t']:+.2f}", flush=True)

    # ② 方向单一事实源(factor_library)覆盖全部因子库 —— 确保「以后的因子」漏登记方向会被这里抓出
    from src.agent import factor_library as fl
    missing = fl.check_direction_complete()
    assert not missing, f"方向单一事实源漏因子(新增因子须在 FACTOR_DIRECTION 登记): {missing}"
    print(f"② 方向单一事实源覆盖 {len(fl.FACTORS)} 因子(无遗漏)", flush=True)

    # ③ 面板回归(合成): 构造 3 因子 × 2 轴 × 2 桶, bucket 强效应 → ΔR² 应大
    synth = []
    for fi, (fac, base) in enumerate([("A", 0.0), ("B", 0.5), ("C", 1.0)]):
        for ax, axeff in [("trend", 0.0), ("volatility", 0.1)]:
            for lab, labeff in [("低", 0.0), ("高", 2.0)]:
                synth.append({"factor": fac, "axes": {ax: {"per_regime": [
                    {"label": lab, "n": 200, "mean": 0.0, "ir": base + axeff + labeff,
                     "nw_t": 1.0, "insufficient_data": False}]}}})
    pres = panel(synth)
    assert pres["n_rows"] == 12, f"合成面板应有 12 行, 得 {pres['n_rows']}"
    assert pres["delta_r2"] >= 0.10, f"合成 bucket 强效应应判 ΔR² 大, 得 {pres['delta_r2']}"
    print(f"③ 合成面板: n={pres['n_rows']} R²_factor={pres['r2_factor']} "
          f"R²_full={pres['r2_full']} ΔR²={pres['delta_r2']} → {pres['verdict']}", flush=True)

    # ④ secular 水平位移检测(反例锚): dt_inst_net 应为重定价候选(decay<0.3), size 应为活(非已死)
    sec = secular(["dt_inst_net", "size"])
    by = {d["factor"]: d for d in sec["factors"]}
    assert by["dt_inst_net"]["verdict"].startswith("重定价候选"), \
        f"dt_inst_net 应判重定价候选, 得 {by['dt_inst_net']['verdict']}"
    assert by["size"]["current_alpha"] > 0, "size 应为活因子(当前 alpha>0)"
    print(f"④ secular 检测: dt_inst_net decay={by['dt_inst_net']['decay_factor']:.2f} "
          f"→{by['dt_inst_net']['verdict']} / size 活(当前 {by['size']['current_alpha']*100:.2f}%)", flush=True)

    print("\n✅ factor_env_map 自检 4 项全过(单因子分解 / 方向表覆盖 / 合成面板 / secular 反例锚)", flush=True)


def write_md(data: dict, panel_res: dict | None = None) -> int:
    """把 `data`（JSON 结构）渲染并写入 `MD_PATH`；返回写入的因子条数。

    ⭐ 从 `run()` 里抽出来，使 `md` 子命令能**只从缓存 JSON 重建** .md（账本 `N5`）。
    `panel_res=None` 时现算面板（读缓存，便宜），与 `run()` 口径一致。
    """
    fs = data.get("factors", [])
    if panel_res is None:
        panel_res = panel(fs)
    md = _render_md(data, panel_res)
    os.makedirs(os.path.dirname(MD_PATH) or ".", exist_ok=True)
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(md)
    return len(fs)


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        _self_test()
    elif cmd == "run":
        data = run()
        n = write_md(data, panel(data.get("factors", [])))
        print(f"报告 → {MD_PATH}  [{n} 因子]", flush=True)
    elif cmd == "md":
        # ⭐ 只读缓存重建 .md —— ⛔ 不调 run()、⛔ 不重算任何因子（账本 `N5`）。
        data = _load_json()
        fs = data.get("factors", [])
        if not fs:
            print(f"⚠ {JSON_PATH} 无因子记录 ⇒ 先跑 `run`", flush=True)
            return
        n = write_md(data)
        print(f"报告(从缓存重建, ⛔ 未重算因子) → {MD_PATH}  [{n} 因子]", flush=True)
    elif cmd == "panel":
        data = _load_json()
        pres = panel(data.get("factors", []))
        print(json.dumps(pres, ensure_ascii=False, indent=2), flush=True)
    elif cmd == "secular":
        data = secular()
        md = _render_secular(data)
        with open(SECULAR_MD_PATH, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"报告 → {SECULAR_MD_PATH}", flush=True)
        print(md, flush=True)
    else:
        print("unknown cmd: selftest|run|md|panel|secular", flush=True)


if __name__ == "__main__":
    main()
