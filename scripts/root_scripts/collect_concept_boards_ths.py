"""采集同花顺概念板块成分 → 落库 stock_board_concept 表(src='ths')。

背景(2026-09-12): 东财 push2 在校园网被 IP 级封禁(连接 reset, 浏览器也救不了);
同花顺概念成分分页走 `q.10jqka.com.cn/gn/detail/field/{field}/order/desc/page/{p}/ajax/1/code/{code}`,
由 chameleon v1.7 JS 防爬(普通 requests 拿不到有效 v cookie → 401/403)。
但**真实浏览器执行 JS 能自动过 chameleon**(实测: 系统 Edge headless + 正常 Chrome UA
对 AJAX 端点返回 200, page2 首行序号=11)。故用 Edge headless --dump-dom 逐页抓成分。

硬限频(实测逆向): 同 IP 连续 ~4 个 q.10jqka 请求后, 第 5 个起返回 chameleon 挑战页(27KB,
不 auto-resolve, --virtual-time-budget 45s 也解不了, 是**真实时间冷却**), 冷却 >60s。
故脚本内建节流: 每 RATE_LIMIT 个请求(主页+AJAX 都算)冷却 COOLDOWN 秒; 命中挑战页则
重置计数 + 冷却 + 重试(单页 MAX_RETRY 次)。全量 375 概念 × ~1500 页 ≈ 10-13h, 跨多日,
配 cron 周期重拉 + **内核级锁**防并发双跑(同 fund_holdings 抗封禁回补方案)。
⚠ 2026-10-05 起锁改用 `src/utils/resource_lock.py`(内核 `msvcrt`), 取代原手写 PID 文件锁。

要点:
- 概念列表: akshare stock_board_concept_name_ths()(约 375 个, 走 gn/index 端点, requests 即可)。
- 页数: requests 抓主页 `q.10jqka.com.cn/gn/detail/code/{code}/` 的 `page_info`(1/N), 顺带拿 page1 成分。
- 后续页: Edge headless --dump-dom 逐页抓(唯一过 chameleon 的零依赖途径)。
- 落库 stock_board_concept(code, concept_name, src='ths'), INSERT OR IGNORE 幂等。
- 进度表 _concept_board_progress 记完成概念, --resume 跳过。

用法:
    python collect_concept_boards_ths.py --only 机器人,AI算力      # 试跑指定概念
    python collect_concept_boards_ths.py --limit 10 --resume      # 首批 10 个续跑
    python collect_concept_boards_ths.py --limit 20 --max-pages 5 --resume  # 每天抓一点(小批+限页)
    python collect_concept_boards_ths.py --resume                 # 全量续跑(跳过已完成)
    python collect_concept_boards_ths.py --snapshot --limit 20 --max-pages 5  # 每日PIT快照轮转(缺口2)
"""
import argparse
import os
import re
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, '.')

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from bs4 import BeautifulSoup

# ⭐ 2026-10-05（账本 `O2`/`38`）：内核级准入闸门（取代本文件原来那份手写 PID 锁）。
#    ⚠ 锁域 = 常量（该限频源）；理由与代价写在 `main()` 里那段注释。
from src.utils.resource_lock import LOCK_DIR, resource_lock, window_lock_path  # noqa: E402

LOCK_PATH = window_lock_path(LOCK_DIR, "concept_board_ths", "all")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HDR = {"User-Agent": UA}

# 防封禁节流(实测逆向): 同 IP ~4 请求后挑战, 冷却 >60s。
RATE_LIMIT = 4       # 每 burst 的 q.10jqka 请求数(主页 + AJAX 都算)
COOLDOWN = 90        # 挑战冷却秒(60s 实测不足, 取 90 留余量)
MAX_RETRY = 3        # 单页命中挑战的重试次数
MAX_PAGES = 5        # 每概念最多抓几页(主页+后续页): 墙实测稳定只放行前 ~5 页, p6+ 硬封, 别浪费 90s×3 重试
SCHEMA = """
CREATE TABLE IF NOT EXISTS stock_board_concept (
    code TEXT NOT NULL,
    concept_name TEXT NOT NULL,
    src TEXT NOT NULL DEFAULT 'eastmoney',
    PRIMARY KEY (code, concept_name, src)
) WITHOUT ROWID;
"""

