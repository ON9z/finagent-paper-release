"""回补 index_daily 表历史: 用 akshare sina 源(ak.stock_zh_index_daily)拉全历史。

背景: index_daily 此前仅 ~64 天(2026-06-01 起), 生产 regime 检测(get_current_regime)
一直在数据饥饿下跑(MA60=全64天, MA120 从不计算)。东财 index_zh_a_hist 已
RemoteDisconnected 不可用, sina 源可拉 8714 根全历史。

幂等: 按 (code,date) upsert, 重跑无害。amount/pe/pb sina 指数日线不提供, 置 None。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data.market._helpers import safe_float
from src.data.storage.models import IndexDaily
from src.data.storage.repositories import IndexRepo

# 指数代码 → sina symbol(000xxx 沪市 / 399xxx 深市)
MAJOR_INDICES = {
    "000001": "sh000001",  # 上证综指
    "000016": "sh000016",  # 上证50
    "000300": "sh000300",  # 沪深300
    "000688": "sh000688",  # 科创50
    "000852": "sh000852",  # 中证1000
    "399001": "sz399001",  # 深证成指
    "399006": "sz399006",  # 创业板指
}


def fetch_sina(symbol: str) -> pd.DataFrame:
    import akshare as ak
    raw = ak.stock_zh_index_daily(symbol=symbol)
    df = raw.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    for c in ("open", "high", "low", "close", "volume"):
        df[c] = df[c].astype(float)
    df = df.sort_values("date").reset_index(drop=True)
    df["pre_close"] = df["close"].shift(1)
    df["change_pct"] = df["close"].pct_change() * 100.0
    return df


def main() -> int:
    total_insert = total_update = 0
    with IndexRepo() as repo:
        session = repo.session
        for code, sym in MAJOR_INDICES.items():
            try:
                df = fetch_sina(sym)
            except Exception as e:  # noqa: BLE001
                print(f"[FAIL] {code} ({sym}): {e}", file=sys.stderr)
                continue

            # 一次性加载该指数已有行, 内存判断 upsert, 避免 61k 次逐行 SELECT。
            existing = {
                r.date: r for r in session.execute(
                    select(IndexDaily).where(IndexDaily.code == code)
                ).scalars().all()
            }
            ins = upd = 0
            for _, r in df.iterrows():
                d = r["date"]
                obj = existing.get(d)
                if obj is None:
                    obj = IndexDaily(code=code, date=d)
                    existing[d] = obj
                    session.add(obj)
                    ins += 1
                else:
                    upd += 1
                obj.open = safe_float(r["open"])
                obj.high = safe_float(r["high"])
                obj.low = safe_float(r["low"])
                obj.close = safe_float(r["close"])
                obj.pre_close = safe_float(r["pre_close"])
                obj.volume = safe_float(r["volume"])
                obj.change_pct = safe_float(r["change_pct"])
                obj.amount = None
                obj.pe = None
                obj.pb = None

            session.commit()
            print(f"{code} ({sym}): {len(df)} 行, 新增 {ins}, 更新 {upd}")
            total_insert += ins
            total_update += upd

    print(f"合计: 新增 {total_insert}, 更新 {total_update}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
