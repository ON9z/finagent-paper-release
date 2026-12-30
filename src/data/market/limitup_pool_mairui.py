# -*- coding: utf-8 -*-
"""mairui(麦蕊智数)历史涨停池采集 → limitup_pool_mairui 表。

背景: 封单资金(zj)是 #295 排板成交率历史回测的关键维度, 但东财 getTopicZTPool 只留
约1月、同花顺 limitup_pool_ths(2020-07起)有涨停原因/连板却无封单资金。mairui `hslt/ztgc`
的 zj(封单资金, 元)历史可回 2020-01-02, 补这个盲点([[finagent-mairui-source]])。

小样本验证(2026-09-11): 40 只涨停股 zj 40/40 全有值(闽东电力 zj=1.36亿, fbt=09:25:00
秒板, lbc=3连板), 字段含 fbt/lbt(首末封板时间)/zbc(炸板次数)/lbc(连板数)/tj(连板统计)。

口径:
  - 端点 `https://api.mairuiapi.com/hslt/ztgc/{yyyy-MM-dd}/{lic}`, 返回 JSON 数组(直接 list)。
  - dm 无后缀('000993'), fbt/lbt 是 'HHMMSS' 字符串, zj/cje/lt/zsz 是元, zbc/lbc 是 int,
    tj 是 '3/3' 连板统计字符串。
  - 免费档标称 500 次/天(官网)。早先"实测 ~280 即 429"是当日混入探活+小样本测试的污染观测,
    无日志佐证(09-16 grep logs 无 429), 已弃用 → 以 500 为准, 默认每批 400 留安全余量 + 1s 节流,
    触发 429 立即停(响应头自动分类, 幂等可续), 用真实触发点校准天花板而非预判 ~280。

用法:
    python -m src.data.market.limitup_pool_mairui                 # 增量续跑(从已有最新日期往后)
    python -m src.data.market.limitup_pool_mairui --start 2020-01-01   # 指定起点
    python -m src.data.market.limitup_pool_mairui --days 30       # 只回补最近 N 个交易日
    python -m src.data.market.limitup_pool_mairui --limit 400     # 单批最多请求数(默认400)

观察层 record-only, 不写账本/不 place_order。
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timedelta

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
_ENDPOINT = "https://api.mairuiapi.com/hslt/ztgc/{date}/{lic}"

# ── 反爬可观测(2026-09-19 接线) ──────────────────────────────────────────────
# 免费档 500 次/天是**跨进程共享**的硬配额, 且 429 **无 Retry-After** = 当日直接封死,
# 没有「等 5 分钟重试」这条路(见模块 docstring / 记忆 finagent-mairui-unused-endpoints)。
# 两个后果:
#   ① **事前看不见用量** —— 到 429 才知道今天已经用满。故落一个本地配额账本, 每请求 +1。
#      ⚠ 账本只记**本采集器**的用量; `scripts/_probe_mairui_*.py` 等探针不走这里,
#        所以它是「下限」而非「总量」—— 读数时不要把 `requests < 500` 当成「还有额度」。
#   ② **并发 = 双倍烧配额** —— 09-19 已实际发生「他路回补 + 探针」并发。故加一把**时间锁**
#      (不依赖 tasklist: 记忆 env-tasklist-unreliable 记了 tasklist 判活三次误报)。
#      锁新鲜(< _LOCK_STALE_SEC)即拒跑; 陈旧锁自动失效, 不会永久卡死。
# 两者都**绝不阻断采集**: 任何异常一律放行(可观测性不该成为新的故障点)。
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
_QUOTA_FILE = os.path.join(_REPO, "logs", "mairui_quota.json")
_LOCK_FILE = os.path.join(_REPO, "logs", ".mairui_ztgc.lock")
_QUOTA_LIMIT = 500          # 免费档标称, 见 docstring
_LOCK_STALE_SEC = 1800      # 30min: 超过即视为陈旧锁(单批 400 日 ≈ 7min, 留足余量)

# ⭐ 2026-09-26（账本 `C-1`，用户点头的第三态）：配额账本**读不到**时为 True。
#   ⚠ 它把「读不到」这个状态**从返回值里拿出来单独携带** ——
#     ⭐ 因为「读不到」与「今天真的是 0 次」**不能同值**（本仓准则：静默失败与正常不可区分）。
#   ⚠ 消费方在 `main()` 里：见「第三态」那段。
_QUOTA_UNREADABLE = False


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _quota_used(today: str | None = None) -> int:
    """本账本记录的今日请求数。

    ⚠⚠ **2026-09-26 修（账本 `#127` 的最强成员之一）—— 原 docstring 逐字是错的。**
    它原来写着「读不到 = 0(**只影响可观测, 不影响采集**)」，⛔ **而代码不是这样**：
    `:360` 逐字 `if used >= _QUOTA_LIMIT:` 是一个**会停采集的分支**
    ⇒ ⭐ **读不到 ⇒ 返回 0 ⇒ `0 >= 500` 为假 ⇒ 不触发停止 ⇒ 会继续采集直到烧穿配额**。
    ⇒ ⭐ 准确说法是：**读不到 ⇒ 这个配额闸【fail-open】**（⛔ 不是「不影响采集」，
    而是「**影响采集，且方向是放行**」）。

    ⚠ **本函数【不改控制流】**（见下「为什么不改」），只做两件事：把 docstring 改对 +
    让失败**出声**。⭐ 判据取类别：**「读不到」与「真的是 0」必须能被区分**，
    ⛔ 不能让它们同值（本仓准则：静默失败与正常不可区分）。

    ## ⚠ 为什么【不】把它改成 fail-closed（⚠ 这是一个设计决定，⛔ 我不替它做）
    同文件 `_quota_bump` 的 docstring 逐字写着「写失败静默(**绝不阻断**)」
    ⇒ 作者对**写**是有意的 fail-open。⚠ 而**读**这一侧他说「不影响采集」——
    ⭐ 两者矛盾，且**改哪一边都会换一个失败模式**：
    改成 fail-closed ⇒ 读不到就**停采集**（可能白停一天）；维持 fail-open ⇒ 可能**烧穿配额**。
    ⚠ 两边都不是显然更优 ⇒ ⭐ **我只让这个矛盾可见，⛔ 不擅自选边**（记账备裁）。
    """
    try:
        with open(_QUOTA_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return int(d.get(today or _today(), 0))
    except Exception as e:
        # ⚠⚠ 2026-09-26 **第三态**（账本 `C-1`，用户 09-26 点头）——
        #   ⭐ 用户裁决：**不是 fail-open / fail-closed 二选一** ⇒
        #     **读不到 ⇒ 降到【限额模式】 + 告警 + 人工确认**（⚠ 它说这比两边都好）。
        #   ⇒ 本函数只负责【把第三态说出来】（置 `_QUOTA_UNREADABLE`，⚠ 返回值仍兼容 = 0），
        #     ⭐ **真正的三态动作在调用方**（⛔ 不在这里 —— 免得改了这个函数就改掉了所有消费者）。
        #
        #   ⚠⚠ **而它与本模块 `:51` 自己声明的规矩冲突，⛔ 我[没有]漏读它**：
        #     `:51` 逐字「两者都**绝不阻断采集**: 任何异常一律放行(可观测性不该成为新的故障点)」。
        #     ⇒ ⭐ **本条是【用户 09-26 的裁决】压过那条原则**（⚠ 用户就是作者）——
        #       ⚠ 冲突已显式记在 `docs/AUTONOMOUS-BRIEF-20260926.md`，⛔ 不留成隐性矛盾。
        #   ⚠ 用 `print` 而不是 logger —— ⭐ 本模块的惯例就是 print（见 `:174`
        #     `"[锁] 异常({e}) → 放行(可观测性不得阻断采集)"`，**同一个形状**）。
        #   ⚠⚠ 我第一版写的是 `logger.warning(...)`，而**本模块根本没有 `logger`**
        #     ⇒ 那会在 `except` 里抛 `NameError` ⇒ **把静默失败变成崩溃**（⚠ 且只在失败路径上）。
        global _QUOTA_UNREADABLE
        _QUOTA_UNREADABLE = True
        print(f"[配额] ⚠⚠ 账本读不到({e}) ⇒ **进入限额模式**："
              f"本次【不发出会消耗配额的请求】，并需要人工确认", flush=True)
        return 0


def _quota_bump(n: int = 1) -> None:
    """每发出一次 HTTP 请求 +n。写失败静默(绝不阻断)。"""
    try:
        os.makedirs(os.path.dirname(_QUOTA_FILE), exist_ok=True)
        try:
            with open(_QUOTA_FILE, encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                d = {}
        except Exception:
            d = {}
        day = _today()
        d[day] = int(d.get(day, 0)) + n
        # 只留最近 14 天, 免得文件无限长
        for k in sorted(d)[:-14]:
            d.pop(k, None)
        with open(_QUOTA_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
    except Exception:
        pass


# ── 「已知空日」跳过表（2026-09-21 加，治**每天白烧 14 次配额**）────────────────
# 现象（实测）：默认模式从 `2020-01-01` 起、按**时间正序**取未采日期（`:235`/`:238`）。
#   当前缺口恰好 14 天，全在 `2025-05-23 → 2025-06-12`，而**这些日期源端一律 404**
#   ⇒ 404 就永远写不进库 ⇒ **永远不会进 `done` 集合** ⇒ **每天重抓、每天白烧 14 次配额**
#   （09-21 配额账本 14/500 全烧在这些不可能有数据的日期上）。
#
# ⚠ **为什么不直接永久跳过**：404 的语义是「非交易日或该日无涨停」——
#   对**很久以前**的日期这是稳定事实；但**最近**某天的 404 可能是**源还没发布**，
#   永久跳过它就等于永久丢数据。⇒ **只把「≥ `_EMPTY_TTL_DAYS` 天前」的 404 记为已知空**；
#   近期日期的 404 不记，下次照常重试。
#
# ⚠ **为什么用独立文件**：配额账本是「日期 → 次数」且**只保留最近 14 天**（`:88`）
#   ⇒ 把 2025 的空日塞进去会被裁掉。故另用一个只装日期的文件。
_EMPTY_FILE = os.path.join(_REPO, "logs", ".mairui_ztgc_empty.json")
_EMPTY_TTL_DAYS = 7


def _known_empty() -> set[str]:
    """已确认「源端无数据」的日期集合。读不到 = 空集（只影响省不省配额，不影响正确性）。"""
    try:
        with open(_EMPTY_FILE, encoding="utf-8") as f:
            v = json.load(f)
        return set(v) if isinstance(v, list) else set()
    except Exception:
        return set()


def _mark_empty(d: str) -> None:
    """记一个「源端无数据」的日期。**只对 ≥ `_EMPTY_TTL_DAYS` 天前的日期生效。** 写失败静默。"""
    try:
        cutoff = (datetime.now() - timedelta(days=_EMPTY_TTL_DAYS)).strftime("%Y-%m-%d")
        if d > cutoff:
            return                       # 近期日期不记 —— 可能是源还没发布
        s = _known_empty()
        if d in s:
            return
        s.add(d)
        os.makedirs(os.path.dirname(_EMPTY_FILE), exist_ok=True)
        with open(_EMPTY_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(s), f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _acquire_lock() -> bool:
    """拿时间锁。已有新鲜锁 ⇒ 返回 False(拒绝本次运行)。任何异常 ⇒ True(放行)。"""
    try:
        if os.path.exists(_LOCK_FILE):
            if (time.time() - os.path.getmtime(_LOCK_FILE)) < _LOCK_STALE_SEC:
                return False
            print(f"[锁] 陈旧锁({(time.time() - os.path.getmtime(_LOCK_FILE)) / 60:.1f}min) → 视为失效, 继续",
                  flush=True)
        os.makedirs(os.path.dirname(_LOCK_FILE), exist_ok=True)
        with open(_LOCK_FILE, "w", encoding="utf-8") as f:
            f.write(f"pid={os.getpid()} at={datetime.now().isoformat()}\n")
        return True
    except Exception as e:
        print(f"[锁] 异常({e}) → 放行(可观测性不得阻断采集)", flush=True)
        return True


def _release_lock() -> None:
    try:
        os.remove(_LOCK_FILE)
    except Exception:
        pass

_SCHEMA = """
CREATE TABLE IF NOT EXISTS limitup_pool_mairui (
    trade_date   TEXT NOT NULL,      -- 交易日 'YYYY-MM-DD'
    dm           TEXT NOT NULL,      -- 股票代码(无后缀 '000993')
    mc           TEXT,               -- 名称
    zf           REAL,               -- 涨幅%
    p            REAL,               -- 现价
    cje          REAL,               -- 成交额(元)
    lt           REAL,               -- 流通市值(元)
    zsz          REAL,               -- 总市值(元)
    hs           REAL,               -- 换手%
    zj           REAL,               -- 封单资金(元)  ← 关键维度
    fbt          TEXT,               -- 首次封板时间 'HHMMSS'
    lbt          TEXT,               -- 最后封板时间 'HHMMSS'
    zbc          INTEGER,            -- 炸板次数
    tj           TEXT,               -- 连板统计 '3/3'
    lbc          INTEGER,            -- 连板数
    hy           TEXT,               -- 行业
    collected_at TEXT,
    PRIMARY KEY (trade_date, dm)
)
"""


def _load_lic() -> str:
    # 2026-11-05（`W10`）：凭据已**移出仓库** ⇒ 从 `env_boot.secrets_dir()` 读。
    #   顺序 = 优先级：`.env.local` 覆盖 `.env`（与 `env_boot` 一致）⇒ 先查前者。
    from src.utils.env_boot import secrets_dir

    d = secrets_dir()
    for p in (os.path.join(d, ".env.local"), os.path.join(d, ".env")):
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if line.startswith("MAIRUI_LICENCE="):
                    return line.split("=", 1)[1]
    raise RuntimeError("缺少 MAIRUI_LICENCE（见 %s）。" % os.path.join(d, ".env"))


def _f(v):
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _trading_days(start: str, end: str) -> list[str]:
    """从 index_daily 拿真实交易日序列(避免对节假日做无效请求)。"""
    conn = sqlite3.connect(DB)
    try:
        rows = conn.execute(
            "SELECT DISTINCT date FROM index_daily WHERE date BETWEEN ? AND ? ORDER BY date",
            (start, end),
        ).fetchall()
    finally:
        conn.close()
    return [r[0] for r in rows]


def _fetched_dates() -> set[str]:
    """已采集的交易日集合(幂等: 跳过已采日期)。"""
    conn = sqlite3.connect(DB)
    try:
        conn.execute(_SCHEMA)
        rows = conn.execute(
            "SELECT DISTINCT trade_date FROM limitup_pool_mairui WHERE trade_date IS NOT NULL"
        ).fetchall()
    finally:
        conn.close()
    return {r[0] for r in rows}


def _fetch_date(date: str, lic: str) -> list[dict]:
    """拉一个交易日涨停池, 返回落库行列表(失败返回 None)。"""
    url = _ENDPOINT.format(date=date, lic=lic)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")
    data = json.loads(raw)
    if not isinstance(data, list):
        return None
    return data


def _write(date: str, rows: list[dict]) -> int:
    if not rows:
        return 0
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    now = datetime.now().isoformat()
    try:
        conn.execute(_SCHEMA)
        conn.executemany(
            """INSERT OR REPLACE INTO limitup_pool_mairui
               (trade_date, dm, mc, zf, p, cje, lt, zsz, hs, zj, fbt, lbt, zbc, tj, lbc, hy, collected_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(date, r.get("dm"), r.get("mc"), _f(r.get("zf")), _f(r.get("p")),
              _f(r.get("cje")), _f(r.get("lt")), _f(r.get("zsz")), _f(r.get("hs")),
              _f(r.get("zj")), r.get("fbt"), r.get("lbt"),
              r.get("zbc"), r.get("tj"), r.get("lbc"), r.get("hy"), now)
             for r in rows],
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def update(start: str | None = None, end: str | None = None,
           limit: int = 400, days: int | None = None) -> dict:
    """回补涨停池。默认增量续跑(从已有最新日期往后, 到昨天为止)。返回统计 dict。"""
    lic = _load_lic()
    end = end or (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    done = _fetched_dates()

    if start:
        start_d = start
    elif days:
        start_d = (datetime.now() - timedelta(days=days * 2)).strftime("%Y-%m-%d")
    else:
        # 默认从最早起(用 done 集合过滤已采), 才能补中间缺口——不能用 max(done) 只会往后追加
        start_d = "2020-01-01"

    # 待采日期 = 交易日区间内 且 未采过 且 <= end
    # ⚠ 2026-09-21：跳过**已确认源端无数据**的日期（否则每天白烧配额，见 `_known_empty` 注释）。
    _cand = [d for d in _trading_days(start_d, end) if d not in done]
    _skip = _known_empty()
    _n_skip = sum(1 for d in _cand if d in _skip)
    if _n_skip:
        print(f"[跳过] {_n_skip} 个**已知源端无数据**的日期（省 {_n_skip} 次配额；"
              f"清单 {_EMPTY_FILE}）", flush=True)
    days_to_fetch = [d for d in _cand if d not in _skip][:limit]

    if not days_to_fetch:
        print("[完成] 无待采日期(已覆盖到最新或达到上限)。", flush=True)
        return {"fetched": 0, "rows": 0, "skipped_upto": start_d}

    total_rows = 0
    n_ok = 0
    t0 = time.time()
    for i, d in enumerate(days_to_fetch, 1):
        _quota_bump(1)   # 无论成败都算一次请求(429 那一次也占额度)
        try:
            data = _fetch_date(d, lic)
            if data is None:
                print(f"  [空] {d}: 非数组返回, 跳过", flush=True)
                continue
            n = _write(d, data)
            total_rows += n
            n_ok += 1
            if i % 25 == 0 or i == len(days_to_fetch):
                print(f"  [{i}/{len(days_to_fetch)}] {d}: {n} 行 | 累计 {total_rows} 行 | "
                      f"{time.time()-t0:.0f}s", flush=True)
            time.sleep(1.0)  # 节流 ~1 次/s(天花板=500 次/天, 见模块 docstring line 15-17)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print(f"  [404] {d}: 无数据(非交易日或该日无涨停), 继续", flush=True)
                _mark_empty(d)   # ≥7 天前的 404 记为「已知空」⇒ 明天不再为它烧配额
            else:
                retry = e.headers.get("Retry-After") if e.headers else None
                print(f"  [HTTP {e.code}] {d}: {e.reason}, 停(可能限流/封禁)", flush=True)
                print(f"    响应头: {dict(e.headers) if e.headers else {}}", flush=True)
                print(f"    分类: {'限流, Retry-After=' + retry if retry else '无 Retry-After → 配额耗尽/封禁, 延后到次日配额重置, 勿短时间强拉'}",
                      flush=True)
                break
        except Exception as e:
            print(f"  [失败] {d}: {str(e)[:100]}, 停", flush=True)
            break

    print(f"[完成] 成功 {n_ok} 日 / 累计 {total_rows} 行 / 耗时 {time.time()-t0:.0f}s", flush=True)
    return {"fetched": n_ok, "rows": total_rows,
            "range": f"{days_to_fetch[0]} → {days_to_fetch[-1]}" if days_to_fetch else ""}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = sys.argv[1:]
    kw = {}
    i = 0
    while i < len(args):
        if args[i] == "--start" and i + 1 < len(args):
            kw["start"] = args[i + 1]; i += 2
        elif args[i] == "--end" and i + 1 < len(args):
            kw["end"] = args[i + 1]; i += 2
        elif args[i] == "--limit" and i + 1 < len(args):
            kw["limit"] = int(args[i + 1]); i += 2
        elif args[i] == "--days" and i + 1 < len(args):
            kw["days"] = int(args[i + 1]); i += 2
        else:
            i += 1
    if not _acquire_lock():
        print("[锁] 已有另一路 mairui 采集在跑(锁 <30min) → 本次跳过。"
              "并发会双倍烧 500/天 配额, 且 429 后当日不可续。", flush=True)
        print(f"[结果] {{'skipped': 'locked'}}", flush=True)
        return
    try:
        used = _quota_used()
        print(f"[开始] mairui 涨停池采集 {kw or '默认增量续跑'} "
              f"| 配额账本今日已用 {used}/{_QUOTA_LIMIT}(仅本采集器计数, 不含探针)", flush=True)
        if _QUOTA_UNREADABLE:
            # ⭐⭐ 第三态（账本 `C-1`，用户 2026-09-26 裁决）——
            #   ⚠ 不是 fail-open（按 0 计 ⇒ 烧穿）、⛔ 也不是 fail-closed（停且只停）。
            #   ⭐ 而是「**降到限额模式 + 告警 + 人工确认**」：
            #     ① 告警（上面 `_quota_used` 已大声打过一次，这里再给结论行）
            #     ② ⛔ **不发出会消耗配额的请求**（= 「只读/限额模式」那一半）
            #     ③ ⭐ **输出 `needs_human: True`** —— 让人能从结果里看出「要人管」，
            #        ⛔ 而不是当成又一次「配额用完，明天再来」。
            #   ⚠⚠ **它与本模块 `:51` 的「绝不阻断采集」冲突**（⚠ 我没有漏读那条）：
            #     ⭐ 依据是**用户 09-26 的 `C-1` 裁决**（用户就是作者）⇒ 裁决压过那条原则。
            #     ⚠ 冲突已显式记在 `docs/AUTONOMOUS-BRIEF-20260926.md`，⛔ 不留成隐性矛盾。
            print("[配额] 第三态：账本读不到 ⇒ 本次**不采集**（⛔ 不放行、⛔ 也不静默停）"
                  " —— ⚠ 需要人工确认配额账本后重跑", flush=True)
            print("[结果] {'skipped': 'quota_ledger_unreadable', 'needs_human': True}", flush=True)
            return
        if used >= _QUOTA_LIMIT:
            # 账本已满 ⇒ 本次必定 429(且 429 后当日不可续, 白烧一次额度)。
            # 直接停, 等次日配额重置。幂等续跑, 无副作用。
            print(f"[配额] 今日账本已到上限 {_QUOTA_LIMIT} → 不发起请求, 等次日重置(幂等可续)",
                  flush=True)
            print(f"[结果] {{'skipped': 'quota_exhausted', 'used': {used}}}", flush=True)
            return
        res = update(**kw)
        print(f"[结果] {res}", flush=True)
        print(f"[配额] 今日累计 {_quota_used()}/{_QUOTA_LIMIT} "
              f"(账本 {_QUOTA_FILE}; 仅本采集器计数)", flush=True)
    finally:
        _release_lock()


if __name__ == "__main__":
    main()
