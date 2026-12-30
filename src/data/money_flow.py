"""Real-time money flow data from Eastmoney API.

Fields (all are percentages of turnover):
  f169: 主力净流入占比 (main_net) — super_large + large combined
  f170: 超大单净流入 (super_large) — orders >1M shares or >10M CNY
  f171: 大单净流入   (large) — orders >200K shares or >2M CNY
  f172: 中单净流入   (medium)
  f173: 小单净流入   (small) — retail flow

Usage:
    from src.data.money_flow import MoneyFlowFetcher
    mf = MoneyFlowFetcher()
    flow = mf.get_flow("600519")
    # {"main_net": -3.50, "super_large": -0.26, "large": 1.81, ...}

    batch = mf.get_batch_flow(["600519", "000001", "300750"])
    # {"600519": {...}, "000001": {...}, ...}
"""

import gzip, json, time, threading, urllib.request
from datetime import datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

EASTMONEY_URL = (
    "https://push2.eastmoney.com/api/qt/stock/get"
    "?secid={market}.{code}&fields=f43,f58,f60,f169,f170,f171,f172,f173"
    "&ut=fa5fd1943c7b386f172d6893dbf28f45"
)
# 历史资金流（盘后可用，实时 push2 接口盘后关闭连接）
# fields2: f51日期 f52主力额 f53小单额 f54中单额 f55大单额 f56超大额
#          f57主力% f58小单% f59中单% f60大单% f61超大% f62收盘 f63涨跌幅
EASTMONEY_FFLOW_URL = (
    "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
    "?lmt=0&klt=101&secid={market}.{code}"
    "&fields1=f1,f2,f3,f7"
    "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"
)
# 批量资金流（secids 一次拉指定股票，避免逐只限流）
# f12代码 f184主力净占比% f69超大单占比% f75大单占比% f81中单占比% f87小单占比%
EASTMONEY_ULIST_URL = (
    "https://push2.eastmoney.com/api/qt/ulist.np/get"
    "?fltt=2&invt=2"
    "&fields=f12,f14,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87&secids={secids}"
)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://data.eastmoney.com/",
}
BATCH_SIZE = 50
CACHE_TTL = 120  # 2 minutes — money flow is real-time data
BAN_COOLDOWN_SECONDS = 120  # 封禁冷却: 触发 RemoteDisconnected 后 2 分钟不碰网络(与 CACHE_TTL 一致)

# ── `money_flow_daily` 的**口径签名**（2026-09-26 实测落盘）────────────────────
#
# ⚠ 为什么需要它：`money_flow_daily` 里**同时存着两种口径的行**，而**任何消费者
#   都分不出某一行是哪一种** —— 表里没有口径列，`src/agent/data_version.py` 的
#   指纹只按 `COUNT/MIN/MAX` 判结构变更（⛔ 不是口径标记）。
#   ⇒ 下游（`src/analysis/chase_filters.py` 的阈值 · `src/ml/trainer.py` 的特征 ·
#     `src/agent/factor_backtester.py` 的序列）拿到的是一条**混口径序列**，
#     而**输出里看不出来**（本仓记忆 `work-style-flip-same-caliber`：跨口径不可相减）。
#
# ⭐ 两种口径是什么（⛔ 不是推断，见下「一手实测」）：
#   · `whole_pct_quantized` —— **整百分点量化**：值只可能是 `..., -2.0, -1.0, 0.0, 1.0, 2.0, ...`
#     （步长 = **1.0 个百分点**）。窗口 ≈ `2016-01-01..2026-01-31`（该窗口 **100%** 是它）。
#   · `decimal_pct` —— 东财口径，精度 **0.01** 个百分点。
#     ⚠ `2026-02-01..2026-04-30` 是**过渡窗**（两者混排），`2026-05-01` 起残留 < 0.3%。
#
# ⭐ 整百分点量化的**根因（逐行读到代码，⛔ 不是拟合）**：
#   `scripts/backfill_money_flow_sina.py::fetch_history` 里
#       `main = _f(d.get("ratioamount")) * 100.0`   # `_f = round(float(v), 2)`
#   —— ⚠ **先对源端比率做 2 位小数舍入，再 ×100** ⇒ 结果恒为 **1.0 的整数倍**。
#   同处 `super_large = _f(r0_ratio) * 100.0`、`large = round(main - super_large, 2)`、
#   `medium = small = 0.0` ⇒ ⭐ **三条结构特征同时出现**，这正是下面的判据。
#   ⚠ 该脚本**自己的文件头注释**写的是 `main_net(%) = ratioamount * 100`
#   —— **漏写了 `_f()` 这一步**，所以「量化」这件事在文档里是看不见的。
#
# ⛔⛔ **本模块不修数据、不回填整表**（那是「改数据」，且写生产库须用户点名）。
#   它只做一件事：**让口径可查** —— 给消费者一个能对**任意一行**问
#   「你是哪一种口径」的纯函数（无 I/O、无副作用、默认 `unknown`）。
#
# ⚠ **口径边界的「一手实测」重算命令**（⭐ 写命令，⛔ 别引本文件的数字当当前值）：
#     python -X utf8 scripts/money_flow_caliber_audit.py
#   （只读 `mode=ro`；逐月打印「整百分点行数 / 占比」，边界在输出里直接可见）
#
# ⛔⛔ **一条被本文件同时否掉的旧读法（留痕，防复发）**：
#   账本 `A97` 与 `#102` 曾把 `main_net = ±1.0` 的 ~47 万行读成
#   「**100 倍错值**（真值应为 ±0.01%）」，依据是「邻域 8 个 0.01 格各 ~350，而 ±1.0 有 ~23 万」。
#   ⚠ **那个推理有一处盲区：只量了 ±1.0 一格**。实测 **`±2.0` 也是 ~23 万**
#   （`main_net = 2.0` 有 227,058 行、`-2.0` 有 241,626 行）⇒ 若真是「raw ±1 被原样放过」，
#   **`±2.0` 不可能同样堆这么高**。⇒ 真相是**整个窗口都是整百分点**，
#   `±1.0` 不是被放大的异常格，它就是「1 个百分点」本身。

