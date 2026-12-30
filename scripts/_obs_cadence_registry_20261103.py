# -*- coding: utf-8 -*-
"""账本 `16` 的收口件：**每张观察表一行 cadence 登记表**（表名／cadence／依据／复核命令／上次更新／期望周期／是否超期）。

## 为什么需要这一件
账本 `16`（用户 2026-11-03 12:13 裁决：**不退役**，改判为「有判据的具体待办」）的做完判据逐字是：
  「逐表给出 cadence 并落成**一张表**（表名 → cadence → 判据 → 复验命令），**不再散在正文**」
  ＋「每张观察表一行 cadence 登记，无空值；**验收 = 表数 == 登记行数**」
  ＋「跑一次探针脚本，对每张表输出『上次更新 / 期望周期 / 是否超期』三列」。
⇒ 本件就是那张表 + 那条复验命令。

## ⭐ 依据与周期**不是本件自己算的**（准则 32）
本件 `evaluate()` 的调用对象是 `scripts/freshness_sentinel.py` **本来就有的那个函数** ——
  cadence / 容差 / 超期判决 / 上次更新，**全部出自哨兵自己那一次评估**，
  ⛔ 本件不另写一套「超期」口径（那会造出第二把尺子，两把都可能对、相减必错）。

## 闸
① 库里的 `observation_*` 表集合 == 评估结果里的 `observation_*` 行集合（**表数 == 登记行数**）。
② 表里**零空值**（每个格都要有字）—— ⛔ 空值不许靠空格糊过去。
③ 写入走临时文件 + `os.replace`；**先验后写**：孤立 LF 会变 ⇒ 一个字都不写。
④ 只读：`file:...?mode=ro` + `uri=True` + `PRAGMA query_only=1`（Windows 三斜杠）。

⚠ 本件**不是闸**（⛔ 不进 `.githooks`、⛔ 不告警、⛔ 不自动动作）—— 按 2026-09-29 纪律，
  它是**只在人/轮次主动跑时**产出读数的一次性报告器。
"""
from __future__ import annotations

import datetime
import importlib.util
import os
import pathlib
import sqlite3
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = REPO / "docs" / "OBSERVATION-CADENCE-REGISTRY-20261103.md"
SENTINEL = REPO / "scripts" / "freshness_sentinel.py"

# cadence → 「期望周期」人读短语（**只做人读翻译**，⛔ 不参与判决）
PERIOD = {
    "DAILY": "每交易日（容差见『容差』列，按交易日计）",
    "CALENDAR_DAILY": "每日含节假日（按日历日计）",
    "EVENT_GATED": "事件驱动、天然稀疏 ⇒ 无固定周期、lag 无判据意义",
    "DORMANT_BY_DESIGN": "**无每日生产者**（设计如此）",
    "PERIODIC": "月/季级（大容差，哨兵暂只报事实）",
    "NON_SENSOR": "**不适用** —— 非业务日传感器（进度/备份/状态快照）",
    "UNVERIFIED": "**未定性** —— 只知哨兵没点名，写者没查过",
}
VERDICT = {  # severity → 「是否超期」人读
    "OK": "否",
    "INFO": "否（该档只报事实、不判 FAIL）",
    "FAIL": "**是**",
    "NODATA": "判不了（无数据）",
    "UNCLASSIFIED": "判不了（未分类）",
}


def load_sentinel():
    spec = importlib.util.spec_from_file_location("_fs_for_registry", SENTINEL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def open_ro() -> sqlite3.Connection:
    conn = sqlite3.connect("file:///" + DB + "?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=1")
    return conn


def obs_tables(conn) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'observation\\_%' ESCAPE '\\' "
        "ORDER BY name")]


