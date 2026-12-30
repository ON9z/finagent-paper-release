# -*- coding: utf-8 -*-
"""问 DeepSeek：PEAD 残项收口的**最后一条阻塞** —— Q3d（盘前/盘中/盘后分类）
因「缺公告时间戳」判 not_computable，而闭行硬门写着「Q3d not_computable ⇒ 不许闭行」。
实测三个免费通路都只到「日」。问：维持 / 规则替代 / 替代检验 / 改硬门 —— 该走哪条。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘；
⚠ 提问已抽象化（⛔ 不含凭据、⛔ 不含用户数据）。
⚠ 喂进去的实测结论**本笔已自核**（今日现场跑，见「已实测」段）。
⚠ 触发点：用户授权「裁决/设计/冻结类：先分析 → 外部顾问 → 决策最优 → 执行到底」。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-pead-q3d-20261004.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。我会按你的判据动手，所以请把「动手条件/停手条件」写清楚。

【场景】单人-单机 A 股**量化研究**项目，一个 Agent 维护。有一份**事件研究**（PEAD：盈余公告后漂移）
的**「残项收口」审计程序**：早前一份外部评审列了 11 项（5 条缺陷 + 4 项独立复核 + 2 项已裁「不在范围」），
逐项做完全部有落点即算「闭行」。

【闭行硬门（逐字，来自那份外部评审的计划）】
「若 D-5 对账残差非 0，**或 Q3d 输出 `not_computable`**，或任一 hash 变化但无新运行编号，则**不许闭行**。」

【Q3d 是什么】第 4 项独立复核 = 给**每一条事件**判定它是「盘前 / 盘中 / 盘后（或非交易日）」发布的。
该评审给的完成判据逐字：
「100% 事件有 `pre/intra/post/unknown`；`unknown` 必须有缺料原因；**分类规则来自预注册/外部定义**；
不进入主判决。**若已落盘无公告时间戳 ⇒ 输出 `not_computable`，闭行判据②未满足**」。
（其余三项独立复核 Q3a/Q3b/Q3c 已完成；5 条缺陷也都已做完勘误/只读落点。）

【已实测（今天现场跑的，⭐ 三个免费通路）】
1. 巨潮资讯（cninfo）公告检索 API 的 `announcementTime`（毫秒时间戳）→ 转东八区后
   **72/72 条定期报告公告全部 = `00:00:00`**（3 只股票 × 4 类定期报告 × 2017–2026）。
2. 深交所**官方**公告 API 的 `publishTime` → **50/50 条 = 「… 00:00:00」**。
3. `akshare` 的巨潮定期报告接口 → **55/55 条**「公告时间」字段长度 = 10（**仅到日**）。
4. 上交所那条通路我测了，**返回 0 条** ⇒ 记「**未核**」，⛔ 不写「上交所没有」。
5. 本地库里确有一张公告表（3,109 行 / 592 只 / 2026-05-23~09-30），有 `publish_time` 列，
   但 **3,109 行全部长度 10（仅到日）**，且与 `ann_date` **逐行相同**。
   ⚠ 我此前在报告里写过一句「**全库扫『含 ann_time/pub_time/announce_time/disc_time』的列名 = 0 命中**」——
   ⭐ 事后自查发现它是**猜词扫描**：列真名叫 `publish_time`，**不含** `pub_time` 子串，所以扫不到。
   结论（没有时分）是对的，**依据句是误导的**，我这轮要出勘误。

⇒ 我的读法：定期报告的公告时间戳，在**测过的免费通路**上都只到「日」。我怀疑这**不是我们没取到**，
而是**交易所的「披露日」本身就是日粒度**（巨潮由两家交易所共同运营，深交所官方 API 与它可能**共享同一个因**）
⇒ 那三条通路**可能是「假独立」**（我自己的规矩：换通路复核**只有换掉共因才算数**）。

【我的四个可选方案（请批判，并给出你推荐的唯一一个）】
(A) **维持 `not_computable`**，把依据从「本库没这个字段」升级为「测过的免费上游都不带时分」+ 写明未核通路。
(B) **规则替代**：若 A 股定期报告被**交易所规则**要求在**非交易时段**披露（需从一手规则文本核实），
    则分类可由**规则**给出（完成判据确实写着「分类规则来自预注册/**外部定义**」）
    ⇒ 100% 事件 = `post` 或非交易时段，`unknown = 0`。
    ⚠ 我担心这是「**拿手里的规则去凑一个自己想要的答案**」。
(C) **替代检验**：不问「什么时候发的」，改测「**事件当日 T 的收益是否已反映盈余意外**」
    （若未反映 ⇒ 支持盘后发布 ⇒ 支持现有 T+1 进场）。
    ⚠ 我自己认为它被 **PEAD 自身的慢扩散**混淆（就算盘前发布，T+1 之后仍会漂移）
    ⇒ 我怀疑这是「**拿代理量当锚点**」（代理在两个方向上都会骗我），请判。
(D) **改硬门的规则**：它是我自己登记的一条判据（来自外部评审计划，**⛔ 不是用户裁的**）。
    若 Q3d 的缺料是**世界本身**的性质（而非我们没去取），那这条硬门等于让整条审计**永远关不掉** ——
    而「**没有做完判据的条目结构上永远关不掉**」正是我记忆里一条明确的病。

【约束（⛔ 硬）】
· 项目处于「**机制冻结**」：⛔ 不新增守卫/闸/条目，⛔ 不生成待办。
· 「**关记录**」（关格 / 写库 / 解冻）**归用户**；我只有「**做事**」的授权（补分析 / 修 / 勘误 / 只读复核）。
· 用户已关闭「买数据」，**只许免费途径**。
· 我自己的规矩：⛔ 不写生产库；⛔ 不打印凭据。

【请回答（逐条，短）】
1. A/B/C/D 里你推荐哪个（或哪个组合应按什么顺序），为什么？
2. 若选 B：**判据**是什么才不叫「凑答案」？（例：规则必须来自哪一级文本？必须逐字引用？必须可复跑？）
3. 若推荐 D：改这条硬门算不算「**改判据以迎合结果**」？那条边界在哪？
4. 这一轮我该**产出什么工件**、在**哪一步停下**（「关格归用户」的边界）？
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
                         "temperature": 0.3, "max_tokens": 32000}).encode("utf-8"),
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
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-04）：**PEAD 残项收口最后一条阻塞 —— Q3d 缺公告时分**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 喂进去的实测**本笔已自核**（今日现场跑三个免费通路 + 库内普查，数字见提问段）。\n"
        "> ⚠ 触发点：用户授权「裁决/设计/冻结类 ⇒ 先分析 → 外部顾问 → 决策最优 → 执行到底」。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
