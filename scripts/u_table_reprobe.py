# -*- coding: utf-8 -*-
"""复测账本 `📌 2026-09-22 深夜` 那一节（`U1`–`U17`）里**被引用的前提**。

## 为什么需要它（⭐ 2026-09-27 实测：3 条里 2 条已经烂了）

那一节的 `why`/数字来自 **2026-09-25 的审计**。本笔按本仓准则「**转述必须复算**」重跑其中 3 条，
⭐ **两条的结论已经不成立**：
- **`U3`** —— ⛔⚠ **本条我自己判错过一次（2026-10-01 订正）**：本行原写「⇒ **已经补了**
  （`:36-44`，2026-09-26 补，引账本 `A73`）」—— ⭐ **那是错的**：`:36-44` 那段补丁是给
  **另一个常量**（`:34-35` 的 `ACTIVATE_DATE`）写的，**一个字都没碰 `:30`** ⇒ 当时**缺陷仍在**；
  ✅ **2026-10-01 才真的改了 `:30`**（把过度概括收窄 + 判据换成 `judge_u3`）✓
  ⚠ **教训**：判据若只问「文件里有没有某段字符串」，它**永远测不到「某一行」**（见 `judge_u3`）
- **`U7`** —— 「买入侧学习通道**结构性为空**（`n_buy=0`）」⇒ ⭐ **实测 `n_buy=5`**
  ⇒ ⚠ **前提被证伪**（⭐ 且它解开了两份文档互不相容那件事：是「**买过并且记了**」）
- **`U16`** —— 「`etf_premium_daily` 停在 09-18 + 采集器三层静默」⇒ ✅ **仍成立**（逐字对得上）

⇒ ⭐ **所以「那一节的数字」不能直接当今天的事实用** —— 这就是本脚本的存在理由。

## ⚠⚠ 一个本笔踩到的坑（⛔ 别再踩）

⭐ 我第一次量 `agent_memory.db` 用了 **仓根那个** ⇒ 得到 **55 行 / `n_buy=0`**，
⚠ **差点据此报出「数据丢了 605 行」的事故** —— ⭐ 而**真库在 `<EXCLUDED_DATA_ROOT>\\database\\`**
（`src/agent/memory.py:200` 逐字），仓根那个是 **09-04 的旧副本**（0.14MB）。
⇒ ⭐ **判据写进本脚本：任何「库」的量，先打印它量的是【哪个绝对路径】+ mtime** ✓

## 用法

```
python scripts/u_table_reprobe.py            # 报告当下事实（⛔ 只读）
python scripts/u_table_reprobe.py --strict    # 有「前提已变」⇒ 退出码 1
```

⛔ **全只读**：不写库、不写文件、不改配置。
"""
from __future__ import annotations

import datetime
import os
import pathlib
import re
import sqlite3
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

# ⭐ 库路径【不猜】：从那个模块自己的默认值取（⚠ 本仓铁律「对象自带权威源时别自编」）
MEM_DB = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\database\agent_memory.db")
MARKET_DB = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

MIN_DIRS = 1          # ⚠ 下界：至少要有 1 条可复测项


def _q(db: pathlib.Path, sql: str):
    con = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
    try:
        cur = con.cursor()
        cur.execute(sql)
        return cur.fetchall()
    finally:
        con.close()


# ⚠⚠ `U3` 的目标句 —— ⛔ **按锚点串定位，⛔ 不按行号**（本仓行号会漂）
U3_SRC = ROOT / "src" / "agent" / "factor_graveyard.py"
U3_ANCHOR = "RECORD_ONLY = False 立即生效"
# 目标句【本行】必须同时带【出处标记】与【范围限定】—— ⚠ 两者都在**同一行**才算数
U3_PROV_MARKS = ("依据", "裁定", "账本")
U3_SCOPE_MARKS = ("DEAD_BUY_SOURCES", "因子")
# 病灶原文（2026-10-01 之前那一句）—— ⚠ 只在自检里当**已知坏样本**用
U3_OLD_LINE = "#   RECORD_ONLY = False 立即生效 —— 短线 alpha 已死, 这是「承认短线不该做」的显式收口。"
# 2026-09-26 那段补丁的边界（⚠ 它是给**另一个常量**写的，⛔ 与 U3 无关）
U3_PATCH_FROM = "把这句话说完整"
U3_PATCH_TO = "# 生效开关只有"