# ⚠⚠ 2026-12-06 实测推翻「成分快照」口径：详情页分页按当日涨跌幅降序
#   （field/199112, 默认 desc；实测 10.01/10.00/9.97… 严格递减），
#   前 5 页 = **当天涨幅前 50 名**；p6+ 直接被 chameleon 挑战。
#   ⇒ 本表的 snapshot 是**涨幅样本**，⛔ 不是概念成分 membership。
#   真正的 membership 走 scripts/collect_em_board_membership.py（东财 slist 个股→板块）。
# PIT 样本快照(历史遗留): 每天 append 一版 dated 样本, 供「样本内热度」研究；
# 单表加 date 列 + INSERT OR REPLACE 只能存「最近刷新日」, 无法累积历史(同日进出被覆盖);
# 必须 date 进主键。chameleon 墙限频(4请求/90s冷却) → 每日小批轮转(20概念)。
# 见 docs/leading-theme-data-wall.md 缺口2 与 2026-12-06 的订正。
SNAPSHOT_SCHEMA = """
CREATE TABLE IF NOT EXISTS concept_member_snapshot (
    snapshot_date TEXT NOT NULL,   -- ISO YYYY-MM-DD(采集日)
    code TEXT NOT NULL,
    concept_name TEXT NOT NULL,
    PRIMARY KEY (snapshot_date, code, concept_name)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS _concept_snapshot_state (
    concept_name TEXT PRIMARY KEY,
    last_snapshot_date TEXT        -- 该概念最近一次快照日, 轮转取最旧
);
"""
SEED_DATE = "2026-09-12"  # 现有 stock_board_concept 全量(09-12~13 慢速回补)当初始基线快照


class ChameleonBlocked(Exception):
    """chameleon 挑战 / Nginx forbidden = 命中限频, 需冷却后重试。"""


class HardBlocked(ChameleonBlocked):
    """Nginx forbidden（59B）= IP 级硬封禁；连续出现要停机，⛔ 不是逐页重试。"""


#: 连续 N 个概念被硬封禁 ⇒ 中止本轮（把 IP 从「继续打」里救出来，并让 rc 可见）。
HARD_BLOCK_ABORT = 5


def _parse_rows(html: str) -> list[tuple[str, str]]:
    """从表格 HTML(主页 SSR 或 AJAX 片段)抽 (代码, 名称) 列表。"""
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tr in soup.select("table.m-table tbody tr"):
        tds = tr.find_all("td")
        if len(tds) >= 3:
            code = tds[1].get_text(strip=True)
            name = tds[2].get_text(strip=True)
            if re.fullmatch(r"\d{6}", code) and name:
                out.append((code, name))
    return out


def _is_hard_blocked(html: str) -> bool:
    """Nginx forbidden(59B, 含 IP) = IP 级硬封禁。主页/AJAX 都查这个。"""
    return "nginx forbidden" in html.lower()


def _is_challenge(html: str) -> bool:
    """chameleon 挑战页(27KB JS) = 限频升级。仅用于 AJAX 片段判断:
    主页 SSR 会**合法引用** `chameleon.1.7.min.js` script 标签(实测主页含 'chameleon'),
    故主页不能用此判据, 否则恒误判。"""
    return "chameleon" in html.lower()


def _concept_list(ak) -> list[tuple[str, str]]:
    df = ak.stock_board_concept_name_ths()
    name_col = next((c for c in df.columns if "名称" in c or "name" in str(c).lower()), df.columns[0])
    code_col = next((c for c in df.columns if "代码" in c or "code" in str(c).lower()), df.columns[1])
    return [(str(r[name_col]).strip(), str(r[code_col]).strip()) for _, r in df.iterrows()]


def _page_count_and_page1(code: str) -> tuple[int, list[tuple[str, str]]]:
    """requests 抓主页 → (总页数 N, page1 成分)。主页 SSR 无需 chameleon。"""
    import requests
    url = f"http://q.10jqka.com.cn/gn/detail/code/{code}/"
    r = requests.get(url, headers=HDR, timeout=20)
    html = r.text or ""
    if _is_hard_blocked(html):
        raise HardBlocked("主页被挡")
    if r.status_code != 200:
        raise RuntimeError(f"主页 HTTP {r.status_code}")
    m = re.search(r"page_info[^>]*>\s*1/(\d+)", html)
    n = int(m.group(1)) if m else 1
    rows = _parse_rows(html)
    return n, rows


