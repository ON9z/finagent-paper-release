"""Bilibili financial education content learner.

Scrapes Bilibili search result pages (HTML) to extract video metadata.
No API key or authentication required — uses public web pages.

Knowledge is quality-filtered, cached locally on D: drive,
and stored to AgentMemory for cumulative AI improvement.

Rate-limited to be friendly to Bilibili servers.
"""

import json
import re
import time as time_module
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import urllib.request
import urllib.error
import html

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def _get_cache_path() -> Path:
    try:
        from src.utils.config_loader import get_config
        cfg = get_config()
        from src.utils.config_loader import get_data_dir
        cache_dir = cfg.get("cache.dir") or cfg.get("cache", {}).get("dir")
        if cache_dir:
            return Path(cache_dir) / "bilibili_knowledge.json"
        return get_data_dir() / "cache" / "bilibili_knowledge.json"
    except Exception:
        return Path("./data/cache/bilibili_knowledge.json")

CACHE_FILE = _get_cache_path()

# Financial learning topics
FINANCE_TOPICS = [
    "A股操盘技巧",
    "股票技术分析实战",
    "K线形态识别",
    "成交量分析",
    "风险控制仓位管理",
    "MACD战法",
    "均线系统",
    "波段操作",
    "龙头战法",
    "北向资金",
    "量化交易入门",
    "交易心理学",
    "ETF投资策略",
    "可转债策略",
    "复盘方法",
]

QUALITY_KEYWORDS = [
    "干货", "实战", "技巧", "策略", "教学", "入门", "进阶",
    "复盘", "总结", "深度", "详解", "精华", "实战经验",
    "年化", "回测", "量化", "基本面", "技术面", "仓位",
    "止损", "止盈", "风险", "资金管理",
]

