"""Test P1 modules: futures basis + fundamentals."""
import sys; sys.path.insert(0, ".")

print("=== 1. Futures Basis ===")
from src.data.futures import FuturesBasis
fb = FuturesBasis()
basis = fb.get_basis()
for k, v in basis.items():
    print(f"  {k} {v['name']}: futures={v['futures']} spot={v['spot']} "
          f"basis={v['basis']:+.1f} ({v['basis_pct']:+.2f}%) → {v['sentiment']}")
sent = fb.get_sentiment_summary()
print(f"  Summary: {sent['sentiment']} (score={sent['score']})")

print("\n=== 2. Fundamentals (600519) ===")
from src.data.fundamentals import FundamentalFetcher
ff = FundamentalFetcher()
f = ff.get_fundamentals("600519")
if f:
    for k, v in f.items():
        if k != "fetched_at":
            print(f"  {k}: {v}")
else:
    print("  No data")

print("\n=== 3. Fundamentals batch ===")
stocks = ["600036", "000001", "600276"]
for s in stocks:
    f = ff.get_fundamentals(s)
    if f:
        print(f"  {s}: score={f['score']:.2f} roe={f['roe']}% rev_growth={f['revenue_growth']}% margin={f['gross_margin']}% debt={f['debt_ratio']}%")
    else:
        print(f"  {s}: no data")
