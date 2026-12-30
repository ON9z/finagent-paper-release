"""数据源注册表 + 到期/额度告警。

单一事实源: 所有「有期限/限额」的数据源在此登记, 关联到使用它们的脚本, 到期前 N 天告警。
背景 (2026-09-16): 数据源到期时间分散在对话/记忆里, 没有可重跑的交叉对账 → 到期了才发现停更
(itick 429 耗尽后才回头找替代)。本表把「源 → 到期/额度 → 关联脚本 → fallback → 提前告警」
拧成一条可重跑命令, 每日检查触发。

用法:
  python scripts/data_source_registry.py            # 全量对账 + 到期/额度告警
退出码: 0 = 无到期告警; 1 = 有到期告警(打印明细)
"""

from __future__ import annotations

import os
import sys
from datetime import date

# ⚠ 2026-09-22：本脚本在 `scripts/` 下，按 `python scripts/xxx.py` 跑时**仓库根不在
#   `sys.path`** ⇒ 首版接 `src.utils.source_quota` 时报 `No module named 'src'`
#   （被外层的 try/except 降级成一行提示，**没影响主职责**，但用量段整段报不出来）。
#   `freshness_sentinel.py` / `longrun_sentinel.py` 不需要这行 —— 它们不 import `src`。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

sys.stdout.reconfigure(encoding="utf-8")

