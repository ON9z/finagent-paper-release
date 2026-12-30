"""Baostock 日线兜底源 — 独立于 Sina 的免费数据源。

Baostock (www.baostock.com) 提供免费历史日线数据, 覆盖 A 股股票 + ETF + 指数,
字段含 preclose/pctChg/turn(换手率)/tradestatus, 比 Sina K 线接口更完整。
Sina 的 K 线接口 (money.finance.sina.com.cn) 对单 IP 有 HTTP 456 反爬限流,
连续约 4000 次后封禁; Baostock 走独立 socket 通道, 不受影响, 可恢复缺失日线。

Baostock 通过 socket 连接登录 (bs.login), 本模块惰性单例复用会话,
失败时自动重连一次。数据字段顺序见 query 请求的 fields 参数。
"""

from __future__ import annotations

import socket
import threading
import time
from datetime import datetime, timedelta

import pandas as pd

from src.utils.logging_config import get_logger

# baostock 走裸 socket 且不设超时, 连接异常时 login/query 会无限阻塞, 导致批量采集
# 卡死(2026-08-19 观察: 进程 CPU≈3% 但无 DB 写入, 即挂在 socket recv 上)。
# 设全局默认超时 30s —— 只作用于未显式 settimeout 的裸 socket, urllib3/requests
# 等 HTTP 客户端各自显式设超时, 不受影响。
socket.setdefaulttimeout(30)

logger = get_logger(__name__)

# 与 SinaClient 的 daily_cols 保持一致
_DAILY_COLS = [
    "date", "open", "high", "low", "close",
    "volume", "amount", "change_pct", "turnover",
]

# ═══ 「成功但 0 行」与「失败」必须可区分（2026-09-28）════════════════════════════
# ⚠ 实伤：一个批量回补任务**逐只**拉前复权日线，而底层查询对这两种情况
# **返回一模一样的空 DataFrame** ⇒ 调用方把「这个品种本来就没数据」当成「网络失败」
# ⇒ 每只白睡 `5+10+15 = 30 秒`（实测单只 **32.4s**，而单次调用只要 **1.2s**）
# ⇒ 一段码块（宇宙里 `160xxx` LOF 85 只 + `161xxx` 81 只）≈ **1.4 小时/轮**，
#    且**每轮重跑都要再烧一次**。实测：连续 200 只里 **149 只（74%）是「成功但 0 行」**。
# ⭐ 两者在源头**是可分的**：查询失败走 `_record_failure()`；成功但 0 行走 `_record_success()`
#    （实测 `query_history_k_data_plus("sz.160613")` ⇒ `err=0 msg=success rows=0`）
#    ⇒ 唯一缺的是**把这件事传出去**。
# ⭐ 形状（问过外部顾问，并按其「`.attrs` 次优、**抛异常才是核心**」的判定）：
#    · `_query` 里**只加标记**（`.attrs`）—— 对既有调用方**零行为变化**（它们不看 attrs）
#    · 由**本模块对外的前复权入口**把「失败」**升级成异常** ⇒ 调用方可以
#      「**异常才重试；不抛就是成功（哪怕 0 行）**」
# ⚠ 作用域（我枚举过）：`get_qfq_daily` 生产代码里**只有一个调用方**
#    （`backfill_qfq_daily.py` 的 `_fill`）⇒ 契约变化的影响面极小。
_ATTR_STATUS = "_baostock_status"
_ST_ERROR = "error"        # 失败：error_code!=0 / 响应错位 / 读超时
_ST_NO_DATA = "no_data"    # ⭐ 成功但 0 行：这个品种没有数据（⛔ 不是故障）


class BaostockQueryError(RuntimeError):
    """查询**失败**（区别于「成功但 0 行」）。

    ⭐ 调用方的正确用法：**捕它 ⇒ 重试；不抛 ⇒ 成功（`df` 可能为空 = 该品种无数据，⛔ 别重试）**。
    ⚠ `retryable` 只表达「重试可能有用」；目前的失败路径都属可重试（网络/协议类）。
    """

    def __init__(self, msg: str, retryable: bool = True) -> None:
        super().__init__(msg)
        self.retryable = retryable


def _empty(status: str) -> "pd.DataFrame":
    """空的日线 df + 状态标记（⚠ 只加 attrs，⛔ 不改列、不改 len、不改 to_dict）。"""
    df = pd.DataFrame(columns=_DAILY_COLS)
    df.attrs[_ATTR_STATUS] = status
    return df

# Baostock 日线字段 (按需取, 含 preclose/pctChg/turn/tradestatus)
_FIELDS = "date,open,high,low,close,preclose,volume,amount,pctChg,turn,tradestatus"

# 全局会话 (惰性登录) + 锁
_session = None
_session_lock = threading.Lock()

# ═══ baostock 熔断器 ═══
# baostock 服务器盘后/周末偶发宕机, 走裸 socket 被 RST(WinError 10054 → 库内部
# print("远程主机强迫关闭...") + print("接收数据异常") 刷 stdout)。无熔断时批量回补
# (几百只 × 2 重试) 会对宕机服务器连打上千次, 拖垮盘后链路(资金流/融资/日线全部延迟)。
# 熔断器: 连续 _CB_FAIL_LIMIT 次网络失败 → 冷却 _CB_COOLDOWN 秒, 期间所有 baostock
# 调用直接返回空(不碰网络), 把刷屏 + 拖垮从「上千次」压到「5 次以内」。
_CB_FAILURES = 0
_CB_FAIL_LIMIT = 5
_CB_COOLDOWN = 600  # 10 分钟
_CB_OPEN_UNTIL = 0.0
_CB_LOCK = threading.Lock()


