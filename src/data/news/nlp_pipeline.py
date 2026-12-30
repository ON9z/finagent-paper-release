"""NLP pipeline for Chinese financial news: segmentation, keyword extraction, dedup."""

import re
from typing import Optional

import jieba
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# Financial domain terms to add to jieba
FINANCIAL_TERMS = [
    "北向资金", "南向资金", "融资融券", "龙虎榜", "涨停板", "跌停板",
    "换手率", "市盈率", "市净率", "ROE", "ROA", "EPS", "PE", "PB",
    "量化宽松", "降准", "降息", "加息", "逆回购", "MLF", "LPR",
    "IPO", "定增", "配股", "高送转", "分红", "回购", "减持", "增持",
    "上证综指", "沪深300", "中证500", "创业板", "科创板", "北交所",
    "赛道股", "白马股", "蓝筹股", "成长股", "价值股", "周期股",
    "数字经济", "碳中和", "新能源", "人工智能", "半导体", "医药",
    "消费升级", "国产替代", "专精特新", "新基建", "国企改革",
]

# Financial stopwords to filter
STOP_WORDS = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
    "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
    "没有", "看", "好", "自己", "这", "他", "她", "它", "们", "那", "些",
    "之", "及", "与", "等", "或", "但", "为", "而", "且", "以", "及",
    "从", "被", "把", "让", "对", "向", "于", "由", "将", "所", "其",
    "记者", "编辑", "来源", "报道", "新闻", "消息", "据悉", "据了解",
}

# HKEX 权益披露公告 boilerplate + generic market noise.
# These dominate the news corpus (增持/减持公告) and are never "hotspots".
DISCLOSURE_NOISE = {
    "获", "遭", "增持", "减持", "每股", "作价", "万股", "港元", "港币",
    "主席", "董事长", "董事", "总裁", "股份", "集团", "控股", "有限",
    "公司", "基金", "管理", "巨头", "三个", "一个", "不够", "附近",
    "否认", "集体", "收跌", "个月",
}
# 财报/披露 boilerplate——高频出现但绝不是"热点"。
# ⚠️ 不含 涨/跌/增长/下滑 等情绪词(它们在 sentiment.py 的 POSITIVE/NEGATIVE 词典里，剔除会破坏情绪分析)
FINANCIAL_NOISE = {
    "中期", "业绩", "净利润", "营收", "收入", "利润", "毛利率", "净利率",
    "同比", "同比增加", "同比减少", "环比", "发布", "公告", "披露", "拟",
    "表示", "宣布", "回应", "回应称", "股东", "董事会", "上半年", "前三季度",
    "去年同期", "今年", "报告期", "季度", "预计", "较", "分别", "实现", "完成",
    "亿元", "万元", "元", "今日", "昨日", "本周", "上周", "本月",
}
STOP_WORDS = STOP_WORDS | DISCLOSURE_NOISE | FINANCIAL_NOISE

# Initialize jieba with financial terms
for term in FINANCIAL_TERMS:
    jieba.add_word(term)

# Regex patterns for entity extraction
STOCK_CODE_PATTERN = re.compile(r'[\(（](\d{6})[\)）]')
PERCENTAGE_PATTERN = re.compile(r'([+-]?\d+\.?\d*)%')
MONEY_PATTERN = re.compile(r'(\d+\.?\d*)\s*(亿|万|千)?元?')


# 单字否定词: 情感分析的否定检测依赖它们(sentiment.NEGATIONS), 但分词后会被下方
# len>=2 过滤掉 → 否定失效("不看好" 被当成 "看好" 打正分)。keep_negations=True 时保留
# (仅情感分析用); 关键词提取仍按默认过滤(单字是噪音, 不该进 TF-IDF)。
NEGATION_CHARS = {"不", "无", "未", "没", "非", "否"}


def segment_text(text: str, keep_negations: bool = False) -> list[str]:
    """Segment Chinese text into words, filtering stopwords.

    Args:
        text: Raw Chinese text.
        keep_negations: True 时保留单字否定词(不/无/未/没/非/否), 供情感分析做否定
            翻转(见 sentiment.analyze_sentiment_rule)。默认 False(关键词提取视单字为噪音)。

    Returns:
        List of meaningful tokens.
    """
    if not text:
        return []
    words = jieba.cut(text.strip())
    out = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        is_negation = keep_negations and w in NEGATION_CHARS
        # 否定词即使命中 STOP_WORDS(如"不")也豁免保留; 其余停用词照常剔除。
        if w in STOP_WORDS and not is_negation:
            continue
        if len(w) >= 2 or is_negation:
            out.append(w)
    return out


def is_disclosure_filing(title: str) -> bool:
    """Detect HKEX shareholding-disclosure auto-filings (增持/减持公告).

    These are automated filings ("XX获YY增持/减持 N万股 每股作价 X港元"),
    not market news — exclude them from hotspot/keyword analysis.
    """
    t = title or ""
    return (("增持" in t) or ("减持" in t)) and (("万股" in t) or ("每股作价" in t))


