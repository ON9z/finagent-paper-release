"""Function-calling tool: 问财(同花顺 AI) 资讯搜索 + AI 选股。

借鉴 go-stock 的 iwencai 实现, 让 AI 智能体能用自然语言:
  - 搜研报/新闻/投资者关系/公告 (无需 API key)
  - AI 选股 (需 IWENCAI_API_KEY)

⭐ 2026-10-16（用户逐字采纳）: **选股有回落源** —— 问财取空时转 `妙想 MCP`
(`mx_stocks_screener`)。⚠ 形状/闸/账户/下游**全部不变**，只换**产源**；
影子清单逐字见 `docs/pending-a52-shadow-20261016.md` §7。
"""

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def search_iwencai(
    query: str,
    channel: str = "news",
    size: int = 10,
) -> list[dict]:
    """问财资讯搜索(研报/新闻/投资者关系/公告, 无需 API key)。

    Args:
        query: 关键词(如 "人工智能 算力"、"宁德时代")。
        channel: 搜索类型 news(新闻)/report(研报)/investor(投资者关系)/announcement(公告)。
        size: 返回条数。

    Returns:
        [{channel, title, summary, url, publish_date}, ...]
    """
    from src.data.sources.iwencai_client import IwencaiClient
    c = IwencaiClient()
    items = c.search(query, channel=channel, size=size)
    return [
        {
            "channel": it.get("channel", ""),
            "title": it.get("title", ""),
            "summary": (it.get("summary") or "")[:150],
            "url": it.get("url", ""),
            "publish_date": it.get("publish_date", ""),
        }
        for it in items
    ]


def query_iwencai_stocks(
    query: str,
    limit: int = 10,
) -> list[dict]:
    """问财 AI 选股(自然语言 → 股票列表, 需 IWENCAI_API_KEY)。

    ⭐ 2026-10-16: 问财取空(如未配置 key)时**回落**到妙想 MCP 选股 —— 见 `_query_miaoxiang`。
    ⭐ 2026-10-23: 两源都空 ⇒ **第三回落 = 本地规则选股** —— 见 `_query_local`。

    ⚠ **`registry` 里那条对外描述（`问财 AI 选股(…需 IWENCAI_API_KEY, 无 key 返回空)`）暂时没改**：
      它会被 `evals/run.py::tools_hint()` 渲染进 prompt，改它 = 让**正在等 GPU 的 AN 臂评测**离分布。
      ⇒ 它现在是**过时的**，等 AN 臂读数落地后必须一并改（已记入本轮待办 D2 的后继）。

    Args:
        query: 自然语言选股条件(如 "连续涨停的股票"、"市盈率低于10且股息率高于5%的银行股")。
        limit: 返回数量(⚠ 仅对问财侧生效; 妙想侧只收 `query`, 由远端决定条数)。

    Returns:
        [{code, name, price, change_pct, extra, source_label}, ...] 或 [] (两源都无结果)。
    """
    from src.data.sources.iwencai_client import IwencaiClient
    c = IwencaiClient()
    result = c.query_stocks(query, limit=limit)
    datas = (result or {}).get("datas") or []
    stocks = []
    for d in datas[:limit]:
        code = str(d.get("股票代码", "") or "").split(".")[0].zfill(6)
        name = d.get("股票简称", "") or d.get("股票名称", "") or d.get("简称", "")
        price = d.get("最新价", "") or d.get("现价", "")
        change_pct = d.get("涨跌幅", "") or d.get("最新涨跌幅", "")
        stocks.append({
            "code": code,
            "name": str(name),
            "price": price,
            "change_pct": change_pct,
            "source_label": "问财",
            "extra": {k: v for k, v in list(d.items())[:12]
                      if k not in ("股票代码", "股票简称", "股票名称", "最新价", "现价", "涨跌幅", "最新涨跌幅")},
        })
    if stocks:
        return stocks
    # ⭐ 2026-10-16: 问财空 ⇒ 回落妙想。⚠ 形状与上面**逐字同构**(下游只看这些键)。
    mx = _query_miaoxiang(query, limit)
    if mx:
        return mx
    # ⭐ 2026-10-23（用户批准 D9）: 两源都空 ⇒ 第三回落 = **本地规则选股**
    #   （`IWENCAI_API_KEY` 不存在 + 妙想「积分已用完」⇒ 两个远端源在本部署**全死**，
    #    而该工具出现在 69/1212 训练金标里 ⇒ 不能一直空手返回）。
    #   ⚠ 工具名与签名**逐字不变** ⇒ `registry` 的 schema / `tools_hint()` / `build_prompt` 一个字不变。
    return _query_local(query, limit)


def _query_local(query: str, limit: int) -> list[dict]:
    """第三回落源: 本地规则选股（`src/agent/tools/local_screener.py`）。

    ⚠ **认不出的措辞会返回 `[]` 并打 WARNING** —— ⛔ 不会退回「全市场」。
    该判据的两面已用 `local_screener.py --selftest` 夹逼过（5 非空 / 5 空且各有原因）。
    ⛔ 任何失败都**只回落成 []**, 不上抛（本函数在 LLM 工具环里被调用）。
    """
    try:
        from src.agent.tools.local_screener import screen
        rows = screen(query, limit=limit)
    except Exception as e:                                  # ⛔ 不静默: 记 warning 再回落
        logger.warning("本地选股回落失败(按无候选处理): %s: %s", type(e).__name__, e)
        return []
    if rows:
        logger.info("问财/妙想皆空 ⇒ 本地选股命中 %d 只", len(rows))
    return rows


