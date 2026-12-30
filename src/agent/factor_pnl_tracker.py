"""日频因子 P&L 追踪器 (task #139 → #148 泛化) — 观察层活体记账, 隔离执行轨。

把 docs/observation-tracker-config.json 里冻结的 N 个观察因子的叠加(每个因子可选若干
权重型干预), 从「一次性回测」变成「日频可前向追加的纸面账本」。每条记录只用昨日及以前
信息(无前视, 权重函数全部 shift(1))。记账表 observation_factor_pnl 与 execution_track /
portfolio_2 / main_paper 完全隔离 —— 只读因子原始序列, 只写自己的表, 不碰任何执行账本。

关键口径(必须诚实): 账本的 net 是「h=20 重叠窗口超额净收益」(每行=篮子形成日的 20 日向前
超额), 不是标准日频 mark-to-market。前向观察从「回测窗口之后的新交易日」开始累积 —— 尾部
~h 行 net=NULL(20 日向前尚未走完), 1-3 月后 status() 才是有意义的前向对账。

每日盘后 rebuild(refresh=True): 全量重算每因子横截面(不是读冻结 npz 快照), 覆盖写入账本。
12 条观察(**5 因子** × variant × horizon; 见 `_load_factors`) 重活, 由 web_server 以独立子进程
派发(不占 web_server 内存, OOM 隔离)。

用法:
  python -m src.agent.factor_pnl_tracker rebuild   # 重建全历史账本(幂等, refresh 全量重算)
  python -m src.agent.factor_pnl_tracker status    # 对账: 账本 realized vs 观察配置预期
"""
from __future__ import annotations

import gc
import json
import os
import sqlite3
import sys
from datetime import date, datetime

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri
from src.simulation.execution_ledger import DB

TABLE = "observation_factor_pnl"
CONFIG = "docs/observation-tracker-config.json"


# ── 观察配置: 单一事实源读 JSON, 避免与 docs/observation-tracker-config.json 漂移 ──
def _load_config() -> dict:
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


def _load_factors() -> list:
    """读取 N 因子观察配置, 返回 [{name, direction, horizon, overlay, expected}]。

    horizon 默认取全局 cfg["horizon"], 因子条目可用 "horizon" 字段覆盖(09-08 #4 观察层
    h=10/20/60 下沉, 让 ma_filter「结构」在前向多档 horizon 可交叉验证)。"""
    cfg = _load_config()
    default_h = int(cfg["horizon"])
    out = []
    for f in cfg["factors"]:
        out.append({
            "name": f["name"], "direction": f["direction"],
            "variant": f.get("variant"),
            "horizon": int(f.get("horizon", default_h)),
            "overlay": f.get("overlay") or [],
            "expected": f.get("expected"),
            # ⚠ 09-20: 这两个字段必须**被读到**才有意义 —— 否则 add_observation 写进去的
            #   `trigger`/`entry_mode` 就是**零消费者**(= 死代码 + 说谎的注释)。
            #   读者 = `status()` 的分层汇总(按来源/登记方式分组) + 每因子条目。
            #   既有 12 条是 09-20 前冻结的, 无这两字段 ⇒ 报 `"legacy_frozen"`。
            "trigger": f.get("trigger"),
            "entry_mode": f.get("entry_mode") or "legacy_frozen",
        })
    return out


def _ledger_key(f: dict) -> str:
    """账本主键: 区分「因子 × variant × horizon」。variant 区分同一因子的多个叠加变体
    (如 dt_inst_net 的 ma_filter vs ma_filter_kelly), h 区分持有期(09-08 #4 观察层 h=10/20/60)。
    无 variant 时退化为 name:h(裸因子 baseline)。"""
    v = f.get("variant")
    base = f"{f['name']}:{v}" if v else f["name"]
    return f"{base}:h{f['horizon']}"


# ── 观察层「动态追加」(09-19, 用户指示: 走**动态**而非冻结快照) ──────────────
# ⚠ 「动态」的正确形态 = **分批预注册(append-only cohort)**, 不是「一个可变列表」。
#   预注册的实质是 `freeze_signal_date`：「在这一天之前我就定了要观察它」。
#   一旦允许改/删旧条目, 就退化成「看到谁表现好就加进来」= **事后挑选**,
#   观察层的全部 OOS 对账**作废**。⇒ 本 API 三条硬规矩:
#     ① **只追加**; 同 (name, variant, horizon) 重复 ⇒ **直接拒绝**(预注册不可改);
#     ② `freeze_signal_date` **自动打今天** —— 调用者**不能**伪造过去日期;
#     ③ 每条自带 `added_by`/`added_at`, 旧条目**一字不改**。
#
# ⚠⚠ **多重检验成本(显式报出, 不静默)**：死区判定的 `DZ_DEFAULTS["k_exit"]=2.5` 是按
#   「**4 个** expected(全是 dt_inst_net 变体、高度相关)」标定的 Bonferroni。
#   **观察集变大 ⇒ 同一个 k_exit 不再保守**。本函数**不擅自改 k_exit**(会动既有死区判决),
#   而是**大声报出**族大小与既有标定基数, 由调用者决定。见 [[work-style-forward-looking]]。
#
# ⚠ 另一处「两处漂移」的防堵：观察集(config) 与因子状态源(`factor_registry.observing`)
#   原本**互不知道** —— 09-19 实测 registry 说 5 个 observing 而 config 有 12 条。
#   ⇒ 本函数在追加后**同时**把该因子置为 `observing`, 让**一个写者维护两者**。