def judge_u3(text: str) -> dict:
    """⭐ **纯函数**：只回答「锚点那一句【自己】有没有伴随出处」。

    ⚠⚠ 为什么不能用「文件里有没有某段字符串」当判据（2026-10-01 实伤，⛔ 别再犯）：
      旧版量的是 `("2026-09-26 补" in 全文) and ("把这句话说完整" in 全文)` ⇒
      那段补丁是给**另一个常量**（`ACTIVATE_DATE` 的 inertness）写的，**一个字都没碰**本句
      ⇒ 旧判据却报「口径已补」 ⇒ **假绿**；⚠ 且它在**两个方向**都会骗人：
      补丁在 ⇒ 永远报「已补」（假阳）；措辞一改 ⇒ 报「仍无」（假阴）。
    ⇒ ⭐ 判据形状（外部顾问 Q3）：**目标必须被 locator 绑定**；出处必须在**目标句本地**；
      ⚠ 且**锚点找不到 ⇒ 判不了**（⛔ 不是「仍无口径」，也 ⛔ 不是「通过」）。
    """
    lines = text.split("\n")
    hits = [i for i, ln in enumerate(lines, 1) if U3_ANCHOR in ln]
    if len(hits) != 1:
        return {"anchor_lines": hits, "verdict": "unjudged",
                "why": "锚点命中 %d 行（要求恰好 1）⇒ ⛔ 判不了（⛔ 不是「仍无口径」）" % len(hits)}
    i = hits[0]
    ln = lines[i - 1]
    prov = [m for m in U3_PROV_MARKS if m in ln]
    scope = [m for m in U3_SCOPE_MARKS if m in ln]
    ok = bool(prov) and bool(scope)
    return {"anchor_lines": hits, "line": i, "local_prov": prov, "local_scope": scope,
            "verdict": "has_provenance" if ok else "no_provenance",
            "why": "锚点第 %d 行【本行】出处%s · 范围%s" % (i, prov or "【无】", scope or "【无】")}


def probe_u3() -> dict:
    """`U3`：`factor_graveyard.py` 那句注释【现在有没有】口径。"""
    txt = U3_SRC.read_text(encoding="utf-8", errors="replace") if U3_SRC.is_file() else ""
    r = judge_u3(txt)
    if r["verdict"] == "unjudged":
        now, changed = r["why"], None
    elif r["verdict"] == "has_provenance":
        now, changed = "锚点第 %d 行【本行】已带出处与范围限定 ⇒ 口径已在那一句上" % r["line"], True
    else:
        now, changed = "锚点第 %d 行【本行】无出处 / 无范围限定 ⇒ 缺陷仍在" % r["line"], False
    return {"id": "U3", "claim": "第 30 行那句注释【没有】口径",
            "now": now, "changed": changed,
            "how": "按锚点串 %r 定位目标句，只判【该行本行】有没有出处+范围；"
                   "⛔ 「文件全局出现某段补丁」不算（⚠ 旧版正是这么判错的）" % U3_ANCHOR}


def probe_u7() -> dict:
    """`U7`：买入侧学习通道是不是【结构性为空】（`n_buy` 是不是 0）。"""
    if not MEM_DB.is_file():
        return {"id": "U7", "claim": "n_buy=0（结构性为空）",
                "now": "⛔ 库不在 %s" % MEM_DB, "changed": None,
                "how": "（库缺失 ⇒ 判不了，⛔ 不许写成「仍然为空」）"}
    rows = _q(MEM_DB, """SELECT json_extract(context,'$.direction') AS d, COUNT(*)
                         FROM agent_memories
                         WHERE category='trade_decision'
                           AND outcome IN ('profitable','loss')
                           AND json_extract(context,'$.tn_backfilled')=1
                           AND json_extract(context,'$.direction') IS NOT NULL
                         GROUP BY d""")
    m = {str(k): int(v) for k, v in rows}
    n_buy = m.get("BUY", 0)
    return {"id": "U7", "claim": "n_buy=0（结构性为空）",
            "now": "n_buy=%d · n_sell=%d（%s）" % (n_buy, m.get("SELL", 0), m),
            "changed": n_buy > 0,
            "how": "只读 %s 的 agent_memories 按 direction 分组" % MEM_DB.name,
            "db": "%s (mtime %s)" % (MEM_DB, datetime.datetime.fromtimestamp(
                MEM_DB.stat().st_mtime).strftime("%m-%d %H:%M"))}