def extract_keywords(text: str, top_k: int = 10) -> list[dict]:
    """Extract top keywords from text using TF-IDF style weighting.

    Args:
        text: Raw Chinese text.
        top_k: Number of top keywords to return.

    Returns:
        List of {word, weight, pos} dictionaries.
    """
    if not text:
        return []

    words = segment_text(text)
    # Drop pure-ASCII tokens (English company names, numbers) — never meaningful
    # Chinese market keywords (e.g. "Schroders", "eLong", "57", "159").
    words = [w for w in words if not w.isascii()]
    if not words:
        return []

    # Simple TF weighting
    word_freq: dict[str, int] = {}
    for w in words:
        word_freq[w] = word_freq.get(w, 0) + 1

    total = len(words)
    scored = sorted(
        [(w, f / total) for w, f in word_freq.items()],
        key=lambda x: x[1],
        reverse=True,
    )

    return [
        {"word": w, "weight": round(weight, 4), "pos": "nz"}
        for w, weight in scored[:top_k]
    ]


def extract_entities(text: str) -> list[dict]:
    """Extract financial named entities from text.

    Detects:
    - Stock codes: (000001) pattern
    - Percentages: +1.5%, -2.3%
    - Money amounts: 100亿, 5000万元,
    - Company names (simple: 2-4 char endings with 公司/集团/银行/科技/医药)

    Args:
        text: Raw Chinese text.

    Returns:
        List of {name, type, value} dictionaries.
    """
    if not text:
        return []

    entities = []

    # Extract stock codes
    for match in STOCK_CODE_PATTERN.finditer(text):
        entities.append({
            "name": match.group(1),
            "type": "stock_code",
            "value": match.group(1),
        })

    # Extract percentages
    for match in PERCENTAGE_PATTERN.finditer(text):
        entities.append({
            "name": match.group(0),
            "type": "percentage",
            "value": float(match.group(1)),
        })

    # Extract money amounts
    for match in MONEY_PATTERN.finditer(text):
        amount = float(match.group(1))
        unit = match.group(2) or ""
        multiplier = {"亿": 1e8, "万": 1e4, "千": 1e3}.get(unit, 1)
        entities.append({
            "name": match.group(0),
            "type": "money",
            "value": amount * multiplier,
        })

    # Extract government/department mentions
    dept_pattern = re.compile(
        r'(央行|证监会|银保监会|国务院|发改委|财政部|工信部|商务部|'
        r'外汇管理局|统计局|人民银行|沪深交易所|深交所|上交所|北交所)'
    )
    for match in dept_pattern.finditer(text):
        entities.append({
            "name": match.group(0),
            "type": "government",
            "value": match.group(0),
        })

    return entities


def deduplicate_articles(
    articles: list[dict], threshold: float = 0.8
) -> list[dict]:
    """Remove duplicate articles based on title similarity.

    Uses Jaccard similarity on word sets.

    Args:
        articles: List of article dicts with 'title' key.
        threshold: Similarity threshold for dedup (0-1).

    Returns:
        Deduplicated list of articles.
    """
    if len(articles) <= 1:
        return articles

    def jaccard(a: set, b: set) -> float:
        if not a or not b:
            return 0.0
        return len(a & b) / len(a | b)

    # Pre-compute word sets
    word_sets = [
        set(segment_text(a.get("title", "")))
        for a in articles
    ]

    keep = []
    for i, article in enumerate(articles):
        is_dup = False
        for j in keep:
            sim = jaccard(word_sets[i], word_sets[j])
            if sim > threshold:
                is_dup = True
                break
        if not is_dup:
            keep.append(i)

    return [articles[i] for i in keep]


def summarize_text(text: str, max_length: int = 200) -> str:
    """Extract a short summary from longer text.

    Uses lead-3 heuristic: first 3 sentences are usually the most informative
    for Chinese financial news.

    Args:
        text: Raw text to summarize.
        max_length: Maximum summary length in characters.

    Returns:
        Summary string.
    """
    if not text:
        return ""

    # Split by Chinese sentence delimiters
    sentences = re.split(r'[。！？；\n]', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]

    if not sentences:
        return text[:max_length]

    summary = ""
    for sent in sentences[:3]:
        if len(summary) + len(sent) + 1 <= max_length:
            summary += sent + "。"
        else:
            break

    return summary or text[:max_length]


def detect_category(text: str) -> str:
    """Classify financial news into categories.

    Categories: market, policy, company, industry, macro, international

    Args:
        text: News text (title + content).

    Returns:
        Category string.
    """
    if not text:
        return "market"

    text_lower = text.lower()

    # Policy keywords
    policy_kw = ["政策", "监管", "法规", "降准", "降息", "加息", "央行",
                 "证监会", "国务院", "财政部", "减税", "补贴", "改革"]
    if any(kw in text for kw in policy_kw):
        return "policy"

    # Company keywords
    company_kw = ["公司", "企业", "营收", "净利润", "年报", "季报",
                  "业绩", "公告", "减持", "增持", "重组", "并购", "IPO"]
    if any(kw in text for kw in company_kw):
        return "company"

    # Industry keywords
    industry_kw = ["行业", "板块", "赛道", "产业链", "产能", "景气"]
    if any(kw in text for kw in industry_kw):
        return "industry"

    # Macro keywords
    macro_kw = ["GDP", "CPI", "PMI", "经济", "宏观", "通胀", "就业",
                "GDP", "进出口", "贸易", "外汇", "汇率"]
    if any(kw in text for kw in macro_kw):
        return "macro"

    # International keywords
    intl_kw = ["美国", "欧洲", "日本", "港股", "美股", "美联储", "加息",
               "美元", "人民币汇率", "A50", "纳斯达克"]
    if any(kw in text for kw in intl_kw):
        return "international"

    return "market"
