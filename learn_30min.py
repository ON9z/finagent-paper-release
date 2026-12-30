"""30-minute intensive learning session for FinAgent.
Scrapes financial sites, extracts knowledge, stores to memory.
Runs 6 cycles of 5 minutes each."""
import sys; sys.path.insert(0, '.')
import time
from datetime import date, datetime

print("=" * 60)
print("  FinAgent 30-Minute Learning Session")
print(f"  Start: {datetime.now().strftime('%H:%M:%S')}")
print("=" * 60)

from src.agent.web_learner import WebLearner
from src.agent.memory import AgentMemory
from src.agent.sina_learner import SinaLearner
from src.data.sources.sina_client import SinaClient

wl = WebLearner()
mem = AgentMemory()
today = str(date.today())

total_articles = 0
total_concepts = set()
total_insights = 0

for cycle in range(1, 7):
    cycle_start = time.time()
    print(f"\n--- Cycle {cycle}/6 [{datetime.now().strftime('%H:%M:%S')}] ---")

    # 1. Scrape financial sites
    print("  Scraping Sina + Eastmoney...")
    result = wl.learn_from_all_sources()
    articles = result['articles_total']
    concepts = result['concepts']
    total_articles += articles
    total_concepts.update(concepts)
    print(f"  -> {articles} articles, {len(concepts)} concepts: {', '.join(concepts[:5])}")

    # 2. Sina market learning
    print("  Market learning (Sina)...")
    try:
        sl = SinaLearner(cache_enabled=True)
        report = sl.daily_learning_report()
        insights = report.get('synthesized_insights', [])
        total_insights += len(insights)
        print(f"  -> {len(insights)} market insights")
    except Exception as e:
        print(f"  -> skipped: {e}")

    # 3. Seed knowledge refresh
    seeded = wl.seed_knowledge_to_memory()
    if seeded > 0:
        print(f"  -> {seeded} new seed knowledge items added")

    # 4. Cleanup noise
    cleaned = mem.cleanup_noise(min_importance=0.35, max_age_days=1)
    if cleaned > 0:
        print(f"  -> Cleaned {cleaned} noise memories")

    # 5. Show memory stats
    stats = mem.stats()
    print(f"  Memory: {stats['total_memories']} total, "
          f"wisdom: {len(mem.get_wisdom(limit=50))} items")

    # Wait for next cycle
    elapsed = time.time() - cycle_start
    sleep_time = max(30, 300 - elapsed)  # Each cycle ~5 min
    print(f"  Waiting {sleep_time:.0f}s...")
    time.sleep(sleep_time)

# Final summary
print("\n" + "=" * 60)
print("  30-Minute Learning Complete!")
print(f"  End: {datetime.now().strftime('%H:%M:%S')}")
print(f"  Articles scraped: {total_articles}")
print(f"  Unique concepts: {len(total_concepts)}")
print(f"  Market insights: {total_insights}")
stats = mem.stats()
print(f"  Total memories: {stats['total_memories']}")
print(f"  Wisdom items: {len(mem.get_wisdom(limit=50))}")
print(f"  Top concepts: {', '.join(sorted(total_concepts)[:15])}")
print("=" * 60)
