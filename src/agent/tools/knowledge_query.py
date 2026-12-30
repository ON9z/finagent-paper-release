"""Function-calling tool: 知识图谱结构化关系查询。

提供股票-行业关系查询, 补充向量检索(recall)漏掉的精确关联。
"""


def get_stock_industry(symbol: str) -> dict:
    """查询股票所属的申万一级行业。

    Args:
        symbol: 股票代码(如 "300750")。

    Returns:
        {"symbol": ..., "industry": ...} 或 {"symbol": ..., "industry": None}
    """
    from src.agent.knowledge_graph import KnowledgeGraph
    kg = KnowledgeGraph()
    return {
        "symbol": symbol,
        "industry": kg.get_industry_of_stock(symbol),
    }


def get_related_stocks(symbol: str, limit: int = 20) -> list[dict]:
    """查询某股票同行业的关联股票(结构化关联, 非语义相似)。

    Args:
        symbol: 股票代码(如 "300750")。
        limit: 返回数量。

    Returns:
        [{code, name, industry}, ...]
    """
    from src.agent.knowledge_graph import KnowledgeGraph
    kg = KnowledgeGraph()
    return kg.get_related_stocks(symbol, limit=limit)


def get_industry_stocks(industry: str, limit: int = 30) -> list[dict]:
    """查询某申万一级行业的所有股票。

    Args:
        industry: 申万一级行业名(如 "电力设备"、"银行")。
        limit: 返回数量。

    Returns:
        [{code, name, industry}, ...]
    """
    from src.agent.knowledge_graph import KnowledgeGraph
    kg = KnowledgeGraph()
    return kg.get_stocks_by_industry(industry, limit=limit)


def get_industry_distribution() -> list[dict]:
    """查询申万一级行业的股票数量分布(降序)。

    Returns:
        [{industry, count}, ...]
    """
    from src.agent.knowledge_graph import KnowledgeGraph
    kg = KnowledgeGraph()
    return kg.get_industry_distribution()