LOW_QUALITY_KEYWORDS = [
    "荐股", "内幕", "稳赚", "翻倍", "暴富", "跟庄",
    "必涨", "内幕消息", "独家", "秘密",
    "广告", "加群", "微信", "QQ群", "免费领",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


class BilibiliLearner:
    """Learns financial concepts from Bilibili search results (HTML scraping).

    Extracts video titles, authors, play counts, and descriptions from
    Bilibili's public search result pages. Quality-filtered content is
    stored to AgentMemory for cumulative knowledge building.
    """

    def __init__(self, cache_enabled: bool = True):
        self._cache_enabled = cache_enabled
        self._last_request_time = 0.0

    # ── Public API ────────────────────────────────────────────────────────

    def learn(self, topic: str = "A股操盘技巧", max_results: int = 15) -> list[dict]:
        """Search Bilibili and extract video metadata from search results HTML."""
        if self._cache_enabled:
            cached = self._load_cache()
            key = f"{topic}_{date.today()}"
            if key in cached:
                return cached[key]

        results = []
        try:
            self._rate_limit()
            query = urllib.parse.quote(topic)
            url = f"https://search.bilibili.com/video?keyword={query}&order=click"

            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                page_html = resp.read().decode("utf-8", errors="replace")

            # Parse video data from the HTML
            results = self._parse_search_results(page_html, max_results)

            if results:
                logger.info(f"Bilibili: {topic} -> {len(results)} videos")
            else:
                logger.debug(f"Bilibili: {topic} -> no results parsed")

        except urllib.error.HTTPError as e:
            logger.warning(f"Bilibili HTTP {e.code} for: {topic}")
        except Exception as e:
            logger.warning(f"Bilibili error for {topic}: {e}")

        # Cache results
        if self._cache_enabled and results:
            cached = self._load_cache()
            cached[f"{topic}_{date.today()}"] = results
            self._save_cache(cached)

        return results

    def learn_and_store(self, max_topics: int = 3) -> dict:
        """Learn from Bilibili and store quality content to AgentMemory.

        Returns summary dict."""
        summary = {
            "topics_learned": 0, "videos_total": 0,
            "concepts": [], "stored_to_memory": 0,
        }

        for topic in FINANCE_TOPICS:
            if summary["topics_learned"] >= max_topics:
                break
            try:
                results = self.learn(topic, max_results=10)
                if results:
                    quality = self.filter_quality(results)
                    if quality:
                        summary["topics_learned"] += 1
                        summary["videos_total"] += len(quality)
                        concepts = self.extract_concepts(quality)
                        summary["concepts"].extend(concepts)

                        # Store to AgentMemory
                        top = quality[0]
                        try:
                            from src.agent.memory import AgentMemory
                            mem = AgentMemory()
                            mem.remember(
                                category="pattern_recognition",
                                content=(
                                    f"[B站学习] {topic}: {top['title']} "
                                    f"by {top['author']} ({top['plays']}播放) "
                                    f"质量{top.get('quality_score','?')}/100"
                                ),
                                context=json.dumps({
                                    "source": "bilibili",
                                    "topic": topic,
                                    "concepts": concepts[:5],
                                    "url": top.get("url", ""),
                                }, ensure_ascii=False),
                                importance=0.45,
                                date=str(date.today()),
                            )
                            summary["stored_to_memory"] += 1
                        except Exception:
                            pass

                time_module.sleep(2.5)
            except Exception as e:
                logger.warning(f"Topic {topic}: {e}")

        return summary

    # ── HTML Parsing ──────────────────────────────────────────────────────

    def _parse_search_results(self, html_text: str, max_results: int) -> list[dict]:
        """Parse Bilibili search result page HTML for video data.

        Looks for:
        1. Embedded JSON-LD or __INITIAL_STATE__ data
        2. Video card HTML elements as fallback
        """
        results = []

        # Method 1: Try to extract __INITIAL_STATE__ JSON
        match = re.search(
            r'window\.__INITIAL_STATE__\s*=\s*(\{.+?\});\s*\(function',
            html_text, re.DOTALL
        )
        if not match:
            match = re.search(
                r'window\.__INITIAL_STATE__\s*=\s*(\{.+?\});?\s*</script>',
                html_text, re.DOTALL
            )

        if match:
            try:
                state = json.loads(match.group(1))
                video_data = (
                    state.get("flow", {})
                    .get("result", [])
                )
                if not video_data:
                    # Try alternative paths
                    video_data = state.get("video", {}).get("result", [])

                for item in video_data[:max_results]:
                    if isinstance(item, dict):
                        results.append({
                            "title": self._clean_html(item.get("title", "")),
                            "description": self._clean_html(item.get("description", ""))[:300],
                            "tags": item.get("tag", ""),
                            "author": item.get("author", ""),
                            "plays": self._parse_play_count(item.get("play", 0)),
                            "url": item.get("arcurl", "") or
                                   f"https://www.bilibili.com/video/{item.get('bvid', '')}",
                            "duration": item.get("duration", ""),
                        })
            except (json.JSONDecodeError, KeyError, TypeError):
                pass

        # Method 2: Fallback — parse video cards from HTML
        if not results:
            results = self._parse_video_cards(html_text, max_results)

        # Score and add quality
        for r in results:
            q = self.score_quality(r)
            r["quality_score"] = q["score"]

        # Sort by quality
        results.sort(key=lambda x: -x.get("quality_score", 0))
        return results[:max_results]

    def _parse_video_cards(self, html_text: str, max_results: int) -> list[dict]:
        """Fallback: extract video info from HTML card elements."""
        results = []

        # Look for video items with title links
        # Pattern: <a ... title="视频标题" ... href="//www.bilibili.com/video/BV...">
        video_pattern = re.compile(
            r'<a[^>]*title="([^"]*)"[^>]*href="//www\.bilibili\.com/video/([^"?]*)[^"]*"[^>]*>',
            re.DOTALL
        )
        matches = video_pattern.findall(html_text)
        seen = set()
        for title, bvid in matches[:max_results]:
            title = self._clean_html(title)
            if title and bvid and bvid not in seen:
                seen.add(bvid)
                results.append({
                    "title": title[:100],
                    "description": "",
                    "tags": "",
                    "author": "",
                    "plays": 0,
                    "url": f"https://www.bilibili.com/video/{bvid}",
                    "duration": "",
                })

        # Try to find play counts and authors
        # Pattern: <span title="观看">1234</span>
        play_pattern = re.compile(r'<span[^>]*title="观看"[^>]*>([\d.万]+)</span>')
        author_pattern = re.compile(r'<a[^>]*href="//space\.bilibili\.com/\d+"[^>]*>([^<]+)</a>')

        plays = play_pattern.findall(html_text)
        authors = author_pattern.findall(html_text)

        for i, r in enumerate(results):
            if i < len(plays):
                r["plays"] = self._parse_play_count(plays[i])
            if i < len(authors):
                r["author"] = authors[i].strip()

        return results

    # ── Quality Filtering ─────────────────────────────────────────────────

    def score_quality(self, video: dict) -> dict:
        """Score video quality 0-100 based on title, description, tags."""
        text = (
            f"{video.get('title', '')} "
            f"{video.get('description', '')} "
            f"{video.get('tags', '')}"
        )
        score = 50
        reasons = []

        for kw in QUALITY_KEYWORDS:
            if kw in text:
                score += 5
                reasons.append(f"+{kw}")

        for kw in LOW_QUALITY_KEYWORDS:
            if kw in text:
                score -= 20
                reasons.append(f"-{kw}")

        plays = video.get("plays", 0)
        if isinstance(plays, str):
            plays = self._parse_play_count(plays)
        if plays > 100000:
            score += 10
        elif plays > 10000:
            score += 5

        author = video.get("author", "")
        if len(author) >= 3 and not any(c.isdigit() for c in author):
            score += 5

        return {"score": max(0, min(100, score)), "is_quality": score >= 55,
                "reasons": reasons[:3]}

    def filter_quality(self, videos: list[dict]) -> list[dict]:
        """Filter and sort videos by quality score."""
        return sorted(
            [v for v in videos if v.get("quality_score", 0) >= 55],
            key=lambda x: -x.get("quality_score", 0),
        )

    def extract_concepts(self, knowledge: list[dict]) -> list[str]:
        """Extract financial concepts from video metadata."""
        concepts = set()
        for video in knowledge:
            text = (
                f"{video.get('title', '')} "
                f"{video.get('description', '')} "
                f"{video.get('tags', '')}"
            )
            for kw in [
                "策略", "战法", "技巧", "指标", "形态", "信号",
                "买入", "卖出", "止损", "止盈", "MACD", "KDJ",
                "RSI", "均线", "成交量", "背离", "突破", "回踩",
                "仓位", "资金管理", "风险控制", "盘口", "分时",
                "龙头", "跟风", "补涨", "回调", "支撑", "压力",
            ]:
                if kw in text:
                    concepts.add(kw)
        return sorted(concepts)

    def get_knowledge_summary(self) -> str:
        """Generate a learning summary from cached knowledge."""
        cached = self._load_cache()
        if not cached:
            return "暂无Bilibili学习数据 (网络受限)"

        today_keys = [k for k in cached if str(date.today()) in k]
        if not today_keys:
            total = sum(len(v) for v in cached.values())
            return (
                f"Bilibili知识库: {total} 个视频, {len(cached)} 个话题 (离线缓存)\n"
                f"今日新内容需网络畅通时自动获取"
            )

        lines = ["## Bilibili 今日学习\n"]
        for key in today_keys[:5]:
            videos = cached[key]
            if videos:
                topic = key.rsplit("_", 1)[0]
                lines.append(f"### {topic}")
                for v in videos[:3]:
                    lines.append(
                        f"- [{v['title'][:60]}]({v.get('url','')}) "
                        f"— {v.get('author','?')} "
                        f"({v.get('plays','?')}播放)"
                    )
                lines.append("")
        return "\n".join(lines)

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _parse_play_count(val) -> int:
        """Parse play count like '1.2万' or 12345 to integer."""
        if isinstance(val, (int, float)):
            return int(val)
        if not isinstance(val, str):
            return 0
        val = val.strip()
        try:
            if "万" in val:
                return int(float(val.replace("万", "")) * 10000)
            return int(float(val))
        except (ValueError, TypeError):
            return 0

    @staticmethod
    def _clean_html(text: str) -> str:
        """Remove HTML tags and decode entities."""
        text = re.sub(r'<[^>]+>', '', text)
        text = html.unescape(text)
        return text.strip()

    def _rate_limit(self):
        """Ensure minimum 2.5s between requests."""
        now = time_module.time()
        elapsed = now - self._last_request_time
        if elapsed < 2.5:
            time_module.sleep(2.5 - elapsed)
        self._last_request_time = time_module.time()

    def _load_cache(self) -> dict:
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            if CACHE_FILE.exists():
                with open(CACHE_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    def _save_cache(self, data: dict):
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, default=str)
        except Exception:
            pass
