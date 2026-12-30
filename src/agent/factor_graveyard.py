"""因子生死簿闸门 — 挡死已证伪的 BUY 信号源。

背景 (docs/factor-to-decision-gap.md, 2026-09-06 审计结论):
  真正在跑自动交易的信号链 (trading_daemon._scan_signals + chart_math/anomaly 追加)
  用的全是**已证伪**的量价/技术/形态因子, 而「已证明有效」的红利低波/打新/逆回购
  反而跑在一条绕开决策的平行执行轨里。本模块是那道把死因子挡在信号源之前的闸门。

语义铁律:
  - 只挡 direction == "BUY"(开新仓)。SELL(降敞口)永远放行 —— 卖不需要 edge, 符合「不输」。
  - FACTOR_GRAVEYARD_RECORD_ONLY: observe-first 开关(复用 HunterStrategy.RECORD_ONLY_AGGRESSIVE
    的成熟模式)。True = 只记日志不真挡, 跑几个交易日看清影响面后翻 False 正式生效。

死因出处 (逐个, 详见本项目的 factor 证伪审计记录: docs/ 下的 factor-graveyard 与 reverify 结果):
  momentum    — change_pct 当日涨跌动量; 量价技术因子 21 死 (ret/rel_ret/vol_ratio/gap...)
  anomaly     — 放量/急涨急跌「异动」; LMW 9 形态 = 异动马甲, 无 alpha
  chart_math  — 形态识别(W底/突破); LMW 9 形态 = 异动马甲
  ml_minute   — 分钟模型永远猜跌(08-29 下线)
  ml_daily    — 日线模型方向预测 AUC 0.496(09-03 下线)
"""

from datetime import date

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# 短线 alpha 收口(总纲 ⑤ 裁定, 09-06): 42 因子已证「短线规则交易扣费后 <=0」, 生死簿不再
# observe、直接显式关闭死因子 BUY(动量/形态/异动/ML 一律不产生新仓)。
#   RECORD_ONLY = True  只记录不真挡(observe-first, 已弃用, 见下方 09-06 收口)
#   RECORD_ONLY = False 立即生效 —— ⚠ 口径收窄(2026-10-01, 账本 `U3`): 关的是【上面 6 个具名 source 的 BUY】(`DEAD_BUY_SOURCES`; 依据 = 同一条 09-06 裁定的「42 因子短线规则交易扣费后 <=0」) ⇒ ⛔ **不是**「短线 alpha 已死」、⛔ 也**不是**「短线不该做」—— 打新/逆回购/恐慌时机仍走执行轨(见下两行) ✓
# 保留: 风控 SELL(永远放行) + 恐慌时机 BUY(走执行轨 panic_rebalance, 不经此闸门)。
# 短线合法形态 = 打新/逆回购/恐慌时机(结构操作), 不是动量/形态/异动 alpha。
FACTOR_GRAVEYARD_RECORD_ONLY = False
FACTOR_GRAVEYARD_ACTIVATE_DATE = "2026-09-06"  # inert: RECORD_ONLY=False 时 _record_only() 短路, 此值不再被读取
# ⚠ 且此日期**本身也已过期**(2026-09-06 < 2026-09-26) ⇒ ⭐ 即便 `RECORD_ONLY` 取 True, `_record_only()` 的 `date.today() < 该值` 仍为 False ⇒ **同为 inert**(两重失效叠在一起)。
# ⚠⚠ 2026-09-26 补（账本 `A73`；⚠ 外部意见判「**该补**」）—— **把这句话说完整**：
#   ⭐ **手动把 `RECORD_ONLY` 置成 `True`【也无效】** —— ⚠ 因为第二道条件（上面那个日期）恒假
#   ⇒ `_record_only()` **仍然返回 False** ⇒ 仍旧**真挡**。
#   ⚠ 差别在哪：上面只说它「inert（**不被读取**）」，那读起来像「它没用了」；
#     ⭐ 而想**降级**的人需要知道的是「**你拨到 True 也不会生效**」——⚠ 这是**不同的一句话**。
#   ⭐ 想要降级得先修 `ACTIVATE_DATE`（或改 `_record_only()` 的第二句）。
#   ⭐ 证据：`tests/test_factor_graveyard_blocks_dead_buys.py::test_the_record_only_escape_hatch_is_currently_UNREACHABLE`
#     （⚠ 那条含**反向断言** ⇒ 将来有人修好它，测试会红并逼他同时改这段注释）。
# 生效开关只有 `FACTOR_GRAVEYARD_RECORD_ONLY`; ⭐ 它的**唯一条件读取点 = 本模块 `_record_only()`**(经 grep 三位置核: 定义处 `:33` · 消费者 `block_dead_buys` 内部调用 `:39` · ⚠ `trading_daemon.py:23` 另有一个**死 import**[只 import 未使用] 见 `A92`)。


def _record_only() -> bool:
    """是否仍处于 observe-only(只记录不真挡)阶段。"""
    if not FACTOR_GRAVEYARD_RECORD_ONLY:
        return False
    return date.today().isoformat() < FACTOR_GRAVEYARD_ACTIVATE_DATE