_DZ_KEXIT_CALIBRATED_FOR = 4   # DZ_DEFAULTS["k_exit"]=2.5 的标定基数(见 :287 注释)
# 硬上限: 带 expected 的条目超过它 ⇒ **拒绝追加**(不是只警告)。
# 理由(用户 09-20 指示「完善接入 pass 的缺陷问题」的缺陷④): 警告会被忽略 ⇒ 多重检验静默失效。
# 取值 = 2× 标定基数, 越过即要求人工重标定 k_exit 后才继续。
_MAX_EXPECTED_ENTRIES = 8


def _norm_obs_key(e: dict, default_h: int) -> tuple:
    """(name, variant, horizon) 归一化 —— 缺省 horizon 取全局, 与 `_load_factors` 同口径。"""
    return (e.get("name"), e.get("variant"), int(e.get("horizon", default_h)))


def add_observation(name: str, direction: str, kind: str, why: str, *,
                    variant: str | None = None, horizon: int | None = None,
                    overlay: list | None = None, expected: dict | None = None,
                    trigger: str = "manual", entry_mode: str | None = None,
                    is_context: dict | None = None, who: str = "manual") -> dict:
    """**追加**一条观察层条目(append-only)。返回 {ok, ...}。

    `expected`   = 前向期望(scharpe/t_nw/net/maxDD…)。传 None = 只判方向不判点预测。
    `trigger`    = **谁把它放进来的**: `"PASS"` / `"NARROW"` / `"manual"`。
                   ⚠ 必需(缺陷③): `observing` 状态可来自 PASS 或 NARROW, 不记来源就**无法分口径对账**。
    `entry_mode` = `"preregistered"`(观察**之前**就定了, 真预注册) /
                   `"post_hoc_forward"`(看过回测**之后**才登记, 只做前向观察)。
                   ⚠ 缺省按 `expected` 是否给出来推, 但**调用者可显式覆盖** ——
                   因为「PASS 进观察层」**天然是事后**(缺陷②): PASS 是跑完回测才知道的。
    `is_context` = 判决上下文(verdict/failed_gates/dsr…) ⇒ 让 OOS 对账**看得见当初怎么被选进来的**(缺陷⑥)。

    ⚠ **写回会规范化 JSON 格式**（`json.dump(indent=2)`）—— 它会把原先**单行内联**的嵌套结构
    （如 `"overlay": [{"name": "ma_filter", "param": 115.0}]`）展开成多行。**语义完全不变**
    （已实测 `json.loads(往返) == json.loads(原文)`），但**整份文件会重排**。
    ⇒ 这个文件已于 **2026-09-20 一次性规范化**（149→213 行），此后**往返幂等**（实测 `读→dump→比 == True`），
      故**后续每次追加的 diff 只含新增条目**，不再有全局重排噪声。
    """
    cfg = _load_config()
    default_h = int(cfg["horizon"])
    h = default_h if horizon is None else int(horizon)

    # ① 预注册不可改: 同 key 已存在 ⇒ 拒绝
    for e in cfg.get("factors", []):
        if _norm_obs_key(e, default_h) == (name, variant, h):
            return {"ok": False, "reason": "已存在同 (name,variant,horizon) 条目 ⇒ 拒绝"
                                           "(预注册不可改, 只能追加新 cohort)", "key": (name, variant, h),
                    "existing_freeze_signal_date": e.get("freeze_signal_date")
                                                   or cfg.get("freeze_signal_date")}

    # 缺陷④硬闸: 带 expected 的条目超上限 ⇒ **拒绝**（不再只警告 —— 警告会被忽略）
    n_exp_now = sum(1 for e in cfg.get("factors", []) if e.get("expected"))
    if expected is not None and n_exp_now >= _MAX_EXPECTED_ENTRIES:
        return {"ok": False,
                "reason": (f"带 expected 的观察条目已达 {n_exp_now} ≥ 上限 {_MAX_EXPECTED_ENTRIES} ⇒ 拒绝追加。"
                           f"k_exit=2.5 是按 {_DZ_KEXIT_CALIBRATED_FOR} 条标定的 Bonferroni, 再加会让多重检验静默失效。"
                           f"请先人工重标定 k_exit 再继续。"),
                "n_with_expected": n_exp_now, "cap": _MAX_EXPECTED_ENTRIES}

    entry: dict = {
        "name": name, "direction": direction, "kind": kind,
        "overlay": overlay or [],
        "expected": expected,
        "note": why,
        # ② 自动打今天 —— 调用者不可伪造
        "freeze_signal_date": date.today().isoformat(),
        # ⚠ 缺陷②: **如实命名**。PASS 是跑完回测才知道的 ⇒ 时序上不可能是真预注册。
        "entry_mode": entry_mode or ("preregistered" if expected is not None else "post_hoc_forward"),
        # ⚠ 缺陷③: 记来源 —— 否则 observing 的 PASS/NARROW 两源无法分口径对账
        "trigger": trigger,
        "added_by": who, "added_at": datetime.now().isoformat(timespec="seconds"),
    }
    if is_context:
        entry["is_context"] = is_context      # ⚠ 缺陷⑥: 判决上下文, 让 OOS 对账看得见筛选过程
    if variant:
        entry["variant"] = variant
    if h != default_h:
        entry["horizon"] = h

    cfg.setdefault("factors", []).append(entry)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    # ③ 状态源同步: 该因子在登记簿里置 observing(一个写者维护两处)
    reg = {"ok": None, "reason": "未同步"}
    try:
        from src.agent import factor_registry as fr
        fr.register(name, fr.OBSERVING, who, f"[观察层追加] {why}", note=why)
        _st = (fr.states().get(name) or {}).get("state")
        reg = {"ok": _st == fr.OBSERVING,
               "state": _st,
               "reason": "已置 observing" if _st == fr.OBSERVING
                         else f"状态为 {_st!r}(非 observing) —— 请查干预记录"}
    except Exception as e:                                    # 状态同步失败不吞: 报出来
        reg = {"ok": False, "reason": f"registry 同步异常: {type(e).__name__}: {e}"}

    # ④ 多重检验成本: 报出(不只警告 —— 超上限已在写之前硬拒)
    n_exp = sum(1 for e in cfg["factors"] if e.get("expected"))
    warn = None
    if n_exp > _DZ_KEXIT_CALIBRATED_FOR:
        warn = (f"⚠ 观察集带 expected 的条目 = {n_exp}, **超过** k_exit=2.5 的标定基数 "
                f"{_DZ_KEXIT_CALIBRATED_FOR} ⇒ 该 Bonferroni 不再保守（已达上限 "
                f"{_MAX_EXPECTED_ENTRIES} 时会直接拒绝追加）。**未自动改 k_exit**(会动既有死区判决)。")
    return {"ok": True, "entry": entry, "key": (name, variant, h),
            "n_factors": len(cfg["factors"]), "n_with_expected": n_exp,
            "k_exit_calibrated_for": _DZ_KEXIT_CALIBRATED_FOR,
            "cap_expected": _MAX_EXPECTED_ENTRIES, "warn": warn,
            "registry_sync": reg}


