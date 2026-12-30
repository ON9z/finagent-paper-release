import sys; sys.path.insert(0, ".")
from src.data.overnight import fetch_overnight_sentiment

s = fetch_overnight_sentiment(force=True)
print(f"=== 隔夜外盘情绪 ===")
print(f"A50期货涨跌: {s['a50_change']:+.2f}%")
print(f"离岸人民币:   {s['cnh_change']:+.3f}%")
print(f"纳斯达克金龙: {s['hxc_change']:+.2f}%")
print(f"情绪: {s['sentiment']} (score={s['score']:+.2f})")
