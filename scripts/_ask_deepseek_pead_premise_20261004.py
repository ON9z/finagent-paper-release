# -*- coding: utf-8 -*-
"""问 DeepSeek：PEAD「入场锚晚 1 交易日」那条结论，是否建立在一个【错的】前提上。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝写文件；
⚠ 喂进去的实测结论**本笔已逐条自核**（出处见 PROMPT「已实测」段，均可复跑）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-pead-premise-20261004.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars" % len(k))
    return k


PROMPT = """你是本项目（单人 + 一个 AI agent 自主推进的 A股量化系统）的外部技术顾问。
请**攻击**下面的判断，⛔ 不要顺着我。凡是「我的推论」与「实测」混在一起的地方，请拆开。

# 背景

系统里有个事件研究（业绩公告后的漂移，PEAD）。方案里有两套锚点，其中一套被判定为
「**入场锚晚 1 交易日**」—— 即：信息已在前一晚公开，而入场却排到再下一日 ⇒ 少赚一天。
这个判断（下文称 **claim L**）的**全部**依据是一个字段 `display_time`（取自带时间戳的
行情/公告数据供应商），它的读法是：**`display_time` = 该公告的【官方披露时刻】**。

# 已实测（⭐ 一手核过，均可复跑；口径=事件级，按 (代码, 公告日) 去重）

- 样本 n = **15,454** 条业绩公告事件。每条的连接键是 `pub_date`（方案自己的公告日）。
- 该供应商**自己**另有一列 `notice_date`：⭐ **`notice_date == pub_date` 对全部 15,454 条成立**。
- `display_time` 与 `pub_date` 的关系：设 `gap = notice_date − display_time 的日期`（自然日）。
  - `gap = 1` 占 **15,353 / 15,454 = 99.346%**；`gap = 0` 57 条；`gap < 0` 44 条。
  - ⇒ 99.35% 的公告，`display_time` 落在 **pub_date 的前一自然日傍晚**。
- `display_time` 的**小时分布**（全部 15,454 条）：
  15时:1059 · 16时:2384 · 17时:2259 · 18时:3572 · 19时:2808 · 20时:1802 · 21时:1004 ·
  22时:368 · 23时:154 · 00时:27 · 01–14 时零星共约 17 条。
- **第二条独立源**（法定信息披露平台 cninfo，与上一家不是同一家）。本机库里有一张由**另一条管线**
  独立抓下来的 cninfo 快照表（3109 行，覆盖 2026-05-23…09-30，每条带 `ann_date` 与 cninfo 原始
  `url`）。把它按代码接到上面的事件集上，命中定期报告 **211** 条：
  - `ann_date == pub_date`：**210 / 211**；`ann_date == display_date(=pub_date−1)`：**0 / 211**。
  - ⭐ cninfo 的 `url` 形如 `.../finalpage/<日期>/<id>.PDF`，其 **<日期> 与 `ann_date` 相等 297/297**。
    （⚠ 这是 cninfo **自己**的归档路径，⛔ 不是本系统能归一化出来的。）
- **外部权威规则**（上交所 2015 年 47 号《通知》，已取得逐字原文）：
  「定期报告（年报/半年报/季报）」**不在**可于「交易日早间窗 7:30-8:30 / 午间窗 11:30-12:30」
  发布的类别名单内 ⇒ 它**只能**落在「**交易日盘后 15:30–19:00**」或「**非交易日 13:00–17:00**」两个窗。
  该《通知》第七条另有：「……通过本所网站发布公告后，**发布当日即为披露日**」。

# 我的推论（⭐ 请攻击它）

1. 若 `display_time` 真是披露时刻 ⇒ 因定期报告只能落上述两个窗，`display_time` 的**小时**必须
   全部落在窗内。**实测 3,372 / 15,454 = 21.8% 落在窗外**（其中 **551 条落 22:00–06:00**，
   而该时段**根本不存在任何披露时段**）⇒ **`display_time` 不是披露时刻**，而是供应商的
   **采集/入库时间戳**（另：该字段带毫秒，形如 `2026-04-29 00:04:01:004`，更像库时间戳）。