def probe_u16() -> dict:
    """`U16`：`etf_premium_daily` 是不是还停在 09-18 + 采集器三层静默。"""
    if not MARKET_DB.is_file():
        return {"id": "U16", "claim": "停在 09-18 + 采集器三层静默",
                "now": "⛔ 库不在", "changed": None, "how": "（判不了）"}
    mx = _q(MARKET_DB, "SELECT MAX(date) FROM etf_premium_daily")[0][0]
    f = ROOT / "collect_etf_premium.py"          # ⚠ 在【仓根】，⛔ 不在 scripts/
    txt = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
    n_ret = txt.count("return 0")
    has_if = "if n > 0:" in txt
    still = (mx == "2026-09-18") and n_ret >= 3 and has_if
    return {"id": "U16", "claim": "停在 09-18 + 三层静默（3 个 return 0 + `if n > 0:`）",
            "now": "MAX(date)=%s · `return 0` ×%d · `if n > 0:` %s"
                   % (mx, n_ret, "在" if has_if else "不在"),
            "changed": not still, "how": "SELECT MAX(date) + 读 collect_etf_premium.py"}


def probe_u1() -> dict:
    """`U1`：`_panic_mode` 闩锁**有没有真的触发过**（claim = 运行期 0 命中）。

    ⚠⚠ **本判据我迭代了三次，每一次都是一种坏法（⛔ 别重犯）**：
      ① **直接在 `logs/` 全树 grep** ⇒ 33 命中 ⇒ ⚠ **分不开「事件」与「提到那句话」** ——
         命中全在分片 JSON / 账本备份 `_ledger_before_*.md` / 源码备份 / **我自己的探针脚本** ✓
      ② **只数「行首 = ISO 时间戳」的行** ⇒ 0 ⇒ ⚠ 我差点据此宣布「claim 成立」，
         而**反向对照**露出马脚：1162 个日志文件里只有 80 行匹配
      ③ ✅ 先**取样校准**（量日志行到底长什么样）⇒ ⭐ 实测主形状是 **`[HH:MM:SS] …`**
         ⇒ ② 那个判据**形状就是错的** ⇒ 本版按**实测形状**重判 ✓
    ⭐ **所以本函数带一条反向对照**：认出来的「日志行」总数**必须 > 0**，
      否则说明判据又猜错了 ⇒ ⚠ 那时 `hits = 0` 什么都证不了。
    """
    pat = re.compile(r"PANIC CIRCUIT")
    runtime_line = re.compile(
        r"^\s*(\[\d{2}:\d{2}:\d{2}\]|\[\d{4}[/-]\d{2}[/-]\d{2}\]"
        r"|\[\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}\]|\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})")
    logs = ROOT / "logs"
    total = runtime = rtlines = 0
    for f in logs.rglob("*"):
        if not f.is_file():
            continue
        try:
            txt = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for ln in txt.split("\n"):
            is_rt = bool(runtime_line.match(ln))
            if is_rt:
                rtlines += 1
            if pat.search(ln):
                total += 1
                if is_rt:
                    runtime += 1
    return {"id": "U1", "claim": "`_panic_mode` 闩锁从未触发（运行期 0 命中）",
            "now": "全树命中 %d（= **提到它**）· ⭐ **真·运行期命中 = %d** · 反向对照：认出的日志行 = %d"
                   % (total, runtime, rtlines),
            "changed": runtime > 0 if rtlines > 0 else None,
            "how": "只数【实测形状】的日志行（`[HH:MM:SS]` 等）∧ 含该串；⚠ 反向对照 >0 才算数"}


