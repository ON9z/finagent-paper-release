import sys, sqlite3
import pandas as pd
sys.path.insert(0, ".")
from src.ml.predictor import MLPredictor

p = MLPredictor()
print("daily_ready:", p.daily_ready, "| minute_ready:", p.minute_ready)

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
df = pd.read_sql_query(
    "SELECT date, open, high, low, close, volume, amount "
    "FROM stock_daily WHERE code='600519' ORDER BY date DESC LIMIT 80",
    c,
)
c.close()
df = df.iloc[::-1].reset_index(drop=True)

r_daily = p.predict_daily(df)
r_minute = p.predict_minute(df)
print("predict_daily(茅台):", r_daily)
print("predict_minute(茅台):", r_minute)
