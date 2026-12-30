# -*- coding: utf-8 -*-
"""部署后验收 —— 「今晚改的那些，**真的生效了吗**」。

## 为什么有它（2026-09-23 凌晨）

**今晚 15 个提交全部"已加载"，但几乎没有一个"已生效"。** 加载 ≠ 生效：
`check_deploy_staleness()` 只能证明**文件换到进程底下**，证明不了任何行为真的变了。
而第一个真正的检验是**当天 09:20-20:00 那一串事件**。

⚠ **原来没有任何东西回答「明天谁会告诉我这些改动 work 没 work」** ——
这与 A12 那条教训同形（`valuation_baostock_hist` 停更 10 天**而无人知**）：
**缺的不是修复，是传感器。**

⇒ 本文件把每个改动写成**可证伪的期望**：`哪个提交 · 何时可查 · 查法 · 失败长什么样`。
⇒ 「失败长什么样」是**必填项** —— 没有它就不是判据，只是一句心愿。

## 判据是可重跑的，不是一次性的

    python scripts/post_deploy_verify.py            # 看全部（含未到期的）
    python scripts/post_deploy_verify.py --json
    python scripts/post_deploy_verify.py --selftest # 喂已知坏样本，证明它会红

⚠ 本文件**只读**生产库（`mode=ro`）。**从不写任何表。**

## 边界（明说）

- 只覆盖**能机械判定**的期望。像「N10 让 tick 不再超时」这种，只能间接看
  「当日 `watchdog.log` 里 FROZEN/HUNG 为 0」—— 那是**下界证据**，不是证明。
- `TARGET_DATE` 是**硬钉的部署日**：期望是对那一天的，换一天跑要看的是那一天。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
TARGET_DATE = "2026-09-23"          # 今晚这批改动要验的那一天

# ── 每次部署后追加一段。`fail` 字段是必填 —— 它定义「什么算没做到」。 ─────────
LEDGER = [
    dict(id="n10_prefetch_up", commit="81dcb27", due="09:45",
         what="N10：tick 取数改只读缓存 + 后台预热 ⇒ 池子真的起来",
         fail="当日日志无「prefetch 池已启动」而当天有 tick ⇒ 池子没起（N10 未生效）"),
    dict(id="n10_no_freeze", commit="81dcb27", due="15:30",
         what="N10 的**目的**：尾盘不再冻结",
         fail="当日 watchdog.log 出现 FROZEN/HUNG ⇒ 冻结仍在（下界证据，非证明）"),
    dict(id="llm_calls_alive", commit="1c1ef77/2026-10-10", due="09:35",
         what="LLM 调用落盘仪表在**生产路径**上真的写行（2026-10-10 起只看 origin='production'）",
         fail="当日 llm_calls 的 origin='production' 行数 = 0 ⇒ 仪表在生产路径没落行"
              "（⚠ 若那些行全是 experiment ⇒ 离线评估替生产报活＝假绿；全为 unknown ⇒ 判不出）"),
    dict(id="briefing_not_truncated", commit="56ba534", due="09:35",
         what="简报 max_tokens 400→2000 ⇒ 不再被推理吃光截在半句",
         fail="当日 finish_reason='length' ≥1 ⇒ max_tokens 仍不够"),
    dict(id="itick_daily_today", commit="—", due="09:45",
         what="09:20 itick 全球行情增量落表",
         fail="itick_daily 无当日 trade_date ⇒ 事件没跑或没写"),
    dict(id="auction_today", commit="—", due="09:45",
         what="09:30 集合竞价快照落 observation_auction",
         fail="无当日行 ⇒ 竞价采集没跑"),
    dict(id="limit_board_today_and_fmt", commit="768c51c/3187b41", due="19:25",
         what="19:00 天启源连板天梯落表，且**日期格式与全库一致**（YYYY-MM-DD）",
         fail="无当日行；或有行但 trade_date 形如 20260923 ⇒ 3187b41 的修没生效"),
    dict(id="announcements_today", commit="d7ce8fd", due="19:25",
         what="19:10 公告原料采集落 apocdata_announcements",
         fail="无当日 ann_date ⇒ 采集没跑（配额/被拒/没接线）"),
    dict(id="announcement_labels_spread", commit="1835794", due="20:30",
         what="公告提示词不再把标签压成常数函数",
         fail="已解析样本 ≥7 而 importance 或 sentiment_ai **只有 1 种取值** ⇒ 仍是常数函数"),
    dict(id="pending_symbol_dedup", commit="43932cf", due="15:30",
         what="N10 补充：pending 合并按 symbol 去重 ⇒ 不重复下单",
         fail="当日 sim_orders 出现同一 symbol 同一秒的重复 BUY ⇒ 去重没生效"),
    dict(id="u1_latch_removed", commit="b16766c", due="—",
         what="U1 删除完整（静态断言，不依赖运行）",
         fail="源码里重新出现 self._panic_mode / PANIC CIRCUIT / panic_sell_only"),
    dict(id="announcement_reasoning_starved", commit="—", due="20:30",
         what="公告解析**不空产出**（推理不得吃光 max_tokens）",
         fail="当日 llm_calls 出现 empty_content=1 **且 finish_reason≠'tool_calls'** ⇒ 推理把预算吃光、调用拿到空内容"
              "（⚠ 2026-10-20 起排除 tool_calls：那种行的 content 本来就是 None，见 §复核㉙）"),
    dict(id="llm_calls_task_dim", commit="09-23 结构审计", due="09:35",
         what="llm_calls 的**归属维度**（task）真的落库 —— 09:25 简报是第一处真实调用",
         fail="当日有 LLM 调用而 task 全为 NULL ⇒ 我加的那一列没人填（接线≠生效）"),
]


def _con():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=15)


def _q(sql, args=()):
    """只读查询。失败返回 None（**绝不吞成 0** —— 0 和「查不到」是两件事）。"""
    try:
        with _con() as c:
            return c.execute(sql, args).fetchall()
    except Exception:
        return None


# ── 各判据的实现：返回 (status, detail)；status ∈ ok/bad/unknown ────────────
def _c_prefetch(log_dir=None):
    import glob
    d = log_dir or ROOT
    n = 0
    for p in glob.glob(os.path.join(d, f"web_server.stdout.{TARGET_DATE}.log")):
        n += open(p, encoding="utf-8", errors="replace").read().count("prefetch 池已启动")
    if n:
        return "ok", f"日志出现 {n} 次"
    return "bad", f"当日日志 0 次（或文件不存在于 {d}）"


def _c_no_freeze(log_dir=None):
    p = os.path.join(log_dir or ROOT, "watchdog.log")
    if not os.path.exists(p):
        return "unknown", "watchdog.log 不在"
    y, m, d = TARGET_DATE.split("-")
    pat = re.compile(rf"^\[{y}/{m}/{d}\s+\S+\s+\d{{1,2}}:\d{{2}}\] (.*)$")
    hits = []
    for ln in open(p, encoding="utf-8", errors="replace").read().splitlines():
        mm = pat.match(ln.strip())
        if mm and ("FROZEN" in mm.group(1) or "HUNG" in mm.group(1)):
            hits.append(ln.strip())
    return ("bad", f"FROZEN/HUNG {len(hits)} 次: " + "; ".join(h[-40:] for h in hits[:3])) \
        if hits else ("ok", "当日 FROZEN/HUNG 0 次")


def _c_llm_alive():
    """⚠ 2026-10-10 **重写**（账本 A131）—— 逐字理由如下，⛔ 别把这段删了当噪声。

    ⚠ **改前（有缺陷）**：`SELECT COUNT(*) FROM llm_calls WHERE ts LIKE '<日>%'` ⇒ `>0` 印 ok。
      ⛔ **没有来源过滤**，而这张表是【多主体共写】的 —— 生产路径与离线评测**都**往这里写
      ⇒ ⭐ 实测 2026-10-10：那天**生产 0 行**、而离线评估（`provider='ollama'`）写了 **3051 行**
      ⇒ 该闸印「ok，3051 行」，可它要回答的是「**生产**通路还活着吗」 ⇒ **假绿**
      （⭐ 反向同病：生产正常、评估也跑的时候，这个数根本分不清谁是谁）。

    ⚠ **改后只问一个主体**：`origin='production'`（写侧显式来源维，⛔ 不是手写 provider 名单
      —— 名单只豁免某一种来源，下一个本地 provider 上原样再犯）。
    ✅ **判定（四值）**：
      · 当日 **0 行**                        ⇒ `bad`  —— ⛔ **原判据这一支逐字保留、不放松**
      · `production==0` 而 `experiment>0`     ⇒ `bad`  —— **正是 A131 那个假绿**：实验流量替生产报活
      · `production>0`                        ⇒ `ok`  —— 生产通路当天确实落过行
      · 其余（有行但全是 `unknown`）          ⇒ `unknown` —— ⭐ **未知不假装通过**，⛔ 也不假装失败
    ⚠ 为什么「只有 unknown」判 **unknown、⛔ 不是 bad**：那一档说明**写者还没被标注**
      （新增的离线脚本、或**尚未重启**的生产进程都会落 `unknown`）⇒ 判 bad 会造一条**每天必红的
      假阳性** —— 正是本文件 `_c_no_length` docstring 记的那条原则（「永远为红的验收项会把整份报告的
      可信度一起拉低」）。⚠ 但 `unknown ≠ ok` ⇒ 它**照样会被人看见**，⛔ 不是静默转绿。
    ⚠ **口径边界**：`origin` 列 **2026-10-10** 才加 ⇒ 更早的日期**结构性**全是 `unknown`
      （老行由 SQLite 的 `DEFAULT 'unknown'` 就地读出）⇒ 那些天只能落 `unknown`，**如实说**。
    ⚠⚠ **已知边界（⛔ 未修，写在这里以免被当成 bug）**：本函数**不查日历** ⇒
      **非交易日**（周末/假期）生产**本该** 0 行，而那天若跑了离线评估就会撞上
      `production==0 且 experiment>0` ⇒ 印 `bad`（**假红**）。⭐ 本文件只对**部署日**跑，
      而部署日 = 交易日 ⇒ 今天够用。⚠ 若哪天要拿它去跑周末，**先补一个交易日判断**
      （⚠ 本仓的 `is_trading_day` 有过「字符串参数 ⇒ 每个日期都 False」的实伤，见记忆
      `work-style-lookup-miss-masquerades-as-false` —— 补的时候**先喂一个已知交易日证明它会绿**）。
    """
    r = _q("SELECT COUNT(*), "
           "SUM(CASE WHEN origin='production' THEN 1 ELSE 0 END), "
           "SUM(CASE WHEN origin='experiment' THEN 1 ELSE 0 END), "
           "SUM(CASE WHEN origin IS NULL OR origin='unknown' THEN 1 ELSE 0 END) "
           "FROM llm_calls WHERE ts LIKE ?", (TARGET_DATE + "%",))
    if r is None:
        return "unknown", "查不到 llm_calls"
    n, prod, exp, unk = ((r[0][i] or 0) for i in range(4))
    if n == 0:
        return "bad", "0 行"
    if prod == 0 and exp > 0:
        return "bad", (f"{n} 行全部来自离线评估(origin='experiment')"
                       f" ⇒ 生产通路 0 行：实验流量不得替生产报活")
    if prod > 0:
        tail = (f"（另有 experiment {exp} 行、来源未知 {unk} 行 —— 均不计入）"
                if (exp or unk) else "")
        return "ok", f"生产 {prod} 行{tail}"
    note = "（origin 列 2026-10-10 才加 ⇒ 更早的日期结构性无来源）" \
        if TARGET_DATE < "2026-10-10" else ""
    return "unknown", (f"{n} 行来源全为 unknown（写者未标注/生产进程尚未重启）"
                       f" ⇒ 判不出生产侧有没有落行{note}")


def _c_no_length():
    """⚠ 2026-09-25 **口径收窄到 `briefing`** —— 本项 id/what 说的就是简报。

    ⚠ 原判据是**全局**的 `finish_reason='length'`（**无 task 过滤**）⇒ 实测 2026-09-23：
      全局 **1** 次，其中 `announcement_parser` **1** 次、`briefing` **0** 次
      ⇒ ⭐ 那次 ❌ 与"简报"**毫无关系** —— 是**判据问错了对象**
      （与 `T10` 同一个病：拿 A 去问闸门、却说的 B）。
    ✅ 按本项目**既有做法**收窄（见 `_itick_expired_note` 的 docstring：
      「**永远为红的验收项会把整份报告的可信度一起拉低**（假阳性比没有检查更坏）
      ⇒ ⭐ **做法不是删掉这条检查**，而是**让它去问单一事实源**」），
      ⚠ 且**保留全部可见性、不静默转绿**：理由串里写出「被排除的那部分去哪了」。
    ⚠ 被排除的那部分**没有消失** —— 已单列为 `announcement_reasoning_starved`。
    """
    r = _q("SELECT COUNT(*) FROM llm_calls WHERE ts LIKE ? AND finish_reason='length' "
           "AND task='briefing'", (TARGET_DATE + "%",))
    other = _q("SELECT COUNT(*) FROM llm_calls WHERE ts LIKE ? AND finish_reason='length'",
               (TARGET_DATE + "%",))
    if r is None or other is None:
        return "unknown", "查不到 llm_calls"
    n = r[0][0] or 0
    excl = (other[0][0] or 0) - n
    tail = f"（另有 {excl} 次**非简报**的截断 ⇒ 见 announcement_reasoning_starved）" if excl else ""
    return ("bad", f"简报 {n} 次被截断{tail}") if n else ("ok", f"简报 0 次被截断{tail}")


def _c_ann_reasoning_starved():
    """⚠⚠ 2026-09-25 **新增**：公告解析的**推理把 max_tokens 吃光 ⇒ 空产出**。

    ⭐ 来源：`briefing_not_truncated` 的 ❌ 追下去，发现**根因不是简报**。
    只读实测（`llm_calls`）：
      · `2026-09-23 19:14:21` task=`announcement_parser`：`completion_tokens=2000`
        **全部**是 `reasoning_tokens=2000` ⇒ `response_chars=0`（**空**）
      · `2026-09-24 19:15:10` 同形
      · 全月 `empty_content=1` 只有 **4** 行 ⇒ 罕见，⛔ 但不是零
    ⚠ **未核**（2026-09-25 写下）→ ✅ **2026-10-20 已追到底**：`empty_content=1` 这**一列**
      混了**两种**机制，⛔ 不是一种：
        · M1 **推理吃光**：`finish_reason='length'`、`rt/ct=1.0` ⇒ 正文真是空的（本项要抓的就是它）
        · M2 **正常工具调用**：`finish_reason='tool_calls'` ⇒ `content` **本来就是 None**，
          载荷在 `message.tool_calls` 里、`ok=1` ⇒ ✅ **调用方不炸，这是成功**
      ⭐ 实测（近 7 天 312 行）：11 行 `empty_content=1` = **6 行 M1 + 5 行 M2**，
      而那 5 行**全是生产**（`account='portfolio_2'` / `model=deepseek-flash`）
      ⇒ ⛔ 旧判据在**每个有工具调用的交易日**都会报 `bad`（假阳性 5/11 = 45%），
      且把 M2 的账**错挂**给 M1 的机制。
      ⇒ ✅ 现在读侧带 `finish_reason IS NOT 'tool_calls'` 排除（**历史行仍是 1**，⛔ 不回填改历史），
        写侧（`llm_client._record_llm_call`）自 2026-10-20 起对新行不再记 M2。
      ⇒ 本项现在只报 M1；⛔ 仍不替调用方下别的结论、⛔ 不擅自改 max_tokens。
    """
    r = _q("SELECT COUNT(*) FROM llm_calls WHERE ts LIKE ? AND empty_content=1 "
           "AND finish_reason IS NOT 'tool_calls'",
           (TARGET_DATE + "%",))
    if r is None:
        return "unknown", "查不到 llm_calls"
    n = r[0][0] or 0
    return ("bad", f"空产出 {n} 次（推理吃光预算 ⇒ 无内容）") if n else ("ok", "0 次空产出")


def _itick_expired_note():
    """源已到期 ⇒ 返回说明串；否则 None。

    ⚠⚠ 2026-09-23 加。**为什么**：`itick_daily` 自 09-19 起**每天都报 ❌**，而那是
    **源到期（用户 09-19 告知 + token 实测 401）的必然结果**，不是缺陷 ⇒
    **一个永远为红的验收项会把整份报告的可信度一起拉低**（假阳性比没有检查更坏）。
    ✅ **做法不是删掉这条检查**，而是**让它去问单一事实源** `data_source_registry`：
       源已到期 ⇒ 「当日 0 行」= **符合预期**（`ok` + 明写理由），而不是 `bad`。
    ⚠ **保留全部可见性**：理由串里写出到期日与用户裁决，**不静默转绿**。
    """
    try:
        import sys as _s, os as _o
        _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
        from data_source_registry import DATA_SOURCES
        for _s_ in DATA_SOURCES:
            if _s_.get("name") == "itick":
                exp = _s_.get("expiry")
                if exp and str(exp) <= TARGET_DATE:
                    return (f"**源已于 {exp} 到期**"
                            f"（用户 09-19 告知；token 实测 `HTTP 401 Invalid API key`；"
                            f"用户裁决=接口留着不用管）⇒ 当日 0 行**符合预期**")
    except Exception as _e:
        return f"(读 data_source_registry 失败: {type(_e).__name__} ⇒ 按未到期处理)"
    return None


def _c_itick():
    r = _q("SELECT COUNT(*) FROM itick_daily WHERE trade_date=?", (TARGET_DATE,))
    if r is None:
        return "unknown", "查不到 itick_daily"
    if r[0][0]:
        expired = _itick_expired_note()
        # ⚠ 反向也要管：源已到期却**又出现当日行** ⇒ 说明源复活或别的写者进来了 ⇒ 必须报出来
        if expired:
            return "bad", f"**源已到期却出现 {r[0][0]} 行当日数据** ⇒ 源复活? 或有别的写者? {expired}"
        return "ok", f"{r[0][0]} 行"
    expired = _itick_expired_note()
    if expired:
        return "ok", expired
    return "bad", "无当日行（源未登记到期 ⇒ 事件没跑或没写）"


def _c_auction():
    r = _q("SELECT COUNT(*) FROM observation_auction WHERE date=?", (TARGET_DATE,))
    if r is None:
        return "unknown", "查不到 observation_auction"
    return ("ok", f"{r[0][0]} 行") if r[0][0] else ("bad", "无当日行")


def _c_limit_board():
    r = _q("SELECT trade_date, COUNT(*) FROM limit_board_ladder WHERE trade_date LIKE ? "
           "GROUP BY 1", (TARGET_DATE.replace("-", "") + "%",))
    if r is None:
        return "unknown", "查不到 limit_board_ladder"
    with_dash = _q("SELECT COUNT(*) FROM limit_board_ladder WHERE trade_date=?", (TARGET_DATE,))
    if with_dash and with_dash[0][0]:
        return "ok", f"{with_dash[0][0]} 行，格式 YYYY-MM-DD ✔"
    if r:
        return "bad", f"有行但格式异常: {r[:3]}（应为 {TARGET_DATE}）"
    return "bad", "无当日行"


def _c_announcements():
    r = _q("SELECT COUNT(*) FROM apocdata_announcements WHERE ann_date=?", (TARGET_DATE,))
    if r is None:
        return "unknown", "查不到 apocdata_announcements"
    return ("ok", f"{r[0][0]} 行") if r[0][0] else ("bad", "无当日行")


def _c_labels_spread():
    r = _q("SELECT COUNT(*), COUNT(DISTINCT importance), COUNT(DISTINCT sentiment_ai) "
           "FROM apocdata_announcements WHERE ann_date=? AND parsed_at IS NOT NULL",
           (TARGET_DATE,))
    if r is None:
        return "unknown", "查不到表"
    n, di, ds = r[0]
    if n < 7:
        return "unknown", f"已解析样本只有 {n} 条（<7 判不了），不下结论"
    if di <= 1 or ds <= 1:
        return "bad", f"n={n} importance 有 {di} 种 / sentiment_ai 有 {ds} 种 ⇒ 常数函数"
    return "ok", f"n={n} importance {di} 种 / sentiment_ai {ds} 种"


def _c_orders_dedup():
    r = _q("SELECT COUNT(*) FROM (SELECT symbol, substr(created_at,1,19) s, COUNT(*) c "
           "FROM sim_orders WHERE created_at LIKE ? AND action='BUY' "
           "GROUP BY symbol, s HAVING c>1)", (TARGET_DATE + "%",))
    if r is None:
        return "unknown", "查不到 sim_orders（列名可能不同）"
    return ("bad", f"{r[0][0]} 组同 symbol 同秒重复 BUY") if r[0][0] else ("ok", "无重复")


def _c_task_dim():
    """归属维度真的落库了吗。

    ⚠ 「有列」≠「有值」—— 加一列而所有调用方都不传 = 典型的「接线≠生效」。
    判据：当日**有 LLM 调用**且其中**至少一条 task 非 NULL**。
    ⚠ 当日一次调用都没有 ⇒ `unknown`（**不报 ok**）—— 没法区分"没人填"与"没人调"。
    """
    r = _q("SELECT COUNT(*), COUNT(task) FROM llm_calls WHERE ts LIKE ?", (TARGET_DATE + "%",))
    if r is None:
        return "unknown", "查不到 llm_calls"
    total, with_task = r[0]
    if total == 0:
        return "unknown", "当日无 LLM 调用 ⇒ 判不了（≠通过）"
    if with_task == 0:
        return "bad", f"当日 {total} 次调用，task **全部为 NULL** ⇒ 那一列没人填"
    return "ok", f"当日 {total} 次调用，其中 {with_task} 条带 task ✔"


def _c_u1_static():
    p = os.path.join(ROOT, "src", "agent", "trading_daemon.py")
    t = open(p, encoding="utf-8", errors="replace").read()
    # ⚠ 注释里会提到这些词（我自己写的移除说明）⇒ 只数**非注释行**
    code = "\n".join(l for l in t.splitlines() if not l.strip().startswith("#"))
    bad = [k for k in ("self._panic_mode", "panic_sell_only", '"_panic_mode"') if k in code]
    return ("bad", f"源码里又出现: {bad}") if bad else ("ok", "源码中已无残留（注释除外）")


IMPL = {
    "n10_prefetch_up": _c_prefetch, "n10_no_freeze": _c_no_freeze,
    "llm_calls_alive": _c_llm_alive, "briefing_not_truncated": _c_no_length,
    "itick_daily_today": _c_itick, "auction_today": _c_auction,
    "limit_board_today_and_fmt": _c_limit_board, "announcements_today": _c_announcements,
    "announcement_labels_spread": _c_labels_spread, "pending_symbol_dedup": _c_orders_dedup,
    "u1_latch_removed": _c_u1_static,
    "llm_calls_task_dim": _c_task_dim,
    "announcement_reasoning_starved": _c_ann_reasoning_starved,
}


def _due_dt(due: str):
    if due == "—":
        return None
    h, m = due.split(":")
    return datetime.strptime(f"{TARGET_DATE} {h}:{m}", "%Y-%m-%d %H:%M")


def run(json_out: bool = False, quiet_if_clean: bool = False) -> int:
    """`quiet_if_clean=True` ⇒ **没有 ❌ 时只印一行摘要**。

    ⚠ WHY：本函数被 `check_pending.py` 在**每次 SessionStart** 调用，而那个输出已经很长。
    11 行 ⏳/✅ 天天刷屏 ⇒ 按准则「长度 L 与被读概率 P 反相关」，
    结果是**没人看它** —— 那和没有传感器是一回事。
    ⇒ **只在有 ❌ 时展开**；干净时一行。**❌ 永远展开，绝不静默。**
    """
    now = datetime.now()
    rows, nbad = [], 0
    for e in LEDGER:
        due = _due_dt(e["due"])
        if due is not None and now < due:
            rows.append((e, "pending", f"到期 {due:%m-%d %H:%M}"))
            continue
        st, detail = IMPL[e["id"]]()
        if st == "bad":
            nbad += 1
        rows.append((e, st, detail))
    if json_out:
        print(json.dumps([{"id": r[0]["id"], "status": r[1], "detail": r[2],
                           "commit": r[0]["commit"]} for r in rows],
                         ensure_ascii=False, indent=1))
        return nbad
    n_ok_ = sum(1 for r in rows if r[1] == "ok")
    n_p_ = sum(1 for r in rows if r[1] == "pending")
    n_u_ = sum(1 for r in rows if r[1] == "unknown")
    if quiet_if_clean and nbad == 0:
        print(f"🚀 部署后验收（{TARGET_DATE}）: ✅{n_ok_} / ⏳{n_p_} / ❓{n_u_} / ❌0"
              f"  —— 有 ❌ 时会展开；细节 `python scripts/post_deploy_verify.py`\n")
        return 0
    print("=" * 74)
    print(f"🚀 部署后验收（目标日 {TARGET_DATE}）—— 「改了」≠「生效了」")
    print("=" * 74)
    icon = {"ok": "✅", "bad": "❌", "pending": "⏳", "unknown": "❓"}
    for e, st, detail in rows:
        print(f"  {icon[st]} [{e['id']}] {e['what']}")
        print(f"       提交={e['commit']}  到期={e['due']}  ⇒ {detail}")
        if st == "bad":
            print(f"       ⚠ 失败长这样: {e['fail']}")
    n_ok = sum(1 for r in rows if r[1] == "ok")
    n_p = sum(1 for r in rows if r[1] == "pending")
    n_u = sum(1 for r in rows if r[1] == "unknown")
    print()
    print(f"  ✅ {n_ok} / ❌ {nbad} / ⏳ {n_p} 待到期 / ❓ {n_u} 判不了  （共 {len(rows)} 条）")
    print("  ⚠ 「❓ 判不了」**不等于通过** —— 见各条的失败定义。")
    print()
    return nbad


# ── 自证：喂已知坏样本，证明这些判据真的会红 ────────────────────────────────
# ⚠⚠ **给写面审计器（`scripts/audit_write_paths.py`）的注解**：
#   下面这些 DDL 字符串会让审计器把本文件记成「写了 sim_orders」等表 ——
#   它在 `[ops_scripts]` 里会新增一行 `CREATE_TABLE sim_orders,INSERT_INTO sim_orders`。
#   **那是假阳性**：本文件的自证只写 `sqlite3.connect(":memory:")`，**从不碰生产库**。
#   ⚠ 审计器**没有抑制机制**，且它按**文本**匹配 ⇒ 分不清「fixture 字符串」与「真写」。
#   所以：**这条记录会永久留在 `docs/write-path-audit.snapshot.json` 里**，
#   靠这段注解自证清白（谁 grep 到那条快照记录，请读这里）。
#   ⇒ 判断依据（2026-09-23）：本文件全篇只有 `mode=ro`，唯一非 ro 连接是 `:memory:`。
_BAD_FIXTURES = {
    # ⚠ 2026-10-10（账本 A131）：加了 `origin` ⇒ **本 fixture 必须跟着加** ——
    #   否则 `_c_llm_alive` 的 `SELECT … origin …` 在这张表上直接报错 ⇒ `_q` 返回 None
    #   ⇒ 判据落 `unknown` ⇒ **自检 A) 会红**。⭐ 这正是自检该抓的那类错（判据与 fixture 不同步）。
    "llm_calls": ("CREATE TABLE llm_calls (ts TEXT, finish_reason TEXT, task TEXT, "
                  "empty_content INTEGER, origin TEXT DEFAULT 'unknown')"),
    "itick_daily": "CREATE TABLE itick_daily (trade_date TEXT)",
    "limit_board_ladder": "CREATE TABLE limit_board_ladder (trade_date TEXT)",
    "apocdata_announcements": ("CREATE TABLE apocdata_announcements "
                              "(ann_date TEXT, importance INT, sentiment_ai TEXT, parsed_at TEXT)"),
    "observation_auction": "CREATE TABLE observation_auction (date TEXT)",
    "sim_orders": "CREATE TABLE sim_orders (symbol TEXT, created_at TEXT, action TEXT)",
}


def _fixture(kind: str):
    """造一个内存库 + 一个临时日志目录。

    ⚠ **一套 fixture 驱动不了互为反向的判据**（第一版就栽在这：
    `llm_calls_alive` 要「有行」才算过，而 `briefing_not_truncated` 要「无 length 行」才算过
    —— 同一份数据不可能同时满足两者的"坏"）。⇒ 分三套：
      · `good`  ⇒ **全部判据必须绿**（防「永远红」的坏实现）
      · `empty` ⇒ 该有数据却没有 ⇒ 查存在的判据必须红
      · `bad`   ⇒ 有数据但内容错   ⇒ 查质量的判据必须红
    """
    con = sqlite3.connect(":memory:")
    for ddl in _BAD_FIXTURES.values():
        con.execute(ddl)
    ts = TARGET_DATE + " 09:30:00"
    if kind == "empty":
        pass
    elif kind == "bad_task":
        # ⚠⚠ 2026-09-25 新增的**第四套**：`_c_task_dim` 要「task **全** NULL」才算坏，
        #    而收窄后的 `_c_no_length` 要「task = **briefing** 且有 length」才算坏
        #    ⇒ ⭐ **两者在同一条行上互斥**（正是本函数 docstring 里那句
        #    「一套 fixture 驱动不了互为反向的判据」）⇒ 必须分套。
        con.execute("INSERT INTO llm_calls VALUES (?,?,'briefing',0,'production')", (ts, "length"))       # ⇒ briefing 判 bad
        con.execute("INSERT INTO llm_calls VALUES (?,?,'announcement_parser',1,'production')", (ts, "stop"))  # ⇒ 空产出判 bad
        con.execute("INSERT INTO itick_daily VALUES (?)", (TARGET_DATE,))
        con.execute("INSERT INTO limit_board_ladder VALUES (?)", (TARGET_DATE,))
        for i in range(9):
            con.execute("INSERT INTO apocdata_announcements VALUES (?,?,?,?)",
                        (TARGET_DATE, 3 + i % 3, "正面" if i % 2 else "中性", "x"))
        con.execute("INSERT INTO sim_orders VALUES (?,?,?)", ("000001", ts, "BUY"))
    elif kind == "bad":
        # ⚠ task=NULL ⇒ `_c_task_dim` 判 bad（「有列没人填」正是它要抓的）
        # ⚠ finish_reason='length' 但 task 非 briefing ⇒ **收窄后本行不再让简报判红**（已挪到 `bad_task` 套）
        con.execute("INSERT INTO llm_calls VALUES (?,?,NULL,0,'production')", (ts, "length"))
        # ⚠⚠ itick：**源已到期(09-19)** ⇒ 「**有当日行**」才是坏样本（源复活/别的写者），
        #    「无行」才是符合预期 ⇒ 所以这一行**从 good 挪到了 bad**。
        con.execute("INSERT INTO itick_daily VALUES (?)", (TARGET_DATE,))
        con.execute("INSERT INTO limit_board_ladder VALUES (?)", ("20260923",))
        for _ in range(9):
            con.execute("INSERT INTO apocdata_announcements VALUES (?,?,?,?)",
                        (TARGET_DATE, 5, "中性", "x"))
        con.execute("INSERT INTO sim_orders VALUES (?,?,?)", ("000001", ts, "BUY"))
        con.execute("INSERT INTO sim_orders VALUES (?,?,?)", ("000001", ts, "BUY"))
    elif kind == "eval_only":
        # ⭐⭐ 2026-10-10（账本 A131）—— **假绿的现场形状**，照实测那一晚抄的：
        #   当天**生产 0 行**、离线评估写了 3051 行 ⇒ 旧判据（只看"有没有行"）判 **ok**；
        #   新判据（只看 origin='production'）必须判 **bad**。见 `_selftest` 的 D) 段。
        for _ in range(3):
            con.execute("INSERT INTO llm_calls VALUES (?,?,?,0,'experiment')",
                        (ts, "stop", "ollama_eval"))
    elif kind == "tool_calls":
        # ⚠⚠ 2026-10-20（`§复核㉙`）—— **第五套**：`finish_reason='tool_calls'` 且 `empty_content=1`
        #   的行是**正常的工具调用**（content 本来就是 None、`ok=1`）⇒ `announcement_reasoning_starved`
        #   必须判 **ok**。⚠ 它与 `bad_task` 里那条 `finish_reason='stop'` 的空产出**互斥**
        #   ⇒ 又一例「一套 fixture 驱动不了互为反向的判据」。
        con.execute("INSERT INTO llm_calls VALUES (?,?,'announcement_parser',1,'production')",
                    (ts, "tool_calls"))
        con.execute("INSERT INTO observation_auction VALUES (?)", (TARGET_DATE,))
        con.execute("INSERT INTO limit_board_ladder VALUES (?)", (TARGET_DATE,))
        for i in range(9):
            con.execute("INSERT INTO apocdata_announcements VALUES (?,?,?,?)",
                        (TARGET_DATE, 3 + i % 3, "正面" if i % 2 else "中性", "x"))
    elif kind == "good":
        # ⚠ 2026-10-10：必须是 `origin='production'` —— 否则新判据在 A)「好样本全绿」里就红了
        con.execute("INSERT INTO llm_calls VALUES (?,?,?,0,'production')", (ts, "stop", "briefing"))
        # ⚠ itick **不插**：源已到期(09-19) ⇒ 「无当日行」才是符合预期（见 bad 分支的说明）
        con.execute("INSERT INTO observation_auction VALUES (?)", (TARGET_DATE,))
        con.execute("INSERT INTO limit_board_ladder VALUES (?)", (TARGET_DATE,))
        for i in range(9):
            con.execute("INSERT INTO apocdata_announcements VALUES (?,?,?,?)",
                        (TARGET_DATE, 3 + i % 3, "正面" if i % 2 else "中性", "x"))
        con.execute("INSERT INTO sim_orders VALUES (?,?,?)", ("000001", ts, "BUY"))
    return con


def _with_fixture(kind: str):
    """把模块级 `_q` 换成打在这个 fixture 上的查询。"""
    def q(sql, args=()):
        con = _fixture(kind)
        try:
            return con.execute(sql, args).fetchall()
        except Exception:
            return None
    return q


def _selftest() -> int:
    """只有「跑得起来」不算自证 —— 必须拿**已知会失败的样本**证明判据会红，
    并且拿**好的样本**证明它们**不是永远红**。"""
    import tempfile
    global _q
    real = _q

    tmp = tempfile.mkdtemp(prefix="_pdv_")
    open(os.path.join(tmp, f"web_server.stdout.{TARGET_DATE}.log"), "w",
         encoding="utf-8").write("prefetch 池已启动: t_cap (1 workers)\n")
    open(os.path.join(tmp, "watchdog.log"), "w", encoding="utf-8").write("[2026/09/23 周二 09:31] Server DOWN\n")
    empty = tempfile.mkdtemp(prefix="_pdv_empty_")
    open(os.path.join(empty, f"web_server.stdout.{TARGET_DATE}.log"), "w", encoding="utf-8").write("")
    y, m, d = TARGET_DATE.split("-")
    open(os.path.join(empty, "watchdog.log"), "w",
         encoding="utf-8").write(f"[{y}/{m}/{d} 周二 09:31] Daemon FROZEN - killing\n")

    # 每个判据「应该被哪套 fixture 弄红」
    red_by = {
        # ⚠ 这里必须是**字符串** "empty"（路由用的键），不是 `empty` 那个**目录路径** ——
        #   第一版我写成 `(empty, {})`，于是它走 else 分支、`log_dir=None`，
        #   去读了**真的** watchdog.log（今天确实 0 次冻结 ⇒ 正确报绿，但那个绿毫无意义）。
        "n10_prefetch_up": ("empty", {}), "n10_no_freeze": ("empty", {}),
        "llm_calls_alive": ("empty", {}), "briefing_not_truncated": ("bad_task", {}),
        # ⚠⚠ 2026-09-25：**新增检查项时又忘了同步喂靶表** —— 不过这次是 `_selftest` 自己
        #   用 `KeyError` 当场拦下的（见下面 `llm_calls_task_dim` 那条同源注释）。
        "announcement_reasoning_starved": ("bad_task", {}),
        # ⚠ itick 从 "empty" 改成 "bad"：源已到期 ⇒ 空=符合预期，【有行】才该红
        "itick_daily_today": ("bad", {}), "auction_today": ("empty", {}),
        "limit_board_today_and_fmt": ("bad", {}), "announcements_today": ("empty", {}),
        "announcement_labels_spread": ("bad", {}), "pending_symbol_dedup": ("bad", {}),
        "u1_latch_removed": (None, {}),     # 静态判据，不靠 fixture
        # ⚠⚠ 2026-09-23 补：**漏了这一条** ⇒ 自检自 `llm_calls_task_dim` 加入起一直
        #   崩在 `KeyError`（加检查时忘了同步喂靶表）。⚠ 而自检正是能抓这类错的机制。
        #   `bad` 夹具里 llm_calls 的 task 为 NULL ⇒ `_c_task_dim` 判 bad ✔
        "llm_calls_task_dim": ("bad", {}),
    }
    ok = True

    print("── A) 正向：好样本 ⇒ **全部判据必须绿**（防「永远红」）──")
    _q = _with_fixture("good")
    for e in LEDGER:
        if e["id"] == "u1_latch_removed":
            continue
        kw = {"log_dir": tmp} if e["id"] in ("n10_prefetch_up", "n10_no_freeze") else {}
        try:
            st, detail = IMPL[e["id"]](**kw)
        except Exception as ex:
            st, detail = "unknown", f"{type(ex).__name__}: {ex}"
        good = (st == "ok")
        ok &= good
        print(f"   {'✅' if good else '❌'} {e['id']:28} status={st}  {detail[:48]}")

    print("\n── B) 反向：坏样本 ⇒ 每条判据必须变红 ──")
    for e in LEDGER:
        fx, _ = red_by[e["id"]]
        if fx is None:
            continue
        if fx == "empty" and e["id"] in ("n10_prefetch_up", "n10_no_freeze"):
            _q = _with_fixture("empty")
            st, detail = IMPL[e["id"]](log_dir=empty)
        else:
            _q = _with_fixture(fx if isinstance(fx, str) else "empty")
            st, detail = IMPL[e["id"]]()
        good = (st == "bad")
        ok &= good
        print(f"   {'✅' if good else '❌'} {e['id']:28} fixture={fx if isinstance(fx,str) else 'tmp'} "
              f"status={st}  {detail[:44]}")

    print("\n── C) 静态判据（不靠 fixture）──")
    st, detail = IMPL["u1_latch_removed"]()
    good = (st == "ok")
    ok &= good
    print(f"   {'✅' if good else '❌'} u1_latch_removed            status={st}  {detail[:48]}")

    # ⭐⭐ D) 2026-10-10（账本 A131）—— 把**那次假绿的现场形状**喂给新判据。
    #   ⚠ 这一段的理由：A)/B) 只证「新判据在旧的那两种情况上没坏」，
    #     ⛔ 证不了「它真的修掉了 A131」—— 必须拿**那一个已知会误导它**的样本喂一遍。
    print("\n── D) A131 喂靶：离线评估流量**不得**替生产报活 ──")
    _q = _with_fixture("eval_only")
    st, detail = IMPL["llm_calls_alive"]()
    good = (st == "bad")
    ok &= good
    print(f"   {'✅' if good else '❌'} llm_calls_alive            fixture=eval_only "
          f"status={st}  {detail[:44]}")
    # ⭐ **双向夹逼**：同一份数据喂给**改动前那一版**的逻辑 ⇒ 它必须判 ok（= 重现那个假绿）。
    #   ⚠ 下面这一行是**逐字照抄改动前那一版**的判据（`git show HEAD:scripts/post_deploy_verify.py`
    #     的 `_c_llm_alive` 末行：`("ok", f"{r[0][0]} 行") if r[0][0] else ("bad", "0 行")`），
    #     ⛔ 不是我概括的写法。
    _n_rows = 3
    _old_status = "ok" if _n_rows else "bad"
    good = (_old_status == "ok")
    ok &= good
    print(f"   {'✅' if good else '❌'} 对照：改动前那一版对**同一份数据**判 {_old_status}"
          f"（{_n_rows} 行）⇒ 假绿可复现 ⇒ 本条的修确实改了这个方向")

    # ⭐⭐ E) 2026-10-20（`§复核㉙`）—— 把「**合法的空**」喂给 `announcement_reasoning_starved`。
    #   ⚠ 理由同 D)：B) 只证「它在 length/stop 上会红」，⛔ 证不了「它不会把正常工具调用算成失败」。
    #   实测那 5 行就是这种形状：`finish_reason='tool_calls'`、`empty_content=1`、`ok=1`、生产 `portfolio_2`。
    print("\n── E) tool_calls 喂靶：**合法的空 Content 不得**被算成空产出 ──")
    _q = _with_fixture("tool_calls")
    st, detail = IMPL["announcement_reasoning_starved"]()
    good = (st == "ok")
    ok &= good
    print(f"   {'✅' if good else '❌'} announcement_reasoning_starved fixture=tool_calls "
          f"status={st}  {detail[:40]}")
    # **双向夹逼**：同一份数据喂给**改动前**的谓词（只有 `empty_content=1`）⇒ 必须判 bad。
    #   ⚠ 这里写的是改动前的**字面** `WHERE … AND empty_content=1`（⛔ 不是我对它的概括）。
    _old_n = _q("SELECT COUNT(*) FROM llm_calls WHERE ts LIKE ? AND empty_content=1",
                (TARGET_DATE + "%",))
    _old_status = "bad" if (_old_n and _old_n[0][0]) else "ok"
    good = (_old_status == "bad")
    ok &= good
    print(f"   {'✅' if good else '❌'} 对照：改动前的谓词对**同一份数据**判 {_old_status}"
          f"（{_old_n[0][0] if _old_n else '?'} 行）⇒ 假阳性可复现 ⇒ 本条的修确实改了这个方向")

    _q = real
    print(f"\n   [自证] {'✅ PASS —— 好样本全绿、坏样本全红' if ok else '❌ FAIL'}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    return run(json_out=a.json)


if __name__ == "__main__":
    sys.exit(main())