# ── 数据源登记 ──────────────────────────────────────────────────────────────
# expiry = 到期日(ISO, None=无固定到期); quota = 额度说明; warn_days = 提前几天告警;
# scripts = 关联脚本(真实存在的路径, 待建标 TODO); status = active/dead/untested。
DATA_SOURCES: list[dict] = [
    {
        "name": "tqsdk",
        # ⚠⚠ 2026-10-06 一手实测订正（**本条此前三处都错**）：
        #   旧文写「trial 09-29 到期 … **到期后断**」/ `status="active"` 注释也写「09-29 到期后断」。
        #   实测（10-06 02:33）：**到期后源【没有】断** —— 账号落到【免费版】仍可认证并取数：
        #     · `TqApi(auth=TqAuth(...))` 建连成功;
        #     · `KQ.m@SHFE.rb` 日线非 NaN **2610 行 / 2016-01-05 → 2026-09-30**（深度未截断）;
        #     · 1 分钟线到 2026-09-30 14:59; `get_kline_data_series` 按区间可取;
        #     · A 股 `SSE.600000` 日线 2123 行 · 指数 `KQ.i@CFFEX.IF` 2610 行 · tick 可取。
        #   ⚠ 「最新只到 09-30」不是源停了的证据 —— 本仓日历（`is_fallback=False`）
        #     实测 10-01→10-07 休市、`most_recent_trading_day()==2026-09-30` ⇒ 09-30 是节前最后交易日。
        #   ⇒ `expiry` 由 `"2026-09-29"` 改 `None`：**到期的是 trial 这张票，不是这个源**；
        #     免费版**无已知到期日** ⇒ 按本表自己的口径（`None=无固定到期`）应记 None。
        #     ⚠ 代价照实说：这样 `check()` 不再对它报到期告警 ⇒ 若免费版某天真的停了，**没有自动信号**。
        #       本轮选择「记事实」而非「留一条每天都在误报的告警」（那条告警恰恰把真事件淹掉）。
        "expiry": None,
        # ⭐⭐ 档位的【权威判据】不是外网商店页，而是 tqsdk 自己的字段（2026-10-06 一手实测）：
        #   `auth._product_type == 'free'` · `auth.expire_datetime == 2099-12-31` ——
        #   `tqsdk/auth.py:73` 逐字定义：「**对于免费用户，将返回到期时间 2099-12-31 23:59:59+08:00，
        #   代表权限永不到期**」⇒ 本账号**就是免费版**（`_expire_days_left=99999`）。
        #   而 `auth._grants['expiry_date'] == '20260929002759'` ⇒ **trial 那张票确实 09-29 00:27 过期了**，
        #   过期后落到免费版 —— 免费版 `features` **18 项**，含 `futr`(期货)/`sec`(股票)/`opt`(期权)/
        #   `tq_rank`(会员持仓排名)/`tq_bt`(回测)/`cmb`(组合)。
        # ⚠ 与 `docs/audit-staleness-20260925/AUDIT-S5.md:170` 冲突：那份审计读的是**外网商店页**，
        #   结论「免费版不含历史 tick 或任意 k 线」；⭐ 而本账号**自己的授权位**与**一手取数实测**都否掉它
        #   ⇒ 按本仓口径「对象自述 > 转述」，以实测为准（那页描述的是**在售**什么，不是本账号**被授**什么）。
        "quota": "trial 已于 **2026-09-29 00:27:59**（`_grants['expiry_date']`；⚠ 仓内另有「09-28」一说，"
                "两说并存且现已不影响判定）到期；⭐ **到期后源未断** —— 账号落到**免费版**"
                "（`_product_type='free'`，永不），仍可取数。**10-06 一手实测**：日线 2610 行/2016-01-05→2026-09-30"
                "（深度未截断）· 1 分钟线至 09-30 14:59 · A股 `SSE.600000` 2123 行 · 指数 `KQ.i@CFFEX.IF` 2610 行 "
                "· **tick 可取**。⚠ 存量：分钟线 minute_bars.db 5674 万行但 `MAX(ts)=2026-09-24 14:59`，"
                "而 09-28/09-29/09-30 三个交易日**尚缺**（免费版仍可补；属写库 ⇒ 待点名）。"
                "日线增量正常，`MAX(trade_date)=2026-09-30`（= 节前最后交易日）。",
        "scripts": ["src/data/market/futures_daily.py", "src/data/market/futures_minute.py"],
        "fallback": "baostock / akshare",
        "warn_days": 0,
        "status": "active",  # ⭐ 到期的是 trial 票，不是源：免费版仍在服务（10-06 实测）
    },
    {
        "name": "itick",
        # ⚠⚠ 2026-09-23 订正（**本表此前写 `expiry=None` + `status="active"`，两处都错**）：
        #   **用户 09-19 告知到期**，且**已实测证实**：token 返回 `HTTP 401 Invalid API key`，
        #   09-23 09:20 的 `itick_daily` 事件两批全败、0 条（`itick_daily.trade_date` 停在 09-19）。
        #   ⚠ **为什么今天才发现**：仓内**五处**（本表 / `pull_itick_all.py:12` / 总账 / 拉数计划表 /
        #     代码注释）**全都写着「不过期」** ⇒ **一手告知被五处二手口径压过**。
        #     记忆 `work-style-verify-source-liveness` 逐字记过这件事，而**这个病在反方向发作时它一次也没挡**
        #     ⇒「**单向的规矩 = 半个规矩**」。
        #   ⚠ **用户裁决（09-19 原话）**：「**接口等相关留着，不用管**」
        #     ⇒ **代码/事件/表都不动**（保留接口与存量）；只是**不再期待它每日产出**。
        #   ⇒ `status="dead"` 的**唯一作用**是让 `:130` 不再对它报到期告警（不是「删掉它」）。
        "expiry": "2026-09-19",  # 用户告知 + 401 实测证实
        "quota": "**【已到期 2026-09-19】** Free 免费套餐($0/月限时免费)到期；token 实测 `HTTP 401 Invalid API key`。"
                "⚠ 用户裁决=**接口留着，不用管**（代码/事件/存表 09-16 已落 10175 行 全部保留）。"
                "历史：REST 5次/分 + WebSocket 1连接/3订阅；覆盖 股票(港股/美股/A股热门)每日收盘+历史 + "
                "外汇/贵金属/指数/加密货币 + 参考/基本面/公司行为/技术指标/新闻。"
                "⚠ 更早的「已死/429耗尽」是**未验证断言**(代码注释→记忆→注册表传播)，09-16 被证伪为活免费源 ⇒ "
                "**同一张表上先后错过两次**：先误判「已死」（实为活），后误判「不过期」（实为到期）。",
        "scripts": ["src/data/sources/itick_client.py", "src/data/market/itick_daily.py"],
        "fallback": "无(港美股/外汇/加密 FinAgent 现有源不覆盖) —— ⚠ 到期后这几域**重新回到真空**",
        "warn_days": 0,
        "status": "dead",  # 已到期；**只为免报到期告警**，不表示删除
    },
    {
        "name": "mairui",
        "expiry": None,
        "quota": "免费每日 500 次(官网标称)。早先'~280即429'=污染观测已弃(09-16 grep logs 无429佐证); "
                "默认每批 400 留余量, 429 响应头自分类校准真实天花板",
        "scripts": ["src/data/market/limitup_pool_mairui.py", "scripts/_probe_mairui_429.py"],
        "fallback": "ths / 东财",
        "warn_days": 0,
        "status": "active",
    },
    {
        # ⚠ 2026-09-21 改名（原名 `tianqi_zhishu` / 文档写「天气指数」是**读错了拼音**）：
        #   `天启`（专名，至数）≠ `天气`（weather）—— **同音不同字**。
        #   判据：全仓搜「天气指数」**唯一命中就是文档那一行自己**，无任何独立实据；
        #   而记忆库里写的是「mairui/天启用完每日额度」（`finagent-data-source-expiry`），用的是「天启」。
        "name": "tianqi_zhishu",      # ⚠ 键名保留（避免断掉按 name 的消费者），但注释已订正
        "display_name": "天启至数",
        "expiry": None,
        "quota": "**每日 200 次 API + 20 次新闻因子（news 接口独立计量）+ 2 QPS 并发上限**；"
                 "每日 00:00 重置（用户 2026-09-21 提供，来源=其控制台）。"
                 "⚠ **本表只登记额度，不计数** ⇒ 「今日用了多少 / 是否用尽」**本项目无法回答**"
                 "（见 `docs/data-source-map.md` §「配额是否被跟踪」：全项目**无任何源配额计数器**）。",
        "scripts": [],                # TODO: 关联脚本待定（**至今无消费者 = 未接线**）
        "fallback": "同花顺 Financial-API",
        "warn_days": 0,
        "status": "untested",  # TODO: 关联脚本待定
    },
    {
        "name": "tushare",
        "expiry": None,
        "quota": "积分制(点数决定每分钟/每日调用上限)。TUSHARE_TOKEN 覆盖 99.79% 股票, "
                "是 qfq 主兜底源(#327)、股东户数、insider_trades、daily_basic、market_cap、"
                "analyst_rating、CSI 指数、打新、分钟线。⚠ 具体点数档位 + 每日额度**未量化**"
                "(需 pro_api 查 user 接口), 且每日用量**未跟踪** = 未验证是否用尽",
        "scripts": ["backfill_qfq_tushare.py", "backfill_minute_tushare.py",
                    "scripts/backfill_holder_number.py", "backfill_insider_trades.py",
                    "backfill_daily_basic_dv.py", "scripts/backfill_market_cap.py",
                    "scripts/backfill_analyst_rating.py", "src/data/pipeline.py"],
        "fallback": "baostock / akshare / 东财",
        "warn_days": 0,
        "status": "active",  # 用量未跟踪 → 未验证「每日用尽」
    },
    {
        "name": "ths_finance",
        "expiry": None,
        "quota": "同花顺 Financial-API(key 存 .env THS_*, 不打印)。market-dumps 三端点 + "
                "limitup_pool_ths(2020起) + auction_snapshot(竞价)。⚠ 具体每日额度**未量化**"
                "(需对账到限流触发), 用量未跟踪",
        "scripts": ["src/data/sources/th_finance_client.py",
                    "src/data/market/limitup_pool_ths.py"],
        "fallback": "东财 / zzshare",
        "warn_days": 0,
        "status": "active",  # 额度未量化
    },
    {
        "name": "panda_data",
        "expiry": None,
        "quota": "218 方法 / 9 域(交易工具/A股/期货/期权/因子/港美股/宏观/基金/优先股); SDK panda_data 0.0.12 导出 201。"
                "09-16 实测: init_token 登录 OK, 但 get_stock_daily/get_future_daily/get_future_basis/get_broker_netmarg "
                "全报「ServiceError: API访问权限不足」→ T0 入门=纯流量配额(5G/天+300次/分), 0 数据模块。"
                "数据模块(期货/期权/宏观/因子/港美股/公司行为)需单独购买(新购模块, T0 原价)。"
                "高价值缺口(现有源真空): 期货DeepView(席位持仓/基差/仓单/期限结构/库存/净资金流)、期权、宏观50+、因子库、港美股、公司行为。",
        "scripts": [],  # 未接线; 契约 doc-only 已 clone 到 ~/.pandadata_skill(quantskills/skill-pandadata-api)
        "fallback": "itick(免费: 港美股/外汇/贵金属/加密) 或 现有源(A股已覆盖)",
        "warn_days": 0,
        "status": "blocked",  # 登录OK但0模块权限→需购买模块才能取数
    },
]


