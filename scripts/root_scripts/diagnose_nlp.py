import sys, time
sys.path.insert(0, ".")
from src.data.news.scraper import scrape_all_sources
from src.data.news.nlp_pipeline import detect_category, extract_keywords, extract_entities
from src.data.news.sentiment import analyze_sentiment_rule, estimate_market_impact
from src.data.news.policy_extractor import is_policy_article, extract_policy_event

print("抓取中...")
arts = scrape_all_sources(max_per_source=100)
print(f"抓到 {len(arts)} 篇")

texts = []
for a in arts[:150]:
    t = a.get("title", "")
    if a.get("content"):
        t += " " + a.get("content", "")[:2000]
    texts.append((a, t))

def timed(name, fn, items):
    t = time.time()
    n = 0
    for it in items:
        try:
            fn(it)
            n += 1
        except Exception:
            pass
    print(f"  {name}: {time.time()-t:.1f}s ({n} 次)")

print("\n=== 各 NLP 阶段耗时 ===")
timed("detect_category", lambda it: detect_category(it[1]), texts)
timed("analyze_sentiment_rule", lambda it: analyze_sentiment_rule(it[1]), texts)
timed("extract_keywords", lambda it: extract_keywords(it[1]), texts)
timed("extract_entities", lambda it: extract_entities(it[1]), texts)
timed("estimate_market_impact", lambda it: estimate_market_impact(0.5, 0.8, "policy"), texts)
timed("is_policy_article", lambda it: is_policy_article(it[0]["title"], it[0].get("content")), texts)

def extract_policy(it):
    a, t = it
    if is_policy_article(a["title"], a.get("content")):
        return extract_policy_event(a["title"], a.get("content"), a.get("source"))
    return None
timed("extract_policy_event(仅政策)", lambda it: extract_policy(it), texts)

print("\n全部完成")
