"""LLM 研究员 — 提出可证伪的因子假设(单因子或组合) → 回测 → 落库 → 人审。

角色翻转: LLM 不再是「对既定信号写叙事」, 而是「提出可回测的因子假设」。
推理(LLM)与执行(回测器)彻底解耦, 只有回测过关且人点头的因子才进信号管线(Phase 2)。

护栏:
  - 原子级黑名单: 只禁「已测死的 (因子×参数×方向×持有期) 组合」, 不禁因子概念本身。
    已证伪结论(次日方向题面)以自然语言喂给 LLM, 并硬性要求 horizon>=3。
  - 假设 schema 校验: LLM 输出引用不存在的因子/越界参数 → 拒绝该条, 不整批崩溃。
  - 拒绝原因回喂: 人审拒绝时填 reason, 下次 propose 时作为历史喂回 LLM。
  - 五字段语义卡片(AlphaSchema 借鉴): LLM 先填 semantic{event/context/qualities/direction/output}
    声明「赌什么经济现象」, 再写 factor/params 实现; 人审拿 event 对照实现, 防「为代码编理由」。

Phase 2 组合护栏:
  - 权重 ∈ {-1,0,+1}(等权/差分/排除), 禁任意实数权重(连续权重=纯过拟合)。
  - 相关矩阵喂 LLM: 高相关因子对=同一信号数两次, 引导 LLM 提正交组合。
  - available_since 喂 LLM: 组合覆盖 = max(分量), 避免静默截断。
  - 多重检验: 回测输出 p_value_permuted(置换)+ 子区间稳定性 + vs_best_single 增量,
    报告披露累计尝试数 N_total(全局 Bonferroni 校正)。

CLI:
  python -m src.agent.factor_researcher --propose 3              # 提 3 条假设并回测落库
  python -m src.agent.factor_researcher --report [all|pending|rejected|approved]
  python -m src.agent.factor_researcher --approve ID --logic 4   # 人审通过(逻辑一致性 1-5)
  python -m src.agent.factor_researcher --reject ID -r '原因' --logic 1
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Iterable

import pandas as pd

sys.path.insert(0, ".")

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester, DB as MARKET_DB
from src.research.inputs import (
    required_columns_for_factor,
    required_columns_for_spec,
)

DB = MARKET_DB  # factor_hypotheses 表建在 market_data.db(与研究数据同库)

# 新颖性筛查只在 **1/5 交易日** 的子样本面板上算相关（R0b：全量面板每晚 MEMCAP_ABORT）。
# ⚠ 子样本只用于相关级冗余排序（`_screening`），⛔ 不参与任何判决；判决走逐条全量回测。
SCREEN_SAMPLE_EVERY = 5
# 喂 LLM 的「高相关因子对」只是 prompt 里的冗余提示（⛔ 不是闸门）：在 1/5 面板上
# 再按行取 1/5 ⇒ 61 因子矩阵从 1.16GB 降到 ~0.23GB，避免筛查阶段撞 3000MB。
PROMPT_CORR_STRIDE = 5

# 新颖性闸门: 新因子与任一已试/默认因子 |r| 达此阈值 → 判冗余(近重复), 拦截。
# AAR「多样性收敛」教训: 同族变体(如 ret 换 horizon)会被这个阈值抓出来。
NOVELTY_CORR_THRESHOLD = 0.95

# ── 已证伪结论(原子级黑名单的自然语言版, 喂给 LLM) ──────────────────────────
DEAD_CONCLUSIONS = """已证伪结论(勿重提这些「次日方向」题面):
1. 次日方向预测(持有期=1天)四种题面全死: 绝对方向 / 超额方向 / 横截面rank / 分钟, 均 AUC≈0.5。
2. 涨停次日不追: 一字板(隔夜+5.9%但买不进)/换手板/连板高度/封板时间, 次日开买收盘全负。
3. 龙虎榜: 净买入占比>=10%反而-0.26%(胜率39%); 机构>游资但扣摩擦后不剩; 跟榜净买负期望。
4. 估值价值因子(PE/PB/PS/PCF): 加入模型不增signal。
结论: 「预测次日谁涨」在A股 T+1+涨跌停制度下不可行。请只提多日(horizon>=3)横截面因子,
测的是「多日内的相对强弱/反转/量能异动」, 不是次日方向。"""

# horizon 硬约束: 次日方向已证伪
MIN_HORIZON = 3


# ── DB 表 ────────────────────────────────────────────────────────────────────
SCHEMA = """
CREATE TABLE IF NOT EXISTS factor_hypotheses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    factor TEXT NOT NULL,          -- 单因子名, 组合时存 'composite'
    params TEXT NOT NULL,          -- JSON
    direction TEXT NOT NULL,       -- high / low
    selection REAL NOT NULL,       -- 0~1 选股比例
    horizon_days INTEGER NOT NULL,
    rationale TEXT,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending/approved/rejected
    reject_reason TEXT,
    metrics TEXT,                  -- JSON 回测指标
    components TEXT,               -- JSON 组合分量(单因子为 NULL)
    semantic TEXT,                 -- JSON 五字段语义卡片(event/context/qualities/direction/output)
    logic_score INTEGER,           -- 人审逻辑一致性评分 1~5
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
"""


def _migrate(c):
    """为老库补列(幂等)。"""
    cols = {r[1] for r in c.execute("PRAGMA table_info(factor_hypotheses)").fetchall()}
    if "components" not in cols:
        c.execute("ALTER TABLE factor_hypotheses ADD COLUMN components TEXT")
    if "logic_score" not in cols:
        c.execute("ALTER TABLE factor_hypotheses ADD COLUMN logic_score INTEGER")
    if "semantic" not in cols:
        c.execute("ALTER TABLE factor_hypotheses ADD COLUMN semantic TEXT")
    c.commit()


def _init_db():
    c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
    c.execute(SCHEMA)
    _migrate(c)
    c.close()


# ── 假设 schema 校验 ────────────────────────────────────────────────────────

_SEL_MAP = {"top_decile": 0.10, "bottom_decile": 0.10, "decile": 0.10,
            "top_quintile": 0.20, "bottom_quintile": 0.20, "quintile": 0.20,
            "top_quartile": 0.25, "bottom_quartile": 0.25, "quartile": 0.25}


def _check_params(factor: str, params: dict | None) -> str:
    """校验某因子的参数合法, 返回 '' 表示通过。"""
    for k, spec in fl.FACTORS[factor]["params"].items():
        if params and k in params:
            v = params[k]
            if spec["type"] == "int":
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    return f"参数 {k}={v} 非整数"
                if not (spec["min"] <= v <= spec["max"]):
                    return f"参数 {k}={v} 超出 [{spec['min']},{spec['max']}]"
    return ""


def _check_common(h: dict) -> tuple[bool, str]:
    """direction / horizon / selection 公共校验 + 规范化写回。"""
    if h.get("direction") not in ("high", "low"):
        return False, f"方向 {h.get('direction')} 非法(应 high/low)"
    try:
        hd = int(float(h.get("horizon_days", 0)))
    except (TypeError, ValueError):
        return False, f"持有期 {h.get('horizon_days')} 非数字"
    if hd < MIN_HORIZON:
        return False, f"持有期 {hd} < {MIN_HORIZON}(次日方向已证伪, 禁 horizon<{MIN_HORIZON})"
    sel_raw = h.get("selection", 0.10)
    if isinstance(sel_raw, str):
        sel_raw = _SEL_MAP.get(sel_raw.strip().lower(), sel_raw)
    try:
        sel = float(sel_raw)
    except (TypeError, ValueError):
        return False, f"选股比例 {h.get('selection')} 非数字(应 0.01~0.5 的比例, 如 0.10)"
    if not (0.01 <= sel <= 0.5):
        return False, f"选股比例 {sel} 超出 [0.01,0.5]"
    h["horizon_days"] = hd
    h["selection"] = sel
    return True, ""


# 五字段语义卡片(AlphaSchema 借鉴): 把「赌什么经济现象」从「怎么实现」解耦。
# LLM 先填这张卡片(事前预注册), 再写 factor/params 实现。event 是核心纪律字段:
# 逼 LLM 在写代码前用一句话声明经济主张, 人审时据此核对「实现是否真的实现了 event」。
_SEMANTIC_DIRECTION = {
    "continuation": "continuation", "延续": "continuation",
    "reversal": "reversal", "反转": "reversal",
    "other": "other", "其他": "other",
}


def _validate_semantic(h: dict) -> tuple[bool, str]:
    """校验语义卡片存在且核心字段合法, 规范化写回 h['semantic']。"""
    sem = h.get("semantic")
    if not isinstance(sem, dict):
        return False, "缺 semantic 五字段语义卡片(先声明经济现象再写因子, 见 prompt)"
    event = (sem.get("event") or "").strip()
    if not event:
        return False, "semantic.event 为空(必须用一句话声明「观察什么现象」)"
    d_canon = _SEMANTIC_DIRECTION.get((sem.get("direction") or "").strip().lower())
    if d_canon is None:
        return False, (f"semantic.direction {sem.get('direction')!r} 非法"
                       f"(应 continuation/延续, reversal/反转, other/其他 之一)")
    h["semantic"] = {
        "event": event,
        "context": (sem.get("context") or "").strip(),
        "qualities": (sem.get("qualities") or "").strip(),
        "direction": d_canon,
        "output": (sem.get("output") or "").strip(),
    }
    return True, ""


def validate(h: dict) -> tuple[bool, str]:
    """校验一条假设(单因子或组合)合法。合法则规范化写回 h。"""
    ok, err = _validate_semantic(h)
    if not ok:
        return False, err
    if h.get("components"):
        return _validate_composite(h)
    return _validate_single(h)


def _validate_single(h: dict) -> tuple[bool, str]:
    if "factor" not in h or h["factor"] not in fl.FACTORS:
        return False, f"未知因子 {h.get('factor')}"
    err = _check_params(h["factor"], h.get("params"))
    if err:
        return False, err
    return _check_common(h)


def _validate_composite(h: dict) -> tuple[bool, str]:
    comps = h["components"]
    if not isinstance(comps, list) or len(comps) < 2:
        return False, "组合 components 至少 2 个分量"
    norm_comps, norm_w, nz = [], [], 0
    for comp in comps:
        if not isinstance(comp, dict) or comp.get("factor") not in fl.FACTORS:
            return False, f"未知分量因子 {comp.get('factor') if isinstance(comp, dict) else comp}"
        err = _check_params(comp["factor"], comp.get("params"))
        if err:
            return False, err
        # weight 写在每个 component 内(与 prompt 示例一致); 严格 {-1,0,1}, 不静默截断浮点
        raw_w = comp.get("weight", 1)
        try:
            wv = float(raw_w)
        except (TypeError, ValueError):
            return False, f"权重 {raw_w} 非数字"
        if wv not in (-1.0, 0.0, 1.0):
            return False, f"权重 {raw_w} 不在 {{-1,0,1}}"
        w = int(wv)
        norm_comps.append({"factor": comp["factor"], "params": comp.get("params") or {}})
        norm_w.append(w)
        if w != 0:
            nz += 1
    if nz < 2:
        return False, "至少 2 个非零权重分量(否则退化为单因子, 直接提单因子即可)"
    h["components"] = norm_comps
    h["weights"] = norm_w
    return _check_common(h)


# ── 作弊审计 + 多样性闸门(AAR A1/A4) ─────────────────────────────────────────

def _series_corr(a, b) -> float:
    """两因子序列的 Pearson 相关(对齐 index, 丢 NaN)。样本不足/无方差返回 0。"""
    x = pd.concat([a, b], axis=1).dropna()
    if len(x) < 100:
        return 0.0
    c1, c2 = x.iloc[:, 0], x.iloc[:, 1]
    if c1.std() == 0 or c2.std() == 0:
        return 0.0
    return float(c1.corr(c2))


def _load_past(c) -> list[dict]:
    """历史假设(供作弊审计 + 新颖性检验)。"""
    try:
        rows = c.execute(
            "SELECT id,name,factor,params,components,direction,horizon_days,status "
            "FROM factor_hypotheses ORDER BY id").fetchall()
    except Exception:
        return []
    out = []
    for rid, name, f, p, comp, d, hd, st in rows:
        try:
            pp = json.loads(p or "{}")
        except Exception:
            pp = {}
        try:
            cc = json.loads(comp) if comp else None
        except Exception:
            cc = None
        # ⚠⚠ 2026-11-05 修（**盘上形状 vs 内存合同**，实测非推想）：
        #   **落盘**形状是 `{"components": [{factor,params}…], "weights": […]}` ——
        #   见写入侧 `:615-616` 与 `:725-726` 的 `json.dumps({"components": …, "weights": …})`；
        #   而**内存合同**是 `list[dict]`（`backtest_composite` / `composite_series` 的形参）
        #   ⇒ 旧代码把整列原样交给 `_screening`，那边 `for x in p_["components"]` 迭代的是
        #   **dict 的键（str）** ⇒ `x["factor"]` 抛 `TypeError: string indices must be integers`。
        #   ⭐ 实测：`logs/factor_researcher.log` 里同类 TypeError **5 次**（10-28、10-29?、11-03、11-04…），
        #   而 rc=0 的日子**也有一半** ⇒ 它只在「本轮提出的是**组合**假设」时才走到那段
        #   （`_screening:287` 的 `if h.get("components")` 守卫）⇒ 约半数运行整批崩。
        #   ✅ 在**加载器**里解包一次（⛔ 不在 `_screening` 里改：那里是内存合同的消费者，
        #     让它兼容两种形状 = 把落盘形状的债扩散到每个消费者，准则 17）。
        raw_cc = cc
        if isinstance(cc, dict):
            cc = cc.get("components")     # ⚠ 键缺失时这里仍是 None —— 下面那支必须接住它
        if cc is not None and not (isinstance(cc, list) and all(isinstance(x, dict) for x in cc)):
            cc = None
        if cc is None and raw_cc is not None:
            # 列里**有内容**却拿不出 `list[dict]` ⇒ 形状不认识 ⇒ 当作「没有组合分量」，⛔ 不猜；
            # 但**不静默**（本仓原则：静默放行 = 无闸门）。⚠「dict 但缺 components 键」也走这里 ——
            # 那正是把「认不出」写成「本来就没有」的那条静默通路（本条第一次写漏过它，测试抓到）。
            print("  ⚠ [load_past] id=%s 的 components 形状不认识(%s) ⇒ 按无分量处理"
                  % (rid, type(raw_cc).__name__), flush=True)
        out.append({"id": rid, "name": name, "factor": f, "params": pp,
                    "components": cc, "direction": d, "horizon": hd, "status": st})
    return out


class _LazyDefaultFactors:
    """可重复迭代的「默认因子」提供器（R0b 内存优化）。

    旧实现 `bt.default_factor_frame()` 把 61 个因子一次性算成一张
    2.38M 行 × 61 列 ≈ 1.16GB 的帧，并且**在筛查/判决回测期间常驻**。
    `_screening` 只做逐对相关 ⇒ 这里按需算一个、比完即弃。数值与
    `fl.compute_all_factors(panel)` 逐列相同（同一个 `compute_factor` 调用），
    ⛔ 不改任何阈值/判定分支。

    ⚠ `.items()` 每次返回**新的**迭代器（`_screening` 每条假设都会重新迭代）。
    """

    def __init__(self, bt):
        self._bt = bt

    def items(self):
        # F-minor：恢复旧 `default_factor_frame()` 的 try/except 降级 —— 面板建不出
        # 或某个因子算不出时，筛查照常进行（跳过该因子），⛔ 不让整批 run() 崩。
        try:
            df = self._bt._data()["df"]
        except Exception:
            return
        for name in fl.FACTORS:
            params = {k: spec.get("default")
                      for k, spec in fl.FACTORS[name]["params"].items()}
            try:
                yield name, fl.compute_factor(df, name, params)
            except Exception:
                continue


class _LazyPastSeries:
    """可重复迭代的历史因子序列（R0b 内存优化）。

    旧实现把每个历史单因子的整条 Series 都放进 list（1/5 子样本下面板 × 29 条
    ≈ 550MB，且在判决回测期间常驻）。`_screening` 只做**逐对**相关 ⇒ 按需算一条、
    用完即弃。数值/阈值/顺序与原 list 完全一致（同一个 `factor_series` 调用）。
    ⚠ 必须在 `__iter__` 里现算（不是生成器实例）：`_screening` 每条假设都会重新迭代。
    """

    def __init__(self, bt, past: list[dict]):
        self._bt = bt
        self._past = past

    def __iter__(self):
        for p_ in self._past:
            if p_["factor"] == "composite":
                continue
            try:
                yield p_, self._bt.factor_series(p_["factor"], p_["params"])
            except Exception:
                continue


def _screening(bt, h: dict, past: list[dict], default_fdf,
               past_series: Iterable[tuple[dict, pd.Series]],
               batch: list[dict] | None = None) -> tuple[bool, str]:
    """回测前拦截 AAR 式的 gaming 与近重复。返回 (ok, reason)。

    ⚠ `batch`（2026-09-26 加，账本 `#114`）：**本批已产出的假设**。
    ⭐ 加它的原因：组合分支原来**只与 `past`（历史库）比、不与本批比**
    ⇒ ⚠ **同一次运行里提两遍同一个组合，两边都过** ⇒ 批内重复检测缺失。
    ⛔ 传 `None` = 与旧行为一致（只为兼容，实际调用方总会传）。

    结构级作弊:
      - 重复提交: 同因子+同参+同方向+同持有期已存在
      - horizon cherry-pick: 同因子+同参+同方向, 仅换持有期(翻 horizon 赌运气)
      - 方向翻转救活: 同因子+同参, 反方向(high 失败改 low)
      - 组合重提: 相同分量集合已存在
    相关级多样性:
      - 新单因子与任一默认因子或历史单因子 |r| >= NOVELTY_CORR_THRESHOLD → 冗余
    """
    hd = h.get("horizon_days", 0)
    d = h.get("direction", "high")

    if h.get("components"):
        # 排序键用 JSON 规范化字符串: 原 sorted() 直接比 (factor, params_dict) 元组,
        # 当两个分量同因子名、不同 params(如 ret{days:5} + ret{days:20}) 时, 元组第二元素
        # 是 dict, dict<dict 抛 TypeError, 整批 run() 崩溃(调用方 :557 无 try/except)。
        # json.dumps(sort_keys=True) 给出可比较的规范字符串, 且 default=str 兜任意值。
        _key = lambda t: json.dumps(t, sort_keys=True, default=str)
        sig = sorted(((x["factor"], (x.get("params") or {})) for x in h["components"]), key=_key)
        for p_ in past:
            if not p_["components"]:
                continue
            psig = sorted(((x["factor"], (x.get("params") or {})) for x in p_["components"]), key=_key)
            if sig == psig:
                return False, f"组合分量与已试 [{p_['id']}] {p_['name']} 相同(换权重不换分量=同一信号)"
        # ★ #114（2026-09-26）：**批内去重** —— ⓵ 原来只比 `past`（历史库），
        #   ⚠ **同一次运行里提两遍同一个组合，两边都过**（批内重复不被拦）。
        for p_ in (batch or []):
            if not p_.get("components"):
                continue
            psig = sorted(((x["factor"], (x.get("params") or {})) for x in p_["components"]), key=_key)
            if sig == psig:
                return False, (f"组合分量与本批已产出 [{p_.get('name')}] 相同"
                               f"(同一次运行内重复提交)")
        # ★★ #114（2026-09-26 · **另一半**）：**组合现在也过相关级闸门**。
        #   ⚠ 我上一轮在这里写的是「缺『组合取值序列』入口 ⇒ 只能出声」——
        #   ⭐ **那个判断是错的**：`factor_library.compute_composite` 就是那个入口
        #     （`backtest_composite` 的 `:18` 一直在用），⚠ 而我当时**按猜的名字** grep
        #     （`composite_series` / `combo_series`）得零命中就当了「没有」。
        #   ⇒ 现在走与单因子分支**同一段**判据：算组合序列 → 与默认因子 / 历史序列比 |r|。
        try:
            cv = bt.composite_series(h["components"], h.get("weights") or [])
        except Exception as _e:
            # ⚠ **算不出来时仍然不静默**（本仓原则：静默放行 = 无闸门）。
            print("  ⚠ [combo_novelty_gate=skipped] 组合序列算不出(%s: %s) ⇒ "
                  "**相关级闸门本次未生效**（见账本 #114）"
                  % (type(_e).__name__, str(_e)[:60]), flush=True)
            return True, ""
        for name, other in default_fdf.items():
            r = _series_corr(cv, other)
            if abs(r) >= NOVELTY_CORR_THRESHOLD:
                return False, (f"组合与默认因子 {name} 高度相关 r={r:.2f}"
                               f"(>= {NOVELTY_CORR_THRESHOLD}), 冗余")
        for p_, pv in past_series:
            if p_["factor"] == "composite":
                continue
            r = _series_corr(cv, pv)
            if abs(r) >= NOVELTY_CORR_THRESHOLD:
                return False, (f"组合与已试 [{p_['id']}] {p_['name']}"
                               f"({p_['factor']}) 高度相关 r={r:.2f}, 冗余")
        return True, ""

    f, p = h["factor"], h.get("params") or {}
    for p_ in past:
        if p_["factor"] != f:
            continue
        if p_["params"] == p and p_["direction"] == d and p_["horizon"] == hd:
            return False, f"与已试 [{p_['id']}] {p_['name']} 完全相同(重复提交)"
        if p_["params"] == p and p_["direction"] == d and p_["horizon"] != hd:
            return False, (f"与已试 [{p_['id']}] {p_['name']} 仅持有期不同(h{hd} vs h{p_['horizon']}), "
                           f"疑似翻 horizon 赌运气")
        if p_["params"] == p and p_["direction"] != d:
            return False, (f"与已试 [{p_['id']}] {p_['name']} 仅方向相反({d} vs {p_['direction']}), "
                           f"疑似翻方向救活失败结果")

    try:
        fv = bt.factor_series(f, p)
    except Exception:
        return True, ""  # 因子算不出, 交给回测器报错

    for name, other in default_fdf.items():
        if name == f:
            continue
        r = _series_corr(fv, other)
        if abs(r) >= NOVELTY_CORR_THRESHOLD:
            return False, f"与默认因子 {name} 高度相关 r={r:.2f}(>= {NOVELTY_CORR_THRESHOLD}), 冗余"
    for p_, pv in past_series:
        if p_["factor"] == f and p_["params"] == p:
            continue
        r = _series_corr(fv, pv)
        if abs(r) >= NOVELTY_CORR_THRESHOLD:
            return False, (f"与已试 [{p_['id']}] {p_['name']}({p_['factor']} {p_['params']}) "
                           f"高度相关 r={r:.2f}, 冗余")
    return True, ""


# ── prompt 构造 ─────────────────────────────────────────────────────────────

def _factor_dict_text() -> str:
    lines = ["可用原子因子(只能引用这些 name + params):"]
    for f in fl.list_factors():
        if f["params"]:
            ps = ", ".join(f"{k}({v['min']}~{v['max']})" for k, v in f["params"].items())
        else:
            ps = "无参数"
        lines.append(f"  - {f['name']}: {f['description']}  [params: {ps}; 数据自 {f['available_since']}]")
    return "\n".join(lines)


def _corr_text(pairs: list) -> str:
    if not pairs:
        return "(7 因子两两 |r| 均 < 0.7, 无冗余对)"
    lines = ["高相关因子对(组合它们=同一信号数两次, 无增量且虚增显著性, 请避开):"]
    lines += [f"  - {a} 与 {b} (r={r})" for a, b, r in pairs]
    return "\n".join(lines)


def _past_results_text(limit: int = 15) -> str:
    try:
        c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
        rows = c.execute(
            "SELECT name, factor, params, components, semantic, direction, horizon_days, status, reject_reason, metrics "
            "FROM factor_hypotheses ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        c.close()
    except Exception:
        return "(无历史)"
    if not rows:
        return "(无历史)"
    out = ["历史假设与结果(含人审拒绝原因, 勿重复):"]
    for name, f, p, comp, sem, d, hd, st, rr, m in rows:
        ev = ""
        if sem:
            try:
                sm = json.loads(sem)
                ev = sm.get("event", "") if isinstance(sm, dict) else ""
            except Exception:
                ev = ""
        tag = f"组合[{comp}]" if comp else f"{f} {p}"
        if ev:
            tag = f"{tag} 「{ev}」"
        # 09-19 修(与写入侧枚举化**必须同步**, 否则改写入=制造回归):
        #   ① 原 `st == "rejected"` 是**精确匹配**, 枚举化(rejected@res:*/@gen:*)后永不命中
        #      ⇒ 「被否决: <原因>」对 LLM 回喂消失。
        #   ② 由 `elif` 改 `if` 使其与 train 统计**并存** —— 实测 17 行**全部**同时有
        #      reject_reason 与 metrics, 独占式会净损失 train 统计。
        if st.startswith("rejected") and rr:
            out.append(f"  - {name}[{tag} {d} h={hd}] 被否决: {rr}")
        if m:
            try:
                mm = json.loads(m)
                # 信息隔离(三段切分): 只喂拟合段(前 70% train+tune)统计, 不喂 validate 段(后 30%)。
                # 否则 LLM 下一轮候选会看到 validate 段表现 → 间接 fit validate 段 = 伪 OOS。
                # validate 段只给人审/约束审判看(verdict), LLM 提议阶段不可见。
                tr = mm.get("train", {})
                out.append(f"  - {name}[{tag} {d} h={hd}] train超额={tr.get('excess_per_horizon',0):+.4f} "
                           f"IC={tr.get('ic_mean')} t={tr.get('excess_t',0):+.1f}")
            except Exception:
                out.append(f"  - {name}[{tag} {d} h={hd}]")
    return "\n".join(out)


def _semantic_context_text() -> str:
    """注入近期市场语义(涨停原因/板块爆点/AI报告题材), 引导探索新经济逻辑家族。

    观察层可能为空(刚上线/无数据), 此时返回空串不注入, 不阻断。
    仅作参考(题材/涨停派生因子已证伪, 不是信号), 目的是让研究员别只重排动量反转微调。
    """
    try:
        from src.agent.zzshare_semantic_collector import recent_semantic_context
        sem = recent_semantic_context(n_days=5)
    except Exception:
        sem = ""
    # 短线情绪温度(数值化 0-100): 与题材语义并列注入, 让研究员感知「当前冰点还是亢奋」。
    # 纯计算(涨停数/晋级率/赚钱效应/最高连板), record-only 观察层, 非信号。
    try:
        from src.analysis.short_term_sentiment import sentiment_temperature
        st = sentiment_temperature()
        if st:
            line = (f"当前短线情绪温度 {st['temperature']}/100 ({st['cycle']} | "
                    f"涨停{st['limit_up_count']}家 最高连板{st['max_board']}板 "
                    f"晋级率{st['promotion_rate']:.1f}% 赚钱效应{st['money_effect']:+.2f}%)")
            sem = f"{sem}\n{line}" if sem else line
    except Exception:
        pass
    # 封板质量(封板时间 = 次日溢价最强预测因子, 复审 t=-37.32): 与情绪温度并列注入,
    # 让研究员感知「今天涨停是强封(秒板多)还是弱封(尾板多)」。record-only 观察层, 非信号。
    try:
        from src.analysis.short_term_sentiment import seal_quality
        sq = seal_quality()
        if sq and sq.get("n_limit"):
            line = (f"涨停池封板质量: {sq['n_limit']}只 秒板{sq['sec_ratio']:.0f}% "
                    f"尾板{sq['tail_ratio']:.0f}% 封单中位{sq['seal_money_median_yi']:.2f}亿 "
                    f"最强[{sq['earliest_leader'] or '—'}]")
            sem = f"{sem}\n{line}" if sem else line
    except Exception:
        pass
    # 打板机会清单(逐标的, 封板时间+连板+封单 三因子选股): 让研究员感知「今日可打板标的」。
    # record-only 观察层, 非信号(排板成交率卡死, 见 #295)。与封板质量(聚合)互补。
    try:
        from src.analysis.short_term_sentiment import daban_opportunity
        do = daban_opportunity()
        if do and do.get("n_total"):
            play = [o for o in do["opportunities"] if o["playable"]][:5]
            if play:
                names = "、".join(f"{o['name']}{o['board']}板{o['tier']}" for o in play)
                line = (f"今日可打板({do['n_playable']}/{do['n_total']}只): {names}")
                sem = f"{sem}\n{line}" if sem else line
    except Exception:
        pass
    return sem


def build_prompt(n: int, corr_pairs: list | None = None) -> str:
    return f"""{DEAD_CONCLUSIONS}