def check(today: date | None = None) -> tuple[list[str], list[str]]:
    """返回到期告警列表 + 额度/状态摘要。"""
    today = today or date.today()
    expiring: list[str] = []
    summary: list[str] = []
    for s in DATA_SOURCES:
        expiry = s.get("expiry")
        if expiry and s.get("status") != "dead":
            d = date.fromisoformat(expiry)
            days_left = (d - today).days
            if days_left < 0:
                expiring.append(f"[已过期] {s['name']} 于 {expiry} 到期, fallback={s['fallback']}")
            elif days_left <= s.get("warn_days", 7):
                expiring.append(f"[{days_left}天后到期] {s['name']} {expiry} 到期 "
                                f"({s['quota']}), fallback={s['fallback']}")
        summary.append(f"{s['name']}: {s['status']} | {s['quota']} | 脚本={len(s.get('scripts', []))}")
    return expiring, summary


def main() -> int:
    expiring, summary = check()
    print("── 数据源注册表 ──")
    for line in summary:
        print(f"  {line}")

    # ★ 2026-09-22：**顺带报用量**。本表原只登记额度的**字符串**，不计数 ⇒
    #   「今日用了多少 / 是否用尽」答不了（`docs/data-source-map.md` §「配额是否被跟踪」
    #   的结论就是「全部未跟踪」）。现在接 `src/utils/source_quota.py`（唯一事实源）。
    #   ⚠ 口径：账本只记**走那个模块的**请求 ⇒ 是**下界**；额度未知的源**不报比率**。
    #   ⚠⚠ **这段必须放在 `if expiring: ... return 1` 之前** —— 首版放在其后，
    #      而今天恰好有 tqsdk 的到期告警 ⇒ **整段一次都没执行过**（跑了一遍才发现）。
    #      这正是「接了线但从未被看见」：代码看着对，但**在被消费的输出里从不出现**。
    try:
        from src.utils.source_quota import snapshot as _quota_snapshot
        _rows = _quota_snapshot()
        if _rows:
            print()
            print("── 今日配额用量（source_quota 账本；**下界**，旁路脚本不计入）──")
            print("  %-16s %8s %8s %8s %8s" % ("源", "额度", "已用", "剩余", "占比"))
            for r in _rows:
                print("  %-16s %8s %8d %8s %8s" % (
                    r["source"],
                    r["limit"] if r["limit"] is not None else "未知",
                    r["used_today"],
                    r["remaining"] if r["remaining"] is not None else "—",
                    ("%.1f%%" % r["pct"]) if r["pct"] is not None else "—"))
    except Exception as e:      # ⚠ 用量报不出来**绝不影响**本脚本的主职责（到期告警）
        print()
        print("  （配额用量读不到：%s —— 不影响上面的到期告警）" % str(e)[:60])

    print()
    if expiring:
        print("⚠️ 到期告警:")
        for e in expiring:
            print(f"  {e}")
        return 1
    print("✅ 无到期告警")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
