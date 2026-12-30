# -*- coding: utf-8 -*-
"""mairui(麦蕊智数) `hslt/*` 池端点 —— dtgc(跌停池) / zbgc(炸板池) 两个采集器的**共享引擎**。

## 这个文件为什么存在（⛔ 不是把两份代码塞进一个文件）

`limitup_pool_dtgc` 与 `limitup_pool_zbgc` 是**同族端点**：同样的 URL 形状、同样的 1 请求/交易日、
同样的 500 次/天**共享**配额、同样的 404/空池语义、同样的 dm 前缀坑、同样的落库幂等。
⚠ 本仓为「同一个概念 N 个实现」付过代价（`src/utils/resource_lock.py` 的 docstring 记着 5 份手写锁
各写各的、`tests/test_no_new_handrolled_pid_locks.py` 至今用**计数闸**钉着那个数）
⇒ ⭐ 这里把**有风险的那部分**（配额闸 / 404 / dm 归一 / dry-run 惰性 / 锁）做成**一份**，
⛔ 两个端点模块里**不允许**再各写一份。

## ⚠ 一手核实 vs 未核（照实标，⛔ 不含糊）

| 事实 | 状态 |
|---|---|
| 端点形状 `https://api.mairuiapi.com/hslt/{pool}/{yyyy-MM-dd}/{lic}` 返回 **JSON 数组** | ✅ 一手（2026-10-01 本窗口 `dtgc/2026-09-30` `--probe` 实测：**HTTP 200, n=9**, 见采集器模块 docstring） |
| `dm` 源端**会带 `sh/sz` 前缀** | ✅ 一手（**不是**从文档抄的：实测 `limitup_pool_mairui.dm` 库里 2020-2024 全部 8 位带前缀、2025 混、2026 全 6 位 ⇒ 源端格式**跨年变过**，而兄弟采集器**原样存**了） |
| `lbt/fbt` 时间格式**跨年变过**（`'10:22:15'` 带冒号 / `'094945'` 不带） | ⚠ 来自 `docs/evidence-20260919-capped-sources.md` §4.1 的探针记录（本窗口实测 `2026-09-30` 的 `lbt='140731'` = 新格式）⇒ 故本引擎**两种都兼容**（归一成 `HHMMSS`），⛔ 不赌哪一种 |
| dtgc 字段名清单 | ✅ 一手（`--probe`：09-19 记录里的 14 个键**全中**，且**多出一个 `hy`**）⇒ ⭐ 这就是「字段表会腐烂」的现场，故落库按 `.get()` 取列 + **缺列/多列都出声**（见 `_report_diag`） |
| zbgc 字段名清单 | ⚠ **未核**（本窗口只探了 dtgc；配额按「1 次请求」的约定没多花）⇒ 故同样靠 `[核对]` 那行在真跑时现形，⛔ 不因字段猜错而崩、也⛔ 不静默 |

## 配额口径（⚠ 三件都别读大）

1. ⭐ **唯一记账通道 = `src/utils/source_quota.py`**（本仓自称的「单一事实源」），键名 `mairui`
   （⛔ 不在这里写死 500 —— 额度从 `source_quota.LIMITS["mairui"]` 取）。
2. ⚠ **账本是【下界】不是真值**（`source_quota` 自己的 docstring 就是这么写的）：旁路脚本（探针、
   一次性回补）不计入 ⇒ 事前闸放行**不等于**还有额度。
   ⚠ 且兄弟采集器 `limitup_pool_mairui.py` **不走** `source_quota`，它记在**私有**账本
   `logs/mairui_quota.json` 里 ⇒ ⭐ 两个账本记的是**不相交**的请求集 ⇒ 本引擎事前把**两者相加**
   （相加才是下界；`max` 会漏掉另一半）。⚠ **相加的失效方向**：哪天兄弟采集器也接上
   `source_quota`，这个和会**重复计** ztgc 那部分 ⇒ 会**偏保守**（某天少采一点、幂等可续），
   ⛔ 不是丢数据。该日两数相等时可从日志看出这件事。
3. ⚠ **账本文件没有跨进程锁**（`source_quota` 口径 2）⇒ 读-改-写可能互相覆盖
   ⇒ ⭐ 所以本引擎另用 `src/utils/resource_lock.py` 把**本仓的 mairui 采集者**串行化
   （⛔ **不是**手写 PID 锁 —— 那条路有计数闸 `tests/test_no_new_handrolled_pid_locks.py` 管着）。
   ⚠ 诚实边界：那把锁只串行化**走本引擎的**进程；兄弟采集器用的是**它自己**的锁
   (`logs/.mairui_ztgc.lock`) ⇒ 「dtgc 与 ztgc 并发」这条路**仍未被拦住**（迁移它不属本次范围）。
4. ⭐ **第三态（顺 `limitup_pool_mairui.py` 的 `C-1` 用户裁决）**：`source_quota` 账本
   **读不到/损坏** ⇒ ⛔ 既不 fail-open（按 0 计 ⇒ 烧穿）也不静默停，而是
   **不采集 + 告警 + `needs_human: True`**。⚠ 判据取**类别**：「读不到」与「今天真的是 0」
   **不能同值** ⇒ 文件**不存在** = 首次运行（合法 0，照采）；文件**在但读不出** = 第三态。

## 反爬口径（⛔ 别照抄东财那套）

mairui 是**每日配额型**（免费档 500/天，跨进程共享；429 **无 `Retry-After`** = 当日直接封死）
⇒ ⛔ **不做指数退避 / 不做抖动重试 / 不换 UA**（对配额型封禁无用，只会继续烧上限）。
⭐ 本引擎与兄弟采集器一致：**1 req/s 节流 + 非 404 的 HTTP 错即停 + 幂等可续**。
（「重试/退避」在这里的正确形态是**下一次运行**，不是同一个进程里重试 —— 因为 429 之后
当日不可能成功，而幂等续跑的代价是 0。）

## `--dry-run` 的**硬承诺**（本仓有过「dry-run 真写了库」的事故）

`update(..., dry_run=True)` ⇒ ① **不发任何 HTTP 请求** ② **不写库（连 `CREATE TABLE` 都不发）**
③ **不记配额** ④ **不写 known-empty** ⑤ **不拿锁（连锁文件都不建）**。
⚠ 它**也读**：交易日历 / 已采日期（只读连接）/ 两个配额账本 —— 只读不算写。
⭐ 保证的落点在 `update()` 本身的**早返回**上（⛔ 不靠 `main()` 里的 if），
且 `tests/test_mairui_pool_collectors.py` 用**同一套桩**跑「dry-run 零写入」+「非 dry-run 必写入」
**双向**证明（⛔ 防空满足）。

## 用法

    python -m src.data.market.limitup_pool_dtgc --dry-run --days 30   # 只出计划(⛔ 不发请求/不写库)
    python -m src.data.market.limitup_pool_dtgc --probe               # 1 次请求, 只报形状(⛔ 不写库)
    python -m src.data.market.limitup_pool_dtgc --limit 400           # 真回补(幂等续跑)

观察层 record-only, 不写账本/不 place_order(⛔ 与交易路径无任何耦合)。
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta

# ⚠ 先修 sys.path 再 import `src.*`：本模块既可能被 `-m` 拉起，也可能被直接 import
#   （`limit_board_ladder.py:44` 同款手法；⚠ 本仓踩过「脚本目录下 `No module named 'src'`」）。
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from src.utils.resource_lock import LOCK_DIR, resource_lock, window_lock_path  # noqa: E402
from src.utils import source_quota as sq  # noqa: E402

logger = logging.getLogger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
_ENDPOINT = "https://api.mairuiapi.com/hslt/{pool}/{date}/{lic}"

SOURCE = "mairui"                    # ⚠ 必须与 source_quota.LIMITS / data_source_registry 的键一致
QUOTA_FILE = os.path.join(_REPO, "logs", "mairui_quota.json")   # 兄弟采集器的**私有**账本(⛔ 只读)
_LOCK_RESOURCE = "mairui_quota"      # ⚠ 锁的窗口是**配额窗口(当日)**，见 `lock_path()`
_EMPTY_FILE_TMPL = os.path.join(_REPO, "logs", ".mairui_{pool}_empty.json")
_EMPTY_TTL_DAYS = 7                  # 与兄弟采集器一致: 只记 ≥7 天前的空日(近期可能是源还没发布)
THROTTLE_SEC = 1.0                   # ~1 req/s(天花板 500/天, 见模块 docstring)
DEFAULT_LIMIT = 400                  # 单批上限, 留 100 次安全余量(与兄弟采集器一致)
TIMEOUT_SEC = 20

# 环境变量文件：⚠ 只读**非空**值；⛔ 任何情况下都不打印值。
_ENV_CANDIDATES = (
    r"C:/Users/<USER>\finagent\.env",         # 兄弟采集器同款(硬编码绝对路径)
    os.path.join(_REPO, ".env"),
    os.path.join(_REPO, ".env.local"),       # ⚠ 2026-10-08：与 .env 逐字节相同的副本（ignored，⛔ 非「空壳态」）
    ".env",
)


@dataclass(frozen=True)
class PoolSpec:
    """一个池端点的**全部**端点差异（⛔ 引擎里不许再出现 dtgc/zbgc 的分支）。"""
    pool: str                                   # 'dtgc' / 'zbgc'
    table: str                                  # 目标表名
    label: str                                  # 中文名(只进日志)
    ddl: str                                    # 建表语句(显式写死, 便于人读)
    fields: tuple                               # ((列名, 类型), ...) 类型 ∈ {text,float,int,time}
    serves: str = ""                            # 服务的研究项(只进 docstring/日志)

    @property
    def columns(self) -> tuple:
        return tuple(n for n, _ in self.fields)


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


# ── 纯函数（无 IO）—— ⭐ 测试全部打在这里 ─────────────────────────────────────

def build_url(pool: str, date: str, lic: str) -> str:
    """端点 URL。⚠ 含凭据 ⇒ ⛔ 永远不要把它打印出来（要打印用 `redact_url`）。"""
    return _ENDPOINT.format(pool=pool, date=date, lic=lic)


def redact_url(pool: str, date: str) -> str:
    """**可以打印**的 URL 形状（licence 位固定为占位符，⛔ 不含任何凭据片段）。"""
    return _ENDPOINT.format(pool=pool, date=date, lic="<已隐藏>")


def redact(text: str, lic: str) -> str:
    """把文本里的凭据抹掉（网络异常/响应头都可能把 URL 带进 `str(e)`）。

    ⚠ 只替换**长度 ≥4** 的凭据：过短的串做全局替换会误伤正常文本。
    """
    s = str(text)
    if lic and len(lic) >= 4 and lic in s:
        s = s.replace(lic, "<已隐藏>")
    return s


def normalize_dm(raw) -> str | None:
    """`dm` 归一成**无前缀 6 位**（`stock_daily.code` 的格式）。

    ⚠ 为什么必须有（一手实测，2026-10-01）：mairui 的 `dm` **跨年变过格式** ——
    库里 `limitup_pool_mairui.dm` 2020-2024 全是 8 位带前缀（`sh600053`）、2025 混、2026 全 6 位。
    ⇒ 同一列两种格式 ⇒ `WHERE dm='600053'` 会**静默漏掉 2020-2024 的全部行**。
    本采集器**落库前一律归一**，⛔ 不重演那个坑（也⛔ 不去改兄弟的表 —— 不属本次范围）。

    容忍的形状：`600053` / `sh600053` / `SH600053` / `600053.SH`；其余原样返回（⛔ 不丢数据）。
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    head, _, tail = s.partition(".")
    if len(head) == 6 and head.isdigit() and tail.upper() in ("SH", "SZ", "BJ"):
        return head                                   # '600053.SH' → '600053'
    if len(s) == 8 and s[:2].isalpha() and s[2:].isdigit():
        return s[2:]                                  # 'sh600053' → '600053'
    return s


