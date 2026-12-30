# -*- coding: utf-8 -*-
"""问 DeepSeek：A117（一条已修好的账本条目）该不该【关】，以及「无回归 by 构造 vs 测试覆盖」

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝写文件；
⚠ 喂进去的实测结论**本笔已自核**（见「已实测确认」段，逐条可复跑）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-a117-close-20261003.md"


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

# 背景（已抽象，⛔ 不含任何内部文件名）

一个**数据管线脚本**有一个 `--dry-run` 开关，它**自己声明的契约**是「只看会解析哪些，不调 LLM」。

**已修的缺陷**：早退检查排在**两处写操作之后**（一次 DDL+commit 补列；一次 UPDATE+commit 打哨兵标记）
⇒ 传 `--dry-run` 时**真的会写生产库**。危害分级：它写的是**既有列的哨兵值**，可恢复，
但那些行会进入「待重跑」态，而 CLI 语义让人以为「只演练」。

**修法（已提交）**：把 dry 早退挪到**任何写操作之前**，走一个新的**只读**预览函数。

# 已实测确认（⭐ 一手核过，可复跑）

1. 现码形状：`if dry_run: return _dry_preview(...)` 在 `_ensure_columns()`（DDL+commit）与
   阶段① 的 `UPDATE`+`commit` **之前**。那个预览函数**逐行读过**：只有 `PRAGMA table_info` 与
   `SELECT`，⛔ 无 UPDATE/INSERT/ALTER/commit。
2. **生产调用点**（全仓唯一一处）调它时**不带任何参数** ⇒ 走默认 `dry_run=False, reparse=False`。
3. ⭐ **「接线侧无回归」我换了更强的一把尺子 —— diff 级可达面**：那次修复的 diff 只有 **4 个 hunk**，
   对 `dry_run=False` 这条路径逐条判：
   · hunk1 = 新增两个**函数定义**（模块作用域，只在被调用时执行）⇒ 路径上**不执行**；
   · hunk2 = 插入 `if dry_run: return ...`（一个恒假布尔）⇒ 行为不变；
   · hunk3 = 把内联的 `UPDATE`+`commit` 换成**同名具名函数**调用 ⇒ ⚠ **在路径上**，
     但两处 SQL 与 `commit` **逐字相同**（仅缩进与多一个 `return n`）⇒ extract-function 重构，行为保持；
   · hunk4 = 删掉一段**本就由 `if dry_run` 守着**的打印块 ⇒ 对 `dry_run=False` 是死代码 ⇒ no-op。
4. 判据测试跑通：`9 passed`（全部用临时库夹具，⛔ 不碰生产）。
5. ⭐⭐ **本笔新测出的**：**接线侧（`dry_run=False, reparse=False`）零测试覆盖**。
   测试文件里 7 次调用：3 次 `dry=True`、3 次 `dry=False, reparse=True`、1 次 `dry=True, reparse=False`
   ⇒ **没有一次**是接线侧的组合。
   而**名字叫「非重跑路径未变」的那条测试，实际跑的是 `dry=True`** ⇒ 它在 dry 分支就返回了，
   **永远到不了**非 dry 的那段选行逻辑 ⇒ ⚠ **若有人弄坏那段选行逻辑，这条测试不会红**。
   （⚠ 口径：在「静态 AST 能识别的直接调用」这一面上；动态 `getattr` 调用本笔未覆盖。）
6. 这条账本条目**已被独立复核 3 次**（每次都是「修复成立」），而这 3 次**都没有翻它的状态标记**，
   理由逐字是「**「已复核但仍开」≠「已完成未关」**」+ 本仓规矩「**批量关闭由人读之后再做**」。
7. ⚠ 而本条**自己**写着一条危害：⭐「一个**已经修好的**条目挂在未收口里，**下一个读它的人会去
   『修』一个已经修好的东西**」—— ⚠ **本轮我差点就是这么干的**（我在动手前一刻读到那条警告才停住）。
8. 人的**常设授权**（逐字）：「裁决、设计类问题：请你先分析思考…通过顾问…最终结合你的深度思考，
   决策最优后**执行到底**。（我授权，我全部点头）」

# 要决定的事

**这条账本条目该不该【关】（把状态标记从「待做」翻成已关）？**
我的倾向：**关**，并把第 5 条（接线侧零覆盖）记成**一条独立的观察**，⛔ **不当作关闭的阻塞项**。

# ⛔ 请攻击这个判断。具体问六件

1. ⭐ 用「**diff 级可达面**」论证「接线侧无回归」，是**有效证据**，还是我在**用推理替代测试**？
   ⚠ 具体：一个 extract-function 重构「SQL 逐字相同」—— 这句话**足以**支撑「行为保持」吗？
   有没有它**看不见**的差别（例如 `return` 值、异常传播、事务边界、`rowcount` 的时机）？
2. ⭐⭐ 我是不是**把两件事混成了一件**：㈠「这个**缺陷**被修好了」（可关）vs
   ㈡「这一类缺陷**有守卫**了」（不可关，因为接线侧零覆盖）？⇒ **条目该按哪一个收口？**
3. ⚠ 若按 ㈠ 关掉：**下一个读它的人**会不会因此以为「接线侧有回归保护」，而那**恰恰是假的**
   （零覆盖）⇒ 关闭是不是**制造了一个新的「看起来已守卫」**？
4. ⚠ **代价不对称**：不关 ⇒ 下一个读它的人去重修一个已修好的东西（我差点这么干）；
   关 ⇒ 可能让人以为覆盖已到位。**这两个代价哪个更贵？判据是什么？**
5. ⭐ 第 5 条（接线侧零覆盖）应该**并入**这条关掉，还是**单独立一条**？
   ⚠ 而立了之后，**它属于「已知缺陷」还是「已知缺口」** —— 两者处置不同吗？
6. ⚠ **哪些部分是真的该由【人】裁的**（例如：这一类的「无回归」到底要不要求测试）？
   我是否把一个**策略**问题误当成了**记录卫生**问题？

# 输出要求

- 中文，逐条答，⭐ 给我一个明确判决：**现在就关 / 条件性关（条件是什么）/ 不关**。
- ⚠ 若我给的前提有错、或问法本身有问题，**直接说**，⛔ 不要顺着我。
- ⛔ 不要「保持专注、加强测试」这类空话 —— 要**能当场做的东西**。
- ⚠ **结论控制在 1600 字以内。**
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
    OUT.write_bytes(("# DeepSeek 顾问：A117 该不该关 + 「无回归 by 构造 vs 测试覆盖」\n\n"
                     "> ⚠ 由 `scripts/_ask_deepseek_a117_close_20261003.py` 生成；"
                     "⚠ **不是结论**，⭐ 结论由我结合深度思考落账本。\n\n" + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