def _circuit_open() -> bool:
    """熔断器是否打开(冷却期内)。打开则 baostock 调用全部短路。"""
    return time.time() < _CB_OPEN_UNTIL


def _record_failure() -> None:
    """记录一次网络失败; 连续失败达阈值 → 熔断冷却。"""
    global _CB_FAILURES, _CB_OPEN_UNTIL
    with _CB_LOCK:
        _CB_FAILURES += 1
        if _CB_FAILURES >= _CB_FAIL_LIMIT:
            _CB_OPEN_UNTIL = time.time() + _CB_COOLDOWN
            _CB_FAILURES = 0
            logger.warning(
                "baostock 连续 %d 次网络失败, 熔断 %ds(服务器可能宕机, 后续调用短路)",
                _CB_FAIL_LIMIT, _CB_COOLDOWN,
            )


def _record_success() -> None:
    """记录一次成功, 关闭熔断计数(重置连续失败统计)。"""
    global _CB_FAILURES
    with _CB_LOCK:
        _CB_FAILURES = 0


# ═══ 失败原因的可见性（A51③ / W40, 2026-09-26）═══
# 背景（一手）：本模块 13 个失败分支原先**全部**走 `logger.debug` ⇒ **默认日志级别下
# 运维看不到**。实伤：日志里 `grep 异常` = 0 命中，被读成「根本没记录」，
# 而真相是「记了，但在 debug 级」——⭐ 本仓「空输出有两种读法」的又一例。
#
# ⛔ 为什么**不能**简单把 13 处全改成 warning：批量回补碰上源抖动（如已知的
# `10002007 网络接收错误`）时是**一个 symbol 一条** ⇒ 上千条 ⇒ **告警被训成噪音**
# （与同日 A16 那条同形：「告警被训成噪音 ⇒ 人会忽略它」）。
# ✅ 所以：**同一（分支, 错误类型）只响一次 warning，之后退回 debug** ——
# 不丢信息（debug 里仍在），但默认级别下**看得见「失败了、为什么」**。
#
# ⚠ 去重键取「分支标签 + 错误类型」而不是「+ symbol」：后者空间由宇宙大小定（几千）
# 且**永不回收** ⇒ 准则 13「准入 ≠ 清理：只增不清的守卫会单调累积」。
# 错误类型（`error_code` / 异常类名）的空间是**小的、天然的**，所以这个键自然有界；
# 下面的硬上限只是**防御**（万一某分支的错误文本本身会变），且到顶时**响一次**说明。
_WARNED_FAILURE_SIGS: set = set()
_WARN_LOCK = threading.Lock()
_WARN_ONCE_CAP = 200
_WARN_CAP_NOTED = False


def _log_failure(tag: str, err_kind, fmt: str, *args) -> None:
    """失败分支的统一出口：**首次**（同分支同错误类型）走 `warning`，之后走 `debug`。

    ⚠ `tag` 用**稳定的分支名**（如 `"valuation_query"`），⛔ 别用 symbol/时间做键。
    ⚠ `err_kind` 传**错误类型**（`rs.error_code` 或 `type(e).__name__`），⛔ 不是整条消息。
    ⛔ 调用方仍要把完整细节放进 `fmt/args` —— 首次那条 warning 要能直接定位问题。
    """
    global _WARN_CAP_NOTED
    sig = "%s|%s" % (tag, str(err_kind)[:64])
    emit_warning = note_cap = False
    with _WARN_LOCK:
        if sig in _WARNED_FAILURE_SIGS:
            pass                                  # 同一失败类型 ⇒ 只在 debug 里留痕
        elif len(_WARNED_FAILURE_SIGS) < _WARN_ONCE_CAP:
            _WARNED_FAILURE_SIGS.add(sig)
            emit_warning = True
        elif not _WARN_CAP_NOTED:                 # 到顶 ⇒ 只说明一次（⛔ 不静默）
            _WARN_CAP_NOTED = True
            note_cap = True
    if emit_warning:
        logger.warning(fmt, *args)
    else:
        logger.debug(fmt, *args)
    if note_cap:
        logger.warning(
            "baostock 失败告警的去重已达上限 %d 类，后续**新**失败类型降为 debug 级"
            "（⚠ 这不表示「没有失败」—— 已响过 %d 类）",
            _WARN_ONCE_CAP, _WARN_ONCE_CAP,
        )