def main() -> int:
    fs = load_sentinel()
    conn = open_ro()
    try:
        tables = obs_tables(conn)
        res = fs.evaluate(conn)
    finally:
        conn.close()

    rows = {r["table"]: r for r in res["rows"] if r["table"] in set(tables)}

    if len(tables) != len(rows):                                            # ── 闸①
        miss = sorted(set(tables) - set(rows))
        extra = sorted(set(rows) - set(tables))
        print("⛔ 闸① 库里 %d 张 vs 评估 %d 行 ⇒ 缺 %r / 多 %r"
              % (len(tables), len(rows), miss, extra))
        return 2

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = ["# 观察表 cadence 登记表（账本 `16` 的收口件）", "",
         "> 生成：`%s` · `scripts/_obs_cadence_registry_20261103.py`（只读 · 零 API · 零 GPU）。" % now,
         "> ⭐ **cadence / 容差 / 超期判决 / 上次更新四列全部出自 `scripts/freshness_sentinel.py::evaluate()`** —— "
         "即哨兵自己那一次评估，⛔ 不是本表另算一套（否则就是两把尺子）。",
         "> ⚠ 本表**不是闸**：它只在被主动跑时出读数，⛔ 不进 `.githooks`、⛔ 不告警。",
         "> 市场时钟 = `%s`（来源 `%s`，交易日 %d 条）。"
         % (res["clock"], res["clock_source"], res["trading_days"]),
         "",
         "| 表名 | cadence | 依据（哨兵里写的 WHY） | 上次更新 | 期望周期 | 容差 | 是否超期 | 复核命令 |",
         "|---|---|---|---|---|---:|---|---|"]

    # ⚠ 依据列要的是**为什么归这一档**，而 `note` 在 OK/INFO 行上是空/说明文本。
    #   ⇒ 先取档位自带的 WHY（哨兵分档时写的那句），取不到才退回 note。
    whys = {t: (_bucket_why(fs, t) or (rows[t].get("note") or "")) for t in tables}

    for t in tables:
        r = rows[t]
        cells = [t, r.get("cadence") or "", whys[t],
                 ("`%s`" % r["max"]) if r.get("max") else "（无数据）",
                 PERIOD.get(r.get("cadence") or "", "?"),
                 ("%s %s" % (r["tol"], r.get("unit") or "")) if r.get("tol") is not None else "—",
                 VERDICT.get(r.get("severity") or "", r.get("severity") or "?"),
                 "`python -X utf8 scripts/_obs_cadence_registry_20261103.py`"]
        cells = [c if (c and c.strip()) else "**（空）**" for c in cells]     # ── 闸②
        L.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")

    fails = [t for t in tables if rows[t].get("severity") == "FAIL"]
    L += ["",
          "**验收读数**：库里 `observation_*` 表 **%d** 张 · 本表登记行 **%d** 行 ⇒ %s"
          % (len(tables), len(rows), "**相等 ✓**" if len(tables) == len(rows) else "**不相等 ✗**"),
          "· 本次读数 `severity=FAIL`（= 「是否超期」记「是」）**%d** 张%s"
          % (len(fails), ("：" + "、".join("`%s`" % t for t in fails)) if fails else ""),
          "",
          "## ⚠ 「是否超期」这一列必须连同**读数时点**一起读",
          "",
          "本表在 **%s** 生成，而观察层写者的**计划时刻**并不都在这个时刻之前 ——" % now,
          "⛔ 把「还没到点」读成「停了」，就是本仓反复踩的『未发生 ≠ 失败』。逐个点名：",
          "",
          "- **18:30** 才跑的那一批（`src/agent/scheduler.py` 里 `(\"zzshare_semantic\", time(18, 30), …)`）："
          "`observation_plate_rank` / `observation_ths_hot` / `observation_uplimit_reason` / `observation_plate_boom` "
          "⇒ 在 18:30 之前读到的「落后 1 个交易日」是**还没到点**，⛔ 不是停摆。",
          "- `short_term_sentiment` 系的三张（`observation_daban_opportunity` / `observation_seal_quality` / "
          "`observation_sentiment`）：写者由 `src/agent/factor_researcher.py`（`sentiment_temperature` / "
          "`seal_quality` / `daban_opportunity` 三个导入点）触发，**不是固定时刻的调度作业** "
          "⇒ 此刻**判不了**「超期」还是「未到点」。",
          "- ⇒ ⭐ **要拿这一列当判据，本表必须在 18:30 之后重跑**。复验命令与上面同一条："
          "`python -X utf8 scripts/_obs_cadence_registry_20261103.py`。",
          "",
          "⚠ 另：**依据**列是哨兵里写的 WHY **原文照录**。⭐ 逐行比对「WHY 里写着的 max」与「今天实测的 max」，"
          "**对不上的会列在下面**（⛔ 不手写这句结论，是算出来的）：",
          "",
          _stale_max_line(rows, tables, whys),
          "",
          "⛔ 本件不改哨兵的注释（那是机制文件），只把它标出来。",
          "",
          "**本表**不覆盖**的东西**（照实写）**", "",
          "- `observation_*` 之外的库表：不在本条范围（本条的对象逐字是「观察表」）。",
          "- 「cadence 登记在**代码里**」这件事的守卫 = `tests/test_observation_tables_are_registered.py`"
          "（从 `sqlite_master` 派生、⛔ 不读手写名单）⇒ 新增一张未登记的观察表会**当场红**。",
          "- ⚠ 若某张表的**写者**死了但表里还有旧行，本表与哨兵都只能看「上次更新距今几个交易日」——"
          "⛔ 它们判不了「写者是否还活着」（那是 `scripts/longrun_sentinel.py` 的分工）。",
          ""]

    body = "\r\n".join(L) + "\r\n"
    old = OUT.read_bytes().decode("utf-8") if OUT.exists() else ""
    lone0 = old.count("\n") - old.count("\r\n")
    lone1 = body.count("\n") - body.count("\r\n")
    if lone0 != lone1:                                                      # ── 闸③
        print("⛔ 闸③ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1))
        return 2
    tmp = OUT.with_suffix(".tmp")
    tmp.write_bytes(body.encode("utf-8"))
    os.replace(tmp, OUT)

    print("✅ 表数 %d == 登记行数 %d · 已写 %s（%d B）"
          % (len(tables), len(rows), OUT.name, OUT.stat().st_size))
    for t in tables:
        r = rows[t]
        print("   %-36s %-14s max=%-12s %s"
              % (t, r.get("cadence") or "?", r.get("max") or "-", r.get("severity")))
    return 0


def _stale_max_line(rows: dict, tables: list[str], whys: dict) -> str:
    """WHY 里写的 `max=YYYY-MM-DD` 与今天实测的 `max` 对不上的，列出来；对得上就说 0 条。

    ⚠ 这是**算的**，⛔ 不是我读一眼写下的（同一天已经栽过一次「句子里的数是我手写的」）。
    ⚠ 比对的对象是**表里『依据』那一列实际印出去的那段文字**（`whys`），⛔ 不是别的字段。
    """
    import re
    pat = re.compile(r"max\s*=\s*(\d{4}-\d{2}-\d{2})")
    bad = []
    for t in tables:
        r = rows[t]
        m = pat.search(whys.get(t) or "")
        if m and r.get("max") and m.group(1) != str(r["max"])[:10]:
            bad.append("`%s`（WHY 写 `%s` → 实测 `%s`）" % (t, m.group(1), str(r["max"])[:10]))
    if not bad:
        return "⇒ 本次 **0 条**对不上（WHY 里写着的 max 与实测一致）。"
    return "⇒ 本次 **%d 条**对不上：%s。" % (len(bad), " · ".join(bad))


def _bucket_why(fs, table: str) -> str:
    """从哨兵**自己的分档表**里取这张表的 WHY（⛔ 不复制到我这边，直接读它的对象）。"""
    for name, arr, why_idx in (("RULES", fs.RULES, 3), ("CALENDAR_RULES", fs.CALENDAR_RULES, 3),
                               ("NO_PRODUCER", fs.NO_PRODUCER, 2), ("EVENT_GATED", fs.EVENT_GATED, 2),
                               ("PERIODIC", fs.PERIODIC, 3), ("NON_SENSOR", fs.NON_SENSOR, 2),
                               ("UNVERIFIED", fs.UNVERIFIED, 2)):
        del name
        for row in arr:
            if row[0] == table:
                return row[why_idx]
    return ""


if __name__ == "__main__":
    sys.exit(main())