def normalize_hhmmss(raw) -> str | None:
    """封板时间归一成 `'HHMMSS'`（兄弟表 `fbt/lbt` 的格式）。

    ⚠ 源端**跨年在变**（`'10:22:15'` ↔ `'094945'`，见模块 docstring 的未核标记）：
    去分隔符 + 左侧补零到 6 位；**认不出的形状原样返回**（⛔ 不丢数据、⛔ 不伪造）。
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if not digits or len(digits) > 6:
        return s
    if any(ch not in "0123456789:." for ch in s):     # 含非时间字符 ⇒ 原样
        return s
    return digits.zfill(6)


def _f(v):
    """照抄兄弟采集器的 `_f`（NaN → None, ⛔ 不把 NaN 写进库）。"""
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _i(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    f = _f(v)
    if f is None:
        return None
    try:
        return int(f)
    except (OverflowError, ValueError):
        return None


def _t(v):
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _value(kind: str, name: str, raw):
    if name == "dm":
        return normalize_dm(raw)
    if kind == "time":
        return normalize_hhmmss(raw)
    if kind == "float":
        return _f(raw)
    if kind == "int":
        return _i(raw)
    return _t(raw)


def parse_payload(spec: PoolSpec, payload) -> tuple:
    """把端点返回的原始 payload 变成**可直接落库**的行 + 一份对账 `diag`。

    返回 `(rows, diag)`；`rows is None` 表示**不是数组**（调用方按「空/异常返回」处理，照兄弟采集器）。

    ⚠ 三条口径（都有测试）：
      ① 非 dict 元素 / `dm` 取不出的行 ⇒ **跳过并计数**（`dm` 是主键, ⛔ 不能 None 进库）；
      ② 同一 payload 内**重复 dm ⇒ 保留首次出现**并计数（确定性；跨批次的同键由 `INSERT OR REPLACE` 覆盖）；
      ③ 期望列缺失 / 多出未知键 ⇒ **出声**（字段表是抄来的, 会腐烂 —— 让它在日志里现形）。
    """
    if not isinstance(payload, list):
        return None, None
    exp = list(spec.columns)
    rows, seen = [], set()
    n_bad = n_dup = n_dmfix = n_timefix = n_dict = 0
    missing = {c: 0 for c in exp}
    extra = set()
    for item in payload:
        if not isinstance(item, dict):
            n_bad += 1
            continue
        n_dict += 1
        row = {}
        for name, kind in spec.fields:
            raw = item.get(name)
            if raw is None:
                missing[name] = missing.get(name, 0) + 1
            row[name] = _value(kind, name, raw)
        if not row.get("dm"):
            n_bad += 1
            continue
        if normalize_dm(item.get("dm")) != str(item.get("dm", "")).strip():
            n_dmfix += 1
        if any(kind == "time" and item.get(name) is not None
               and normalize_hhmmss(item.get(name)) != str(item.get(name)).strip()
               for name, kind in spec.fields):
            n_timefix += 1
        if row["dm"] in seen:
            n_dup += 1
            continue
        seen.add(row["dm"])
        rows.append(row)
        for k in item:
            if k not in exp:
                extra.add(k)
    diag = {
        "n_raw": len(payload),
        "n_rows": len(rows),
        "n_bad": n_bad,
        "n_dup": n_dup,
        "dm_normalized": n_dmfix,
        "time_normalized": n_timefix,
        # 「整列缺失」= **所有 dict 行**都没有这个键(或值为 null)。⚠ 分母取 dict 行数,
        # 不取 len(payload) —— 坏行(非 dict)根本没进字段循环, 拿它当分母会让整列缺失**永远不报**。
        "missing_cols": sorted(c for c, n in missing.items() if n_dict and n == n_dict),
        "extra_keys": sorted(extra),
        "all_null_cols": sorted(c for c in exp if rows and all(r.get(c) is None for r in rows)),
    }
    return rows, diag


def insert_sql(spec: PoolSpec) -> str:
    cols = ("trade_date",) + spec.columns + ("collected_at",)
    return "INSERT OR REPLACE INTO %s (%s) VALUES (%s)" % (
        spec.table, ", ".join(cols), ", ".join("?" * len(cols)))


# ── 配额（读两个账本；⛔ 不在这里写死额度）────────────────────────────────────

def _ledger_problem(path: str) -> str | None:
    """账本文件能否读成 JSON 对象。

    ⭐ 判据取**类别**：文件**不存在** ⇒ `None`（首次运行, 合法 0）；
    文件**在但读不出** ⇒ 返回原因（第三态, 见模块 docstring 口径 4）。
    """
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return None if isinstance(v, dict) else "顶层不是 JSON 对象"
    except Exception as e:                      # noqa: BLE001 - 任何读失败都要能被区分出来
        return "%s: %s" % (type(e).__name__, str(e)[:80])


def _private_ledger_used() -> int:
    """兄弟采集器私有账本里今日的次数（⛔ 只读, ⛔ 绝不写它）。读不到 = 0。"""
    try:
        with open(QUOTA_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return int(d.get(_today(), 0)) if isinstance(d, dict) else 0
    except Exception:
        return 0


def quota_state() -> dict:
    """今日 mairui 用量的**下界** + 额度（额度未知 ⇒ `limit=None`, ⛔ 不猜 0）。"""
    canonical = sq.used(SOURCE)
    private = _private_ledger_used()
    return {
        "limit": sq.LIMITS.get(SOURCE),
        "used": canonical + private,      # 两个账本记不相交的请求集 ⇒ 相加才是下界
        "canonical": canonical,           # 本引擎写的那个(source_quota)
        "private": private,               # 兄弟采集器的私有账本
        # ⚠ 取 `sq._QUOTA_FILE`（那个模块**实际**用的路径）而不是自己拼一条：
        #   拼一条会在「别人改了它的路径」时静默看错文件(而本仓的规矩是静默失败与正常不可区分)
        "canonical_ledger_problem": _ledger_problem(sq._QUOTA_FILE),
        "private_ledger_problem": _ledger_problem(QUOTA_FILE),
    }


def _bump_quota(n: int = 1) -> int:
    """每发出一次 HTTP 请求 +n（无论成败）。⚠ 记账失败**绝不阻断采集**。"""
    try:
        return sq.bump(SOURCE, n)
    except Exception as e:              # noqa: BLE001
        print(f"[配额] ⚠ 记账失败({type(e).__name__}) → 放行(可观测性不得阻断采集)", flush=True)
        return -1


def describe_quota(qs: dict) -> str:
    """一行配额读数（⚠ 明写「下界」与「相加」, ⛔ 别让人把账本当总量）。"""
    lim = "未知" if qs["limit"] is None else str(qs["limit"])
    s = ("配额账本今日已用 {used}/{lim}（下界=source_quota {canonical} + 兄弟私有 {private}；"
         "旁路脚本不计入）".format(used=qs["used"], lim=lim,
                                   canonical=qs["canonical"], private=qs["private"]))
    if qs["private_ledger_problem"]:
        s += "；⚠ 兄弟私有账本读不出(%s) ⇒ 那个 0 是**猜的**" % qs["private_ledger_problem"]
    return s


def lock_path(day: str | None = None) -> str:
    """锁文件路径。

    ⭐ 窗口取**当日**：mairui 的稀缺资源是**当天的 500 次配额**，与「补哪一天的数据」无关
    ⇒ 两条不同日期区间的回补**也会**互斥（有意为之：它们烧的是同一个池子）。
    """
    return window_lock_path(LOCK_DIR, _LOCK_RESOURCE, day or _today())


# ── known-empty（省配额；⛔ 与兄弟采集器的文件分开）───────────────────────────

def empty_file(pool: str) -> str:
    return _EMPTY_FILE_TMPL.format(pool=pool)


def known_empty(pool: str) -> set:
    """已确认「源端无数据」的日期集合。读不到 = 空集（只影响省不省配额）。"""
    try:
        with open(empty_file(pool), encoding="utf-8") as f:
            v = json.load(f)
        return set(v) if isinstance(v, list) else set()
    except Exception:
        return set()


def mark_empty(pool: str, d: str) -> bool:
    """记一个「源端无数据」的日期。**只对 ≥ `_EMPTY_TTL_DAYS` 天前的日期生效**。返回是否记了。

    ⚠ 与兄弟采集器的**一处有意差异**：它只记 404。本引擎**404 与「200+空数组」都记** ——
    两者都是源端在说「这天没有」，而空数组若不记，该日期**永远进不了 `done`**（表里没有行）
    ⇒ 默认增量模式会**每天重抓同一个老日期**、永远追不到最新一天（这就是
    `docs/evidence-20260919-capped-sources.md` D3 记的那条观察项）。
    ⚠ 代价（照实）：若某天源端**瞬态**返回空数组，这个日期会被记成「已知空」而不再重试
    ⇒ 补救 = 从 `logs/.mairui_<pool>_empty.json` 删掉该日期，或加 `--retry-known-empty` 重跑一次。
    """
    try:
        if d > (datetime.now() - timedelta(days=_EMPTY_TTL_DAYS)).strftime("%Y-%m-%d"):
            return False                     # 近期日期不记 —— 可能是源还没发布
        s = known_empty(pool)
        if d in s:
            return False
        s.add(d)
        os.makedirs(os.path.dirname(empty_file(pool)), exist_ok=True)
        with open(empty_file(pool), "w", encoding="utf-8") as f:
            json.dump(sorted(s), f, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


# ── DB（读路径一律只读；写路径只走 `_write`）─────────────────────────────────

def _ro_conn(db: str | None = None) -> sqlite3.Connection:
    """**只读**连接。

    ⚠ 两层：优先 `mode=ro`；打不开则普通连接 + `PRAGMA query_only=1`
    （SQLite 自己会在语句层拒绝任何写）⇒ 读路径**结构上**写不进去。
    """
    db = db or DB
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=30)
        con.execute("PRAGMA query_only=1")
        return con
    except Exception:
        con = sqlite3.connect(db, timeout=30)
        con.execute("PRAGMA query_only=1")
        return con


def _table_exists(con: sqlite3.Connection, table: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def _fetched_dates(spec: PoolSpec, db: str | None = None) -> set:
    """已采集的交易日集合（幂等: 跳过已采日期）。

    ⚠ **绝不建表**（dry-run 依赖这一点）：表不存在 ⇒ 空集, ⛔ 不发 DDL。
    """
    con = _ro_conn(db)
    try:
        if not _table_exists(con, spec.table):
            return set()
        rows = con.execute(
            "SELECT DISTINCT trade_date FROM %s WHERE trade_date IS NOT NULL" % spec.table
        ).fetchall()
        return {r[0] for r in rows}
    finally:
        con.close()


def _trading_days(start: str, end: str, db: str | None = None) -> list:
    """从 index_daily 拿真实交易日序列（避免对节假日做无效请求）。"""
    con = _ro_conn(db)
    try:
        rows = con.execute(
            "SELECT DISTINCT date FROM index_daily WHERE date BETWEEN ? AND ? ORDER BY date",
            (start, end)).fetchall()
    finally:
        con.close()
    return [r[0] for r in rows]


def _last_trading_day(db: str | None = None) -> str | None:
    con = _ro_conn(db)
    try:
        r = con.execute("SELECT MAX(date) FROM index_daily").fetchone()
        return r[0] if r else None
    finally:
        con.close()


def _add_missing_columns(conn, spec: PoolSpec) -> list[str]:
    """⭐ 给**已存在**的表补上 `spec` 新声明的列（⚠ 只**新增**，⛔ 不改/不删任何既有列）。

    ## 为什么必须有它（⚠ 2026-10-01 我差点造出一个静默的洞）

    `_write` 里那句 `conn.execute(spec.ddl)` 是 `CREATE TABLE **IF NOT EXISTS**`
    ⇒ ⭐ **表已经存在时它什么都不做** ⇒ 于是「我在 `spec` 里加了一列」这件事
    **对已存在的表【完全没有效果】**，⚠ 而 `insert_sql` 会把新列名写进 INSERT 的列清单里
    ⇒ ⛔ 那会直接炸 `no such column`（⚠ 还算好的），
    或者在那之前我就以为「补好了」而其实没有（⭐ 本仓最贵的那类：**报告成功但没做事**）。

    ⚠ 形状的取舍：SQLite 的 `ALTER TABLE` **只能加列/改名**，⛔ 不能删列、不能改类型
    ⇒ ⭐ 所以「加性演进」正好是它唯一支持的形态，与本函数的语义一致 ✓

    ⚠ **不做**的事（照实标）：⛔ 不回填旧行（新列在历史行上就是 NULL，补它要靠 `--refetch`）；
    ⛔ 不猜新列的默认值；⛔ 不加索引。

    返回**本次真正新增**的列名（⚠ 调用方把它报出来 —— 一次静默的 schema 变更不该存在）。
    """
    have = {r[1] for r in conn.execute("PRAGMA table_info(%s)" % spec.table)}
    if not have:
        return []                      # 表刚建好 ⇒ 列已齐(⛔ 不是「没列」)
    added = []
    for col in ("trade_date",) + spec.columns + ("collected_at",):
        if col in have:
            continue
        conn.execute("ALTER TABLE %s ADD COLUMN %s" % (spec.table, col))
        added.append(col)
    return added


def _write(spec: PoolSpec, date: str, rows: list, db: str | None = None) -> int:
    """落库。**幂等**：主键 `(trade_date, dm)` + `INSERT OR REPLACE`。

    ⚠ 为什么是 REPLACE 而不是 IGNORE（与兄弟采集器一致）：池快照可能被**重采**
    （盘中/盘后口径不同、或上一次拿到的是半截），REPLACE 让**后一次覆盖**前一次 ⇒ 可自愈；
    IGNORE 会让**首次**那次（哪怕残缺）永久胜出 ⇒ 那正是本仓怕的「半采静默落库」。
    ⛔ 都不做的一件事：删掉本批次里**没有出现**的旧行（同日期旧行的清理不在射程内）。
    """
    if not rows:
        return 0
    conn = sqlite3.connect(db or DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    now = datetime.now().isoformat()
    try:
        conn.execute(spec.ddl)
        _added = _add_missing_columns(conn, spec)
        if _added:
            # ⭐ schema 变更**必须出声**（⛔ 静默加列 = 下一个人看不见表变过）✓
            logger.info("表 %s 补列: %s（⚠ 历史行为 NULL ⇒ 要回填见 --refetch）",
                        spec.table, ", ".join(_added))
            print("[表] %s 补上缺失的列: %s（⚠ 历史行这些列为 NULL ⇒ 需要回填请用 --refetch）"
                  % (spec.table, ", ".join(_added)), flush=True)
        conn.executemany(
            insert_sql(spec),
            [tuple([date] + [r.get(c) for c in spec.columns] + [now]) for r in rows])
        conn.commit()
    finally:
        conn.close()
    return len(rows)


# ── 网络 ─────────────────────────────────────────────────────────────────────

class MissingLicence(RuntimeError):
    """⛔ 缺凭据。

    ⚠ 单独一个类型的原因：这样 `main()` 能**精确**接住它、给一句人话 + 一个可分辨的退出码，
    ⛔ 而不是甩一段 traceback（「缺 key」是本仓真实会发生的状态 —— 凭据文件被清扫/挪走时）。
    ⚠ 消息里**只出现键名**，⛔ 永远不出现值。
    """


def _load_lic() -> str:
    """读 licence。⚠⛔ **绝不打印它的值**（只按变量名/键名提）。

    ⚠ 与兄弟采集器的一处**有意差异**：它只读 `.env`；本引擎按顺序读
    `[硬编码 .env, <repo>/.env, <repo>/.env.local]` 并**取第一个非空值**。
    ⚠ **2026-10-08 现状订正**：这条「取第一个非空值」的链是为 `P11` 的
    「`.env` 空壳、真值搬 `.env.local`」留的兼容，而**那个设计当天即回退**（`994c8c8f`）
    ⇒ 今天两份**都**是 ignored + untracked 且内容相同；`⛔ 不会拿空值去请求` 这句
    在「取第一个非空值」这条规则下**仍然成立**（规则本身与空壳态无关）。
    """
    for p in _ENV_CANDIDATES:
        if not os.path.exists(p):
            continue
        try:
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if line.startswith("MAIRUI_LICENCE="):
                    v = line.split("=", 1)[1].strip()
                    if v:
                        return v
        except Exception:
            continue
    raise MissingLicence("缺少 MAIRUI_LICENCE(见 .env / .env.local 的**键名**, ⛔ 值不进日志)。")


def _fetch_date(spec: PoolSpec, date: str, lic: str):
    """拉一个交易日的池, 返回**原始** JSON（⛔ 不做形状判断, 交给 `parse_payload`）。

    失败一律**上抛**（HTTPError/URLError/...）：调用方按兄弟采集器的口径分类处理
    （404 = 该日无数据; 其余 HTTP 错 = 停）。⚠ 本函数⛔ 不打印 URL（含凭据）。
    """
    url = build_url(spec.pool, date, lic)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=TIMEOUT_SEC).read().decode("utf-8")
    return json.loads(raw)


# ── 计划 / 回补 ──────────────────────────────────────────────────────────────

def _start_of(start, days) -> str:
    """起点。⚠ 与兄弟采集器同款: `--days N` 用 **2×N 日历日** 兜住节假日（再与交易日历取交）。"""
    if start:
        return start
    if days:
        return (datetime.now() - timedelta(days=days * 2)).strftime("%Y-%m-%d")
    return "2020-01-01"       # 默认从最早起(用 done 集合过滤), 才能补中间缺口


def plan(spec: PoolSpec, *, start=None, end=None, days=None,
         limit: int = DEFAULT_LIMIT, retry_known_empty: bool = False,
         db: str | None = None, refetch: bool = False) -> dict:
    """**只读**算出「本次该采哪些日期」。⛔ 不建表/不写文件/不发请求。

    ⭐ `refetch=True`（2026-10-01 新增）：**已采日期也进候选** —— ⚠ 它是本引擎
    「幂等续跑」的**唯一例外**，用途只有一类：**字段表扩了列之后，把历史行补上那个新列**。

    ⚠⚠ 为什么默认 `False` 且**必须配 `--start`+`--end`**（见 `main` 的那道用法闸）：
    幂等跳过是这套采集器的**核心安全装置**（稳态 1 请求/交易日）；⚠ 而 `--refetch`
    **关掉的就是它** ⇒ 一旦能裸跑，`--refetch` 就等于「重烧整个历史配额」
    （实测：单池全量 ≈ 1,636 个交易日 ≈ **3.3 天配额**）⇒ ⭐ 故**没有区间就不许跑** ✓
    """
    if limit <= 0:
        raise ValueError(
            "limit=%r ⇒ 本批一个日期都不会采。⚠ 本参数**没有**「0=全量」的语义"
            "（本仓为此专门有个教训: 哨兵值不许原样传下去）⇒ ⛔ 不要用它表示「全部」。"
            % (limit,))
    end = end or (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    start_d = _start_of(start, days)
    done = _fetched_dates(spec, db)
    tdays = _trading_days(start_d, end, db)      # ⚠ 只查一次(这条查询在前面被调了两遍)
    cand = list(tdays) if refetch else [d for d in tdays if d not in done]
    skip = set() if retry_known_empty else known_empty(spec.pool)
    hit = [d for d in cand if d in skip]
    todo = [d for d in cand if d not in skip]
    return {
        "spec": spec, "start": start_d, "end": end, "limit": int(limit),
        "n_trading_days": len(tdays), "refetch": bool(refetch),
        "n_done": len(done), "candidates": cand, "skipped": hit, "todo": todo,
        "planned": todo[:int(limit)],
    }


def _print_dry_run(spec: PoolSpec, pl: dict, qs: dict) -> None:
    planned = pl["planned"]
    rng = "%s → %s" % (planned[0], planned[-1]) if planned else "（无）"
    print("[干跑] %s(%s) —— **只出计划**: ⛔ 不发请求 ⛔ 不写库(含 DDL) ⛔ 不记配额 ⛔ 不写空日表 ⛔ 不拿锁"
          % (spec.table, spec.label), flush=True)
    print("  [干跑] 区间 %s → %s | 交易日 %d | 已采 %d | 未采 %d | 已知空日跳过 %d"
          % (pl["start"], pl["end"], pl["n_trading_days"], pl["n_done"],
             len(pl["candidates"]), len(pl["skipped"])), flush=True)
    print("  [干跑] 本批(--limit %d)将请求 %d 个日期: %s"
          % (pl["limit"], len(planned), rng), flush=True)
    print("  [干跑] %s" % describe_quota(qs), flush=True)
    if qs["limit"] is not None and planned:
        # ⚠ 事前预算: 账本是**下界** ⇒ 这个「剩余」是**上界**, 仍可能 429(429 即停兜底)
        print("  [干跑] 事前后剩余上界 %d ⇒ 本批上限 min(--limit, 剩余) = %d"
              % (max(0, qs["limit"] - qs["used"]),
                 min(len(planned), max(0, qs["limit"] - qs["used"]))), flush=True)


def _report_diag(spec: PoolSpec, d: str, diag: dict) -> None:
    """把「字段表/形状」的异常**出声**（⛔ 不阻断：缺列只让该列为 NULL）。"""
    if diag["missing_cols"]:
        print("  [核对] ⚠ %s: 期望列**整列未出现** %s ⇒ 这些列会是 NULL。"
              "字段表是抄来的(见模块 docstring 的未核标记) ⇒ 若长期缺失请先核对端点形状"
              % (d, diag["missing_cols"]), flush=True)
    if diag["extra_keys"]:
        print("  [核对] ⚠ %s: 出现**未登记的键** %s（未落库 ⇒ 若有用请先扩字段表）"
              % (d, diag["extra_keys"]), flush=True)
    if diag["all_null_cols"]:
        print("  [核对] ⚠ %s: 这些列**整列全 NULL** %s（列在、这一天的值都是空 ⇒ "
              "若不该为空, 先查字段名是否已变）" % (d, diag["all_null_cols"]), flush=True)
    if diag["n_bad"] or diag["n_dup"] or diag["dm_normalized"] or diag["time_normalized"]:
        print("  [核对] %s: 原始 %d → 落库 %d | 坏行(dm取不出/非dict) %d | 同内重复dm %d | "
              "dm归一 %d | 时间归一 %d"
              % (d, diag["n_raw"], diag["n_rows"], diag["n_bad"], diag["n_dup"],
                 diag["dm_normalized"], diag["time_normalized"]), flush=True)


def update(spec: PoolSpec, start=None, end=None, limit: int = DEFAULT_LIMIT,
           days=None, dry_run: bool = False, retry_known_empty: bool = False,
           db: str | None = None, refetch: bool = False) -> dict:
    """回补一个池。默认增量续跑(补齐所有未采交易日, 每批 ≤ `limit`)。返回统计 dict。

    ⭐ `dry_run=True` ⇒ **在函数内部就早返回**（⛔ 不靠调用方自觉）：
    见模块 docstring「`--dry-run` 的硬承诺」。⚠ 也**不发请求**（要探形状请用 `probe()`）。

    ⚠ `refetch=True` ⇒ **连已采日期也重取**（用途：扩列后补历史）⇒ 见 `plan` 的 docstring ✓
    """
    pl = plan(spec, start=start, end=end, days=days, limit=limit,
              retry_known_empty=retry_known_empty, db=db, refetch=refetch)
    qs = quota_state()

    if dry_run:
        _print_dry_run(spec, pl, qs)
        planned = pl["planned"]
        return {"dry_run": True, "planned": len(planned), "candidates": len(pl["candidates"]),
                "skipped_known_empty": len(pl["skipped"]),
                "range": ("%s → %s" % (planned[0], planned[-1])) if planned else "",
                "quota_used_today": qs["used"], "wrote": 0, "requests": 0}

    if pl["skipped"]:
        print("[跳过] %d 个**已知源端无数据**的日期（省 %d 次配额；清单 %s）"
              % (len(pl["skipped"]), len(pl["skipped"]), empty_file(spec.pool)), flush=True)

    todo = pl["planned"]
    if qs["limit"] is not None:
        budget = qs["limit"] - qs["used"]
        if budget <= 0:
            print("[配额] 今日账本已到上限 %d → 不发起请求, 等次日重置(幂等可续)" % qs["limit"],
                  flush=True)
            return {"skipped": "quota_exhausted", "used": qs["used"]}
        if budget < len(todo):
            print("[配额] 今日剩余**上界** %d < 本批 %d ⇒ 本批只采 %d 个日期"
                  "（⚠ 账本是下界 ⇒ 仍可能 429; 429 即停, 幂等可续）"
                  % (budget, len(todo), budget), flush=True)
            todo = todo[:budget]

    if not todo:
        print("[完成] 无待采日期(已覆盖到最新或达到上限)。", flush=True)
        return {"fetched": 0, "rows": 0, "skipped_upto": pl["start"]}

    lic = _load_lic()
    total_rows = n_ok = n_empty = 0
    t0 = time.time()
    for i, d in enumerate(todo, 1):
        _bump_quota(1)          # 无论成败都算一次请求(429 那一次也占额度)
        try:
            payload = _fetch_date(spec, d, lic)
            if payload is None:
                print("  [空] %s: 非数组返回, 跳过" % d, flush=True)
                continue
            rows, diag = parse_payload(spec, payload)
            if diag is None:
                print("  [空] %s: 非数组返回, 跳过" % d, flush=True)
                continue
            _report_diag(spec, d, diag)
            if not rows:
                # ⚠ 200 + 空数组 = 源端说「这天没有」⇒ 记进「已知空」, 否则该日期永远进不了 done
                n_empty += 1
                marked = mark_empty(spec.pool, d)
                print("  [空池] %s: 0 行%s" % (d, "（已记『源端无数据』, 明天不再为它烧配额）"
                                              if marked else "（近期日期不记, 下次照常重试）"),
                      flush=True)
                continue
            n = _write(spec, d, rows, db)
            total_rows += n
            n_ok += 1
            if i % 25 == 0 or i == len(todo):
                print("  [%d/%d] %s: %d 行 | 累计 %d 行 | %.0fs"
                      % (i, len(todo), d, n, total_rows, time.time() - t0), flush=True)
            time.sleep(THROTTLE_SEC)   # ~1 次/s 节流(天花板=500 次/天, 见模块 docstring)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print("  [404] %s: 无数据(非交易日或该日无此类股), 继续" % d, flush=True)
                mark_empty(spec.pool, d)
            else:
                hdrs = redact(dict(e.headers) if e.headers else {}, lic)
                retry = e.headers.get("Retry-After") if e.headers else None
                print("  [HTTP %d] %s: %s, 停(可能限流/封禁)" % (e.code, d, e.reason), flush=True)
                print("    响应头: %s" % hdrs, flush=True)
                print("    分类: %s" % ("限流, Retry-After=%s" % retry if retry else
                      "无 Retry-After → 配额耗尽/封禁, 延后到次日配额重置, "
                      "⚠ 本采集器**不做退避重试**(配额型封禁重试只会继续烧上限)"), flush=True)
                break
        except Exception as e:      # noqa: BLE001
            print("  [失败] %s: %s, 停" % (d, redact(str(e), lic)[:100]), flush=True)
            break

    print("[完成] 成功 %d 日 / 空池 %d 日 / 累计 %d 行 / 耗时 %.0fs"
          % (n_ok, n_empty, total_rows, time.time() - t0), flush=True)
    return {"fetched": n_ok, "empty": n_empty, "rows": total_rows,
            "range": ("%s → %s" % (todo[0], todo[-1])) if todo else ""}


def probe(spec: PoolSpec, date: str | None = None) -> dict:
    """**单次请求**探形状（⛔ **绝不写库**）：n / 字段名 / dm 形状 / 与字段表的差异。

    ⚠ 它**消耗 1 次配额**（故照实记账 +1）；⛔ 不落任何行 ⇒ 可以随时安全地跑。
    """
    lic = _load_lic()
    d = date or _last_trading_day()
    if not d:
        print("[探针] 拿不到交易日(index_daily 空) ⇒ 请显式给 --probe-date", flush=True)
        return {"probe": "no_date"}
    qs = quota_state()
    if qs["limit"] is not None and qs["used"] >= qs["limit"]:
        print("[探针] 今日账本已到上限 %d → ⛔ 不发起请求(1 次也不发)" % qs["limit"], flush=True)
        return {"probe": "skipped", "reason": "quota_exhausted", "used": qs["used"]}
    print("[探针] %s（1 次请求, ⛔ 不写库）| %s" % (redact_url(spec.pool, d), describe_quota(qs)),
          flush=True)
    _bump_quota(1)
    try:
        payload = _fetch_date(spec, d, lic)
    except urllib.error.HTTPError as e:
        h = redact(dict(e.headers) if e.headers else {}, lic)
        print("  [HTTP %d] %s | 响应头 %s" % (e.code, e.reason, h), flush=True)
        return {"probe": "http_%d" % e.code, "date": d, "verified": False}
    except Exception as e:          # noqa: BLE001
        print("  [失败] %s" % redact(str(e), lic)[:200], flush=True)
        return {"probe": "error", "date": d, "verified": False,
                "error": type(e).__name__}
    if not isinstance(payload, list):
        print("  ⚠ 返回**不是数组**(type=%s) ⇒ 形状与假设不符" % type(payload).__name__, flush=True)
        return {"probe": "non_list", "date": d, "verified": False}
    keys = sorted(payload[0].keys()) if payload and isinstance(payload[0], dict) else []
    print("  n=%d | keys=%s" % (len(payload), keys), flush=True)
    if payload:
        print("  head=%s" % json.dumps(payload[0], ensure_ascii=False)[:240], flush=True)
        dms = [str(r.get("dm")) for r in payload[:5] if isinstance(r, dict)]
        print("  dm 样本=%s (归一后=%s)" % (dms, [normalize_dm(x) for x in dms]), flush=True)
    rows, diag = parse_payload(spec, payload)
    if diag:
        print("  [核对] 期望列整列未出现=%s | 未登记的键=%s | dm需归一=%d | 时间需归一=%d | 可落库 %d 行"
              % (diag["missing_cols"], diag["extra_keys"], diag["dm_normalized"],
                 diag["time_normalized"], len(rows or [])), flush=True)
    return {"probe": "ok", "date": d, "n": len(payload), "keys": keys, "verified": True,
            "missing_cols": (diag or {}).get("missing_cols", []),
            "extra_keys": (diag or {}).get("extra_keys", [])}


# ── CLI ──────────────────────────────────────────────────────────────────────

_USAGE = """用法:
    python -m src.data.market.{mod} [--days N | --start YYYY-MM-DD [--end YYYY-MM-DD]]
                                     [--limit 400] [--dry-run] [--probe [--probe-date D]]
                                     [--retry-known-empty]
                                     [--refetch --start D --end D  (⚠ 两参数必须有)]

  (无参数)            增量续跑: 补齐所有未采交易日(幂等, 每批 ≤ --limit)
  --days N            只回补最近 N 个交易日(2×N 日历日 ∩ 交易日历)
  --limit N           单批最多请求数(默认 400; ⛔ 0/负数 = 用法错误, 不是「全量」)
  --dry-run           **只出计划**: ⛔ 不发请求 ⛔ 不写库 ⛔ 不记配额 ⛔ 不拿锁
  --probe             1 次请求探端点形状(⛔ 不写库)
  --retry-known-empty 忽略「已知源端无数据」跳过表重跑一次
  --refetch           ⚠ **连已采日期也重取**（唯一用途 = 扩列后补历史行）
                      ⛔ 必须同时给 --start 与 --end（裸跑 = 重烧整个历史配额）