# ═══ 读数据 wall-clock 护栏 ═══
# baostock 宕机降级时(08-30 实测): login + query_history_k_data_plus 均 error_code=0,
# 但 rs.next() 读数据永久挂起 —— 数据投递层停摆。根因: baostock 的 SocketUtil.connect()
# 建 socket 不 settimeout(阻塞), 且 send_msg 内部 `except Exception` 吞掉 socket.timeout
# 返回 None → next() 返回 False, 全程无异常、无 error_code, 30s defaulttimeout 拦不住、
# 熔断器也够不着 → 批量回补连打上千次、空转数小时。这里用守护线程 + join(timeout) 的
# wall-clock 兜底, 把「读不到行」变成 BaostockReadTimeout 异常 → 走既有异常路径
# (调用方 _record_failure/_reset_session)。超时后守护线程被后续 re-login 关闭旧 socket
# 而自动解除阻塞(loginout.py 会 close 旧 default_socket), 不泄漏。
_READ_TIMEOUT = 60.0  # 秒; 分块(750天)合法查询≈5s, 60s 远高于合法但能兜住挂起
# ★ 2026-09-22：**同一个洞在「查询阶段」也开着** —— 上面 `_read_guarded` 原先**只包了
#   `rs.next()` 读数据循环**（全文件唯一调用点曾是 `:294`），而 `bs.query_history_k_data_plus()`
#   走的是同一条裸 socket（`socketutil.send_msg`），**没有任何 wall-clock 兜底**。
#   实测（2026-09-22 00:49）：py-spy 抓到的栈正是
#     `send_msg (baostock/util/socketutil.py:68) ← __query_history_k_data_plus_page
#      ← query_history_k_data_plus ← _query (baostock_client.py:250) ← get_stock_daily`
#   且那 60 秒内 `stock_daily` 零增量 ⇒ **「空转数小时」的那个洞没被堵上，只是换了个阶段。**
#   ⇒ 判据：凡是「socket 会挂」的调用，**查询与读数据两段都要兜**，只兜一段 = 换姿势复发。
_QUERY_TIMEOUT = 60.0  # 秒; 与读数据同量级（合法查询≈5s）


class BaostockReadTimeout(TimeoutError):
    """baostock rs.next() 读数据超过 wall-clock 超时(数据投递层挂起)。"""


def _read_guarded(read_fn, timeout: float = _READ_TIMEOUT, what: str = ""):
    """在守护线程里执行 read_fn(通常是 rs.next() 读循环), 超时抛 BaostockReadTimeout。"""
    box = {}

    def _run():
        try:
            box["result"] = read_fn()
        except Exception as e:  # noqa: BLE001 - 回抛给调用方
            box["exc"] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise BaostockReadTimeout(
            f"baostock 读数据挂起(>{timeout:.0f}s) 放弃本批{(' ' + what) if what else ''}"
        )
    if "exc" in box:
        raise box["exc"]
    return box["result"]


def _get_session():
    """惰性登录 baostock, 复用会话。失败返回 None。"""
    global _session
    if _circuit_open():
        return None
    if _session is None:
        with _session_lock:
            if _session is None:
                try:
                    import baostock as bs
                    lg = bs.login()
                    if lg.error_code != "0":
                        logger.warning(
                            "baostock 登录失败: %s %s", lg.error_code, lg.error_msg
                        )
                        return None
                    _session = bs
                except Exception as e:
                    logger.warning("baostock 初始化失败: %s", e)
                    return None
    return _session


def _reset_session():
    """重置会话 —— **显式关闭旧 socket**，下次调用重新登录。

    ⚠ 为什么必须显式 close，不能只把 `_session = None`：
      `socketutil.send_msg()` 出错时**已 recv 的部分被丢掉、未 recv 的仍留在内核 socket
      缓冲区**（它的 `except` 吞掉异常且不 return）。只有**旧 socket 被关闭/销毁**时
      那些残留字节才被丢弃。
      实测（2026-09-19）：无其它引用时重新 `login()` 会让旧 socket 对象被回收（fd 关闭）
      ⇒ 残留丢弃 ✓ —— 但**依赖 GC 时机是脆的**，显式关更确定。
    """
    global _session
    with _session_lock:
        _session = None
        try:
            import baostock.common.context as _ctx
            _s = getattr(_ctx, "default_socket", None)
            if _s is not None:
                _s.close()
                _ctx.default_socket = None
        except Exception:  # noqa: BLE001 - 关不掉也不能让重置本身抛
            pass
    _record_failure()


# ═══ 响应错位防护（2026-09-19）════════════════════════════════════════════════
# 根因（已离线复现：scripts/_probe_qfq_crosscode_rootcause.py → RESULT: REPRODUCED）：
#   `socketutil.send_msg()` 的协议**没有任何请求↔响应配对字段**，唯一读完判据是
#   「累积缓冲区尾部 == b"<![CDATA[]]>\n"」；而 `recv()` 抛异常时它的 `except`
#   **吞掉异常、也不 return** ⇒ **已 recv 的部分丢弃、未 recv 的仍滞留在内核缓冲区**。
#   下一个请求于是把**上一条响应的残留**当成自己的响应读走 ⇒ **请求 B 拿到响应 A**。
#   写库时 `code` 取循环变量、数据取 `df` ⇒「000668 的 (code,date) 键 + 000665 的整行值」。
#
# 两道防线，缺一不可：
#   ① **请求前**：socket 缓冲区**不该有待读字节**（有 ⇒ 上一次没读完 ⇒ 已经错位）
#      —— 与查询类型无关，**连没有 code 字段的宏观查询也覆盖**；
#   ② **请求后**：带 code 的查询校验 `rs.code` 与请求一致（`history.py` 里
#      `data.code = body_arr[7]` 确实带回了真实代码，只是此前**从没人校验**）。

