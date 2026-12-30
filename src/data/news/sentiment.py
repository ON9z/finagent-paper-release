"""Sentiment analysis for Chinese financial news.

Two-tier approach:
1. Fast: Rule-based keyword scoring (always available, free)
2. Precise: LLM-based sentiment for high-impact articles (optional, needs API)
"""

from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# --- Sentiment Lexicon ---
# Positive financial terms (weight: 0.0 to 1.0)
POSITIVE_TERMS = {
    "涨停": 0.9, "大涨": 0.8, "利好": 0.8, "飙升": 0.85,
    "突破": 0.7, "创新高": 0.9, "增长": 0.6, "盈利": 0.6,
    "超预期": 0.8, "井喷": 0.85, "翻倍": 0.8, "强势": 0.7,
    "反弹": 0.6, "回暖": 0.5, "复苏": 0.6, "扩张": 0.5,
    "净流入": 0.7, "看好": 0.6, "增持": 0.7, "买入": 0.6,
    "分红": 0.5, "回购": 0.6, "业绩预增": 0.7, "扭亏": 0.6,
    "高增长": 0.7, "龙头": 0.5, "优质": 0.5, "降准": 0.7,
    "降息": 0.7, "减税": 0.6, "补贴": 0.5, "扶持": 0.5,
    "政策利好": 0.8, "市场底": 0.7, "估值洼地": 0.6,
    # 事件催化剂(2026-08-20 补): 此前"上市/成功"缺位, 导致宇树科技上市、
    # 朱雀二号"成功"这类正向事件被漏(只剩"暴跌"被捕捉)。
    "上市": 0.5, "成功": 0.5, "获批": 0.5, "中标": 0.5,
    "突破历史": 0.7, "放量": 0.4, "异动": 0.4,
}

# Negative financial terms
NEGATIVE_TERMS = {
    "跌停": -0.9, "大跌": -0.8, "利空": -0.8, "暴跌": -0.85,
    "崩盘": -0.95, "危机": -0.8, "亏损": -0.7, "下滑": -0.6,
    "不及预期": -0.8, "踩踏": -0.8, "腰斩": -0.85, "萎靡": -0.7,
    "衰退": -0.7, "下行": -0.6, "收紧": -0.6, "监管": -0.3,
    "净流出": -0.7, "减持": -0.7, "卖出": -0.6, "清仓": -0.8,
    "预警": -0.5, "退市": -0.9, "ST": -0.7, "业绩预亏": -0.7,
    "暴雷": -0.9, "债务违约": -0.9, "被调查": -0.8, "罚款": -0.6,
    "贸易摩擦": -0.7, "加税": -0.6, "制裁": -0.7, "地缘风险": -0.7,
}

# Amplifiers (multiply adjacent term weight)
AMPLIFIERS = {
    "大幅": 1.5, "持续": 1.3, "显著": 1.3, "严重": 1.5,
    "超出": 1.4, "远超": 1.5, "略": 0.5, "小幅": 0.5,
    "略微": 0.4, "轻微": 0.4, "极度": 1.8, "罕见": 1.6,
}

# Negation words (flip adjacent term sentiment)
NEGATIONS = {"不", "无", "未", "没", "非", "否", "难以", "无法"}


