# -*- coding: utf-8 -*-
"""问 DeepSeek：① 我那个「大概率 fail 但不能认定 fail」的三条理由对不对；② MiMo 方法论的更正该怎么写。

⚠ 只读 .env 里的键；⛔ 永不打印其值。
⚠ max_tokens 给足（本仓 #163：deepseek-v4-* 是推理模型，token 先被推理吃掉，给小了会 finish_reason=length + 正文空）。
⚠ 落盘前断言 content 非空且 finish_reason != 'length'（⛔ 不把空响应当答案）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-mimo-correction-20260928.md"

Q = """请只回结论与要点，不要长篇推理。

【背景：一个单人 A 股量化系统】
因子挖掘是该系统唯一活着的 alpha 杠杆。实测现状：首跑 3 个因子 t = -0.16 / -0.44 / +0.96（阈值 2）；
假设库 17 行 100% 被拒。评估器本身已被对照验过：正控（在一批已知因子上一度 |t|>=2 且精确复现历史记录）
/ 合成正控 / 负控（按日打乱横截面收益）。用户 2026-09-16 的原话：
「首跑 t 远低于 2，不是阈值过严，是【输入方向】或【市场无 alpha】二选一。『输入不足』是待验证假设。」
你此前的裁决：正控/负控/合成正控只能证【评估器没坏】，不能证【输入足够】；
终极上两支不可严格区分（任何有限输入集都不能证明「没有下一类数据」）；
决策规则 = 写不出缺失类别与机制就判 (b)；连续 3 个预注册的缺失输入类别 C 都无增量则按 (b) 停因子挖掘。

【问题 1】
用户问：「基于目前的现有条件，大概率可能判 fail，但不能完全认定为 fail。什么原因？」
我的回答（请逐条判对错，并指出我漏掉的机制）：
① 判 fail（= 真没 alpha）需要一个前提「输入已经足够」，而该前提从未被检验
   —— 从来没有跑过「在现有特征上再加一个输入类别 C」的对照 ⇒ 缺一条通路。
② 「完全没有 alpha」是一条关于【所有可能输入】的全称否定，而观测只覆盖【一个有限输入集】
   ⇒ 不可识别（unidentifiable）；任何有限证据都不能证明它。
③ 代价不对称：判 fail 的后果是关掉唯一活着的杠杆，用一条不可证的全称断言去关一条可逆的路不划算。
⇒ 所以只能说「大概率」，不能「认定」。

【问题 2：用户刚点名的一处更正】
背景：我把 MiMo-V2.6 的公开方法（取自模型卡）整理成「本项目该学的三条」：
  (a) SFT 阶段【只对 35% 的 token 计 loss】（对应本项目：因子假设该存【全轨迹】而非摘要）；
  (b) 「You Only RL Once」= 一次【混合】RL、不分域（对应本项目：因子提议循环不许按域拆）；
  (c) Aligned RL 的【验证器交叉核对】防 reward hacking（对应本项目：跨因子多重检验的分母缺口）。
  同时我标注了 MOPD2 不适用（本项目没有教师模型、没有多轮决策点）。
用户更正：「MiMo 不能照搬，像专业马拉松运动员的训练方法（不会单一训练内容课表）一样」。
我理解为：可迁移的不是任何【单条】（挑一条来照做），而是【多内容混合 + 按周期调整 + 多条互相校验】
这个形状本身；而本项目的对应物 = 你此前给的「4 周课表（W1 评估正负控 / W2 一个新输入类别 /
W3 假设+批评者预注册 / W4 增量判定）+ 日常 70/20/10（主线/维护/探索）」。
请判：
 (1) 这个理解对不对？有没有更准的读法（尤其：MiMo 的哪一条是【不可拆】的，拆了就失效）？
 (2) 要在项目文档里落这条更正，正确的措辞应当是什么（要能防止下一个人又去「挑一条照搬」）？
 (3) 马拉松类比的【边界】在哪 —— 哪一部分反而【不能】类比
     （例如马拉松有明确赛期与可量化课表，而本项目连赛期都没有；且马拉松的训练内容是可比的重复，
      而本项目每一轮实验的输入不同）？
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
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))

    # ⛔ 不把空响应当答案（本仓 #163：推理模型会把 token 先吃掉 ⇒ finish_reason=length + 正文空）
    if not c or fin == "length":
        print("⛔ 空响应 / 被截断 ⇒ 不落盘，先调大 max_tokens 再重跑")
        print(rc[-800:] if rc else "")
        return 2

    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-28 晚）：① 「大概率 fail 但不能认定 fail」的理由；② MiMo 方法论的更正\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含任何凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户 2026-09-28 逐字指示：「**更正 MiMo 不能照搬，像专业马拉松运动员的训练方法"
        "（不会单一训练内容课表）一样**」＋「**有什么问题、设计等问题，问 deep seek**」。\n"
        "> ⚠ 用户 2026-09-28 新规（永久）：**问 DeepSeek 要给全** ⇒ 本题按此把背景、我的答案、"
        "待更正的判断全部给了。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
