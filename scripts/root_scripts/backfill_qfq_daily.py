"""前复权日线回补 — Baostock adjustflag="2" 前复权日线, 修 ML 训练收益跨除权除息污染。

问题(复权 bug): train_on_real_data 从 market_data.db stock_daily(不复权) 读日线,
FeatureEngineer 的 ret_1d/ret_5d/ret_1m 用 close.pct_change 计算收益, 跨除权除息日
(高送转 10转10 等)会出假 ±50% 收益, 污染特征+标签。前复权日线让 close 序列连续, 收益正确。

落库: market_data.db 的 stock_daily_qfq 表(与 stock_daily 同 schema)。
      train_on_real_data 已改为优先读此表(有足够行数时), 否则回退 stock_daily。

用法:
    python backfill_qfq_daily.py              # 回补训练池前复权日线(近 750 天)
    python backfill_qfq_daily.py --days 1500  # 扩展到 4 年(分块+可续+重试)
    python backfill_qfq_daily.py --init       # 初始化表
    python backfill_qfq_daily.py --limit 200  # 只回补前 200 只
"""

import argparse
import os
import sys
import sqlite3
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
# ⚠ 2026-09-25 加：**只为可测而留的覆盖点** —— 设了 `FINAGENT_QFQ_DB` 才转向。
#   动因：`W29` 的修法（锁异常不再中止整轮）**必须喂靶自证**，而本项目准则是
#   「**自证不得碰生产**」（同族记忆 `work-style-self-proof-must-not-touch-prod`）。
#   ⇒ 测试用一个临时库把锁竞争造出来。⛔ 不设该变量时行为**逐字不变** ⇒ 生产零影响。
DB = os.environ.get("FINAGENT_QFQ_DB", DB)