# 同 (factor,direction,h) 只全量重算一次: 12 条观察里 dt_inst_net h20 出现 3 次(ma_filter/
# ma_filter_kelly/bare)、h10/h60 各 2 次、smart_analyst 2 次, 各自 refresh=True 全量重算 = 5 次
# 冗余横截面重算(每次 ~107s)。memo 化后 rebuild 只做 7 次重算覆盖 12 条。每次 rebuild() 起手清空。
_BT_MEMO: dict = {}


def _backtest_cached(name: str, direction: str, h: int):
    k = (name, direction, h)
    if k not in _BT_MEMO:
        _BT_MEMO[k] = pt._backtest_factor(name, direction, h, refresh=True, with_tail=True)
    return _BT_MEMO[k]


_BUSY_TIMEOUT_MS = 5000          # 轻量路径: 交互式 status / 查询, 等太久反而像卡死
# 重活路径: rebuild 逐因子「算一行 → 删旧 key → 插入 → commit → gc」, 全程 ~26min,
# **每一次 commit 都要重新拿写锁**。09-16 18:31 就是在这条路径上被 `database is locked`
# 打死的(修 #1): 当时 5s 的预算被并发写者挤爆 → 整轮 rebuild 失败 → 观察层停更一天。
# 已知并发写者: zzshare_semantic(18:30, 写观察层)、qfq_daily。前者**不在** web_server
# 现有的 `_factor_pnl_running`/`_post_market_running` 互斥覆盖内 —— 见 backlog #1。
# 这里把预算提到 60s: 只是「等更久」, 不改正确性; 对 26min 的长活而言等待才是对的。
_BUSY_TIMEOUT_MS_HEAVY = 60000


def _conn(heavy: bool = False):
    c = sqlite3.connect(DB)
    c.execute(f"PRAGMA busy_timeout={_BUSY_TIMEOUT_MS_HEAVY if heavy else _BUSY_TIMEOUT_MS}")
    return c


