import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

print("news_articles 日期分布(近10天):")
for r in c.execute(
    "SELECT date(publish_time), COUNT(*) FROM news_articles "
    "GROUP BY date(publish_time) ORDER BY date(publish_time) DESC LIMIT 10"
).fetchall():
    print(" ", r)

print("\nnews_articles category 分布:")
for r in c.execute(
    "SELECT category, COUNT(*) FROM news_articles GROUP BY category ORDER BY COUNT(*) DESC"
).fetchall():
    print(" ", r)

print("\npolicy_events 日期分布:")
for r in c.execute(
    "SELECT publish_date, COUNT(*) FROM policy_events GROUP BY publish_date ORDER BY publish_date DESC LIMIT 10"
).fetchall():
    print(" ", r)

c.close()