2. cninfo 是法定披露平台；它把 210/211 的定期报告记在 **pub_date 当天**、0 条记在前一天；
   而供应商**自己的** `notice_date` 也等于 pub_date ⇒ **官方披露日 = pub_date**。
   ⇒ 若公告确在「pub_date 前一晚」公开，那晚的**发布当日**就该是披露日（第七条），
   cninfo 的归档路径也可能是前一天 —— 但**事实是 0/211**。
3. ⇒ **claim L（入场锚晚 1 交易日）的支撑不成立**：定期报告在交易日 D 只能在**收盘后**
   发布 ⇒ 信息在 D 收盘后才公开 ⇒ 「D 之后第一个可交易日」= D+1 ⇒ 而入场锚 = D+1td
   ⇒ **锚不晚，claim L 不成立**（而非交易日公告同理落到下一交易日）。

# ⛔ 请攻击。具体问四件

1. **我漏了什么**：有没有一种机制，让信息**确实**在 `pub_date` 前一晚已公开，而 cninfo 与
   供应商 `notice_date` 仍记成 pub_date？（例如：发行人把日期签成次日 / 「见报日」与「披露日」
   分离 / 盘后披露被记到次日 / 时区）若存在，**它该留下什么可观测的痕迹**，我又该拿什么去测？
2. **我是不是过度断言**：我用「21.8% 落在披露窗之外」反推「不是披露时刻」。这个推理有没有
   反例（例如：采集商把窗内发生的披露**延迟**到窗后入库 ⇒ 窗外的点本可以是窗内的披露）？
   ⭐ 若有，我这条推理的**效力**到哪里为止？还有哪一条推理能独立支撑同一结论？
3. **最小决定性检验**：在**只用免费数据**的前提下，还有什么检验能**判定**「公告是 D 当晚
   还是 D−1 当晚公开的」？请给**可当场执行**的（能给出具体数据源/接口/字段/命令形状的）。
4. **处置**：若我的推论成立，claim L 就该被推翻。⚠ 但我**没有权限去关闭记录 / 改冻结工件**
   （本项目明文：关格、改判据、改冻结面归人）。⭐ 那么**我在权限内**应该做什么才算「把这件事
   办到位」？（请给可执行动作，⛔ 不要「通知一下」这类空话。）

# 输出要求

- 中文，逐条答。⭐ 先给结论打分：**claim L 的推翻 = 对 / 条件性对 / 错**，并说明。
- ⚠ 若我喂的事实有错、或**问法本身**有问题，直接说，⛔ 不要顺着我。
- ⛔ 不要「保持严谨、多沟通」这类空话 —— 要**能当场做**的东西。
- ⚠ **控制在 1800 字以内。**
"""


def main() -> int:
    key = _key()
    body = json.dumps({
        "model": "deepseek-v4-flash",
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": 32000, "temperature": 0.3,
    }).encode("utf-8")
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = (d.get("choices") or [{}])[0]
    txt = ((ch.get("message") or {}).get("content") or "").strip()
    fr = ch.get("finish_reason")
    print("finish_reason=%s  answer_chars=%d" % (fr, len(txt)))
    if not txt:
        raise SystemExit("⛔ 空回复 ⇒ 拒绝写文件")
    if fr == "length":
        raise SystemExit("⛔ 被截断 ⇒ 拒绝写文件")
    OUT.write_bytes((
        "# DeepSeek 顾问：PEAD「入场锚晚 1 交易日」是否建立在错前提上\n\n"
        "> ⚠ 由 `scripts/_ask_deepseek_pead_premise_20261004.py` 生成；"
        "⚠ **不是结论**，⭐ 结论由我结合深度思考落账本/机制。\n\n" + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
