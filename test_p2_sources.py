"""Test P2 data sources: macro + shareholder/block trades."""
import sys; sys.path.insert(0, ".")

print("=== 1. Macro Data (AKShare) ===")

# Test PMI
try:
    import akshare as ak
    df = ak.macro_china_pmi()
    if df is not None and len(df) > 0:
        print(f"  PMI: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
        print(f"  Latest: {dict(df.iloc[-1])}")
    else:
        print("  PMI: no data")
except Exception as e:
    print(f"  PMI: {e}")

# Test CPI
try:
    df = ak.macro_china_cpi_monthly()
    if df is not None and len(df) > 0:
        print(f"\n  CPI: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
        print(f"  Latest: {dict(df.iloc[-1])}")
    else:
        print(f"  CPI: no data")
except Exception as e:
    print(f"  CPI: {e}")

# Test M2 / money supply
try:
    df = ak.macro_china_money_supply()
    if df is not None and len(df) > 0:
        print(f"\n  M2: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
        print(f"  Latest: {dict(df.iloc[-1])}")
    else:
        print(f"  M2: no data")
except Exception as e:
    print(f"  M2: {e}")

# Social financing
try:
    df = ak.macro_china_shrzgm()
    if df is not None and len(df) > 0:
        print(f"\n  社融: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
    else:
        print(f"  社融: no data")
except Exception as e:
    print(f"  社融: {e}")

# =========================================================================
# 2. Shareholder / Block trades
# =========================================================================
print("\n=== 2. Shareholder Data ===")

# Top 10 shareholders
try:
    df = ak.stock_hold_detail_num_change_em(symbol="600519", date="20251231")
    if df is not None and len(df) > 0:
        print(f"  股东户数变化: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
        print(f"  Latest: {dict(df.iloc[-1])}")
    else:
        print("  股东户数: no data")
except Exception as e:
    print(f"  股东户数: {e}")

# Block trades
try:
    df = ak.stock_dzjy_mrmx(symbol="600519", start_date="2026-01-01", end_date="2026-08-12")
    if df is not None and len(df) > 0:
        print(f"\n  大宗交易: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
    else:
        print("\n  大宗交易: no data")
except Exception as e:
    print(f"  大宗交易: {e}")

# Pledge ratio
try:
    df = ak.stock_gpzy_pledge_ratio_em()
    if df is not None and len(df) > 0:
        print(f"\n  股权质押: {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:8]}")
    else:
        print("\n  股权质押: no data")
except Exception as e:
    print(f"  股权质押: {e}")