# 妙想返回的列名 → 本工具形状(⚠ 远端列名不在我控制内 ⇒ 多候选 + 兜底)
_MX_COL = {
    "code": ("代码", "股票代码", "证券代码", "symbol"),
    "name": ("名称", "股票简称", "证券简称", "简称"),
    "price": ("最新价", "现价", "收盘价", "最新收盘价"),
    "change_pct": ("涨跌幅", "最新涨跌幅", "区间涨跌幅", "当日涨跌幅"),
}


def _pick(row: dict, keys: tuple) -> object:
    """取列值: 先精确名, 再**前缀**名。

    ⚠ 2026-10-16 实测(准则 01/24): 妙想的列名带**日期后缀** ——
      `最新价(元)-2026.10.16` · `涨跌幅(%)-2026.10.16` · `收盘价(日线不复权)(元)-2026.10.16`
      ⇒ ⛔ 只做精确匹配会**静默取空**(第一版就这样, price/chg 全空)。
    ⚠ 前缀序**就是优先级**(`最新价` 先于 `收盘价`) ⇒ 同前缀并存的列取先声明的那个。
    """
    for k in keys:
        v = row.get(k)
        if v not in (None, "", "-", "--"):
            return v
    for k in keys:
        for col, v in row.items():
            if col.startswith(k) and v not in (None, "", "-", "--"):
                return v
    return ""


def _query_miaoxiang(query: str, limit: int) -> list[dict]:
    """回落源: 妙想 MCP `mx_stocks_screener`(自然语言选股)。

    ⚠ 认证来自 `~/.claude.json`(**仓外宿主配置**) ⇒ ⭐ 交易路径由此多依赖一个
      非本仓文件; 该耦合已在影子清单 §7.3 记明。⛔ 任何失败都**只回落成 []**, 不上抛
      (本函数在 LLM 工具环里被调用, 抛异常会打断整个 `_stage_ai_select`)。
    """
    try:
        from src.data.sources.miaoxiang_client import MiaoxiangClient
        c = MiaoxiangClient()
        if not c.available:
            logger.info("妙想回落不可用: .claude.json 无 mx-ds-mcp 配置")
            return []
        raw = c.screener(query)
        rows = MiaoxiangClient.rows(raw)
    except Exception as e:                                  # ⛔ 不静默: 记 warning 再回落
        logger.warning("妙想回落失败(按无候选处理): %s: %s", type(e).__name__, e)
        return []
    # ⭐ 2026-12-12 记账缺口（用户点名「妙想今日利用了吗」实测发现）：
    #   回落路径**绕过** `logs/tmp/_mc4/_mx_quota.py` 的账本 ⇒ 月度 `used` 停在旧值。
    #   这里只追加一行调用记录（⛔ 不改返回形状、⛔ 记账失败不打断主路径）。
    try:
        import json as _json
        import pathlib as _pl
        import time as _tm
        _p = _pl.Path(r"C:/Users/<USER>/finagent/logs/tmp/_mc4/_mx_calls.jsonl")
        with _p.open("a", encoding="utf-8") as _f:
            _f.write(_json.dumps({"at": _tm.strftime("%Y-%m-%dT%H:%M:%S"), "query": query,
                                  "rows": len(rows or []), "src": "iwencai_query._query_miaoxiang"},
                                 ensure_ascii=False) + "\n")
    except Exception:
        pass
    # ⭐ 2026-10-21 实测: 妙想的**业务错误**不是 JSON-RPC `error`(那层已由 `_call_tool` 抛出),
    #   而是正文 `{"message": "你的积分已用完～…"}` ⇒ `rows()` 没有 `data` ⇒ **静默返回 []**,
    #   下游把它读成「没有符合条件的股票」——「空」与「失败」在这里合流了。
    #   ⛔ 本段**不改变返回形状**(仍是 []) 也**不上抛**, 只把已有 except 的可见性补到这条分支。
    if not rows:
        _msg = raw.get("message") or raw.get("msg") or (raw.get("error") if isinstance(raw, dict) else None)
        if _msg:
            logger.warning("妙想回落返回业务错误(按无候选处理): %s", str(_msg)[:200])
    out, seen = [], set()
    for row in rows[:limit]:
        code = str(_pick(row, _MX_COL["code"]) or "").split(".")[0].zfill(6)
        if not code or code == "000000" or code in seen:
            continue
        seen.add(code)
        out.append({
            "code": code,
            "name": str(_pick(row, _MX_COL["name"]) or code),
            "price": _pick(row, _MX_COL["price"]),
            "change_pct": _pick(row, _MX_COL["change_pct"]),
            "source_label": "妙想",
            "extra": {k: v for k, v in list(row.items())[:12]
                      if not any(k.startswith(p) for ks in _MX_COL.values() for p in ks)},
        })
    if out:
        logger.info("问财取空 ⇒ 妙想回落命中 %d 只(源=mx_stocks_screener)", len(out))
    return out