def write_chunk_retry(conn, rows, code, cs, ce, failed, _sleep=time.sleep) -> int:
    """把一块 rows 写进 `stock_daily_qfq`，**锁异常不再是整轮的死刑**（`W29` 修法 (a)）。

    ⚠ 2026-09-25：本文件 `:106` 的注释**自己就写着**被修的那个缺陷 ——
    「`executemany` 直接抛 `database is locked` 并**中止整轮**」。实测后果：`stock_daily_qfq`
    在 09-22/23/24 各缺 ~4,650 行（写在 `15*` 段之后中断 ⇒ 沪市/创业板/科创整段没有）。

    ## 形状与理由

    - **只对「锁/忙」类的 `sqlite3.OperationalError` 重试**（退避 2/4/8s），共 4 次；
      仍失败 ⇒ 把 `code` 记进 `failed` 并**返回 0（继续下一块）**，⛔ **不中止整轮**。
      ⭐ `INSERT OR IGNORE` **幂等** ⇒ 「跳过」**不丢数据**：重跑本脚本即补齐
      —— 这也让 `:181` 那句「重跑本脚本会自动重试」在**机制上**成立（此前只是句安慰话）。
    - ⛔ **非锁类异常一律 re-raise**（⛔ 不许顺手把真 bug 吞掉）。
    - ⚠ **失败后显式 `rollback()`**（这条是连锁推出来的）：失败的事务留在连接上，
      后续写会以「cannot start a transaction within a transaction」继续失败
      ⇒ 那等于把**一次**中断变成**永久**中断。

    ⭐ 抽成模块级函数**只为可测**：测试要在**临时库**上把锁竞争造出来
    （本项目准则：**自证不得碰生产**），而它仍是被 `_fill` 调用的**同一份真代码**（⛔ 不是副本）。
    """
    for _w in range(4):
        try:
            before = conn.total_changes
            conn.executemany(
                "INSERT OR IGNORE INTO stock_daily_qfq "
                "(code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                rows)
            conn.commit()
            # 实际插入行数(IGNORE 跳过的已存在行不计), 而非拉取行数。
            return conn.total_changes - before
        except sqlite3.OperationalError as e:
            _msg = str(e).lower()
            if "locked" not in _msg and "busy" not in _msg:
                raise                      # ⛔ 非锁类：立刻抛，别吞
            try:
                conn.rollback()
            except Exception:
                pass
            if _w == 3:
                print(f"  ⚠ {code} {cs}~{ce} 写锁竞争 4 次仍失败 ⇒ 跳过本块（重跑可补齐）", flush=True)
                if code not in failed:
                    failed.append(code)
                return 0
            _sleep(2 ** (_w + 1))
    return 0


def _default_codes() -> list[str]:
    # 全宇宙(与 train_on_real_data 训练口径一致): stock_daily 里所有 A 股。
    # 旧实现只回补 TrainingDataPipeline().symbols(~119 只训练池), 导致 stock_daily_qfq
    # 覆盖率 1.7%, train_on_real_data 永远回退不复权 stock_daily(除权除息污染收益)。
    # 2026-08-28 改: 直接读 stock_daily 全宇宙, 让 qfq 覆盖≈100% 后模型切前复权。
    try:
        conn = sqlite3.connect(DB)
        codes = [r[0] for r in conn.execute(
            "SELECT DISTINCT code FROM stock_daily WHERE close>0 ORDER BY code").fetchall()]
        conn.close()
        if codes:
            return codes
    except Exception:
        pass
    try:
        from src.ml.trainer import TrainingDataPipeline
        return TrainingDataPipeline().symbols
    except Exception:
        return ["600519", "000858", "300750", "601318", "600036"]


def init_table():
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock_daily_qfq (
            code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL,
            pre_close REAL, volume REAL, amount REAL, change_pct REAL, turnover REAL,
            total_mv REAL, circ_mv REAL, pe_ttm REAL, pb REAL,
            PRIMARY KEY (code, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_qfq_date ON stock_daily_qfq(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_qfq_code ON stock_daily_qfq(code)")
    conn.commit()
    conn.close()
    print("表 stock_daily_qfq 已就绪")


def _iso_date(d) -> str:
    """baostock _query 返回 date 为 YYYYMMDD(无横杠), 统一转 YYYY-MM-DD。

    08-29 实锤: stock_daily_qfq.date 全为 YYYYMMDD, 而 money_flow_daily/index_daily/
    板块缓存/市场状态全用 YYYY-MM-DD → 重训时所有按日期 join 的特征(资金流/板块/市场)
    静默归零(main_net_ratio 全 0, sector_ret 全 0)。此处统一转 ISO, 与 stock_daily 对齐。
    """
    d = str(d)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 and "-" not in d else d


def backfill(codes, days, limit, sleep=0.3, chunk_days=750, retries=3) -> dict:
    """分块 + 可续 + 重试的前复权日线回补。

    08-29 实测: baostock 前复权(qfq)查询耗时随窗口超线性增长(2年~5s, 4年~50s),
    且 4 年窗口频繁触发 10002007 网络超时(30s), 直接拉 4 年会让 6859 只 × 50s ≈ 40h
    且大量超时失败。根因 = baostock 服务端 qfq 复权计算对窗口长度超线性。

    但已实测 qfq 复权基准 = 「今天」而非「查询窗口终点」(600519 用 2 年窗口 vs
    1 月窗口查同一天, close 完全相等), 故可按 ~2 年(750 天)分块拼接, 块间价格连续。

    可续: 每股先查已有 MIN(date), 若 ≤ 目标起始日则跳过(已覆盖), 中断后重跑自动续传。
    重试: 每块失败最多重试 retries 次, 退避 5s/10s/15s。
    """
    from src.data.sources.baostock_client import get_qfq_daily, BaostockQueryError

    codes = list(dict.fromkeys(codes))[:limit]
    # 以 stock_daily 最新交易日为「应到」终点(而非 date.today(), 周末/节假日不会误判为缺数据)。
    _c = sqlite3.connect(DB)
    end_s = _c.execute("SELECT MAX(date) FROM stock_daily").fetchone()[0]
    _c.close()
    end = datetime.strptime(end_s, "%Y-%m-%d").date()
    target_start = end - timedelta(days=days)
    target_s = target_start.strftime("%Y-%m-%d")
    print(f"回补 {len(codes)} 只前复权日线 (目标起始 {target_s} ~ {end_s}, 分块 {chunk_days} 天)...")

    conn = sqlite3.connect(DB)
    # ★ 2026-09-22：5s → 120s。本文件是**有调度的长跑写者**（scheduler 16:30 的 qfq_daily
    #   走的就是它），而 5s 在这套「多写者共用 market_data.db」的架构下必然失败：
    #   实测当天 13:0x 那次 `--days 5` 就撞上另一个回补进程的写事务，
    #   `_fill` 的 `executemany`（本文件 :128）直接抛 `database is locked` 并**中止整轮**，
    #   09-21 只写到 2,230/6881 就停了。
    #   ⚠ 这是本会话同类修复的**第 6 处**（前 5 处：tqsdk / auction_collector /
    #     zzshare_semantic_collector / universe / short_term_sentiment×3）。
    #   ⚠ 全仓 `busy_timeout=5000` 仍有 54 处 —— 按既有定调**不盲改**：
    #     只读探针/一次性脚本 5s 无妨，**只有有调度的写者才需要抬**。
    conn.execute("PRAGMA busy_timeout=120000")
    total = ok = skipped = 0
    failed = []
    # ⭐ 2026-09-28：与 `failed` **分开**的一桶 —— 「源侧本来就没有数据」（⛔ 不是故障）
    no_data = []
    # ⭐ 2026-10-15：第三桶 —— 「抓取成功、无新行」（= 停牌股 / 已覆盖）（⛔ 不是故障，见 `:261` 后的注释）
    covered = []

    def _fill(code: str, seg_start, seg_end):
        """填 [seg_start, seg_end) 区间, 分块 + 重试。

        ⭐⭐ 2026-09-28 改（⚠ 这是本任务**空转数小时**的根因）：
          **旧形状**：`try: df = get_qfq_daily(...) except: df = None`，
          然后 `if df is not None and len(df): break` ⇒ ⭐ **空 df 落进重试**，每块白睡 `5+10+15 = 30s`。
          ⚠ 而「空 df」有两种完全不同的成因，旧形状把**两者都当成失败**：
            · **失败**（会话不可用 / error_code!=0 / 响应错位 / 读超时）⇒ **该重试** ✓
            · ⭐ **成功但该品种没有数据**（实测 `sz.160613` 的 LOF：`err=0 msg=success rows=0`，
              baostock 也确实不认识它）⇒ **重试一万次还是 0 行** ⇒ 纯粹烧时间
          ⭐ **新契约（客户端的 `get_qfq_daily` 已改）**：**不抛 = 成功** ⇒
            · 抛 `BaostockQueryError` ⇒ 退避重试
            · **不抛**（哪怕 0 行）⇒ **立刻 break**
          ⇒ 实测成本：单只 **32.4s → ~1.2s**（单次调用本身的耗时）。

        Returns: `(added, n_no_data, had_error)` —— ⭐ `n_no_data` = 本只票里「成功但 0 行」的块数，
          ⚠ **单独计数**（⛔ 不混进 `failed`）：否则下一轮的人读到「失败 166 只」
          会去修一个**不存在**的故障。
          ⭐ 2026-10-15 加 `had_error`：**本只票里有没有哪一块把 `retries` 次全用光**（= 真抓取失败）。
          ⚠ 为什么要它：抓取**成功**、但返回的每一行都被 `INSERT OR IGNORE` 吞掉（= 已存在）
          ⇒ `added=0` 且 `nd=0` ⇒ 旧形状落进 `failed` —— ⭐ 而这**不是失败**：
          停牌股（`volume=0`）本就无 qfq 行、**已覆盖**的票本就无新行。
          ⛔ 因此调用方按「**是否抛过**」分流，⛔ **不查 `volume`**
          （⚠ `tests/test_qfq_nodata_not_retried.py` 的夹具表**没有 volume 列**）。
        """
        added = 0
        n_no_data = 0
        had_error = False
        # ⭐⭐ 2026-11-05（用户「全部按推荐」⇒ `W29` 末句那笔「要不要把『一次事务』并进生产件」= 做）：
        #   **取数阶段 0 次写锁，最后集中写**。
        #   ⚠ 下面引的 23.25 s/只 与 0.282 s/只 是**转述**账本 `W29` 2026-11-02 那笔的实测
        #     （`logs/tmp/_mc4/_w29_backfill_oneshot_20261102.py`），⛔ 不是我本笔复算的。
        #   ⚠ 旧形状把 `write_chunk_retry` 放在**取数循环里** ⇒ 每块取完立刻 commit，
        #     于是「持写锁」与「等 baostock 网络」交叠 —— 实测 `--codes <947 只> --days 30`
        #     **23.25 s/只**（6 分钟只补 16/947），而**同一个** `get_qfq_daily` 单独计时
        #     **0.10–1.05 s** ⇒ 慢的是**争锁**、⛔ 不是取数。
        #     换形状后同规模实测 **267 s / 947 只 = 0.282 s/只（82.5×）**，`+929` 行、无一错段。
        #   ⚠ 代价（准则 15：修一个故障会拆掉一条隐性路径）：**崩在中途时，本只票一行都不落**
        #     （旧形状会留下已 commit 的块）⇒ 代价 = 重跑时**这一只票**要重新取数；
        #     而 `INSERT OR IGNORE` 幂等 + 续传按 `MIN/MAX(date)` 判 ⇒ 数据面**不丢**。
        pending = []          # [(rows, cs, ce), ...] —— 先攒、后写
        cs_ = seg_start
        while cs_ < seg_end:
            ce_ = min(cs_ + timedelta(days=chunk_days), seg_end)
            cs, ce = cs_.strftime("%Y-%m-%d"), ce_.strftime("%Y-%m-%d")
            df = None
            for attempt in range(retries):
                try:
                    df = get_qfq_daily(code, cs, ce)
                except BaostockQueryError:
                    df = None                    # ⭐ 真失败 ⇒ 退避重试
                except Exception:
                    df = None                    # 其它异常：保持旧行为（也重试）
                if df is not None:
                    break                        # ⭐ 不抛就是成功（含 0 行 = 该品种无数据）
                time.sleep(5 * (attempt + 1))
            if df is None:
                had_error = True                 # ⭐ 退避用完还是 None ⇒ 这块**真失败**
            if df is not None and not len(df):
                n_no_data += 1                   # ⭐ 干净的空：不重试、⛔ 不计 failed
            if df is not None and len(df):
                rows = [(code, _iso_date(r["date"]), r["open"], r["high"], r["low"],
                         r["close"], r["pre_close"], r["volume"], r["amount"],
                         r["change_pct"], r["turnover"]) for _, r in df.iterrows()]
                # ⚠⚠ 2026-09-25（用户点头的 `W29` 修法 (a)）：**锁异常不再是整轮的死刑**。
                #   本文件 `:106` 的注释**自己就写着**这个缺陷：「`executemany` 直接抛
                #   `database is locked` 并**中止整轮**」。实测后果：`stock_daily_qfq` 在
                #   09-22/23/24 三天各缺 ~4,650 行（写在 `15*` 段之后中断 ⇒ 沪市/创业板/科创整段没有）。
                #   ⇒ 现在的形状：**只对「锁/忙」类的 `sqlite3.OperationalError` 重试**（退避 2/4/8s），
                #     仍失败就把这只票记进 `failed` 并**继续下一块**（⛔ 不中止整轮）——
                #     `INSERT OR IGNORE` **幂等** ⇒ 「跳过」**不丢数据**：重跑本脚本即补齐
                #     （这也是它 `:181` 那句「重跑本脚本会自动重试」在机制上成立的前提）。
                #   ⛔ **非锁类异常一律 re-raise**（⛔ 不许顺手把真 bug 一起吞掉）。
                #   ⚠ 失败后**显式 `rollback()`**（这条是我推出来的连锁）：失败的事务若留在连接上，
                #     后续写会以「cannot start a transaction within a transaction」继续失败
                #     ⇒ 那等于把**一次**中断变成**永久**中断。
                pending.append((rows, cs, ce))
            cs_ = ce_
        # ⭐ 取数全部完成后才碰写锁（见函数顶部 2026-11-05 那段）。仍逐块写 ——
        #   保留「某一块锁竞争失败不影响其它块」的粒度（⛔ 不合并成一个事务，
        #   否则一块失败 = 本只票整段回滚，比旧形状更糟）。
        for _rows, _cs, _ce in pending:
            added += write_chunk_retry(conn, _rows, code, _cs, _ce, failed)
        return added, n_no_data, had_error

    for i, code in enumerate(codes):
        cur_min, cur_max, s_max = conn.execute(
            "SELECT (SELECT MIN(date) FROM stock_daily_qfq WHERE code=?),"
            "       (SELECT MAX(date) FROM stock_daily_qfq WHERE code=?),"
            "       (SELECT MAX(date) FROM stock_daily WHERE code=?)",
            (code, code, code)).fetchone()
        # 该票「应到」终点 = 它自己在 stock_daily 的最新交易日(退市票不会误拉到 global end 之后)。
        d_should = datetime.strptime(s_max, "%Y-%m-%d").date() if s_max else end
        added = 0
        nd = 0                                    # ⭐ 本只票里「成功但 0 行」的块数
        err = False                               # ⭐ 本只票里有没有【真抓取失败】的块
        if cur_min is None:
            _a, _n, _e = _fill(code, target_start, d_should + timedelta(days=1))  # 全新股: [target_start, d_should]
            added += _a; nd += _n; err |= _e
        else:
            d_min = datetime.strptime(cur_min, "%Y-%m-%d").date()
            d_max = datetime.strptime(cur_max, "%Y-%m-%d").date()
            if d_min > target_start:            # 前端缺口(历史回补): [target_start, d_min)
                _a, _n, _e = _fill(code, target_start, d_min); added += _a; nd += _n; err |= _e
            if d_max < d_should:                # 后端缺口(每日追加): [d_max, d_should] —— 旧版漏了这段
                _a, _n, _e = _fill(code, d_max, d_should + timedelta(days=1)); added += _a; nd += _n; err |= _e
        if added:
            ok += 1
            total += added
        elif nd and added == 0:
            # ⭐⭐ 「该品种在源侧本来就没有数据」—— ⛔ **不计 failed**（它不是故障）。
            #   ⚠ 实测：宇宙里 `160xxx` LOF 85 只 + `161xxx` 81 只属此类；
            #   旧版把它们记进 `failed` ⇒ 日志写「失败 166 只」⇒ 下一轮的人会去修不存在的故障。
            no_data.append(code)
        elif err:
            # ⭐⭐ 2026-10-15：**只有真抓取失败才进 `failed`**（= 退避用完仍是 None）。
            #   ⚠ 旧形状把「抓取成功但无新行」也倒进这里 ⇒ 停牌股（`volume=0`，本就无 qfq 行）
            #     与「已覆盖」的票被日日记成「失败 9 只」。
            #   证据 + 双向判据：`docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`。
            failed.append(code)
        elif cur_min is not None and cur_min <= target_s and cur_max >= s_max:
            skipped += 1  # 前后都覆盖, 跳过
        else:
            # ⭐ 第三种形状（2026-10-15 命名）：**抓取成功、却一行新行都没有**。
            #   ⚠ 成因**只有两个**，⛔ 都不是故障：
            #     · **停牌股**：源（baostock）只出成交日 ⇒ 停牌日无 qfq 行（本就不该有）；
            #     · **已覆盖**：返回的行全被 `INSERT OR IGNORE` **幂等**吞掉（数据已在表里）。
            #   ⭐ 因此既 ⛔ 不进 `failed`（不是故障），也 ⛔ 不进 `skipped`（`skipped` 那条
            #     是**不抓取**的快速路径，两者若合并会让「跳过」这个数说不清）。
            covered.append(code)
        if (i + 1) % 50 == 0 or i + 1 == len(codes):
            print(f"  [{i+1}/{len(codes)}] {code}: +{added} rows "
                  f"(累计 {total}, 跳过 {skipped}, 无数据 {len(no_data)}, "
                  f"无新行 {len(covered)}, 失败 {len(failed)})")
        time.sleep(sleep)

    conn.close()
    print(f"\n完成: {ok}/{len(codes)} 只新增, 跳过 {skipped} 只(窗口已覆盖), 累计 {total} 行")
    print(f"⭐ 源侧无数据 {len(no_data)} 只（⚠ **不是故障**，⛔ 重跑也不会变；"
          f"如要可见，见客户端日志的 no_data 行）")
    print(f"⭐ 抓取成功但无新行 {len(covered)} 只（⚠ **不是故障**：停牌股 / 已覆盖；"
          f"证据见 docs/audit-20261015/qfq-gap-is-suspension-not-gap.md）")
    if failed:
        print(f"失败 {len(failed)} 只(重跑本脚本会自动重试): {failed[:50]}")
    else:
        print("✅ 失败 0 只")
    return {"ok": ok, "rows": total, "skipped": skipped,
            "no_data": no_data, "covered": covered, "failed": failed}


def stats():
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    codes = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily_qfq").fetchone()[0]
    conn.close()
    print(f"stock_daily_qfq 累计: {rows} 行, {codes} 只")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Baostock 前复权日线回补")
    p.add_argument("--init", action="store_true")
    p.add_argument("--codes", type=str, default="")
    p.add_argument("--days", type=int, default=750)
    p.add_argument("--limit", type=int, default=10000)  # 默认全宇宙(6838只); 用 --limit 限只数
    p.add_argument("--stats", action="store_true")
    args = p.parse_args()

    init_table()
    if args.stats:
        stats()
    elif args.init:
        stats()
    else:
        codes = ([c.strip() for c in args.codes.split(",") if c.strip()]
                 if args.codes else _default_codes())
        backfill(codes, args.days, args.limit)
        stats()