MONEY_FLOW_CALIBER_LEGACY = "whole_pct_quantized"   # 整百分点量化（新浪 zjlrqs 时代）
MONEY_FLOW_CALIBER_DECIMAL = "decimal_pct"          # 0.01 精度（东财时代）
MONEY_FLOW_CALIBER_MISSING = "missing"              # 五个值里有 None ⇒ **无值**（2026-10-07 新增）
MONEY_FLOW_CALIBER_EXOTIC = "exotic"                # 主力三列 0、中/小非 0 ⇒ **有分母但形状天生如此**（2026-10-07 新增）
MONEY_FLOW_CALIBER_UNKNOWN = "unknown"              # 签名都不符 ⇒ **默认拒绝**

# ⚠ **实测快照（2026-09-26 读数）**，⛔ 不是当前值 —— 用上面的审计脚本重算。
MONEY_FLOW_CALIBER_LEGACY_LAST_CLEAN_DATE = "2026-01-31"   # 该日(含)之前 100% 整百分点
MONEY_FLOW_CALIBER_RAMP_END_DATE = "2026-04-30"            # 过渡窗末；此后残留 < 0.3%


#: `pandas` 的缺值哨兵（⛔ 不 `import pandas` —— 本模块是取数模块，为一个判据拖进整个
#: 依赖不划算；按**类型名**认，且这两类在下面 `_is_missing_value()` 里有喂靶用例）。
_MISSING_SENTINEL_TYPE_NAMES = frozenset({"NAType", "NaTType"})   # pd.NA / pd.NaT


def _is_missing_value(v) -> bool:
    """这个值是不是「**我们没有值**」？`None` / `NaN` / `pd.NA` / `pd.NaT` ⇒ `True`。

    ⚠⚠ **为什么不能只判 `is None`**（2026-10-07 一手实测，`logs/tmp/_345/probe_null_type2.py`）：
    SQLite 的 `NULL` 从两条读通路出来是**两种对象** ——
      · `sqlite3` cursor 直读 ⇒ `None`
      · **`pandas.read_sql_query` ⇒ `np.float64(nan)`**（`trainer.py:393` 的逐字读法，
        `dtype=float64`；实测 996 个 NULL 里 **0 个** 是 `NoneType`）
    ⇒ 只判 `None` 的判据在真实消费通路上**永不触发**（准则 09：接线≠生效）。
    ⛔ 也不判 `v == 0` —— 0 是**一个值**，不是「没有值」。
    """
    if v is None:
        return True
    if type(v).__name__ in _MISSING_SENTINEL_TYPE_NAMES:
        return True
    try:
        return float(v) != float(v)        # NaN 是唯一自反不等的浮点值
    except (TypeError, ValueError):
        return False                       # 非数字 ⇒ 「传错了」，⛔ 不是「没有值」