{_semantic_context_text()}

{_factor_dict_text()}

{_corr_text(corr_pairs or [])}

{_past_results_text()}

研究纪律(违反会被自动拦截并记 rejected):
  1. 若上面历史里所有 train 超额都 ≈0/负, 说明「价格/成交量动量反转」这个家族已枯竭;
     请优先探索**新家族**(不同经济逻辑), 而非同族变体(换 horizon/换方向/换参数微调都算)。
  2. 不要重复提交; 不要只改持有期赌运气(horizon cherry-pick); 不要翻方向救活失败结果;
     不要提与已试/默认因子高度相关(|r|>=0.95)的因子——这些会被作弊审计/新颖性闸门拦下。

请提出 {n} 条因子假设。每条 JSON 字段类型**严格**如下:
  - name: 字符串(简短中文名)
  - 单因子: factor = 上面列表里的因子名(字符串), params = 对象(如 {{"days": 20}}, 值必须数字)
    组合: components = [{{"factor","params","weight"}}...], weight ∈ {{-1,0,1}}
          +1=看多该因子高值; -1=看多该因子低值; 0=排除该分量
          至少 2 个非零权重分量, 且应是低相关(正交)的分量(避开上面高相关对)
  - direction: 字符串, 只能是 "high"(做多组合/因子高值组) 或 "low"(做多低值组)
  - selection: **数字** 0.01~0.5(选股比例, 0.10 = 顶/底 10%), 不要写成 "top_decile" 这类文字
  - horizon_days: **整数** >= {MIN_HORIZON}(多日, 不做次日)
  - semantic: **必填** 五字段语义卡片(对象), 先声明「赌什么经济现象」再写 factor/params:
      event(必填, 一句话): 观察的现象, 如「股价突破20日均线」
      context(可空): 现象成立的条件, 如「市场波动率低于中位数时」, 无则 ""
      qualities(可空): 确认/过滤标准, 如「伴随放量」, 无则 ""
      direction(必填): 经济解读, 只能是 "continuation"(动量延续)/"reversal"(反转)/"other"(价值等其他)
      output(可空): 信号数值形式, 默认 "标准化连续值"
    语义卡片是事前预注册: 人审会拿 event 对照你的 factor 实现, 看是否挂羊头卖狗肉。
  - rationale: 字符串; 若为组合, 必须**显式声明每个分量的角色**(加=看多高值/减=看多低值 + 经济含义)
    注意: rationale 只是叙事不是证据, 最终只看回测数字。