# 已证伪、且会生成 BUY(开新仓)的信号源 → 挡。
DEAD_BUY_SOURCES = frozenset({
    "momentum",    # change_pct 动量 (量价技术 21 死)
    "anomaly",     # 异动 (LMW 形态=异动马甲)
    "chart_math",  # 形态 (LMW 9 形态=异动马甲)
    "ml_minute",   # 分钟模型已下线(双保险)
    "ml_daily",    # 日线模型已下线(双保险)
    "ml_model",    # ML 兜底 source(trading_daemon.py:941 默认值), 双保险
})

# 只挡 direction == "BUY"。SELL(降敞口)永远放行 —— 卖不需要 edge, 符合「不输」。
# (intelligent_sell / dead_money / risk_control 等风控卖出天然不在 DEAD_BUY_SOURCES,
#  无需单独白名单。)

# 未覆盖(有意, 记录思考边界):
#   news_event — 新闻两段闸门(trading_daemon.py:1061) source="news_event"。不是「已证伪」
#     因子, 但 alpha 也从未回测。先放行, 待单独回测后再决定生死。
#   northbound — 北向共振是 confidence 乘数, 不产生 BUY 信号源, 故不在本闸门管辖。
#     ⭐ 2026-10-16 判【已闭】（闭点**在别的文件**）: 该乘数已于 09-06 G3 修复**停用** ——
#     `trading_daemon.py` 里 `── Northbound resonance filter (已停用 09-06 G3 修复) ──` 那一段
#     （2026-10-17 实测 @ `:1402-1406`；逐字行「停用: 不再 fetch、不再乘 confidence」@ `:1405`）
#     ⇒ ⛔ 原「另行处理」不再是开放项。⚠ ⛔ **认段首标题字串、不认裸行号** —— 该段已漂两次：
#     原注记引 `:1085` → 曾订正为 `:1397` → ⚠ 本笔在它上方插了 6 行标签注释后又到 `:1402-1406`。


def is_dead_buy_source(source: str) -> bool:
    """判断信号源是否属于「已证伪的死因子」(会生成 BUY 的那类)。"""
    return (source or "") in DEAD_BUY_SOURCES


def _is_dead_buy(sig: dict) -> bool:
    return (sig.get("direction") == "BUY"
            and is_dead_buy_source(sig.get("strategy_name") or sig.get("source")))


def block_dead_buys(signals: list, portfolio_name: str = "") -> tuple[list, list]:
    """挡死因子 BUY 信号, 返回 (剩余信号, 被挡信号列表)。

    - 只挡 direction == "BUY" 且 source/strategy_name 在 DEAD_BUY_SOURCES 里的信号。
    - SELL(降敞口)永远放行。
    - FACTOR_GRAVEYARD_RECORD_ONLY=True 时行为不变(返回原信号), 只记观测日志,
      且返回的被挡列表为空(避免污染 gate_rejections 的 reject 语义)。
    """
    dead = [s for s in signals if _is_dead_buy(s)]
    if not dead:
        return signals, []

    srcs = sorted({s.get("strategy_name") or s.get("source") or "momentum" for s in dead})
    # ⭐ 2026-10-01（账本 `A110`）：把**分支级**粒度报出来 —— 这是 `signal_variant` 的**第一个消费者**。
    # ⚠ 为什么需要它：`_scan_signals` 的**三个语义截然不同**的分支（牛市追涨 / 熊市超跌抄底 /
    #   震荡双向）**共用一个写死的 `source="momentum"`** ⇒ ⭐ 生死簿按 source 归属因子时，
    #   把三种逻辑**当成同一个因子** ⇒ ⭐ **它们的生死被绑在一起判**（本行 desc/格内已记）。
    # ⚠⚠ 而本改动**只加观测**：`_is_dead_buy` **一个字未动** ⇒ ⭐ **挡不挡的判决逐字不变** ✓
    #   （⚠ 这也是为什么**不**去改 `source`：那是**全系统的键** —— `strategist` 权重表 / `PRIORITY` /
    #    `_get_stop_loss_pct("momentum")` / `memory` 正则等都在按它查表 ⇒ 改名会让每一处 miss。）
    _variants = {}
    for s in dead:
        _v = s.get("signal_variant") or "(未标)"
        _variants[_v] = _variants.get(_v, 0) + 1
    _vstr = ", ".join("%s×%d" % (k, _variants[k]) for k in sorted(_variants))

    if _record_only():
        for s in dead:
            s.setdefault("trace", []).append(
                f"死因子[{s.get('strategy_name') or s.get('source')}]生死簿观测(未挡)")
        logger.info(
            "因子生死簿[观测] %s: 本会挡 %d 个 dead BUY(%s) — RECORD_ONLY 未真挡 | 分支: %s",
            portfolio_name, len(dead), ", ".join(srcs), _vstr)
        return signals, []  # 行为不变, 且不产生 reject 记录

    for s in dead:
        s.setdefault("trace", []).append(
            f"死因子[{s.get('strategy_name') or s.get('source')}]被生死簿拦截")
    logger.info(
        "因子生死簿[生效] %s: 挡掉 %d 个 dead BUY(%s) | 分支: %s",
        portfolio_name, len(dead), ", ".join(srcs), _vstr)
    return [s for s in signals if not _is_dead_buy(s)], dead