def money_flow_caliber(main_net, super_large, large, medium, small) -> str:
    """判**一行** `money_flow_daily` 属于哪种口径。**纯函数，无 I/O。**

    Returns: `MONEY_FLOW_CALIBER_LEGACY` / `MONEY_FLOW_CALIBER_DECIMAL` /
             `MONEY_FLOW_CALIBER_MISSING` / `MONEY_FLOW_CALIBER_EXOTIC` /
             `MONEY_FLOW_CALIBER_UNKNOWN`。

    ⭐ 判据形状 = **默认拒绝**（本仓准则 `work-style-guard-shape-default-deny`）：
    只有**同时**满足整百分点时代的全部结构特征时才判 `LEGACY`，
    只有**明确出现小数**时才判 `DECIMAL`，**其余一律 `UNKNOWN`**。
    ⛔ 绝不「猜一个最像的」—— 一个猜错口径的守卫比没有守卫更坏（本仓准则）。

    ⚠ **`DECIMAL` 的准确含义 = 「确定【不是整百分点】」**（出现了真实小数），
    ⛔ **不是**「确定来自东财」。今天已知的写者只有两类，但**判据不依赖「只有两类」**：
    将来若出现第三种口径，只要它带真实小数，本函数会说 `DECIMAL`（= 精度 ≥ 0.01），
    而**不会**谎称它来自东财。要**来源**就去看写入侧，⛔ 别看这个函数。

    **整百分点时代的三条结构特征**（三列全整数 ∧ `medium=small=0` ∧ `main=super+large`）：
    ① 三列皆整数  —— 来自 `_f()` 的 2 位小数舍入 ×100（根因见模块头）
    ② `medium = small = 0` —— 该脚本逐字写死（zjlrqs 无中/小单拆分）
    ③ `main == super_large + large` —— 该脚本逐字 `large = round(main - super_large, 2)`
    ⚠ **判别力（2026-09-26 实测）**：era-A 核心窗 **10,314,810/10,314,810 = 100.00%** 符合；
      而 `2026-05-01` 起的东财窗符合率 **0.23%**（1,578/682,460）——
      ⚠ 那 0.23% **可能是没被东财覆盖掉的残留旧行**（真 `LEGACY`），
      ⛔ 也**可能**是东财行恰好凑巧满足三条 ⇒ **我未核**（见 `scripts/money_flow_caliber_audit.py`）。
      ⇒ ⭐ 正因如此，本函数**不声称** `LEGACY` 是「非东财」的充分证据，只声称「符合旧口径签名」。

    ⚠ **不要用日期单独判** —— 过渡窗（`2026-02-01..2026-04-30`）里两种口径**混排**，
    且 `2026-05` 之后仍有残留。日期常量只作**窗口说明**，⛔ 不作判据。

    ── `MISSING`（2026-10-07 新增）─────────────────────────────────────────
    ⚠⚠ **「缺值」不是「出现 `None`」—— 是「`None`、`NaN`、`pd.NA` 三者任一」。**
    ⭐ **一手实测（2026-10-07，`logs/tmp/_345/probe_null_type2.py`）**：
      SQLite 的 `NULL` 从**两条读通路**出来是**两种对象**：
      · `sqlite3` cursor 直读 ⇒ `None`（`NoneType`）
      · **`pandas.read_sql_query` ⇒ `np.float64(nan)`**（`trainer.py:393` 的逐字读法，
        无 `WHERE` 时 dtype = **`float64`**；996 个 NULL 里 **0 个是 `None` 类型**）
      ⇒ ⛔ 若判据只写「出现 `None`」，它在**真实消费通路**上**永不触发**
        （准则 09「接线≠生效」：不是它错了，是它**根本没被经过**）。
    ⚠ 本表里「没有值」的**唯一含义**是「**这一格我们没有值**」，
    ⛔ **不是**「源端报了 0」，⛔ **也不是**「该行口径特殊」。
    ⚠ 而本函数**只有五个形参、没有分母入参** ⇒ 它**判不了**「这一行是不是真的没有分母」，
    它只**转述**「传进来的值里有缺值」。⇒ 谁想知道「为什么没有」，去看写入侧。
    ⚠ 与之并列、**不许混淆**的一格：`money_flow_caliber("abc", 0, 0, 0, 0)` = `UNKNOWN`
    —— 那是「**我传错了**」（不是数字），⛔ 不是「**数据缺了**」。
    ⛔ 两者绝不许合并成一个返回值。

    ⚠⚠ **「缺值 ⇔ 置 NULL」这个等价，是【我们造的】，不是这个世界本来的语义。**
    2026-10-07 的改动 1 把 `money_flow_daily` 里「分母在世界里不存在」的 996 行
    五列 `0.0` 置成了 `NULL`（判据：该 (symbol,date) 在 `stock_daily` 里**没有行**
    ⇒ 无成交 ⇒ 分母不存在）。⇒ 「值为 NULL」这件事**是被我们写进去的**，
    本函数只反映它，⛔ 不声称它揭示了什么自然规律。

    ── `EXOTIC`（2026-10-07 新增）──────────────────────────────────────────
    **用户逐字定义的外延**：`主力三列 0、中/小非 0`
    （即 `main_net = super_large = large = 0` ∧ (`medium ≠ 0` ∨ `small ≠ 0`)）。
    ⚠ 这一格**不是**「缺数据」，而是**形状天生如此** —— 有分母、有真值，只是主力三列恰为 0。
    ⚠⚠ **「有分母」这个修饰语在本函数里【不可实现】**（五个形参里没有分母）⇒
    ⭐ 本函数判的是**形状**，`EXOTIC` **只声称「符合这个形状」**，
    **不声称**「该行确实有分母」—— 那是**调用方**的谓词（它有 `stock_daily`/市值，
    ⛔ 本函数没有）。⛔ 别把「形状」读成「分母」。
    ⚠ 名字**刻意不叫** `ETF_SIGNATURE`：本函数 docstring 逐字承诺「不声称来源」
    （见上 `DECIMAL` 段），而「ETF 签名」是一句**关于来源**的断言 ⇒ 与承诺冲突。
    ⚠ `EXOTIC` 的判据**必须排在 `DECIMAL` 之前** ⇒ 否则 `(0, 0, 0, 3.5, 4.2)`
    （正是这个形状、但带小数）会被第 5 条吃掉、判成 `DECIMAL`。
    """
    # ① 有缺值 ⇒ MISSING（在 float() 之前判：float(None) 会抛 TypeError，
    #    而「抛了异常所以判 UNKNOWN」会把「没值」伪装成「传错了」）
    #    ⚠ 判的是 `_is_missing_value()`（None / NaN / pd.NA），⛔ 不是裸 `is None`
    #      —— 见 docstring 里那两条读通路的一手实测。
    if any(_is_missing_value(v) for v in (main_net, super_large, large, medium, small)):
        return MONEY_FLOW_CALIBER_MISSING

    try:
        m = float(main_net)
        s = float(super_large)
        lg = float(large)
        md = float(medium)
        sm = float(small)
    except (TypeError, ValueError):
        # ② 不是 None 但又转不成数 ⇒ 「我传错了」≠「数据缺了」
        return MONEY_FLOW_CALIBER_UNKNOWN

    def _is_int(x: float) -> bool:
        return abs(x - round(x)) < 1e-9

    ints = _is_int(m) and _is_int(s) and _is_int(lg)
    zero_ms = abs(md) < 1e-9 and abs(sm) < 1e-9
    additive = abs(m - (s + lg)) < 1e-9

    if ints and zero_ms and additive:
        return MONEY_FLOW_CALIBER_LEGACY
    # ④ EXOTIC：主力三列恰为 0、而中/小非 0（用户逐字定义的外延）。
    #    ⚠ 必须在本行之后、DECIMAL 之前 —— 顺序即语义（见 docstring）。
    if abs(m) < 1e-9 and abs(s) < 1e-9 and abs(lg) < 1e-9 and not zero_ms:
        return MONEY_FLOW_CALIBER_EXOTIC
    if not ints:
        # ⑤ 三列中任意一列带真实小数 ⇒ 只能是 0.01 精度口径
        return MONEY_FLOW_CALIBER_DECIMAL
    # ⑥ 全是整数但结构特征不全（例如 medium 非 0、或 main ≠ super+large）
    # ⇒ ⛔ **不猜**：既不满足旧口径签名，又看不出小数 ⇒ 判不了。
    return MONEY_FLOW_CALIBER_UNKNOWN