def probe_u4() -> dict:
    """`U4`：资金流**日频采集还活着吗**（claim = `money_flow_daily` 11,356,139 行 / MAX 09-24）。

    ⚠ 判「最新日期没到今天就停更」之前，先问「**今天是什么日子**」
      （⚠ 本仓铁律；🌰 2026-09-25 中秋、09-26/27 周末 ⇒ 最近交易日就是 09-24）。
    """
    db = MARKET_DB
    if not db.is_file():
        return {"id": "U4", "claim": "日频采集活 · 11,356,139 行 / MAX 09-24",
                "now": "⛔ 库不在 %s" % db, "changed": None, "how": "（判不了）"}
    try:
        n, mx = _q(db, "SELECT COUNT(*), MAX(date) FROM money_flow_daily")[0]
    except Exception as e:                                      # noqa: BLE001
        return {"id": "U4", "claim": "日频采集活 · 11,356,139 行 / MAX 09-24",
                "now": "⚠ 查不了（%s）—— ⛔ 这不是「仍成立」" % type(e).__name__,
                "changed": None, "how": "SELECT COUNT(*), MAX(date) FROM money_flow_daily"}
    grew = int(n) > 11356139
    return {"id": "U4", "claim": "日频采集活 · 11,356,139 行 / MAX 09-24",
            "now": "行 = **%d**（比 claim 多 %+d）· MAX = **%s**" % (n, int(n) - 11356139, mx),
            "changed": not grew,
            "how": "SELECT COUNT(*), MAX(date) FROM money_flow_daily"
                   "（⚠ 判停更前先问今天是什么日子）",
            "db": "%s (mtime %s)" % (db, datetime.datetime.fromtimestamp(
                db.stat().st_mtime).strftime("%m-%d %H:%M"))}


# ⚠⚠ `U6` —— 分母靠【枚举】得来 ⇒ ⭐ 本探针自带一条【反向对照】：
#   库里出现过的 gate 名若**不在**我的枚举结果里 ⇒ 说明**我的枚举器漏了它**（⚠ 实测漏了 `ST`）
#   ⇒ ⭐ 这正是 `U6` 那笔审计的 `D9-④`：「只走一条通路的结论被当全局」的**同一个病**，
#     只不过这次犯在**我的探针**上 ⇒ ⚠ **分母不是 25，是 25 + 漏掉的** ⇒ 只报【下界】✓
U6_SRC = ROOT / "src" / "agent" / "trading_daemon.py"
U6_SINGLE = re.compile(r'_log_gate_rejection\([^,)]*,\s*"([a-z_0-9]+)"')
U6_BULK = re.compile(r'_log_gate_rejections_bulk\([^,)]*,\s*"([a-z_0-9]+)"')


def judge_u6(text: str, db_gates) -> dict:
    """⭐ **纯函数**：把【代码面枚举到的 gate 名】与【库里真的出现过的 gate 名】并排摆出来。

    ⚠⛔ **本判据【不】回答「某道闸从未触发」** —— 格内已记明两条排除不掉的理由：
      ① `INSERT OR IGNORE` + 唯一键 ⇒ 同日重复拒绝**静默丢弃**
      ② 写函数被裸 `except Exception: pass` 包住 ⇒ **写入失败与从未触发在表里同形**
    ⇒ ⭐ 所以它**只登记两个集合与它们的差**，⛔ 不下生死结论（与格内口径逐字一致）✓
    """
    code = set(U6_SINGLE.findall(text)) | set(U6_BULK.findall(text))
    db = set(db_gates or ())
    missed = sorted(db - code)        # ⭐ 反向对照：库里有、我的枚举没取到 ⇒ 枚举器有洞
    return {"code_gates": sorted(code), "db_gates": sorted(db),
            "zero_row_lower_bound": sorted(code - db), "enum_missed": missed}


