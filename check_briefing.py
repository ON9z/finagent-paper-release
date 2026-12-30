"""Check today's briefing generation status."""
import sqlite3, json, urllib.request
from datetime import date, datetime

today = str(date.today())
now = datetime.now().strftime("%H:%M:%S")
print(f"=== FinAgent Briefing Check === {now}")
print(f"Today: {today} ({['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][date.today().weekday()]})")

# 1. Server health
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/health', timeout=5).read())
    print(f"\n--- Server Health ---")
    print(f"Score: {d['score']}/100")
    if d.get('issues'):
        for i in d['issues']:
            print(f"  Issue: {i}")
except Exception as e:
    print(f"\n--- Server Health ---")
    print(f"ERROR: {e}")

# 2. Briefing API
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/briefing', timeout=5).read())
    print(f"\n--- Briefing API ({d.get('date','?')}) ---")
    m = d.get('morning', '')
    md = d.get('midday', '')
    e = d.get('evening', '')
    print(f"morning: {'YES ('+str(len(m))+' chars)' if m else 'NO'}")
    print(f"midday:  {'YES ('+str(len(md))+' chars)' if md else 'NO'}")
    print(f"evening: {'YES ('+str(len(e))+' chars)' if e else 'NO'}")
    print(f"has_ai:  {d.get('has_ai', False)}")
    if m:
        print(f"\n  Morning preview: {m[:200]}...")
    if md:
        print(f"\n  Midday preview: {md[:200]}...")
except Exception as e:
    print(f"\n--- Briefing API ---")
    print(f"ERROR: {e}")

# 3. Daemon status
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/daemon', timeout=5).read())
    print(f"\n--- Daemon ---")
    print(f"status: {d.get('status','?')}")
    print(f"last_scan: {d.get('last_scan','?')}")
    print(f"trades_today: {d.get('trades_today',0)}")
    print(f"signals_today: {d.get('signals_today',0)}")
    print(f"safe_mode: {d.get('safe_mode',False)}")
    print(f"panic_mode: {d.get('panic_mode',False)}")
except Exception as e:
    print(f"\n--- Daemon ---")
    print(f"ERROR: {e}")

# 4. Scheduler events
try:
    d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/scheduler', timeout=5).read())
    print(f"\n--- Scheduler ---")
    print(f"running: {d.get('running','?')}")
    events = d.get('events_today', {})
    if events:
        for k, v in events.items():
            print(f"  {k}: {'DONE' if v else 'PENDING'}")
    else:
        print(f"  (no events recorded)")
    ne = d.get('next_event', {})
    if ne:
        print(f"next_event: {ne.get('event','?')} @ {ne.get('time','?')}")
except Exception as e:
    print(f"\n--- Scheduler ---")
    print(f"ERROR: {e}")

# 5. Database briefing records
try:
    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    rows = conn.execute(
        "SELECT llm_model, market_summary, generated_at FROM daily_briefings "
        "WHERE date=? ORDER BY generated_at DESC", (today,)
    ).fetchall()
    print(f"\n--- DB Briefings ({today}) ---")
    print(f"Count: {len(rows)}")
    for i, (model, summary, gtime) in enumerate(rows):
        model_str = (model or "no_model")[:40]
        gtime_str = (gtime or "?")[:19]
        summary_str = (summary or "")[:150].replace('\n', ' ')
        print(f"  [{i+1}] model={model_str} time={gtime_str}")
        print(f"      {summary_str}")
    if not rows:
        # Check recent days
        recent = conn.execute(
            "SELECT date, llm_model, generated_at FROM daily_briefings "
            "ORDER BY date DESC LIMIT 10"
        ).fetchall()
        print(f"\n  Recent briefings (last 10):")
        for r in recent:
            print(f"    date={r[0]} model={(r[1] or 'no_model')[:30]} time={r[2]}")
    conn.close()
except Exception as e:
    print(f"\n--- DB Briefings ---")
    print(f"ERROR: {e}")

# 6. Agent memories about briefing/market
try:
    conn = sqlite3.connect(r"C:/Users/<USER>\finagent\agent_memory.db")
    rows = conn.execute(
        "SELECT category, content, date, importance FROM agent_memories "
        "WHERE date=? ORDER BY importance DESC LIMIT 5", (today,)
    ).fetchall()
    print(f"\n--- Agent Memories ({today}) ---")
    print(f"Count: {len(rows)}")
    for cat, content, d, imp in rows:
        print(f"  [{cat}] imp={imp:.1f}: {(content or '')[:120]}")
    if not rows:
        total = conn.execute("SELECT COUNT(*) FROM agent_memories").fetchone()[0]
        recent_dates = conn.execute(
            "SELECT date, COUNT(*) FROM agent_memories GROUP BY date ORDER BY date DESC LIMIT 5"
        ).fetchall()
        print(f"  Total memories: {total}")
        print(f"  Recent dates: {recent_dates}")
    conn.close()
except Exception as e:
    print(f"\n--- Agent Memories ---")
    print(f"ERROR: {e}")

print("\n=== Check Complete ===")
