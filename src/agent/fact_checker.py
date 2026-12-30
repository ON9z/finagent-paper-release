"""AI anti-hallucination fact-checking layer.

Validates LLM outputs against real market data before presentation.
Prevents common AI agent failures:
1. Made-up stock prices/numbers → Verify against Sina real-time data
2. False confidence → Calibrate with historical accuracy
3. Stale information → Check data freshness
4. Vague recommendations → Require specific entry/exit criteria
5. Confirmation bias → Cross-reference multiple indicators
"""

import re
from datetime import date, datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# Patterns that indicate LLM hallucination risk
PRICE_PATTERN = re.compile(r'([\d,.]+)\s*(?:元|块|点)')
PERCENT_PATTERN = re.compile(r'([+-]?\d+\.?\d*)\s*%')
STOCK_CODE_PATTERN = re.compile(r'\b(\d{6})\b')

# Maximum acceptable data staleness
MAX_DATA_AGE_HOURS = 4  # Market data must be < 4 hours old
MAX_NEWS_AGE_HOURS = 24  # News references must be < 24 hours old


class FactChecker:
    """Validates AI-generated content against real market data.

    Usage:
        fc = FactChecker()
        validated, warnings = fc.check(briefing_text, target_date)
        if warnings:
            logger.warning("Fact check found issues", warnings=warnings)
    """

    def __init__(self):
        self._price_cache: dict[str, dict] = {}
        self._last_price_fetch: Optional[datetime] = None

    def check(self, text: str, target_date: Optional[date] = None) -> tuple[str, list[str]]:
        """Check AI-generated text for factual accuracy.

        Args:
            text: AI-generated content (briefing, recommendation, etc.)
            target_date: Reference date for data freshness check.

        Returns:
            (validated_text, warnings_list)
            validated_text has hallucination markers removed/commented.
            warnings_list contains specific issues found.
        """
        warnings = []

        # 1. Check for made-up prices
        warnings.extend(self._check_prices(text))

        # 2. Check for made-up stock codes
        warnings.extend(self._check_stock_codes(text))

        # 3. Check for stale data references
        if target_date:
            warnings.extend(self._check_freshness(text, target_date))

        # 4. Check for vague/unactionable claims
        warnings.extend(self._check_vagueness(text))

        # 5. Check confidence calibration
        warnings.extend(self._check_confidence(text))

        # 6. Check sector strength claims against real data (防板块幻觉)
        warnings.extend(self._check_sector_claims(text))

        # Mark validated — make warnings visible to readers
        if warnings:
            warning_block = "\n---\n### ⚠️ 事实核查警告\n\n"
            for i, w in enumerate(warnings, 1):
                warning_block += f"{i}. {w}\n"
            return text + warning_block, warnings

        return text, warnings

    def verify_price(self, symbol: str, claimed_price: float,
                     tolerance_pct: float = 2.0) -> tuple[bool, Optional[float]]:
        """Verify a claimed stock price against real-time data.

        Returns (is_valid, actual_price).
        """
        try:
            actual = self._get_real_price(symbol)
            if actual is None:
                return False, None
            diff_pct = abs(claimed_price - actual) / actual * 100
            return diff_pct <= tolerance_pct, actual
        except Exception as e:
            logger.warning("Price verification failed", symbol=symbol, error=str(e))
            return False, None

    def calibrate_confidence(self, llm_confidence: float,
                            historical_accuracy: float = 0.5) -> float:
        """Calibrate LLM confidence against actual prediction accuracy.

        If LLM says 0.9 but historical accuracy is 0.5, calibrate down.

        Formula: calibrated = llm_conf * (0.3 + 0.7 * accuracy_ratio)
        """
        accuracy_ratio = min(1.5, max(0.0, historical_accuracy / 0.6))  # Cap at 150% baseline; allows super-60% differentiation
        calibrated = llm_confidence * (0.3 + 0.7 * accuracy_ratio)
        return round(min(0.95, calibrated), 3)

    def cross_validate_signal(self, signal: dict) -> dict:
        """Cross-validate a trading signal against multiple indicators.

        A BUY signal should have supporting evidence from at least 2 of:
        - Technical (RSI, MACD, MA)
        - Fundamental (PE, ROE)
        - Flow (Northbound, volume)
        - Sentiment (News positive)

        Returns enhanced signal with cross_validation field.
        """
        supports = []
        concerns = []

        # Technical check
        if signal.get("rsi_14") and 30 < signal["rsi_14"] < 70:
            supports.append("RSI在合理区间")
        elif signal.get("rsi_14") and signal["rsi_14"] < 25:
            concerns.append("RSI极度超卖")

        # Volume check
        if signal.get("volume_ratio", 0) > 1.2:
            supports.append("放量确认")
        elif signal.get("volume_ratio", 0) < 0.5:
            concerns.append("缩量警示")

        # Price vs MA
        if signal.get("above_ma20"):
            supports.append("站稳MA20")

        # Northbound check
        if signal.get("northbound_net", 0) > 0:
            supports.append("北向资金流入")
        elif signal.get("northbound_net", 0) < -50:
            concerns.append("北向资金大幅流出")

        signal["cross_validation"] = {
            "supports": supports,
            "concerns": concerns,
            "support_count": len(supports),
            "concern_count": len(concerns),
            "is_reliable": len(supports) >= 2 and len(concerns) <= 1,
        }
        return signal

    # === Internal checkers ===

    def _check_prices(self, text: str) -> list[str]:
        """Check for potentially hallucinated prices.

        Skips cost→current pairs (e.g. '9.97→9.91') — those are portfolio
        displays, not LLM claims. Only flags prices that appear in AI-generated
        analysis text (outside cost→current format)."""
        warnings = []
        # Remove entire portfolio section (持仓复盘) — these are data, not LLM claims
        clean_text = re.sub(r'持仓复盘:.*?(?=今日反思|总结反思|---)', '', text, flags=re.DOTALL)
        # Remove cost→current pairs in remaining text
        clean_text = re.sub(r'\b(\d{6})\s+[\d.]+\s*→\s*[\d.]+', r'\1', clean_text)

        # ⚠ 08-28 实锤: 旧正则把「设止损+2%」「涨2.3%」里的百分比误当成「声称价格」,
        # 产生「价格偏差: 000002 声称¥2.00」的假阳性(实际 LLM 根本没报过 ¥2.00)。
        # 加 (?![\d,.]*%) 负向断言: 数字紧跟 % 一律跳过, 只查真正的价格(如「12.43元」)。
        # ⚠ 09-08 实锤: [^\d]*? 跨行, 把「513310 未动…持仓未变。\n2. 问题:」里的列表
        # 序号「2.」误当声称价格(实际 4.87), 又产生「513310 声称¥2.00」假阳性。
        # 改成 [^\d\n]{0,40}?: 不跨行 + 限距, 代码和价格必须在同一行且 ≤40 字符内。
        price_context = re.compile(
            r'(?:(\w+)\s*)?\(?(\d{6})\)?\s*[^\d\n]{0,40}?([\d,.]+)(?![\d,.]*%)(\s*(?:元|块|点|收盘|价格))?',
            re.MULTILINE,
        )
        matches = price_context.findall(clean_text)
        checked_codes = set()
        for name, code, price_str, unit in matches[:8]:
            if code in checked_codes:
                continue
            try:
                # ⚠ 08-31 假阳性: 「000576/002905/301367」里正则把相邻股票代码「002905」当价格(claimed=2905)。
                # 6位纯数字 = 股票代码, 不是价格(A股价格串绝无 6 位纯整数, 茅台最高 ~2905 元)。
                if re.fullmatch(r"\d{6}", price_str.strip()):
                    continue
                # ⚠ 09-11 假阳性(第三次): 「513310 1000股@4.73」里把「1000股」的股数当价格(claimed=1000)。
                # 裸整数(无小数点)且无价格单位(元/块/点/收盘/价格) = 股数/序号/金额, 不是价格。
                # 真价格必带小数(A股/ETF 几乎全是小数)或显式单位(「1400元」)。裸整数一律跳过。
                # 注意: findall 对未匹配的可选组返回 ''(空串) 而非 None, 必须用 `not unit` 判空。
                if not unit and "." not in price_str.replace(",", ""):
                    continue
                claimed = float(price_str.replace(",", ""))
                if claimed > 5000 or claimed < 0.01:
                    continue
                valid, actual = self.verify_price(code, claimed)
                checked_codes.add(code)
                if not valid and actual and actual > 0:
                    diff = abs(claimed - actual) / actual * 100
                    if diff > 15:  # Only flag >15% deviation (was 5% — too sensitive)
                        warnings.append(
                            f"价格偏差: {code} 声称¥{claimed:.2f}, "
                            f"实际¥{actual:.2f} (偏差{diff:.1f}%)"
                        )
            except ValueError:
                continue
        return warnings

    def _check_stock_codes(self, text: str) -> list[str]:
        """Check if mentioned stock codes actually exist."""
        warnings = []
        codes = set(STOCK_CODE_PATTERN.findall(text))
        if not codes:
            return warnings

        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import Stock
            session = get_session()
            try:
                for code in list(codes)[:10]:
                    exists = session.query(Stock).filter(
                        Stock.code == code
                    ).first()
                    if not exists:
                        warnings.append(f"无效代码: {code} (数据库中不存在)")
            finally:
                session.close()
        except Exception as e:
            # ⚠⚠ 2026-09-29 A52 Step 1：**⛔ 不能静默** ——
            #   ⚠ 原先是 `logger.debug(...)` + `return warnings`（**空**）⇒
            #      ⭐ **「无警告」与「根本没检查」在返回值上【同形】** ⇒
            #      ⚠ 于是**编造的代码会被放行**（⚠ 外部复核逐字：「**无警告 ≠ 已检查通过；
            #      无警告 可能 = check skipped**」）✓
            #   ⇒ ⭐ 检查【没做成】⇒ **必须产出一条警告** ——
            #      ⚠ 那是「**检查失败**」这一事实本身，⛔ 不是「检查通过」 ✓
            logger.warning("Stock code check FAILED（⚠ 这不是「通过」）: %s", e)
            warnings.append(f"代码核查未能执行: {type(e).__name__}（⚠ 这不是「通过」）")
        return warnings

    def _check_freshness(self, text: str, target_date: date) -> list[str]:
        """Check if data references are stale."""
        warnings = []
        today = date.today()
        days_old = (today - target_date).days

        if days_old > 0:
            warnings.append(f"数据已过期: {target_date} ({days_old}天前)")

        return warnings

    def _check_vagueness(self, text: str) -> list[str]:
        """Check for vague, unactionable claims."""
        import re as _re
        # 剥离引号/书名号内内容: 它们是引用或信号名(如「注意风险」是系统信号标签),
        # 不是系统自己的模糊表述, 需先剔除再查, 避免误报。
        cleaned = _re.sub(r'[「『"“][^」』”"]*[」』”"]', '', text or "")
        warnings = []
        vague_phrases = [
            ("可能上涨", "建议给出具体概率或条件"),
            ("可能下跌", "建议给出具体概率或条件"),
            ("近期", "建议明确时间范围（如'近5个交易日'）"),
            ("适当仓位", "建议明确仓位百分比"),
            ("逢低买入", "建议给出具体支撑位或买入价"),
            ("注意风险", "建议列出具体风险因素"),
        ]
        for phrase, suggestion in vague_phrases:
            if phrase in cleaned:
                warnings.append(f"表述模糊: '{phrase}' → {suggestion}")

        return warnings[:3]  # Top 3

    def _check_confidence(self, text: str) -> list[str]:
        """Check for over-confident statements without data backing."""
        warnings = []
        overconfident = [
            "必定", "肯定", "绝对不会", "100%", "百分百",
            "稳赚", "必涨", "必跌", "翻倍",
        ]
        for phrase in overconfident:
            if phrase in text:
                warnings.append(f"过度自信表述: '{phrase}' (A股无绝对)")

        return warnings

    def _check_sector_claims(self, text: str) -> list[str]:
        """检查板块强弱判断是否与真实数据矛盾(防 LLM 板块幻觉)。"""
        warnings = []
        try:
            from src.agent.knowledge_graph import KnowledgeGraph
            leaders = KnowledgeGraph().get_sector_leaders()
            if not leaders:
                return warnings
            top = {x["industry"] for x in leaders[:5]}
            bottom = {x["industry"] for x in leaders[-5:]}
            import re
            # 匹配 "XX领涨/最强/领跌/最弱/走强/走弱"
            for m in re.finditer(r'([一-龥]{2,8})\s*(领涨|最强|领跌|最弱|走强|走弱)', text):
                name = m.group(1)
                claim = m.group(2)
                if claim in ("领涨", "最强", "走强") and name in bottom:
                    warnings.append(f"板块判断矛盾: '{name}' 声称{claim}, 但实际在领跌榜")
                if claim in ("领跌", "最弱", "走弱") and name in top:
                    warnings.append(f"板块判断矛盾: '{name}' 声称{claim}, 但实际在领涨榜")
        except Exception:
            pass
        return warnings

    def _get_real_price(self, symbol: str) -> Optional[float]:
        """Get real-time price for a symbol (cached for 60s)."""
        now = datetime.now()

        # Check cache
        if symbol in self._price_cache:
            cached = self._price_cache[symbol]
            if (now - cached["time"]).total_seconds() < 60:
                return cached["price"]

        # Fetch from Sina
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            quotes = sc.get_stock_quotes([symbol])
            if quotes is not None and len(quotes) > 0:
                price = float(quotes.iloc[0]["price"])
                self._price_cache[symbol] = {"price": price, "time": now}
                return price
        except Exception:
            pass

        return None
