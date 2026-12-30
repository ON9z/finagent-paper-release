"""AKShare client -- primary data gateway for Chinese financial markets.

Wraps the ``akshare`` library with rate limiting, retry logic, caching, and
unified error handling. Every public method returns a ``pd.DataFrame`` (never
None -- an empty DataFrame is returned on any failure).
"""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

import pandas as pd

from src.utils.cache import get_cache
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Cache TTL constants (seconds)
# ---------------------------------------------------------------------------
TTL_24H = 86_400
TTL_1H = 3_600

# Number of total attempts (1 initial + 3 retries)
_MAX_ATTEMPTS = 4


class AKShareClient:
    """Primary data gateway wrapping ``akshare`` for Chinese financial data.

    Parameters
    ----------
    cache_enabled : bool
        When ``True`` (the default) responses are cached via
        :class:`~src.utils.cache.FileCache`.
    rate_limit_per_minute : int
        Maximum number of API calls per minute.  Default 30.
    """

    # ---- major A-share indices (used by get_index_list) --------------------
    _MAJOR_INDICES: list[dict[str, str]] = [
        {"code": "000001", "name": "上证指数", "market": "SH"},
        {"code": "000016", "name": "上证50", "market": "SH"},
        {"code": "000300", "name": "沪深300", "market": "SH"},
        {"code": "000688", "name": "科创50", "market": "SH"},
        {"code": "000852", "name": "中证1000", "market": "SH"},
        {"code": "000905", "name": "中证500", "market": "SH"},
        {"code": "399001", "name": "深证成指", "market": "SZ"},
        {"code": "399006", "name": "创业板指", "market": "SZ"},
        {"code": "399673", "name": "创业板50", "market": "SZ"},
        {"code": "899050", "name": "北证50", "market": "BJ"},
    ]

    # ------------------------------------------------------------------
    def __init__(
        self,
        cache_enabled: bool = True,
        rate_limit_per_minute: int = 30,
    ) -> None:
        self._cache_enabled = cache_enabled
        self._rate_limit_per_minute = rate_limit_per_minute
        self._min_interval = (
            60.0 / rate_limit_per_minute if rate_limit_per_minute > 0 else 0.0
        )
        self._last_request_time: float = 0.0
        self._cache = get_cache() if cache_enabled else None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _rate_limit(self) -> None:
        """Enforce the minimum interval between successive API calls."""
        if self._min_interval <= 0:
            return
        elapsed = time.monotonic() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.monotonic()

    @staticmethod
    def _build_cache_key(*parts: str) -> str:
        """Build a deterministic cache key from method name and parameters."""
        return "akshare:" + ":".join(str(p) for p in parts)

    def _cache_get(self, cache_key: str) -> Optional[pd.DataFrame]:
        """Retrieve a cached DataFrame, or ``None`` on miss / error."""
        if not self._cache_enabled or self._cache is None:
            return None
        try:
            entry = self._cache.get(cache_key)
            if entry is not None and "df" in entry:
                return pd.DataFrame(**entry["df"])
        except Exception:
            logger.debug("Cache read error for key %s", cache_key, exc_info=True)
        return None

    def _cache_set(self, cache_key: str, df: pd.DataFrame, ttl: int) -> None:
        """Persist a DataFrame into the cache."""
        if not self._cache_enabled or self._cache is None:
            return
        try:
            payload = {"df": df.to_dict(orient="split")}
            self._cache.set(cache_key, payload, ttl=ttl)
        except Exception:
            logger.debug("Cache write error for key %s", cache_key, exc_info=True)

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        """Strip market prefix so ``'sh000001'`` becomes ``'000001'``."""
        s = symbol.strip().lower()
        for prefix in ("sh", "sz", "bj"):
            if s.startswith(prefix):
                return s[len(prefix) :]
        return s

    @staticmethod
    def _infer_market(code: str) -> str:
        """Infer exchange from A-share code prefix.

        * 6xxxxx  -> SH (Shanghai main / STAR)
        * 5xxxxx  -> SH (Shanghai ETFs)
        * 0xxxxx  -> SZ (Shenzhen main)
        * 1xxxxx  -> SZ (Shenzhen ETFs)
        * 2xxxxx  -> SZ (Shenzhen LOFs)
        * 3xxxxx  -> SZ (ChiNext)
        * 4xxxxx  -> BJ (Beijing)
        * 8xxxxx  -> BJ (Beijing)
        * 9xxxxx  -> BJ (Beijing NEEQ)
        """
        code = str(code).strip()
        if not code:
            return ""
        first = code[0]
        if first in ("5", "6"):
            return "SH"
        if first in ("0", "1", "2", "3"):
            return "SZ"
        if first in ("4", "8", "9"):
            return "BJ"
        return ""

    def _call_with_retry(self, func: Callable, *args: Any, **kwargs: Any) -> Any:
        """Invoke *func* with up to 3 retries and exponential back-off.

        Wait sequence: 1 s, 2 s, 4 s between attempts.
        """
        last_exc: Optional[Exception] = None
        for attempt in range(_MAX_ATTEMPTS):
            try:
                self._rate_limit()
                return func(*args, **kwargs)
            except Exception as exc:
                last_exc = exc
                if attempt < _MAX_ATTEMPTS - 1:
                    wait = 2**attempt  # 1, 2, 4
                    logger.warning(
                        "AKShare call failed (attempt %d/%d): %s. Retrying in %ds…",
                        attempt + 1,
                        _MAX_ATTEMPTS,
                        exc,
                        wait,
                    )
                    time.sleep(wait)
                else:
                    logger.error(
                        "AKShare call failed after %d attempts: %s",
                        _MAX_ATTEMPTS,
                        exc,
                    )
        # All attempts exhausted -- re-raise for the public method to catch
        raise last_exc  # type: ignore[misc]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    # ---- connection test ---------------------------------------------------

    def test_connection(self) -> bool:
        """Quick connectivity smoke-test.  Returns ``True`` if akshare responds."""
        try:
            import akshare as ak

            df = self._call_with_retry(ak.stock_zh_a_spot_em)
            return isinstance(df, pd.DataFrame) and not df.empty
        except Exception:
            logger.warning("AKShare connection test failed", exc_info=True)
            return False

    # ---- stock list --------------------------------------------------------

    def get_stock_list(self) -> pd.DataFrame:
        """Return all A-share stocks (code, name, market).  Cached 24 h."""
        cache_key = self._build_cache_key("stock_list")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = self._call_with_retry(ak.stock_zh_a_spot_em)
            df: pd.DataFrame = raw.copy()
        except Exception:
            logger.exception("Failed to fetch stock list")
            return pd.DataFrame(columns=["code", "name", "market"])

        try:
            # Normalise column names -- akshare uses Chinese headers
            col_map: dict[str, str] = {}
            for col in df.columns:
                if col in ("代码", "code"):
                    col_map[col] = "code"
                elif col in ("名称", "name"):
                    col_map[col] = "name"
            df = df.rename(columns=col_map)

            # Keep only the columns we need
            keep_cols = [c for c in ["code", "name"] if c in df.columns]
            df = df[keep_cols]

            # Add market column
            if "code" in df.columns:
                df["market"] = df["code"].apply(self._infer_market)

            # Ensure expected columns exist
            for col in ("code", "name", "market"):
                if col not in df.columns:
                    df[col] = ""

            df = df[["code", "name", "market"]].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process stock list")
            return pd.DataFrame(columns=["code", "name", "market"])

        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ---- stock daily OHLCV -------------------------------------------------

    # Column mapping for stock_zh_a_hist output
    _STOCK_DAILY_COL_MAP: dict[str, str] = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "振幅": "amplitude",
        "涨跌幅": "change_pct",
        "换手率": "turnover",
        "市盈率-动态": "pe_ttm",
        "市净率": "pb",
        "总市值": "total_mv",
        "流通市值": "circ_mv",
    }

    _STOCK_DAILY_EXPECTED = [
        "date", "open", "high", "low", "close",
        "volume", "amount", "amplitude", "change_pct",
        "turnover", "pe_ttm", "pb", "total_mv", "circ_mv",
    ]

    def get_stock_daily(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """Daily OHLCV for a single A-share stock.  Cached 1 h.

        Parameters
        ----------
        symbol : str
            Stock code, e.g. ``'000001'`` or ``'sh000001'`` (prefix stripped).
        start_date : str
            Start date in ``YYYYMMDD`` format.
        end_date : str
            End date in ``YYYYMMDD`` format.
        adjust : str
            Adjustment method -- ``'qfq'`` (forward-adjusted, default),
            ``'hfq'`` (backward-adjusted), or ``''`` (no adjustment).
        """
        norm = self._normalize_symbol(symbol)
        cache_key = self._build_cache_key(
            "stock_daily", norm, start_date, end_date, adjust
        )

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = self._call_with_retry(
                ak.stock_zh_a_hist,
                symbol=norm,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust=adjust,
            )
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch daily data for %s", norm)
            return pd.DataFrame(columns=self._STOCK_DAILY_EXPECTED)

        try:
            df = df.rename(columns=self._STOCK_DAILY_COL_MAP)
            # Keep only recognised columns
            keep = [c for c in self._STOCK_DAILY_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._STOCK_DAILY_EXPECTED:
                if col not in df.columns:
                    df[col] = None
            df = df[self._STOCK_DAILY_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process daily data for %s", norm)
            return pd.DataFrame(columns=self._STOCK_DAILY_EXPECTED)

        self._cache_set(cache_key, df, TTL_1H)
        return df

    # ---- index list --------------------------------------------------------

    def get_index_list(self) -> pd.DataFrame:
        """Return major A-share market indices.  Cached 24 h."""
        cache_key = self._build_cache_key("index_list")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        df = pd.DataFrame(self._MAJOR_INDICES)
        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ---- index daily -------------------------------------------------------

    _INDEX_DAILY_COL_MAP: dict[str, str] = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "涨跌幅": "change_pct",
    }

    _INDEX_DAILY_EXPECTED = [
        "date", "open", "high", "low", "close", "volume", "amount",
        "pre_close", "change_pct",
    ]

    def get_index_daily(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Daily OHLCV for a market index.  Cached 1 h.

        Parameters
        ----------
        symbol : str
            Index code, e.g. ``'000300'`` for CSI 300.
        start_date : str
            Start date in ``YYYYMMDD`` format.
        end_date : str
            End date in ``YYYYMMDD`` format.
        """
        norm = self._normalize_symbol(symbol)
        cache_key = self._build_cache_key(
            "index_daily", norm, start_date, end_date
        )

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        # 1) eastmoney 主源(含 amount/涨跌幅)
        df = pd.DataFrame(columns=self._INDEX_DAILY_EXPECTED)
        try:
            import akshare as ak

            raw = self._call_with_retry(
                ak.index_zh_a_hist,
                symbol=norm,
                period="daily",
                start_date=start_date,
                end_date=end_date,
            )
            if isinstance(raw, pd.DataFrame):
                df = raw.rename(columns=self._INDEX_DAILY_COL_MAP)
        except Exception:
            # eastmoney 曾 RemoteDisconnected 断连, 不致命, 降级 sina。
            logger.warning("eastmoney index_zh_a_hist 失败(%s), 降级 sina", norm)

        # 2) sina 降级: 主源失败/空时用 stock_zh_index_daily(全历史, 无 amount, 自算 pre_close/change_pct)
        if df.empty:
            try:
                import akshare as ak
                sina_sym = ("sz" if norm.startswith("399") else "sh") + norm
                raw = self._call_with_retry(ak.stock_zh_index_daily, symbol=sina_sym)
                if isinstance(raw, pd.DataFrame) and not raw.empty:
                    s = raw[["date", "open", "high", "low", "close", "volume"]].copy()
                    s["date"] = pd.to_datetime(s["date"]).dt.date
                    s = s.sort_values("date").reset_index(drop=True)
                    s["pre_close"] = s["close"].shift(1)
                    s["change_pct"] = s["close"].pct_change() * 100.0
                    s["amount"] = None
                    start = pd.to_datetime(start_date).date()
                    end = pd.to_datetime(end_date).date()
                    df = s[(s["date"] >= start) & (s["date"] <= end)].copy()
            except Exception:
                logger.warning("sina stock_zh_index_daily 降级也失败(%s)", norm)

        # 归一化到 _INDEX_DAILY_EXPECTED, 缺列补 None
        try:
            keep = [c for c in self._INDEX_DAILY_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._INDEX_DAILY_EXPECTED:
                if col not in df.columns:
                    df[col] = None
            df = df[self._INDEX_DAILY_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process index daily data for %s", norm)
            return pd.DataFrame(columns=self._INDEX_DAILY_EXPECTED)

        self._cache_set(cache_key, df, TTL_1H)
        return df

    # ---- fund list ---------------------------------------------------------

    _FUND_TYPE_MAP: dict[str, str] = {
        "股票型": "股票型",
        "混合型": "混合型",
        "债券型": "债券型",
        "指数型": "指数型",
    }

    _FUND_LIST_EXPECTED = ["code", "name", "fund_type"]

    def get_fund_list(self, fund_type: str = "all") -> pd.DataFrame:
        """Return mutual fund list, optionally filtered by type.  Cached 24 h.

        Parameters
        ----------
        fund_type : str
            One of ``'all'``, ``'股票型'``, ``'混合型'``, ``'债券型'``, ``'指数型'``.
        """
        cache_key = self._build_cache_key("fund_list", fund_type)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = self._call_with_retry(ak.fund_name_em)
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch fund list")
            return pd.DataFrame(columns=self._FUND_LIST_EXPECTED)

        try:
            # Akshare column names for fund_name_em
            col_rename: dict[str, str] = {}
            for col in df.columns:
                if col in ("基金代码", "code"):
                    col_rename[col] = "code"
                elif col in ("基金简称", "name"):
                    col_rename[col] = "name"
                elif col in ("基金类型", "fund_type", "type"):
                    col_rename[col] = "fund_type"
            df = df.rename(columns=col_rename)

            # Keep relevant columns
            keep = [c for c in self._FUND_LIST_EXPECTED if c in df.columns]
            df = df[keep]

            for col in self._FUND_LIST_EXPECTED:
                if col not in df.columns:
                    df[col] = ""

            # Filter by type if requested
            if fund_type != "all" and "fund_type" in df.columns:
                df = df[df["fund_type"].str.contains(fund_type, na=False)]

            df = df[self._FUND_LIST_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process fund list")
            return pd.DataFrame(columns=self._FUND_LIST_EXPECTED)

        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ---- fund NAV ----------------------------------------------------------

    _FUND_NAV_COL_MAP: dict[str, str] = {
        "净值日期": "date",
        "单位净值": "nav",
        "累计净值": "acc_nav",
        "日增长率": "daily_return",
    }

    _FUND_NAV_EXPECTED = ["date", "nav", "acc_nav", "daily_return"]

    def get_fund_nav(self, code: str) -> pd.DataFrame:
        """Historical NAV for an open-end fund.  Cached 1 h.

        Parameters
        ----------
        code : str
            Fund code, e.g. ``'000001'``.
        """
        cache_key = self._build_cache_key("fund_nav", code)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = self._call_with_retry(
                ak.fund_open_fund_info_em,
                symbol=code,
                indicator="单位净值走势",
            )
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch NAV for fund %s", code)
            return pd.DataFrame(columns=self._FUND_NAV_EXPECTED)

        try:
            df = df.rename(columns=self._FUND_NAV_COL_MAP)
            keep = [c for c in self._FUND_NAV_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._FUND_NAV_EXPECTED:
                if col not in df.columns:
                    df[col] = None
            df = df[self._FUND_NAV_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process NAV data for fund %s", code)
            return pd.DataFrame(columns=self._FUND_NAV_EXPECTED)

        self._cache_set(cache_key, df, TTL_1H)
        return df

    # ---- northbound flow ---------------------------------------------------

    _NB_FLOW_COL_MAP: dict[str, str] = {
        "日期": "date",
        "当日成交净买额": "net_flow",
        "买入成交额": "buy_amount",
        "卖出成交额": "sell_amount",
        "历史累计成交净买额": "cumulative",
    }

    _NB_FLOW_EXPECTED = ["date", "net_flow", "buy_amount", "sell_amount", "cumulative"]

    def get_northbound_flow(
        self, start_date: str, end_date: str
    ) -> pd.DataFrame:
        """Daily northbound (沪深港通) net flow.  Cached 1 h.

        Parameters
        ----------
        start_date : str
            Start date in ``YYYYMMDD`` format.
        end_date : str
            End date in ``YYYYMMDD`` format.
        """
        cache_key = self._build_cache_key("northbound_flow", start_date, end_date)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            # ⚠⚠ 2026-09-22：**这个 `symbol="北上"` 是坏的，但不要「修」它。**
            #   北向资金自 **2024-08-19 停止披露**，而 akshare 1.18.79 只认
            #   `北向资金 / 沪股通 / 深股通` ⇒ 本行**恒 KeyError**。
            #   ⚠ 但**这不影响任何东西**：`DailyPipeline.fetch_money_flow` 已在
            #     2026-09-22 按用户指令**显式跳过北向**（pipeline.py 的 `northbound_flow`
            #     = "skipped: 2024-08-19 起停披露"）⇒ **本函数当前无生产调用者**。
            #   ⚠ 若为了「消掉 KeyError」把它改成 `symbol="北向资金"`，源端会开始返回
            #     **只有日期、各字段全 NULL** 的行 ⇒ 那批占位行会被写进 `northbound_flow`
            #     （2025 年已有 237 行这样的噪音）。
            #   ✅ 历史回补仍走 `backfill_northbound.py`（用正确 symbol，2024 及以前的来源）。
            raw = self._call_with_retry(
                ak.stock_hsgt_hist_em,
                symbol="北上",
            )
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch northbound flow")
            return pd.DataFrame(columns=self._NB_FLOW_EXPECTED)

        try:
            df = df.rename(columns=self._NB_FLOW_COL_MAP)
            keep = [c for c in self._NB_FLOW_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._NB_FLOW_EXPECTED:
                if col not in df.columns:
                    df[col] = None

            # Filter by date range if date column is present
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"], errors="coerce")
                try:
                    sd = pd.to_datetime(start_date, format="%Y%m%d")
                    ed = pd.to_datetime(end_date, format="%Y%m%d")
                    df = df[(df["date"] >= sd) & (df["date"] <= ed)]
                except Exception:
                    pass
                df["date"] = df["date"].dt.strftime("%Y%m%d")

            df = df[self._NB_FLOW_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process northbound flow data")
            return pd.DataFrame(columns=self._NB_FLOW_EXPECTED)

        self._cache_set(cache_key, df, TTL_1H)
        return df

    # ---- northbound stock-level holdings -----------------------------------

    _NB_STOCKS_COL_MAP: dict[str, str] = {
        "日期": "date",
        "股票代码": "stock_code",
        "股票名称": "stock_name",
        "持股数量": "hold_shares",
        "持股市值": "hold_value",
        "占流通股比例": "hold_pct",
    }

    _NB_STOCKS_EXPECTED = [
        "date", "stock_code", "stock_name",
        "hold_shares", "hold_value", "hold_pct",
    ]

    def get_northbound_stocks(self, date: str) -> pd.DataFrame:
        """Northbound stock-level holdings for a trading day.  Cached 1 h.

        Fetches both Shanghai and Shenzhen connect data and combines them.

        Parameters
        ----------
        date : str
            Trading date in ``YYYYMMDD`` format.
        """
        cache_key = self._build_cache_key("northbound_stocks", date)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        frames: list[pd.DataFrame] = []

        import akshare as ak

        for market in ("沪股通", "深股通"):
            try:
                raw = self._call_with_retry(
                    ak.stock_hsgt_individual_em,
                    stock=market,
                )
                if isinstance(raw, pd.DataFrame) and not raw.empty:
                    frames.append(raw.copy())
            except Exception:
                logger.warning(
                    "Failed to fetch northbound stocks for %s", market
                )

        if not frames:
            return pd.DataFrame(columns=self._NB_STOCKS_EXPECTED)

        try:
            df = pd.concat(frames, ignore_index=True)
            df = df.rename(columns=self._NB_STOCKS_COL_MAP)

            keep = [c for c in self._NB_STOCKS_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._NB_STOCKS_EXPECTED:
                if col not in df.columns:
                    df[col] = None

            # Filter by date if possible
            if "date" in df.columns:
                df["date"] = df["date"].astype(str)
                df = df[df["date"].str.replace("-", "") == date]

            df = df[self._NB_STOCKS_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process northbound stock holdings")
            return pd.DataFrame(columns=self._NB_STOCKS_EXPECTED)

        self._cache_set(cache_key, df, TTL_1H)
        return df

    # ---- margin trading data -----------------------------------------------

    _MARGIN_COL_MAP: dict[str, str] = {
        "信用交易日期": "date",
        "融资余额": "margin_balance",
        "融资买入额": "margin_buy",
        # short_balance 语义 = 融券余额(元), 与 margin_balance(元) 同单位才可相加成
        # total_balance(见 backfill_margin_2016.py:11 与 models.py:281 的 canonical 定义)。
        # 原先映射 "融券余量"(股) → 把「股」混进「元」的 total_balance=margin_balance+short_balance,
        # 量纲错乱。改映射 "融券余额"(元)。SSE 的 stock_margin_sse 无此列 → 该路 short_balance
        # 落 None(诚实缺融券数据), SZSE 有则落 元, 不再污染。
        "融券余额": "short_balance",
    }

    _MARGIN_EXPECTED = ["date", "margin_balance", "margin_buy", "short_balance"]

    def get_margin_data(
        self, start_date: str, end_date: str
    ) -> pd.DataFrame:
        """Aggregate margin trading data (Shanghai + Shenzhen).  Cached 1 h.

        Parameters
        ----------
        start_date : str
            Start date in ``YYYYMMDD`` format.
        end_date : str
            End date in ``YYYYMMDD`` format.
        """
        cache_key = self._build_cache_key("margin_data", start_date, end_date)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        import akshare as ak

        # Shanghai margin data. ``end_date`` is required: akshare 1.19's range
        # endpoint crashes with a column-length ValueError when only a start
        # date is given (measured 2026-12-02), which silently starved
        # ``margin_trading`` for four trading days.
        raw_sse = None
        try:
            raw_sse = self._call_with_retry(
                ak.stock_margin_sse, start_date=start_date, end_date=end_date
            )
        except Exception:
            logger.warning("Failed to fetch SSE margin data")
        if not isinstance(raw_sse, pd.DataFrame) or raw_sse.empty:
            return pd.DataFrame(columns=self._MARGIN_EXPECTED)

        date_col = next((c for c in raw_sse.columns if "日期" in str(c)), None)
        if date_col is None:
            logger.warning("SSE margin frame has no date column")
            return pd.DataFrame(columns=self._MARGIN_EXPECTED)

        # The Shanghai frame is next-day T+1 data in yuan; the Shenzhen
        # aggregate endpoint is one day per call, carries no date column, and
        # reports in 亿元 (verified 2026-12-02: 融资余额 10362.9). Combine per
        # date: SSE row + SZSE row (×1e8) so ``margin_trading`` keeps its
        # historical "two exchanges summed" meaning.
        rows: list[dict] = []
        szse_missing: list[str] = []
        for _, sse_row in raw_sse.iterrows():
            day = str(sse_row[date_col]).replace("-", "")[:8]
            if not day.isdigit():
                continue
            try:
                sd = int(start_date)
                ed = int(end_date)
                if not (sd <= int(day) <= ed):
                    continue
            except ValueError:
                pass
            balance = self._to_float(sse_row.get("融资余额"))
            buy = self._to_float(sse_row.get("融资买入额"))
            short = self._to_float(sse_row.get("融券余额"))
            combined = False
            try:
                raw_szse = ak.stock_margin_szse(date=day)
            except Exception:
                raw_szse = None
            if isinstance(raw_szse, pd.DataFrame) and not raw_szse.empty:
                szse = raw_szse.iloc[0]
                szse_balance = self._to_float(szse.get("融资余额"))
                szse_buy = self._to_float(szse.get("融资买入额"))
                szse_short = self._to_float(szse.get("融券余额"))
                if szse_balance is not None:
                    balance = (balance or 0.0) + szse_balance * 1e8
                    combined = True
                if szse_buy is not None:
                    buy = (buy or 0.0) + szse_buy * 1e8
                if szse_short is not None:
                    short = (short or 0.0) + szse_short * 1e8
            if not combined:
                szse_missing.append(day)
            rows.append({"date": day, "margin_balance": balance,
                         "margin_buy": buy, "short_balance": short})
        if szse_missing:
            logger.warning("SZSE margin unavailable for %s", ",".join(szse_missing))

        df = pd.DataFrame(rows, columns=self._MARGIN_EXPECTED)
        self._cache_set(cache_key, df, TTL_1H)
        return df

    @staticmethod
    def _to_float(value) -> float | None:
        try:
            f = float(value)
        except (TypeError, ValueError):
            return None
        return f if f == f else None  # NaN -> None

    # ---- dragon tiger list -------------------------------------------------

    _DT_COL_MAP: dict[str, str] = {
        "代码": "code",
        "名称": "name",
        "上榜日": "date",
        "收盘价": "close",
        "涨跌幅": "change_pct",
        "成交额": "amount",
        "净买额": "net_buy",
        "买方机构数": "buy_institutions",
        "卖方机构数": "sell_institutions",
        "解读": "reason",
    }

    _DT_EXPECTED = [
        "date", "code", "name", "close", "change_pct",
        "amount", "net_buy", "buy_institutions", "sell_institutions", "reason",
    ]

    def get_dragon_tiger(self, date: str) -> pd.DataFrame:
        """Dragon-tiger (龙虎榜) detail for a trading day.  Cached 24 h.

        Parameters
        ----------
        date : str
            Trading date in ``YYYYMMDD`` format.
        """
        # ★ 2026-09-22：**入参归一化，放在最前面**（必须在第三方边界上做，且要在 cache_key 之前 ——
        #   否则同一个交易日的缓存键会随「传 date 对象还是传字符串」分裂成两个）。
        #   本方法签名注解是 `str`（docstring 也写 `YYYYMMDD`），但**实际调用方**
        #   （`src/data/market/dragon_tiger.py:108` ← `pipeline` 的 `target_date`）
        #   传进来的是 **`datetime.date` 对象**。
        #   而 akshare 内部做 `start_date[:4]` ⇒ 传 date 对象会抛
        #     `TypeError: 'datetime.date' object is not subscriptable`
        #   （实测现场：2026-09-22 10:49 那次 `data fetch --date 2026-09-21 --dragon-tiger`
        #     的 traceback 落在 `akshare/stock_feature/stock_lhb_em.py:27`，
        #     即**已经进了 akshare 才炸**）。
        #   ⚠ 这是**第二层**缺陷：它原先被第一层（`date=` 关键字不存在）完全遮住，
        #     修掉第一层后才暴露出来 ⇒ **修一个入口不等于修一类**。
        date_str = (date.strftime("%Y%m%d") if hasattr(date, "strftime")
                    else str(date).replace("-", "").strip())

        cache_key = self._build_cache_key("dragon_tiger", date_str)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            # ★ 2026-09-22 修（**akshare 签名漂移**，实测非推断）：
            #   原传 `date=date`，而 akshare 1.18.79 的签名是
            #     `stock_lhb_detail_em(start_date='20230403', end_date='20230417')` —— **根本没有 `date` 参数**。
            #   ⇒ 每次调用必抛 `TypeError: got an unexpected keyword argument 'date'`，
            #     被下面的 except 吞掉 ⇒ **`dragon_tiger` 静默零行**。
            #   实测现场（2026-09-22 10:41 那次 `data fetch --date 2026-09-21` 的日志）：
            #     `AKShare call failed after 4 attempts: stock_lhb_detail_em() got an unexpected
            #      keyword argument 'date'` → `Failed to fetch dragon-tiger data for 2026-09-21`
            #   **双向自证**：旧写法必失败；新写法（字符串入参）取到 09-21 **68 行** / 09-18 **58 行**，
            #     而 09-18 的 58 与库内 `dragon_tiger` 09-18 的 58 行**逐位吻合**。
            #   ⚠ 但那次自证用的是**字符串**入参 ⇒ 没复现生产真实的 `date` 对象入参，
            #     所以它没抓到第二层。**测试入参类型必须与生产一致。**
            raw = self._call_with_retry(
                ak.stock_lhb_detail_em,
                start_date=date_str,
                end_date=date_str,
            )
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch dragon-tiger data for %s", date)
            return pd.DataFrame(columns=self._DT_EXPECTED)

        try:
            df = df.rename(columns=self._DT_COL_MAP)
            keep = [c for c in self._DT_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._DT_EXPECTED:
                if col not in df.columns:
                    df[col] = None
            df = df[self._DT_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process dragon-tiger data for %s", date)
            return pd.DataFrame(columns=self._DT_EXPECTED)

        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ---- industry classification -------------------------------------------

    _INDUSTRY_EXPECTED = ["industry_code", "industry_name", "stock_count"]

    def get_industry_classification(self) -> pd.DataFrame:
        """Shenwan (申万) industry board classification.  Cached 24 h."""
        cache_key = self._build_cache_key("industry_classification")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = self._call_with_retry(ak.stock_board_industry_name_em)
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch industry classification")
            return pd.DataFrame(columns=self._INDUSTRY_EXPECTED)

        try:
            col_rename: dict[str, str] = {}
            for col in df.columns:
                if col in ("板块代码", "code", "board_code"):
                    col_rename[col] = "industry_code"
                elif col in ("板块名称", "name", "board_name"):
                    col_rename[col] = "industry_name"
                elif col in ("股票数量", "stock_count", "count"):
                    col_rename[col] = "stock_count"
            df = df.rename(columns=col_rename)

            keep = [c for c in self._INDUSTRY_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._INDUSTRY_EXPECTED:
                if col not in df.columns:
                    df[col] = ""
            df = df[self._INDUSTRY_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process industry classification")
            return pd.DataFrame(columns=self._INDUSTRY_EXPECTED)

        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ---- sector performance ------------------------------------------------

    _SECTOR_PERF_COL_MAP: dict[str, str] = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "涨跌幅": "change_pct",
    }

    _SECTOR_PERF_EXPECTED = [
        "date", "sector_name", "open", "high", "low", "close",
        "volume", "amount", "change_pct",
    ]

    def get_sector_performance(self, date: str) -> pd.DataFrame:
        """Industry sector performance for a trading day.  Cached 1 h.

        Iterates over all Shenwan industry boards and retrieves performance
        data filtered to *date*.

        Parameters
        ----------
        date : str
            Trading date in ``YYYYMMDD`` format.
        """
        cache_key = self._build_cache_key("sector_performance", date)

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        # First get the industry list so we know which sectors to query
        industries = self.get_industry_classification()
        if industries.empty:
            return pd.DataFrame(columns=self._SECTOR_PERF_EXPECTED)

        frames: list[pd.DataFrame] = []

        import akshare as ak

        sector_names = industries.get("industry_name", pd.Series(dtype=str))
        for sector in sector_names:
            if not sector:
                continue
            try:
                raw = self._call_with_retry(
                    ak.stock_board_industry_hist_em,
                    symbol=str(sector),
                    period="日k",
                )
                if isinstance(raw, pd.DataFrame) and not raw.empty:
                    raw = raw.copy()
                    raw["sector_name"] = sector
                    frames.append(raw)
            except Exception:
                logger.debug(
                    "Failed to fetch performance for sector %s", sector
                )

        if not frames:
            return pd.DataFrame(columns=self._SECTOR_PERF_EXPECTED)

        try:
            df = pd.concat(frames, ignore_index=True)
            df = df.rename(columns=self._SECTOR_PERF_COL_MAP)

            keep = [c for c in self._SECTOR_PERF_EXPECTED if c in df.columns]
            df = df[keep]
            for col in self._SECTOR_PERF_EXPECTED:
                if col not in df.columns:
                    df[col] = None

            # Filter by date
            if "date" in df.columns:
                df["date"] = df["date"].astype(str)
                df = df[df["date"].str.replace("-", "") == date]

            df = df[self._SECTOR_PERF_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process sector performance data")
            return pd.DataFrame(columns=self._SECTOR_PERF_EXPECTED)

        self._cache_set(cache_key, df, TTL_1H)
        return df

    # ---- trade calendar ----------------------------------------------------

    _CALENDAR_EXPECTED = ["trade_date", "is_trading_day"]

    def get_trade_calendar(self) -> pd.DataFrame:
        """A-share trading calendar (historical + near-future).  Cached 24 h."""
        cache_key = self._build_cache_key("trade_calendar")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = self._call_with_retry(ak.tool_trade_date_hist_sina)
            df: pd.DataFrame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame()
        except Exception:
            logger.exception("Failed to fetch trade calendar")
            return pd.DataFrame(columns=self._CALENDAR_EXPECTED)

        try:
            col_rename: dict[str, str] = {}
            for col in df.columns:
                if col in ("trade_date", "日期", "date"):
                    col_rename[col] = "trade_date"
            df = df.rename(columns=col_rename)

            if "trade_date" in df.columns:
                df["trade_date"] = df["trade_date"].astype(str)
                df["is_trading_day"] = True
                df = df[["trade_date", "is_trading_day"]]
            else:
                df = pd.DataFrame(columns=self._CALENDAR_EXPECTED)

            df = df[self._CALENDAR_EXPECTED].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to process trade calendar")
            return pd.DataFrame(columns=self._CALENDAR_EXPECTED)

        self._cache_set(cache_key, df, TTL_24H)
        return df
