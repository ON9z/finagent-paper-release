# -*- coding: utf-8 -*-
"""公告**语义解析**（AI 层）—— 把 `announcements_apocdata` 的正文变成可消费的摘要/重要性/情感。

═══════════════════════════════════════════════════════════════════════════
分层（用户 2026-09-22 定调，与 `docs/apocdata-wiring-plan-20260922.md` §七 一致）
  原料     = ApocData `/announcements` 元数据 + **巨潮 PDF 正文（我们自己抓，走 pdftotext）**
  语义主体 = **DeepSeek**（本模块）—— 重要性/情感/摘要都是**语义判断**
  格式辅助 = 本地 `qwen2.5-3b-instruct` —— L2 实测「格式类胜任、语义类掉」⇒ **本模块不用它**
  旁证     = 妙想 MCP（尚未接）
  ⚠ **不需要等蒸馏成功**：蒸馏只省「格式那一半」，语义那半本来就得 DeepSeek。

⚠⚠ **截断策略与「依据可查」（实测驱动）**
  正文长度实测 **493 ~ 136,559 字**，其中 **2 篇 >5 万字**（半年报）⇒ 单 prompt 装不下。
  ⇒ 只取**前 `MAX_CHARS` 字**（财报的「重要提示 / 第一节」都在前面）。
  ⚠ 并把**实际送入的字数**写进 `parsed_chars`、是否截断写进 `truncated` ——
    **摘要的「依据」必须可查**。否则「读完 13 万字写的摘要」与「只读了前 6000 字写的」
    在下游看起来**一模一样**（本项目「口径混用不标注」那一类病）。

用法:
    python -m src.agent.announcement_parser              # 解析待处理（默认上限 60）
    python -m src.agent.announcement_parser --cap 5      # 先小批试
    python -m src.agent.announcement_parser --dry-run    # 只看会解析哪些，不调 LLM
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 单篇送入 LLM 的最大字符数。实测最长 136,559 字 ⇒ 必须截断。
MAX_CHARS = 6000
# 每次运行最多解析多少篇（LLM 要花钱/时间；触顶**响亮报数**，不静默截断）。
DAILY_PARSE_MAX = 60
# 只解析「够长、值得解析」的正文；太短的（<200 字）没有信息量
MIN_CHARS = 200

# ⚠ 2026-09-27（账本 `U9`）：`--reparse` 的**待重跑哨兵**。
#   ⭐ 它写进【既有列】`parse_model` —— ⭐ 而写回时那一列会被换成**真模型名**
#   ⇒ ⛔ **该行自动离开待跑态** ⇒ ⭐ 两阶段靠它自洽，**零 schema 变更**。
#   ⚠ 取值必须**不可能与真模型名撞**（⭐ 实测真值是 `deepseek-v4-flash` 或 NULL）。
_REPARSE_PENDING = "__REPARSE_PENDING__"

# ⚠⚠ 2026-09-22 实测更正：本提示词原为
#     "…判断要保守：拿不准就判 2 分、情感判「中性」。"
#   ⇒ 那一句把这一维**压成了近似常数函数**：37 篇标注里 `importance` 的 **`5` 从未出现**、
#     `2` 占 54%；`sentiment_ai` **中性 86.5%**。
#   ⇒ 而这条数据是「蒸馏/统计」的标签来源 ⇒ **上界 = 学会输出「2 星/中性」**。
#
#   **配对 A/B 实测（同 12 篇公告、同模型、只换提示词）**：
#     A(保守) importance = {1:1, 2:8, 3:2, 4:1}  ← 2 占 67%、无 5
#     B(本版)  importance = {1:2, 2:3, 3:1, 4:4, 5:1}  ← 1~5 全用到
#     逐条只有 **4/12 一致** ⇒ **退化主要是「提示词」造成的，不是语料本身**。
#     （茅台半年报 A=2→B=4；华远控股权益变动 A=3→B=5；新华文轩收购 A=2/中性→B=4/利好）
#   ⚠ **未完全解释的一半**：情感那一维 B 仍以中性为主（10/12）⇒ 可能确实「多数公告对股价中性」，
#     这部分**不是提示词能修的**，**不要据此宣称「情感已修好」**。
_SYSTEM = ("你是A股公告分析助手。只输出 JSON，不要任何解释文字。"
           "请按公告对公司基本面的**实际影响面**评分：日常事务(会议/制度/独董意见)=1，"
           "常规经营信息=2，需关注的变化=3，较重要=4，重大(重组/并购/退市/重大诉讼/业绩大幅变动)=5。"
           "1 到 5 都要用到，不要一律给 2 分。")

# ⭐ 情感枚举的**唯一来源**（2026-10-06）：`_PROMPT` 与下面的 `_GATE_SCHEMA` 都由它渲染
#   ⇒ ⛔ 两份手打副本不可能分叉。
#   ⚠ 这一条是**复原**来的：本轮之前另有一个会话（2026-10-05 21:2x）做过同一件修复，
#     那个会话的 `tests/test_announcement_parser_contract_gate.py` 有一条断言
#     `test_sentiment_enum_is_same_sourced_as_the_prompt` 检查 `ap._SENTIMENTS` ——
#     而**那份源码从未 `git add` 过**（86 个 unreachable blob 里 0 命中）⇒ 已不可恢复。
#     我从 `__pycache__` 里那份遗留 `.pyc` 复原了这条设计要点。
_SENTIMENTS = ("利好", "利空", "中性")

_PROMPT = ("""公告标题：{title}
股票代码：{symbol}
公告日期：{ann_date}

