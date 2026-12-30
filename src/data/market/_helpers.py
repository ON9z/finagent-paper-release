"""Shared helpers for market data modules — avoid duplication across 6 files.

Functions originally duplicated in: stocks, indices, funds, northbound, margin, dragon_tiger.
"""

import logging
import math
import time
from datetime import date, datetime

logger = logging.getLogger(__name__)


def determine_market(code: str) -> str:
    """Determine exchange market from stock code prefix.

    Rules (China A-share):
        - 6xxxxx      -> SH  (Shanghai main / STAR)
        - 5xxxxx      -> SH  (Shanghai ETFs)
        - 0xxxxx/3xxxx -> SZ  (Shenzhen main / ChiNext)
        - 1xxxxx/2xxxx -> SZ  (Shenzhen ETFs/LOFs)
        - 8xxxxx/4xxxx/9xxxx -> BJ  (Beijing / NEEQ)
    """
    code = str(code).strip()
    if not code:
        return ""
    first = code[0]
    if first in ("5", "6"):
        return "SH"
    if first in ("0", "1", "2", "3"):
        return "SZ"
    if first in ("4", "8", "9"):
        return "BJ"
    return ""


def parse_date(raw) -> date:
    """Convert a raw value (YYYYMMDD str, date, or datetime) to a ``date``."""
    if isinstance(raw, date):
        return raw
    if isinstance(raw, datetime):
        return raw.date()
    if raw is None:
        return None
    s = str(raw).strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y/%m/%d", "%Y%m%d%H%M%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def safe_float(value, default=None) -> float | None:
    """Convert a value to float, returning *default* on failure."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        if math.isnan(float(value)) or math.isinf(float(value)):
            return default
        return float(value)
    try:
        s = str(value).replace(",", "").replace(" ", "").strip()
        if s == "" or s == "--" or s == "-":
            return default
        return float(s)
    except (ValueError, TypeError):
        return default


def safe_int(value, default=None) -> int | None:
    """Convert a value to int, returning *default* on failure."""
    if value is None:
        return default
    if isinstance(value, int):
        return value
    try:
        f = safe_float(value, default=None)
        if f is None:
            return default
        return int(f)
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# 东财 datacenter 通用翻页拉取
# ---------------------------------------------------------------------------

def _is_ban_signal(exc: Exception) -> bool:
    """判断是否东财封禁信号（服务器主动断连）。

    住宅 IP 对 push2/push2his 有连接级风控，datacenter 封禁时也会抛
    RemoteDisconnected / "Remote end closed"。检测到后必须立即停止翻页并返回
    已取数据，不得重试轰炸加深封禁（参照 money_flow.get_flow_history_batch）。
    """
    msg = str(exc)
    return "Remote end closed" in msg or "RemoteDisconnected" in msg


def fetch_datacenter_paged(get_page, max_pages=20, page_size=500,
                           sleep_sec=0.35, label="datacenter"):
    """通用东财 datacenter 报表翻页拉取，把多页 result.data 拼接成一份列表。

    为什么加翻页（防御性修复）: 早期代码把 pageSize=500&pageNumber=1 写死，
    全文无翻页循环——一旦单日数据超过 500 条就会被静默硬截断。当前 block_trades
    单日最多约 188 条、dragon_tiger 约 152 条，远未触及 500 上限，所以这是
    「潜伏缺陷」而非「已发生的数据丢失」；加翻页是为了防止未来行情放大时静默丢数据。

    Args:
        get_page: callable(page_number) -> dict，返回该页完整 JSON（含
            result.data / result.count / result.pages）。网络错误时抛异常。
        max_pages: 最大页数上限，防止接口异常（永远返回满页）时无限循环。
        page_size: 每页条数，必须与 get_page 内 URL 的 pageSize 一致。
        sleep_sec: 页间节流秒数。东财反爬红线 >5 req/s，0.35s/页 ≈ <3 req/s
            （11 页约 4s），参照 money_flow.get_flow_snapshot_batch 的 0.35。
        label: 日志前缀（如「大宗交易」「龙虎榜」）。

    Returns:
        list[dict]: 所有页 result.data 行的拼接。被封/出错时返回已取到的部分。
    """
    all_rows = []
    page = 1
    collected = 0
    while page <= max_pages:
        try:
            data = get_page(page)
        except Exception as exc:
            if _is_ban_signal(exc):
                # 封禁信号: 立即停止翻页并返回已取数据，不重试（防空转加深封禁）
                logger.warning(
                    "%s 被封(RemoteDisconnected)，停止翻页，已返回 %d 条",
                    label, len(all_rows),
                )
            else:
                logger.error("%s 第 %d 页抓取失败: %s", label, page, exc)
            break

        result = data.get("result") or {}
        rows = result.get("data") or []
        if not rows:
            break
        all_rows.extend(rows)
        collected += len(rows)

        # 终止判断（照抄 dragon_tiger.fetch_dragon_tiger_seats 的既有模式）:
        # 1) result.count 累计达标; 2) 末页不足 page_size; 3) result.pages 兜底
        total = result.get("count") or 0
        if total and collected >= total:
            break
        if len(rows) < page_size:
            break
        total_pages = result.get("pages") or 0
        if total_pages and page >= total_pages:
            break

        page += 1
        time.sleep(sleep_sec)  # 反封禁节流: 只在确有下一页时才睡

    if page > max_pages:
        logger.warning(
            "%s 翻页达到上限 %d 页仍未取完（疑似接口异常或数据量异常），已返回 %d 条",
            label, max_pages, len(all_rows),
        )
    return all_rows
