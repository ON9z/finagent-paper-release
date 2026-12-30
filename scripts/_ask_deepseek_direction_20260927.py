# -*- coding: utf-8 -*-
"""问 DeepSeek：**方向问题**（⛔ 抽象化：无项目细节、⛔ 无凭据、⛔ 无标识）。

⭐ 用户 2026-09-27 逐字：「决策项你把详细内容，问 deepseek，结合你的深度思考，最后得出最优，
  距离我们最终的 FinAgent 能够成为什么形态，我感到迷茫了？作为 ai agent，能够自主交易，
  有高回报等还有多远？甚至 0 回报，负收益，建造维护目前已经是难上加难……」
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**量化研究负责人 + 工程治理架构师**。请**深度思考**，**只给结论，不超过 1200 字**，⛔ 不展示推理过程。

## 背景（已抽象化，⛔ 无任何可识别细节）

一个人、业余时间、用 LLM 当助手，维护一套**自动化「研究 + 模拟交易」系统**（单机）。
运行一年多后，出现了三种同时存在的事实：

**(A) 基础假设被【它自己的检验】系统性证伪。**
多项互相独立的信号假设，逐一上线、逐一用严格方法检验、**逐一被否**（其中若干条被证明只是市场暴露或噪声）。
⭐ 关键是：**做检验的那套纪律是好的**（有预注册、有多重检验校正、有「死了的因子进墓地」的机制）。
**不是"方法不行"，是"这条轴上真的没有东西"。**

**(B) 治理装置变成主要产出。**
为了不骗自己，建了一整套：问题总账（数百条）、定期审计、各种闸门与哨兵。
⚠ **实测症状**：⭐ **产出速度 > 关闭速度**；而近期一次仔细分诊发现：
**「未完成」清单里，大部分其实早做完了 / 属于"等一个人点头" / 卡在外部前置**。
⇒ 复查本身在**制造新的待办**。

**(C) 维护成本已经很高，且与"回报"完全脱钩。**
交易侧**被自己刻意关掉**（研究轨只出信号不下单，且是**主动**设的硬闸）。
实际订单表里**约六成是被拒的**。

## 请回答五问（⭐ 每问一句话判据）

**(甲) 继续 vs 转向**：一个方向的基础假设被它自己反复证伪 —— ⭐ **判「该继续」与「该转向」的分界是什么**？
⚠ 我要的是**可操作**的判据，⛔ 不是「要有信心」这类。

**(乙) 治理装置的自我膨胀**：当「检查」的产出快过「做」的产出，⭐ **最省的止血动作是什么**？
⚠ 而我实测到一条线索：**「未完成」的数字本身被高估**（因为里面混着已完成/待裁决/被卡住的）—— 这条线索指向什么动作？

**(丙) ⭐ 尺度翻转**：若把目标从「**高回报**」翻成「**不亏 / 不犯大错**」，同一套系统的完成度是不是**高得多**？
⚠ 这算不算一个**正当的终点**（而不是"退而求其次"）？请直说，⛔ 不必照顾我的情绪。

**(丁) 它到底是什么**：这套系统最成熟的产物之一，似乎是「**它可靠地告诉你什么不是真的**」。
⭐ 那么它作为**研究/验证仪器**的价值，与作为**交易系统**的价值，**哪个更大**？⭐ **怎么判**？

**(戊) 单人约束下的"最少还成立"**：一个人 + LLM 助手、业余时间 —— ⭐ **该砍掉什么**？
⚠ 请正面回答「做什么最少还成立」，⛔ 不是「最该做什么」。

**(己)** ⚠ 一个我没想到的维度。"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 16000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=420) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-direction-20260927.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-27）：**方向问题** —— 继续还是转向 / 它到底该是什么\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无项目细节、⛔ 无标识、⛔ 无凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「距离我们最终的 FinAgent 能够成为什么形态，我感到迷茫了？"
        "作为 ai agent，能够自主交易，有高回报等还有多远？甚至 0 回报，负收益，"
        "建造维护目前已经是难上加难，估计离最终很远，太远了」\n"
        "> ⭐ 问题里带了**三条我自己实测出来的事实**（A 基础假设被自身检验证伪 · B 治理装置产出 > 关闭 · "
        "C 维护成本与回报脱钩），⛔ 不是我的猜测。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
