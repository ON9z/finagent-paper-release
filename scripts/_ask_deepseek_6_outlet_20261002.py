# -*- coding: utf-8 -*-
"""问 DeepSeek：「研究轨信号的出口」该建表还是复用已有 stdout 出口。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝写文件；
⚠ 喂进去的实测结论**本笔已自核**（见 PROMPT 里的「已实测确认」段，出处逐条可复跑）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-6-outlet-20261002.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars" % len(k))
    return k


PROMPT = """你是本项目（单人 + 一个 AI agent 自主推进的 A股量化 / 纸面交易系统）的外部技术顾问。
请**攻击**我下面这个判断，⛔ 不要顺着我。

# 背景（已抽象，⛔ 不含任何内部文件名）

系统里有两条轨，共用同一套信号：

- **生产轨**：每交易日盘后扫描 → 挂次日单。
- **研究轨**：同一套信号，但被一道**全局只读开关**（一个布尔常量）挡住，不下单。

研究轨那个脚本，**每天被一个「备份链」调度任务无条件调用一次**（盘后 15:30），
它的 stdout 被 shell 重定向**追加**进一个日志文件 —— ⭐ 这是它**已经存在的**出口，零成本。

脚本开头是一道硬闸，逐字写着的**意图**是「只产信号不下单」，实现形如：

    if 全局只读开关:
        print("[研究轨只读] 只读开关=True, 跳过 X 选股+挂单")
        sys.exit(0)

⚠ 而这道闸在**信号计算之前** ⇒ 实际效果 = **既不产出信号、也不产生任何可观测输出**。

## 已实测确认（⭐ 一手核过，可复跑）

1. 信号计算函数及其**全部可达调用链**是**纯只读**的：所有 SQL 都是 SELECT；无
   INSERT/UPDATE、无 commit、无网络、无文件写。（它调用一个「情绪周期」函数，该函数
   也只有一个 SELECT + 纯计算。）
2. **下单动作**在脚本的更后面（先构造下单管理器 → 再挂单），与选股调用点**不在同一段**。
3. 全库普查：**不存在**任何一张记录该研究轨信号的表（表名 / 列名 / 值三路扫描 + 全表
   枚举；库里唯一的 horizon 类列属于**另一个完全不同的** LLM 因子研究轨）。
4. 日志实证：那句「跳过」出现 **13** 次，而闸后那句 banner 出现 **0** 次
   ⇒ 每天都跑到、每天都在闸上退出。

# 要决定的事

**要不要给研究轨的信号建出口？** 两个候选：

**A（不建任何新结构）** —— 把闸**下移**到「信号算完并打印」之后、而「构造下单管理器」
之前。出口复用**已经存在的** stdout→日志文件。代价 = 每天多跑一次纯只读扫描（约 6 条
SELECT）。⛔ 不新增表、⛔ 不新增任何「写生产库」的路径、下单路径**仍被封在闸后**。

**B（建表）** —— 新建一张表记录信号（要定 schema + 保留期 + 消费方），即引入一条**新的
写生产库的路径**。

⭐ 我倾向 **A**。理由：A 的边际成本 ≈ 0（扫描纯只读）、出口已经在（shell 重定向）、且
这个缺口的准确定义是「**信号产出了却没被记下来**」—— A 恰好补上「能被看见」那半；而 B
会把一个**可观测性**问题升级成**数据架构**问题。

# ⛔ 请攻击这个判断。具体问四件

1. **A 有没有我没想到的代价或风险？** 尤其：把一个「每天被调用、但每天在第一屏就退出」
   的脚本，改成「每天真的跑一遍扫描」—— 在**非交易日 / 数据不全会怎样**？⚠ 以及：
   原来那个「每天 0 产出」**本身**是不是一条**有用的告警**？改完它会不会**把这条告警
   弄没了**（即：从「每天明确说跳过」变成「每天打印一行『无候选』」，两者看着都正常）？
2. 「**不建表、只靠 stdout 进日志文件**」这种出口，在**只有一个人 + 一个 AI**、且该日志
   文件已有 **3 万行**的场景下，是不是一个**假出口**（写了但没人会读）？⭐ 判据是什么 ——
   什么条件下它算真出口、什么条件下算仪式？
3. 有没有 **C**：既不用建表、也不靠人肉读日志的出口？
4. ⚠ 这个决定里，**哪一部分是「设计决定」、哪一部分只是「实现细节」**？我是否把一个本该
   由**人**裁的**策略**问题（研究轨要不要长期存在、它的信号要服务谁）误当成了实现问题？

# 输出要求

- 中文，逐条答，⭐ **给我的判断打分：A 对 / 条件性对 / 错**，并说明。
- ⚠ 若我给的前提有错、或问法本身有问题，**直接说**，⛔ 不要顺着我。
- ⛔ 不要「多沟通、保持专注」这类空话 —— 要**能当场做的东西**。
- ⚠ **结论控制在 1800 字以内。**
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
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = (d.get("choices") or [{}])[0]
    txt = ((ch.get("message") or {}).get("content") or "").strip()
    fr = ch.get("finish_reason")
    print("finish_reason=%s  answer_chars=%d" % (fr, len(txt)))
    if not txt:
        raise SystemExit("⛔ 空回复 ⇒ 拒绝写文件")
    if fr == "length":
        raise SystemExit("⛔ 被截断 ⇒ 拒绝写文件")
    OUT.write_bytes(("# DeepSeek 顾问：「研究轨信号出口」— 建表 vs 复用已有 stdout 出口\n\n"
                     "> ⚠ 由 `scripts/_ask_deepseek_6_outlet_20261002.py` 生成；"
                     "⚠ **不是结论**，⭐ 结论由我结合深度思考落账本/机制。\n\n" + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
