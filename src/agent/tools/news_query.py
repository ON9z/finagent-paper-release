"""Function-calling tool: search and query news."""

from datetime import date, timedelta
from typing import Optional


def search_news(
    keyword: str,
    days: int = 7,
    limit: int = 20,
) -> list[dict]:
    """Search recent news by keyword.

    Args:
        keyword: Search keyword (Chinese or English).
        days: Look back N days.
        limit: Max results.

    Returns:
        List of matching article dicts.
    """
    from src.data.storage.repositories import NewsRepo

    with NewsRepo() as repo:
        articles = repo.search(keyword, limit=limit)

    results = []
    for a in articles:
        pub_time = a.publish_time.isoformat() if a.publish_time else ""
        results.append({
            "id": a.id,
            "source": a.source,
            "title": a.title,
            "summary": a.summary[:100] if a.summary else "",
            "publish_time": pub_time,
            "category": a.category,
        })

    return results


def get_recent_news(
    limit: int = 20,
    category: Optional[str] = None,
) -> list[dict]:
    """Get most recent news articles.

    Args:
        limit: Max articles.
        category: Filter by category (market/policy/company/industry/macro).

    Returns:
        List of article dicts.
    """
    from src.data.storage.repositories import NewsRepo

    results = []
    # ⚠ 序列化必须在 session 关闭【之前】完成：`a.sentiment` 是惰性关系，
    #    出了 `with` 块就是 DetachedInstanceError（2026-10-20 实测 60/60 全抛，
    #    连无参调用也抛 ⇒ 该工具当时 100% 不可用）。
    with NewsRepo() as repo:
        articles = repo.get_recent(days=7, limit=limit)
        for a in articles:
            if category and a.category != category:
                continue
            results.append({
                "id": a.id,
                "source": a.source,
                "title": a.title,
                "category": a.category,
                "publish_time": a.publish_time.isoformat() if a.publish_time else "",
                "sentiment_score": (
                    a.sentiment.sentiment_score
                    if hasattr(a, 'sentiment') and a.sentiment else None
                ),
            })
            if len(results) >= limit:
                break

    return results


def get_latest_policies(
    days: int = 30,
    limit: int = 10,
) -> list[dict]:
    """Get latest policy events.

    Args:
        days: Look back days.
        limit: Max results.

    Returns:
        List of policy event dicts.
    """
    from src.data.storage.repositories import PolicyRepo

    with PolicyRepo() as repo:
        events = repo.get_recent(days=days)

    results = []
    for e in events[:limit]:
        results.append({
            "id": e.id,
            "title": e.title,
            "department": e.department,
            "category": e.category,
            "publish_date": str(e.publish_date) if e.publish_date else "",
            "impact_score": e.impact_score,
            "summary": e.summary[:150] if e.summary else "",
        })

    return results