退出码: 0 = 跑完(含「跳过/第三态」这些**如实报出来的**结果) · 1 = 探针没探成
        · 2 = 用法错误 · 3 = 缺凭据(⛔ 未发出任何请求)
"""


def parse_args(args) -> dict:
    """手写解析（与兄弟采集器同款）。

    ⚠ **一处有意差异**：兄弟采集器**静默忽略**不认识的参数 ⇒ `--dryrun` 这种拼写错误会
    **变成一次真回补**（本仓已有「dry-run 真写了库」的事故）⇒ 本引擎对未知 `--*` **报错退出**。
    """
    kw, i = {}, 0
    need = {"--start": "start", "--end": "end", "--limit": "limit",
            "--days": "days", "--probe-date": "probe_date"}
    flag = {"--dry-run": "dry_run", "--probe": "probe", "--retry-known-empty": "retry_known_empty",
            "--refetch": "refetch"}
    while i < len(args):
        a = args[i]
        if a in need:
            if i + 1 >= len(args):
                raise ValueError("参数 %s 缺值" % a)
            kw[need[a]] = int(args[i + 1]) if a in ("--limit", "--days") else args[i + 1]
            i += 2
        elif a in flag:
            kw[flag[a]] = True
            i += 1
        elif a.startswith("-"):
            raise ValueError("未知参数 %r" % a)
        else:
            i += 1
    return kw


def _no_licence(e: Exception) -> int:
    """⛔ 缺凭据 ⇒ 一句人话 + 退出码 3（⛔ 不是 traceback；⚠ 此时**未发出任何请求**）。"""
    print("[凭据] ⛔ %s ⇒ 本次**不采集**（⛔ 未发出任何请求；"
          "请把**键名**补进 .env 或 .env.local）" % e, flush=True)
    print("[结果] {'skipped': 'no_licence', 'needs_human': True}", flush=True)
    return 3


def main(spec: PoolSpec, argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        kw = parse_args(args)
    except ValueError as e:
        print("[用法] ⛔ %s（⛔ 不猜、不静默忽略 —— 免得把拼错的 --dry-run 跑成真回补）" % e, flush=True)
        print(_USAGE.format(mod="limitup_pool_%s" % spec.pool), flush=True)
        return 2
    if kw.get("probe") and kw.get("dry_run"):
        print("[用法] ⛔ --probe 与 --dry-run 互斥：前者要发 1 次请求, 后者承诺不发请求。"
              "（本采集器不替你在两个相反的意图里选一个）", flush=True)
        return 2
    if "limit" in kw and kw["limit"] <= 0:
        print("[用法] ⛔ --limit %d 无意义：本批一个日期都不会采，且**没有**「0=全量」语义。"
              "（想全量就**不给** --limit，默认每批 %d 次、幂等续跑）" % (kw["limit"], DEFAULT_LIMIT),
              flush=True)
        return 2
    if "days" in kw and kw["days"] <= 0:
        print("[用法] ⛔ --days %d 无意义：本参数的语义是「最近 N 个交易日」（⛔ 0 不是「全部」，"
              "想从最早开始就**不给** --days）" % kw["days"], flush=True)
        return 2
    if kw.get("refetch") and not (kw.get("start") and kw.get("end")):
        # ⭐ 2026-10-01：`--refetch` 关掉的是「幂等跳过」这道核心安全装置
        #   ⇒ ⚠ 裸跑 = 重烧整个历史配额（单池全量 ≈ 3.3 天配额）⇒ ⭐ 故强制显式区间 ✓
        print("[用法] ⛔ --refetch 必须**同时**给 --start 与 --end：它关掉的是「跳过已采日期」"
              "这道核心安全装置（稳态靠它做到 1 请求/交易日）。\n"
              "       ⚠ 裸跑 --refetch 等于把整个历史重烧一遍（单池 ≈ 1,636 个交易日 ≈ 3.3 天配额，"
              "且 429 后当日不可续）⇒ 本引擎**不替你把意图放大成那样**。\n"
              "       用途只有一类：**字段表扩了列之后补历史行**。例：\n"
              "         --refetch --start 2026-08-03 --end 2026-09-30 --limit 60", flush=True)
        return 2

    if kw.get("dry_run"):
        # ⭐ 干跑: 连锁都不拿(拿锁要建锁文件 = 写)。只读日历/已采/账本。
        qs = quota_state()
        if qs["canonical_ledger_problem"]:
            print("[配额] ⚠ 账本读不出(%s) ⇒ 真跑会是**第三态**(不采集 + needs_human)；"
                  "本次是干跑, 故仍只出计划" % qs["canonical_ledger_problem"], flush=True)
        print("[干跑] %s(%s) 参数: %s" % (spec.table, spec.label, kw), flush=True)
        res = update(spec, start=kw.get("start"), end=kw.get("end"), days=kw.get("days"),
                     limit=kw.get("limit", DEFAULT_LIMIT), dry_run=True,
                     retry_known_empty=kw.get("retry_known_empty", False),
                     refetch=kw.get("refetch", False))
        print("[结果] %s" % res, flush=True)
        return 0

    if kw.get("probe"):
        with resource_lock(lock_path(), log=logger) as got:
            if not got:
                print("[锁] 已有另一路 mairui 采集在跑(同一配额窗口) → 本次跳过。"
                      "并发会双倍烧 500/天 配额, 且 429 后当日不可续。", flush=True)
                print("[结果] {'skipped': 'locked'}", flush=True)
                return 0
            try:
                res = probe(spec, kw.get("probe_date"))
            except MissingLicence as e:
                return _no_licence(e)
        print("[结果] %s" % res, flush=True)
        return 0 if res.get("probe") == "ok" else 1
    with resource_lock(lock_path(), log=logger) as got:
        if not got:
            print("[锁] 已有另一路 mairui 采集在跑(同一配额窗口) → 本次跳过。"
                  "并发会双倍烧 500/天 配额, 且 429 后当日不可续。", flush=True)
            print("[结果] {'skipped': 'locked'}", flush=True)
            return 0
        qs = quota_state()
        print("[开始] %s(%s) 参数 %s | %s"
              % (spec.table, spec.label, kw or "默认增量续跑", describe_quota(qs)), flush=True)
        if qs["canonical_ledger_problem"]:
            # ⭐ 第三态(兄弟采集器 `C-1` 的用户裁决同款): 读不到 ≠ 今天真的是 0
            print("[配额] ⚠⚠ 账本读不出(%s) ⇒ **第三态**：本次**不发出会消耗配额的请求**，"
                  "且**不静默停** —— 需要人工确认配额账本后重跑" % qs["canonical_ledger_problem"],
                  flush=True)
            print("[结果] {'skipped': 'quota_ledger_unreadable', 'needs_human': True}", flush=True)
            return 0
        try:
            res = update(spec, start=kw.get("start"), end=kw.get("end"), days=kw.get("days"),
                         limit=kw.get("limit", DEFAULT_LIMIT),
                         retry_known_empty=kw.get("retry_known_empty", False),
                         refetch=kw.get("refetch", False))
        except MissingLicence as e:
            return _no_licence(e)
    print("[结果] %s" % res, flush=True)
    print("[配额] 今日累计 %s（账本 %s；⚠ 下界, 旁路脚本不计入）"
          % (describe_quota(quota_state()), sq._QUOTA_FILE), flush=True)
    return 0
