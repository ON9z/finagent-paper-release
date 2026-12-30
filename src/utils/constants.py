"""Market constants for Chinese financial markets."""

from datetime import time

# --- Market Hours (Beijing Time) ---
PRE_MARKET_OPEN = time(9, 15)       # 集合竞价开始
MORNING_OPEN = time(9, 30)          # 连续竞价开始（上午）
MORNING_CLOSE = time(11, 30)        # 上午收盘
AFTERNOON_OPEN = time(13, 0)        # 下午开盘
AFTERNOON_CLOSE = time(15, 0)       # 收盘

# Block trade hours (大宗交易)
BLOCK_TRADE_START = time(15, 0)
BLOCK_TRADE_END = time(15, 30)

# --- Price Limits ---
MAIN_BOARD_LIMIT = 0.10             # 主板 ±10%
CHINEXT_LIMIT = 0.20                # 创业板 ±20%
STAR_MARKET_LIMIT = 0.20            # 科创板 ±20%
BJ_LIMIT = 0.30                     # 北交所 ±30%
ST_LIMIT = 0.05                     # ST/*ST ±5%
NEW_LISTING_NO_LIMIT_DAYS = 5       # 新股上市前5日无涨跌幅 (主板已改为5日)

# --- Board Lots ---
STOCK_BOARD_LOT = 100               # 1手 = 100股
ETF_BOARD_LOT = 100                 # ETF最小100份
CLOSED_FUND_LOT = 100               # 封闭式基金
CB_BOARD_LOT = 10                   # 可转债10张

# --- Trading Fees ---
# Commission (佣金): negotiable, typically 0.025% (万2.5)
DEFAULT_COMMISSION_RATE = 0.00025
MIN_COMMISSION = 5.0                # 最低5元
# Stamp tax (印花税): 0.05% sell only (halved from 0.1% on 2023-08-28)
STAMP_TAX_RATE = 0.0005
# Transfer fee (过户费): 0.001% (上海 only, 深圳已免)
TRANSFER_FEE_RATE = 0.00001

# --- Market Codes ---
SHANGHAI_PREFIXES = ('6', '5')      # 60xxxx主板, 688xxx科创板, 5xxxxx基金
SHENZHEN_PREFIXES = ('0', '3', '2')  # 00xxxx主板, 30xxxx创业板, 002xxx中小板
BEIJING_PREFIXES = ('8', '4')       # 8xxxxx北交所

# --- Major Index Codes ---
MAJOR_INDICES = {
    "000001": "上证综指",
    "000016": "上证50",
    "000300": "沪深300",
    "000688": "科创50",
    "000852": "中证1000",
    "399001": "深证成指",
    "399006": "创业板指",
    "399005": "中小100",
    "399673": "创业板50",
}

# --- Market Regimes ---
REGIME_STRONG_BULL = "STRONG_BULL"
REGIME_WEAK_BULL = "WEAK_BULL"
REGIME_RANGING = "RANGING"
REGIME_WEAK_BEAR = "WEAK_BEAR"
REGIME_STRONG_BEAR = "STRONG_BEAR"

# --- Order Types ---
ORDER_MARKET = "MARKET"
ORDER_LIMIT = "LIMIT"
ORDER_STOP_LOSS = "STOP_LOSS"
ORDER_STOP_LIMIT = "STOP_LIMIT"

# --- Order Status ---
ORDER_PENDING = "PENDING"
ORDER_PARTIAL = "PARTIAL"
ORDER_FILLED = "FILLED"
ORDER_CANCELLED = "CANCELLED"
ORDER_REJECTED = "REJECTED"

# --- Fund Types ---
FUND_TYPES = [
    "股票型", "混合型", "债券型", "货币型",
    "指数型", "ETF", "LOF", "QDII", "FOF"
]

# --- Bond Types ---
BOND_TYPES = ["国债", "企业债", "可转债", "地方债", "金融债"]

# --- Policy Departments ---
POLICY_DEPARTMENTS = [
    "央行", "证监会", "国务院", "发改委",
    "财政部", "银保监会", "工信部", "商务部",
]

# --- Policy Categories ---
POLICY_CATEGORIES = [
    "monetary", "fiscal", "regulatory", "industrial", "tax", "trade"
]

# --- Agent Memory Categories ---
MEMORY_CATEGORIES = [
    "trade_decision", "market_observation", "lesson_learned",
    "policy_impact", "risk_event", "pattern_recognition"
]

# --- Signal Types ---
SIGNAL_BUY = "BUY"
SIGNAL_SELL = "SELL"
SIGNAL_HOLD = "HOLD"

# --- News Sources ---
NEWS_SOURCES = ["eastmoney", "sina"]  # cls 端点已 404 下线; 10jqka 从未实现 scraper

# --- Sentiment Labels ---
SENTIMENT_POSITIVE = "positive"
SENTIMENT_NEUTRAL = "neutral"
SENTIMENT_NEGATIVE = "negative"

# --- LLM Call Log ---
# `llm_call_log.account` 的**唯一来源**。⛔ 写端(orchestrator)与读端(replay/reconcile)
# 都必须引用此常量, ⛔ 不得各自再写一份字面量 —— 否则两侧只是【恰好相等】才连得上, 无任何
# 机制保证一致(改一侧而漏另一侧 ⇒ 读端静默匹配不到, 退化为 recall=None, 无告警)。
#
# ⚠ 语义: 该列⛔ 不是「这份 LLM 决策属于哪个账户」—— 一次盘后运行的决策集是**单一**的、
#    跨两个账户共享(main_paper 取前 5 / portfolio_2 取前 3)。它是「这条记录属于哪条**重放
#    通道**」的锚标签(即校验账户那条通道的锚)。列名有误导性, 且本设计里无「决策属主」可填。
LLM_CALL_LOG_ACCOUNT = "portfolio_2"
