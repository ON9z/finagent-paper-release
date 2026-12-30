# -*- coding: utf-8 -*-
"""问 DeepSeek：**在不完全信息下，处置一个已知残留** —— 三件同形的裁决。

⚠ 一次性脚本（前缀 `_`），⛔ 不是生产件。
⚠ 抽象化：⛔ 无项目细节、⛔ 无凭据。
⚠ 两个字段都收；`max_tokens` 先截推理链 ⇒ 明确要短结论。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """你是一位资深的**工程治理 / 数据可靠性**架构师。请**深度思考**，并**主动指出我没想到的维度**。
**只给结论，不超过 800 字，⛔ 不展示推理过程。**

## 共同背景（已抽象化）

单人维护的自动化系统。有三件**同形**的残留：**都是「已知有问题、但信息不全，做不做/做到哪一步」的判断**。
⚠ 作者（提问者）有一个**已知的坏习惯**：**把「判不了」写成「没问题」** ⇒ 所以下面每问，请特别注意
「**哪些动作是【假装解决了】而不是【真解决】**」。

## 三件（每件我都已当场量出基线，⛔ 不是估计）

**(甲) 一个检查器有【结构性盲区】**
它数「分隔符切出来的段数」，用来抓「内容里混进了分隔符」（会导致下游把段数错位、读到错字段）。
⚠ 实测：**内容中间的（单个）分隔符，会让段数【保持不变】** ⇒ 它**看不见**。
⇒ 现在的处置：加一个「第三态：判不了」（⛔ 不冒充通过）+ 把盲区**写进文档并断言成测试**（防将来有人误以为能抓）。
**问 (甲)**：① 「写进文档 + 断言成测试」是否已经足够？② 要**真**抓那一种，必须**与已知正确的参照比对**
（或做语义解析）—— ⚠ 值得做吗，**由什么决定**？③ 一个我没想到的维度。

**(乙) 一个【风控开关】的成员是「裸名字」**
它挡掉 6 类东西（风控语义），⚠ 而每个名字**只有一句注释**，**没有记录「为什么挡它 / 它其实在哪有用」**。
⭐ 仓库里**现成有**一个「必填理由」的载体（某表有个 NOT NULL 的 `why` 列 + 写入函数会抛错）。
⇒ 我量了基线：那 6 个名字在该表里**各 0 行**。
**问 (乙)**：① 该不该给这 6 个名字各补一条理由记录？② 若补了，**它算「解决」了吗**，还是只是
「把口述的东西挪进字段」？③ **判断「补不补」的真正依据**是什么？

**(丙) 一次过去的【数据格式污染】**
历史上某列混入过两种格式（一种会被数据库按亲和性转成数值型，导致比较谓词给出错的答案 —— 已修写者）。
⚠ 实测现在的**残留 = 0**（无一行是错的格式）。
⚠ **但「当年的坏数据是被迁移了、还是被丢成 NULL 了」量不到**（没有历史快照）。
⇒ 剩下两件：① 存量迁移（⚠ 而残留已是 0）；② 「反向错误」的加固（⚠ 有人主张**不动**，
因为动了会把「看得见的漏」换成「看不见的错收」）。
**问 (丙)**：① 「残留已是 0 但历史不可核」⇒ 该做什么、⛔ 不该做什么？② 「不动谓词」这个决定，
要不要配一条**数据侧不变量**当守卫（我已加了）？③ 一个我没想到的维度。

## 最后

**(丁)** 这三件里，哪一件最容易被**做成「假装解决了」**（一句话，并说为什么）？"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 8000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-residual-disposition-20260926.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-26 深夜）：**在不完全信息下处置已知残留** —— 三件同形的裁决\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部细节、⛔ 不含任何凭据）。\n"
        "> ⚠ 用户 2026-09-26 逐字：「**KNOWN LIMIT 是结构性的、三件待你裁：问 deep seek，"
        "结合你的深度思考，别停下来**」\n"
        "> ⭐ 所以这一问覆盖：① 检查器的**结构性盲区** ② 风控开关的**裸名字** ③ 过去数据污染的**历史不可核**。\n"
        "> ⚠ 且我在提问里**明写了作者自己的坏习惯**（把「判不了」写成「没问题」）⇒ 让它可以对着这一点打。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-1800:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