def _socket_pending() -> bool:
    """`context.default_socket` 里是否有**待读字节**。True = 已被上一次响应污染。"""
    try:
        import select
        import baostock.common.context as _ctx
        s = getattr(_ctx, "default_socket", None)
        if s is None:
            return False
        r, _, _ = select.select([s], [], [], 0)
        return bool(r)
    except Exception:  # noqa: BLE001 - 探测失败不阻断正常流程（宁可漏一次，不要误杀）
        return False


def _ensure_clean_socket() -> None:
    """请求**前**：缓冲区有待读字节 ⇒ 上一次响应没读完 ⇒ 已错位 ⇒ 先重置。

    为什么放在请求前而不是响应后：错位的**代价**发生在下一个请求读走残留的那一刻；
    在那一刻之前把它清掉，等于没发生过。
    """
    if _socket_pending():
        logger.warning("baostock socket 缓冲区有残留字节（上一条响应未读完）"
                       "⇒ 重置会话，避免「请求 B 拿到响应 A」的跨代码污染")
        _reset_session()


def _guard_response(rs, expected_code: str | None = None) -> bool:
    """响应归属校验。True = 可用；False = 必须丢弃（调用方按失败处理）。

    `expected_code` 传 `_market_symbol(code)`（形如 `sz.000665`）；该查询类型不带
    `code` 字段时（宏观查询）传 None ⇒ 只能靠 `_ensure_clean_socket()` 兜底。
    """
    try:
        if getattr(rs, "error_code", "0") != "0":
            return False
        if expected_code is None:
            return True
        got = getattr(rs, "code", None)
        if got is None:
            return True                      # 该响应不带 code ⇒ 只能靠防线 ①
        if str(got) != str(expected_code):
            logger.warning(
                "baostock 响应错位：请求 %s 却收到 %s 的响应 ⇒ 丢弃 + 重置会话",
                expected_code, got)
            _record_failure()
            _reset_session()
            return False
        return True
    except Exception:  # noqa: BLE001
        return False



def _market_symbol(code: str) -> str:
    """股票代码 → baostock 代码 (sh./sz. 前缀)。5/6/9 沪市, 其余深市。

    ## ⛔ 北交所（4/8 开头）：响亮失败，⛔ 不许默认成 `sz.`

    ⚠ 2026-09-27 实测：`stock_daily` 全部 **7403** 个代码里，**4/8 开头的 = 0 个**
    ⇒ 本仓宇宙**不含**北交所。⚠ 但原实现是 `else "sz"` ⇒ 对 `830799` 会**静默返回
    `sz.830799`** —— ⭐ 那是**一个错误的交易所**，比「查不到」更坏（**查到别家的数据**）。
    ⇒ 这里改成**抛异常**：今天不改变任何行为（没有 4/8 代码），
    而**万一将来出现**，它会**当场响亮失败**，⛔ 不会把「北交所」当成「深市」用。
    ⚠ 若 baostock 真支持 `bj.`，先核实再回来加分支 —— ⛔ 别在这里猜。

    判据：`tests/test_baostock_market_symbol_guard.py`（含一条对**真实宇宙**的普查 +
    一条「给定 4/8 ⇒ 必须抛，⛔ 不是返回 sz.」的双向断言）。
    """
    c = str(code).strip()
    # ⚠⚠ 2026-09-27 修（**我自己当天那笔的漏洞，被新闸当场抓住**）：
    #   `c[:1] in ("4","8")` **漏了 `92` 段**，而 `92` **是北交所**
    #   （⭐ 本仓权威判据 = `src/agent/attribution.py:131-132` 逐字
    #    「北交所: 8xxxxx(**83/87/88/92**) 或 4xxxxx(43)」· `code[0] in ("4","8") or code[:2] == "92"`）。
    #   ⛔ 后果：`920001` 会走到下面 `9 ⇒ "sh"` 那支 ⇒ **`sh.920001`** —— 又一个错交易所。
    #   ⭐ 判据：`tests/test_exchange_prefix_census.py::test_baostock_fails_loudly_on_beijing`
    #     （它喂 `("830799","430047","920001")` ⇒ 三个都必须抛）。
    if c[:1] in ("4", "8") or c[:2] == "92":
        raise ValueError(
            "⛔ %r 是北交所（4/8 开头 或 92 段），而 baostock 的交易所前缀未定义 —— "
            "本仓实测宇宙里一个都没有；⛔ 不许默认成 sz./sh.（那会查到别家的数据）。"
            "若真需要，先核实 baostock 是否支持 bj. 再回来加分支。" % (code,))
    prefix = "sh" if c[:1] in ("5", "6", "9") else "sz"
    return prefix + "." + c


