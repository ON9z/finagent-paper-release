"""Comprehensive Data Pipeline for ML Training.

Fetches ALL A-share stocks' historical daily data from Sina/akshare.
Efficiently stores in SQLite with feature precomputation.
Supports incremental updates and resume-from-interruption.
"""

import os
import time
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

from src.utils.config_loader import get_data_dir as _gdd
DB_PATH = str(_gdd() / "ml_training.db")
BATCH_SIZE = 20       # Stocks per batch (respect API rate limits)
SLEEP_BETWEEN = 0.3   # Seconds between batches
HISTORY_DAYS = 750    # ~3 years


class MLDataPipeline:
    """Fetch and store all A-share historical data for ML training."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Create tables if not exist."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_daily (
                code TEXT, date TEXT, open REAL, high REAL, low REAL,
                close REAL, volume REAL, amount REAL,
                PRIMARY KEY (code, date)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_date ON stock_daily(date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_code ON stock_daily(code)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS fetch_progress (
                code TEXT PRIMARY KEY, last_date TEXT, fetched_at TEXT
            )
        """)
        conn.commit()
        conn.close()

    def get_all_stock_codes(self) -> list[str]:
        """Get all valid A-share stock codes from existing DB."""
        try:
            import sqlite3 as sql
            # Read from the market_data.db (which has 6744 stocks)
            market_db = str(_gdd() / "database" / "market_data.db")
            if os.path.exists(market_db):
                conn = sql.connect(market_db)
                codes = [r[0] for r in conn.execute(
                    "SELECT code FROM stocks ORDER BY code"
                ).fetchall()]
                conn.close()
                if codes:
                    logger.info("Found %d stocks in market DB", len(codes))
                    return codes
        except Exception as e:
            logger.warning("Market DB read failed: %s", e)

        # Fallback: use known valid codes from earlier training
        logger.warning("Using built-in stock list")
        return [
            "000001","000002","000063","000069","000100","000157","000166",
            "000301","000333","000338","000408","000423","000425","000513",
            "000538","000568","000596","000625","000630","000651","000661",
            "000725","000768","000776","000783","000786","000792","000800",
            "000825","000858","000876","000895","000898","000938","000963",
            "002001","002007","002008","002024","002027","002032","002049",
            "002050","002074","002129","002142","002230","002236","002241",
            "002271","002304","002311","002352","002371","002410","002415",
            "002460","002466","002475","002493","002594","002601","002624",
            "002714","002812","300015","300059","300122","300124","300750",
            "300760","600000","600016","600028","600029","600030","600031",
            "600036","600048","600050","600079","600085","600089","600104",
            "600111","600176","600183","600196","600276","600298","600309",
            "600332","600346","600352","600362","600383","600406","600426",
            "600436","600438","600460","600489","600519","600585","600690",
            "600809","600887","600900","601012","601088","601166","601318",
            "601398","601857","601888","603259","688012","688111","688981",
        ]

    def fetch_stock_data(self, code: str, start: str, end: str) -> pd.DataFrame:
        """Fetch daily data for one stock."""
        try:
            import akshare as ak
            prefix = "sh" if code[0] == "6" else "sz"
            df = ak.stock_zh_a_daily(symbol=f"{prefix}{code}", start_date=start, end_date=end, adjust="qfq")
            if df is not None and len(df) > 0:
                df["code"] = code
                return df[["code","date","open","high","low","close","volume","amount"]]
        except Exception as e:
            logger.debug("Fetch %s: %s", code, e)
        return pd.DataFrame()

    def fetch_all(self, max_stocks: int = 5000, resume: bool = True) -> dict:
        """Fetch historical data for all stocks.
        Args:
            max_stocks: Max number of stocks to fetch
            resume: Skip stocks already fetched today
        Returns summary dict."""
        codes = self.get_all_stock_codes()[:max_stocks]
        end_date = date.today().strftime("%Y%m%d")
        start_date = (date.today() - timedelta(days=HISTORY_DAYS)).strftime("%Y%m%d")

        # Check progress for resume
        conn = sqlite3.connect(self.db_path)
        done = set()
        if resume:
            cur = conn.execute(
                "SELECT code FROM fetch_progress WHERE last_date >= ?", (end_date,)
            )
            done = {r[0] for r in cur.fetchall()}
        conn.close()

        remaining = [c for c in codes if c not in done]
        total = len(remaining)
        stored = 0
        errors = 0

        print(f"Fetching {total} stocks ({start_date}-{end_date})...")
        t0 = time.time()

        for i in range(0, total, BATCH_SIZE):
            batch = remaining[i:i + BATCH_SIZE]
            conn = sqlite3.connect(self.db_path)

            for code in batch:
                try:
                    df = self.fetch_stock_data(code, start_date, end_date)
                    if len(df) > 0:
                        df.to_sql("stock_daily", conn, if_exists="append", index=False,
                                 method="multi", chunksize=500)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_progress VALUES (?,?,?)",
                            (code, end_date, datetime.now().isoformat())
                        )
                        stored += 1
                    else:
                        errors += 1
                except Exception:
                    errors += 1
                time.sleep(0.05)  # Micro-pause between stocks

            conn.commit()
            conn.close()

            elapsed = time.time() - t0
            pct = (stored + errors) / total * 100
            eta = elapsed / max(stored + errors, 1) * (total - stored - errors)
            print(f"\r  Progress: {pct:.0f}% ({stored} ok, {errors} err) ETA {eta/60:.0f}min", end="")

            time.sleep(SLEEP_BETWEEN)  # Respect API between batches

        conn = sqlite3.connect(self.db_path)
        row_count = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
        stock_count = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily").fetchone()[0]
        conn.close()

        result = {
            "stocks_fetched": stored,
            "errors": errors,
            "total_rows": row_count,
            "unique_stocks": stock_count,
            "elapsed_min": round((time.time() - t0) / 60, 1),
        }
        logger.info("Data pipeline: %d stocks, %d rows", stock_count, row_count)
        return result

    def load_training_data(self, min_days: int = 60, max_stocks: int = 200) -> pd.DataFrame:
        """Load data from SQLite for ML training.
        Only includes stocks with >= min_days of history."""
        conn = sqlite3.connect(self.db_path)
        # Get stocks with enough data
        cur = conn.execute("""
            SELECT code, COUNT(*) as cnt FROM stock_daily
            GROUP BY code HAVING cnt >= ?
            ORDER BY cnt DESC LIMIT ?
        """, (min_days, max_stocks))
        valid_codes = [r[0] for r in cur.fetchall()]
        if not valid_codes:
            conn.close()
            return pd.DataFrame()

        # Load all data for valid codes
        placeholders = ",".join("?" * len(valid_codes))
        df = pd.read_sql_query(
            f"SELECT * FROM stock_daily WHERE code IN ({placeholders}) ORDER BY code, date",
            conn, params=valid_codes
        )
        conn.close()
        logger.info("Loaded %d stocks, %d rows for training", len(valid_codes), len(df))
        return df
