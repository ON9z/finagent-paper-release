# -*- coding: utf-8 -*-
"""挂起项 + 三条最高批评 自检 — 把「人肉记得」变成「跑脚本必现」。

存在理由（用户 2026-09-17 明确点出）:
  我反复「做着做着其他就忘了，并且遗漏」。A1-A6 这类挂起项此前只活在对话里 ——
  对话一断就没了。本脚本把总账顶部的 `🚧 活动挂起项` 块 + 用户的三条最高批评
  **变成每轮开工/收工必跑的一道闸**。

用法:
    python scripts/check_pending.py            # 打印挂起项 + 三条批评（人读）
    python scripts/check_pending.py --gate     # 触发条件已满足但未处理 → 退出码 1
    python scripts/check_pending.py --quiet    # 只出退出码（供 hook/cron）

退出码:
    0 = 无「触发条件已满足却仍未处理」的挂起项
    1 = 有（--gate/--quiet 下用于阻塞或告警）
    2 = 总账或挂起块缺失（fail-loud，不静默当"无挂起"）

⚠ 兜底铁律（用户 round-15 批评 9）: 读不到就**报"无数据"，绝不报"正常"**。
   故缺文件 = exit 2 并打印原因，不是静默 exit 0。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "docs", "backlog-master-20260917.md")
BLOCK_START = "## 🚧 活动挂起项"

# ── 用户的三条最高批评（2026-09-13 / 09-15，永久生效）──────────────────────
# 每轮开工前**逐条自问**；这是 pre-flight，不是装饰。
CRITIQUES = [
    ("① 单变量证伪谬误",
     "这个结论是单变量吗？（没控 市值/连板/行业/题材/regime）\n"
     "     单变量证伪 = 「小学第一→高中一定第一」的谬误，已杀死过很多有价值的东西。"),
    ("② 只认「正向选股」为活",
     "我是不是只把「正向/可交易/全市场」当成活？\n"
     "     反向信号 / 回避信号 / 理解层发现 / 窄而真(子集) 都必须单独计价，不能一概归「死」。"),
    ("③ 未先广度扫描就深度测量",
     "下「X失效/死了/被拦/没跑」结论前，跑过那一行 grep 了吗？\n"
     "     顺序固定：全局开关(READ_ONLY|DISABLED|RECORD_ONLY|SKIP|故意|降级|永久) → 代码路径 → 数据。"),
]


def _pid_alive(pid: int) -> bool:
    try:
        import psutil
        return psutil.Process(pid).is_running()
    except Exception:
        pass
    try:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"],
                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stdout
        return str(pid) in out
    except Exception:
        return True          # 判不了就当活着（宁可漏报，不可误报"已退出"）


def _known_ids() -> set | None:
    """⭐ 权威 `backlog_status.parse()` 认得的 id 集（⛔ **不自编 id 形状**）。

    ## 为什么（⚠ 2026-09-29 实测）
    ⭐ 本块的表头**逐字**是 `| # | 挂起项 | 触发条件 | 状态 |` ⇒ **首列是 id** ✓
    ⚠ 而单元格里**可以嵌子表**（🌰 `| 查询 | 改前 | 改后 | 倍数 |`，它上面一行是
      「**对照（同批查询、各 3 次取中位）**」）⇒ ⛔ **`load_block()` 把子表行也当挂起项** ✓
    ⭐ **实测**：块内 **131** 行，其中 **5** 行是子表（`查询` · `COUNT(...)` · `MiMo（原始事实）` …）；
      ⭐ 用本判据 ⇒ **126 == 126 双向一致**（⚠ 零误杀：反向查也是 126）✓
    ⚠ 这一条**不是白名单形状** —— 它执行的是**本块自己声明的 schema**（首列 = id），
      且判据来自**权威源**（`parse()`），⛔ 不是我编的 id 正则 ✓
    """
    try:
        import backlog_status as _bs
        return {re.sub(r"[\s*~]", "", str(it["id"]))
                for s in _bs.parse()["sections"] for it in s["items"]}
    except Exception as e:          # ⚠ 不静默降级，且**往「不丢项」的方向失败**
        print("[FAIL-LOUD] 拉不到权威 id 集（%s）⇒ ⚠ 本次**不启用子表过滤**："
              "⚠ 计数可能偏高，⛔ 但不会漏项" % type(e).__name__, file=sys.stderr)
        return None


def load_block() -> list[dict]:
    """解析总账里的挂起块 → [{id, text, status, trigger}]。缺文件/缺块 → SystemExit(2)。"""
    if not os.path.exists(LEDGER):
        print(f"[FAIL-LOUD] 找不到总账: {LEDGER}", file=sys.stderr)
        sys.exit(2)
    txt = open(LEDGER, encoding="utf-8").read()
    i = txt.find(BLOCK_START)
    if i < 0:
        print(f"[FAIL-LOUD] 总账里没有 '{BLOCK_START}' 块 —— 无法判定挂起项", file=sys.stderr)
        sys.exit(2)
    # ⚠ 块尾判定用「下一个二级标题」，**不用某个具体短语**。
    # 之前写死 `**已完成划掉**` 作end-marker，改写块正文时把它删了 → find 返回 -1
    # → seg 吞到文件尾 → 把整张真待办表都当挂起项扫。与用户 round-15 批评 9 同类：
    # 「基准/边界缺失时静默扩大范围」= 假阴性/假阳性自欺。结构化边界(## )才是稳的。
    m = re.search(r"^## ", txt[i + len(BLOCK_START):], re.M)
    end = (i + len(BLOCK_START) + m.start()) if m else len(txt)
    seg = txt[i:end]

    items = []
    known = _known_ids()            # ⭐ None ⇒ 过滤器关闭（⚠ 计数偏高，⛔ 不漏项）
    for line in seg.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4 or cells[0] in ("#", "") or set(cells[0]) <= set("-: "):
            continue
        if known is not None and re.sub(r"[\s*~]", "", cells[0]) not in known:
            continue               # ⚠ 单元格里嵌的子表行 ⇒ ⛔ 不是挂起项（见 `_known_ids`）
        items.append({"id": cells[0], "text": cells[1], "trigger": cells[2],
                      "status": cells[3]})
    return items


def gate(items: list[dict]) -> int:
    """触发条件已满足(其监控的 PID 已退出)但仍标 ⏳ → 未处理。"""
    stale = []
    for it in items:
        if "⏳" not in it["status"]:            # 已完成 / 未授权 都不算
            continue
        pids = [int(p) for p in re.findall(r"PID\s*(\d+)", it["trigger"] + it["text"])]
        for pid in pids:
            if not _pid_alive(pid):
                stale.append((it, pid))
    for it, pid in stale:
        print(f"[未处理] {it['id']}: 触发条件 PID {pid} 已退出, 但状态仍是 {it['status']}")
        print(f"          → {it['text'][:100]}")
    return 1 if stale else 0


def check_llm_calls(db: "str | None" = None) -> int:
    """LLM 调用失败可见性（近 7 天）。返回「异常笔数」（重试耗尽 + 空响应 + 被截断）。

    **两个入口都用它**（这是它被抽成函数的原因）：
      ① `check_pending.py` 主流程 —— **SessionStart**，有人开会话才跑；
      ② `backup_task.bat --llm-only` —— **无人值守的日更**。
    ⚠ **为什么必须有②**：只有①的话，**没人开会话 ⇒ 告警永不触发** ——
      那正是本项目铁律「**告警必须写在写者内部**」的反面（写者在这里=LLM 调用，
      它每天在跑；而告警却要等人开门才响）。这个盲区是我自己引入的，补上。
    ⚠ 失败**不静默**（同本文件其它段）：跑挂了就大声说，绝不「看不出来 = 没问题」。
    ⚠ 退出码**不改**（同其它哨兵）：只报告，不阻断。
    """
    try:
        import sqlite3 as _sq
        _db = db or os.path.join("<EXCLUDED_DATA_ROOT>/database", "market_data.db")
        _lc = _sq.connect(f"file:{_db}?mode=ro", uri=True, timeout=10)
        # ⚠⚠ 2026-10-20 订正：`finish_reason='tool_calls'` 的 `content` **本来是 None**
        #   （载荷在 `message.tool_calls`）⇒ ⛔ 不计入「空响应」。实测近 7 天 11 行
        #   `empty_content=1` 里 5 行是这种（生产 `portfolio_2`、`ok=1`）⇒ 旧口径 45% 假阳性，
        #   且把 `max_tokens` 被吃光这个真机制**错挂**到它们头上。
        #   ⚠ 历史行 `empty_content` 仍是 1 ⇒ 读侧一律带 `IS NOT 'tool_calls'` 排除。
        _r = _lc.execute(
            "SELECT COUNT(*), "
            " SUM(CASE WHEN ok=0 THEN 1 ELSE 0 END), "
            " SUM(CASE WHEN empty_content=1 AND finish_reason IS NOT 'tool_calls' "
            "          THEN 1 ELSE 0 END), "
            " SUM(CASE WHEN finish_reason='length' THEN 1 ELSE 0 END) "
            "FROM llm_calls WHERE ts >= date('now','-7 day')").fetchone()
        _lc.close()
    except Exception as _e:                     # ⚠ 失败不静默（同上）
        print(f"⚠ LLM 调用检查失败（不阻断）: {type(_e).__name__}: {_e}", file=sys.stderr)
        return 0
    if not (_r and _r[0]):
        return 0
    _n, _bad, _empty, _trunc = _r[0], _r[1] or 0, _r[2] or 0, _r[3] or 0
    print("=" * 72)
    print("🤖 LLM 调用（近 7 天；仅**走本模块**的调用 —— 账本是下界）")
    print("=" * 72)
    print(f"  总 {_n} 次 · 重试耗尽 {_bad} · **空响应 {_empty}** · **被截断 {_trunc}**")
    if _empty or _trunc:
        print("  ⚠ 已知机制 = `max_tokens` 被**推理**吃光（v4 是推理模型）")
        print("     · 吃光且正文为空 ⇒ `json.loads('')` 炸（总账 #163 的答案）")
        print("     · 吃光但挤出几句 ⇒ **正文非空却残缺**，而 HTTP 200、empty 也是 0")
        print("       ⇒ **`len>=20` 那类兜底拦不住它**，残缺内容会被当合格品用")
        print("     ⇒ 查 `SELECT ts,model,response_chars,prompt_chars FROM llm_calls "
              "WHERE finish_reason='length' ORDER BY ts DESC`")
    # ⭐⭐ 2026-09-27 加（账本 `A60`；⭐ 外部意见第二轮的原话：「把 `reasoning` token 与
    #   `content` token **拆开计量**，按调用点建预算/SLO/漂移告警」）：
    #   ⚠ 上面那两个数（`empty` / `finish_reason='length'`）是**结果**，
    #     而这一条是**先行指标** —— ⭐ 它**在正文变空之前**就看得出来。
    #   ⭐ 数据本来就在（`usage_json` 的 `completion_tokens_details.reasoning_tokens`），
    #     ⚠ 而此前**全仓没有任何地方读它**（本仓「接了线但从未被看见」那一族）。
    #   ⚠ 口径（实测 2026-09-27）：`rt/ct >= 0.999` ⇒ 那 5 条**全部** `empty_content=1`
    #     + `finish_reason='length'` ⇒ ⭐ 与结果 100% 一致；
    #     ⚠ 而 `0.8 <= rt/ct < 0.999` 有 **58** 条 ⇒ ⭐ **那才是真正的暴露面**（再挤一点就翻）。
    _eaten, _near = _reasoning_eaten(days=7, db=db)
    if _eaten or _near:
        print(f"  ⭐ **推理吃光预算**（先行指标，⚠ 早于正文变空）：吃光 {_eaten} 次 · "
              f"⚠ 几乎吃光(0.8~0.999) {_near} 次")
        print("     ⚠ 「几乎吃光」那批**任何波动就会翻成吃光** ⇒ ⭐ 暴露面比「吃光」那个数大得多")
        print("     ⭐ 修法**不是**把 `max_tokens` 全局调大（⚠ 那会把「可见的空返回」换成"
              "「慢超时/半截 JSON」，**更隐蔽**）；⭐ 而应**按调用点契约**给："
              "输出 schema 最大长度 + thinking 预算 + 重试余量。")
    print()
    return _bad + _empty + _trunc


#: ⭐ 「吃光」的阈值（⚠ 可见常量 ⇒ ⚠ 会被看见，⛔ 别把它当"目标线" —— 见账本 `A60`）
_REASONING_EATEN_RATIO = 0.999
#: ⚠ 「几乎吃光」的下界 —— ⭐ **这一档才是真正的暴露面**（再挤一点就翻）
_REASONING_NEAR_RATIO = 0.8


def classify_reasoning_ratio(completion_tokens, reasoning_tokens) -> str:
    """⭐ **判据本体**（纯函数 ⇒ 可拿坏样本喂红）。返回 `"eaten"` / `"near"` / `"ok"` / `"na"`。

    ⚠ `"na"` = **判不了**（`completion_tokens` 为 0 或缺）——
    ⛔ **绝不并进 `"ok"`**（⭐ 本仓最忌把「判不了」写成「没问题」）。
    """
    try:
        ct = int(completion_tokens or 0)
        rt = int(reasoning_tokens or 0)
    except (TypeError, ValueError):
        return "na"
    if ct <= 0:
        return "na"
    r = rt / ct
    if r >= _REASONING_EATEN_RATIO:
        return "eaten"
    if r >= _REASONING_NEAR_RATIO:
        return "near"
    return "ok"


def _reasoning_eaten(days: int = 7, db: "str | None" = None) -> tuple[int, int]:
    """⭐ 近 N 天里「推理吃光 completion 预算」的次数 → `(吃光, 几乎吃光)`。

    ⚠ **在 Python 里解析 `usage_json`，⛔ 不在 SQL 里用 `json_extract`** ——
      后者的可用性取决于 SQLite 编译时的 JSON1 扩展（⚠ 本仓没核过）⇒
      ⭐ 为一条**只报告**的哨兵去赌一个扩展，不值得。

    ⚠ 分母为 0（`completion_tokens==0`）的行**跳过** —— ⭐ 那种行判不了，⛔ 不当成「没吃光」。
    ⚠ 任何异常 ⇒ 返回 `(0, 0)` 且**不抛**（⭐ 与上面那段同规矩：只报告、不阻断）。
    """
    import json as _json
    db = db or os.path.join("<EXCLUDED_DATA_ROOT>/database", "market_data.db")
    try:
        import sqlite3 as _sq
        _c = _sq.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
        _rows = _c.execute(
            "SELECT usage_json FROM llm_calls "
            "WHERE ts >= date('now', ?) AND usage_json IS NOT NULL AND usage_json <> ''",
            (f"-{days} day",)).fetchall()
        _c.close()
    except Exception:
        return 0, 0
    eaten = near = 0
    for (_uj,) in _rows:
        try:
            _d = _json.loads(_uj)
            _ct = _d.get("completion_tokens") or 0
            _rt = ((_d.get("completion_tokens_details") or {})
                   .get("reasoning_tokens") or 0)
        except Exception:
            continue
        _k = classify_reasoning_ratio(_ct, _rt)
        if _k == "eaten":
            eaten += 1
        elif _k == "near":
            near += 1
    return eaten, near


# ⚠ 2026-09-23：原先这里有 `check_daemon_panic()` —— 监控 web_server 日志里的
#   `PANIC CIRCUIT`，用来「等那条闩锁真触发时留下数据」。
#   那条闩锁（`trading_daemon.self._panic_mode`，3 连亏→只卖不买）已按 **U1 裁决 (a) 删掉**，
#   字符串**再也不可能产生** ⇒ 该检查随之移除（留着一个永远报 0 的检查，
#   与它要防的「wired-but-never-seen」是同族：**它会持续买走读的人的注意力**）。
#   ⚠ 别和 `global_state.panic_mode`（广度恐慌，**活的**）搞混。
#   见 docs/decisions-pending-20260922.md U1。

_REVIEW_MARKERS = ("独立复核", "复核队员", "独立审", "independent review")


def check_trading_path_review(days: int = 3) -> int:
    """报「最近动过**交易路径**的提交 + 有没有复核标记」。返回「未见标记」的条数。

    **为什么加它（2026-09-22 用户点破）**：我整晚把教训写成了散文，却没落成机制；
    而当晚最实的缺口是 —— **N10 是交易路径改动，却只有我自己的测试，没有独立复核**，
    而它第二天早上就要生效。项目自己的规矩是「要说『已验证』⇒ 派独立复核」。

    ⚠⚠ **这不是闸门，是提醒。** 提交信息里的标记是**自报**，随手就能写上
    ⇒ **它验证不了「复核真的发生过」**。（我今晚刚立过判据：靠自报标记的闸门会被绕过 ⇒ 空转。
    所以此处**只报事实，不做断言**。）它的用途是把「我忘了」变成「机器问我」。

    ⚠ **交易路径文件从写面快照派生**（`docs/write-path-audit.snapshot.json` 里
    **含 `place_order` 调用点的文件**）—— **不写死名单**：写死 = 白名单，
    对**新增**的、含订单调用的文件**永远沉默**（今晚记过的守卫形状）。
    """
    import json
    import re
    import subprocess
    snap = os.path.join(ROOT, "docs", "write-path-audit.snapshot.json")
    try:
        cs = json.load(open(snap, encoding="utf-8")).get("call_sites") or []
        files = sorted({re.sub(r":\d+$", "", v.split("@", 1)[1])
                        for v in cs if isinstance(v, str) and "@" in v})
    except Exception as e:
        print(f"⚠ 交易路径文件派生失败（不阻断）: {type(e).__name__}: {e}", file=sys.stderr)
        return 0
    if not files:
        return 0
    try:
        out = subprocess.run(["git", "log", f"--since={days} days ago",
                              "--format=%h%x09%s", "--"] + files,
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", cwd=str(ROOT)).stdout
    except Exception as e:
        print(f"⚠ git log 失败（不阻断）: {type(e).__name__}: {e}", file=sys.stderr)
        return 0
    rows = [l.split("\t", 1) for l in out.splitlines() if "\t" in l]
    unmarked = [(h, s) for h, s in rows
                if not any(m in s for m in _REVIEW_MARKERS)]
    if not rows:
        return 0
    print("=" * 72)
    print(f"🧭 交易路径改动与独立复核（近 {days} 天；路径**从写面快照派生**，共 {len(files)} 个文件）")
    print("=" * 72)
    print(f"  改动 {len(rows)} 个提交 · **未见复核标记 {len(unmarked)} 个**")
    if unmarked:
        for h, s in unmarked[:6]:
            print(f"    ⚠ {h}  {s[:74]}")
        print("  ⚠ **这是提醒不是验证**：标记是自报、可随手写 ⇒ 它证明不了复核真的发生过。")
        print("     用途：把「我忘了派独立复核」变成「机器问我」。")
    print()
    return len(unmarked)


def _listening_pids(port: int = 8888) -> list[str]:
    """监听指定端口的 PID（netstat）。**不用 `tasklist`** —— 见记忆 `env-tasklist-unreliable`。"""
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             errors="replace", timeout=20).stdout
    except Exception:
        return []
    pids = []
    for ln in (out or "").splitlines():
        if f":{port}" in ln and "LISTENING" in ln:
            parts = ln.split()
            if parts and parts[-1].isdigit():
                pids.append(parts[-1])
    return sorted(set(pids))


def _proc_start_epoch(pid: str) -> int | None:
    """进程启动时刻（epoch 秒）。取 `StartTime.ToFileTimeUtc()` —— **刻意避开本地化字符串**。

    ⚠ 不取 `StartTime` 本身：它按系统区域返回（zh-CN 下是 `2026年9月17日 14:57:08`），
      在 GBK 代码页读回时乱码 ⇒ 解析失败 ⇒ **误报「未重启」**（见记忆 `powershell-gbk-gotcha`，
      `verify_0800_restart.py:72-79` 也踩过同一个坑）。`ToFileTimeUtc()` 是 int64：
      无文化、无格式、无编码问题。取不到 → **None**（绝不返回 0）。
    """
    ps = (f"$p=Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue; "
          f"if($p){{$p.StartTime.ToFileTimeUtc()}}")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=30)
        s = (r.stdout or "").strip()
        if not s.isdigit():
            return None
        return int(s) // 10_000_000 - 11_644_473_600      # FILETIME(1601) → Unix 原点
    except Exception:
        return None


def _src_commit_epoch() -> int | None:
    """最新一次触及 `src/` + `config/` 的提交时刻（epoch）。取不到 → None。

    ⚠ 取不到**必须** None：返回 0 会把「无法判定」伪装成「严重过期」，反之亦然。
    """
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%ct", "--", "src", "config"],
                           capture_output=True, text=True, errors="replace",
                           timeout=30, cwd=ROOT)
        s = (r.stdout or "").strip()
        return int(s) if s.isdigit() else None
    except Exception:
        return None


def _src_tree_mtime() -> tuple[int | None, str | None]:
    """`src/**/*.py` + `config/**` 里**最新的文件修改时刻**（epoch）与路径。

    ## ⚠ 为什么锚点是 **mtime**，不是提交时刻（2026-09-23 两个方向都实测踩到）

    本守卫原先拿「最新提交时刻」当锚。那个代理**两个方向都会错**：

    | 情形 | 提交时刻法 | 真相 |
    |---|---|---|
    | 部署**后**才提交（先重启、再 git commit） | 提交晚于进程启动 ⇒ 报 **❌ 假红** | 跑的就是那份，**其实是新的** |
    | 工作区有**未提交**改动、进程起于其后 | 提交早于进程启动 ⇒ 报 **✅ 假绿** | 改动**没被加载** |

    mtime 直接回答「**磁盘上的代码最后一次变是什么时候**」—— 两个方向都对。

    ⚠ 已知代价：`git checkout`/`touch` 会重写 mtime 而内容不变 ⇒ 可能**假红**。
      这是**安全的方向**（红了会去看一眼，绿了会漏）。
    ⚠ 取不到 → **None**，绝不返回 0。
    """
    import os as _os
    from pathlib import Path       # ⚠ 本文件**没有**模块级 pathlib import ⇒ 必须局部引
    # ⚠ `ROOT` 是 `os.path.dirname(...)` 出来的**字符串**，不是 Path ——
    #   直接写 `ROOT / "src"` 会抛错。而若用 `hasattr(ROOT,"rglob")` 之类去兜，
    #   就会**静默返回 (None,None)** ⇒ 锚点悄悄退回旧行为（= 假装在工作）。
    #   ⇒ 显式 `Path(ROOT)`，且**扫不到任何文件时也要能看出来**（见调用方的打印）。
    base = Path(ROOT)
    targets: list[str] = []
    src = base / "src"
    if src.is_dir():
        targets.extend(str(f) for f in src.rglob("*.py"))
    cfg = base / "config"
    if cfg.is_dir():
        targets.extend(str(f) for f in cfg.rglob("*") if f.is_file())
    newest, newest_f = None, None
    for t in targets:
        try:
            mt = int(_os.path.getmtime(t))
        except OSError:
            continue
        if newest is None or mt > newest:
            newest, newest_f = mt, t
    if newest_f is not None:
        try:
            newest_f = str(Path(newest_f).relative_to(base)).replace("\\", "/")
        except Exception:
            pass
    return newest, (f"{newest_f}  (扫描 {len(targets)} 个文件)" if newest is not None
                    else f"⚠ 扫不到任何文件（src/config 都为空?）目标数={len(targets)}")


def _unloaded_commits(since_epoch: int) -> int | None:
    """`since_epoch` 之后触及 `src/`+`config/` 的提交数（= 没被跑着那份加载的改动数）。"""
    try:
        import datetime as _dt
        iso = _dt.datetime.fromtimestamp(since_epoch).isoformat()
        r = subprocess.run(["git", "rev-list", "--count", f"--since={iso}", "HEAD",
                            "--", "src", "config"],
                           capture_output=True, text=True, errors="replace",
                           timeout=30, cwd=ROOT)
        s = (r.stdout or "").strip()
        return int(s) if s.isdigit() else None
    except Exception:
        return None


def check_deploy_staleness(force_start_epoch: int | None = None) -> int:
    """跑着的 web_server 是不是**旧代码** —— 进程启动时刻 vs 最新 `src/` 提交时刻。

    WHY（2026-09-22 深夜实测，已落总账）:
      全仓**工作日没有任何按时刻的部署路径**。逐条排过（含换通路复核）:
        · `FinAgent_0800_restart` 是**一次性**触发（`Last=09-18 08:00`, `Next=空`,
          `Result=0x8007042B`=`ERROR_PROCESS_ABORTED`）—— **任务名在说谎**
        · `FinAgent_0730_preflight` / `_0805_itick` / `_0830_fixverify` / `_1456_e1verify`
          **同样全部停在 09-18**（`next` 皆空）
        · `watchdog.bat` 只有 DOWN / FROZEN / HUNG 三条路，**无时刻表**
        · `trading_daemon.force_restart` 是**线程级**重建，**不重载 `.py`**
          —— 看着像"重启机制"，但它部署不了任何改动
        · `weekend_pipeline.step_restart_web_server` 确实杀 8888 ⇒ **但只在周末流水线**
          （`FinAgent_Weekend`，周六 09:00）⇒ 工作日没有
      ⇒ 实测 `watchdog.log` **302 次重启 / 35 天（8.6 次/天）**，
        即 **代码改动一直是靠「崩溃」顺带部署的**。
      ⚠⚠ **2026-09-30 订正（本笔实测，⛔ 原文那句读起来会误导）**：
        · 按**原因**分：`Server DOWN` **263** · `Daemon FROZEN` **22** · `Web server HUNG` **17** ✓
        · ⭐ 而 `Server DOWN` 那条路是**进程级**的（`watchdog.bat:53`
          `start /min "" "%PYTHON%" -m src.web_server`）⇒ ⭐ **它会重新 import `.py` ⇒ 它【是】一次部署** ✓
        ⇒ ⭐⭐ **故：N10（冻结根治）只会移除 `FROZEN/HUNG` 那【13%】**，
          ⛔ **不会移除主路径**（原来的写法会让人以为"修完冻结就没人部署了"）✓
        ⚠ 而**近 8 天实测**：有 **6 天一次冻结都没有**，那天照样重启了（全是 `Server DOWN`）✓
      ⭐ **⇒ 结论【不变、但理由要换】**：**依赖 `Server DOWN` 部署 = 依赖故障**
        ⇒ ⭐ **显式部署路径仍然缺** ✓（⛔ 别把"重启"当修复：它会把一个正在崩的进程
        **暂时治好** = 本仓最怕的「**看起来在工作**」）✓

    ⇒ 所以判据**不能**是「有没有重启机制」（那是代理量），必须是
      **「跑着的那一份，是不是最新的」** —— 即记忆 `work-style-edited-is-not-loaded` 的机械化。
      （同族：`work-style-wired-but-never-seen`。）

    ⚠ 三态，且「**没跑到 ≠ 通过**」:
      · 端口无人听          ⇒ 报「服务未运行」（另一回事，不与「旧代码」混为一谈）
      · git 取不到提交时刻  ⇒ 报「**无法判定**」，**绝不报 OK**
      · 取不到 PID 启动时刻 ⇒ 报「**无法判定**」，**绝不报 OK**

    返回：处于「过期」或「无法判定」的 PID 个数（0 = 全部新鲜）。
    """
    print("=" * 72)
    print("🚀 部署新鲜度 —— 跑着的那份代码是不是最新的")
    print("=" * 72)

    pids = _listening_pids(8888)
    if not pids:
        print("  ⚠ 8888 **无人监听** ⇒ 服务没在跑（这不是「新鲜」，是另一回事）")
        print("     watchdog 应在 ≤60s 内拉起；若持续如此，查 watchdog.log。")
        print()
        return 0

    commit_ep = _src_commit_epoch()
    tree_mt, tree_where = _src_tree_mtime()
    if commit_ep is None and tree_mt is None:
        print("  ⚠ git 与文件 mtime 都取不到 ⇒ **无法判定**（≠没问题）")
        print()
        return 1
    # ⚠ 锚点**以 mtime 为准**，提交时刻**只作兜底**（mtime 取不到时才用）。
    #   ⚠ 我第一版写的是 `max(commit_ep, tree_mt)` —— **那恰好让刚踩到的假红继续存在**
    #   （"先部署后提交"时提交时刻晚于进程启动，取 max 还是它）。
    #   提交时刻在这件事上**两个方向都会错**，mtime 一个方向就对 ⇒ 不该并列取 max。
    anchor = tree_mt if tree_mt is not None else commit_ep
    if anchor is None:
        print("  ⚠ 取不到锚点 ⇒ **无法判定**（≠没问题）")
        print()
        return 1

    def _fmt(ep: int) -> str:
        import datetime as _dt
        return _dt.datetime.fromtimestamp(ep).strftime("%Y-%m-%d %H:%M:%S")

    print(f"  锚点: 文件mtime={_fmt(tree_mt) if tree_mt else '?'}  "
          f"最新提交={_fmt(commit_ep) if commit_ep else '?'}"
          f"  ⇒ **以 mtime 为准**（提交时刻只作兜底）: {_fmt(anchor)}")
    if tree_where:
        print(f"        最新改动文件: {tree_where}")

    now = time.time()
    bad = 0
    for pid in pids:
        start = force_start_epoch if force_start_epoch is not None else _proc_start_epoch(pid)
        if start is None:
            print(f"  PID {pid}: ⚠ 取不到启动时刻 ⇒ **无法判定**（≠没问题）")
            bad += 1
            continue
        up_h = (now - start) / 3600.0
        if start < anchor:
            bad += 1
            n = _unloaded_commits(start)
            print(f"  PID {pid}: ❌ **跑着的是旧代码**")
            print(f"       进程启动 : {_fmt(start)}（已运行 {up_h:.1f}h）")
            print(f"       最新改动 : {_fmt(anchor)}（比进程新 {(anchor - start) / 3600.0:.1f}h）")
            # ⚠ 2026-09-30 订正措辞：原文写「触及 `src/config` 的提交」—— ⚠ 那是**一个目录名**，
            #   而 `_unloaded_commits()` 实际用的是 **`-- src config`（两条路径，`src/` 或 `config/`）**
            #   ⇒ ⭐ 两者不是一回事（`git rev-list -- src/config` 实测 **0 笔**，而 `-- src config` 是 **1 笔**）。
            #   ⚠ **记一条我自己的错**：我先按 `-- src/config` 复算得 0，就断言「这条消息误导、会诱导白重启」
            #   ⇒ ⭐ **是我口径写错**（复算必须用**同一个**口径）；⚠ 工具本身是**对的**。
            #   ⭐ 并补一句保守性说明：本器**不看改动内容** ⇒ 仅注释的改动也会报（这是**刻意偏保守**，
            #     因为「保守地多报一次」比「漏报一次」便宜）。
            print(f"       ⇒ 这之后有 {n if n is not None else '?'} 个触及 src/ 或 config/ 的提交**没生效**"
                  f"（⚠ 本器不看改动内容 ⇒ 仅注释的改动也会报）")
        else:
            print(f"  PID {pid}: ✅ 新鲜 —— 启动 {_fmt(start)}（已运行 {up_h:.1f}h），"
                  f"不早于最新改动 {_fmt(anchor)}")
    if bad:
        print()
        print("  ⇒ 修法: `python scripts/restart_and_verify.py`（kill → watchdog 拉起 → 验收）")
        print("     ⚠ 前提 = watchdog 活着；它会先查心跳，不活则**中止而不 kill**（fail-safe）")
    print()
    return bad


def _registered_historical_tasks() -> set[str] | None:
    """从 `docs/historical-scheduled-tasks.md` 读「**已登记**为历史产物」的任务名。

    ⚠ 返回 **None 表示登记簿读不到**（而不是空集）—— 空集会让每一条死任务都变成
      "未登记"（全响），None 让调用方**明说"没有登记簿"**。两者不能混（准则 08）。
    """
    p = os.path.join(ROOT, "docs", "historical-scheduled-tasks.md")
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError:
        return None
    # ⚠ **只认表格行的第一列** —— 否则散文里提到的任务名也会被"登记"
    #   （实测：正文里一句「每日重启请用 `FinAgent_0800_restart_daily`」
    #    就把那条**活着的**任务登记进了白名单。白名单必须窄。）
    names: set[str] = set()
    for ln in txt.splitlines():
        s = ln.strip()
        if not s.startswith("|"):
            continue
        first = s.strip("|").split("|")[0].strip().strip("`*")
        if re.fullmatch(r"FinAgent_[\w\-]+", first):
            names.add(first)
    return names


def _dead_from_rows(rows: list[list[str]]) -> list[tuple[str, str]]:
    """分类逻辑**抽成纯函数** —— 否则这条判据只能靠真环境验，喂不了靶（准则 10）。
    判据：「**没被禁用**」且「**Next 为空**」⇒ 永不再触发。⚠ 不看 `Enabled`。
    """
    return [(n, st) for n, st, nxt in rows if st != "Disabled" and not nxt]


def check_dead_scheduled_tasks() -> int:
    """找「**没被禁用、但不会再跑**」的计划任务。返回条数。

    ## WHY（2026-09-23 实测，一次查到 5 条）

    一条任务可以**所有表面标识都说它开着**，而**永远不会再跑**：
    `Enabled=True` · 名字写着 `*_0800_restart`（承诺每天 08:00）· `State=Ready`
    —— 但它是**一次性触发**（`REP_INT=[]`/`REP_DUR=[]`）**且已过期**
    （`StartBoundary` 是过去某个固定时刻、`Next` 为空）⇒ **它再也不会触发**。
    实测那天查到 **5 条**这样的任务（全停在同一个日期），
    而**没有任何东西在看着它们** —— 其中一个正是别人据以推断
    「明早会自动换新代码」的依据（**那个推断是错的**）。

    ⇒ 与 `check_deploy_staleness()` 防的是**同一族**：**看起来在工作**。
      一个是"跑着的是旧代码"，一个是"挂着的却永不触发"。

    ⚠ **判据是 `Next` 是否为空（+ 状态是否 Disabled），不是 `Enabled`** ——
      「已启用」与「会运行」之间隔着一整个**触发器**。（准则 09 的"标签不是行为"）
    ⚠ **不用 `tasklist`**（记忆 `env-tasklist-unreliable`）；用 `Get-ScheduledTask*`。
    ⚠ 失败**不静默**：查不到就直说，绝不报 0。
    """
    ps = (r'''Get-ScheduledTask | Where-Object { $_.TaskName -like "FinAgent*" } | '''
          r'''ForEach-Object { $i = $_ | Get-ScheduledTaskInfo; '''
          r'''"{0}|{1}|{2}" -f $_.TaskName, $_.State, $i.NextRunTime }''')
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=120)
    except Exception as e:
        print(f"🚧 死任务普查: ⚠ **没跑成**（{type(e).__name__}: {e}）"
              f" —— 这是「没有传感器」，不是「一切正常」\n")
        return 0
    rows = []
    for ln in (r.stdout or "").splitlines():
        p = [x.strip() for x in ln.split("|")]
        if len(p) < 3 or not p[0]:
            continue
        rows.append(p)
    if not rows:
        print("🚧 死任务普查: ⚠ 一条 FinAgent 任务都没查到 ⇒ **无法判定**（≠没问题）\n")
        return 0
    dead = _dead_from_rows(rows)
    reg = _registered_historical_tasks()
    if reg is None:
        # 登记簿读不到 ⇒ **不能**当作"没有登记"（那会把 5 条全变响），也不能当作"都登记了"
        print("🚧 死任务普查: ⚠ **登记簿读不到**（docs/historical-scheduled-tasks.md）")
        print(f"   ⇒ 本次无法区分「已登记的历史产物」与「没人知道的死任务」；"
              f"查到未禁用且 Next 为空的 {len(dead)} 条。**这不等于通过。**\n")
        return len(dead)
    known = [(n, st) for n, st in dead if n in reg]
    unknown = [(n, st) for n, st in dead if n not in reg]
    if not unknown:
        # **只有"已登记的"才允许一行带过** —— 没登记的一律展开（默认拒绝）
        print(f"🚧 死任务普查: 未禁用且 Next 为空的 {len(known)} 条，"
              f"**全部已登记**为历史产物（docs/historical-scheduled-tasks.md）"
              f"；未登记的 0 条 ✅\n")
        return 0
    print("=" * 72)
    print("🚧 计划任务普查 —— **未登记**的「不会再跑」任务（标签≠行为）")
    print("=" * 72)
    print(f"  查到 {len(rows)} 条 FinAgent 任务；未禁用且 Next 为空的 {len(dead)} 条，"
          f"其中**未登记 {len(unknown)} 条**：")
    for n, st in unknown:
        print(f"    ❌ {n}  (State={st}, Next 为空 ⇒ **不会再触发**，且**不在登记簿里**)")
    if known:
        print(f"  （另有 {len(known)} 条已登记为历史产物，见 docs/historical-scheduled-tasks.md）")
    print("  ⇒ 未登记的**看起来开着**（Enabled=True / State=Ready）却永不再跑。")
    print("     要么让它真的重复（改触发器）、要么删掉、要么**登记进登记簿并写清为什么保留**。")
    print("     ⚠ 实测有人据此推断「明早 08:00 会自动换新代码」，而那是错的。")
    print()
    return len(unknown)


def check_source_expiry() -> int:
    """数据源到期/额度告警 —— **把「单一事实源」接进每会话体检**。返回告警条数。

    ## WHY（2026-09-23，总账 A22）

    `scripts/data_source_registry.py` 的 docstring 自称「**单一事实源**…每日检查触发」，
    但**实测没有任何东西跑它**：`scheduler.py` 无、无 `.bat`、计划任务无
    （只被 `factor_registry.py` / `source_quota.py` 在**注释里**提到）。
    ⇒ **它把「源→到期/额度→关联脚本→fallback→提前告警」拧成一条可重跑命令，
      而这条命令没人跑** ⇒ **它检测到期告警的能力从未被用上。**

    **代价（就是它本该防住的那件事）**：`itick` 的源 **09-19 到期**，而**仓内五处**
    （注册表 / `pull_itick_all.py:12` / 总账 / 拉数计划表 / 代码注释）**全写着「不过期」**
    ⇒ **一手告知被五处二手口径压过** ⇒ 到 **09-23** 才由用户点出。
    （记忆 `work-style-verify-source-liveness`：「**单向的规矩 = 半个规矩**」）

    ⇒ 挂到**已有**通道（准则 09「别新建入口」）：`check_pending` 是**每次会话新起的进程**
      ⇒ **改完下一次会话即生效，不需要重启 `web_server`**（绕开 A18 的一天一窗口）。

    ⚠ **失败不静默**（照 `check_dead_scheduled_tasks` 的约定）：读不到注册表就**直说**，
      绝不报 0 —— 「没有传感器」不是「一切正常」。
    ⚠ **不阻断**：只打印，不改退出码（SessionStart 钩子不该因为一条告警而失败）。
    """
    try:
        import sys as _s, os as _o
        _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
        from data_source_registry import check as _reg_check
        expiring, _summary = _reg_check()
    except Exception as e:
        print(f"🚧 数据源到期普查: ⚠ **没跑成**（{type(e).__name__}: {e}）"
              f" —— 这是「没有传感器」，不是「一切正常」\n")
        return 0
    print(f"📅 数据源到期 / 额度（单一事实源：scripts/data_source_registry.py，"
          f"共 {len(_summary)} 个源）")
    if not expiring:
        print("   ✅ 无到期告警")
    else:
        for line in expiring:
            print(f"   ⚠ {line}")
        print("   ⇒ 到期前要做的：查 fallback 是否顶得上；⚠ **别等它静默停更了才发现**"
              "（itick 就是这么晚了 4 天才被发现的）。")
    print()
    return len(expiring)


def check_anchor_budget() -> None:
    """⭐ `docs/anchor/NOW.md` 必须 ≤ `anchor_handoff.MAX_NOW_BYTES`（合规即静默）。

    ## ⚠⚠ 为什么加它（2026-09-29 12:2x 实测，一手）
    ⭐ `scripts/anchor_handoff.py:48` **早就定义了** `MAX_NOW_BYTES = 4096`（其 docstring `:17` 也逐字写
    「NOW.md **≤4 KB**」），⚠ **而全仓没有任何东西断言它**：`:96` 只打印、`:111` 只校验【块】 ⇒
    ⭐ **实测 `NOW.md` 涨到 39,537 字节（= 上限 9.7 倍），而整个仓库没有红过一次** ✓
    ⇒ ⭐ 真形状 = **「一条存在但不在任何自动通路上的断言 = 不存在」** ✓

    ⚠ 且这不是「多一条闸」：⭐ **那个上限是现成的**，本函数只是**把它接上**（⛔ 没新增任何判据）✓
    ⚠ 反过来说：⭐ 本仓已有一条「**数出来的闸必须断言【下界】**」⇒
      **本条是它的【对偶】**：**一个宣称「定长 / 有上限」的东西，必须断言【上界】** ✓
      （⭐ 两者共享同一条元规则：**只断言【静默失败】的那一个方向** ✓）

    ⚠ **调大 `MAX_NOW_BYTES` 不算修好，算【机制变更】**（⚠ 外部顾问 2026-09-29 逐字）——
    正确动作是：⭐ **把 NOW.md 里【已完成的追加块】移进 `handoff/NNNNNN.md`**（⚠ 分层，⛔ 不是删）✓
    """
    try:
        import importlib.util as _ilu
        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anchor_handoff.py")
        _sp = _ilu.spec_from_file_location("_ah", _p)
        _ah = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_ah)
        _max = _ah.MAX_NOW_BYTES
        _now = os.path.join(str(_ah.A), "NOW.md")
    except Exception as _e:      # ⚠ 读不到 ⇒ 响亮（⛔ 不静默过）
        print("  ⛔ 锚点预算闸：读不到 anchor_handoff 的 MAX_NOW_BYTES / NOW.md"
              "（%s: %s）⇒ ⚠ 那是断路，⛔ 不是「通过」" % (type(_e).__name__, str(_e)[:70]))
        return
    if not os.path.exists(_now):
        print("  ⛔ 锚点预算闸：NOW.md 不存在 ⇒ ⚠ 那是断路，⛔ 不是「通过」")
        return
    n = os.path.getsize(_now)
    if n > _max:
        print("  ⚠⚠ 锚点预算闸：NOW.md = **%d 字节 > 上限 %d**（超 %d）"
              % (n, _max, n - _max))
        print("     ⭐ 处方：把 NOW.md 里【已完成的追加块】移进 `docs/anchor/handoff/NNNNNN.md`"
              "（⚠ 分层，⛔ 不是删）")
        print("     ⚠ **调大 MAX_NOW_BYTES 不算修好，算【机制变更】** ⟵ 顾问逐字")
    # ⭐ 合规 ⇒ 静默（⚠ 那条通路已 ~66 KB，⛔ 不加噪声）


def check_0800_log() -> None:
    """⭐ 把「08:00 容器（`restart_and_verify.py`）的日志里有 FAIL」接进本通道（⚠ **只读最新一个**）。

    ## 为什么有它（⚠ 2026-09-29 实测，两次独立取证）
    `FinAgent_0800_restart_daily`（每天 08:00）的动作逐字是
    `python.exe -X utf8 "…\\scripts\\restart_and_verify.py"` —— ⚠ **没有任何重定向**
    ⇒ ⭐ **计划任务的 stdout 默认被丢弃**（⚠ 实测：**07:50–09:00 之间没有任何 `.log` 被改过**）✓
    ⇒ ⚠ 而那个脚本里接了**两个哨兵** ⇒ **无论红绿都不可见** ⇒
    ⭐ 这正是本仓已记的「**告警必须写在写者内部**」＋「**没看到输出有两种读法**」✓

    ## ⚠⚠ 静默规则（⭐ 本函数每会话都跑 ⇒ ⛔ 绝不许变成噪声源）
      · **没有日志** ⇒ 静默（⚠ 08:00 还没跑过是正常的）
      · **日志干净** ⇒ 静默
      · ⭐ **日志里有 FAIL/❌** ⇒ 只打印**那几行** + 一句「谁该看」✓
    ⚠ 本仓已记：「**第一天就满屏 FAIL 的哨兵，会被所有人学会忽略 —— 那比没有哨兵更坏**」✓
    """
    import glob as _glob
    try:
        _fs = sorted(_glob.glob(os.path.join(ROOT, "logs", "restart_and_verify_*.log")))
        if not _fs:
            return                              # ⚠ 没有日志 ⇒ 静默（⛔ 不报错）
        _newest = _fs[-1]
        with open(_newest, encoding="utf-8", errors="replace") as fh:
            _lines = fh.read().splitlines()
        _bad = [l for l in _lines if ("❌" in l) or ("FAIL" in l) or ("⛔" in l)]
        if not _bad:
            return                              # ⚠ 干净 ⇒ 静默
        print()
        print("=" * 72)
        print("⚠ 08:00 容器（`restart_and_verify.py`）的最近一次日志里有 FAIL")
        print("=" * 72)
        print("  ⭐ 日志: %s" % os.path.basename(_newest))
        for l in _bad[:8]:
            print("    %s" % l.strip()[:110])
        print("  ⚠ 该容器**只打印、不改 rc**（⚠ 所以「跑过了」不代表「过了」）")
        print("  ⭐ 判据: 上面那几行**有人处理**才叫收口；⛔ 否则它就是一份没人读的日志")
    except Exception as _e:                     # noqa: BLE001  ⚠ 本检查不许拖垮体检
        print("⚠ 08:00 日志检查跳过（%s: %s）" % (type(_e).__name__, _e), file=sys.stderr)


def main() -> int:
    # ⚠ 无人值守入口（`backup_task.bat`）：**只跑这一段**，供「没人开会话也会响」用。
    if "--llm-only" in sys.argv:
        # ⚠ 不在这里再印一次表头 —— `check_llm_calls()` 自己会印（印两次看着像 bug）。
        check_llm_calls()
        return 0                                       # 只报告，不阻断（同其它哨兵）
    # ⚠ 自证（喂**已知坏样本**）—— 这条守卫必须**双向**都能翻，否则它是恒真的。
    #   上半 = 把进程启动时刻强行设为 epoch 0（1970）⇒ **必须**报「旧代码」；
    #   下半 = 设为未来 ⇒ **必须**报「新鲜」。
    #   只测上半会漏掉「永远报旧」的坏实现；只测下半会漏掉「永远报新」的坏实现。
    # ⭐⭐ 2026-09-30 —— `--require-fresh`：把「部署新鲜度」从【报告】升成【阻断闸】。
    #   WHY（外部复核逐字）：「⭐ **通路只保证【看到】，闸门才保证【不能继续跑旧码】**」✓
    #   ⚠ 三态一律不许当通过：⭐ **取不到 ⇒ `check_deploy_staleness` 返回 >0** ⇒ 同样 exit 2
    #     （**UNKNOWN ≠ OK**）✓
    #   ⚠ 为什么单开一个开关而⛔ 不改默认退出码：⭐ 本函数上面 `:1045` 逐字记过
    #     「要不要升级成阻断闸, 归用户裁 —— 这里只做报告」⇒ ⭐ 开关把那个裁决**显式化**，
    #     ⛔ 不偷偷改掉没人签字的行为 ✓
    #   ⚠⚠ **接线现状（⛔ 别当成已完成）**：⭐ **本开关【尚未】接进会话入口** ——
    #     因为接的那一刻若状态是 `STALE`，**每个新会话都会被挡住**。
    #     ⭐ 正确顺序 = **先让它绿一次**（证明重启真能修好）⇒ 再接入口 ✓
    if "--require-fresh" in sys.argv:
        _fse = None
        if "--force-start-epoch" in sys.argv:
            _i = sys.argv.index("--force-start-epoch")
            try:
                _fse = int(sys.argv[_i + 1])
            except (IndexError, ValueError):
                print("[FAIL-LOUD] --force-start-epoch 后面要跟一个整数", file=sys.stderr)
                return 2
        n_bad = check_deploy_staleness(force_start_epoch=_fse)
        if n_bad:
            print("[BLOCK] 部署新鲜度不通过（旧代码 %d 个 或 无法判定）⇒ exit 2 "
                  "—— ⚠ 这不是「没问题」" % n_bad, file=sys.stderr)
            return 2
        print("[OK] 部署新鲜度通过")
        return 0

    if "--selftest-deploy" in sys.argv:
        print("── 自证 A：坏样本（启动时刻强行设为 1970-01-01）⇒ 期望 ❌ 旧代码 ──")
        bad_old = check_deploy_staleness(force_start_epoch=0)
        print("── 自证 B：对照（启动时刻强行设为未来）⇒ 期望 ✅ 新鲜 ──")
        bad_new = check_deploy_staleness(force_start_epoch=int(time.time()) + 3600)
        ok = (bad_old > 0 and bad_new == 0)
        print(f"[自证] A bad={bad_old}（期望 >0）  B bad={bad_new}（期望 =0）  ⇒ "
              + ("✅ PASS" if ok else "❌ FAIL —— 这条守卫没能双向翻，等于恒真"))
        return 0 if ok else 1

    quiet = "--quiet" in sys.argv
    do_gate = "--gate" in sys.argv or quiet
    items = load_block()

    if not quiet:
        # ⚠⚠ 2026-09-24 实测（A82）：本脚本输出 **36,829 B / 352 行**，而 **SessionStart 钩子
        #   自己的消息**是「Output too large (20.9KB) … **Preview (first 2KB)**」⇒
        #   ⭐ **折叠线以下的段每一轮都看不见** —— 含「🏃 长跑抢拉/回补 存活哨兵」
        #   （实测在输出的**第 32,824 字节**，即最后 11%）以及**末尾的「数据源到期」**段。
        #   ⛔ **我没有重排**（搬代码段会动到别的段，风险大于收益）；改成**在开头声明这件事**：
        #   ⭐ **读者是本项目的 agent** ⇒ 看到这行就会**手动跑全量**，比挪某一段更稳、且零风险。
        #   ⚠ 精确注入阈值**我未核**（只知道钩子按 2 KB 预览报的），故措辞按"那个口径"说。
        print("=" * 72)
        print("⚠⚠ 本输出约 36 KB，而 SessionStart 钩子报的是「Preview (first 2KB)」")
        print("   ⇒ ⭐ **折叠线以下的段每一轮都不会进上下文**（含「长跑哨兵」与末尾「数据源到期」）")
        print("   ⇒ 要看全 ⇒ 手动跑：`python -X utf8 scripts/check_pending.py`")
        print("=" * 72)
        print()
        print("=" * 72)
        if os.environ.get("FINAGENT_PENDING_FULL") == "1":
            # ⚠ 回退开关：全文模式（⛔ 只用于排查改造出问题 —— 它会退回旧的逐条行为）
            print("🚧 活动挂起项（总账顶部；完成即划掉）  ⚠ FINAGENT_PENDING_FULL=1 全文模式")
            print("=" * 72)
            open_n = 0
            _oth = {}
            from backlog_status import _lead_mark as _lmf   # ⭐ 单一事实源（⛔ 不再用子串匹配）
            for it in items:
                _lm = _lmf(it["status"])
                mark = _lm if _lm in ("⛔", "✅", "⏳") else "·"
                if _lm == "⏳":
                    open_n += 1
                if mark == "·":
                    _oth[_lm] = _oth.get(_lm, 0) + 1
                print(f"  {mark} {it['id']:<6} {it['text'][:78]}")
                print(f"         触发: {it['trigger'][:70]}  | 状态: {it['status'][:40]}")
            print(f"\n  待处理 {open_n} 项 / 共 {len(items)} 项")
            if _oth:
                print("   ⚠ 首字符非 ⛔/✅/⏳ 的 %d 条（⛔ 不并入待处理）：%s"
                      % (sum(_oth.values()),
                         ", ".join("%s×%d" % kv for kv in
                                   sorted(_oth.items(), key=lambda z: -z[1])[:6])))
        else:
            # ⭐⭐ 2026-09-29 12:3x —— **摘要模式**（⚠ 默认）。
            #   ## 为什么（⚠ 实测 + 外部顾问第十/十一轮逐字）
            #   ⭐ 这一块原为 **37,183 字节 = 本脚本输出的 68%**，⚠ **每次会话都注入** ✓
            #   顾问：「**注入只放控制面，⛔ 不放数据面**」·
            #         「**`计数 + 前 N 条 + 全文命令` 在【授权队列】上会失效** ——
            #           前 N 会被新噪声占满、**长期未裁的被挤出**、**没显示 = 没入口**、
            #           **计数只保数量、不保身份**」·
            #         「**真正答案不是压缩，是【按「一次点头能裁一片」重分】**」✓
            #   ⚠⚠ 本笔**只做第一层**（⛔ 不做「片」—— 那要读 58 条并归组，⚠ 是一次实质工作）：
            #     ⭐ 把「逐条全文」换成「**按【它等什么】分组 + 每组一条能列全的命令**」 ✓
            #     ⇒ ⭐ **可达性不退**（命令能列全量 ⇒ 「可达链从注入开始」✓）
            #   ⚠⚠ **覆盖闭合断言**（⛔ 不靠人看）：**各组之和 == 总数**，⚠ **不等 ⇒ 亮红** ✓
            ASK = re.compile(r"请你裁|等你裁|待用户裁|归用户|等用户|用户点名|用户点头|须先点名|待裁|请你定|需用户")
            COND = re.compile(r"未核|待核|未验证|依赖|待部署|未实现|零对象|到期|定时器|观察|持续跟踪")
            g = {"等你": [], "等条件": [], "说不清": []}
            open_n = 0
            _oth = {}
            _n_dom = 0        # 新口径的【分母】= 非 done/not_todo 的条数
            _n_excl = 0       # 被域排除的条数
            _contra = []      # ⭐ 排除掉、但仍命中 ASK 的 not_todo 项（⛔ 不静默丢）
            # ⚠ 原 `_st_by_id`（只含 🚧 节）已于 2026-10-05 删除：片覆盖断言的分母换成了
            #   **全账本**（见下方 `_st_any`）⇒ 旧的那份**零消费者**（⛔ 留下会让人以为它还在喂那条断言）。
            # ⭐ 单一事实源：`_lead_mark`（首标记）+ `_state_of`（**四值**）
            from backlog_status import _lead_mark as _lmf, _state_of as _sof
            for it in items:
                _lm = _lmf(it["status"])
                _st = _sof(it["status"])
                mark = _lm if _lm in ("⛔", "✅", "⏳") else "·"
                if _lm == "⏳":
                    open_n += 1
                if mark == "·":
                    _oth[_lm] = _oth.get(_lm, 0) + 1
                blob = it["text"] + it["status"]
                # ⭐⭐ 2026-10-05 修（`I(a)`，用户逐字「允许」）—— **域收窄**：
                #   ⛔ 旧版把【全部 129 条】都分组，而其中 **46 条的格首已是 `✅`（已收口）**
                #     —— 一条已关的条目，只要它的【关闭说明】里提到过「待裁/用户点头」，
                #        就**永久**算「等你」（⚠ 状态格是 append 累积的）⇒ 报「等你 80」虚高 2.35×。
                #   ⭐ 域 = `_state_of ∉ {done, not_todo}` —— 用**仓里自己的四值权威**（⛔ 不自编尺子）：
                #     它同时避开两个已实测的反例方向：
                #       · 只用「首标记 ≠ ✅」⇒ 会把 `📝`（=「不是待办」，`A54`/`A128` 自陈）收进来；
                #       · 用「状态格紧跟词」⇒ 会**漏掉** `A3`/`A52`/`A8`（真等你，但词在格中段）。
                #   ⚠ 而 `ASK` 正则【逐字不动】—— 仓里另有脚本断言它与本处逐字相同（防漂）。
                #   ⚠ 被排除的**不静默消失**：not_todo 且仍命中 ASK 的，单列出来给人看。
                if _st in ("done", "not_todo"):
                    _n_excl += 1
                    if _st == "not_todo" and ASK.search(blob):
                        _contra.append(it["id"])
                    continue
                _n_dom += 1
                g["等你" if ASK.search(blob) else "等条件" if COND.search(blob) else "说不清"].append(it["id"])
            print("🚧 活动挂起项（⭐ **摘要**；⚠ 全文：`python -X utf8 scripts/backlog_status.py --open`）")
            print("=" * 72)
            print("   ⭐ 按【它等什么】分组 —— 共 **%d 条**（其中 ⏳ %d）：" % (_n_dom, open_n))
            # ⭐⭐ 2026-10-05（`I(a)`）—— **域披露**（⛔ 被排除的不静默消失）
            print("      ⚠ 口径：域 = `_state_of ∉ {done, not_todo}`（⭐ 仓里自己的**四值**权威）"
                  "；⛔ 已排除 **%d 条**（✅ 已收口 / 📝·🧊 非待办）" % _n_excl)
            if _contra:
                print("      ⚠⚠ **状态矛盾**（首标记说「非待办」、正文却在喊「等你」）**%d 条**：%s"
                      % (len(_contra), ", ".join(str(x) for x in _contra[:8])))
                print("         ⇒ ⛔ 不并入「等你」（按首标记权威它**不是待办**），"
                      "⚠ 但**列出来**给你 —— ⛔ 不静默丢（正解 = 去修那一格，⛔ 不是让计数替它兜底）")
            # ⭐⭐ 2026-09-29 —— **口径披露**（⚠ 实测：改前一版用**子串**匹配 + `else→⏳`，
            #   ⭐ 同一批 118 行给出 `⏳ 17 / ⛔ 85`；而权威 `_lead_mark`（**首字符**）给 `⏳ 60 / ⛔ 0`。
            #   ⚠ 差异机制：`"⛔" in status` **把散文里的 ⛔ 也算进去**（本仓已记：
            #     「状态格是自然语言 ⇒ 子串解析会把叙述当裁决」）；且 `else→⏳` 是**无标记默认接受**。
            #   ⇒ ⭐ 现在**与 `backlog_status._lead_mark` 同一把尺子**，且**非三态不并入 ⏳** ✓）
            print("      ⚠ 口径：`⏳` = **状态格首字符**（⭐ 与 `backlog_status._lead_mark` **同一把尺子**）"
                  "；⛔ 首字符非 ⛔/✅/⏳ 的 **%d 条不并入 ⏳**" % sum(_oth.values()))
            if _oth:
                print("         （它们是：%s）"
                      % ", ".join("%s×%d" % kv for kv in
                                  sorted(_oth.items(), key=lambda z: -z[1])[:8]))
            for k in ("等你", "等条件", "说不清"):
                tag = "   ← ⚠ **这一组只有你能动**" if k == "等你" else ""
                print("     %-6s %3d 条%s" % (k, len(g[k]), tag))
            _sum = sum(len(v) for v in g.values())
            # ⚠ 分母 = **域内条数**（`_n_dom`），⛔ 不是 `len(items)`（那是含已收口的总人口）——
            #   否则这条断言会在【正确的收窄】上直接变红（准则：断言的分母必须跟口径一起改）。
            if _sum != _n_dom:
                print("   ⛔⛔ **覆盖闭合失败**：各组之和 = %d ⚠ ≠ 域内 %d ⇒ 有 %d 条【没落进任何组】"
                      " ⇒ ⛔ **不静默降级**（⚠ 别信上面的计数）" % (_sum, _n_dom, _n_dom - _sum))
            else:
                print("   ⭐ **覆盖闭合 = OK**（各组之和 %d == 域内 %d）" % (_sum, _n_dom))
            print("   ⚠ 本摘要**不列条目正文**（⚠ 顾问：计数只保数量、不保身份）")
            print("   ⇒ ⭐ **每条仍可达**：`python -X utf8 scripts/backlog_status.py --open` 列出全量 ✓")
            # ⭐⭐ 2026-09-29 12:4x —— **片的列表**（⚠ 顾问 Q1 的核心：⭐ 前 N 是【前 N 组】）
            #   ⚠ 「等你」那一组 58 条若只给计数 ⇒ ⭐ 正是顾问说的「计数只保数量、不保身份」✓
            #   ⇒ ⭐ 故读 `docs/anchor/slices.json`（⚠ 由外部顾问聚类 + **本仓机械验证过**：
            #     ⭐ 无重复 · **覆盖闭合**（缺 0 多 0）· **片名全是判定式**）✓
            try:
                import json as _json
                import pathlib
                _sp = pathlib.Path(os.path.join(ROOT, "docs", "anchor", "slices.json"))
                if _sp.is_file():
                    _d = _json.loads(_sp.read_text(encoding="utf-8"))
                    _sl = _d.get("slices") or []
                    if _sl:
                        # ⚠⚠ 2026-09-29 13:0x —— **片必须对「等你」组做【真闭合断言】**（⛔ 不再靠人去 --open 对）
                        #   ⭐ 实测：注入输出原写「「等你」77 条 → 6 片」，而 6 片**只有 58 个 id**
                        #     ⇒ ⚠ 那是一句**假覆盖声明**；⭐ 真缺口 **43 条**（在「等你」里、不在任何片）
                        #     ⚠ 另有 **16 条**相反方向（在片里、已不在「等你」）✓
                        #   ⭐ 外部顾问 Q4 逐字：「**压缩会重新制造不可见**：分组计数必须和明细计数闭合；
                        #     ⛔ 否则你又把个体藏进『片』里」⟵ ⚠ **本笔量到的正是这个**
                        # ⚠⚠ 2026-09-29 13:1x —— **先剥 markdown 装饰再比**（⛔ 别把装饰差当覆盖差）
                        #   ⭐ 实测：不剥时 `**A10**` vs `A10` 会报 **77 漏 / 58 多**，而它们**是同一个 id**
                        #   ⚠ 与本仓「编号空间撞车」的区别：那条禁的是**跨命名空间**归一（`A61` vs `#61`）；
                        #     而 `**A10**` 与 `A10` **同属一个 id 空间**，只是装饰 ⇒ ⭐ 剥装饰**不是归一化**
                        #   ⚠ 且**两个数都报**（剥离前 / 剥离后）⇒ ⛔ 不把口径藏起来 ✓
                        def _bare(x):
                            return re.sub(r"[\s*~]", "", str(x))
                        _u = set(_bare(x) for x in (_d.get("unclustered") or []))
                        _sids = [_bare(x) for _x in _sl for x in (_x.get("ids") or [])]
                        _cov = set(_sids) | _u
                        # ⚠⚠ 2026-10-05 口径订正 —— **本节的分母换域**（用户「要按现状重切」之后）：
                        #   `docs/anchor/slices.json` 的人口自 2026-10-05 起是【全账本 等你】(67)，
                        #   ⛔ 不再是 🚧 活动挂起项那一节(30)。⚠ 分母不跟着换 ⇒ 片里那 37 条会被
                        #   判成「账本里找不到」= 把【我自己做的收窄】报成破裂（假红，准则 17：
                        #   半个修复比没有修复更误导）。⚠ 且**这确实发生过**（提交 42d6a92a 后
                        #   `test_pending_waiting_group_caliber` 当场变红）。
                        #   ⇒ ⭐ 分母改用**同一把权威量具** `backlog_open_composition`（全账本口径），
                        #     标签由它 `labels()` **同一个函数**产出（⛔ 不在此重写一份，准则 32）。
                        import backlog_open_composition as _boc
                        _bmeta, _bpop, _ball = _boc.load()
                        _want = set(_bare(x) for x in _boc.labels(_boc.composition(_bpop)["等你"]))
                        # ⚠ 「多」的分类要用**全账本**的状态（⛔ 只用 🚧 节那份 ⇒ 别的节一律算「找不到」）
                        _st_any = {_bare(x["id"]): x["st"] for x in _ball}
                        _miss = sorted(_want - _cov)
                        _extra = sorted(_cov - _want)
                        print("   ⭐⭐ **全账本「等你」%d 条 → %d 片**（⭐ 一次点头裁一片；"
                              "⚠ 片名即「要你点头的那件事」）：" % (len(_want), len(_sl)))
                        print("      ⚠ 本节分母 = **全账本**（⛔ 与上面 🚧 节那一组的 %d 条"
                              "**是两个域**，勿相减）" % len(g["等你"]))
                        for _x in _sl:
                            print("      [%-6s] %-46s %2d 条"
                                  % (_x.get("effort","?"), str(_x.get("name",""))[:46], len(_x.get("ids") or [])))
                        # ⭐⭐ 2026-10-07（账本 `#211` ㈡）：**可达链补最后一步**。
                        #   ⚠ 本行原来只说「片定义在 slices.json」⇒ 从片名到 id 还要自己去开那个 JSON。
                        #   ⭐ 而 `--slice` 子命令【早已存在】（09-29 建的 `backlog_status.py::_slice_cmd`，
                        #   逐字就是为了补这一步）⇒ 能力在、却没有任何一行把读者指过去
                        #   （本仓记忆：接了线但从未被看见）。⛔ 本节只加**这一行**提示，不改编排、不改任何计数。
                        print("      ⭐ 一步取某片的 id：`python -X utf8 scripts/backlog_status.py "
                              "--slice \"<片名片段>\"`（⚠ 片名给片段即可；命中≠1 时它响亮报错 rc=2）"
                              " · ⚠ 片定义仍以 `docs/anchor/slices.json` 为准")
                        # ⭐⭐ **真闭合断言**（⛔ 不靠人看、⛔ 不静默降级）—— 与上面「各组之和」同款
                        # ⭐⭐ 2026-10-05（`I(a)`，用户逐字「允许」）—— **把「多」分类**（⚠ 顾问 Q2 逐字：
                        #   「**不是 (a) 也不是 (b)，选 (c)：把"多"分类**」）：
                        #   ⚠ 收紧域之前这条断言两个方向都要 0（缺 4 / 多 0）；收紧后「缺」翻成「多 46」。
                        #   ⭐ 若「多」一律判红 ⇒ 把一个【正确的收窄】报成破裂（准则17：半个修复更误导）；
                        #   ⭐ 若「多」一律只报告 ⇒ 正是**单向守卫**（准则18：只在见过的那个方向有效）。
                        #   ⇒ 分类：多的那一堆里，
                        #      · `_state_of ∈ {done, not_todo}` ⇒ ⚠ **只报告**（它们本就该出局）
                        #      · 其余（含**不在账本里**的 id）⇒ 🔴 **仍判红**（片表陈旧到指向已消失的 id）
                        _ex_term, _ex_bad, _ex_absent = [], [], []
                        for _x in _extra:
                            _s = _st_any.get(_x)
                            if _s is None:
                                _ex_absent.append(_x)
                            elif _s in ("done", "not_todo"):
                                _ex_term.append(_x)
                            else:
                                _ex_bad.append(_x)
                        # ⚠ 红条件 = 缺 ∪ 多-非终态 ∪ 多-不在账本（⛔ 不是「两个方向都要 0」）
                        if not _miss and not _ex_bad and not _ex_absent:
                            print("      ⭐ **片覆盖 = OK**（片 ∪ 未分组 %d ⊇ 「等你」%d；"
                                  "⚠ 片里另有 **%d 条已收口/非待办** ⇒ ⚠ 只报告、⛔ 不判红）"
                                  % (len(_cov), len(_want), len(_ex_term)))
                        else:
                            print("      ⛔⛔ **片覆盖【破裂】**：⚠ 「等你」里 **%d 条不在任何片** · "
                                  "⚠ 片里 **%d 条既非终态也非「非待办」** · ⚠ 片里 **%d 条在账本里找不到**"
                                  % (len(_miss), len(_ex_bad), len(_ex_absent)))
                            if _miss:
                                print("         漏的（前 12）：%s" % ", ".join(_miss[:12]))
                            if _ex_bad:
                                print("         多的-非终态（前 8 ）：%s" % ", ".join(_ex_bad[:8]))
                            if _ex_absent:
                                print("         多的-账本里没有（前 8 ）：%s" % ", ".join(_ex_absent[:8]))
                            print("         ⚠ 处方：**缺的** ⇒ 把这条等待项**增量挂进** `docs/anchor/slices.json`"
                                  "（挂到已有片，或进 `unclustered`）；"
                                  "**多的-非终态** ⇒ 同上（它已不在「等你」，去片上标它的去向）。"
                                  "⛔ **禁止重新聚类整张片表** —— 片表是按【更早的人口】建的，"
                                  "⛔ 重聚类会制造新的不可见（准则：压缩会重新制造不可见）。")
                        if _ex_term:
                            print("      ⭐ 多-终态 **%d 条**（片里已收口/非待办）⇒ ⚠ 只报告：%s"
                                  % (len(_ex_term), ", ".join(_ex_term[:8])))
            except Exception as _e:
                print("   ⚠ 读片定义失败（%s）—— ⚠ **这不等于「没有片」**，去 `docs/anchor/slices.json` 看"
                      % type(_e).__name__)
            print("   ⚠ 本块原文见总账顶部那一节；⚠ 要本脚本打全量 ⇒ 设 `FINAGENT_PENDING_FULL=1`")

        print("\n" + "=" * 72)
        print("🔴 三条最高批评（2026-09-13/09-15，永久生效）—— 动手前逐条自问")
        print("=" * 72)
        for name, q in CRITIQUES:
            print(f"  {name}")
            print(f"     {q}")
        print()

        # ── 孤儿待办文档扫描（2026-09-22 接线）────────────────────────────────
        # WHY（用户 2026-09-22 点破）：天启至数那件事**做了又丢** —— 13:51 建了采集器、
        #   写了 `docs/apocdata-wiring-plan-20260922.md`，**但总账里一个字都没有** ⇒
        #   下一轮读总账时看不见它 ⇒ 丢。而同一份会话里 `data-source-schedule-audit-20260922.md:66`
        #   **当天就写着**「天启至数 …⚠ 未接线（待办=接线+加计数）」—— **识别到了，只是没进总账**。
        #
        # ⚠ 根因是一条**可复发的形状**：**新文档没有入口，总账才有入口。**
        #   SessionStart 只扫总账 ⇒ 写在 `docs/*.md` 里的待办 = 对下一轮不可见。
        #   ⇒ 逐个补是治标；这里治的是「孤儿文档里的待办没人看见」。
        #
        # ⚠ 只**报告**、不改退出码（同下面哨兵的理由）：孤儿文档大多数是 evidence 件，
        #   本身就**不该**进总账 —— 把它做成阻断闸 = 把正常当缺陷。
        try:
            import re as _re
            import time as _time
            _ledger = open(LEDGER, encoding="utf-8", errors="replace").read()
            # ⚠ 2026-09-26（`A34` / 决定单 `DEC-2` 的①）：原为 **7 词**，而
            #   `scripts/backlog_status.py` 的 `OPEN_MARKS` **早已补过**「待裁/待办/待用户/等你点头」
            #   （用户 2026-09-24 点名授权）⇒ ⭐ **两处名单不一致**，于是「**待裁**」类的孤儿文档
            #   在这条扫描里**永远沉默**（同族：work-style-guard-shape-default-deny「白名单守卫对外永远沉默」）。
            # ⛔ **仍然只报告、不改退出码** —— 本段上方自己的注释逐字：
            #   「把它做成阻断闸 = 把正常当缺陷」（准则 19：先读它自己声明的规矩）。
            # ⭐ **改前量过（口径 = 照本段的真实循环逐文档扫，⛔ 不是扫账本）**：
            #   孤儿文档 **25 → 30**（+5：`backlog-disposition-20260924` · `daily-source-pull-plan` ·
            #   `decision-qfq-repair-order-20260919` · `dt_inst_net-overlay-reframe` · `fix-plan-n10-daemon-freeze`）。
            #   ⚠ 我第一次量错了对象（去数账本里的词频、得到 +321）—— **判据的对象必须是它真实作用的那一个**。
            _mark = _re.compile(r"未执行|未做|待建|未接线|待接线|建议的第一步|下一步"
                                r"|待裁|待办|待用户|等你点头")
            _now = _time.time()
            _orphans = []
            _d = os.path.join(ROOT, "docs")
            _ledger_name = os.path.basename(LEDGER)
            for _f in sorted(os.listdir(_d)):
                if not _f.endswith(".md"):
                    continue
                if _f == _ledger_name:
                    # ⚠ **总账自己**不是孤儿 —— 它是入口本身。
                    #   （实测踩过：初版把它列进了清单，是最典型的自指假阳性。）
                    continue
                _p = os.path.join(_d, _f)
                if (_now - os.path.getmtime(_p)) / 86400 > 21:      # 只看近 21 天
                    continue
                if _f in _ledger or _f[:-3] in _ledger:             # 总账里有入口 ⇒ 不是孤儿
                    continue
                _t = open(_p, encoding="utf-8", errors="replace").read()
                if _mark.search(_t):
                    _orphans.append((os.path.getmtime(_p), _f))
            _orphans.sort(reverse=True)
            if _orphans:
                print("=" * 72)
                print("📄 **孤儿待办文档**（docs/*.md 里有「未执行/未接线」类字样，但**总账零引用**）")
                print("=" * 72)
                for _mt, _f in _orphans[:8]:
                    print(f"  ⚠ {( _now - _mt) / 86400:4.1f}天  {_f}")
                if len(_orphans) > 8:
                    print(f"  … 另有 {len(_orphans) - 8} 个")
                print("  ⇒ 下一轮读总账**看不见它们**。真有待办就把那一行**补进总账**，")
                print("     或确认它只是 evidence（那就不用动）。")
                print()
        except Exception as _e:                     # ⚠ 失败不静默（同下）
            print(f"⚠ 孤儿文档扫描失败（不阻断）: {type(_e).__name__}: {_e}", file=sys.stderr)

        # ── LLM 调用失败可见性（2026-09-22 接线）──────────────────────────────
        # WHY：线上 LLM 失败**零持久化**（`llm_call_log` 无 prompt/原始回复、无「LLM 错」类别、
        #   `setup_logging` 从不传 log_file ⇒ out/err.log 都是 0 字节）。
        #   ⇒ 总账 #163「`_llm.chat` 空返回的**原因未查**」就这样躺了三周。
        #   `llm_client._record_llm_call` 现在把**每一次**调用落进 `llm_calls`
        #   （⚠ 成功也落 —— 因为实测失败是**空响应**，HTTP 200，走不到异常分支）。
        #   **消费者放在这里**（SessionStart 每次必跑）—— 否则又是我今晚刚治过的「买菜不做饭」。
        check_llm_calls()

        # ⚠ 2026-09-23：`check_daemon_panic()` 已随 U1 裁决 (a)（删掉那条闩锁）一并移除 ——
        #   它监控的 `PANIC CIRCUIT` 字符串不再可能产生。见本文件上方说明。

        # ── 交易路径改动 vs 独立复核（2026-09-22 用户点破后加）────────────────
        # WHY：当晚最实的缺口是「N10 是交易路径改动，却只有我自己的测试、没有独立复核」，
        #   而它第二天早上就生效。见 check_trading_path_review 的 docstring
        #   （⚠ 它是**提醒不是闸门** —— 自报标记验证不了复核真的发生过）。
        check_trading_path_review()

        # ── 部署新鲜度（2026-09-22 深夜接线）──────────────────────────────────
        # WHY：实测**工作日没有任何按时刻的部署路径** ⇒ 改动只能靠「崩溃」顺带上线
        #   （302 次 / 35 天 = 8.6 次/天）⚠ **2026-09-30 订正**：那条顺带路径的**主力是
        #   `Server DOWN`（263/302）而⛔ 不是冻结族（39/302）**，且它是**进程级**重启
        #   （`watchdog.bat:53`）⇒ ⭐ 所以 N10 修冻结**只会削掉那 13%**，
        #   ⛔ **不是「路径会被削掉」** —— ⭐ **但"靠故障部署"这件事本身仍然成立，显式路径仍缺** ✓
        # ⭐ 并且：`--require-fresh`（2026-09-30 加）把本检查从【报告】升成【可按需阻断的闸】——
        #   ⚠ **开关未接会话入口**，⚠ 见其处的 WHY（接之前必须先绿一次）。
        # 见 check_deploy_staleness 的 docstring。它量的**不是**「有没有重启机制」，
        # 而是「**跑着的那一份是不是最新的**」—— 同 `work-style-edited-is-not-loaded`。
        check_deploy_staleness()

        # ── 点名编号 vs 状态格（`A77` 修法 ④，2026-09-30 落地）────────────────
        # WHY：⭐ `A77` 逐字「提交信息点名某编号 ⇒ 该编号状态格不得仍是开」；
        #   ⚠ 而它 ⑤ 预警过「若没有任何提交点名 ID，闸恒绿」⇒ ⭐ 那个洞由【下界断言】堵 ✓
        #   ⚠ 本笔实测：`A77` 原判据（`fix(`/`feat(` 开头）**在本仓从未出现过** ⇒
        #     ⭐ 已改成【本仓实际使用的】「点名编号 ∧ 含闭类动词」✓
        #   ⛔ **只报不改**：⭐ 点名 ≠ 该闭（可能有别的子项仍开着）✓
        try:
            import subprocess as _sp
            _r = _sp.run([sys.executable, "-X", "utf8",
                          str(pathlib.Path(__file__).resolve().parent / "check_named_ids_closed.py"),
                          "-n", "300"], capture_output=True, text=True, encoding="utf-8",
                         errors="replace")
            if _r.returncode == 2:
                print("  ⚠ 点名编号闸：**无信息**（下界未达）⇒ ⛔ 不当绿")
            elif _r.returncode == 1:
                print("  ⚠ 点名编号闸：**有候选**（详见 `python -X utf8 "
                      "scripts/check_named_ids_closed.py`）")
        except Exception as e:                     # noqa: BLE001
            print("  ⚠ 点名编号闸跑挂了：%s（⛔ 不静默）" % type(e).__name__)

        # ── 总账「入口」漂移（2026-09-30 接线；账本 `A39` 修法 ① = 该行自陈的推荐方案）──
        # WHY 接在这里：`A39` 的事实是「总账入口是**首版快照**，文档后来长了、入口没长」
        #   ⇒ 而**后加的内容永远不进总账视野**（用户问的「MiMo 为什么被丢了」的机制答案）。
        #   ⚠ 检查器若没人跑，就是**同一类死代码**（与上面点名编号闸、哨兵同族）。
        #
        # ⛔ 为何**只看打印、不并进退出码**：`A39` 把「入口」定性为**快照**
        #   ⇒ ⭐ **漂移是【预期形状】**（实测：4 行里 3 行落后）⇒ 做成阻断闸 = **永远红**，
        #   而「永远红的闸 = 没有闸」（本仓反复吃过这个；同 `freshness_sentinel` 那段的理由）。
        #   ⭐ 它要的是「**让落后可见**」，⛔ 不是「判它不合格」。
        try:
            import subprocess as _sp2
            _r2 = _sp2.run([sys.executable, "-X", "utf8",
                            str(pathlib.Path(__file__).resolve().parent / "entry_drift_check.py")],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
            if _r2.returncode == 3:
                print("  ⚠ 总账入口漂移：**本器自己算不出来**（⛔ 不当绿；详见 "
                      "`python -X utf8 scripts/entry_drift_check.py`）")
            else:
                _lines = [x for x in (_r2.stdout or "").splitlines() if "落后行 = " in x]
                # ⚠ 2026-09-30：**必须带标签** —— ⚠ 第一版只打了 `⭐ 落后行 = 3 / 4`，
                #   而读的人**不知道它是什么**（我自己的 grep 就先没认出来）。
                print("  ⭐ 总账入口漂移（`A39` 修法①，**只报不判**）：%s"
                      % (_lines[0].strip() if _lines
                         else "⚠ 无输出（⛔ 不当绿）"))
        except Exception as e:                     # noqa: BLE001
            print("  ⚠ 总账入口漂移检查跑挂了：%s（⛔ 不静默）" % type(e).__name__)

        # ── 数据新鲜度哨兵（09-19 接线，A12 的「传感器」那一半）──────────────
        # WHY 接在这里: A12 的事实是「`valuation_baostock_hist` 停更 10 天**而无人知**」
        #   —— scheduler 没有它的事件、web_server 里 0 命中。缺的不是修复，是**传感器**。
        #   而 `scripts/freshness_sentinel.py` 若没人跑，就是**同一类死代码**
        #   （fence_check.py 的前车之鉴：docstring 自称「可挂钩子」，挂了 0 个）。
        #   本脚本是**每次会话开头必跑**的体检闸 → 把哨兵接在这里, 它才真的会被看见。
        #
        # ⚠ 为何**不改退出码**: 哨兵报的两类里, 一类是「无每日生产者 · **设计如此**」
        #   （`backfill_valuation_hist_recent.py:4` 明示）, 把它做成阻断闸 = **把设计当缺陷**。
        #   要不要升级成阻断闸, 归用户裁 —— 这里只做**报告**。
        # ⚠ 失败**不静默**: 哨兵跑挂了就大声说出来, 绝不「看不出来 = 没问题」。
        try:
            import importlib.util as _ilu
            _sp = _ilu.spec_from_file_location(
                "freshness_sentinel", os.path.join(ROOT, "scripts", "freshness_sentinel.py"))
            _fs = _ilu.module_from_spec(_sp)
            _sp.loader.exec_module(_fs)
            _r = _fs.evaluate(_fs.sqlite3.connect(
                f"file:{_fs.DEFAULT_DB}?mode=ro", uri=True))
            print("=" * 72)
            print("🩺 数据新鲜度哨兵（只读；细节见 scripts/freshness_sentinel.py --strict）")
            print("=" * 72)
            for _row in _r["rows"]:
                if _row["severity"] == "UNCLASSIFIED":
                    continue        # 单独成一行汇总（否则几十行淹没上面那张表）
                _m = {"OK": "✅", "FAIL": "❌", "INFO": "ℹ️ ", "NODATA": "⚠️ "}[_row["severity"]]
                _lag = "—" if _row["lag"] is None else f"{_row['lag']}"
                print(f"  {_m} {_row['table']:<26} max={str(_row['max']):<12} "
                      f"lag={_lag:<4} {_row['producer'][:38]}")
            if _r["fails"]:
                print(f"  ❌ 落后超容差（有生产者）: {', '.join(_r['fails'])}")
            # 默认拒绝（09-20 加）：不在分类表里的「有日期列且非空」表必须**露脸** ——
            # 沉默与「正常」不可区分才是本体缺陷（WHY 见 freshness_sentinel 的 dated_tables）。
            _un = _r.get("unclassified") or []
            if _un:
                print(f"  ❓ {len(_un)} 张表**不在分类表里**（cadence/生产者未判定, 默认拒绝）: "
                      f"{', '.join(_un[:12])}{' …' if len(_un) > 12 else ''}")
            # `UNVERIFIED`（09-20 预填）：**显式计数**（否则这桶自己就是新的沉默洞）。
            # 逐张明细在 `freshness_sentinel.py` 的报告里；这里只报数, 不淹没会话闸。
            _uv = _r.get("unverified") or []
            if _uv:
                print(f"  ❔ {len(_uv)} 张表**写者未查**（UNVERIFIED · 验证债, 不判 FAIL）: "
                      f"{', '.join(_uv[:12])}{' …' if len(_uv) > 12 else ''}")
            print()
        except Exception as _e:
            print(f"⚠️⚠️ 新鲜度哨兵**没跑成**（{type(_e).__name__}: {_e}）—— "
                  f"⚠ 这是「没有传感器」，不是「数据正常」\n")

        # ── 长跑抢拉/回补 存活哨兵（09-19 接线）─────────────────────────────
        # WHY 接在这里: 09-19 一天三次「死了/空转无人知」——itick token 401 后空转(DB
        #   58.6min 没写)、tqsdk 分钟线死在 6/79(日志 mtime 冻结 45.6h, 无 traceback)、
        #   以及 scripts/_*.log 里成堆的半截日志。它们都**没有**任何传感器。
        #   与 freshness_sentinel 的分工: 那个看「每日生产表是否跟上时钟」, 这个看
        #   「抢拉/回补 job 的**产物是否还在推进**」+ 日志里有没有收尾行。
        #
        # ⚠ 为何**不改退出码**: 与新鲜度哨兵同理 —— 「进程死了」不等于「该自动拉起」,
        #   重启是**行为变更**, 归用户裁。这里只报告（同 longrun_sentinel docstring）。
        # ⚠ 失败**不静默**: 哨兵跑挂了就大声说出来, 绝不「看不出来 = 没问题」。
        try:
            import importlib.util as _ilu2
            _lp = _ilu2.spec_from_file_location(
                "longrun_sentinel", os.path.join(ROOT, "scripts", "longrun_sentinel.py"))
            _ls = _ilu2.module_from_spec(_lp)
            _lp.loader.exec_module(_ls)
            _c = {"market": _ls._open(_ls.MARKET_DB), "minute": _ls._open(_ls.MINUTE_DB)}
            if any(v is None for v in _c.values()):
                print("⚠️⚠️ 长跑存活哨兵：数据库打不开 —— 这是「没有传感器」，不是「一切正常」\n")
            else:
                _r2 = _ls.evaluate(_c, __import__("pathlib").Path(ROOT))
                print("=" * 72)
                print("🏃 长跑抢拉/回补 存活哨兵（只读；细节见 scripts/longrun_sentinel.py --strict）")
                print("=" * 72)
                for _row in _r2["rows"]:
                    _m2 = {"OK": "✅", "DONE": "🏁", "STALLED": "❌", "STALE?": "❔",
                           "DORMANT": "💤", "NODATA": "⚠️ "}[_row["severity"]]
                    _lg = "—" if _row["lag"] is None else f"{_row['lag']}{_row['lag_unit']}"
                    print(f"  {_m2} {_row['name']:<19} {_row['table']:<26} 停更={_lg:<8} "
                          f"{_row['severity']}")
                if _r2["stalled"]:
                    print(f"  ❌ **确定的中途停摆**: {', '.join(_r2['stalled'])}"
                          f"（产物停更 + 日志无收尾行）")
                if _r2["stale_unknown"]:
                    print(f"  ❔ 停更但无完成标记可判（只报事实）: {', '.join(_r2['stale_unknown'])}")
                print("  ℹ️ 只报告不重启：自动拉起进程是行为变更，归用户裁。")
                print()
        except Exception as _e:
            print(f"⚠️⚠️ 长跑存活哨兵**没跑成**（{type(_e).__name__}: {_e}）—— "
                  f"⚠ 这是「没有传感器」，不是「一切正常」\n")

        # ── 研究预注册到期哨兵（2026-09-27 接线）──────────────────────────────
        # WHY 接在这里: `scripts/prereg_flow_chase_correction.py:55` 逐字写着
        #   「未来交易日 <466(main) 只记录不判定; 满 466 一次性判定(a)」，
        #   而那个到期点是 **≈2028-08**（:45 逐字「(2026-09-14 起 ≈2028-08)」）。
        #   ⚠ 实测：全仓搜 `data_insufficiency_threshold` = **1 处**（就在定义它的文件里）
        #   ⇒ ⭐ **那条规则是【声明】，没有消费者，也没有任何东西会提醒你它还差多少**
        #   ⇒ 同族于本仓「接了线但从未被看见」，⚠ 而它连"线"都还没有。
        # ⚠ 为何**不改退出码**: 与新鲜度/长跑哨兵同理 —— 「到期」不等于「该自动判定」，
        #   判定是**行为变更**（判据 (a) 的结论），归用户裁。这里只报告。
        # ⚠ 失败**不静默**: 哨兵跑挂/日历打不开就大声说出来。
        try:
            import importlib.util as _ilu4
            _pp = _ilu4.spec_from_file_location(
                "prereg_due_sentinel", os.path.join(ROOT, "scripts", "prereg_due_sentinel.py"))
            _ps = _ilu4.module_from_spec(_pp)
            _pp.loader.exec_module(_ps)
            _rc4 = _ps.report(_ps.evaluate(_ps._Cal(), __import__("datetime").date.today()))
            if _rc4 == 2:
                pass          # ⚠ 哨兵自己已经把「没跑成 / 登记表空」大声印出来了
        except Exception as _e:
            print(f"⚠️⚠️ 预注册到期哨兵**没跑成**（{type(_e).__name__}: {_e}）—— "
                  f"⚠ 这是「没有传感器」，不是「一切正常」\n")

        # ── 部署后验收（2026-09-23 接线）──────────────────────────────────────
        # WHY：今晚 15 个提交**全部「已加载」但几乎没一个「已生效」**（加载≠生效），
        #   而**没有任何东西**回答「明天谁会告诉我这些改动 work 没 work」。
        #   同 A12（`valuation_baostock_hist` 停更 10 天而无人知）：**缺的不是修复，是传感器**。
        # ⇒ 期望表 + 判据见 `scripts/post_deploy_verify.py`（含 --selftest 双向喂靶）。
        # ⚠ 传 `quiet_if_clean=True`：没 ❌ 时只印一行 —— 否则天天刷 11 行，
        #   按「长度与被读概率反相关」就没人看了，等于没有传感器。
        try:
            import importlib.util as _ilu3
            _pp = _ilu3.spec_from_file_location(
                "post_deploy_verify", os.path.join(ROOT, "scripts", "post_deploy_verify.py"))
            _pv = _ilu3.module_from_spec(_pp)
            _pp.loader.exec_module(_pv)
            _pv.run(quiet_if_clean=True)
        except Exception as _e3:
            print(f"⚠️⚠️ 部署后验收**没跑成**（{type(_e3).__name__}: {_e3}）—— "
                  f"⚠ 这是「没有传感器」，不是「一切正常」\n")

        # ── 死任务普查（2026-09-23 接线）──────────────────────────────────────
        # WHY：实测查到 **5 条**任务「Enabled=True / State=Ready 但 Next 为空 ⇒ 永不再跑」，
        #   而**没有任何东西在看着它们** —— 其中一个正是别人据以推断「明早会自动换新代码」
        #   的依据（那个推断是错的）。同一族：**看起来在工作**。
        # ⚠ 锚点教训（我自己今晚踩的）：往长函数里插代码，要锚在**块的结束标记**上
        #   （`except` / `finally` / 缩进退回处），**不要锚在块内部的一行** ——
        #   我锚在 `_pv.run(...)` 上，把它插进了 try/except 中间，直接把 `except` 挤掉了。
        # 见 check_dead_scheduled_tasks 的 docstring（判据是 Next，不是 Enabled）。
        check_dead_scheduled_tasks()

        # WHY：`data_source_registry.py` 自称「单一事实源…每日检查触发」，而**没人跑它**
        #   —— itick 的源 09-19 到期、仓内五处全写「不过期」、到 09-23 才由用户点出。
        #   挂在这里 = 挂到【已有】通道（准则 09），且**下一次会话即生效**（无需重启）。
        #   见 check_source_expiry 的 docstring 与总账 A22。
        check_source_expiry()

        # WHY（2026-09-29 实测）：`FinAgent_0800_restart_daily` 每天 08:00 跑
        #   `scripts/restart_and_verify.py`，⚠ 而那个任务的动作**没有任何重定向**
        #   ⇒ ⭐ **计划任务的 stdout 默认被丢弃**（⚠ 实测：07:50–09:00 之间没有任何 .log 被改过）
        #   ⇒ ⚠ 而那个脚本里接了**两个哨兵**（`curriculum_gate` / `freshness_sentinel --strict`）
        #     **无论红绿都不可见** —— 这正是本仓已记的「**告警必须写在写者内部**」。
        #   ⭐ 修法分两步：① 那个脚本已加 **tee 落盘**（`logs/restart_and_verify_*.log`）✓
        #     ② **本处 = 第二步**：把「**08:00 的日志里有 FAIL**」接进【已被 SessionStart 调用的本通道】✓
        #   ⚠ 形状要求（⚠ 因为本脚本每会话都跑）：**只读最新一个日志 · 干净时完全静默 · 没有日志也静默**
        #     ⇒ ⛔ 不许变成噪声源（本仓已记：「第一天就满屏 FAIL 的哨兵比没有更坏」）✓
        check_0800_log()
        check_anchor_budget()

    return gate(items) if do_gate else 0


if __name__ == "__main__":
    sys.exit(main())
