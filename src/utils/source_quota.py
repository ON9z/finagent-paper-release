# -*- coding: utf-8 -*-
"""数据源配额计数器 —— 「今天用了多少 / 还剩多少」的**单一事实源**。

## 为什么需要它（2026-09-22）
`docs/data-source-map.md` §「限额源用量是否被跟踪」的答案是 **全部未跟踪**：
`grep -rniE "quota|daily_limit|calls_today|usage_count|限额|额度"` 的全部命中
**均与数据源无关**（是打新额度、红利行业配额）。而 `scripts/data_source_registry.py`
**只登记额度的字符串说明，不计数** ⇒ **「今日用了多少 / 是否用尽」本项目答不了**。

**唯一先例是 `src/data/market/limitup_pool_mairui.py` 的私有账本**
（`logs/mairui_quota.json`，形如 `{"2026-09-21": 14}`）—— 做法是对的，但**只管它自己那一个源**。
本模块把那套做法**通用化**，供 mairui / 天启至数 / tushare / 同花顺 / zzshare 共用。

## ⚠ 三条必须知道的口径（不写清就会被误读）
1. **账本是下界，不是真值。** 只记**走本模块 `bump()` 的**请求；旁路脚本（探针、
   一次性回补、别人手上的脚本）不走这里 ⇒ 真实用量 **≥** 账本值。
2. **跨进程共享同一个文件** ⇒ 用「读-改-写 + 重试」而非缓存；但**没有跨进程锁**
   （与 mairui 的时间锁同族问题）。**高并发场景请自己加锁。**
3. **只保留最近 N 天**（默认 14）—— 与 mairui 账本一致，避免文件无限长大。

## 用法
    from src.utils.source_quota import bump, used, remaining, snapshot
    bump("mairui")                      # 每发一个请求 +1
    used("mairui")                      # 今日本账本记到的次数
    remaining("mairui")                 # 今日还剩多少（额度未知时返回 None）
"""
from __future__ import annotations

import json
import os
import time
from datetime import date

_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_QUOTA_FILE = os.path.join(_REPO, "logs", "source_quota.json")
_KEEP_DAYS = 14

# ── 额度表（**唯一数字来源**；改额度只改这里，别在别处写死）────────────────────
# ⚠ 每个数字都注明出处；**`None` = 额度未知**（不猜、不填 0 —— 填 0 会让「还剩 0」
#   看起来像「已用尽」，那是把「判不了」写成结论）。
LIMITS: dict[str, int | None] = {
    # ⚠ **键名必须与 `scripts/data_source_registry.py` 的 `name` 字段逐字一致** ——
    #   否则两处会各叫各的（实测踩过：这里原写 `tianqi`/`ths`，而注册表叫
    #   `tianqi_zhishu`/`ths_finance` ⇒ 接上去必然对不上）。
    # 免费档 500 次/天，跨进程共享；429 无 Retry-After = 当日直接封死。
    # 出处：`src/data/market/limitup_pool_mairui.py:42` + 记忆 `finagent-mairui-source`
    "mairui": 500,
    # 每日 200 次 API + 20 次新闻因子（**news 独立计量**）+ 2 QPS；每日 00:00 重置。
    # 出处：`scripts/data_source_registry.py:64`（用户 2026-09-21 从其控制台提供）
    "tianqi_zhishu": 200,
    # ⚠ `baostock` **不在注册表里**（注册表只登记 7 条）—— 这是 `docs/data-source-map.md:310`
    #   点名的覆盖缺口（「漏登记 baostock（5万/天黑名单，最硬的限额！）」）。
    "baostock": 50000,
    # ⚠ 未知的三个：**不猜**（填 0 会让「还剩 0」看起来像「已用尽」= 把判不了写成结论）
    "tushare": None,        # 积分制，点数档位未量化（需 pro_api 查 user 接口）
    "ths_finance": None,    # 官网未给免费档数字，未对账到限流
    "zzshare": None,        # 记忆只记「匿名=低频」，无数字
}


def _today() -> str:
    return date.today().isoformat()


def _read() -> dict:
    """读账本。读不到/损坏 ⇒ 空 dict（只影响可观测，**绝不影响采集**）。"""
    try:
        with open(_QUOTA_FILE, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def _write(v: dict) -> None:
    try:
        os.makedirs(os.path.dirname(_QUOTA_FILE) or ".", exist_ok=True)
        with open(_QUOTA_FILE, "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, indent=0)
    except Exception:
        pass          # 写不进去只影响可观测，不能让采集挂掉


def _prune(v: dict, keep_days: int = _KEEP_DAYS) -> dict:
    """只保留最近 keep_days 天（按日期字符串排序，ISO 格式下等价于时间序）。"""
    days = sorted({d for per in v.values() if isinstance(per, dict) for d in per})
    cut = days[-keep_days:] if len(days) > keep_days else days
    keep = set(cut)
    return {s: {d: n for d, n in per.items() if d in keep}
            for s, per in v.items() if isinstance(per, dict)}


def bump(source: str, n: int = 1, day: str | None = None, retries: int = 5) -> int:
    """记 `source` 今日多用 `n` 次，返回记账后的今日累计。

    ⚠ 跨进程共享同一文件 ⇒ **读-改-写 + 短重试**（无跨进程锁，见模块 docstring 口径 2）。
    """
    d = day or _today()
    for i in range(retries):
        v = _read()
        per = v.get(source)
        if not isinstance(per, dict):
            per = {}
        per[d] = int(per.get(d, 0)) + int(n)
        v[source] = per
        _write(_prune(v))
        # 回读校验（同一进程内并发时能发现被覆盖）
        back = _read().get(source, {}).get(d)
        if back is not None and int(back) >= per[d]:
            return int(back)
        time.sleep(0.02 * (i + 1))
    return int(per.get(d, 0))


def used(source: str, day: str | None = None) -> int:
    """今日本账本记到的次数。读不到 = 0（只影响可观测，不影响采集）。"""
    per = _read().get(source)
    if not isinstance(per, dict):
        return 0
    return int(per.get(day or _today(), 0))


def remaining(source: str, day: str | None = None) -> int | None:
    """今日还剩多少。**额度未知（`LIMITS` 为 None）⇒ 返回 None**，不返回 0/大数。"""
    lim = LIMITS.get(source)
    if lim is None:
        return None
    return max(0, lim - used(source, day))


def snapshot() -> list[dict]:
    """给看板/报告用的只读快照。"""
    out = []
    for s, lim in LIMITS.items():
        u = used(s)
        out.append({
            "source": s,
            "limit": lim,
            "used_today": u,
            "remaining": (None if lim is None else max(0, lim - u)),
            # ⚠ 额度未知时**不报比率** —— 分母未知的比率是假精度
            "pct": (None if lim is None else round(100.0 * u / lim, 1)),
        })
    return sorted(out, key=lambda x: x["source"])


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print("=== 数据源配额（今日 %s）===" % _today())
    print("  %-10s %8s %8s %8s %7s" % ("源", "额度", "已用", "剩余", "占比"))
    for r in snapshot():
        print("  %-10s %8s %8d %8s %7s"
              % (r["source"], r["limit"] if r["limit"] is not None else "未知",
                 r["used_today"],
                 r["remaining"] if r["remaining"] is not None else "—",
                 ("%.1f%%" % r["pct"]) if r["pct"] is not None else "—"))
    print("\n  ⚠ 账本只记**走本模块的**请求 ⇒ 是**下界**；旁路脚本（探针/一次性回补）不计入。")