def analyze_sentiment_rule(text: str) -> dict:
    """Rule-based sentiment analysis using financial lexicon.

    Algorithm:
    1. Segment text
    2. Score each sentence by matching keywords
    3. Apply amplifiers and negations
    4. Aggregate to document-level score

    Args:
        text: Chinese financial news text.

    Returns:
        {
            "score": float,        # -1.0 (very negative) to 1.0 (very positive)
            "label": str,          # "positive", "neutral", "negative"
            "confidence": float,   # 0-1 confidence in the score
            "positive_hits": int,
            "negative_hits": int,
            "method": "rule",
        }
    """
    import re
    from src.data.news.nlp_pipeline import segment_text

    if not text:
        return {
            "score": 0.0, "label": "neutral", "confidence": 0.0,
            "positive_hits": 0, "negative_hits": 0, "method": "rule",
        }

    # Split into sentences
    sentences = re.split(r'[。！？；\n]', text)

    total_score = 0.0
    pos_hits = 0
    neg_hits = 0
    scored_sentences = 0

    for sentence in sentences:
        # keep_negations=True: 保留单字否定词(不/无/未/没/非/否), 使下方 words[i-1] in
        # NEGATIONS 的否定翻转生效。此前 segment_text 的 len>=2 过滤把单字否定词全删了,
        # "不看好" 被当成 "看好" 打正分(否定检测形同虚设)。
        words = segment_text(sentence, keep_negations=True)
        if not words:
            continue

        sent_score = 0.0
        sent_pos = 0
        sent_neg = 0

        for i, word in enumerate(words):
            # Check for negation in previous word
            negate = (
                i > 0 and words[i - 1] in NEGATIONS
            )

            if word in POSITIVE_TERMS:
                weight = POSITIVE_TERMS[word]
                # Check amplifier
                if i > 0 and words[i - 1] in AMPLIFIERS:
                    weight *= AMPLIFIERS[words[i - 1]]
                if negate:
                    weight = -weight
                sent_score += weight
                sent_pos += 1

            elif word in NEGATIVE_TERMS:
                weight = NEGATIVE_TERMS[word]
                if i > 0 and words[i - 1] in AMPLIFIERS:
                    weight *= AMPLIFIERS[words[i - 1]]
                if negate:
                    weight = -weight
                sent_score += weight
                sent_neg += 1

        if sent_pos > 0 or sent_neg > 0:
            # Normalize by sentence length
            total_score += sent_score / max(len(words), 1)
            pos_hits += sent_pos
            neg_hits += sent_neg
            scored_sentences += 1

    # Aggregate
    if scored_sentences == 0:
        return {
            "score": 0.0, "label": "neutral", "confidence": 0.0,
            "positive_hits": 0, "negative_hits": 0, "method": "rule",
        }

    # Average over sentences, then clamp to [-1, 1]
    avg_score = max(-1.0, min(1.0, total_score / scored_sentences * 2))

    # Confidence based on hit density
    total_hits = pos_hits + neg_hits
    confidence = min(0.95, total_hits / max(len(sentences), 1))

    # Label
    if avg_score > 0.15:
        label = "positive"
    elif avg_score < -0.15:
        label = "negative"
    else:
        label = "neutral"

    return {
        "score": round(avg_score, 4),
        "label": label,
        "confidence": round(confidence, 3),
        "positive_hits": pos_hits,
        "negative_hits": neg_hits,
        "method": "rule",
    }


def analyze_sentiment_llm(
    text: str,
    llm_client=None  # Optional LLM client for precise analysis
) -> dict:
    """LLM-based sentiment analysis for high-impact articles.

    Args:
        text: Financial news text.
        llm_client: LLM client instance (src.agent.llm_client.LLMClient).

    Returns:
        Same format as analyze_sentiment_rule, with method="llm".
    """
    if llm_client is None:
        return analyze_sentiment_rule(text)

    prompt = f"""Analyze the sentiment of this Chinese financial news.
Output a JSON with:
- score: float -1 to 1 (negative to positive market impact)
- label: "positive", "neutral", or "negative"
- confidence: 0-1
- rationale: one sentence explaining the score

News text:
{text[:2000]}

JSON:"""

    try:
        # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
        result = llm_client.chat(prompt, temperature=0.1, max_tokens=200,
                                 task="news_sentiment")
        import json
        # Try to extract JSON from response
        start = result.find("{")
        end = result.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(result[start:end])
            data["method"] = "llm"
            return data
    except Exception as e:
        logger.warning("LLM sentiment failed, falling back to rule", error=str(e))

    return analyze_sentiment_rule(text)


def estimate_market_impact(
    sentiment_score: float,
    confidence: float,
    article_category: str = "market",
) -> float:
    """Estimate the market impact of an article on a 0-1 scale.

    Args:
        sentiment_score: Sentiment score (-1 to 1).
        confidence: Confidence in sentiment.
        article_category: Category of the article.

    Returns:
        Impact estimate (0-1).
    """
    # Base impact from sentiment magnitude
    base_impact = abs(sentiment_score)

    # Category weight
    category_weight = {
        "policy": 1.0,
        "macro": 0.9,
        "market": 0.7,
        "industry": 0.5,
        "company": 0.3,
        "international": 0.4,
    }.get(article_category, 0.5)

    # Impact = magnitude * category_weight * confidence
    impact = base_impact * category_weight * confidence

    return round(min(1.0, impact), 3)