def probe_u6() -> dict:
    """`U6`：`10+ 道闸门从未触发` —— ⚠ 只量【分母】与【零记录下界】，⛔ 不下生死结论。"""
    claim = "20 道闸门里 10+ 从未触发"
    if not U6_SRC.is_file():
        return {"id": "U6", "claim": claim, "now": "⛔ 源不在 %s" % U6_SRC,
                "changed": None, "how": "（判不了）"}
    if not MARKET_DB.is_file():
        return {"id": "U6", "claim": claim, "now": "⛔ 库不在 %s" % MARKET_DB,
                "changed": None, "how": "（库缺失 ⇒ 判不了，⛔ 不许写成「仍然成立」）"}
    txt = U6_SRC.read_text(encoding="utf-8", errors="replace")
    rows = _q(MARKET_DB, "SELECT gate FROM gate_rejections GROUP BY 1")
    r = judge_u6(txt, {str(x[0]) for x in rows})

    denom = len(r["code_gates"])
    zero = len(r["zero_row_lower_bound"])
    # ⚠ claim 里**可测的**那一半只有「20 道」这个分母 —— 「从未触发」不测（见 judge_u6 docstring）
    now = ("分母（代码面枚举）= **%d**（claim 写「20 道」）· 库里有行的 = **%d** · "
           "零记录【下界】= **%d**" % (denom, len(r["db_gates"]), zero))
    miss = r["enum_missed"]
    if miss:
        now += " · ⚠ **反向对照：库里有而我没枚举到的 = %s** ⇒ ⭐ 分母是【下界】" % miss
    return {"id": "U6", "claim": claim,
            "now": now,
            "changed": denom != 20,
            "how": "读 %s 抽两个 `_log_gate_rejection*` 的第 2 个字符串实参（去重）当**分母**；"
                   "只读 %s 的 gate_rejections 取**分子**；⭐ 并做**反向对照**（库里出现过、"
                   "而枚举没取到的名字）⇒ ⛔ 分母只报**下界**（⚠ 实测漏过 `ST`）"
                   % (U6_SRC.name, MARKET_DB.name),
            "db": "%s (mtime %s)" % (MARKET_DB, datetime.datetime.fromtimestamp(
                MARKET_DB.stat().st_mtime).strftime("%m-%d %H:%M"))}


def _strip_u3_patch(text: str) -> str:
    """删掉 2026-09-26 那段【给另一个常量写的】补丁（⚠ 只在自检里当夹具用）。"""
    out, skip = [], False
    for ln in text.split("\n"):
        if U3_PATCH_FROM in ln:
            skip = True
        elif skip and ln.startswith(U3_PATCH_TO):
            skip = False
        if not skip:
            out.append(ln)
    return "\n".join(out)


def _revert_u3_line(text: str) -> str:
    """把锚点那一行换回**病灶原文**（⚠ 只在自检里当夹具用）。"""
    lines = text.split("\n")
    idx = [i for i, ln in enumerate(lines) if U3_ANCHOR in ln]
    assert len(idx) == 1, "⛔ 夹具假设锚点恰好 1 行，实际 %d" % len(idx)
    lines[idx[0]] = U3_OLD_LINE
    return "\n".join(lines)


def selftest_u3() -> int:
    """⭐ 准则 10「机制要能自证」：拿**已知坏样本**喂一遍，证明它真的会红。

    ⚠ 五条夹具覆盖**两个方向**（形状来自外部顾问 Q3）：
      · **假阳**方向 —— 「补丁在、目标句没修」⇒ ⛔ 必须 `no_provenance`
        （⭐ 夹具③ 就是 2026-09-27 那笔判错的**真实时点样本** ⇒ 下面同时跑**旧判据**，
         ⚠ 看它在同一个样本上报什么 —— 那就是「假绿」的实证）
      · **假阴**方向 —— 「目标句已修、补丁删掉」⇒ ⛔ 必须 `has_provenance`
      · **入口条件** —— 锚点整行没了 ⇒ ⛔ 必须 `unjudged`（⛔ 不是 has、也 ⛔ 不是 no）
    """
    cur = U3_SRC.read_text(encoding="utf-8")
    no_patch = _strip_u3_patch(cur)
    assert U3_PATCH_FROM not in no_patch, "⛔ 夹具②没删干净"
    assert U3_ANCHOR in no_patch, "⛔ 夹具②把目标句一起删了（那测的就不是这件事）"
    no_anchor = "\n".join(l for l in cur.split("\n") if U3_ANCHOR not in l)

    cases = [
        ("① 当前树（已修）", cur, "has_provenance"),
        ("② 当前树 · 删掉那段【给别的常量写的】补丁", no_patch, "has_provenance"),
        ("③ 09-27 时点：未修 · 补丁在（= 当年判错的样本）", _revert_u3_line(cur), "no_provenance"),
        ("④ 未修 · 补丁也不在", _revert_u3_line(no_patch), "no_provenance"),
        ("⑤ 锚点整行删掉（入口条件不成立）", no_anchor, "unjudged"),
    ]
    bad = 0
    for name, text, want in cases:
        got = judge_u3(text)["verdict"]
        ok = got == want
        bad += 0 if ok else 1
        print("  %s %s ⇒ %s（要 %s）" % ("✅" if ok else "❌", name, got, want))

    # ⭐ 旧判据（「文件里出现过某段字符串」）在夹具③ 上会说什么？
    old_rule = ("2026-09-26 补" in cases[2][1]) and (U3_PATCH_FROM in cases[2][1])
    print()
    print("  ⭐ 旧判据在夹具③（已知坏样本）上 = %s ⇒ %s"
          % (old_rule, "**假绿实证**（旧版正是这么把它判成「口径已补」的）"
             if old_rule else "（⚠ 没复现出假绿，夹具可能不对）"))
    if not old_rule:
        bad += 1
    print()
    print("  ⇒ 自检：%d/%d 通过%s" % (len(cases) + 1 - bad, len(cases) + 1,
                                   "" if bad == 0 else "  ⛔ **有夹具没过 ⇒ 本判据不可信**"))
    return 0 if bad == 0 else 2