正文{trunc_note}：
{body}

请输出 JSON：
{{"summary": "一句话摘要，40 字以内，说清发生了什么",
  "importance": 1到5的整数（5=重大：重组/并购/退市/重大诉讼/业绩大幅预亏；
                            1=例行：会议通知/制度修订/独董意见）,
  "sentiment": %s}}""" % (" 或 ".join('"%s"' % s for s in _SENTIMENTS)))

# ⚠⚠ 2026-10-06（账本 A129 第 1 步）：**写库前的结构化闸门**。
#   动机（实测）：本模块原先 `json.loads(raw)` → `d.get("summary")`。键名一错，
#   `.get()` 返回 None ⇒ `str(None or "")` = **把空串写进生产库且不报错**。
#   ⭐ 而下一轮的取数条件是 `summary IS NULL` ⇒ **空串不是 NULL** ⇒
#     这一行**永远不会被重跑** ⇒ 是「**静默且永久**」的空白摘要。
#   ⇒ 现在：`chat_structured` 校验不过 ⇒ **拒绝写**（留 NULL ⇒ 下轮自然重跑），
#     并把原始回复与错误落死信。见 `docs/audit-20261005/deepseek-a129-v2-shape-20261006.md`。
#
#   ⚠ 本 schema 是**闸门**用的：⛔ **不含** `additionalProperties`（顾问 Q2：
#     云走 `json_object`、没有语法约束 ⇒ 多吐一个键是正常的，判失败会误拒真应答）。
#     ⚠ 而本 provider = deepseek **确实拿不到** `json_schema`（实测 HTTP 400）
#     ⇒ 本模块**永远**走 `actual_mode="json_object"` + 本地校验 + `degraded=True`。
_GATE_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "importance": {"type": "integer", "minimum": 1, "maximum": 5},
        # ⭐ 枚举来自唯一来源 `_SENTIMENTS`（⛔ 不手打第三份副本）。
        "sentiment": {"type": "string", "enum": list(_SENTIMENTS)},
    },
    "required": ["summary", "importance", "sentiment"],
}

#: 死信目录（`logs/` 已被本仓 gitignore ⇒ 不污染仓库、不进任何提交）。
_DEADLETTER_DIR = Path("logs/tmp/llm_shadow/deadletter")


def _record_deadletter(env: dict, sym: str, adate: str, title: str) -> None:
    """把**拒绝写库**的那一条落盘：原始回复 + 错误 + trace_id（顾问 Q2）。

    ⚠ 本函数**绝不抛出** —— 死信记录失败不能反过来弄挂主流水线。
    """
    try:
        _DEADLETTER_DIR.mkdir(parents=True, exist_ok=True)
        rec = {
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "trace_id": env.get("trace_id"), "symbol": sym, "ann_date": adate, "title": title,
            "provider": env.get("provider"), "model": env.get("model"),
            "requested_mode": env.get("requested_mode"), "actual_mode": env.get("actual_mode"),
            "capability": env.get("capability"), "degraded": env.get("degraded"),
            "attempts": env.get("attempts"), "schema_hash": env.get("schema_hash"),
            "errors": env.get("errors"), "raw": env.get("raw"),
        }
        with open(_DEADLETTER_DIR / ("%s.jsonl" % datetime.now().strftime("%Y%m%d")),
                  "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as e:                     # ⚠ 不静默，但**绝不抛出**
        print("    ⚠ 死信落盘失败（不阻断）: %s: %s" % (type(e).__name__, e), flush=True)


def _ensure_columns(conn) -> None:
    """幂等补列（SQLite 没有 ADD COLUMN IF NOT EXISTS，得先查 PRAGMA）。"""
    have = {r[1] for r in conn.execute("PRAGMA table_info(apocdata_announcements)")}
    for name, ddl in (("summary", "TEXT"), ("importance", "INTEGER"),
                      ("sentiment_ai", "TEXT"), ("parsed_at", "TEXT"),
                      ("parsed_chars", "INTEGER"), ("truncated", "INTEGER"),
                      ("parse_model", "TEXT")):
        if name not in have:
            conn.execute("ALTER TABLE apocdata_announcements ADD COLUMN %s %s" % (name, ddl))
    conn.commit()


def _mark_reparse_pending(conn) -> int:
    """阶段①：把「有正文」的行标记成待重跑。**返回标记行数。**

    ⚠ 只写既有列 `parse_model` 的哨兵值 ⇒ ⛔ 不碰 `summary` / `importance` / `sentiment_ai`
      （那是 `U9` 的判据：中断后 `summary IS NULL` 的行数 = 0）。

    ⭐ 2026-10-01 从 `parse_pending` 里【抽出来成具名函数】，理由有二（准则 15）：
      ① 它是**写操作**，和 dry-run 的边界必须一眼看得见；
      ② ⚠ 原来唯一能「单独跑阶段① 而不跑阶段②」的办法，是借 `--dry-run` 那个洞 ——
         修好那个洞之后，测试就没有别的入口了 ⇒ 抽成函数，测试可以直接调它。
    """
    n = conn.execute(
        "UPDATE apocdata_announcements SET parse_model=? WHERE content IS NOT NULL",
        (_REPARSE_PENDING,)).rowcount
    conn.commit()
    return n


def _dry_preview(conn, cap: int, reparse: bool) -> int:
    """`--dry-run` 的**只读**预览：⛔ 不建列、⛔ 不打标记、⛔ 不写任何一行。

    ⚠ 2026-10-01（账本 A117）—— 原实现把 dry-run 早退放在 `_ensure_columns()`（DDL + commit）
      与阶段① 的 `UPDATE` + commit **之后** ⇒ ⭐ **`--reparse --dry-run` 会真的写库**，
      而模块 docstring 声明的是「只看会解析哪些，不调 LLM」。⇒ 预览挪到【任何写之前】。
    """
    have = {r[1] for r in conn.execute("PRAGMA table_info(apocdata_announcements)")}
    need = {"summary", "importance"} | ({"parse_model"} if reparse else set())
    missing = sorted(need - have)
    if missing:
        print("  [dry] ⛔ 无法预览：表缺列 %s（⚠ --dry-run 不建列；要补列请去掉 --dry-run）"
              % ", ".join(missing), flush=True)
        return 0

    if reparse:
        print("  [dry] ⚠ 阶段① 打标记是【写操作】⇒ 本次不执行（⛔ 库里一个字都没动）", flush=True)
        where = "content IS NOT NULL"
    else:
        where = "content IS NOT NULL AND summary IS NULL"
    rows = conn.execute(
        "SELECT symbol, ann_date, title, content FROM apocdata_announcements "
        "WHERE " + where + " AND LENGTH(content) >= ? ORDER BY ann_date DESC",
        (MIN_CHARS,)).fetchall()
    if not rows:
        print("  没有待解析的公告（有正文但 summary 为空）" if not reparse
              else "  没有待重跑的公告（⛔ 表里没有 content 非空的行）", flush=True)
        return 0
    print("  待%s %d 篇（正文 >= %d 字）"
          % ("重跑" if reparse else "解析", len(rows), MIN_CHARS), flush=True)
    for r in rows[:cap][:6]:
        print("    [dry] %s %s %s (%d 字)" % (r[0], r[1], r[2][:34], len(r[3])), flush=True)
    if len(rows) > cap:
        print("  ⚠⚠ 待处理 %d 篇 > 上限 %d ⇒ 真跑时会**截断**到 %d 篇"
              % (len(rows), cap, cap), flush=True)
    return 0


def parse_pending(cap: int = DAILY_PARSE_MAX, dry_run: bool = False,
                  reparse: bool = False) -> int:
    """解析「有正文但还没解析」的公告。返回成功篇数。

    `reparse=True` ⇒ **连已解析的也重跑**（清掉 summary 让它重新入库）。
    ⚠ 为什么需要它：**换了提示词之后，旧标注是另一套口径**（实测：保守版 2 分占 67%、无 5；
      改后 1~5 全用到），**混在一张表里就是「口径混用不标注」**。
    """
    conn = sqlite3.connect(DB)
    try:
        conn.execute("PRAGMA busy_timeout=120000")
        # ⚠⚠ 2026-10-01 修（账本 A117）—— dry-run 必须在【任何写操作之前】返回。
        #   原实现把早退放在 `_ensure_columns()`（DDL + commit）与 reparse 阶段①的
        #   UPDATE + commit **之后** ⇒ ⭐ `--reparse --dry-run` 会真的写库（补列 + 标记，
        #   而标记会改 `parse_model`）—— 与模块 docstring「只看会解析哪些」直接矛盾。
        if dry_run:
            return _dry_preview(conn, cap, reparse)
        _ensure_columns(conn)
        if reparse:
            # ⚠⚠ 2026-09-27 改【两阶段】（账本 `U9`，⛔ 三处 `prod_or_trade` 里已点名的这一条）——
            #   原来是【先清后写】：`SET summary=NULL, importance=NULL, sentiment_ai=NULL`
            #   ⇒ ⚠ **中断在「清完」与「重跑完」之间 ⇒ 那批标注停在 NULL，而它们与「本来就没解析过」
            #     逐字不可区分**（⭐ 实测爆炸半径：有标注 **115 行**）。
            #   ⇒ ⭐ 改成：**阶段① 只【标记】待重跑（⛔ 不碰 summary/importance/sentiment_ai）**；
            #     **阶段② 逐行解析并写回**（写回本就把 `parse_model` 换成真模型名 ⇒ **该行自动离开待跑态**）。
            #   ⇒ ⭐ **判据（本行 F 类逐字给的）**：「**中断后 `summary IS NULL` 的行数 = 0**」✅
            #     （⚠ 因为本阶段【一个字都没动 summary】）。
            #   ⭐ 而且它**可续**：下一轮选 `parse_model = __REPARSE_PENDING__` 就接着跑。
            #   ⚠ 零 schema 变更：`parse_model` 是**既有列**（⭐ 实测它现在存的是 `deepseek-v4-flash`
            #     或 NULL）⇒ ⭐ 用一个**不可能与真模型名撞**的哨兵值即可。
            n = _mark_reparse_pending(conn)
            print("  [reparse] 已【标记】%d 行待重跑（⚠ 阶段①：⛔ 未碰 summary —— "
                  "中断也只丢标记，⛔ 不丢标注）" % n, flush=True)
        # ⚠⚠ 两阶段的【阶段②选行】（账本 `U9`）：**重跑模式按哨兵选，⛔ 不按 `summary IS NULL`**
        #   —— ⭐ 这是「先清后写」与「先标记后写」的分界：
        #     · 旧写法选 `summary IS NULL` ⇒ ⚠ **必须先把它清掉** ⇒ 才有那个中断窗口；
        #     · 新写法选 `parse_model = 哨兵` ⇒ ⭐ **summary 全程不动**。
        if reparse:
            rows = conn.execute(
                "SELECT symbol, ann_date, title, content FROM apocdata_announcements "
                "WHERE content IS NOT NULL AND parse_model = ? AND LENGTH(content) >= ? "
                "ORDER BY ann_date DESC", (_REPARSE_PENDING, MIN_CHARS)).fetchall()
            if not rows:
                print("  没有待重跑的公告（⚠ 阶段①没标记到任何行；⛔ 旧标注完好）", flush=True)
                return 0
        else:
            rows = conn.execute(
                "SELECT symbol, ann_date, title, content FROM apocdata_announcements "
                "WHERE content IS NOT NULL AND summary IS NULL AND LENGTH(content) >= ? "
                "ORDER BY importance IS NOT NULL, ann_date DESC", (MIN_CHARS,)).fetchall()
            if not rows:
                print("  没有待解析的公告（有正文但 summary 为空）", flush=True)
                return 0
        truncated = len(rows) > cap
        if truncated:
            print("  ⚠⚠ 待解析 %d 篇 > 上限 %d ⇒ **截断**，本次只解析 %d 篇"
                  % (len(rows), cap, cap), flush=True)
            rows = rows[:cap]
        print("  待解析 %d 篇（正文 >= %d 字）" % (len(rows), MIN_CHARS), flush=True)

        from src.agent.llm_client import LLMClient, normalize_structured
        from src.agent.llm_router import route_model, require_off_peak
        require_off_peak("announcement_parser")      # 高峰只 warn（成本 ×2），不阻断流水线
        llm = LLMClient(provider=route_model("announcement_parser"),
                        task="announcement_parser")
        ok, fail, now = 0, 0, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for i, (sym, adate, title, content) in enumerate(rows, 1):
            body = content[:MAX_CHARS]
            trunc = len(content) > MAX_CHARS
            try:
                env = llm.chat_structured(
                    prompt=_PROMPT.format(
                        title=title, symbol=sym, ann_date=adate, body=body,
                        trunc_note="（⚠ 已截断：只送入前 %d 字，全文 %d 字）" % (MAX_CHARS, len(content))
                                   if trunc else ""),
                    schema=_GATE_SCHEMA,
                    # ⚠ max_tokens 实测：**300 给小了** —— 23 篇里 2 篇报
                    #   `JSONDecodeError: Unterminated string`（响应被截断，JSON 断在字符串中间）。
                    #   500 给足（摘要 40 字 + 结构 ≈ 100~150 tokens）。
                    # ⚠⚠ 2026-09-22 实测根因（总账 #163「空返回原因未查」的答案）：
                    #   `deepseek-v4-*` **是推理模型** —— token 先被推理吃，剩下的才给正文。
                    #   `max_tokens` 给小了 ⇒ `finish_reason='length'` + **正文为空**
                    #   ⇒ 调用方 `json.loads("")` 炸成 `JSONDecodeError: char 0`。
                    #   实测：`max_tokens=10` ⇒ 空；`100/500/2000` ⇒ 正常。
                    #   **这类失败看起来像「模型抽风」，实际是参数给小了 —— 且它静默。**
                    #   （全仓另有 15+ 处 `max_tokens` 在 200~600，**未逐个改**；现在靠
                    #     `llm_calls` 表可见 —— 见 `check_pending.py` 的消费者段。）
                    system=_SYSTEM, temperature=0.2, max_tokens=2000,
                    task="announcement_parser",     # 账本 A131：构造处已带，按次再声明一次更稳
                    fallback="return")              # ⛔ 不抛：逐条拒绝写、批次继续
                # ⛔ 拒绝写：宁可留 NULL（下一轮 `summary IS NULL` 会自然捞回）也不把
                #   空串/超范围写进生产库。⚠ 这一句就是本步的**全部意义**。
                if not env["ok"]:
                    _record_deadletter(env, sym, adate, title)
                    raise ValueError("结构化校验未通过: " + "; ".join(env["errors"])[:160])
                d = normalize_structured(env["parsed"], _GATE_SCHEMA)
                conn.execute(
                    "UPDATE apocdata_announcements SET summary=?, importance=?, sentiment_ai=?, "
                    "parsed_at=?, parsed_chars=?, truncated=?, parse_model=? "
                    "WHERE symbol=? AND ann_date=? AND title=?",
                    # ⚠ 这里**直接下标**（⛔ 不用 `.get`）：校验+白名单已保证三键齐全，
                    #   若还缺键那是我这一层的 bug ⇒ **必须响亮炸**，⛔ 不许再静默写空。
                    (str(d["summary"])[:200], int(d["importance"]), str(d["sentiment"]),
                     now, len(body), 1 if trunc else 0, getattr(llm, "model", ""),
                     sym, adate, title))
                conn.commit()            # ★ 每次写完立刻提交，不让写事务跨网络
                ok += 1
            except Exception as e:
                fail += 1
                print("  [%d/%d] %s 失败: %s: %s"
                      % (i, len(rows), sym, type(e).__name__, str(e)[:90]), flush=True)
            if i % 10 == 0 or i == len(rows):
                print("  [%d/%d] 成功 %d / 失败 %d" % (i, len(rows), ok, fail), flush=True)
        print("  完成：成功 %d / 失败 %d" % (ok, fail), flush=True)
        return ok
    finally:
        conn.close()


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=int, default=DAILY_PARSE_MAX)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reparse", action="store_true",
                    help="连已解析的也重跑（⚠ 换提示词/口径后必须用它，否则新旧口径混在一张表里）")
    a = ap.parse_args()
    print("=== 公告语义解析（DeepSeek；重要性/摘要/情感）===")
    try:
        n = parse_pending(cap=a.cap, dry_run=a.dry_run, reparse=a.reparse)
    except Exception as e:
        print("  ❌ 失败: %s: %s" % (type(e).__name__, str(e)[:160]))
        return 1
    print("  完成，解析 %d 篇" % n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