def _read_json(resp) -> dict:
    """读取 HTTP 响应并解析 JSON，自动处理东财偶发的 gzip 压缩。"""
    raw = resp.read()
    if raw[:2] == b"\x1f\x8b":  # gzip magic
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


class MoneyFlowFetcher:
    """Real-time money flow data fetcher with caching."""

    def __init__(self):
        self._cache: dict[str, dict] = {}
        self._cache_time: dict[str, float] = {}
        self._lock = threading.Lock()
        self._cooldown_until: float = 0.0  # 封禁冷却截止(epoch 秒)

    def _market_prefix(self, code: str) -> str:
        """Convert stock code to Eastmoney market prefix (0=SZ, 1=SH).

        0/3/2 深主板/创业板/B股, 1 深市基金/ETF(159xxx) → 0(深市); 5/6/9 沪市 → 1(沪市)。
        """
        c = code[0]
        return "0" if c in ("0", "1", "2", "3") else "1"

    def get_flow(self, code: str, force: bool = False) -> Optional[dict]:
        """Get money flow for a single stock. Returns dict or None."""
        now = time.time()
        with self._lock:
            if not force and code in self._cache:
                if now - self._cache_time.get(code, 0) < CACHE_TTL:
                    return self._cache[code]
            # 封禁冷却中: 直接返回 None 不碰网络。否则 daemon 每 tick 对上百只股票逐只
            # 3 次重试+退避, 单只 ~3s, 累计阻塞 tick 30+ 分钟(08-26 早盘冻结根因)。
            if now < self._cooldown_until:
                return None

        try:
            market = self._market_prefix(code)
            url = EASTMONEY_URL.format(market=market, code=code)
            data = None
            last_err = None
            for attempt in range(3):
                try:
                    req = urllib.request.Request(url, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        data = _read_json(resp)
                    break
                except Exception as e:
                    last_err = e
                    # 封禁信号(RemoteDisconnected)= 住宅 IP 连接级风控, 不重试, 立即冷却,
                    # 防空转加深封禁(同 get_flow_history_batch 的 banned 事件策略)。
                    if "Remote end closed" in str(e) or "RemoteDisconnected" in str(e):
                        with self._lock:
                            self._cooldown_until = time.time() + BAN_COOLDOWN_SECONDS
                        logger.warning("Eastmoney push2 封禁(RemoteDisconnected), 资金流冷却 %ds",
                                       BAN_COOLDOWN_SECONDS)
                        break
                    if attempt < 2:
                        time.sleep(1 + attempt)  # 退避 1s/2s（尾盘 push2 偶发断连）
            if data is None:
                logger.debug("Money flow %s: %s", code, last_err)
                return None
            d = data.get("data") or {}
            if not d or "f169" not in d:
                return None

            result = {
                "price": float(d.get("f43", 0)) / 100 if d.get("f43") else 0,
                "name": d.get("f58", ""),
                "prev_close": float(d.get("f60", 0)) / 100 if d.get("f60") else 0,
                "main_net": self._parse_pct(d.get("f169")),      # 主力净流入%
                "super_large": self._parse_pct(d.get("f170")),   # 超大单%
                "large": self._parse_pct(d.get("f171")),         # 大单%
                "medium": self._parse_pct(d.get("f172")),        # 中单%
                "small": self._parse_pct(d.get("f173")),         # 小单%
                "fetched_at": datetime.now().isoformat(),
            }

            with self._lock:
                self._cache[code] = result
                self._cache_time[code] = now
            return result
        except Exception as e:
            logger.debug("Money flow %s: %s", code, e)
            return None

    def get_cached(self, code: str) -> Optional[dict]:
        """**只读缓存**；未命中/过期 ⇒ None。**绝不发网络、绝不重试、绝不退避。**

        供**不可阻塞**的路径使用（trading_daemon._grade_signals 的 tick 线程）。
        ⚠ 与 `get_flow` 的关键差别：`get_flow` 未命中时会 `urlopen` 并带 3 次重试
        + 1s/2s 退避（单只最坏 ~3s+）。那正是 08-26 / 09-22 冻结的成因之一 ——
        本方法把这一步整个拿掉。背景见 src/data/prefetch.py 顶部 docstring（总账 N10）。
        """
        now = time.time()
        with self._lock:
            if code in self._cache and now - self._cache_time.get(code, 0) < CACHE_TTL:
                return self._cache[code]
        return None

    def get_batch_flow(self, codes: list[str], max_concurrent: int = 5) -> dict[str, dict]:
        """Fetch money flow for multiple stocks concurrently."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        results = {}

        # Check cache first
        need_fetch = []
        now = time.time()
        for c in codes:
            with self._lock:
                if c in self._cache and (now - self._cache_time.get(c, 0)) < CACHE_TTL:
                    results[c] = self._cache[c]
                else:
                    need_fetch.append(c)

        if not need_fetch:
            return results

        with ThreadPoolExecutor(max_workers=max_concurrent) as ex:
            futures = {ex.submit(self.get_flow, c, True): c for c in need_fetch}
            for f in as_completed(futures, timeout=30):
                code = futures[f]
                try:
                    r = f.result()
                    if r:
                        results[code] = r
                except Exception:
                    pass

        return results

    def get_flow_by_codes(self, codes: list[str]) -> dict[str, dict]:
        """Fetch daily money flow for specific stocks in batched requests.

        Uses ulist.np/get with secids — one request per 100 stocks, avoiding
        the per-stock rate limit that Eastmoney enforces on fflow/daykline.

        Args:
            codes: Stock code list (e.g. ["600519", "000001"]).

        Returns:
            Dict keyed by code, each value with percentage fields:
            main_net / super_large / large / medium / small (%). Empty on failure.
        """
        if not codes:
            return {}
        result = {}
        # 分块：每批最多 100 只（secids URL 长度限制）
        for i in range(0, len(codes), 100):
            batch = codes[i:i + 100]
            secids = ",".join(f"{self._market_prefix(c)}.{c}" for c in batch)
            url = EASTMONEY_ULIST_URL.format(secids=secids)
            data = None
            # 重试：Eastmoney 盘后接口偶发断连，退避 2s/4s
            for attempt in range(3):
                try:
                    req = urllib.request.Request(url, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = _read_json(resp)
                    break
                except Exception as e:
                    logger.debug("Batch money flow %d: %s", attempt, e)
                    if attempt < 2:
                        time.sleep(2 + attempt * 2)
            if data is None:
                continue
            d = data.get("data") or {}
            diff = d.get("diff") or []
            if isinstance(diff, dict):  # ulist 有时返回 {secid: {...}}
                diff = list(diff.values())
            for row in diff:
                code = row.get("f12", "")
                if not code:
                    continue
                result[code] = {
                    "main_net": row.get("f184", 0) or 0,    # 主力净占比%
                    "super_large": row.get("f69", 0) or 0,  # 超大单净占比%
                    "large": row.get("f75", 0) or 0,        # 大单净占比%
                    "medium": row.get("f81", 0) or 0,       # 中单净占比%
                    "small": row.get("f87", 0) or 0,        # 小单净占比%
                }
            # 批间间隔: 全市场约50批, 避免连续请求触发 Eastmoney 限流
            time.sleep(0.3)
        return result

    def get_daily_flow(self, code: str, date: Optional[str] = None) -> Optional[dict]:
        """Get historical daily money flow for a stock (works after market close).

        Uses push2his fflow/daykline (the real-time push2 endpoint drops
        connections outside trading hours). Returns the same dict shape as
        ``get_flow`` with percentage fields (e.g. main_net=-3.55 means -3.55%).

        Args:
            code: Stock code (e.g. "600519").
            date: Target date "YYYY-MM-DD"; if None, returns the latest bar.

        Returns:
            Dict with main_net/super_large/large/medium/small (%), or None.
        """
        try:
            market = self._market_prefix(code)
            url = EASTMONEY_FFLOW_URL.format(market=market, code=code)
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = _read_json(resp)
            d = data.get("data") or {}
            klines = d.get("klines") or []
            if not klines:
                return None
            # 无目标日期时取最后一条（最新）
            parts = None
            if date:
                for line in klines:
                    if line.startswith(date):
                        parts = line.split(",")
                        break
            if parts is None:
                parts = klines[-1].split(",")
            if len(parts) < 15:
                return None
            return {
                "date": parts[0],                    # f51 实际日期（校验防错位）
                "price": float(parts[11]),           # f62 收盘价
                "name": d.get("name", ""),
                "main_net": float(parts[6]),         # f57 主力净流入占比%
                "small": float(parts[7]),            # f58 小单占比%
                "medium": float(parts[8]),           # f59 中单占比%
                "large": float(parts[9]),            # f60 大单占比%
                "super_large": float(parts[10]),     # f61 超大单占比%
                "fetched_at": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.debug("Money flow daily %s: %s", code, e)
            return None

    def get_flow_history_batch(self, codes, n_workers: int = 2, min_interval: float = 1.5):
        """盘后批量拉取历史资金流（push2his fflow/daykline，约120个交易日）。

        实时 push2 ulist 接口盘后断连（collect_money_flow 曾因此只采到 40 只），
        故统一改用 push2his 历史接口：每只股票一次请求返回近 120 个交易日的
        主力/超大单/大单/中单/小单净流入占比（%）。

        节流（关键，防封禁）: 东财封禁阈值 >5 req/s 或 ≥200 req/min。默认
        2 并发 × ~1.7s/req ≈ 70 req/min，远低于阈值。一旦检测到
        RemoteDisconnected（服务器主动断连=封禁），立即停止全批，不再空转
        加深封禁（曾因 3 并发空转 12 分钟被全东财域封禁）。

        Returns: {code: {date_str: {"main_net","small","medium","large","super_large"}}}
        """
        import random
        import threading
        import requests
        from concurrent.futures import ThreadPoolExecutor, as_completed

        banned = threading.Event()  # 一旦封禁, 所有 worker 立即停

        def _fetch_history(sess, code):
            if banned.is_set():
                return {}
            market = self._market_prefix(code)
            url = EASTMONEY_FFLOW_URL.format(market=market, code=code)
            for attempt in range(3):
                try:
                    resp = sess.get(url, headers=HEADERS, timeout=10)
                    data = resp.json()
                    klines = (data.get("data") or {}).get("klines") or []
                    out = {}
                    for line in klines:
                        parts = line.split(",")
                        if len(parts) < 11:
                            continue
                        try:
                            out[parts[0]] = {
                                "main_net": float(parts[6]),
                                "small": float(parts[7]),
                                "medium": float(parts[8]),
                                "large": float(parts[9]),
                                "super_large": float(parts[10]),
                            }
                        except (ValueError, IndexError):
                            continue
                    return out
                except Exception as e:
                    # 服务器主动断连 = 封禁; 立即停止, 不再重试加深封禁
                    if "Remote end closed" in str(e) or "RemoteDisconnected" in str(e):
                        banned.set()
                        return {}
                    if attempt < 2:
                        time.sleep(3 * (2 ** attempt))
            return {}

        def _worker(codes_slice):
            sess = requests.Session()
            sess.headers.update(HEADERS)
            out = {}
            for code in codes_slice:
                if banned.is_set():
                    break
                hist = _fetch_history(sess, code)
                if hist:
                    out[code] = hist
                time.sleep(min_interval + random.uniform(0, 0.5))
            return out

        if not codes:
            return {}
        slices = [codes[i::n_workers] for i in range(n_workers)]
        result = {}
        with ThreadPoolExecutor(max_workers=n_workers) as ex:
            futures = [ex.submit(_worker, s) for s in slices]
            for f in as_completed(futures):
                result.update(f.result())
        if banned.is_set():
            logger.warning("Eastmoney 封禁(RemoteDisconnected)，本次拉取提前终止，已返回 %d 只。"
                           "请等待 15-30 分钟后再试。", len(result))
        return result

    def get_flow_snapshot_batch(self, trade_date: str = ""):
        """datacenter 全市场资金流快照（最新交易日，约 5195 只）。

        被封的 push2his 是历史接口（120 天）；这个 datacenter 报告
        RPT_DMSK_TS_STOCKNEW 只存最新交易日，但 host 未被封、批量（11 页×500 只，
        约 0.12s/请求）。返回净额（元），调用方需除以 stock_daily 的成交额 amount
        得到占比 %（已验证与 push2his f57/f61/f60 精确一致）。

        Returns: {code: {"date": str, "main_net": 元, "super_large": 元, "large": 元}}
        """
        import time as _time
        import requests
        url = "http://datacenter-web.eastmoney.com/api/data/v1/get"
        cols = ("SECURITY_CODE,TRADE_DATE,PRIME_INFLOW,"
                "SUPERDEAL_INFLOW,SUPERDEAL_OUTFLOW,BIGDEAL_INFLOW,BIGDEAL_OUTFLOW")
        result = {}
        page = 1
        sess = requests.Session()
        sess.headers.update(HEADERS)
        while True:
            params = {
                "reportName": "RPT_DMSK_TS_STOCKNEW",
                "columns": cols,
                "filter": f"(TRADE_DATE='{trade_date}')" if trade_date else "",
                "pageNumber": page,
                "pageSize": 500,
                "sortColumns": "SECURITY_CODE",
                "sortTypes": 1,
                "source": "WEB",
                "client": "WEB",
            }
            data = None
            # 轻量重试(仅瞬时错误); 封禁(RemoteDisconnected)不重试, 直接停
            for attempt in range(2):
                try:
                    resp = sess.get(url, params=params, timeout=12)
                    data = resp.json()
                    break
                except Exception as e:
                    if "Remote end closed" in str(e) or "RemoteDisconnected" in str(e):
                        logger.warning("datacenter 资金流快照被封(RemoteDisconnected)，停止拉取，已返回 %d 只", len(result))
                        return result
                    if attempt == 0:
                        _time.sleep(1.0)
            if data is None:
                logger.warning("datacenter 资金流快照拉取失败，已返回 %d 只", len(result))
                break
            res = data.get("result") or {}
            rows = res.get("data") or []
            if not rows:
                break
            for r in rows:
                code = r.get("SECURITY_CODE") or ""
                if not code:
                    continue
                result[code] = {
                    "date": (r.get("TRADE_DATE") or "")[:10],
                    "main_net": r.get("PRIME_INFLOW") or 0,
                    "super_large": (r.get("SUPERDEAL_INFLOW") or 0) - (r.get("SUPERDEAL_OUTFLOW") or 0),
                    "large": (r.get("BIGDEAL_INFLOW") or 0) - (r.get("BIGDEAL_OUTFLOW") or 0),
                }
            total_pages = res.get("pages") or 1
            if page >= total_pages:
                break
            page += 1
            _time.sleep(0.35)  # 节流: 11 页约 4s → <5 req/s, 防触东财封禁红线
        return result

    @staticmethod
    def _parse_pct(val) -> float:
        """Parse Eastmoney percentage value (-350 means -3.50%).

        ⚠⚠ **2026-09-26 修（账本 `#102`）：删掉了 `abs(v) > 1` 那个启发式分支。**

        **原实现是**：`round(v/100, 2) if abs(v) > 1 else round(v, 2)`
        —— 即 **|v| ≤ 1 时原样返回、÷100 都不除**。⚠ 而它与本函数**自己的 docstring 直接冲突**：
        上面写着「**-350 means -3.50%**」，那是**整数×100 的严格契约**，⛔ 没有「小值例外」。

        **后果（我 2026-09-26 在生产库里量到的，⛔ 不是推断）**：
        `money_flow_daily.main_net` 里 **`1.0` 出现 231,807 次、`-1.0` 出现 238,664 次**，
        而它紧邻的 **±0.99 各只有 ~350 次、±1.01 各 ~350 次、±0.5 各 ~380 次**
        ⇒ **`±1.0` 被过度代表约 670 倍**，⭐ 对一个连续量这是**不可能的分布**。
        ⇒ 那 **~470,000 行** 的**真值应为 ±0.01%**，却被原样写成 **±1.0%**
        ⇒ ⭐ **100 倍误差，且值本身看起来完全正常（1.00% 是个合理的净流入）⇒ 静默污染。**
        触发窗口 = **源端 raw 恰为 `+1` / `-1`**（其余 raw 都满足 `|v|>1` 因而是对的）。

        **修法**：恒定按源契约 `÷100`；并把「格式是否变过」写成**自检告警**，
        ⛔ **不再靠猜**（本仓准则：**守卫猜错缺失值比没有守卫更坏**）。

        ⚠ **历史行不会被本改动回改** —— 已落库的那 ~47 万行另需一次回补（写生产库 ⇒ 须用户点名）。
        """
        if val is None or val == "" or val == "-":
            return 0.0
        try:
            v = float(val)
            # Eastmoney returns percentages as integer x 100 (e.g. -350 = -3.50%)
            # ⚠ 整数契约的自检：源若改成已按百分比返回（出现小数），要**出声**，⛔ 别静默换算法。
            if v != int(v):
                logger.warning(
                    "_parse_pct 收到非整数 %r —— 东财 f169-f173 的契约是「整数×100」，"
                    "出现小数说明源可能已改口径；本函数仍按 ÷100 换算，请核对源契约。", v)
            return round(v / 100, 2)
        except (ValueError, TypeError):
            return 0.0

    def cache_stats(self) -> dict:
        """Return cache statistics."""
        with self._lock:
            return {"entries": len(self._cache), "ttl_seconds": CACHE_TTL}


# Global singleton
_fetcher: Optional[MoneyFlowFetcher] = None
_fetcher_lock = threading.Lock()


def get_money_flow_fetcher() -> MoneyFlowFetcher:
    global _fetcher
    if _fetcher is None:
        with _fetcher_lock:
            if _fetcher is None:
                _fetcher = MoneyFlowFetcher()
    return _fetcher


# ── 后台预热（2026-09-22, 总账 N10）────────────────────────────────────────
# tick 侧只调 get_cached()（绝不阻塞）；未命中把代码交给这里，网络取数在后台 daemon 线程。
_POOL = None
_POOL_LOCK = threading.Lock()


def request_prefetch(codes) -> int:
    """把一批代码交给后台预热池（**非阻塞**）。返回实际入队数。

    ⚠ lambda 里**每次调用时**才去取 `get_money_flow_fetcher()` —— 硬约束：
      `src/replay/driver.py` 靠替换 `get_money_flow_fetcher` 关掉实时取数，
      构造时绑定就会绕过那个注入（重放会拿到「现在」的资金流 ⇒ 未来函数）。
    """
    global _POOL
    if _POOL is None:
        with _POOL_LOCK:
            if _POOL is None:
                from src.data.prefetch import PrefetchPool
                _POOL = PrefetchPool(
                    "money_flow",
                    lambda code: get_money_flow_fetcher().get_flow(code),
                )
    return _POOL.request(codes)