完整示例(单因子):
{{"hypotheses": [{{"name":"5日动量","factor":"ret","params":{{"days":5}},"direction":"high","selection":0.10,"horizon_days":5,"rationale":"A股短期动量延续","semantic":{{"event":"股价近5日上涨","context":"","qualities":"","direction":"continuation","output":"标准化连续值"}}}}]}}

完整示例(组合):
{{"hypotheses": [{{"name":"短长动量差","components":[{{"factor":"ret","params":{{"days":5}},"weight":1}},{{"factor":"ret","params":{{"days":20}},"weight":-1}}],"direction":"high","selection":0.10,"horizon_days":5,"rationale":"+1看多5日动量高值(短期强), -1看多20日动量低值(长期弱), 即短强长弱","semantic":{{"event":"短周期动量强于长周期动量","context":"","qualities":"","direction":"continuation","output":"标准化连续值"}}}}]}}

只输出这一个 JSON 对象, 不要额外解释, 不要 markdown 代码块。"""


SYSTEM_PROMPT = (
    "你是A股量化因子证伪器。你的任务不是找alpha, 而是系统地证伪候选因子: "
    "提出可回测的横截面因子假设, 让回测器诚实地判它 PASS 还是 FAIL。"
    "证伪(FAIL)与证实(PASS)同等有价值——FAIL 就是把「这个因子家族无 alpha」"
    "固化成一条可执行的风控/否决信号, 防止未来错误地把钱押在死因子上。"
    "只输出合法 JSON, 不要额外解释。"
)


# ── 主流程 ──────────────────────────────────────────────────────────────────

def propose(n: int, llm=None, corr_pairs: list | None = None) -> list[dict]:
    if llm is None:
        from src.agent.llm_client import LLMClient
        from src.agent.llm_router import route_model
        llm = LLMClient(provider=route_model("factor_researcher"), task="factor_researcher")  # T2 旗舰
    resp = llm.chat(prompt=build_prompt(n, corr_pairs), system=SYSTEM_PROMPT,
                    temperature=0.7, max_tokens=3000, json_mode=True,
                    task="factor_researcher")   # 账本 A131：构造处已带，按次再声明一次更稳
    # ★ #206（2026-10-14，静默失败片）: `chat()` 可能**合法地**返回空串
    #   (`llm_client._completion` ⛔ 不对空内容重试 —— 见 `llm_client.py:238`)。原实现直接
    #   `json.loads(resp)` ⇒ 空串抛 `JSONDecodeError`, 而下面的 `except` 又拿空串做
    #   `resp[s:e+1]`(= "") 再 `json.loads("")` ⇒ **二次抛出且逃逸**(`run()` 无 try/except) ⇒ 崩。
    #   修: 空/不可解析一律当「本批 0 假设」返回 [](调用方 `run()` 已处理 `if not hyps` 并有打印)。
    if not resp or not resp.strip():
        print(f"[factor_researcher] ⚠ LLM **空响应**（len={len(resp) if resp else 0}）"
              f"⇒ 本批 0 假设；⚠ 这**不是**「没有新假设」，是 LLM 没回话 ⇒ 可重跑。")
        return []
    try:
        data = json.loads(resp)
    except json.JSONDecodeError:
        # 容错: 尝试截取首个 JSON 块(⚠ 无 {…} 块时也要能退化, ⛔ 不让二次 loads 逃逸)
        s = resp.find("{")
        e = resp.rfind("}")
        if s < 0 or e <= s:
            print(f"[factor_researcher] ⚠ LLM 响应非 JSON 且无可截取的 {{...}} 块"
                  f"（len={len(resp)}）；前 200 字: {resp[:200]!r} ⇒ 本批 0 假设")
            return []
        try:
            data = json.loads(resp[s:e + 1])
        except json.JSONDecodeError:
            print(f"[factor_researcher] ⚠ LLM 响应截取 {{...}} 后仍非合法 JSON"
                  f"（len={len(resp)}）；前 200 字: {resp[:200]!r} ⇒ 本批 0 假设")
            return []
    if not isinstance(data, dict):
        print(f"[factor_researcher] ⚠ LLM 响应是 {type(data).__name__} 而非对象"
              f"⇒ 无 hypotheses 可读 ⇒ 本批 0 假设")
        return []
    return data.get("hypotheses", [])


def _backtest_one(bt, h, horizon):
    """根据假设类型跑单因子或组合回测, 返回 (res, factor_col, comp_json)。

    R0b：**每条假设一个实例**，列裁剪到它声明的输入 + 价格核心列。
    ``bt`` 只用来继承 db_path/horizon（筛查用的子样本面板 ⛔ 不复用到判决回测）。
    ⚠ 签名保留 ``(bt, h, horizon)``：既有测试按这个形状打桩（见 tests/test_mc1_*）。
    """
    _db = getattr(bt, "db_path", DB)
    _hz = getattr(bt, "horizon", horizon) or horizon
    if h.get("components"):
        per = FactorBacktester(db_path=_db, horizon=_hz,
                               columns=required_columns_for_spec(h))
        res = per.backtest_composite(h["components"], h["weights"],
                                     h.get("direction", "high"), h.get("selection", 0.10),
                                     h.get("horizon_days", horizon))
        return res, "composite", json.dumps({"components": h["components"], "weights": h["weights"]},
                                            ensure_ascii=False)
    per = FactorBacktester(db_path=_db, horizon=_hz,
                           columns=required_columns_for_factor(h["factor"]))
    res = per.backtest(h["factor"], h.get("params"), h.get("direction", "high"),
                       h.get("selection", 0.10), h.get("horizon_days", horizon))
    return res, h["factor"], None


def _record_failed(c, h: dict, reason: str):
    """落库一条「结构失败」假设(schema 非法 / 回测崩溃), status=rejected, 无 metrics。

    与 _screening 拦截同库同列, 仅 reject_reason 前缀区分。不落库 = 结构失败静默丢,
    报告会低估试错基数、漏掉 LLM 反复提同款非法题面的系统性模式(#172)。
    """
    def _f(v, default=0.0):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    def _i(v, default=0):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return default

    factor_col = "composite" if h.get("components") else (h.get("factor") or "")
    comp_json = (json.dumps({"components": h["components"], "weights": h.get("weights")},
                            ensure_ascii=False) if h.get("components") else None)
    c.execute(
        "INSERT INTO factor_hypotheses (name,factor,params,direction,selection,horizon_days,rationale,status,reject_reason,components,semantic) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (h.get("name") or "(unnamed)", factor_col,
         json.dumps(h.get("params") or {}, ensure_ascii=False),
         h.get("direction") or "", _f(h.get("selection")), _i(h.get("horizon_days")),
         h.get("rationale", ""), ST_REJECT_SCHEMA, reason, comp_json,
         json.dumps(h.get("semantic") or {}, ensure_ascii=False)))
    c.commit()


# ── MC-1 消费者: 方向类别的**非测试消费者**(回测编排器) ──────────────────────
# 用户 2026-10-08 冻结面① 逐字: 「加 `direction_class` 枚举, 消费者 = 回测编排器:
#   读到 `reversed_significant` 就自动生成带 `parent_id` 的反向预注册候选;
#   组合/风险层只消费**已过验证**的反向标签。」(`docs/decision-mc-1to4-20261008.md:29-30`)
# ⭐ 顾问 2026-10-08 轮9 裁(逐字, `docs/audit-20261008/deepseek-mc1-consumer-20261008.md`):
#   Q1=(b) 反向候选落**独立候选队列** `docs/reverse-candidates.jsonl`
#     (带 `parent_id`/`source="sign_flip"`/`direction=-原方向`/原行 id), **由人**提升为正式登记;
#     自动循环 **不 append、不填人证、不碰链** —— ⚠ 因为 `preregistry._REQUIRED` 的 3 个字段
#     被**它自己的 docstring** 声明为「人工承诺, 非自动验证」⇒ 自动填 = 往**链式哈希**上写
#     **无法与真核对区分的假人证**(而 `verify()` 只验哈希、验不出内容假)。
#   Q2=(a) 候选生成后**只 record-only**: 不自动回测 · 不自动过闸 · ⛔ 不写 trial 数。
REVERSE_CANDIDATES_REL = "docs/reverse-candidates.jsonl"


def _consume_direction_class(row_id: int, factor: str, direction: str,
                             db: str | None = None) -> str | None:
    """MC-1 的**非测试消费者**: 读 `fl.direction_class(factor)`, 把结果送进**被消费的输出**。

    输出① 返回值 = 该类别, 调用方把它打进**逐行日志**(每个因子每次回测都会看到)。
    输出② 当 == `"reversed_significant"` 时, append 一条**反向候选**到
      `docs/reverse-candidates.jsonl`(带 `parent_id` / `source="sign_flip"` / `direction=反向腿`)。

    ⚠ **今天必然只走到输出①**: 实库 17/17 行的 `verdict` 里都**没有** `direction_signal`
      (该字段 2026-10-08 才进代码) ⇒ 访问器一律回 `None`(= **诚实的零对象**, ⛔ 不是 near_zero)。
      ⇒ 输出②今天零对象, **不是坏了**; 它会在下一次生成循环(MC-3, 已排期 22:00)产出新行后开始触发
      (⚠ 已实测该分支**会**触发: `super_large_flow` direction='high' 而 t=-2.452 ⇒ direction_signal=-1
        ⇒ 被检==登记 ⇒ `reversed_significant`)。
    ⛔ **record-only**: 不自动回测 / 不自动过闸 / ⛔ 不写 `factor_trial_count.json`;
      ⛔ **不碰 `preregistry` 与它的链**(提升为正式登记是**人**的动作)。
    """
    cls = fl.direction_class(factor, db=db)
    if cls != "reversed_significant":
        return cls
    # 反向腿 high ⇄ low。⛔ 非法方向**不生成候选**(默认拒绝, ⛔ 不猜)
    flipped = {"high": "low", "low": "high"}.get(direction)
    if flipped is None:
        return cls
    from datetime import datetime
    rec = {
        "parent_id": row_id,
        "source": "sign_flip",
        "factor": factor,
        "direction": flipped,          # ← 反向候选要跑的方向
        "parent_direction": direction,  # ← 原行被检验的方向
        "direction_class": cls,
        "status": "candidate_pending_human",
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    p = _repo_path(REVERSE_CANDIDATES_REL)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    return cls


def run(n: int, horizon: int = 5, llm=None):
    """提 n 条假设 → 作弊审计 → 逐条回测 → 落库。返回落库 id 列表。"""
    _init_db()
    # R0b：筛查面板 = 全部家族（columns=None）+ 每 5 个交易日取 1 天。
    # ⚠ 这是 deliberate 的 `full_panel=True`：default_factor_frame() 要算全部因子，
    #   无法按单条假设裁剪列；用日采样把它的内存压到 1/5。判决回测另起每假设实例（见 _backtest_one）。
    bt = FactorBacktester(horizon=horizon, columns=None, sample_every=SCREEN_SAMPLE_EVERY)
    print(f"[factor_researcher] 新颖性筛查面板: columns=None (全部家族) full_panel=True, "
          f"sample_every={SCREEN_SAMPLE_EVERY} (corr on ~1/5 trading days)", flush=True)
    # 相关矩阵只喂 LLM prompt ⇒ 在 1/5 面板上再按行取 1/5（PROMPT_CORR_STRIDE），
    # 避免 61 列 × 2.38M 行的临时帧与面板叠加撞 3000MB。⛔ 不是闸门。
    corr = bt.correlation_pairs(every=PROMPT_CORR_STRIDE)
    hyps = propose(n, llm, corr_pairs=corr)
    if not hyps:
        print("LLM 未返回任何假设", flush=True)
        return []
    c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
    # 新颖性闸门对照: 默认因子**按需**算（`_LazyDefaultFactors`，一次一条），
    # ⛔ 不再把 61 列 × 2.38M 行 ≈ 1.16GB 的帧常驻在筛查/回测期间。
    default_fdf = _LazyDefaultFactors(bt)
    past = _load_past(c)
    # R0b：按需计算历史序列（⛔ 不再把 29 条整列 Series 常驻在 list 里）。
    past_series = _LazyPastSeries(bt, past)
    ids = []
    # ★ #114（2026-09-26）：**本批已产出的假设** —— 供 `_screening` 做【批内去重】。
    #   ⚠ 与 `past`（历史库）分开：`past` 是**跨运行**的，本列表只活在这一轮循环里。
    batch: list[dict] = []
    for h in hyps:
        ok, err = validate(h)
        if not ok:
            _record_failed(c, h, f"【schema非法】{err}")
            print(f"  跳过非法假设: {err} | {h.get('name')}", flush=True)
            continue
        ok2, why = _screening(bt, h, past, default_fdf, past_series, batch)
        # ★ #114：**过了筛就进本批集合** ⇒ 本批后续再提同一个组合会被拦（⛔ 原来不会）。
        #   ⚠ 放在 `_screening` 通过之后、回测之前 —— 即「本批【已接受】的东西」。
        if ok2:
            batch.append(h)
        if not ok2:
            # 拦截但不回测, 落库为 rejected(无 metrics), 供报告披露 + 回喂 LLM 防再犯
            factor_col = "composite" if h.get("components") else h.get("factor", "")
            comp_json = (json.dumps({"components": h["components"], "weights": h.get("weights")},
                                    ensure_ascii=False) if h.get("components") else None)
            c.execute(
                "INSERT INTO factor_hypotheses (name,factor,params,direction,selection,horizon_days,rationale,status,reject_reason,components,semantic) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (h.get("name", ""), factor_col, json.dumps(h.get("params") or {}, ensure_ascii=False),
                 h.get("direction", "high"), h.get("selection", 0.10), h.get("horizon_days", horizon),
                 h.get("rationale", ""), ST_REJECT_A4,
                 # F-minor：A4/冗余闸是在 **1/5 交易日** 的子样本面板上算的
                 # （`SCREEN_SAMPLE_EVERY=5`）；把这条口径写进落库原因，避免下游
                 # 把「相关性冗余」读成全量面板上的实测结论。
                 f"【作弊/冗余拦截】{why}（novelty screen on ~1/5 trading days）",
                 comp_json,
                 json.dumps(h.get("semantic") or {}, ensure_ascii=False)))
            c.commit()
            print(f"  ⚠ 拦截 [{h.get('name','')}]: {why}", flush=True)
            continue
        # R0b：判决回测是**另一个**全历史裁剪实例。先把筛查面板放掉，两块面板不并存
        # （下一条假设的新颖性检查会按需重建同一份子样本面板；默认因子/历史序列都是
        # `_LazyDefaultFactors` / `_LazyPastSeries`，本身不持有帧）。
        bt.release_panel()
        try:
            res, factor_col, comp_json = _backtest_one(bt, h, horizon)
        except Exception as e:
            _record_failed(c, h, f"【回测崩溃】{type(e).__name__}: {e}")
            print(f"  回测失败 {h.get('name')}: {type(e).__name__} {e}", flush=True)
            continue
        # R0b：把「新颖性筛查是在子样本上算的」写进结果 dict（可机读，随 metrics 落库）。
        if isinstance(res, dict):
            res = dict(res)
            res["novelty_subsample"] = {
                "every_days": SCREEN_SAMPLE_EVERY,
                "note": "corr on ~1/5 trading days",
            }
        n_total = c.execute("SELECT COALESCE(MAX(id),0)+1 FROM factor_hypotheses").fetchone()[0]
        cur = c.execute(
            "INSERT INTO factor_hypotheses (name,factor,params,direction,selection,horizon_days,rationale,metrics,components,semantic) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (h.get("name", ""), factor_col, json.dumps(h.get("params") or {}, ensure_ascii=False),
             h.get("direction", "high"), h.get("selection", 0.10), h.get("horizon_days", horizon),
             h.get("rationale", ""), json.dumps(res, ensure_ascii=False, default=str), comp_json,
             json.dumps(h.get("semantic") or {}, ensure_ascii=False)))
        c.commit()
        ids.append(cur.lastrowid)
        # ★ MC-1 消费者(2026-10-08 冻结面①): 读方向类别, 送进**被消费的输出** ——
        #   ① 逐行日志(下面那条 print) ② 反向候选队列(仅 reversed_significant 时)。
        #   ⚠ 必须在 `commit()` **之后**调: 它读的是**本行**(id 最大 = 最近一次)。
        #   ⚠ 显式传 `db=DB` —— 让「读」与「写」指向**同一个库**(⛔ 不靠两个常量恰好相等)
        _dcls = _consume_direction_class(cur.lastrowid, factor_col,
                                         h.get("direction", "high"), db=DB)
        te = res.get("test", {})
        vd = (res.get("verdict") or {}).get("verdict", "?")
        print(f"  [{cur.lastrowid}] {h.get('name','')}: test超额={te.get('excess_per_horizon',0):+.4f} "
              f"IC={te.get('ic_mean')} t={te.get('excess_t',0):+.1f} n={te.get('n_dates')} "
              f"判决={vd} 方向类={_dcls} ({n_total}次尝试)", flush=True)
        if vd == "NARROW":
            print(f"        ⚠️ {res.get('verdict', {}).get('narrow_note', '窄通道候选')}", flush=True)
    c.close()
    return ids


# ── 报告 ────────────────────────────────────────────────────────────────────

def _comp_label(comp_json: str) -> str:
    try:
        spec = json.loads(comp_json)
        comps, ws = spec.get("components", []), spec.get("weights", [])
        return " + ".join(f"{x['factor']}({'+' if w==1 else '-' if w==-1 else '0'})"
                          for x, w in zip(comps, ws))
    except Exception:
        return comp_json


def report(status: str = "all") -> str:
    """生成 markdown 报告。status: all / pending / approved / rejected。"""
    _init_db()
    c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
    # 09-17 修 #7 配套: `rejected` 在 #357 统一枚举后**不再是裸值**, 而是
    # `rejected@res:A1` / `@res:A4` / `@legacy` / `@gen:*` 一族 —— 精确匹配会永远返回空。
    # 同时把原来的 f-string 拼串改成参数化, 消掉 CLI 输入直灌 SQL 的面。
    _ALIAS = {
        "rejected": "status LIKE 'rejected%'",
        "approved": "status IN ('approved','survived')",   # survived = 人审通过(枚举正式名)
        "pending": "status='pending'",
    }
    if status == "all":
        where, params = "", ()
    elif status in _ALIAS:
        where, params = f"WHERE {_ALIAS[status]}", ()      # 静态串, 无注入面
    else:
        where, params = "WHERE status=?", (status,)        # 自由输入 → 参数化
    rows = c.execute(
        f"SELECT id,name,factor,params,components,semantic,direction,horizon_days,status,reject_reason,metrics,rationale,logic_score "
        f"FROM factor_hypotheses {where} ORDER BY id DESC", params).fetchall()
    n_total = c.execute("SELECT COALESCE(MAX(id),0) FROM factor_hypotheses").fetchone()[0]
    c.close()

    lines = [f"# 因子研究报告 ({status})", ""]
    if not rows:
        lines.append("(空)")
        lines.append("")
    for rid, name, f, p, comp, sem, d, hd, st, rr, m, rationale, logic in rows:
        label = f"组合 {_comp_label(comp)}" if comp else f"因子 `{f}` {p}"
        lines.append(f"## [{rid}] {name} ({st})")
        lines.append(f"- {label} direction={d} horizon={hd}天"
                     + (f" 逻辑一致性={logic}/5" if logic is not None else ""))
        if sem:
            try:
                sm = json.loads(sem)
                if isinstance(sm, dict) and sm.get("event"):
                    ctx = f"  context=\"{sm['context']}\"" if sm.get("context") else ""
                    qty = f"  qualities=\"{sm['qualities']}\"" if sm.get("qualities") else ""
                    lines.append(f"- 语义卡片: event=\"{sm.get('event','')}\"{ctx}{qty}"
                                 f"  direction={sm.get('direction','')}")
            except Exception:
                pass
        if rationale:
            lines.append(f"- 事前理由(回测前提交, 不可改写): {rationale}")
        if m:
            try:
                mm = json.loads(m)
                te, tr = mm.get("test", {}), mm.get("train", {})
                lines.append(f"- test: 超额{te.get('excess_per_horizon',0):+.4f}/期 t={te.get('excess_t',0):+.1f} "
                             f"IC={te.get('ic_mean')} IC_IR={te.get('ic_ir')} 胜率{te.get('win_rate',0):.1%} n={te.get('n_dates')}日")
                lines.append(f"- train: 超额{tr.get('excess_per_horizon',0):+.4f}/期 t={tr.get('excess_t',0):+.1f}")
                if "p_value_permuted" in mm:
                    lines.append(f"- 置换检验 p={mm['p_value_permuted']}"
                                 + ("  ⚠显著(可能是真信号,也可能是多重检验假阳性)" if mm["p_value_permuted"] < 0.05 else ""))
                stab = mm.get("stability", {})
                if stab.get("chunks"):
                    lines.append(f"- 子区间稳定性: {stab['chunks']} 符号一致率={stab.get('sign_consistent_frac')}")
                vs = mm.get("vs_best_single")
                if vs:
                    lines.append(f"- vs最强单分量({vs['best_factor']} {vs['best_direction']} {vs['best_test_excess']:+.4f}): "
                                 f"增量 {vs['increment']:+.4f} {'⚠无增量(组合=复杂度非alpha)' if vs['increment'] <= 0 else ''}")
                vd = mm.get("verdict", {})
                if vd:
                    v = vd.get("verdict")
                    mark = "✅" if v == "PASS" else ("⚠️" if v == "NARROW" else "❌")
                    fg = vd.get("failed_gates", [])
                    lines.append(f"- 多闸门判决: {mark} {v}"
                                 + (f"  未过: {'; '.join(fg)}" if fg else "  全部闸门通过"))
                    if v == "NARROW" and vd.get("narrow_note"):
                        lines.append(f"- ⚠️ 窄通道候选: {vd['narrow_note']}")
                    if vd.get("dsr") is not None:
                        lines.append(f"- DSR(去膨胀)={vd['dsr']:.3f} @ 累计搜索 T={vd.get('trial_count')}")
                    ov = mm.get("overfit")
                    if isinstance(ov, dict) and ov.get("pbo") is not None:
                        lines.append(f"- PBO(CPCV过拟合)={ov['pbo']} @ {ov.get('n_paths')}路径 "
                                     f"OOS正率={ov.get('oos_pos_frac')}")
                    if vd.get("overfit_warning"):
                        lines.append(f"- ⚠ {vd['overfit_warning']}")
            except Exception:
                pass
        if rr:
            lines.append(f"- 否决原因: {rr}")
        lines.append("")
    lines.append("---")
    lines.append(f"累计尝试 {n_total} 条。逐假设显著性见各条 metrics; 跨假设 family-wise 多重检验校正见下方"
                 f"「全局多重检验总账」(由 `src.agent.family_wise` 计算)。")
    dead = dead_factors()
    if dead:
        lines.append("")
        lines.append("## 证伪清单(否决信号)")
        for d in dead:
            line = (f"- `{d['factor']}` {d['direction']}: {d['n_attempts']}次证伪 "
                    f"(持有期 {sorted(d['horizons'])}) → 无 alpha, 勿据此交易")
            # ⚠ 2026-10-17（用户授权 · 加一句标注，⛔ 不改 direction 列、⛔ 不改判决）：
            #   「方向」这一轴对迁移行是**推断值**（`metrics._migration.direction_inferred`）。
            #   下游读这一行的人若把「`low` 方向无 alpha」当实测结论，就**读错了作用域**。
            _ninf = int(d.get("n_direction_inferred") or 0)
            if _ninf:
                line += (f" ⚠ **direction 未实测**（{_ninf}/{d['n_attempts']} 次的方向来自"
                         f"`metrics._migration.direction_inferred` = 按 rationale 语义**推断**，"
                         f"非回测测得；见 `scripts/migrate_357_bridge.py:35-36`）"
                         f"⇒ ⛔ 「`{d['direction']}` 方向无 alpha」**不是**本行的实测结论"
                         f"（实测方向见 `generated_factors/batch_run.log`）")
            lines.append(line)
    lines.append("")
    try:
        from src.agent import family_wise
        lines.append("## 全局多重检验总账 (family-wise)")
        lines.append("")
        lines.append(family_wise.render(family_wise.adjust()))
    except Exception as e:  # 总账失败不阻断报告本身
        lines.append(f"(全局多重检验总账计算失败: {e})")
    lines.append("")
    lines.append(_bc_sections())
    return "\n".join(lines)


# ── B/C 翻号两段(契约 docs/factor-flip-abc-rules.md §5) ──────────────────────
# 契约 §5 要求 report() 加「⚠ 符号翻转 / 显著性翻转」两段。数据源 = reverify_*.py 的 jsonl。
# 判据本身**不在这里**, 全部走 src/agent/factor_flip.py(单一事实源, 防判据漂移)。
_FLIP_JSONLS = (
    ("0.7 split", "scripts/_split07_rerun_results.jsonl"),
    ("NW-t", "scripts/_nw_t_rerun_results.jsonl"),
)


def _repo_path(rel: str):
    from pathlib import Path
    return Path(__file__).resolve().parents[2] / rel


def _load_flip_rows(rel: str) -> tuple[list[dict], str]:
    """读一个 reverify jsonl。返回 (rows, note)。只读, 永不写。"""
    p = _repo_path(rel)
    if not p.exists():
        return [], f"文件不存在: {rel}"
    rows, bad = [], 0
    try:
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    bad += 1
    except OSError as e:
        return [], f"读取失败: {e}"
    note = f"{len(rows)} 行" + (f"(坏行 {bad} 跳过)" if bad else "")
    return rows, note


def _row_bc(r: dict, key: str):
    """取某行的同口径 B/C 值。None = 零对象(未测), **不是** False(测了没翻)。"""
    if key in r:
        return r.get(key)
    return None


def _row_is_method_flip(r: dict) -> bool:
    """方法变化标记(§7 第二类)。nw_t **旧行**的 `significance_flip` 属此类而非 C 维度。

    ⚠ 必须兼容旧 schema: 09-19 之前落盘的 99 行**没有** `method_t_flip`/`flip_class`,
    只有 `flip`/`significance_flip`。若只认新键, 这 8 条真实的方法变化会被静默报成 0 条
    —— 与 `_row_bc` 新键缺失时的处理方向相反(那边缺失=零对象, 这边缺失=旧语义)。
    旧 nw_t 行的识别特征 = 有 `net_t_naive`(只有 NW-t 口径才同时存 naive/NW 两个 t)。
    """
    if "method_t_flip" in r:
        return bool(r.get("method_t_flip"))
    if r.get("flip_class") == "method_change":
        return bool(r.get("significance_flip"))
    if "net_t_naive" in r:      # 旧 schema 的 nw_t 行
        return bool(r.get("significance_flip") or r.get("flip"))
    return False


def _row_bc_class(r: dict) -> str:
    """把一行归进 4 类判定基数: measured / zero_object / math_impossible / legacy_unlabeled。

    ⚠ 这是「零对象 vs 测了没翻」不混淆的**唯一**关口。旧 schema 行(无 any 标记)一律
    归 `legacy_unlabeled`, **绝不能**因「没有 zero 标记」就倒推成「已测」——
    那正是本模块要防的假阳性(把未测量报成已测量)。
    """
    st = str(r.get("bc_status") or r.get("flip_status") or "")
    if st.startswith("zero_object"):
        return "zero_object"
    if st == "math_impossible:net_identical":
        return "math_impossible"
    if st == "same_caliber_flip":
        return "measured"
    # 无任何状态标记 → 本次测量本身没跑 B/C 判定(旧 schema), 不是「已测」
    if "same_caliber_sign_flip" in r or "same_caliber_significance_flip" in r:
        return "measured"
    return "legacy_unlabeled"


def _bc_sections() -> str:
    """渲染「⚠ 符号翻转」/「⚠ 显著性翻转」两段(契约 §2/§3/§4)。

    ⚠ 输出纪律:
      · **口径间不合并**(§0 尾注): 每个口径单独一节, 不跨口径借结论。
      · **零对象必须报明**: 「真翻转 0 条」要写清是「无同口径两测点(零对象)」还是「测了没翻」,
        否则会被读成「已排查, 无翻转」(work-style-zero-four-kinds)。
      · **方法变化单独一节**(§7「两类翻转不混计」), 不并入 A/B/C 计数。
    """
    out: list[str] = ["## ⚠ 翻号三维度 A/B/C (契约 `factor-flip-abc-rules.md`)", ""]
    any_rendered = False
    for caliber, rel in _FLIP_JSONLS:
        rows, note = _load_flip_rows(rel)
        if not rows:
            out.append(f"### {caliber} 口径 — ({note})")
            out.append("")
            continue
        any_rendered = True

        # ── B 维度(只认 same_caliber_* 正名; 旧裸 `sign_flip` 语义可疑, 不收) ──
        b_hit = [r for r in rows if _row_bc(r, "same_caliber_sign_flip") is True]
        # ── C 维度(只认 same_caliber_* 正名; 旧 `significance_flip` 是方法变化, 不收) ──
        c_hit = [r for r in rows if _row_bc(r, "same_caliber_significance_flip") is True]
        kinds: dict[str, int] = {}
        for r in rows:
            k = _row_bc_class(r)
            kinds[k] = kinds.get(k, 0) + 1
        n_measured = kinds.get("measured", 0)
        n_zero = kinds.get("zero_object", 0)
        n_mathimp = kinds.get("math_impossible", 0)
        n_legacy = kinds.get("legacy_unlabeled", 0)

        out.append(f"### {caliber} 口径 — {note}")
        out.append("")
        out.append(f"- **⚠ 符号翻转 (B)**: {len(b_hit)} 条"
                   + ("  ← 需人审" if b_hit else ""))
        for r in b_hit:
            out.append(f"  - `{r.get('factor')}` {r.get('direction')} h{r.get('h')}: "
                       f"{r.get('flip_reason', '')}"
                       + ("  **人审重点**(净额出带)" if r.get("b_review_worthy") else "  (仅记录: 净额在噪声带)"))
        out.append(f"- **⚠ 显著性翻转 (C)**: {len(c_hit)} 条"
                   + ("  ← 需人审" if c_hit else ""))
        for r in c_hit:
            out.append(f"  - `{r.get('factor')}` {r.get('direction')} h{r.get('h')}: "
                       f"{r.get('flip_reason', '')}"
                       + ("  **人审重点**(|t| 在边际带)" if r.get("c_review_worthy") else "  (仅记录)"))
        # 零的口径必须写明是哪一类(work-style-zero-four-kinds)
        zero_kinds = []
        if n_zero:
            zero_kinds.append(f"{n_zero} 条 **零对象**(无同口径旧测点)")
        if n_mathimp:
            zero_kinds.append(f"{n_mathimp} 条 数学不可能(新旧净额恒同)")
        if n_legacy:
            zero_kinds.append(f"{n_legacy} 条 **旧 schema 未跑判定**(不算已测)")
        out.append(f"- 判定基数: {len(rows)} 行 = 已测 {n_measured}"
                   + (" + " + " + ".join(zero_kinds) if zero_kinds else ""))
        if n_zero:
            out.append("  - ⚠ **零对象 ≠ 测了没翻** —— 契约 §0:「当前无同口径两测点 → 真翻转零对象」。"
                       "等样本外延伸产生第二测点后本段才会非空。")
        if n_legacy:
            out.append(f"  - ⚠ {n_legacy} 条是本段落地(09-19)之前落盘的旧 schema 行, "
                       "**没有** B/C 字段 ⇒ 既不能算「测了没翻」也不能算「零对象」; "
                       "要拿到这些行的 B/C 须重跑该口径(重跑前注意 jsonl 是 append-only)。")
        cf = [r for r in rows if r.get("gross_net_sign_change") is True]
        if cf:
            out.append(f"- 口径变化(非翻转): 毛额→净额 符号变化 {len(cf)} 条 "
                       f"({', '.join(str(r.get('factor')) for r in cf)}) —— 成本口径, 不改 verdict (§6)")
        out.append("")

    # ── 方法变化单列(§7) ──
    nw_rows, _ = _load_flip_rows("scripts/_nw_t_rerun_results.jsonl")
    mf = [r for r in nw_rows if _row_is_method_flip(r)]
    out.append(f"### 方法变化 (naive t → NW t) — {len(mf)} 条")
    out.append("")
    out.append("> ⚠ 按契约 §7「两类翻转不混计」, 本条**不是** A/B/C 口径翻转, "
               "**不得**与成本/split 的翻转计数合并。")
    for r in sorted(mf, key=lambda x: str(x.get("factor"))):
        out.append(f"- `{r.get('factor')}` {r.get('direction')} h{r.get('h')}: "
                   f"净额 {r.get('net_per_horizon')} "
                   f"naive t={r.get('net_t_naive')} → NW t={r.get('net_t_nw')}")
    out.append("")
    if not any_rendered:
        out.append("(两个 reverify jsonl 均不可读 → 本段无数据; 非「无翻转」)")
        out.append("")
    return "\n".join(out)


def dead_factors(readonly: bool = False) -> list[dict]:
    """否决信号: 已证伪(verdict=FAIL)的 (因子×方向) 聚合清单, 供风控/策略接线消费。

    证伪 = 该因子(×方向)在横截面题面上无 alpha(多闸门 FAIL)。下游把此清单当否决信号:
    不要再据这些因子开仓/加权。返回 [{factor, direction, n_attempts, horizons}]。

    ## ⚠⚠ `readonly=True` —— 只读变体（账本 `A-3`，用户 2026-09-26 点头）

    **为什么需要它**：本函数原第一句就是 `_init_db()`，而 `_init_db()` 做的是
    `connect(DB)` + `SCHEMA`（`CREATE TABLE IF NOT EXISTS`）+ `_migrate()`（三条 `ALTER TABLE`）
    ⇒ ⭐ **一个「只读对账」脚本只要调了本函数，就会真的对生产库做 DDL**。

    ⚠ **实测的形状（不是推断）**：那三条 `ALTER` 各自包在 `if "<列名>" not in cols:` 里，
    而生产库那三列**当前都在** ⇒ 今天**一条 ALTER 都不会执行**。
    ⇒ ⭐ 所以这是**条件性安全**（⚠ 安全性来自「列恰好都在」这个**事实状态**），
    **⛔ 不是构造性安全** —— 换个缺列的库就会真 ALTER。
    ⇒ ✅ `readonly=True` 把安全性做成**构造性**的。

    **它做什么**：
    ① ⛔ **不调 `_init_db()`**；② 用 **`mode=ro`** 连接（SQLite 层拒绝写）；
    ③ ⚠ **表不存在时返回 `[]` 并出声** —— ⛔ **不静默建表、⛔ 也不把「没表」静默当成「没有死因子」**
    （⚠ 本仓教训：未知与零必须可区分）。
    """
    if readonly:
        # ⚠ 本模块没有 import pathlib ⇒ ⛔ 不新加依赖，用字符串替换把反斜杠转成正斜杠
        #    （⚠ URI 的 file: 形式用正斜杠最稳；Windows 反斜杠在 URI 里是转义符）
        _uri = "file:%s?mode=ro" % str(DB).replace("\\", "/")
        try:
            c = sqlite3.connect(_uri, uri=True)
        except sqlite3.Error as e:
            print("⚠ dead_factors(readonly=True): 只读连接失败(%s: %s) ⇒ 返回 []，"
                  "⛔ 这不等于「没有死因子」" % (type(e).__name__, e))
            return []
        try:
            c.execute("PRAGMA busy_timeout=5000")
            _has = c.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='factor_hypotheses'"
            ).fetchone()
            if not _has:
                print("⚠ dead_factors(readonly=True): 表 `factor_hypotheses` 【不存在】⇒ 返回 []，"
                      "⛔ 这不等于「没有死因子」；⚠ 且只读模式下**不建表**（⚠ 要建表请用 readonly=False）")
                return []
            rows = c.execute(
                "SELECT factor, direction, horizon_days, metrics FROM factor_hypotheses "
                "WHERE metrics IS NOT NULL").fetchall()
        finally:
            c.close()
    else:
        _init_db()
        c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
        rows = c.execute(
            "SELECT factor, direction, horizon_days, metrics FROM factor_hypotheses "
            "WHERE metrics IS NOT NULL").fetchall()
        c.close()
    agg: dict[tuple[str, str], dict] = {}
    for f, d, hd, m in rows:
        try:
            mm = json.loads(m)
        except Exception:
            continue
        # ⚠ 09-17 修 #125: metrics["verdict"] 有 dict 与裸串两种历史形状(实库 8/17 是裸串),
        # 原来的 `(mm.get("verdict") or {}).get("verdict")` 在裸串上抛 AttributeError →
        # **`--report` 直接崩**(任何 status 都崩, 因为 report() 必调本函数)。
        # 统一走 family_wise.verdict_str(唯一取值入口)。
        from src.agent.family_wise import verdict_str as _vs
        if _vs(mm) != "FAIL":
            continue
        key = (f, d)
        e = agg.setdefault(key, {"factor": f, "direction": d, "n_attempts": 0,
                                 "n_direction_inferred": 0, "horizons": set()})
        e["n_attempts"] += 1
        # ⚠ 2026-10-17（用户授权 · 改的是【标注】不是【列】）：
        #   迁移行（id 8/9/14）的 `direction` 列值**不是实测的** —— 它由
        #   `scripts/migrate_357_bridge.py:35-36` 按 rationale 语义**推断**写入，
        #   并在 metrics 里**自己声明**了 `_migration.direction_inferred = True`。
        #   证据：`generated_factors/batch_run.log:1` 记的是 `direction=high`，
        #   而这些行写的是 `low` ⇒ **证伪结果作用在被测方向(high)上，
        #   ⛔ 不能直接读成「low 方向无 alpha」**。
        # ⇒ 本函数把「其中有几次的方向是推断的」原样带出（⛔ 不改 direction 列、
        #   ⛔ 不改判决），由下游渲染层负责把这句说清楚。
        if isinstance(mm, dict) and isinstance(mm.get("_migration"), dict) \
                and mm["_migration"].get("direction_inferred") is True:
            e["n_direction_inferred"] += 1
        e["horizons"].add(hd)
    out = []
    for (f, d), e in sorted(agg.items()):
        out.append({"factor": f, "direction": d, "n_attempts": e["n_attempts"],
                    "n_direction_inferred": e["n_direction_inferred"],
                    "horizons": sorted(e["horizons"])})
    return out


# ── 写入侧具名常量(09-19 修 #7 残留) ────────────────────────────────────────
# 背景: `_resolve_rejected_status` 这个闸门**只装在 `set_status` 上**, 而 `_record_failed`
# 与 `run()` 里的 `_screening` 拦截**各自直写 SQL**, 绕过闸门 —— 散在 SQL 里的裸
# `'rejected'` 字面量就是这么漏出来的(当前 0 条是「恰好没人再跑 run()」, 非机制保证)。
# ⇒ 改用具名常量 + 参数绑定, 杜绝再次漂移。
# ⚠ 与 `_resolve_rejected_status` 的差异是**有意**的: 那个函数解析的是**历史裸值**
#   (metrics 为空 ⇒ `@legacy`), 而**新写入**必须标真实来源 ⇒ `@res:schema`; 否则等于给
#   新行贴一句「我是历史迁移值」的**假来源声明**(= 伪造值代缺失值)。
#   ⚠ 此分歧**尚未裁决**(`docs/evidence-20260919-review.md` 发现 ⑤A): 迁移侧标的是
#   「来源不可考」, 写入侧标的是「本次 schema 失败」—— 语义重叠但标签不同。
ST_REJECT_SCHEMA = "rejected@res:schema"   # _record_failed: schema 非法 / 回测崩溃
ST_REJECT_A4     = "rejected@res:A4"       # _screening: A4 作弊 / 冗余拦截

# 拒绝来源 → 统一枚举(#357)。裸 `rejected` 是**非法终态**: 它抹掉来源, 让下游无法区分
# 「多闸门判 FAIL」「作弊拦截」「schema 非法/崩溃」。
# ⚠⚠ 09-19 订正 —— **本表当前无任何运行时消费者**(全项目只有此处定义):
#   · 本模块内无引用;
#   · `scripts/migrate_357_bridge.py:27-30` 只 import `json/sqlite3/sys/pathlib`, **从不 import 本表**。
#   **设计文档已查**(四处的原文均**未**声明「本表刻意无消费者」, 故不属「设计如此」):
#     ① 本文件上一条注释(`:804`) —— 称「写入侧与迁移侧**共用**这一张表」= 使用声明, 且与实际不符
#     ② `_resolve_rejected_status` docstring(`:820`) —— 自述「两处**必须同步改**」= 自认靠人工同步
#     ③ `docs/factor-357-migration-plan.md:28` —— 只说枚举「已落地」, **未指定本表为真源**
#     ④ `config/` —— `grep rejected config/` **无输出**
#   ⇒ 结论: 口径实际散在**三处**(本表 / `_resolve_rejected_status` 硬编码 / 迁移脚本的 SQL 谓词),
#     而本表既不是真源也无消费者 ⇒ **声明与实际不符**, 非「设计如此」。
#   真正在跑的映射逻辑**硬编码**在 `_resolve_rejected_status` 里; 迁移脚本**自己另写了一份**
#   SQL 谓词。⇒ **三处口径只靠人工同步, 没有任何机制保证**。
#   原注释「**写入侧与迁移侧共用这一张表**」**不实**, 在此订正。
#   ⇒ 待办: 要么让本表成为唯一真源(由 `_resolve_rejected_status` 消费它), 要么删除以免误导。
#   证据: `docs/evidence-20260919-review.md` 发现 ⑤C。
_REJECT_SOURCES = (
    ("作弊", "rejected@res:A4"),      # _screening 拦截(_record_failed 不带此词)
    (None,  "rejected@legacy"),       # metrics 为空且非作弊 = schema 非法 / 回测崩溃
    (None,  "rejected@res:A1"),       # 其余(有 metrics) = A1 多闸门判决 FAIL
)


def _resolve_rejected_status(row: tuple | None) -> str:
    """把裸 `rejected` 解析成带来源的合法枚举值(修 09-17 #7)。

    判据顺序不可换: 先看作弊前缀(A4), 再看 metrics 是否为空(legacy), 剩下的才是 A1。
    与 `scripts/migrate_357_bridge.py` 的三分 UPDATE 同源 —— 两处必须同步改。

    ⭐ 2026-09-30（账本 `A9`，用户授权裁；取**方案①**）—— **订正 `@legacy` 的定义**：
      原表述（`docs/factor-357-migration-plan.md:45`）写的是「**真正无法追溯**」——
      ⚠ 而这是**它名字的含义**，⛔ 不是**它实际的用法** ✓
      ⇒ ⭐ **`@legacy` 的实际含义 = 「迁移期【推断】为 schema 类、来源未被直接记录」** ✓
    ⭐⭐ **两个标签各自携带不同的【认识论地位】，这才是它们该分开的理由**：
      · `rejected@res:schema` = 「**我们的代码**因 schema 失败写了这一行」 ⇒ ⭐ **知道**
        （写入方即当事方）✓
      · `rejected@legacy`      = 「这是旧行，来源**未被直接记录**，只是**从形状推断**是 schema 类」
        ⇒ ⭐ **推断** ✓
      ⇒ ⛔ **故方案②（统一成 `@res:schema`）被否**：⭐ 那会把**推断**冒充成**知道**
        （⚠ 把弱证据说成强的）✓
    ⚠ **真正的「无从判定」是另一支**：`row is None`（下面的 `:1093`）—— ⭐ 那一支才是真·未知 ✓
      ⚠ 即：**`@legacy` 这一名字曾被当成两种东西用**（(a) 来源不可考 / (b) 迁移期推断），
      ⭐ 而本笔把它钉在 **(b)** 上 ✓
    """
    if row is None:
        return "rejected@legacy"
    reason_raw, metrics_raw = (row[0] or ""), row[1]
    if "作弊" in reason_raw:
        return "rejected@res:A4"
    if metrics_raw is None:
        return "rejected@legacy"
    return "rejected@res:A1"


def set_status(rid: int, status: str, reason: str = "", logic: int | None = None):
    _init_db()
    c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
    if status == "rejected":
        # ⚠ 原实现直接写裸 `rejected`(本行) —— 与 #357 枚举不一致, 每写一次就产生一条
        # `rejected@unknown` 类债务, 且让 `--report rejected`(精确匹配)永远查不到东西。
        row = c.execute("SELECT reject_reason, metrics FROM factor_hypotheses WHERE id=?",
                        (rid,)).fetchone()
        resolved = _resolve_rejected_status(row)
        c.close()
        return set_status(rid, resolved, reason, logic=logic)
    if logic is not None:
        c.execute("UPDATE factor_hypotheses SET status=?, reject_reason=?, logic_score=? WHERE id=?",
                  (status, reason, logic, rid))
    else:
        c.execute("UPDATE factor_hypotheses SET status=?, reject_reason=? WHERE id=?",
                  (status, reason, rid))
    c.commit(); c.close()
    print(f"已设置 [{rid}] -> {status}"
          + (f" (逻辑一致性 {logic}/5)" if logic is not None else "")
          + (f" (原因: {reason})" if reason else ""))


# ── CLI ─────────────────────────────────────────────────────────────────────

def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--propose", type=int, help="提 N 条假设并回测落库")
    ap.add_argument("--horizon", type=int, default=5)
    ap.add_argument("--report", nargs="?", const="all", help="打印报告(all/pending/approved/rejected)")
    ap.add_argument("--dead", action="store_true", help="打印证伪清单(否决信号: 已 FAIL 的因子×方向)")
    ap.add_argument("--approve", type=int, help="通过某 id")
    ap.add_argument("--reject", type=int, help="否决某 id")
    ap.add_argument("-r", "--reason", default="", help="否决原因(回喂 LLM)")
    ap.add_argument("--logic", type=int, help="逻辑一致性评分 1~5(人审)")
    args = ap.parse_args()

    if args.propose:
        run(args.propose, horizon=args.horizon)
    elif args.report:
        print(report(args.report))
    elif args.dead:
        import json as _json
        print(_json.dumps(dead_factors(), ensure_ascii=False, indent=2))
    elif args.approve:
        set_status(args.approve, "approved", logic=args.logic)
    elif args.reject:
        set_status(args.reject, "rejected", args.reason, logic=args.logic)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
