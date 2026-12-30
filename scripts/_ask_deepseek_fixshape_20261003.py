# -*- coding: utf-8 -*-
"""问 DeepSeek：【清理器吃掉学习样本】这个缺陷的【修法形状】该怎么选。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝写文件；
⚠ 喂进去的实测结论**本笔已自核**（PROMPT 的「已实测」段逐条可复跑）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-fixshape-20261003.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars" % len(k))
    return k


PROMPT = """你是本项目（单人 + 一个 AI agent 自主推进的 A股量化 / 纸面交易系统）的外部技术顾问。
请**攻击**我下面的判断，⛔ 不要顺着我。

# 背景（已抽象，⛔ 不含任何内部文件名 / 变量名）

一个自主交易 agent 有一个**长期记忆表**。每次「交易决策」都写一行，带一个 `importance` 浮点分。
表上跑着一个**定期清理作业**：删掉 `importance < 阈值` 且 `age > N 天` 的行
（还有第二类子句按「内容重复」分组去重，与本次无关）。

两类写者：
- **信号侧写者**（记录"我打算做什么"）：`importance` **默认 = 0.3**；四条分支**只会抬高**（到 0.6~0.8）；
  然后 `if 未成交: importance = min(importance, 0.35)` —— ⭐ 这对 0.3 **是空操作**（它只把高值压到 0.35，⛔ 从不把 0.3 抬上去）。
- **成交侧写者**（记录"我真的做了什么"）：`importance = 0.55` ⇒ 恒高于阈值 ⇒ 恒存活。

阈值 = **0.35**，删除谓词是**严格 `importance < 0.35`**，`N` = **3 天**。
⭐ 另有一个**兄弟作业**做同类剪枝，它**显式排除**了「交易决策」这个类别 —— 而本作业没排除。
⭐ 还有一个 T+N 回填作业：决策行先记 `outcome='pending'`，**3 天后**用真实行情回填
`profitable/loss`；而删除线恰好也是 **3 天**（删除在 D+4 生效，回填在 D+3 生效 ⇒ **1 天之差**）。

# 已实测的事实（每一条我都自己跑过、可复跑）

1. 每天一份数据库备份，按行 `id` 差分：**09-28 → 09-29 少 6 行**，**全是交易决策行**、
   **全 `importance=0.3`**、**全 `date` 落在两天前**、**全是"买入"方向**。
2. 双向对照：这 6 行 **6/6** 满足删除谓词；而**存活的 658 行里 0 行**满足同一谓词
   ⇒ 谓词不是恒真，有区分力。
3. 全表现存 `importance < 0.35` 的行 = **0 行**（清理器今天已经吃干净了）；
   `importance` **恰好 = 0.35** 的行 = **24 行**（全部是交易决策行）。
4. 该类别「买入方向」的历史出生量**极小**（另一方向每天 1~5 行）——
   即"买入侧样本本就稀少"，⭐ 而稀少的那些**正好全在默认档 0.3** ⇒ 全被删。

# 我的判断（请攻击）

「这是**同一类里两个作业口径不一致**造成的缺陷。修法 = 让清理作业**只删它 docstring 自称要删的
'重复' 行**，并**排除 '交易决策' 类别**（照兄弟作业的先例）。」

# 请逐条回答

1. 我列的候选修法，你选哪个、为什么，以及**每个的失效模式**分别是什么：
   (a) 实现 docstring —— 把删除子句① 限定成"仅重复内容"
   (b) 显式排除「交易决策」类别（照兄弟作业先例）
   (c) 保护 `outcome='pending'` 的行（它们**负着一笔未履行的义务** —— 还没回填）
   (d) 抬高信号侧写者的默认分（把 0.3 改成 > 阈值）
   ⚠ (d) 我怀疑是**改症状不改病**：它会让"未成交决策"从此**永不**被清理，是另一种口径漂移。我判断对吗？
2. 「保护 pending 行」是**独立的第二个缺陷**（该单独立案），还是本缺陷的一部分？
   判据是什么？
3. 事实 3 里那 **24 行恰好压在阈值上、只靠严格 `<` 活着** ——
   ⭐ 这是一个**细线**。把它改成"留出安全边际"是**正确的加固**，还是**过度工程 / 等于新增一条守卫**？
   ⚠ 本项目当前处于「机制冻结期」，只有「安全 / 数据一致性 / 错误落盘事故」三类可以解冻，
   而 ⛔ **解冻期间也不许新增闸**。请用这个约束来判。
4. ⭐ 最后：**只做一件事**就能**证伪**我上面整条因果链的，是哪一件？（我要一个可当场跑的检查。）

# 输出要求

- 中文，逐条答。⭐ 给我的判断**打分：对 / 条件性对 / 错**，并说明。
- ⚠ 若我的前提有错、或问法本身有问题，**直接说**，⛔ 不要顺着我。
- ⛔ 不要「保持专注」这类空话 —— 要**能当场做的东西**。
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
    OUT.write_bytes(("# DeepSeek 顾问：「清理器吃掉学习样本」的修法形状\n\n"
                     "> ⚠ 由 `scripts/_ask_deepseek_fixshape_20261003.py` 生成；"
                     "⚠ **不是结论**，⭐ 结论由我结合深度思考落账本 / 机制。\n\n" + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
