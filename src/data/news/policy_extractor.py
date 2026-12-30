"""Policy event detection and classification for Chinese financial markets.

Detects policy events from news articles using keyword and pattern matching.
Classifies by issuing department, policy type, and affected sectors.
"""

from datetime import date, datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# --- Policy Keywords by Department ---
DEPARTMENT_KEYWORDS = {
    "央行": ["央行", "中国人民银行", "公开市场", "逆回购", "MLF", "LPR",
            "中期借贷便利", "常备借贷便利", "存款准备金", "基准利率",
            "货币政策", "流动性", "降准", "降息"],
    "证监会": ["证监会", "沪深交易所", "IPO", "注册制", "退市", "信息披露",
              "上市公司", "并购重组", "再融资", "配股", "定增"],
    "国务院": ["国务院", "国常会", "国务院常务会议", "中央经济工作会议",
              "政府工作报告", "国办", "国发"],
    "发改委": ["发改委", "价格司", "产业政策", "项目审批", "基建投资",
              "新基建", "专项债"],
    "财政部": ["财政部", "印花税", "减税降费", "财政政策", "赤字率",
              "转移支付", "地方政府债券", "国债"],
    "银保监会": ["银保监会", "银行", "保险", "信贷", "房地产贷款",
                "不良贷款", "资本充足率", "偿付能力"],
    "工信部": ["工信部", "制造强国", "专精特新", "产业链", "数字化转型",
              "新能源汽车", "光伏", "集成电路"],
    "商务部": ["商务部", "贸易", "外资", "自贸区", "RCEP", "跨境电商",
              "消费促进"],
}

# --- Policy Category Patterns ---
POLICY_PATTERNS = {
    "monetary": {
        "keywords": ["利率", "降准", "降息", "加息", "存款准备金", "逆回购",
                     "MLF", "LPR", "公开市场", "基础货币", "流动性"],
        "weight": 1.0,
    },
    "fiscal": {
        "keywords": ["财政", "赤字", "国债", "地方政府债", "减税", "降费",
                     "补贴", "专项债", "转移支付", "税收"],
        "weight": 1.0,
    },
    "regulatory": {
        "keywords": ["监管", "合规", "处罚", "审查", "整改", "通报",
                     "信息披露", "退市", "警示函", "问询函", "立案"],
        "weight": 1.0,
    },
    "industrial": {
        "keywords": ["产业政策", "发展规划", "战略性", "先进制造",
                     "新能源", "半导体", "人工智能", "生物医药",
                     "节能环保", "数字经济", "量子", "6G"],
        "weight": 1.0,
    },
    "tax": {
        "keywords": ["税", "税率", "印花税", "增值税", "企业所得税",
                     "个人所得税", "关税", "减免"],
        "weight": 1.0,
    },
    "trade": {
        "keywords": ["贸易", "关税", "出口", "进口", "制裁", "WTO",
                     "RCEP", "一带一路", "跨境电商", "自贸区"],
        "weight": 1.0,
    },
}

# --- Sector Keywords (affected sectors) ---
SECTOR_KEYWORDS = {
    "银行": ["银行", "信贷", "LPR", "息差", "降准", "降息", "利率", "流动性"],
    "房地产": ["房地产", "楼市", "房价", "房贷", "开发商", "去库存"],
    "新能源": ["新能源", "光伏", "风电", "储能", "锂电池", "固态电池", "充电桩"],
    "半导体": ["芯片", "半导体", "集成电路", "光刻", "晶圆"],
    "医药": ["医药", "生物", "疫苗", "创新药", "医疗器械"],
    "消费": ["消费", "零售", "白酒", "家电", "汽车", "免税"],
    "科技": ["AI", "人工智能", "大模型", "ChatGPT", "算力", "数据要素"],
    "基建": ["基建", "铁路", "公路", "水利", "5G基站", "数据中心"],
    "证券": ["券商", "证券", "基金", "ETF", "量化", "降准", "降息"],
    "保险": ["保险", "保费", "理赔", "险资"],
    # 概念扩充(2026-08-20): 覆盖商业航天/机器人等新热点, 之前"朱雀二号发射成功"、
    # "宇树科技(人形机器人)上市"这类事件因缺概念词而无法映射到板块。
    "军工": ["军工", "国防", "导弹", "战机", "航母", "军贸",
             "商业航天", "火箭", "卫星", "航天", "北斗"],
    "机器人": ["机器人", "人形机器人", "减速器", "伺服", "灵巧手", "机器狗"],
    "有色": ["有色", "铜", "铝", "锂", "稀土", "黄金", "钴", "镍"],
    "汽车": ["汽车", "新能源汽车", "整车", "零部件", "智能驾驶", "自动驾驶", "比亚迪"],
    "钢铁": ["钢铁", "螺纹钢", "板材"],
    "煤炭": ["煤炭", "焦煤", "动力煤"],
    "农业": ["农业", "种业", "粮食", "生猪", "养殖"],
    "化工": ["化工", "石化", "化肥", "农药"],
}

