# -*- coding: utf-8 -*-
"""itick 目录扩展抢拉（09-17 建）。

背景: itick 目录规模 **58,271 个标的**(forex 330 / indices 177 / crypto 238 / stock 57,526),
而系统只用 **9 个**(2 外汇 + 7 指数) → 严重低估。

约束(硬):
  - Free 套餐 **5 次/分**(实测再留余量 → 15s/次) + **limit 硬顶 10 根/请求**;
  - 翻历史必须单数 `kline` + `et` 向前翻页, **每页 1 次调用**;
  - ⇒ 吞吐 ≈ 3,000 根/小时 ≈ **144 个标的/天**(按每标的 ~500 根计)。

⚠⚠ 2026-09-23 订正：**本行原写「itick 不过期(免费档在订阅期内持续有效)」—— 已证伪。**
   **用户 09-19 告知到期**，token 实测 `HTTP 401 Invalid API key`，09-23 的 `itick_daily` 事件
   两批全败、0 条。⇒ 本脚本**已无法再拉数**（保留备查，不要再当"可跑的任务"）。
   ⚠ **用户裁决**：**接口等相关留着，不用管** ⇒ 代码与存量都保留，只是**不再期待它产出**。
   ⚠ **教训**：这条错声明在仓内**五处**同款，互相印证成"事实" ⇒
     见记忆 `work-style-verify-source-liveness`「**单向的规矩 = 半个规矩**」。

（以下为到期前的记录，保留作历史）
   到期前口径：Free 套餐 5 次/分 + limit 硬顶 10 根/请求；历史只能靠翻页拿（每日增量只回最新 10 根）。

优先级: indices(宏观 regime) → 外汇主要货币对 → crypto/其余; **stock 57,526 不拉**
(A 股本地已有全量, 且量级不可行)。

用法:
    python scripts/pull_itick_all.py --list               # 只看计划
    python scripts/pull_itick_all.py --product indices    # 只拉指数
    python scripts/pull_itick_all.py --product forex --top 60
    python scripts/pull_itick_all.py --resume             # 从库内已拉处续跑
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOG = os.path.join("scripts", "_pull_itick.log")
REGION = "GB"
KTYPE_DAY = 8
MAX_CALLS_PER_SYMBOL = 400          # 单标的页数上限(≈4000 根), 防单标的吃光配额

# 宏观价值排序: indices 先(全球 regime), 其内按 A 股相关性
_IDX_PRIORITY = ["JPN225", "GER30", "UK100", "FRA40", "AUS200", "HK50", "IND50",
                 "KOSPI", "TWII", "SG30", "US2000", "EU50", "ESP35", "ITA40",
                 "SWI20", "NLD25", "CHINA50", "DJIA", "NDX", "RUT"]
_FX_PRIORITY = ["EURUSD", "USDJPY", "GBPUSD", "USDCNH", "USDCNY", "AUDUSD",
                "USDCHF", "USDCAD", "NZDUSD", "EURJPY", "GBPJPY", "AUDJPY",
                "USDSGD", "USDHKD", "USDKRW", "EURGBP"]

# ── 跨品种总优先级(09-17, 应对 **itick 09-19 到期**)──────────────────────────
# 实测代价: 15s/页 × ~55 页 ≈ **14.5min/标的** → 2 天 ≈ **~190 标的**预算。
# 只跑 indices(177) 会吃光预算, 外汇(USDCNH/DXY/EURUSD 对中国宏观同样关键)**归零**。
# 故**混排**: 先高价值指数, 再高价值外汇, 交替推进 —— 保证「先完成的是最高价值子集」,
# 而不是「指数全做完、外汇为零」。
_COMBINED = [
    # 全球股市 regime(隔夜外盘 → A股开盘情绪)
    ("indices", "JPN225"), ("indices", "GER30"), ("indices", "UK100"),
    ("indices", "HK50"), ("indices", "KOSPI"), ("indices", "TWII"),
    ("indices", "FRA40"), ("indices", "AUS200"), ("indices", "US2000"),
    # 汇率 / 美元(外资风险偏好 + 人民币压力) —— 与指数**交替**, 防单边饿死
    ("forex", "USDCNH"), ("forex", "USDCNY"), ("forex", "EURUSD"),
    ("forex", "USDJPY"), ("forex", "GBPUSD"), ("forex", "AUDUSD"),
    ("forex", "USDCHF"), ("forex", "USDCAD"), ("forex", "NZDUSD"),
    # 其余高价值指数
    ("indices", "ESP35"), ("indices", "SWI20"), ("indices", "NLD25"),
    ("indices", "IND50"), ("indices", "SG30"), ("indices", "EU50"),
    ("indices", "ITA40"), ("indices", "CHINA50"), ("indices", "DJIA"),
    # 其余主要货币对
    ("forex", "EURJPY"), ("forex", "USDHKD"), ("forex", "USDSGD"),
    ("forex", "GBPJPY"), ("forex", "AUDJPY"), ("forex", "USDKRW"),
    ("forex", "EURGBP"),
]

def _valid_codes(product: str) -> set[str]:
    """itick 目录中的**真实**代码集合（用于校验硬编码优先级表）。

    #137（09-18 修）: `_IDX_PRIORITY`/`_COMBINED` 是**手写**表, 与 itick 目录会漂移 ——
    实测 **9 个代码在目录中不存在**: HK50/TWII/NLD25/IND50/SG30/EU50/ITA40/CHINA50/DJIA。
    请求不存在的代码 = **白耗配额**（5 次/分, 且 itick **09-19 到期**）⇒ 用目录求交兜住。

    真名对照（目录里有的）: `HK50`→`HKG33`、`CHINA50`→`CHN50`、`DJIA`→`US30`。

    ⚠ `symbol_list` 必须在**函数内** import —— 测试用 `unittest.mock.patch` 打的就是
    `src.data.sources.itick_client.symbol_list` 这个路径; 若在模块顶部 import,
    patch 不会生效（late-binding 才是可测的）。见 tests/test_itick_symbol_filter.py。
    """
    try:
        from src.data.sources.itick_client import symbol_list
        return {c["c"] for c in symbol_list(product)}
    except Exception as e:
        _log(f"⚠ 取 {product} 目录失败({e}) ⇒ 退回不校验(宁可多请求, 不可漏标的)")
        return set()


def _already_in_index_daily(product: str, code: str) -> bool:
    """#162: 该代码是否已在 `index_daily` 表里（⇒ A股指数已有权威源，无需从 itick 拉）。

    ⚠ **不能按「纯数字」一刀切** —— 实测 `000680` 在 `index_daily` **无**、`itick_daily` **独有 149 行**，
    误杀会丢数据。故按「**该库表里是否已存在**」动态判断。

    实测可比对（09-18）：
      `000001` index 8,728 行(1990起) vs itick 439 行  ⇒ 重复
      `000300` index 5,995 行(2002起) vs itick 439 行  ⇒ 重复
      `000852` index 2,901 行(2014起) vs itick 1,040 行 ⇒ 重复
      `399001` index 8,636 行 vs itick **0** 行         ⇒ 重复（且 itick 拉不到）
      `000680` index **0** 行 vs itick 149 行          ⇒ **itick 独有, 保留**
    """
    if product != "indices" or not code.isdigit():
        return False
    import sqlite3 as _sql
    try:
        c = _sql.connect(DB, timeout=10)
        n = c.execute("SELECT COUNT(*) FROM index_daily WHERE code=?", (code,)).fetchone()[0]
        c.close()
        return n > 0
    except Exception:
        return False      # 查不到 ⇒ fail-open（宁可多拉, 不可漏）


FULLY_PULLED_JSON = os.path.join("scripts", "_itick_fully_pulled.json")


def _fully_pulled():
    """#164: 已确认「拉到源起点」的标的 → {symbol: ISO 时间}。

    **语义严格**：只有「**正常 break（`not bars`）且本轮 n==0**」才写入。
    走了 `except` 的**不写**（那是请求失败, 不是没数据）⇒ 下次仍会重试。

    ## ⚠ 三态，⛔ 不是二值（2026-10-15，用户裁定 · 与 `_pid_alive` 同款）

    **返回**：`dict`（实测读到）· `None`（**读不出来** —— JSON 坏 / 权限 / IO）
    · `{}`（**文件不存在** = 首跑，合法的空）。

    ## 为什么必须三态（⭐ 本条的病根）
    原实现 `except Exception: return {}` ⇒ 把「**读不出来**」与「**本来就是空的**」
    压成同一个值 ⇒ `_mark_fully_pulled` 据 `{}` 只写回 `{code}` 一条
    ⇒ **整表被回写成空**（实测在册 **380** 条）。触发路径是真实的：写入中途被杀
    ⇒ 文件截断 ⇒ 下次读到坏 JSON —— 正是 `_mark_fully_pulled` docstring 自己
    担心的那种（丢的不是一条，是全部）。
    ⭐ 判据（本仓准则 16 的镜像）：「未知」在两个方向上都是错的代理 ⇒
    **别用代理，把三态传下去。**
    """
    try:
        with open(FULLY_PULLED_JSON, encoding="utf-8") as f:
            import json as _json
            return _json.load(f)
    except FileNotFoundError:
        return {}                     # 首跑：文件不存在 = 合法为空（⛔ 不是 None）
    except Exception:
        return None                   # ⛔ 读不出来 ⇒ 哨兵（别当空 ⇒ 别回写）


def _mark_fully_pulled(code: str) -> None:
    """#164: 记录「已到源起点」。**原子写**（临时文件 + os.replace）。

    ⚠ 原写法直接 `open(..., "w")` 覆盖 —— 若写入中途进程被杀（本任务**经常被 kill**），
    文件会被截断 ⇒ **整份清单丢失**（丢的不是一条，是全部）。改原子后最坏只丢本次一条。

    ⚠⚠ **但原子写只解决「写」那一半** —— 若**读**不出来（`_fully_pulled()` 回 `None`），
    原逻辑仍会拿空的 `d` 写回 `{code}` 一条 ⇒ ⭐ **回写把整表清空**。
    ⇒ 故 `d is None` 时**直接返回，⛔ 绝不回写**（2026-10-15，用户裁定）。
    """
    import json as _json
    d = _fully_pulled()
    if d is None:
        _log(f"   ⚠ 「到源起点」清单读不出来 ⇒ ⛔ 不记 {code}（防整表回写成空）")
        return
    if code in d:
        return
    d[code] = _dt.datetime.now().isoformat(timespec="seconds")
    tmp = FULLY_PULLED_JSON + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            _json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(tmp, FULLY_PULLED_JSON)      # 原子替换
    except OSError:
        pass


def _pid_alive(pid: int):
    """该 PID 是否存活（#164 互斥用；用 CIM 而非 tasklist —— 见记忆 env-tasklist-unreliable）。

    ## ⚠ 三态，⛔ 不是二值（2026-10-06，账本 `127`）

    **返回**：`True`（实测活着）· `False`（实测已死）· `None`（**问不出来** —— 超时 /
    powershell 不在 / 权限不足 / 解析失败）。

    ## 为什么必须三态（⭐ 本条的病根）
    原实现 `except Exception: return False` ⇒ 把「**没问出来**」与「**问出来了、是死的**」
    **压成同一个值** ⇒ 调用方（`_acquire_pid_lock`）据此认定「锁是陈的」⇒ **覆盖锁并启动**
    ⇒ ⭐ 两个 puller 并行争那 **5 次/分** 的配额。⚠ 那正是这把锁**当初被造出来**要防的事
    （见 `_acquire_pid_lock` docstring：实测曾并行 8 分钟）。

    ⭐ **判据（本仓准则 16 的镜像）**：「未知」在**两个方向上**都是错的代理 ——
    把它当「死」会抢锁（本条），把它当「活」会永久拒绝启动。⇒ **别用代理，把三态传下去。**

    ## ⚠ 与 `:128` 的区别（本文件自己的惯例，准则 19）
    `_already_in_index_daily` 的 fail-open 那一行**自带注释**「查不到 ⇒ fail-open
    （宁可多拉, 不可漏）」⇒ **那是声明过的设计选择**。本条**原文没有任何注释**
    ⇒ 按本文件自己的惯例，它**不是**有意如此（`FAILOPENS-CENSUS.md` 也把它列在「C 静默候选」）。
    """
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"if (Get-Process -Id {pid} -ErrorAction SilentlyContinue) {{'1'}}"],
            capture_output=True, text=True, errors="replace", timeout=30)
        return "1" in (r.stdout or "")
    except Exception:
        return None              # ⚠ 三态：⛔ 不是 False（见 docstring）


PID_LOCK = os.path.join("scripts", "_itick_pull.pid")


def _acquire_pid_lock() -> bool:
    """#164: 进程互斥 —— 已有活的 pull_itick_all 在跑则拒绝启动。

    **为什么需要**：实测第1轮(08:05)与第2轮(09:17)**并行 8 分钟**争同一 5次/分 配额。
    加锁后第二次启动会直接退出，不再并行。

    ⚠ 2026-10-06（账本 `127`）：判活改成**三态**，且 `未知` 一律 ⇒ **拒绝启动**（fail-**closed**）。
      ⭐ 方向与那道 Stop 钩子闸**正好相反**：钩子那里「未知 ⇒ 放行」是对的
      （误拦有痛感），而这里「未知 ⇒ 放行」= **放两个 puller 出去抢配额** ⇒
      ⭐ **同一形状（fail-open on unknown），在两个消费者上方向相反** ⇒ 判据要按**危害落在谁头上**定。
      ⚠ 代价：powershell 若真的坏掉 ⇒ 本脚本**再也起不来**。⭐ 那是**有痛感的失败**
      （会打印原因、要人工介入），⛔ 比静默抢配额好 —— 正是本仓「误拦有痛感、漏放无痛感」那条。
    """
    if os.path.exists(PID_LOCK):
        try:
            old = int(open(PID_LOCK, encoding="utf-8").read().strip())
        except Exception:
            old = -1
        if old > 0 and old != os.getpid():
            alive = _pid_alive(old)
            if alive is True:
                return False      # 有活的同类进程
            if alive is None:
                _log("⚠ 无法确认 PID %d 是否存活（powershell 询问失败）⇒ **拒绝启动**"
                     "（宁可不动，也不并行争配额；锁文件见 scripts/_itick_pull.pid）" % old)
                return False      # ⚠ 未知 ⇒ fail-closed（⛔ 不覆盖锁）
    try:
        with open(PID_LOCK, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except OSError:
        pass
    return True


def _release_pid_lock() -> None:
    try:
        if os.path.exists(PID_LOCK):
            os.remove(PID_LOCK)
    except OSError:
        pass


def _is_placeholder(code: str) -> bool:
    """#164: itick 目录里的**伪代码**，请求它们纯属浪费。

    实测（09-18）`symbol_list('indices')` 返回 177 条中含
    `DISCARD_SPX` / `DISCARD_DJI` / `DISCARD_NDX` / `DISCARD_IXIC` ——
    名字即「丢弃」，是服务端的占位/下架标记。

    ⚠ 只按**前缀** `DISCARD` 匹配（保守）；若将来发现别的占位前缀，在此追加。
    """
    return code.upper().startswith("DISCARD")


_SCHEMA = """
CREATE TABLE IF NOT EXISTS itick_daily (
    product TEXT NOT NULL, symbol TEXT NOT NULL, name TEXT,
    trade_date TEXT NOT NULL, open REAL, high REAL, low REAL, close REAL,
    volume REAL, turnover REAL, collected_at TEXT,
    PRIMARY KEY (product, symbol, trade_date)
)
"""


def _log(m: str) -> None:
    line = f"[{_dt.datetime.now():%H:%M:%S}] {m}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def _f(v):
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _day(ms) -> str | None:
    """毫秒时间戳(UTC) → 'YYYY-MM-DD'(UTC 自然日, 与既有 itick_daily 口径一致)。"""
    if ms is None:
        return None
    return (_dt.datetime.fromtimestamp(int(ms) / 1000, _dt.timezone.utc)
            .date().isoformat())


def existing_symbols(conn) -> dict:
    """→ {symbol: (min_date, max_date)}。

    ⚠ 09-17 修 #135: 原来只取 `MAX(trade_date)`。但 itick 的翻页方向是**新→旧**
    (`et = earliest - 1` 越翻越旧), 用 MAX 当续跑起点 = 「从最新日期重新往旧翻」
    = **把整段历史重拉一遍**，`--resume` 根本没跳过。
    **续跑起点必须用 MIN**(已拉到的最旧处), 才能接着往更旧翻。
    """
    try:
        return {r[0]: (r[1], r[2]) for r in conn.execute(
            "SELECT symbol, MIN(trade_date), MAX(trade_date) "
            "FROM itick_daily GROUP BY symbol")}
    except sqlite3.OperationalError:
        return {}


def resume_et(min_date=None, max_date=None, earliest_available=None,
              resume: bool = True):
    """算出 `kline(et=...)` 的续跑起点。三种边界（用户 09-17 评审 #1）：

    ① **全新标的**（min_date 为 None）    → `None`（从 NOW 起翻）
    ② **部分完成**（有 min_date）        → `MIN_ms - 1`（从最旧处继续往更旧翻）
    ③ **已拉完**（min_date <= 源最早可用）→ `False`（哨兵 = 跳过，别再空转一轮）

    `resume=False`（不带 --resume）→ 恒 `None`，与库内状态无关。
    """
    if not resume or min_date is None:
        return None
    if earliest_available is not None and str(min_date) <= str(earliest_available):
        return False                      # 已到源起点, 没有更旧的可拉
    try:
        ms = int(_dt.datetime.fromisoformat(str(min_date)).replace(
            tzinfo=_dt.timezone.utc).timestamp() * 1000)
    except (ValueError, TypeError):
        return None                       # 日期坏 → 保守当全新
    return ms - 1


def write_bars(conn, product, symbol, name, bars) -> int:
    rows = []
    now = _dt.datetime.now().isoformat()
    for b in bars:
        d = _day(b.get("t"))
        if not d:
            continue
        rows.append((product, symbol, name, d, _f(b.get("o")), _f(b.get("h")),
                     _f(b.get("l")), _f(b.get("c")), _f(b.get("v")), _f(b.get("tu")), now))
    if not rows:
        return 0
    conn.executemany(
        """INSERT OR REPLACE INTO itick_daily
           (product,symbol,name,trade_date,open,high,low,close,volume,turnover,collected_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""", rows)
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--product", default="indices")
    ap.add_argument("--top", type=int, default=0, help="只拉前 N 个(0=全部)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--resume", action="store_true", help="从库内最新日期往前续(默认整段翻)")
    args = ap.parse_args()

    from src.data.sources.itick_client import kline, symbol_list
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=120000")
    conn.execute(_SCHEMA)
    have = existing_symbols(conn)

    # 构造 (product, code, name) 三元组序列 —— 支持单产品 / 跨产品混排
    if args.product == "both":
        # #137: 先与 itick 目录求交, 剔除手写表里**不存在**的代码（实测 9 个）。
        _ok = {p: _valid_codes(p) for p in ("indices", "forex")}
        _dropped = [(p, c) for p, c in _COMBINED if _ok.get(p) and c not in _ok[p]]
        if _dropped:
            _log(f"⚠ _COMBINED 有 {len(_dropped)} 项不在 itick 目录, 已剔除: {_dropped}")
        pairs, seen = [], set()
        for prod, code in _COMBINED:
            if _ok.get(prod) and code not in _ok[prod]:
                continue          # 目录里没有 ⇒ 跳过, 不浪费配额
            if _already_in_index_daily(prod, code):
                continue          # #162: A股指数已有 index_daily 权威源
            if _is_placeholder(code):
                continue          # #164: DISCARD_* 伪代码
            pairs.append((prod, code)); seen.add(code)
        # 混排表之后, 再把两个目录的其余标的按原优先级补上
        for prod in ("indices", "forex"):
            prio = _IDX_PRIORITY if prod == "indices" else _FX_PRIORITY
            rank = {c: i for i, c in enumerate(prio)}
            # #161: 目录里**同一代码可能有多条**(实测 indices 的 000001/000300 各 2 条,
            # name 不同: '000001' vs '上證綜合指數')。原写法 `rest` **先算完**、
            # `seen` 在后面的消费循环里才更新 ⇒ **同一批内的重复拦不住** ⇒ 两个都进 pairs
            # ⇒ **重复拉取**(实测 000001/000300 各被拉 2 次, 每次 ~12min)。
            # 用 dict 保序去重(在**这一批内**先去重, 再交给 seen 跨批去重)。
            _uniq = {c["c"]: c for c in symbol_list(prod)}
            rest = sorted((c for c in _uniq.values()
                           if c["c"] not in seen
                           and not _already_in_index_daily(prod, c["c"])
                           and not _is_placeholder(c["c"])),   # #162 + #164
                          key=lambda c: (rank.get(c["c"], 999), c["c"]))
            for c in rest:
                pairs.append((prod, c["c"])); seen.add(c["c"])
    else:
        prio = _IDX_PRIORITY if args.product == "indices" else _FX_PRIORITY
        rank = {c: i for i, c in enumerate(prio)}
        pairs = sorted(((args.product, c["c"]) for c in symbol_list(args.product)),
                       key=lambda x: (rank.get(x[1], 999), x[1]))
    if args.top:
        pairs = pairs[: args.top]

    _log(f"{args.product}: 计划 {len(pairs)} 个标的(库内已有 {len(have)} 个)")
    if args.list:
        for prod, code in pairs[:60]:
            _log(f"   [{prod}] {code}")
        return 0

    # #164: 进程互斥 —— 已有活的同类进程则拒绝启动(实测曾并行 8min 争配额)
    if not _acquire_pid_lock():
        _log("⚠ 已有 pull_itick_all 在跑(见 scripts/_itick_pull.pid) ⇒ 本次退出, 不并行争配额")
        return 3
    try:
        return _main_loop(args, pairs, have, conn)
    finally:
        _release_pid_lock()


def _main_loop(args, pairs, have, conn):
    # ⚠ 必须在这里 import `kline` —— 它原在 `main()` 的函数体内 (:317)，
    # 把循环搬到本函数后**作用域断了** ⇒ 每个标的都 `NameError` 而静默失败
    # （实测：496 个全部「0 根 / 0 调用」+ 日志一行 NameError）。
    # `symbol_list` 仍走各处的函数内 import（为了 mock.patch 能打中）。
    from src.data.sources.itick_client import kline
    t0 = time.time()
    done = skipped = 0
    for i, (prod, code) in enumerate(pairs, 1):
        # #164: 先查「已确认到源起点」清单 —— 这些标的再拉必然 0 根, 直接跳过。
        # ⚠ `_fully_pulled()` 可能回 `None`（读不出来）⇒ `or {}` 兜住：
        #    ⛔ 读不出来 ≠ 已拉完 ⇒ 宁可重拉（浪费 1 次配额），⛔ 不可跳（会漏数据）。
        if args.resume and code in (_fully_pulled() or {}):
            _log(f"   {code} 已在「到源起点」清单, 跳过")
            skipped += 1
            continue
        et = None
        if args.resume and code in have:
            mn, mx = have[code]           # #135: (min, max)，续跑用 min
            et = resume_et(min_date=mn, max_date=mx, resume=True)
            if et is False:               # ③ 已拉完 → 跳过，别空转一轮配额
                _log(f"   {code} 已到源起点({mn}), 跳过")
                skipped += 1
                continue
        n = 0
        calls = 0
        # #164: **区分两种终止** —— 原来两者在日志里无法区分, 且失败后不重试:
        #   `completed=True`  = 正常 `not bars` ⇒ **确实无更旧数据** ⇒ 可记入清单
        #   `completed=False` = 走了 except  ⇒ **请求失败** ⇒ **不记清单, 下次重试**
        completed = False
        try:
            while True:
                bars = kline(prod, REGION, code, ktype=KTYPE_DAY, limit=10, et=et)
                calls += 1
                if not bars:
                    completed = True      # ← 到源头（不是失败）
                    break
                n += write_bars(conn, prod, code, code, bars)
                conn.commit()
                earliest = min(b["t"] for b in bars if b.get("t") is not None)
                et = earliest - 1
                if calls >= MAX_CALLS_PER_SYMBOL:
                    _log(f"   {code} 达单标的上限 {MAX_CALLS_PER_SYMBOL} 页, 续跑可接")
                    break
                time.sleep(15)      # 5次/分 → 15s 留余量
        except Exception as e:  # noqa: BLE001
            _log(f"   {code} 中断: {type(e).__name__} {str(e)[:70]} (已落 {n} 根)")
            completed = False         # 失败 ⇒ 明确不记清单
        # #164: 只有「正常到源头 **且** 本轮无新数据」才记入清单。
        # 判据刻意严格: 若本轮拉了 n>0 根, 说明**还有更旧的可拉**, 不能记。
        if completed and n == 0:
            _mark_fully_pulled(code)
        done += 1
        _log(f"  [{i}/{len(pairs)}] [{prod[:3]}] {code:<12} {n:>6} 根 / {calls:>3} 调用 "
             f"| 累计 {int(time.time()-t0)/60:.1f}min")
    _log(f"完成: {done} 个标的, 跳过 {skipped} 个(已知到源起点)")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