def _ensure_table(c):
    # 泛化 schema: 每因子一行/日; weights 存 {干预名: 当日权重} JSON(保留 live 可观测性),
    # w_final 是叠加后的最终仓位权重, weighted = net × w_final, cum_nav 是完整长度权益曲线。
    # 非破坏性(CREATE IF NOT EXISTS): status() 只读, 不得 DROP 表。
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS {TABLE} (
            factor TEXT NOT NULL,
            date TEXT NOT NULL,
            net REAL,
            weights TEXT,
            w_final REAL,
            weighted REAL,
            cum_nav REAL,
            PRIMARY KEY (factor, date)
        )""")


def _reset_table(c):
    """rebuild 专用: 迁移旧 schema(ma_filter_w/kelly_w)→新 schema(weights JSON)。全量重算, 直接 DROP 重建。"""
    c.execute("DROP TABLE IF EXISTS " + TABLE)
    _ensure_table(c)


def _factor_rows(f: dict) -> list:
    """单因子: refresh 全量重算横截面 → 叠加权重 → 生成日频记账行。"""
    name, direction, h = f["name"], f["direction"], f["horizon"]
    key = _ledger_key(f)
    net, dates, market, _ = _backtest_cached(name, direction, h)
    inp = pt._prep_inputs(net, dates, market, h)  # 显式传 h: 自身态 roll_* 需 shift(h) 对齐前向收益(防 look-ahead, h=60 尤其)
    w_components = {}
    w_final = np.ones(len(net))
    for layer in f["overlay"]:
        w = pt._weight(layer["name"], float(layer["param"]), inp)
        w_components[layer["name"]] = w
        w_final = w_final * w
    net_safe = np.nan_to_num(net, nan=0.0)   # 早期无篮子 / 尾部未走完 → 0, 零权重期持平
    weighted = net_safe * w_final
    nav = np.cumprod(1.0 + weighted)
    rows = []
    for i, d in enumerate(dates):
        net_val = None if np.isnan(net[i]) else float(net[i])
        wj = {ln: float(w_components[ln][i]) for ln in w_components}
        rows.append((key, pd.Timestamp(d).strftime("%Y-%m-%d"),
                     net_val, json.dumps(wj),
                     float(w_final[i]), float(weighted[i]), float(nav[i])))
    return rows


def rebuild() -> int:
    """重建全历史账本(幂等): refresh=True 全量重算每因子(同 factor×h 只算一次), 覆盖写入。返回写入行数。

    09-09 OOM 修复: 旧版把 12 条观察的行全部堆进 all_rows 再 DROP+一次性 executemany —— 每因子
    _backtest_factor 会加载 ~7.5GB qfq df 并 .copy() 翻倍, 若 7 个唯一因子连续重算, object 列内存
    跨因子累积 → RSS 冲到 11GB+ 被 OOM kill。改为逐因子「算一行→删旧 key→插入→commit→gc.collect()」:
    (1) 每因子落盘即持久(部分进度可见, 不怕中途被杀); (2) gc.collect() 强制回收上一因子的 7.5GB
    df(object 列不经 Python 引用计数即时返还 OS)。幂等: 重复 rebuild 覆盖同 key, 无副作用。"""
    _BT_MEMO.clear()
    factors = _load_factors()
    keys = {_ledger_key(f) for f in factors}
    c = _conn(heavy=True)   # 修 #1: 26min 反复拿写锁, 需要长 busy_timeout
    try:
        _ensure_table(c)
        # 清理不在新配置的旧 key(如旧版裸名 dt_inst_net 无 :h 后缀), 避免 stale 行残留。
        existing = {r[0] for r in c.execute(f"SELECT DISTINCT factor FROM {TABLE}").fetchall()}
        for stale in existing - keys:
            c.execute(f"DELETE FROM {TABLE} WHERE factor=?", (stale,))
            c.commit()
        total = 0
        # ⭐ 2026-10-14 OOM 修复（账本 `1` 复发）：web_server.stdout.2026-10-14.log:3722
        #   `ArrayMemoryError: Unable to allocate 4.86 GiB for an array with shape (59, 11050394)
        #    and data type float64`（ev=factor_pnl）。
        #   根因 = `pt._bt_for(h)` 把 `FactorBacktester`（内含 qfq 面板；`_data()` 2026-10-10 实测
        #   5,386MB，2026-10-14 我实测加载途中 RSS 已达 5.83GB）按 h 缓存进模块级 `_BT_BY_H`
        #   且**从不清理**；本配置有 h=10/20/60 **三个** horizon（docs/observation-tracker-config.json
        #   {20:8,10:2,60:2}）⇒ 3×~5.4GB≈16GB 常驻 ⇒ 16.8GB 机器上 `_data()` 的
        #   `df[df.date < delist]` 帧分配（4.86GB）OOM。
        #   ⇒ **按 horizon 排序分组，换档时清空 `_BT_BY_H`** ⇒ 常驻面板 ≤1（~5.4GB）。
        #   ⚠ 语义不变：每因子独立（DELETE+INSERT 同 key）· `_BT_MEMO` 键含 h · 写入顺序不影响结果。
        _cur_h = None
        for f in sorted(factors, key=lambda x: (x["horizon"], _ledger_key(x))):
            if f["horizon"] != _cur_h:
                pt._BT_BY_H.clear()   # 换 horizon ⇒ 释放上一档 qfq 面板（防 3 档常驻 OOM）
                _cur_h = f["horizon"]
            key = _ledger_key(f)
            rows = _factor_rows(f)
            c.execute(f"DELETE FROM {TABLE} WHERE factor=?", (key,))
            c.executemany(
                f"INSERT INTO {TABLE} (factor,date,net,weights,w_final,weighted,cum_nav)"
                " VALUES (?,?,?,?,?,?,?)", rows)
            c.commit()
            total += len(rows)
            gc.collect()
        return total
    finally:
        c.close()


def _metrics_from_ledger(weighted: np.ndarray, held_mask: np.ndarray, h: int) -> dict:
    """与 param_tuner._eval 同口径: held_mask = (w_final>0), 只对持仓期算, 非重叠 maxDD。"""
    held = np.asarray(weighted, dtype=float)[held_mask]
    held = held[~np.isnan(held)]
    n = len(held)
    if n < 30:
        return {"sharpe": None, "max_dd": None, "t_nw": None, "keep": None}
    mean = float(held.mean()); std = float(held.std(ddof=1))
    t_nw, _ = ri.newey_west_t(held, h)
    nonoverlap = held[::max(1, h)]
    nav = np.cumprod(1.0 + nonoverlap)
    max_dd = float((1.0 - nav / np.maximum.accumulate(nav)).max())
    return {"sharpe": round(mean / std, 4) if std > 0 else None,
            "max_dd": round(max_dd, 4), "t_nw": round(float(t_nw), 3),
            "keep": round(float(held_mask.sum()) / max(len(weighted), 1), 3)}


def status() -> dict:
    """对账: 每因子按 freeze_signal_date 拆 in-sample / out-of-sample, 只对 OOS 判漂移。

    IS(≤freeze): 冻结点及以前, 应能复现 expected(口径自检)。
    OOS(>freeze 且 net 非空): 前向新观察, 与 expected 对比判漂移。
    尾部 net=NULL(前向窗口尚未走完)不参与 OOS 指标 —— 那是「未实现」不是「已实现」。

    循环漂移修复(09-08): 旧版 realized 用全样本重算 = expected 同源, 永远≈expected 判不出漂移;
    现在 OOS 只取冻结点之后**已实现**的 net, 样本不足 30 个已实现信号日时继续 OBSERVING, 不硬判。
    """
    cfg = _load_config()
    freeze = cfg.get("freeze_signal_date")
    factors = _load_factors()
    c = _conn()
    try:
        _ensure_table(c)
        rows = c.execute(
            f"SELECT factor, date, net, weighted, w_final FROM {TABLE}").fetchall()
    finally:
        c.close()
    if not rows:
        return {"verdict": "EMPTY", "note": "账本为空, 先 rebuild", "factors": []}
    by_factor: dict[str, list] = {}
    for r in rows:
        by_factor.setdefault(r[0], []).append(r)
    out = []
    for f in factors:
        key = _ledger_key(f)
        frows = sorted(by_factor.get(key, []), key=lambda r: r[1])
        if not frows:
            out.append({"factor": key, "verdict": "NO_DATA",
                        "realized_is": None, "realized_oos": None, "oos_n": 0,
                        "expected": f["expected"], "drift": [],
                        # ⚠ 09-20: 这一支也必须带 —— 只给「有数据」那支加会导致
                        #   分层汇总把 NO_DATA 的条目全记成 None（我第一版就漏了这支,
                        #   被 tests/test_add_observation.py::test_status_reports_trigger_breakdown 抓到）
                        "trigger": f.get("trigger"), "entry_mode": f.get("entry_mode")})
            continue
        is_rows = [r for r in frows if (freeze is None or r[1] <= freeze)]
        oos_rows = [r for r in frows
                    if freeze is not None and r[1] > freeze and r[2] is not None]

        def _m(rows_):
            if not rows_:
                return None
            w = np.array([r[3] for r in rows_], dtype=float)
            mask = np.array([r[4] for r in rows_], dtype=float) > 0
            return _metrics_from_ledger(w, mask, f["horizon"])

        m_is = _m(is_rows)
        m_oos = _m(oos_rows)
        exp = f["expected"]
        oos_n = len(oos_rows)
        drift = []
        if exp:
            if m_oos is not None and m_oos.get("sharpe") is not None:
                # sharpe 判漂移: 预期已是去膨胀前向值(IS-1SE), 再留 0.15 缓冲。
                if exp.get("sharpe") and m_oos["sharpe"] < exp["sharpe"] - 0.15:
                    drift.append(f"OOS sharpe {m_oos['sharpe']} 显著低于预期 {exp['sharpe']}")
                # maxDD 判漂移: expected.maxDD 仍是 IS 值(未去膨胀, maxDD 无 Lo-SE 干净去膨胀法),
                # OOS 天然更高 → 用相对阈值(翻倍才算漂移)而非绝对 +0.05, 避免 OOS 必超 IS 误报。
                if (exp.get("maxDD") and m_oos["max_dd"] is not None
                        and m_oos["max_dd"] > exp["maxDD"] * 2.0):
                    drift.append(f"OOS maxDD {m_oos['max_dd']} 翻倍于预期(IS) {exp['maxDD']}")
            verdict = "BROKEN" if drift else ("OBSERVING" if oos_n < 30 else "ON_TRACK")
        else:
            verdict = "OBSERVING"  # 裸因子(无 expected): 有账本数据即前向观察中, 不判漂移
        out.append({"factor": key, "verdict": verdict, "oos_n": oos_n,
                    "realized_is": m_is, "realized_oos": m_oos,
                    "expected": exp, "drift": drift,
                    # ⚠ 09-20: 来源/登记方式 —— 让「PASS 进的」与「NARROW 进的」在 OOS 对账里**可分层**
                    "trigger": f.get("trigger"), "entry_mode": f.get("entry_mode")})
    # ⚠ 09-20 缺陷⑥/③ 的**真读者**: 按来源×登记方式分层报出。
    #   没有这一段, add_observation 写进去的 trigger/entry_mode 就是零消费者(死字段)。
    by_trigger: dict[str, int] = {}
    by_mode: dict[str, int] = {}
    for e in out:
        by_trigger[str(e.get("trigger"))] = by_trigger.get(str(e.get("trigger")), 0) + 1
        by_mode[str(e.get("entry_mode"))] = by_mode.get(str(e.get("entry_mode")), 0) + 1
    return {"verdict": "OK", "freeze_signal_date": freeze, "factors": out,
            "by_trigger": by_trigger, "by_entry_mode": by_mode,
            "caveat": ("⚠ `post_hoc_forward` = **看过回测之后**才登记的(如接 PASS) ⇒ "
                       "本层 OOS 失败率**不能当无偏估计**(样本已被 IS 筛过)。"
                       "只有 `preregistered` 的条目才是真预注册。")}


# ── 活体死区控制 (09-09) ────────────────────────────────────────────────────
# 把 status() 的「单点固定阈值漂移判定」升级为「SE 派生经济死区 + 双阈值滞回状态机」。
# 铁律: 观察层 record-only —— BROKEN 只写生死簿死亡证 + 阻断未来接线, 不碰任何执行账本。
#
# 为什么不是「固定 0.15 悬崖」(09-09 定案):
#   OOS sharpe 是滚动估计, SE ∝ 1/√n_eff。n_eff=30 时 SE≈0.19 > 0.15 → 纯噪声 bad week 就
#   触发 BROKEN, 下月弹回 = 追噪声。死区 = 带内不动(经济 floor 吸收噪声), 掉出才调(双阈值滞回)。
#   缺陷对齐: ①n_eff 用 NW(≈n_raw/h) 非日历日(重叠窗口 ρ₁≈0.95, 直接 n 会低估 SE ~4.5x);
#   ②maxDD 无闭式 SE → 本模块不做 maxDD 闸, 只报诊断; ③经济 floor 防「带随 n 收窄=强制衰减器」
#   (统计显著≠经济显著); ④双阈值(脱出 k_exit / 回带 k_reenter)防横跳; ⑤多重检验: 4 个 expected
#   全是 dt_inst_net 变体高度相关, 真校正 <4, k_exit=2.5 取保守 Bonferroni。
DEADZONE_TABLE = "observation_deadzone_state"
DEATHS_JSON = "docs/observation-deadzone-deaths.json"

DZ_DEFAULTS = {
    "floor": 0.10,        # 经济 floor: OOS sharpe 跌破此线=经济不划算(绝对, 不追锚)
    "k_exit": 2.5,        # 脱出 SE 倍数(上界 CI < floor 才判死; ≈Bonferroni 4 因子保守)
    "k_reenter": 1.0,     # 回带 SE 倍数(下界 CI > floor 才复活; 双阈值滞回)
    "min_bets": 20,       # 最小独立下注数(NW n_eff), 不足=OBSERVING 不判(30 日行=1.5 下注的坑)
    "k_confirm": 2,       # 连续 N 次盘后判定同向才翻转(滞回)
}


def _ensure_deadzone_table(c):
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS {DEADZONE_TABLE} (
            factor TEXT PRIMARY KEY,
            state TEXT NOT NULL,
            consec_out INTEGER NOT NULL DEFAULT 0,
            consec_in INTEGER NOT NULL DEFAULT 0,
            anchor REAL,
            oos_sr REAL,
            oos_se REAL,
            n_bets INTEGER,
            last_date TEXT,
            death_reason TEXT,
            updated_at TEXT
        )""")