def _to_ymd(s: str) -> str:
    """'YYYYMMDD' 或 'YYYY-MM-DD' → 'YYYY-MM-DD' (baostock 参数格式)。"""
    s = str(s).replace("-", "")
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def _query(bs, code: str, start_date: str, end_date: str, adjustflag: str = "3") -> pd.DataFrame:
    sym = _market_symbol(code)
    _ensure_clean_socket()          # 防线①：请求前缓冲区必须是干净的
    # ★ 2026-09-22：查询阶段也要 wall-clock 兜底（原先只有 `rs.next()` 那段有）。
    #   `_read_guarded` 超时抛 `BaostockReadTimeout`（TimeoutError 子类）⇒ 走 get_stock_daily
    #   既有的 `except Exception` → `_reset_session()` → 重试一次，**不新增错误路径**。
    rs = _read_guarded(
        lambda: bs.query_history_k_data_plus(
            sym,
            _FIELDS,
            start_date=_to_ymd(start_date),
            end_date=_to_ymd(end_date),
            frequency="d",
            adjustflag=adjustflag,  # 3不复权(与Sina一致)/2前复权/1后复权
        ),
        timeout=_QUERY_TIMEOUT,
        what=f"query {sym}",
    )
    if not _guard_response(rs, sym):     # 防线②：响应必须属于本次请求
        _log_failure("daily_query", getattr(rs, "error_code", "?"),
                     "baostock 查询失败或错位 %s: %s %s", code,
                     getattr(rs, "error_code", "?"), getattr(rs, "error_msg", ""))
        _record_failure()  # 网络错误计入熔断, 防 baostock 宕机/封禁时批量回补连打上千次
        return _empty(_ST_ERROR)          # ⭐ 失败 ⇒ 打标记（⛔ 对既有调用方零行为变化）

    def _read_rows():
        out = []
        while rs.next():
            f = rs.get_row_data()
            # f: date,open,high,low,close,preclose,volume,amount,pctChg,turn,tradestatus
            try:
                if len(f) >= 11 and f[10] == "0":
                    continue  # tradestatus=0 停牌, 无有效成交, 跳过
                d = str(f[0]).replace("-", "")
                if not d or len(d) != 8:
                    continue
                close = float(f[4])
                if close <= 0:
                    continue
                out.append({
                    "date": d,
                    "open": float(f[1]),
                    "high": float(f[2]),
                    "low": float(f[3]),
                    "close": close,
                    "volume": float(f[6]),
                    "amount": float(f[7]),
                    "change_pct": round(float(f[8]), 2),       # pctChg 涨跌幅%
                    "turnover": round(float(f[9] or 0) / 100, 4),  # turn 换手率% → 分数(0.1023=10.23%)
                    "pre_close": float(f[5]),
                })
            except (ValueError, TypeError, IndexError):
                continue
        return out

    rows = _read_guarded(_read_rows, what=f"{code}[{start_date}~{end_date}]")
    # 完整读成功才算成功(读挂起时由调用方记失败); 若先 _record_success 再读, 挂起时
    # 计数器会在 0↔1 抖动, 熔断器永不打开。
    _record_success()

    if not rows:
        return _empty(_ST_NO_DATA)        # ⭐ 成功但 0 行：该品种无数据（⛔ 不是故障）
    return pd.DataFrame(rows)


def get_all_stocks(day: str = "") -> list[dict]:
    """查询 baostock 全市场证券列表（股票/ETF/指数，含 tradeStatus）。

    用于每日股票宇宙同步：单次调用返回全市场当前列表，
    与 stocks 表对比即可发现新上市 / 退市 / 僵尸代码。

    Args:
        day: "YYYYMMDD" 或 "YYYY-MM-DD"。空串 = 最新可用日（baostock 默认）。
            注意: 盘后/次日凌晨当天数据可能尚未入库, 传当天返回空时调用方应回退空串。

    Returns:
        list[dict]，每项 {"code": "600519", "market": "sh", "trade_status": "1", "name": "贵州茅台"}。
        失败返回 []（空列表）。
    """
    if not day:
        return []  # 空日期会让 baostock 挂起，直接返回空
    bs = _get_session()
    if bs is None:
        return []
    # query_all_stock 全量流式返回 ~7000 行, 30s 全局超时会截断只返回前几千行
    # (2026-08-20 实测: 截断成 3790 行 → 误标 3046 只退市)。临时放宽到 120s;
    # 单股 get_stock_daily 仍用 30s 防挂起。finally 恢复原超时。
    old_timeout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(120)
    try:
        _ensure_clean_socket()      # 防线①：错位会让本接口返回**错日的全市场列表** ⇒ 最危险
        rs = bs.query_all_stock(day=_to_ymd(day))
        # 该响应不带单一 code（它一次返回全市场）⇒ 只能靠防线①；这里仍走统一校验以覆盖 error_code
        if not _guard_response(rs):
            _log_failure("all_stock_query", getattr(rs, "error_code", "?"),
                         "baostock query_all_stock error: %s %s",
                         getattr(rs, "error_code", "?"), getattr(rs, "error_msg", ""))
            return []
        _record_success()
        out = []
        while rs.next():
            f = rs.get_row_data()
            if len(f) < 3 or "." not in f[0]:
                continue
            mkt, code = f[0].split(".", 1)
            out.append({"code": code, "market": mkt, "trade_status": f[1], "name": f[2]})
        return out
    except Exception as e:
        _log_failure("all_stock", type(e).__name__, "baostock query_all_stock 失败: %s", e)
        _reset_session()
        return []
    finally:
        socket.setdefaulttimeout(old_timeout)


