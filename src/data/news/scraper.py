"""Multi-source financial news scraper.

Sources: eastmoney (东方财富), sina (新浪财经), cls (财联社).

Fetches recent news from free APIs, deduplicates, and returns structured data.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

import httpx
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# Default request headers
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def scrape_eastmoney(pages: int = 1) -> list[dict]:
    """Scrape news headlines from eastmoney (东方财富) homepage.

    Note: Only extracts titles and URLs from the listing page.
    Full article content requires per-article fetching (future enhancement).
    Publish date is parsed from the article URL (/a/YYYYMMDD<seq>), date-only (00:00)."""
    articles = []
    try:
        import urllib.request, re, html as html_mod
        url = "https://www.eastmoney.com/"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw_bytes = resp.read()
        # Decode with encoding detection
        html = None
        for enc in ["utf-8", "gbk", "gb2312"]:
            try:
                decoded = raw_bytes.decode(enc)
                if any("一" <= c <= "鿿" for c in decoded[:500]):
                    html = decoded
                    break
            except Exception:
                continue
        if html is None:
            html = raw_bytes.decode("utf-8", errors="replace")

        # Extract <a> tags with href pointing to news articles
        # Match common eastmoney article URL patterns: /a/... is the standard format
        news_pattern = re.compile(
            r'<a[^>]*href="(https?://(?:finance\.eastmoney\.com|fund\.eastmoney\.com)/a/[^"]+)"[^>]*>'
            r'([^<]{10,150})</a>',
            re.IGNORECASE,
        )
        matches = news_pattern.findall(html)
        seen = set()
        for href, title in matches[:50]:
            title = html_mod.unescape(title).strip()
            title = re.sub(r'<[^>]+>', '', title)
            if title and len(title) >= 10 and title not in seen:
                seen.add(title)
                # 发布日期藏在 URL 里: /a/YYYYMMDD<seq>.html(东财文章 ID 日期前缀)
                pub_time = None
                _m = re.search(r'/a/(\d{8})', href)
                if _m:
                    try:
                        pub_time = datetime.strptime(_m.group(1), "%Y%m%d")
                    except ValueError:
                        pub_time = None
                articles.append({
                    "title": title,
                    "content": "",  # Listing page — no article body
                    "summary": title[:200],
                    "url": href,
                    "source": "eastmoney",
                    "publish_time": pub_time,  # 仅日期(00:00), 列表页无精确时刻
                    "category": "",
                    "tags": "",
                })
        logger.info("eastmoney scraped", total=len(articles))
    except Exception as e:
        logger.debug("eastmoney scraper skipped: %s", e)
    return articles


def scrape_eastmoney_fast(limit: int = 100) -> list[dict]:
    """Scrape 东财 7×24 快讯 (分钟级 showTime) — 盘中实时新闻冗余源。

    与 homepage 版 scrape_eastmoney 不同: 那份只有日期精度(从 URL 挖),
    这份快讯 API 返回分钟级 showTime, 适合作盘中事件闸门的 sina 降级备份。

    Args:
        limit: Maximum number of articles.

    Returns:
        List of article dicts (publish_time 为分钟级 datetime)。
    """
    import uuid

    articles = []
    try:
        with httpx.Client(timeout=15, headers=HEADERS) as client:
            resp = client.get(
                "https://np-listapi.eastmoney.com/comm/web/getFastNewsList",
                params={
                    "client": "web",
                    "biz": "web_724",
                    "fastColumn": "102",          # 102 = 全部快讯
                    "sortEnd": "",
                    "pageSize": str(min(limit, 100)),
                    "req_trace": str(uuid.uuid4()),
                },
                headers={**HEADERS, "Referer": "https://www.eastmoney.com/"},
            )
            if resp.status_code != 200:
                logger.warning("eastmoney_fast scrape failed", status=resp.status_code)
                return articles
            data = resp.json()
            items = (data.get("data") or {}).get("fastNewsList") or []
            for it in items:
                title = (it.get("title") or "").strip()
                if not title:
                    continue
                content = it.get("summary") or ""
                articles.append({
                    "title": title,
                    "content": content,
                    "summary": content[:200],
                    "url": str(it.get("code") or ""),
                    "source": "eastmoney_fast",
                    "publish_time": _parse_time(it.get("showTime")),
                    "category": "",
                    "tags": "",
                })
    except Exception as e:
        logger.warning("eastmoney_fast scraper failed", error=str(e))

    logger.info("eastmoney_fast scraped", total=len(articles))
    return articles[:limit]


def scrape_sina(limit: int = 100) -> list[dict]:
    """Scrape news from sina finance (新浪财经) RSS feed.

    Uses the free RSS/XML feed.

    Args:
        limit: Maximum number of articles.

    Returns:
        List of article dicts.
    """
    articles = []

    try:
        import xml.etree.ElementTree as ET

        with httpx.Client(timeout=30, headers=HEADERS) as client:
            # Sina finance news RSS
            urls = [
                "https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2509&k=&num=50&page=1",
                "https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2510&k=&num=50&page=1",
            ]

            for url in urls:
                try:
                    resp = client.get(url)
                    if resp.status_code != 200:
                        continue

                    data = resp.json()
                    items = data.get("result", {}).get("data", [])

                    for item in items:
                        pub_time = _parse_time(item.get("ctime"))
                        article = {
                            "title": item.get("title", ""),
                            "content": item.get("intro", ""),
                            "summary": item.get("intro", "")[:200] if item.get("intro") else "",
                            "url": item.get("url", ""),
                            "source": "sina",
                            "publish_time": pub_time,
                            "category": item.get("channel", {}).get("name", ""),
                            "tags": item.get("keywords", ""),
                        }
                        if article["title"]:
                            articles.append(article)

                except Exception as e:
                    logger.warning("sina feed failed", error=str(e))
                    continue

    except Exception as e:
        logger.error("sina scraper failed", error=str(e))

    logger.info("sina scraped", total=len(articles))
    return articles[:limit]


def scrape_cls(limit: int = 100) -> list[dict]:
    """Scrape news from cls.cn (财联社) — Chinese financial news app.

    Uses their public API.

    Args:
        limit: Maximum number of articles.

    Returns:
        List of article dicts.
    """
    articles = []

    try:
        with httpx.Client(timeout=30, headers=HEADERS) as client:
            url = "https://www.cls.cn/api/sw?app=CailianpressWeb&os=web&sv=7.7.7"

            # Get latest telegraph (电报)
            payload = {
                "app": "CailianpressWeb",
                "os": "web",
                "sv": "7.7.7",
                "sign": "",
            }

            try:
                items = []
                resp = client.get(
                    "https://www.cls.cn/api/telegraph/list",
                    params={"category": "all", "rn": min(limit, 100), "last_time": ""},
                    headers=HEADERS,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get("data", {}).get("roll_data", [])

                    for item in items:
                        pub_time = None
                        if item.get("ctime"):
                            pub_time = _parse_time(item["ctime"])
                        article = {
                            "title": item.get("title", ""),
                            "content": item.get("content", ""),
                            "summary": item.get("brief", "") or item.get("content", "")[:200],
                            "url": f"https://www.cls.cn/detail/{item.get('id', '')}",
                            "source": "cls",
                            "publish_time": pub_time,
                            "category": item.get("category", ""),
                            "tags": item.get("subjects", ""),
                        }
                        if article["title"]:
                            articles.append(article)

                if resp.status_code != 200:
                    logger.warning("cls scrape failed", status=resp.status_code)
                elif not articles:
                    logger.warning("cls 接口已变更: 200 但 roll_data 为空", status=resp.status_code)
                logger.debug("cls scraped", count=len(articles))

            except Exception as e:
                logger.warning("cls scrape failed", error=str(e))

    except Exception as e:
        logger.error("cls scraper failed", error=str(e))

    logger.info("cls scraped", total=len(articles))
    return articles[:limit]


def scrape_all_sources(
    sources: Optional[list[str]] = None,
    max_per_source: int = 200,
) -> list[dict]:
    """Scrape news from all configured sources in parallel.

    Args:
        sources: List of source names (eastmoney, sina, cls). None = all.
        max_per_source: Maximum articles per source.

    Returns:
        Combined, deduplicated list of article dicts.
    """
    if sources is None:
        # cls 端点 /api/telegraph/list 已 404 下线(见 scrape_cls), 默认不再打它
        sources = ["eastmoney", "sina"]

    scrapers = {
        "eastmoney": lambda: scrape_eastmoney(pages=min(max_per_source // 20, 10)),
        "sina": lambda: scrape_sina(limit=max_per_source),
        "cls": lambda: scrape_cls(limit=max_per_source),
    }

    # Parallel fetch — total time ≈ max(source_time) instead of sum
    from concurrent.futures import ThreadPoolExecutor, as_completed
    all_articles = []
    with ThreadPoolExecutor(max_workers=min(len(sources), 3)) as executor:
        futures = {
            executor.submit(scrapers[src]): src
            for src in sources if src in scrapers
        }
        for future in as_completed(futures):
            src = futures[future]
            try:
                articles = future.result()
                all_articles.extend(articles)
                logger.info("Scraped %s: %d articles", src, len(articles))
            except Exception as e:
                logger.error("Source scrape failed", source=src, error=str(e))

    # Deduplicate by title similarity
    from src.data.news.nlp_pipeline import deduplicate_articles
    deduped = deduplicate_articles(all_articles, threshold=0.7)

    logger.info(
        "Scraping complete",
        total=len(all_articles),
        after_dedup=len(deduped),
    )

    return deduped


def _parse_time(value) -> datetime | None:
    """Parse various time formats from different sources.
    Returns None when parsing fails (caller should handle missing timestamps)."""
    if value is None:
        return None

    if isinstance(value, datetime):
        return value

    if isinstance(value, (int, float)):
        # Unix timestamp
        if value > 1e12:
            value = value / 1000  # Millisecond timestamp
        try:
            return datetime.fromtimestamp(value)
        except (OSError, ValueError, OverflowError):
            return None

    if isinstance(value, str):
        # 纯数字时间戳（秒/毫秒），优先按 Unix 时间戳解析
        # 否则 strptime 会把它误解析为 18xx 年的错误日期
        if value.isdigit():
            ts = int(value)
            if ts > 1e12:
                ts = ts / 1000
            try:
                return datetime.fromtimestamp(ts)
            except (OSError, ValueError, OverflowError):
                pass
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d",
            "%Y%m%d%H%M%S",
            "%Y年%m月%d日 %H:%M:%S",
            "%Y年%m月%d日 %H:%M",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue

    return None
