# -*- coding: utf-8 -*-
"""问 DeepSeek：机制审计测出的两条【修法形状】该选哪个 ——
① SessionStart/每次 commit 卡 192 s 的那条 LEFT JOIN（修法：生产 DDL / 代码改写 / 强制索引）
② 缺陷闸对否定式失明（该不该修、修成什么形状）

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘；
⚠ 提问已抽象化（⛔ 无凭据、⛔ 无用户数据、⛔ 无第三方真实标识符）。
⚠ 喂进去的实测本笔已自核（我自己跑过 EXPLAIN QUERY PLAN + 分段计时 + 两表索引清单 + 值域计数）。
⚠ 触发点：用户 2026-10-04「分析 → 外部顾问 → 决策最优 → 执行到底」，且我要【自己定实现形状】。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261004" / "deepseek-mechfix-shapes-20261005.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。每条请给【动手条件 / 停手条件 / 判据】。

背景：单人长期维护的 A 股量化项目，SQLite 单文件库（11.6M 行 / 11.5M 行两张表）。

────────────────────────────────────────
【问题 A】一条只读完整性检查，每次跑 192 秒，而它挂在【每次新会话启动】+【每次 git commit】上

表与索引（我实测的原样清单）：
  stock_daily       11,630,148 行
    ix_stock_daily_code_date (code, date)
    ix_stock_daily_date      (date)
    idx_stock_daily_code_date(code, date)      ← 与第一条重复
  stock_daily_qfq   11,481,947 行
    idx_qfq_date (date)
    idx_qfq_code (code)                        ← 注意：没有 (date, code) 复合索引

被测的那条 SQL（原样，只读 mode=ro）：
  SELECT s.date,
         SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
         COUNT(*) tot
  FROM stock_daily s
  LEFT JOIN stock_daily_qfq q ON q.date = s.date AND q.code = s.code
  WHERE s.date >= (SELECT MIN(date) FROM (SELECT DISTINCT date FROM stock_daily
                                          ORDER BY date DESC LIMIT ?))
    AND s.code NOT LIKE '16%'
  GROUP BY s.date ORDER BY s.date DESC

用途：`stock_daily_qfq` 会【静默缺行】而日期是新的 ⇒ 另一个只判 MAX(date) 的哨兵全绿看不见它。
判据 = 逐日覆盖率 >= 0.995（排除 16 开头的 LOF 基金整类，那类本来就不在 qfq 里）。它抓到过真缺口。

我实测的分段计时（同一进程内）：
  · 只跑那个日期子查询          ⇒ 0.00 s
  · 只单扫 s（无 join）         ⇒ 0.01 s
  · 只单扫 q（无 join）         ⇒ 0.00 s
  · 现状（上面那条完整 SQL）    ⇒ 192.6 s（冷启动时 226.5 s；days=1 时仍 189 s）
  · join + INDEXED BY idx_qfq_code（用已有非覆盖索引）⇒ 50.9 s（只快 4 倍，不够）
  EXPLAIN QUERY PLAN 的关键一行：
    SEARCH q USING AUTOMATIC COVERING INDEX (code=?) LEFT-JOIN
  ⇒ 即 SQLite 每次执行都为 11.48M 行的 q 表【现建】一个 code 自动覆盖索引；
    已有的 idx_qfq_code 因【对 code+date 不覆盖】被弃用。

我实测的数据事实（最近 10 个交易日的窗口内）：
  · q 表 (date, code) 重复组数 = 0
  · q 表里【不在 s 表】的 (date, code) 数 = 0
  （注意：这只在【这个窗口】成立，不是全表性质。）

三条候选（我列的，未必对）：
  ① 在 stock_daily_qfq(date, code) 建持久覆盖索引 —— 但这是【写生产库 DDL】，
     我这份授权明令不含写生产库 ⇒ 只能作为「向人申请」的选项。
  ② 拆成两条单表计数：tot 取自 stock_daily，hit 取自 stock_daily_qfq，不再 join
     （实测两端各 0.0x s）。⚠ 我担心它改变语义：上面那条 SQL 的 hit 是
     「s 里有多少行在 q 里找到配对」，而单表计数给的是「q 里那个日期有多少行」
     —— 只有当「q ⊆ s 且 q 无重复」时两者才相等。若将来出现 q 有重复行这类异常，
     新写法会不会把它显示成别的东西 / 直接看不见？
  ③ INDEXED BY（50.9 s，不够）

请回答：
A1. 你会选哪条？还是一定要做 ①（DDL）？
A2. 如果做 ②，需要配一条什么守卫，才能让它对「q 有重复 / q 有孤儿 / 口径漂移」
    【不静默】？（我倾向：把重复数与孤儿数也算出来，非 0 就 fail-loud，⛔ 不静默取快路径。
    这套够不够？有没有我没想到的失效面？）
A3. 有没有第四条我没想到的、纯代码、且【不改变它抓什么】的写法？
A4. 一句话：这个「192 s 挂在 SessionStart + 每次 commit」的量级，值不值得为它申请一次 DDL？

────────────────────────────────────────
【问题 B】一个 Stop 钩子（拦「下缺陷断言」的闸）对【否定式】失明

它的判定是纯子串：把消息里出现的一批词（如「缺陷」）当「它在下缺陷断言」。
实测（走真钩子路径喂靶，未污染生产日志）：
  · 「本轮一切正常，没有需要报告的。本轮未发现缺陷。」 ⇒ 被拦（假阳性）
  · 「检查完毕：没有缺陷。」                          ⇒ 被拦（假阳性）
  · 「没有任何失效/坏了的模块。」                     ⇒ 被拦（假阳性）
  · 「本轮发现一个缺陷：daemon 静默丢单。」            ⇒ 被拦（正确）
  · 「本轮无事，一切正常。」                          ⇒ 放行（正确）
拦截理由文本写的是「报告里出现了『缺陷』这类断言」—— 而报告说的是反面。

历史实测：该闸 777 次判定里拦了 146 次（拦截率 18.8%）。

本项目自己记过一条外部给的判断（我认同）：
  「误拦有痛感、漏放无痛感 ⇒ 所以只打形状补丁会【系统性只治误拦】；
    必须抽样审计『已放行』样本，否则闸会在静默中退化」
⇒ 我担心的是：为了治假阳性去加「否定式排除」，会不会把一批【真该拦的】
   （比如「不是没有缺陷」这种双重否定、或「没有缺陷，但我发现 X 坏了」）放过去。

请回答：
B1. 该不该修？还是保持现状（假阳性只是多一次返工，而漏放会让闸名存实亡）？
B2. 如果修，形状是什么？「否定式排除」需要怎么设计才【不会】把双重否定 / 转折句放走？
B3. 有没有比「加排除表」更根本的形状（比如改成要求【给出证据形状】而不是禁止词）？
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
    key = _key()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-05）：机制审计两条【修法形状】\n\n"
        "> ⚠️ 提问已**抽象化**（⛔ 无凭据、⛔ 无用户数据、⛔ 无第三方真实标识符）。\n"
        "> ⚠️ 喂进去的实测**本笔已自核**（EXPLAIN QUERY PLAN + 分段计时 + 索引清单 + 窗口内值域计数）。\n"
        "> ⚠️ 触发点：用户 2026-10-04「分析 → 外部顾问 → 决策最优 → 执行到底」，且我要自己定实现形状。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