# 概念名 → 申万一级行业(用于把事件命中的概念映射到 stocks.industry_sw_l1 检索股票)。
# 与 SECTOR_KEYWORDS 的 key 一一对应; 概念可能跨多个申万行业(如新能源→电力设备+化工+有色)。
CONCEPT_TO_SW_INDUSTRY = {
    "银行": ["银行"],
    "房地产": ["房地产"],
    "新能源": ["电力设备", "基础化工", "有色金属"],
    "半导体": ["电子"],
    "医药": ["医药生物"],
    "消费": ["食品饮料", "家用电器", "商贸零售"],
    "科技": ["计算机", "通信", "传媒"],
    "基建": ["建筑装饰", "建筑材料", "公用事业"],
    "证券": ["非银金融"],
    "保险": ["非银金融"],
    "军工": ["国防军工"],
    "机器人": ["机械设备", "国防军工"],
    "有色": ["有色金属"],
    "汽车": ["汽车"],
    "钢铁": ["钢铁"],
    "煤炭": ["煤炭"],
    "农业": ["农林牧渔"],
    "化工": ["基础化工", "石油石化"],
}


def extract_policy_event(
    title: str,
    content: Optional[str],
    source: Optional[str] = None,
    publish_date: Optional[date] = None,
) -> Optional[dict]:
    """Extract policy event from a news article.

    Args:
        title: Article title.
        content: Article content (optional).
        source: News source.
        publish_date: Publication date.

    Returns:
        Policy event dict or None if not policy-related.
    """
    text = title
    if content:
        text = title + " " + (content[:2000] if len(content) > 2000 else content)

    # 1. Detect if this is a policy article
    department = _detect_department(text)
    if not department:
        return None

    # 2. Classify policy category
    category = _classify_policy(text)

    # 3. Identify affected sectors
    sectors = _detect_sectors(text)

    # 4. Impact score estimation
    impact_score = _estimate_impact(text, department, category)

    # 5. Extract affected stock codes
    stocks = _extract_stock_codes(text)

    return {
        "title": title,
        "source": source or "unknown",
        "department": department,
        "publish_date": publish_date or date.today(),
        "category": category,
        "summary": _generate_summary(title, text[:500]),
        "impact_score": impact_score,
        "affected_sectors": sectors,
        "affected_stocks": stocks,
        "is_policy": True,
    }


def extract_market_event(
    title: str,
    content: Optional[str] = None,
    source: Optional[str] = None,
    publish_time: Optional[datetime] = None,
) -> Optional[dict]:
    """通用市场事件提取(不要求政府部门) — 政策/IPO/发射/板块热点等。

    与 extract_policy_event 的区别: 不依赖 _detect_department, 适用于
    "宇树科技上市"、"朱雀二号发射成功" 这类无部门但可映射板块的事件。

    方向判定用情感词典(免费、无 LLM 延迟), 影响分 = 置信度 × |情感分|。

    Returns:
        {"title", "source", "publish_time", "sectors":[概念], "direction":+1/-1/0,
         "impact":0-1, "is_event":True}, 无板块或方向中性时返回 None。
    """
    text = title
    if content:
        text = title + " " + (content[:2000] if len(content) > 2000 else content)

    sectors = _detect_sectors(text)
    if not sectors:
        return None

    from src.data.news.sentiment import analyze_sentiment_rule
    senti = analyze_sentiment_rule(text)
    score = senti.get("score", 0.0)
    if score > 0.15:
        direction = 1
    elif score < -0.15:
        direction = -1
    else:
        direction = 0  # 中性事件, 无方向, 不触发定向交易

    impact = senti.get("confidence", 0.0) * abs(score)
    return {
        "title": title,
        "source": source or "unknown",
        "publish_time": publish_time or datetime.now(),
        "sectors": sectors,
        "direction": direction,
        "impact": round(min(1.0, impact), 3),
        "is_event": True,
    }


