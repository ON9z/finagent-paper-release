import sqlite3
c = sqlite3.connect(r"C:/Users/<USER>\finagent\agent_memory.db")
rows = c.execute("""
    SELECT category, date, created_at, importance, substr(content,1,150)
    FROM agent_memories
    WHERE content LIKE '%银行%' OR content LIKE '%白酒%'
       OR content LIKE '%600276%' OR content LIKE '%601857%'
       OR content LIKE '%市场广度%' OR content LIKE '%信号准确率%'
       OR content LIKE '%WEAK_BULL%'
    ORDER BY date DESC, created_at DESC
""").fetchall()
for r in rows:
    print(f"[{r[1]} {r[2][:19]}] [{r[0]}] imp={r[3]:.1f} | {r[4]}")
print(f"\nTotal matching: {len(rows)}")

# Also check total memory stats
total = c.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM agent_memories").fetchone()
print(f"\nTotal memories: {total[0]} (from {total[1]} to {total[2]})")
c.close()