def main() -> int:
    # ⚠⚠ 两个退出码的坑（都实测踩过）：
    #  ⑴ `--strict` 我在 docstring 里写了用法，**而代码里一开始【没有】它**
    #     ⇒ ⭐ 两种调用都给 rc=1（⚠ 实测：「无 --strict 的 rc=1 · 带 --strict 的 rc=1」）
    #     ⇒ ⛔ **文档在撒谎** —— ⭐ 本仓「我写的用法说明，必须先自己跑一遍」的写入侧 ✓
    #  ⑵ ⚠ 跑崩（如漏 `import re`）**也给 rc=1** ⇒ ⭐ **与「有前提变了」撞号** ⇒
    #     修成：崩 = `rc=2`，前提变了 = `rc=1`（⚠ 否则「哨兵挂了」会被读成「有发现」）✓
    if "--selftest" in sys.argv[1:]:
        return selftest_u3()          # ⭐ 自检：拿已知坏样本喂 U3 判据（⚠ 偏离主路径，⛔ 不在任何自动通路上）
    try:
        return _run(strict="--strict" in sys.argv[1:])
    except Exception as e:                                      # noqa: BLE001
        print()
        print("⚠️⚠️ **本哨兵没跑成**（%s: %s）—— ⭐ 这是「没有传感器」，⛔ 不是「一切正常」"
              % (type(e).__name__, e))
        return 2


def _run(strict: bool) -> int:
    probes = [probe_u1, probe_u3, probe_u4, probe_u6, probe_u7, probe_u16]
    assert len(probes) >= MIN_DIRS, "⛔ 可复测项为空"
    print("=" * 76)
    print("🔁 `U*` 表前提复测（只读）—— 表里的数字是 2026-09-25 的，⛔ 不是今天的")
    print("=" * 76)
    changed = unknown = 0
    for fn in probes:
        r = fn()
        if r["changed"] is None:
            unknown += 1
            mark = "❔"
        elif r["changed"]:
            changed += 1
            mark = "🔴"
        else:
            mark = "✅"
        print("  %s %-4s 原结论：%s" % (mark, r["id"], r["claim"]))
        print("        当下：%s" % r["now"])
        print("        复跑：%s" % r["how"])
        if r.get("db"):
            print("        ⚠ 量的是：%s" % r["db"])
    print()
    print("  ⇒ 前提已变 %d · 判不了 %d · 仍成立 %d" % (changed, unknown, len(probes) - changed - unknown))
    if changed:
        print("  ⚠ **前提已变的那几条，不能按原 `ask` 去问** —— 先更新账本那一格 ✓")
    print()
    # ⭐ 默认 **rc=0**（它是一份**报告**：前提变了=一条信息，⛔ 不是本命令的失败）；
    #   ⚠ `--strict` 才把它当失败（供 CI / 哨兵接）
    return 1 if (changed and strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