def get_stock_basic(code: str) -> dict | None:
    """查询单只证券基本信息（ipoDate/outDate/type/status）。

    用于给新代码补 list_date、给退市代码补 outDate。

    Args:
        code: 6 位股票/ETF 代码。

    Returns:
        {"name", "ipo_date", "out_date", "type", "status"}；失败返回 None。
    """
    bs = _get_session()
    if bs is None:
        return None
    sym = _market_symbol(code)
    try:
        _ensure_clean_socket()      # 防线①
        rs = bs.query_stock_basic(code=sym)
    except Exception as e:
        _log_failure("stock_basic", type(e).__name__,
                     "baostock query_stock_basic 失败 %s: %s", code, e)
        _reset_session()
        return None
    if not _guard_response(rs, sym):   # 防线②
        return None
    while rs.next():
        f = rs.get_row_data()
        # f: code, code_name, ipoDate, outDate, type, status
        if len(f) >= 6:
            return {
                "name": f[1],
                "ipo_date": f[2] if f[2] else None,
                "out_date": f[3] if f[3] else None,
                "type": f[4],
                "status": f[5],
            }
    return None


def get_stock_daily(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """获取日线数据 (baostock 兜底), 返回 Sina 兼容 daily_cols 格式。

    Args:
        code: 股票/ETF 代码, 如 "000962"、"600519"、"159003"。
        start_date / end_date: "YYYYMMDD" 或 "YYYY-MM-DD"。

    Returns:
        DataFrame, 列: date/open/high/low/close/volume/amount/change_pct/turnover。
        失败返回空 DataFrame。
    """
    code = str(code).strip()
    bs = _get_session()
    if bs is None:
        return pd.DataFrame(columns=_DAILY_COLS)

    try:
        df = _query(bs, code, start_date, end_date)
        if not df.empty:
            return df
        # 查询成功但无数据(停牌/退市), 不是连接问题, 直接返回空, 不重置会话
        return pd.DataFrame(columns=_DAILY_COLS)
    except Exception as e:
        _log_failure("daily", type(e).__name__, "baostock 日线获取失败 %s: %s", code, e)

    # 连接可能失效(异常), 重置会话并重试一次
    _reset_session()
    bs = _get_session()
    if bs is None:
        return pd.DataFrame(columns=_DAILY_COLS)
    try:
        return _query(bs, code, start_date, end_date)
    except Exception as e:
        _log_failure("daily_retry", type(e).__name__, "baostock 日线重试失败 %s: %s", code, e)
        return pd.DataFrame(columns=_DAILY_COLS)


# Baostock 分钟线字段 (无估值字段, 无指数; volume/amount 为每根增量)
_MINUTE_COLS = ["day", "open", "high", "low", "close", "volume", "amount"]


def get_minute_history(code: str, start_date: str, end_date: str,
                       frequency: str = "5", adjustflag: str = "2",
                       chunk_days: int = 30) -> pd.DataFrame:
    """获取历史分钟线 (5/15/30/60 分钟), 用于分钟模型训练数据回补。

    与 akshare stock_zh_a_minute 语义对齐: day=YYYY-MM-DD HH:MM:SS,
    volume/amount 为每根增量(非累计)。前复权(adjustflag=2)修正跨除权除息假涨跌。

    ⚠️ baostock 指数无分钟线, 仅股票支持; 频率: 5/15/30/60 (d/w/m 走日线路径)。
    分块查询: 单次大区间(如 365 天≈1.2 万 bar)会触发 baostock 10002007 网络接收错误
    /socket 超时(30s), 按 chunk_days(默认30天≈1000 bar)分块串行拼接, 每块失败重试一次。
    串行调用, 禁并发(见模块顶部约束)。

    Returns:
        DataFrame: day/open/high/low/close/volume/amount; 失败/无数据返回空 DataFrame。
    """
    code = str(code).strip()
    bs = _get_session()
    if bs is None:
        return pd.DataFrame(columns=_MINUTE_COLS)
    sym = _market_symbol(code)
    fields = "date,time,open,high,low,close,volume,amount"

    def _parse_chunk(rs) -> list[dict]:
        out = []
        while rs.next():
            f = rs.get_row_data()
            # f: date,time,open,high,low,close,volume,amount
            # time 字段实测 = YYYYMMDDHHMMSSsss (17位, 含毫秒), 如 20260804093500000
            # → 取前14位 = 日期+时分秒; date 字段(f[0])与之一致, 冗余不单独解析。
            try:
                t = str(f[1]).strip()
                if len(t) < 14 or not t.isdigit():
                    continue
                close = float(f[5])
                if close <= 0:
                    continue
                out.append({
                    "day": f"{t[:4]}-{t[4:6]}-{t[6:8]} {t[8:10]}:{t[10:12]}:{t[12:14]}",
                    "open": float(f[2]), "high": float(f[3]),
                    "low": float(f[4]), "close": close,
                    "volume": float(f[6]), "amount": float(f[7]),
                })
            except (ValueError, TypeError, IndexError):
                continue
        return out

    def _query_chunk(seg_s: str, seg_e: str) -> list[dict] | None:
        """查询一个分块, 失败重试一次; 返回 None 表示该块最终失败。"""
        nonlocal bs
        for attempt in range(2):
            try:
                _ensure_clean_socket()      # 防线①
                rs = bs.query_history_k_data_plus(
                    sym, fields, start_date=seg_s, end_date=seg_e,
                    frequency=frequency, adjustflag=adjustflag)
                if _guard_response(rs, sym):     # 防线②
                    _record_success()
                    return _parse_chunk(rs)
                _log_failure("minute_query", getattr(rs, "error_code", "?"),
                             "baostock 分钟查询失败或错位 %s [%s~%s]: %s %s",
                             code, seg_s, seg_e, getattr(rs, "error_code", "?"),
                             getattr(rs, "error_msg", ""))
            except Exception as e:
                _log_failure("minute", type(e).__name__,
                             "baostock 分钟获取异常 %s [%s~%s]: %s",
                             code, seg_s, seg_e, e)
            # 连接可能失效, 重置会话重试
            _reset_session()
            bs = _get_session()
            if bs is None:
                return None
        return None

    start_d = datetime.strptime(_to_ymd(start_date), "%Y-%m-%d")
    end_d = datetime.strptime(_to_ymd(end_date), "%Y-%m-%d")
    all_rows = []
    cur = start_d
    while cur <= end_d:
        seg_end = min(cur + timedelta(days=chunk_days - 1), end_d)
        seg_s = cur.strftime("%Y-%m-%d")
        seg_e = seg_end.strftime("%Y-%m-%d")
        chunk_rows = _query_chunk(seg_s, seg_e)
        if chunk_rows:
            all_rows.extend(chunk_rows)
        cur = seg_end + timedelta(days=1)

    if not all_rows:
        return pd.DataFrame(columns=_MINUTE_COLS)
    return pd.DataFrame(all_rows, columns=_MINUTE_COLS)


def get_qfq_daily(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """前复权日线 (adjustflag=2), 用于 ML 训练修正跨除权除息的假涨跌。

    前复权保证 close 序列连续, pct_change 计算收益不再被除权除息污染
    (修复 compute_daily_factors / FeatureEngineer 的 ret_* 收益假信号)。

    Returns:
        DataFrame 列同 get_stock_daily (date/open/high/low/close/volume/amount/
        change_pct/turnover)。

    Raises:
        BaostockQueryError: **查询失败**（会话不可用 / error_code!=0 / 响应错位 / 读超时）。

    ⭐⭐ **契约（2026-09-28 改，⚠ 与旧版不同）**：本函数此后「**不抛 = 成功**」。
        · 失败 ⇒ **抛** `BaostockQueryError` ⇒ 调用方**重试**
        · 成功但该品种没数据 ⇒ **返回空 DataFrame**（`df.empty is True`）⇒ 调用方**⛔ 别重试**
    ⚠ 旧版对两种情况都「返回空 DataFrame」⇒ 调用方分不出来 ⇒
      把「该品种无数据」当网络失败重试，实测每只白烧 **32.4s**（单次调用只需 1.2s）。
    """
    code = str(code).strip()
    bs = _get_session()
    if bs is None:
        # ⚠ 会话拿不到（熔断开着 / 登录失败）⇒ 这**是**失败，⛔ 不是「该品种无数据」 ⇒ 抛
        raise BaostockQueryError("baostock 会话不可用（熔断或登录失败）: %s" % code)
    try:
        df = _query(bs, code, start_date, end_date, adjustflag="2")
    except BaostockQueryError:
        raise
    except Exception as e:
        _log_failure("qfq_daily", type(e).__name__, "baostock 前复权日线失败 %s: %s", code, e)
        # ⚠⚠ 2026-09-28 补：**原先这里只有 `_record_failure()`，没有 `_reset_session()`** ——
        #   那是本文件**唯一**漏掉这一步的网络失败路径（其余 5 处 :443/:470/:514/:597/:696 都有，
        #   且 `:339` 逐字写着既有形状是「`except Exception` → `_reset_session()` → 重试一次」）。
        #   ⇒ 实测后果（2026-09-28 夜，`backfill_qfq_daily.py` pid 10996）：错位的 socket
        #     **永远不被清理** ⇒ 冷却 600s 过后必然再失败 ⇒ 熔断反复跳闸 = **活锁**：
        #     `stock_daily_qfq` 17 分钟零增量（三次采样全 2238）；py-spy 显示它 `idle` 在
        #     `_fill:186` 的 `time.sleep` 上；而**同一函数在新进程里成功率 90~100%**、
        #     baostock 本身 login 0.8s 查询 0.1s 健康 ⇒ 排除「源挂了」与「code 列表坏」。
        #   ⭐ `_reset_session()` 内部**已经**调 `_record_failure()`（见它函数尾），
        #     所以这里**替换**而非追加，与 :443 等处的形状逐字一致 ⇒ 不新增错误路径。
        _reset_session()
        raise BaostockQueryError("baostock 前复权日线异常 %s: %s: %s"
                                 % (code, type(e).__name__, e)) from e
    # ⭐⭐ 契约（2026-09-28）：**这里之后「不抛 = 成功」**
    #   · `_query` 标了 `_ST_ERROR` ⇒ **失败 ⇒ 抛异常**（调用方据此重试）
    #   · `_query` 标了 `_ST_NO_DATA` ⇒ **成功但 0 行 ⇒ 如实返空 df**（⛔ 调用方别重试）
    #   ⚠ 为什么要这样分：实测某只 LOF 单次调用 **1.2s**，而回补任务为它烧了 **32.4s**
    #     （3 次重试 + 5/10/15 退避）⇒ 差别就是「成功但 0 行」被当成了失败。
    if df.attrs.get(_ATTR_STATUS) == _ST_ERROR:
        _log_failure("qfq_daily", "guard",
                     "baostock 前复权日线查询失败 %s（error_code!=0 / 响应错位 / 读超时）", code)
        raise BaostockQueryError("baostock 查询失败（非空数据问题）: %s" % code)
    if df.empty:
        # ⭐ 可见但不刷屏（`_log_failure` 自带去重）⇒「不许静默降级」
        _log_failure("qfq_daily", _ST_NO_DATA,
                     "baostock 该品种无前复权数据 %s（成功但 0 行，⛔ 不是故障）", code)
    return df


_VAL_FIELDS = "date,close,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"


def get_valuation_history(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """日线估值序列 (peTTM/pbMRQ/psTTM/pcfNcfTTM/isST), 作 Tencent 估值交叉验证。

    仅日/周/月线有估值字段, 分钟线无。指数不提供估值字段。

    Returns:
        DataFrame: date/close/pe_ttm/pb/ps_ttm/pcf_ncf/is_st; 失败返回空。
    """
    code = str(code).strip()
    bs = _get_session()
    if bs is None:
        return pd.DataFrame()
    sym = _market_symbol(code)
    try:
        _ensure_clean_socket()          # 防线①
        rs = bs.query_history_k_data_plus(
            sym, _VAL_FIELDS,
            start_date=_to_ymd(start_date), end_date=_to_ymd(end_date),
            frequency="d", adjustflag="3")
        if not _guard_response(rs, sym):     # 防线②
            _log_failure("valuation_query", getattr(rs, "error_code", "?"),
                         "baostock 估值查询失败或错位 %s: %s %s", code,
                         getattr(rs, "error_code", "?"), getattr(rs, "error_msg", ""))
            return pd.DataFrame()
        rows = []
        while rs.next():
            f = rs.get_row_data()
            # f: date,close,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST
            try:
                d = str(f[0]).replace("-", "")
                if len(d) != 8:
                    continue

                def _f(v):
                    return float(v) if v not in ("", None) else 0.0

                rows.append({
                    "date": d,
                    "close": _f(f[1]),
                    "pe_ttm": _f(f[2]),
                    "pb": _f(f[3]),
                    "ps_ttm": _f(f[4]),
                    "pcf_ncf": _f(f[5]),
                    "is_st": int(f[6]) if f[6] not in ("", None) else 0,
                })
            except (ValueError, TypeError, IndexError):
                continue
        return pd.DataFrame(rows)
    except Exception as e:
        _log_failure("valuation", type(e).__name__, "baostock 估值获取失败 %s: %s", code, e)
        _reset_session()
        return pd.DataFrame()


# ══════════════════════════════════════════════════════════════════
# 宏观数据接口 (月频/日频, 免费稳定) — 补 regime 流动性-货币政策维度
# ══════════════════════════════════════════════════════════════════

def _stream_to_df(rs) -> pd.DataFrame:
    """流式结果集 → DataFrame (列名取 rs.fields)。"""
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())
    return pd.DataFrame(rows, columns=rs.fields) if rows else pd.DataFrame()


def _macro_query(query_fn, *args, **kwargs) -> pd.DataFrame:
    """通用宏观查询: 登录会话 → query_xxx → 流式 DataFrame。失败返回空。"""
    bs = _get_session()
    if bs is None:
        return pd.DataFrame()
    try:
        _ensure_clean_socket()   # 防线①：宏观响应**没有 code 字段** ⇒ 只能靠这一道
        rs = query_fn(bs, *args, **kwargs)
        if not _guard_response(rs):   # 这里只能覆盖 error_code（无 code 可校验）
            _log_failure("macro_query", getattr(rs, "error_code", "?"),
                         "baostock 宏观查询失败: %s %s",
                         getattr(rs, "error_code", "?"), getattr(rs, "error_msg", ""))
            return pd.DataFrame()
        return _stream_to_df(rs)
    except Exception as e:
        _log_failure("macro", type(e).__name__, "baostock 宏观查询异常: %s", e)
        return pd.DataFrame()


def get_money_supply(start: str = "2007-01", end: str = "") -> pd.DataFrame:
    """货币供应量月度 M0/M1/M2 (同比/环比)。参数格式 'YYYY-MM'。"""
    if not end:
        end = datetime.now().strftime("%Y-%m")
    return _macro_query(
        lambda bs: bs.query_money_supply_data_month(start_date=start, end_date=end))


def get_deposit_rate(start: str = "2010-01-01", end: str = "") -> pd.DataFrame:
    """存款利率 (日频, 有变动才新增)。"""
    if not end:
        end = datetime.now().strftime("%Y-%m-%d")
    return _macro_query(
        lambda bs: bs.query_deposit_rate_data(start_date=start, end_date=end))


def get_loan_rate(start: str = "2010-01-01", end: str = "") -> pd.DataFrame:
    """贷款利率 (日频)。"""
    if not end:
        end = datetime.now().strftime("%Y-%m-%d")
    return _macro_query(
        lambda bs: bs.query_loan_rate_data(start_date=start, end_date=end))


def get_required_reserve_ratio(start: str = "2010-01-01", end: str = "") -> pd.DataFrame:
    """存款准备金率 (日频)。"""
    if not end:
        end = datetime.now().strftime("%Y-%m-%d")
    return _macro_query(
        lambda bs: bs.query_required_reserve_ratio_data(start_date=start, end_date=end))