def _edge_ajax_page(code: str, page: int) -> list[tuple[str, str]]:
    """Edge headless --dump-dom 抓 AJAX 分页(过 chameleon)。命中挑战则抛 ChameleonBlocked。"""
    url = (f"http://q.10jqka.com.cn/gn/detail/field/199112/order/desc/"
           f"page/{page}/ajax/1/code/{code}")
    cmd = [EDGE, "--headless=new", "--disable-gpu", "--no-sandbox",
           "--disable-dev-shm-usage", f"--user-agent={UA}",
           "--virtual-time-budget=12000", "--dump-dom", url]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=45)
        html = p.stdout.decode("utf-8", errors="ignore")
    except subprocess.TimeoutExpired:
        raise ChameleonBlocked("Edge 超时(挑战页挂起)") from None
    if _is_hard_blocked(html):
        raise HardBlocked("Edge 硬封禁")
    if _is_challenge(html):
        raise ChameleonBlocked("chameleon 挑战")
    return _parse_rows(html)


def _cooldown(why: str, sec: int) -> None:
    print(f"  [冷却] {why} → sleep {sec}s", flush=True)
    time.sleep(sec)


def _done(conn) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT concept_name FROM _concept_board_progress").fetchall()}




def main() -> int:
    """⚠ 2026-09-26（账本 `W49`）：返回值从 `None` 改成**退出码** —— 见本函数末尾的注释。

    原来 `main()` 返回 `None`，而 `if __name__ == "__main__": main()` **不接返回值**
    ⇒ ⭐ **`fail > 0`（部分概念采集失败）仍然退 0** ⇒ 计划任务把这个「部分失败」
    记成 `LastTaskResult=0` = **成功**。
    ⚠ 作用域要写准（取证分身补的边界）：**未捕获异常仍会退 1** —— 所以这条缺陷是
    「**部分失败被报成成功**」，⛔ 不是「任何失败都报成功」。
    """
    import requests
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-pages", type=int, default=MAX_PAGES,
                    help="每概念最多抓几页(默认 5, 墙稳定只放行前 ~5 页; 传大数可全量)")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--snapshot", action="store_true",
                    help="PIT 快照模式: 按最久未快照轮转取 limit 概念重采, 落 concept_member_snapshot(dated)")
    args = ap.parse_args()

    # ⭐ 2026-10-05（账本 `O2`/`38`）：**内核级准入闸门**，取代手写 PID 文件锁。
    #   ⚠ 旧实现（`os.path.exists` → 读 PID → `tasklist` 判活 → 删陈旧 → `open(x)`）的两个失效方向，
    #     见 `src/utils/resource_lock.py` 的模块 docstring：
    #     ① 残余竞态「先删后建」⇒ **双方都持锁**（`tests/test_lock_stale_delete_race_is_closed.py` 证过）；
    #     ② **PID 复用** ⇒ 锁永不释放 ⇒ **采集被静默跳过** —— ⚠ 本脚本日志里逐字有这一行：
    #        `[锁] 已有回补进程 PID=19960 在跑, 本次退出。`
    #   ⇒ 换成内核锁：**原子** + **进程死亡由 OS 自动释放** ⇒ 两个方向一起关掉。
    #   ⚠ 锁域 = **常量**（该限频源本身），⛔ 不按日期 —— 两个入口（每日 `--snapshot` 与手动
    #     全量回补）打的是**同一个 chameleon 限频源**；按日期分域会让它们并发 ⇒ **封禁风险**。
    #     ⚠ 代价（照实，⛔ 不掩盖）：相撞时跳过的那一方，**当天的 PIT 快照永久缺失**
    #     （事后补的快照是【当天】的成员，⛔ 不是那一天的）⇒ ⭐ **所以「跳过」必须看得见** = 退出码 3。
    with resource_lock(LOCK_PATH, timeout_s=0.0) as got:
        if not got:
            print("[锁] 该限频源已被另一实例持有 ⇒ 本次跳过（⛔ 未采任何数据）。"
                  "若要补今天这次快照，等对方结束后重跑 concept_board_daily.bat。"
                  f" 锁文件: {LOCK_PATH}", flush=True)
            return 3
        return _collect(args)


