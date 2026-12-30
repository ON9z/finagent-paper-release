"""历史行情回放器（阶段①）。

把某交易日的盘中分钟快照一次性预加载进内存，按帧切片重建出 ``_scan_signals``
要吃的 quotes DataFrame（列：code/name/price/change_pct/high/low/volume/amount）。

性能要点（用户反馈采纳）：**不做逐 tick 查 SQLite**。一天全市场 ~6851 只 × ~48 帧
≈ 33 万行一次性读进 pandas，之后每帧 `df[df.timestamp==ts]` 内存切片，重放提速一个量级。

数据源说明（纠正一处口径）：用 ``minute_bars``（盘中 Sina 快照，volume/amount 为「当日累计」，
含 timestamp），**不是** ``minute_bars_hist``（那是 baostock 前复权训练数据，每根增量、无盘中时间戳）。
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Optional

import pandas as pd

from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源

MARKET_DATA_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

# _scan_signals 需要的最小列集（itertuples 读 r.code/r.name/r.change_pct/r.price/r.high/r.low/r.volume/r.amount）。
QUOTE_COLUMNS = ["code", "name", "price", "change_pct", "high", "low", "volume", "amount"]


class HistoricalQuotes:
    """单日盘中快照的内存预加载 + 按帧切片。"""

    def __init__(
        self,
        day: date,
        market_db: str = MARKET_DATA_DB,
        minute_db: str = MINUTE_BARS_DB,
    ):
        self.day = day
        self._day_str = day.isoformat()
        self._minute_db = minute_db
        self._market_db = market_db

        self._minute = self._load_minute()
        self._names = self._load_names()
        self._pre_close = self._load_pre_close()

    # ------------------------------------------------------------------
    # 预加载
    # ------------------------------------------------------------------

    def _load_minute(self) -> pd.DataFrame:
        conn = sqlite3.connect(self._minute_db, timeout=30)
        try:
            df = pd.read_sql_query(
                "SELECT code, timestamp, open, high, low, close, volume, amount "
                "FROM minute_bars WHERE timestamp LIKE ?",
                conn, params=(self._day_str + " %",),
            )
        finally:
            conn.close()
        if df.empty:
            return df
        df["code"] = df["code"].astype(str).str.zfill(6)
        return df

    def _load_names(self) -> dict:
        conn = sqlite3.connect(self._market_db, timeout=30)
        try:
            rows = conn.execute("SELECT code, name FROM stocks").fetchall()
            return {str(r[0]).zfill(6): (r[1] or "", 1 if is_st_name(r[1]) else 0)
                    for r in rows}
        finally:
            conn.close()

    def _load_pre_close(self) -> dict:
        """每股当日 pre_close(=前一交易日收盘)。优先取当日 stock_daily 的 pre_close 列；
        若当日 bar 缺失(边界情形)回退到「<当日」最近交易日的 close。"""
        conn = sqlite3.connect(self._market_db, timeout=30)
        try:
            rows = conn.execute(
                "SELECT code, pre_close FROM stock_daily WHERE date=?", (self._day_str,)
            ).fetchall()
            if rows:
                return {str(r[0]).zfill(6): float(r[1]) for r in rows if r[1]}
            # 回退
            rows = conn.execute(
                "SELECT code, close FROM stock_daily "
                "WHERE date=(SELECT MAX(date) FROM stock_daily WHERE date<? AND close>0) AND close>0",
                (self._day_str,),
            ).fetchall()
            return {str(r[0]).zfill(6): float(r[1]) for r in rows if r[1]}
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 切片
    # ------------------------------------------------------------------

    @property
    def frames(self) -> list[str]:
        """当日所有帧时间戳（升序）。"""
        return sorted(self._minute["timestamp"].unique().tolist()) if not self._minute.empty else []

    @property
    def n_codes(self) -> int:
        return self._minute["code"].nunique() if not self._minute.empty else 0

    @property
    def rows_per_code(self) -> float:
        """每码平均快照帧数。稀疏日(08-19=1.57 / 08-20=1.11)≈收盘级, 正常日(08-21+)=9~27。"""
        n = self.n_codes
        return len(self._minute) / n if n else 0.0

    @property
    def is_sparse(self) -> bool:
        """盘中快照稀疏(每码平均 <3 帧), 盘中逐帧重放无意义, 应降级。"""
        return self.rows_per_code < 3.0

    def frame_quotes(self, timestamp: str) -> pd.DataFrame:
        """重建某帧的 quotes DataFrame（内存切片 + 派生 change_pct）。"""
        if self._minute.empty:
            return pd.DataFrame(columns=QUOTE_COLUMNS)
        frame = self._minute[self._minute["timestamp"] == timestamp].copy()
        if frame.empty:
            return pd.DataFrame(columns=QUOTE_COLUMNS)

        frame["price"] = frame["close"]
        pc = self._pre_close
        # change_pct = (现价 / 昨收 - 1) * 100; 无昨收的丢弃
        frame["change_pct"] = frame.apply(
            lambda r: (float(r["close"]) / pc[r["code"]] - 1.0) * 100.0
            if r["code"] in pc and pc[r["code"]] else None, axis=1)
        frame["name"] = frame["code"].map(lambda c: self._names.get(c, ("", 0))[0])
        frame = frame.dropna(subset=["change_pct"])
        frame["volume"] = pd.to_numeric(frame["volume"], errors="coerce").fillna(0.0)
        frame["amount"] = pd.to_numeric(frame["amount"], errors="coerce").fillna(0.0)
        return frame[QUOTE_COLUMNS]

    def close_snapshot(self) -> pd.DataFrame:
        """收盘快照 = 每只股票当日最后一帧（内存 groupby 取末行，不查库）。"""
        if self._minute.empty:
            return pd.DataFrame(columns=QUOTE_COLUMNS)
        last = self._minute.sort_values("timestamp").groupby("code", as_index=False).tail(1)
        return self._snapshot_from(last)

    def _snapshot_from(self, last: pd.DataFrame) -> pd.DataFrame:
        pc = self._pre_close
        out = last.copy()
        out["price"] = out["close"]
        out["change_pct"] = out.apply(
            lambda r: (float(r["close"]) / pc[r["code"]] - 1.0) * 100.0
            if r["code"] in pc and pc[r["code"]] else None, axis=1)
        out["name"] = out["code"].map(lambda c: self._names.get(c, ("", 0))[0])
        out = out.dropna(subset=["change_pct"])
        out["volume"] = pd.to_numeric(out["volume"], errors="coerce").fillna(0.0)
        out["amount"] = pd.to_numeric(out["amount"], errors="coerce").fillna(0.0)
        return out[QUOTE_COLUMNS]
