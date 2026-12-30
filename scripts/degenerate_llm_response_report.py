# -*- coding: utf-8 -*-
"""**退化响应**判据（账本 `U8` 的处方落地）—— ⭐ **规则验证器**的第一块。

## 为什么有它（⚠ 出处逐字）

账本 `U8` 的 2026-09-25 订正逐字：
> 把待办从「**换提示词**」改成**一条可落盘判据**：
> **空响应 = 返回串长度 < N 或与前 N 次重复率 > X**，且该判据要写进日志落盘

⭐ 而它同时是本项目**唯一可行的「小模型」用途**的**前提**（⚠ 外部顾问的裁定，逐字）：
> 「你该训的不是『预测模型』，而是『**可验证反馈的压缩器/验证器**』——把小模型用在
>   **外部 API 的不稳定处**，做重试、校验、降级」
⇒ ⭐ **没有规则验证器 ⇒ 没有反馈 ⇒ 没有标签 ⇒ 没有可训练的东西** ✓

## 它做什么（⚠ 只读）

读 `llm_calls`（⚠ 它有 `response_chars` / `empty_content` / `finish_reason` / `task`），
按 `U8` 的两条判据标出**退化响应**：
- **判据甲（短）**：`response_chars < MIN_CHARS`
- **判据乙（重复）**：⚠ **与前 N 次同 task 的响应正文重复率 > X**
  ⚠ 而 `llm_calls` **不存正文**（只有长度与 usage）⇒ ⭐ **本脚本只能做判据甲**，
  判据乙**需要一个存正文的地方** ⇒ ⭐ **那正是本脚本要报出来的【缺口】** ✓

## ⚠⚠ 三条纪律
1. ⛔ **只读**：⛔ 不写库、⛔ 不改 schema、⛔ 不改任何文件
2. ⭐ **断言下界**：读不到 / 解析不出 ⇒ **非零退出**，⛔ 不许输出「没有退化响应」
3. ⚠ **作用域**：报的是**这批日志里**的，⛔ 不是「系统的空响应率」（⚠ 分母口径见输出）
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MIN_CHARS = 20          # ⭐ 判据甲的门槛（⚠ `U8` 说「长度 < N」，N 由本笔定 = 20，可改）
MIN_ROWS = 1


def load(db: str) -> list[dict]:
    if not pathlib.Path(db).exists():
        raise SystemExit("⛔ 库不存在：%s\n   ⇒ ⚠「读不到」⛔ 不等于「没有退化响应」" % db)
    c = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    try:
        rows = c.execute(
            "SELECT ts, task, ok, response_chars, empty_content, finish_reason, error_type "
            "FROM llm_calls").fetchall()
    except sqlite3.Error as e:
        raise SystemExit("⛔ 读 `llm_calls` 失败：%s\n   ⇒ ⛔ 不许据此报「没有退化响应」" % e)
    finally:
        c.close()
    out = [dict(zip(("ts", "task", "ok", "response_chars", "empty_content",
                     "finish_reason", "error_type"), r)) for r in rows]
    if len(out) < MIN_ROWS:
        raise SystemExit("⛔ 解析出 %d 行（下界 %d）⇒ ⚠ 表空了或口径坏了" % (len(out), MIN_ROWS))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--min-chars", type=int, default=MIN_CHARS)
    a = ap.parse_args()

    rows = load(a.db)
    print("llm_calls 行数 = %d   ← ⭐【下界断言通过】" % len(rows))
    print("判据甲门槛 = response_chars < %d（⚠ `U8` 的 N，本笔定的默认值）" % a.min_chars)
    print()

    # ⚠⚠ 2026-10-20：`finish_reason='tool_calls'` 的 `content` **本来就是 None**
    #   （载荷在 `message.tool_calls`、`ok=1`）⇒ ⛔ 不算退化。实测近 7 天 11 条
    #   `empty_content=1` 里 5 条是这种（见 `docs/lifecycle-face-census-20261018.md` `§复核㉙`）。
    toolcall = [r for r in rows if r["finish_reason"] == "tool_calls"]
    short = [r for r in rows if (r["response_chars"] or 0) < a.min_chars
             and r["finish_reason"] != "tool_calls"]
    empt = [r for r in rows if r["empty_content"] and r["finish_reason"] != "tool_calls"]
    print("── ⭐ 退化响应（判据甲：短）──")
    if toolcall:
        print("   ⚠ 已**排除** `finish_reason='tool_calls'` 的 %d 条"
              "（content 本来就是 None ⇒ 正常工具调用，不是退化）" % len(toolcall))
    print("   `response_chars < %d` 的 = **%d / %d**（%.1f%%）"
          % (a.min_chars, len(short), len(rows), 100.0 * len(short) / max(1, len(rows))))
    print("   `empty_content` 标记为真的 = **%d**" % len(empt))
    print()
    if short:
        by_task = collections.Counter(r["task"] or "(none)" for r in short)
        print("   ⭐ 按 task 分（⚠ 哪个任务在退化）：")
        for t, n in by_task.most_common():
            print("      %-24s %d" % (t, n))
        print()
        by_fr = collections.Counter(r["finish_reason"] or "(none)" for r in short)
        print("   ⭐ 按 finish_reason：%s" % dict(by_fr))
        print()
        print("   ⚠ 样例（最多 5 条）：")
        for r in short[:5]:
            print("      %s  task=%-18s chars=%s empty=%s fr=%s err=%s"
                  % (r["ts"], r["task"], r["response_chars"], r["empty_content"],
                     r["finish_reason"], r["error_type"]))
    print()
    print("── ⚠ 判据乙（与前 N 次同 task 的【正文】重复率）──")
    print("   ⛔ **本脚本做不了**：`llm_calls` **不存正文**（只有 `response_chars` 与 usage）")
    print("   ⇒ ⭐ 这**正是 `U8` 要的那个缺口**：要落盘的判据里，**重复率这一半没有输入**")
    print("   ⇒ ⭐ 修法（⚠ 需你点头，⛔ 因为它是生产表的 DDL）：给 `llm_calls` 加一列存")
    print("      **响应正文的指纹**（如 sha1 前 12 位 + 长度），⛔ 不存正文全文本身")
    print("      —— ⭐ 这样判据乙**可算且不落敏感内容** ✓")
    print()
    print("⚠ 作用域：以上分母 = **本表的 %d 行**（⚠ 不是「系统的空响应率」——" % len(rows))
    print("   ⚠ 本表是否覆盖【所有】LLM 调用，本笔**未核**；⚠ 且它只有 %d 天的数据）"
          % len({(r["ts"] or "")[:10] for r in rows}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