def _collect(args) -> int:
    """采集主循环。⚠ 2026-10-05（账本 `O2`/`38`）从 `main()` **原样搬出来** ——

    唯一的理由是：让 `resource_lock` 这个 contextmanager 能包住**全程**（见 `main()`）。
    ⛔ 逻辑一个字未改（对照迁移前的 `git show HEAD:collect_concept_boards_ths.py` 可逐行核）。
    """
    # ⚠ `ak` 原来 import 在 `main()` 里，搬出来后必须自己 import 一次。
    import akshare as ak
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.executescript(SCHEMA)
    conn.execute("""CREATE TABLE IF NOT EXISTS _concept_board_progress (
        concept_name TEXT PRIMARY KEY, updated_at TEXT)""")
    if args.snapshot:
        conn.executescript(SNAPSHOT_SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM concept_member_snapshot").fetchone()[0] == 0:
            conn.execute(
                "INSERT OR IGNORE INTO concept_member_snapshot "
                "SELECT ?, code, concept_name FROM stock_board_concept WHERE src='ths'",
                (SEED_DATE,))
            conn.execute(
                "INSERT OR IGNORE INTO _concept_snapshot_state "
                "SELECT concept_name, ? FROM (SELECT DISTINCT concept_name "
                "FROM stock_board_concept WHERE src='ths')",
                (SEED_DATE,))
            nseed = conn.execute("SELECT COUNT(*) FROM concept_member_snapshot").fetchone()[0]
            print(f"[基线] 初始快照 seed {SEED_DATE} 全量 {nseed} 行", flush=True)
    conn.commit()

    # ⚠ 2026-09-26（`W49`）：`fail` 必须**在 try 之前**绑好。
    #   原来它在 `try:` 之内（下面 `total_rows = fail = 0`）⇒ 若 `_concept_list` 在它
    #   之前抛异常，末尾那句 `return 1 if fail else 0` 就会 `UnboundLocalError`。
    #   ⭐ **实测可达性**：⚠ **其实到不了** —— 那条路径上异常会**继续传播**，
    #   `finally` 之后**不会执行 return**（rc 仍由 traceback 给 1）。
    #   ⇒ ⭐ 所以这只是**防御性**的写法（让「fail 已定义」不依赖 try 内的控制流），
    #   ⛔ 不是「修了一个真实的 UnboundLocalError」—— 别把它记成修了那个。
    fail = 0
    try:
        concepts = _concept_list(ak)
        if args.only:
            want = set(args.only.split(","))
            concepts = [(n, c) for n, c in concepts if n in want]
        if args.snapshot:
            # PIT 轮转: 按最久未快照(无记录=最旧)排序, 取 limit 个重采
            state = {r[0]: r[1] for r in conn.execute(
                "SELECT concept_name, last_snapshot_date FROM _concept_snapshot_state")}
            todo = sorted(concepts, key=lambda nc: state.get(nc[0], ""))
            if args.limit:
                todo = todo[:args.limit]
        else:
            done = _done(conn) if args.resume else set()
            todo = [(n, c) for n, c in concepts if n not in done]
            if args.limit:
                todo = todo[:args.limit]
        print(f"概念 {len(concepts)} 个, 待采 {len(todo)} 个"
              f"{' (snapshot 轮转)' if args.snapshot else ''}", flush=True)

        total_rows = fail = 0
        reqs = 0   # 距上次冷却的 q.10jqka 请求数(主页+AJAX 都算)
        t0 = time.time()
        hard_streak = 0
        aborted = False
        for i, (name, code) in enumerate(todo):
            # ⭐ 逐概念取日期：全量轮转跨午夜时，落库日必须是**该概念实际被抓的
            # 日历日**，不是整轮开始日（否则 23:30 起跑、次日 10:00 抓的成员会被
            # 标成前一天 = 逐日重放失真）。
            snap_day = time.strftime("%Y-%m-%d") if args.snapshot else None
            try:
                if reqs >= RATE_LIMIT:
                    _cooldown(f"节流(已达 {RATE_LIMIT} 次)", COOLDOWN)
                    reqs = 0
                n, rows = _page_count_and_page1(code)   # 主页 1 次
                reqs += 1
                for p in range(2, min(n, args.max_pages) + 1):
                    got = False
                    for attempt in range(MAX_RETRY):
                        if reqs >= RATE_LIMIT:
                            _cooldown(f"节流(已达 {RATE_LIMIT} 次)", COOLDOWN)
                            reqs = 0
                        try:
                            rows += _edge_ajax_page(code, p)
                            reqs += 1
                            got = True
                            break
                        except HardBlocked:
                            # IP 级硬封禁不是「等 90 秒就好」的限频；交给外层
                            # 连续计数，不在单页上烧 3 次冷却。
                            raise
                        except ChameleonBlocked as e:
                            reqs = 0   # 命中限频, 重置计数
                            _cooldown(f"{name} p{p} {e} 第{attempt+1}次", COOLDOWN)
                    if not got:
                        print(f"  {name} p{p} 重试 {MAX_RETRY} 次仍挑战, 跳页", flush=True)
                for c, _ in rows:
                    conn.execute(
                        "INSERT OR IGNORE INTO stock_board_concept(code, concept_name, src) VALUES(?,?,?)",
                        (c, name, "ths"))
                    if args.snapshot:
                        conn.execute(
                            "INSERT OR IGNORE INTO concept_member_snapshot(snapshot_date, code, concept_name) VALUES(?,?,?)",
                            (snap_day, c, name))
                if args.snapshot:
                    conn.execute(
                        "INSERT OR REPLACE INTO _concept_snapshot_state VALUES(?,?)",
                        (name, snap_day))
                else:
                    conn.execute(
                        "INSERT OR REPLACE INTO _concept_board_progress VALUES(?,?)",
                        (name, time.strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit()
                hard_streak = 0
                total_rows += len(rows)
                if i % 5 == 0 or i == len(todo) - 1:
                    el = time.time() - t0
                    print(f"  [{i+1}/{len(todo)}] {name}: {len(rows)} 只 ({n}页) | "
                          f"累计 {total_rows} / 失败 {fail} | {el/60:.1f}min", flush=True)
            except Exception as e:
                conn.rollback()
                fail += 1
                if isinstance(e, ChameleonBlocked):
                    reqs = 0
                if isinstance(e, HardBlocked):
                    hard_streak += 1
                    print(f"  [{i+1}/{len(todo)}] {name}: 硬封禁 "
                          f"{hard_streak}/{HARD_BLOCK_ABORT}", flush=True)
                    if hard_streak >= HARD_BLOCK_ABORT:
                        aborted = True
                        print(f"⛔ 连续 {hard_streak} 个概念被硬封禁 ⇒ 中止本轮；"
                              f"剩余 {len(todo) - i - 1} 个未采。"
                              " 等 IP 冷却后重跑（⛔ 别立即重试）。", flush=True)
                        break
                    continue
                print(f"  [{i+1}/{len(todo)}] {name}: 失败 {type(e).__name__} {str(e)[:60]}", flush=True)

        n = conn.execute("SELECT COUNT(*) FROM stock_board_concept WHERE src='ths'").fetchone()[0]
        nc = conn.execute("SELECT COUNT(DISTINCT concept_name) FROM stock_board_concept WHERE src='ths'").fetchone()[0]
        nstk = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_board_concept WHERE src='ths'").fetchone()[0]
        if args.snapshot:
            nsnap = conn.execute("SELECT COUNT(*) FROM concept_member_snapshot").fetchone()[0]
            nd = conn.execute("SELECT COUNT(DISTINCT snapshot_date) FROM concept_member_snapshot").fetchone()[0]
            print(f"\n完成: 概念={nc} 股票={nstk} 关系行={n} | 快照累积={nsnap}行/{nd}日 | 失败 {fail} | 总耗时 {(time.time()-t0)/60:.1f}min", flush=True)
        else:
            print(f"\n完成: 概念={nc} 股票={nstk} 关系行={n} | 失败 {fail} | 总耗时 {(time.time()-t0)/60:.1f}min", flush=True)
    finally:
        conn.close()

    # ⭐ 2026-09-26（`W49`）：把「部分失败」变成**可被调度器看见**的退出码。
    #   ⚠ 阈值口径：**`fail > 0` 即退 1**（⛔ 不留隐式阈值 —— 若要容忍偶发单只失败，
    #   必须显式给一个常量并说明理由；⚠ 现在没有这样的理由）。
    #   ⚠ 观测面（取证一手）：任务 XML **无 `<RestartOnFailure>`** ⇒ **不会重试**；
    #   全仓 `LastTaskResult` 只有一处 `.bat` 注释 ⇒ **无消费者** ⇒ ⭐ 本改动的收益是
    #   **让那个字段有信息量**（把静默变响），⛔ **不带来自动响应**。
    #   ✅ 2026-10-05：它原来是 `O2` 的活儿 —— 已在**本文件**做掉（见 `main()` 里的 `resource_lock`，
    #   手写 PID 锁整块删除，跳过改为**退出码 3**）⇒ 本条覆盖范围至此含「让静默变响」那一半。
    # ⭐ 2026-12-06：硬封禁连续 5 个概念 ⇒ rc 4（与「部分失败 rc1」「锁跳过 rc3」区分）。
    if aborted:
        return 4
    return 1 if fail else 0

if __name__ == "__main__":
    sys.exit(main())
