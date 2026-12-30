# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：**「闭一条 + 登记豁免」这个动作本身，怎么防它变成自我服务？**

⚠ 按本仓 `_ask_deepseek_*` 既有惯例：提问**抽象化**（⛔ 无项目内部路径 / id / 凭据）。
⚠ max_tokens 给足；⚠ 空响应 / 截断**不落盘**（本仓 #163：把截断当完成是记过的病）。
⚠ 模型名用**官方规范名** `deepseek-flash`（本仓 A60）。

⚠ 问它的触发条件（逐字）：用户长期授权「遇裁决/方向/设计 ⇒ 先分析 → 问顾问 →
   深度思考 → 决策最优后**执行到底**」；本轮用户**再次点名**「裁决、设计类请你先分析思考
   （然后利用一切手段包括但不限于网络、文献\\开源社区），详细内容通过 deepseek 顾问」。
   ⇒ 本条是**裁决**：要不要把一条待办收口、并给它登记一条豁免。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-close-or-exempt-20261001.md"

Q = """你是资深工程治理 / 形式化方法顾问。请**只给判断与可执行判据**，⛔ 不要复述背景、⛔ 不要泛泛而谈。

【场景】单人维护的仓库。有两份东西：
- 一份「待办总账」（几千行 markdown 表格，每条一行，每行第一个单元是首标记：⏳未做 / ✅做完 / 🧊已裁决不做 …）；
- 一份跨会话的「审计报告」（JSON），对每条待办给一个 action ∈ {keep, unverifiable, update_cell, close, …}
  和一段自然语言的 why。

【那道闸】一条测试断言：**交集 = ｛账本里首标记 ∈ 完成类｝ ∩ ｛审计 action ∈ {keep, unverifiable}｝**
必须 **⊆ 一张【人工登记的例外表】**（每条要写理由）。它自己的文件头写着：
「实测 16 条里有 14 条的 keep 是审计时判的、而后来已修好 ⇒ 是【审计判据过期】，⛔ 不是误闭；
  一律断言为空 ⇒ 只会逼下一个人去改例外表（把闸变成仪式）。」
例外表带一个**反向**测试：表里的条目若**已不在交集里** ⇒ 也要红（⛔ 不让豁免累积）。

【我自己记下的【滥用形状】】「**登记进例外表，好让我自己的改动通过**」。
我给它写过判别式，**两条同时成立**才算正当：
  (1) 重跑审计当时的原判据、在当前代码树上必须得「**不再保留**」（即那条 keep 的理由已经不成立）；
  (2) **只动例外数据表**，⛔ 不改闸门逻辑。

【本次现场】某条待办的审计 `action=keep`，它的 `why` 末尾逐字两条理由：
  K2「**四条待裁项全部仍然开**」
  K12「某个魔法常数**靠一个默认值挡着** ⇒ 防未来那条」
我做的事：
  ① 那四条待裁项：三条已按**它们各自的完成判据**落地，每条判据**可复跑**
     （探测集合能同时取到 通过/拒绝/未知 三态且「未知」≠「拒绝」· 定位判据实跑出「当前量级下不约束」·
       参数无默认值 **且**「上界」是个**类型**而不是注释）；
     第四条已裁为「不改」，依据是**该模块自己的设计权威文档已经裁过**，
     且我实测那个常数的贡献比同函数里另一项**小两个数量级**（是红鲱鱼）。
  ② K12：那个「靠默认值挡着」的定性**被我自己的一手实测推翻了** —— 默认值是「**会跑**」，
     真正挡住它的是**调用点都显式传了那个参数**。我把三处调用点**补齐为显式传参**
     （传的就是签名默认值 ⇒ **零行为变化**），并把那条闸从 `xfail(strict=True)` 升级为
     **真默认拒绝 + 下界 + 反向断言** ⇒ 现在「**新增一处不传的调用**」会当场红。
  ③ 复查判别式：(1) 我判「K2/K12 的理由都**不再保留**」；(2) 我只动例外表，⛔ 不改闸门逻辑。

【请判】
Q1. 我这个「(1) 成立」的判定，有没有可能是一种**自我服务**？请给一条**能证伪它**的检验
    （一句话能跑、能变红的那种），⛔ 不要给「再想一遍」这类。
Q2. ② 里「把三处调用补成**显式传默认值** ⇒ 零行为变化」—— 这算**修好了**，还是只算一个
    **可观测性动作**？区分这两者的**判据**是什么？
Q3. 有没有比「登记例外表」**更好**的收口方式（比如改审计记录本身的 action / 重跑一遍审计 /
    在闸里加一个「审计判据重跑」的钩子）？各自的代价，选哪个。
Q4. 若判「不该闭」，正确动作是什么（⛔ 不是「那就先不闭」这种）。

## 输出要求
每问一段：先给**结论**（我该怎么做），再给**一句话理由**，最后给**可复跑的判据**
（一句话能跑、能变红的那种）。⛔ 不要写"建议咨询专业人士"；⛔ 不要重复我的背景。
⚠ 全文 **1800 字以内**。
"""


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
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）")
        print(rc[-600:] if rc else "")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-01）：**「闭一条 + 登记豁免」怎么防它变成自我服务？**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。\n"
        "> ⚠ 触发条件（逐字）：用户长期授权「遇裁决/方向/设计 ⇒ 先分析 → 问顾问 →\n"
        ">    深度思考 → 决策最优后**执行到底**」；本轮用户再次点名「裁决、设计类请你先分析思考\n"
        ">    （然后利用一切手段包括但不限于网络、文献\\开源社区），详细内容通过 deepseek 顾问」。\n"
        "> ⚠ 本条是**裁决**：收口 + 登记豁免。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
