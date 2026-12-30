"""zzshare 数据源 — 免费 A股量化数据 API 兜底源 (第 4 源)。

zzshare (https://github.com/zzquant/zzshare, `pip install zzshare`) 免费开箱即用,
行情 2005 至今, 40+ 接口。真实性已验证: daily close/vol 与本地 DB 零差, amount
~0.33% vendor 差(同 sina-vs-tushare 量级), 科创板 volume 单位正确(股, 无 #229 ×100)。

作为 sina → baostock → tencent 之后的第 4 兜底源(前三者全挂时的最后 HTTP 源), 排在
akshare(慢, 东财 15-23s 超时)之前。另提供 fields='all' 的复权因子/涨跌停价/换手率
供交叉核对哨兵用。

token: 官网个人资料页免费领, 匿名亦可(低频)。token 存 .env ZZSHARE_TOKEN, 无则匿名。
"""

from __future__ import annotations

import os

import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# 与 SinaClient/tencent_client 的 daily_cols 契约一致 (多 pre_close)
_DAILY_COLS = [
    "date", "open", "high", "low", "close",
    "volume", "amount", "change_pct", "turnover", "pre_close",
]

_api = None


def _get_api():
    """懒加载 DataApi。token 走 .env ZZSHARE_TOKEN, 无则匿名(低频)。"""
    global _api
    if _api is None:
        try:
            from zzshare import DataApi

            from src.utils.env_boot import load_env
            # ⚠ 2026-10-08：原来是裸 `load_dotenv(".env")` —— ⛔ cwd 相关（cwd ≠ 仓根时静默加载不到，
            #   token 变 "" ⇒ 退化成匿名低频，**不报错、只是变慢/变差**）。
            #   ⇒ 由 `__file__` 推绝对路径（本仓已裁口径 `A-5e` D：锚定【项目根】，⛔ 不是 cwd）。
            _env_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            load_env(_env_root)          # 2026-11-05（`W10`）：统一入口；参数只用于过渡回退
            token = os.getenv("ZZSHARE_TOKEN", "")
            _api = DataApi(token=token, timeout=15)
        except Exception as e:  # noqa: BLE001
            logger.warning("zzshare 初始化失败(该源不可用): %s", e)
            _api = None
    return _api


def get_api():
    """公开入口: 返回共享的 DataApi 单例(语义采集等其它模块复用 token 配置)。"""
    return _get_api()


def _to_ts_code(code: str) -> str:
    """股票代码 → zzshare/tushare 格式 ts_code。5/6/9 沪市, 其余深市。"""
    code = str(code).strip()
    prefix = "SH" if code[0] in ("5", "6", "9") else "SZ"
    return f"{code}.{prefix}"


def get_stock_daily(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """获取日线 (zzshare 兜底), 返回 Sina 兼容 daily_cols 格式。

    Args:
        code: 股票/ETF 代码, 如 "600519"、"159003"。
        start_date / end_date: "YYYYMMDD" 或 "YYYY-MM-DD"。

    Returns:
        DataFrame, 列: date/open/high/low/close/volume/amount/change_pct/turnover/
        pre_close。volume=股, amount=元。失败返回空 DataFrame。
    """
    api = _get_api()
    if api is None:
        return pd.DataFrame(columns=_DAILY_COLS)

    ts = _to_ts_code(code)
    try:
        # 默认 11 字段: ts_code/trade_date/open/high/low/close/pre_close/change/
        # pct_chg/vol/amount。字段名与本地契约直接对齐, 不碰 fields='all' 的
        # 重命名陷阱(那里 turnover=成交额、quote_rate=涨跌幅, 名不对应)。
        df = api.daily(ts_code=ts, start_date=start_date, end_date=end_date)
    except Exception as e:  # noqa: BLE001
        logger.debug("zzshare 日线获取失败 %s: %s", code, e)
        return pd.DataFrame(columns=_DAILY_COLS)

    if df is None or df.empty:
        return pd.DataFrame(columns=_DAILY_COLS)

    def _f(v):
        try:
            fv = float(v)
            return fv if fv == fv else 0.0  # NaN → 0
        except (TypeError, ValueError):
            return 0.0

    rows = []
    for _, r in df.iterrows():
        rows.append({
            "date": str(r.get("trade_date", "")).replace("-", ""),
            "open": _f(r.get("open")),
            "high": _f(r.get("high")),
            "low": _f(r.get("low")),
            "close": _f(r.get("close")),
            "volume": _f(r.get("vol")),
            "amount": _f(r.get("amount")),
            "change_pct": _f(r.get("pct_chg")),
            "turnover": 0.0,   # 默认字段无换手率, 与 tencent 兜底一致置 0
            "pre_close": _f(r.get("pre_close")),
        })
    return pd.DataFrame(rows, columns=_DAILY_COLS) if rows else pd.DataFrame(columns=_DAILY_COLS)


def get_daily_all(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """获取全量 18 字段日线 (fields='all'), 供交叉核对哨兵/复权因子/涨跌停价用。

    返回原始字段(含 factor 复权因子 / high_limit / low_limit 涨跌停价 / turnover_rate
    换手率 / avg_price 均价 / is_st / is_paused)。注意 all 模式下成交额列名是
    `turnover`、涨跌幅是 `quote_rate`、昨收是 `prev_close`(与默认模式命名不同)。
    失败返回空 DataFrame。
    """
    api = _get_api()
    if api is None:
        return pd.DataFrame()
    ts = _to_ts_code(code)
    try:
        df = api.daily(ts_code=ts, start_date=start_date, end_date=end_date, fields="all")
    except Exception as e:  # noqa: BLE001
        logger.debug("zzshare 全量日线获取失败 %s: %s", code, e)
        return pd.DataFrame()
    return df if df is not None else pd.DataFrame()