def _oos_stats(frows: list, freeze: str | None, h: int) -> tuple:
    """OOS 已实现序列的 (sr, se, n_bets, n_raw)。

    - 只取部署日(w_final>0)的 weighted(=net×w_final), 与 _metrics_from_ledger 同口径;
    - sr = mean/std 点估计(重叠/非重叠点估计一致, 差别只在 n_eff);
    - n_bets = NW 有效下注数(n·g0/s, 复用 regime_invariance.newey_west_t, ≈n_raw/h);
    - se = Lo2002 √((1+0.5SR²)/n_bets)。
    """
    w = np.array([r[3] for r in frows
                  if freeze and r[1] > freeze and r[2] is not None and r[4] > 0], dtype=float)
    w = w[~np.isnan(w)]
    n_raw = len(w)
    if n_raw < 2:
        return None, None, 0, n_raw
    sd = float(w.std(ddof=1))
    if sd <= 0:
        return None, None, 0, n_raw
    sr = float(w.mean() / sd)
    # NW n_eff: 复用 _n_eff 同源逻辑(v.var()/var_mean)。注意 h>20 时 newey_west_t 钳到 MAX_LAG=20,
    # h=60 的 n_bets 会略乐观(该因子 config 已标注「最薄一档」)。
    _, var_mean = ri.newey_west_t(w, h)
    if var_mean and var_mean > 0 and np.isfinite(var_mean):
        n_bets = max(int(round(float(w.var()) / var_mean)), 1)
    else:
        n_bets = max(n_raw // max(h, 1), 1)
    se = float(np.sqrt((1.0 + 0.5 * sr * sr) / n_bets))
    return sr, se, n_bets, n_raw


def _transition(prior: dict, sr, se, n_bets: int, anchor, dz: dict) -> dict:
    """双阈值滞回状态机: OBSERVING / ON_TRACK / DRIFTING / BROKEN。"""
    floor = dz["floor"]; k_exit = dz["k_exit"]; k_reenter = dz["k_reenter"]
    min_bets = dz["min_bets"]; k_confirm = dz["k_confirm"]
    state = prior.get("state", "OBSERVING")
    consec_out = int(prior.get("consec_out", 0))
    consec_in = int(prior.get("consec_in", 0))
    reason = None
    if n_bets < min_bets or sr is None or se is None or not np.isfinite(se):
        return {"state": "OBSERVING", "consec_out": 0, "consec_in": 0, "reason": None}
    kill = (sr + k_exit * se) < floor        # 上界 CI 跌破 floor → 自信经济死
    recover = (sr - k_reenter * se) > floor  # 下界 CI 站稳 floor → 自信恢复
    decay = (anchor is not None) and (sr + k_exit * se) < anchor  # 显著低于锚(仍可能>floor)
    if decay:                                  # decay 含 kill(kill ⇒ 上界CI<floor<anchor ⇒ 也<anchor)
        consec_out += 1; consec_in = 0
    elif recover:
        consec_out = 0; consec_in += 1
    else:
        consec_out = 0; consec_in = 0        # 缓冲带内: 保持现态
    if state == "BROKEN":
        if recover and consec_in >= k_confirm:
            state = "ON_TRACK"; reason = "复活(回到 floor 上方)"
    elif kill and consec_out >= k_confirm:
        state = "BROKEN"
        reason = f"OOS sharpe {sr:.3f} 上界CI<floor {floor} (经济死, 连续{consec_out}次)"
    elif decay and consec_out >= k_confirm:
        state = "DRIFTING"
        reason = f"OOS sharpe {sr:.3f} 显著低于锚 {anchor:.3f} (边缘衰减, 未跌破 floor)"
    elif recover and consec_in >= k_confirm:
        state = "ON_TRACK"
    return {"state": state, "consec_out": consec_out, "consec_in": consec_in, "reason": reason}


def _record_deaths(deaths: list):
    """写生死簿死亡证(deaths json 幂等追加) + 飞书告警。观察层 record-only, 不碰执行账本。"""
    existing = []
    if os.path.exists(DEATHS_JSON):
        try:
            existing = json.load(open(DEATHS_JSON, encoding="utf-8"))
        except Exception:
            existing = []
    today = date.today().isoformat()
    seen = {(d.get("factor"), d.get("died_at")) for d in existing if isinstance(d, dict)}
    for d in deaths:
        if (d["factor"], today) in seen:
            continue
        existing.append({
            "factor": d["factor"], "died_at": today,
            "oos_sr": d["oos_sr"], "oos_se": d["oos_se"],
            "n_bets": d["n_bets"], "anchor": d["anchor"],
            "action": "生死簿死亡证: 阻断未来接线(观察层 record-only, 未碰执行账本)",
        })
    with open(DEATHS_JSON, "w", encoding="utf-8") as fp:
        json.dump(existing, fp, ensure_ascii=False, indent=2, default=str)
    try:
        from src.utils.notify import get_notifier
        titles = ", ".join(d["factor"] for d in deaths)
        get_notifier().send("观察因子死亡(死区带 BROKEN)", titles)
    except Exception:
        pass


def deadzone() -> dict:
    """活体死区控制: 对每个有 expected 的观察因子, 用 OOS 非重叠 sharpe + NW n_eff SE 判
    「是否掉出经济死区带」, 双阈值滞回 + 连续 K 次确认后翻转状态。BROKEN → 写死亡证 + 阻断接线。
    只读账本 + 只写 deadzone 状态表 + deaths json, 不碰任何执行账本。"""
    cfg = _load_config()
    dz = dict(DZ_DEFAULTS); dz.update(cfg.get("deadzone") or {})
    freeze = cfg.get("freeze_signal_date")
    factors = [f for f in _load_factors() if f.get("expected")]
    c = _conn()
    try:
        _ensure_deadzone_table(c)
        rows = c.execute(
            f"SELECT factor, date, net, weighted, w_final FROM {TABLE}").fetchall()
        by_factor: dict[str, list] = {}
        for r in rows:
            by_factor.setdefault(r[0], []).append(r)
        out = []
        deaths = []
        for f in factors:
            key = _ledger_key(f)
            frows = sorted(by_factor.get(key, []), key=lambda r: r[1])
            anchor = (f["expected"] or {}).get("sharpe")
            sr, se, n_bets, n_raw = _oos_stats(frows, freeze, f["horizon"])
            prior = _read_state(c, key)
            if prior.get("anchor") is not None:      # 持久化锚优先(未来 re-freeze 预留)
                anchor = prior["anchor"]
            st = _transition(prior, sr, se, n_bets, anchor, dz)
            if st["state"] == "BROKEN" and prior.get("state") != "BROKEN":
                deaths.append({"factor": key, "oos_sr": sr, "oos_se": se,
                               "n_bets": n_bets, "anchor": anchor})
            last_date = frows[-1][1] if frows else None
            c.execute(f"""INSERT INTO {DEADZONE_TABLE}
                (factor,state,consec_out,consec_in,anchor,oos_sr,oos_se,n_bets,last_date,
                 death_reason,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(factor) DO UPDATE SET
                  state=excluded.state, consec_out=excluded.consec_out,
                  consec_in=excluded.consec_in, anchor=excluded.anchor,
                  oos_sr=excluded.oos_sr, oos_se=excluded.oos_se, n_bets=excluded.n_bets,
                  last_date=excluded.last_date, death_reason=excluded.death_reason,
                  updated_at=excluded.updated_at""",
                (key, st["state"], st["consec_out"], st["consec_in"], anchor,
                 sr, se, n_bets, last_date, st.get("reason"),
                 datetime.now().isoformat(timespec="seconds")))
            c.commit()
            out.append({"factor": key, "state": st["state"], "oos_sr": sr, "oos_se": se,
                        "n_bets": n_bets, "n_raw": n_raw, "anchor": anchor,
                        "consec_out": st["consec_out"], "consec_in": st["consec_in"],
                        "reason": st.get("reason")})
        if deaths:
            _record_deaths(deaths)
        return {"verdict": "OK", "freeze_signal_date": freeze, "deadzone": dz, "factors": out}
    finally:
        c.close()


def _read_state(c, factor: str) -> dict:
    r = c.execute(
        f"SELECT state, consec_out, consec_in, anchor FROM {DEADZONE_TABLE} WHERE factor=?",
        (factor,)).fetchone()
    if not r:
        return {"state": "OBSERVING", "consec_out": 0, "consec_in": 0, "anchor": None}
    return {"state": r[0], "consec_out": r[1], "consec_in": r[2], "anchor": r[3]}


# ── 条件化死区 (P4, record-only) ────────────────────────────────────────────
# 断裂 #4「deadzone 是全球式非条件式」的修复: 把 OOS 已实现样本按 4 干预轴分桶,
# 每桶独立跑同一套 SE 经济死区 + 双阈值滞回状态机。这是观察层 record-only —— 只写
# observation_deadzone_env_state 表 + 经验层死亡证, 不 gate 任何东西、不碰执行账本。
#
# 与全局 deadzone() 的关键差异: anchor=None(只判「经济 floor 死」, 不判「低于全局锚的
# 边缘衰减」)—— 桶内因子天然偏弱(如 dt_inst_net 危机桶), 用全局锚判「衰减」会误报。
# 稀疏桶 min_bets 保护 → OBSERVING 不硬判(§9 / 失败模式 #3)。
ENV_DEADZONE_TABLE = "observation_deadzone_env_state"


def _ensure_env_deadzone_table(c):
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS {ENV_DEADZONE_TABLE} (
            factor TEXT NOT NULL,
            axis TEXT NOT NULL,
            bucket TEXT NOT NULL,
            state TEXT NOT NULL,
            consec_out INTEGER NOT NULL DEFAULT 0,
            consec_in INTEGER NOT NULL DEFAULT 0,
            oos_sr REAL,
            oos_se REAL,
            n_bets INTEGER,
            last_date TEXT,
            death_reason TEXT,
            updated_at TEXT,
            PRIMARY KEY (factor, axis, bucket)
        )""")


def _read_env_state(c, factor: str, axis: str, bucket: str) -> dict:
    r = c.execute(
        f"SELECT state, consec_out, consec_in FROM {ENV_DEADZONE_TABLE} "
        "WHERE factor=? AND axis=? AND bucket=?",
        (factor, axis, bucket)).fetchone()
    if not r:
        return {"state": "OBSERVING", "consec_out": 0, "consec_in": 0}
    return {"state": r[0], "consec_out": r[1], "consec_in": r[2]}


def deadzone_env() -> dict:
    """条件化活体死区控制: 对每个观察因子 × 4 干预轴 × 各环境桶, 用 OOS 非重叠 sharpe +
    NW n_eff SE 判「该桶下是否经济死」。双阈值滞回 + 连续 K 次确认。BROKEN → 经验层死亡证。
    record-only: 只写 observation_deadzone_env_state + experience json, 不碰执行账本。

    诚实边界: OOS ~1 月 → 每桶 n_bets=0~2 < min_bets=20 → 全 OBSERVING。这是正确的
    (稀疏桶不硬判, §9), 不是 bug。价值在「OOS 累积到 20 个月时死区已是条件化的」。
    """
    cfg = _load_config()
    dz = dict(DZ_DEFAULTS); dz.update(cfg.get("deadzone") or {})
    freeze = cfg.get("freeze_signal_date")
    factors = [f for f in _load_factors() if f.get("expected")]
    c = _conn()
    try:
        _ensure_deadzone_table(c)
        _ensure_env_deadzone_table(c)
        rows = c.execute(
            f"SELECT factor, date, net, weighted, w_final FROM {TABLE}").fetchall()
        by_factor: dict[str, list] = {}
        for r in rows:
            by_factor.setdefault(r[0], []).append(r)
        out = []
        deaths = []
        for f in factors:
            key = _ledger_key(f)
            frows = sorted(by_factor.get(key, []), key=lambda r: r[1])
            if not frows:
                continue
            dates_all = [r[1] for r in frows]
            labels = ri.load_environment_labels(dates_all)   # 模块级缓存, 4 因子只扫一次
            for axis in ri.ENV_AXES:
                ax_labels = labels[axis]
                buckets = sorted({b for b in ax_labels if isinstance(b, str)})
                for bucket in buckets:
                    subset = [r for r, lb in zip(frows, ax_labels)
                              if (isinstance(lb, str) and lb == bucket)]
                    sr, se, n_bets, n_raw = _oos_stats(subset, freeze, f["horizon"])
                    prior = _read_env_state(c, key, axis, bucket)
                    # anchor=None: 只判经济 floor 死, 不判低于全局锚的衰减(桶内因子天然偏弱)
                    st = _transition(prior, sr, se, n_bets, None, dz)
                    if st["state"] == "BROKEN" and prior.get("state") != "BROKEN":
                        deaths.append({"factor": key, "axis": axis, "bucket": bucket,
                                       "oos_sr": sr, "oos_se": se, "n_bets": n_bets,
                                       "anchor": None, "cause": st.get("reason")})
                    last_date = subset[-1][1] if subset else None
                    c.execute(f"""INSERT INTO {ENV_DEADZONE_TABLE}
                        (factor,axis,bucket,state,consec_out,consec_in,oos_sr,oos_se,
                         n_bets,last_date,death_reason,updated_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                        ON CONFLICT(factor,axis,bucket) DO UPDATE SET
                          state=excluded.state, consec_out=excluded.consec_out,
                          consec_in=excluded.consec_in, oos_sr=excluded.oos_sr,
                          oos_se=excluded.oos_se, n_bets=excluded.n_bets,
                          last_date=excluded.last_date, death_reason=excluded.death_reason,
                          updated_at=excluded.updated_at""",
                        (key, axis, bucket, st["state"], st["consec_out"], st["consec_in"],
                         sr, se, n_bets, last_date, st.get("reason"),
                         datetime.now().isoformat(timespec="seconds")))
                    c.commit()
                    out.append({"factor": key, "axis": axis, "bucket": bucket,
                                "state": st["state"], "oos_sr": sr, "oos_se": se,
                                "n_bets": n_bets, "n_raw": n_raw,
                                "reason": st.get("reason")})
        if deaths:
            from src.agent import constraint_experience as ce
            ce.record_deaths(deaths)
        return {"verdict": "OK", "freeze_signal_date": freeze, "deadzone": dz,
                "cells": out}
    finally:
        c.close()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "rebuild":
        n = rebuild()
        print(f"rebuilt {TABLE}: {n} rows", flush=True)
    elif cmd == "status":
        s = status()
        print(json.dumps(s, ensure_ascii=False, indent=2), flush=True)
    elif cmd == "deadzone":
        s = deadzone()
        print(json.dumps(s, ensure_ascii=False, indent=2, default=str), flush=True)
    elif cmd == "deadzone-env":
        s = deadzone_env()
        print(json.dumps(s, ensure_ascii=False, indent=2, default=str), flush=True)
    elif cmd == "observe":
        # python -m src.agent.factor_pnl_tracker observe <name> <direction> <kind> "<why>" \
        #        [--variant V] [--horizon N] [--who W]
        argv = sys.argv[2:]
        if len(argv) < 4:
            print('用法: observe <name> <direction> <kind> "<why>" '
                  '[--variant V] [--horizon N] [--trigger PASS|NARROW|manual] '
                  '[--entry-mode preregistered|post_hoc_forward] [--who W]', flush=True)
            raise SystemExit(2)
        opt = {k: v for k, v in zip(argv[4::2], argv[5::2])}
        r = add_observation(argv[0], argv[1], argv[2], argv[3],
                            variant=opt.get("--variant"),
                            horizon=int(opt["--horizon"]) if "--horizon" in opt else None,
                            trigger=opt.get("--trigger", "manual"),
                            entry_mode=opt.get("--entry-mode"),
                            who=opt.get("--who", "manual"))
        print(json.dumps(r, ensure_ascii=False, indent=2, default=str), flush=True)
        raise SystemExit(0 if r["ok"] else 1)
    else:
        print(f"unknown cmd: {cmd} (rebuild|status|deadzone|deadzone-env|observe)", flush=True)


if __name__ == "__main__":
    main()