def is_policy_article(title: str, content: Optional[str] = None) -> bool:
    """Quick check if an article is policy-related."""
    text = title
    if content:
        text = title + " " + content[:500]

    # Check for department mentions
    for dept, keywords in DEPARTMENT_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                return True

    # Check for policy keywords
    policy_markers = ["政策", "法规", "监管", "改革", "降准", "降息", "加息",
                      "条例", "通知", "意见", "方案", "规划"]
    for marker in policy_markers:
        if marker in text:
            return True

    return False


def _detect_department(text: str) -> Optional[str]:
    """Detect which government department is the source."""
    scores = {}
    for dept, keywords in DEPARTMENT_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[dept] = score

    if not scores:
        return None

    # Return department with most keyword matches
    return max(scores, key=scores.get)


def _classify_policy(text: str) -> str:
    """Classify policy into category."""
    scores = {}
    for category, config in POLICY_PATTERNS.items():
        score = sum(1 for kw in config["keywords"] if kw in text)
        if score > 0:
            scores[category] = score * config["weight"]

    if not scores:
        return "regulatory"  # Default

    return max(scores, key=scores.get)


def _detect_sectors(text: str) -> list[str]:
    """Detect which industry sectors are affected."""
    sectors = []
    for sector, keywords in SECTOR_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                sectors.append(sector)
                break
    return sectors[:5]  # Top 5


def _estimate_impact(
    text: str,
    department: str,
    category: str,
) -> float:
    """Estimate policy impact on a -5 to +5 scale.

    Scale: dept authority (1-3) + category importance (1-3) gives base 2-6,
    then scaled by direction keyword intensity into [-5, +5] range."""
    score = 0.0

    # Department authority weight (1-3 scale)
    dept_weight = {
        "央行": 3.0, "国务院": 3.0, "证监会": 2.5,
        "发改委": 2.0, "财政部": 2.0, "银保监会": 1.8, "工信部": 1.5, "商务部": 1.2,
    }
    score += dept_weight.get(department, 1.0)

    # Category importance weight (1-3 scale)
    cat_weight = {
        "monetary": 3.0, "fiscal": 2.5, "regulatory": 2.0,
        "industrial": 1.5, "tax": 1.5, "trade": 1.2,
    }
    score += cat_weight.get(category, 1.0)

    # Direction (positive/negative)
    pos_words = ["利好", "支持", "鼓励", "促进", "放宽", "降低", "减免",
                 "加大", "加强", "推进", "推动", "扶持", "降准", "降息"]
    neg_words = ["收紧", "限制", "打击", "处罚", "监管", "整顿", "清理",
                 "遏制", "抑制", "上调", "加息", "从紧"]

    pos_count = sum(1 for w in pos_words if w in text)
    neg_count = sum(1 for w in neg_words if w in text)

    # 无方向词 → 中性 0, 不是 +5。修复: 此前 pos==neg==0 时 score 保持 dept_weight+cat_weight
    # 的正值(如央行+货币=3+3=6, clamp 成 +5.0), 把中性政策(如"央行发布货币政策执行报告")
    # 误标成最大利好, 经 policy_position 乘数放大仓位。中性就该是 0。
    if pos_count == 0 and neg_count == 0:
        return 0.0

    # Keyword intensity: 0 to 1.5x multiplier based on count of directional words
    total_hits = pos_count + neg_count
    intensity = min(1.5, 0.8 + total_hits * 0.1)

    if pos_count > neg_count:
        score *= intensity  # Positive direction
    elif neg_count > pos_count:
        score *= -intensity  # Negative direction

    # Clamp to [-5, 5]
    return round(max(-5.0, min(5.0, score)), 1)


def _extract_stock_codes(text: str) -> list[str]:
    """Extract mentioned stock codes."""
    import re
    pattern = re.compile(r'[\(（](\d{6})[\)）]')
    codes = []
    for match in pattern.finditer(text):
        code = match.group(1)
        if code not in codes:
            codes.append(code)
    return codes[:10]


def _generate_summary(title: str, text: str) -> str:
    """Generate a short summary of the policy."""
    if len(text) <= 150:
        return text
    return text[:150] + "..."

# Removed duplicate function definition that was causing issues
