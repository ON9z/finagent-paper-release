# -*- coding: utf-8 -*-
"""MC-4 第 69b 轮咨询（DeepSeek）：round-69 Q4 判「取 (丙)」，但 69 的 feed ⛔ 未含 (丙) 天花板实测。

本页把 round-68 【我实测的 (丙) 天花板】逐字补喂，问：Q4 的 (丙) 裁决是否仍站得住？
⚠ 触发：即将更新【下一杠杆裁决/设计】。⛔ 不打印凭据。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261013" / "deepseek-mc4-round69b-proceiling-20261013.md"

CEILING = (
    "round-68 我【先量后判】实测的 (丙) 天花板（原文见 round-68 件 · ⛔ 非转述）：\n"
    "  · cl_tsign 上把【题面逐字规则】当 oracle 应用 ⇒ 命中 **11/11**、模型 7/11 ⇒ **规则题 = 替模型答题 = 任务简化**。\n"
    "  · 6 语义（cl_0015 域归类 · to_0030–0034 问财vs新闻线索冲突 ×5）⇒ **无确定性规则可外置** ⇒ **(丙) 合法天花板 ≈ 0**。\n"
    "  · 我的 round-68 【指令② 复核】结论逐字：(丙) **维持否决 —— 天花板≈0**。\n"
    "  ⚠ 且 round-68 顾问在【被喂了这条】的前提下，Q1 选了 **(乙)-b**（⛔ 非 (丙)）、Q5 明说 (丙) 的「优于锁v3」若成立也只因**替答/任务简化**（把题面逐字规则从 verifier 输入删掉，其增益即消失退回 base）。"
)
ROUND69 = (
    "round-69（刚跑）我喂的 Q4 选项里有 (丙)/(锁v3)/rank正分量/7B，顾问答：**取 (丙) 外置验器**；\n"
    "  其判据 =「规则可算子集必须全解；若 cf4_cl_0065 仍非『中性』则 (丙) 红」。\n"
    "  ⚠ 但 round-69 的 feed **⛔ 未含上面那条天花板实测** ⇒ 它的 Q4 是在【不知 (丙)=替答】的前提下答的。\n"
    "  ⚠ 且它的判据（规则可算子集全解）**恰好就是天花板实测已验证会 11/11 的那一类**（题面逐字印规则）⇒ 该判据会被『任务简化』**平凡满足**。"
)
STATE = (
    "当前杠杆全表（(甲)(乙) 后）：\n"
    "  (甲) rank 放大：**已闭**（r64 4-seed 净亏 ≤0；rank 正分量=事后挑口径）。\n"
    "  (乙) 训练侧推理轨迹：**本轮闭**（(乙)-b 真负 DROP −10.3；后置 trace 结构性不能当 scratchpad）。\n"
    "  (丙) 外置验器：天花板≈0（上）。\n"
    "  7B teacher→3B 蒸馏：**停**（7B held-out cl_tsign 仅 14/60=23% ≪ 90% 门）。\n"
    "  锁 v3：= 停止条件（round-69 Q6 已给）。\n"
    "  ⚠ 用户指令③逐字：『蒸馏、训练模型一定要做、一定要成功、长期做且不断进步直至成功』⇒ 训练线**必须继续**在不违反禁区的另一条线上。"
)

Q = f"""⭐ MC-4 第 69b 轮。只问一件：**round-69 的 Q4『取 (丙)』裁决，在补喂 (丙) 天花板实测后，是否仍站得住？若否，下一杠杆是什么？** 请逐条裁，⛔ 别顺着我。

【补喂 · round-69 漏掉的关键约束】
{CEILING}

【round-69 的 Q4 原判（供你复核）】
{ROUND69}

【杠杆全表 + 用户指令③约束】
{STATE}

═══════ 请裁 ═══════
【Q1】(丙) 在补喂天花板实测后，**是否仍为下一杠杆**？给**唯一结论**。若是，(丙) 的合法形态是什么（⛔ 必须避开「读题面逐字规则当 oracle=替答」）？若否，请明说「round-69 Q4 系欠喂所致，撤回」。
【Q2】若 (丙) 不行：在【(甲)(乙) 闭 · (丙) 天花板 0 · 7B 停】之后，下一杠杆取哪条？给**一句话 + 判据**。（候选：锁 v3 转别线 / 7B 换门 / 语义缺口专项（无确定性规则，只能靠模型自己学） / 别的）。⛔ 别用「如果效果好」。
【Q3】用户指令③要求【训练一定继续且不断进步】。若所有能力杠杆都已闭，请写出：训练线如何继续（改什么、判什么）？还是说「锁 v3 = 合格的停止条件，训练转到另一子线」，并说明**哪条子线**。
【Q4】给 Q2 所选杠杆一个【可证伪判据】(能被**一个输入**弄红)。
【Q5】本子线的【停止条件】(优化类只写停止条件)，并说清与「用户指令②还在查否定」并存。

════ 共同约束 ════
· 权威=被喂全的那一轮（⛔ 不是轮次号最大的）· 结论不随口径变就不该事后挑口径 · 可证伪要能被一个输入弄红 ·
  代理量当锚点双向错 · 判据粒度不得粗于事实粒度 · 优化类任务只写停止条件 · 一条不在通路(且没喂靶)的断言=不存在 · 未核就写未核。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))
    return k


def main() -> int:
    for tag, blk in (("CEILING", CEILING), ("ROUND69", ROUND69), ("STATE", STATE)):
        if len(blk.strip()) < 40 or "TODO" in blk:
            print(f"⛔ 欠喂：{tag} ⇒ 拒跑"); return 3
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
        print("⛔ 空响应/截断 ⇒ 不落盘"); print(c[:400]); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-13 · 第 69b 轮）：补喂 (丙) 天花板 —— round-69 Q4 是否撤回\n\n"
        "> ⚠ 触发：即将更新【下一杠杆裁决/设计】。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "---\n\n## 顾问答复\n\n(content)\n\n" + c + "\n\n"
        "---\n\n## 推理链（`reasoning_content`）\n\n```\n" + rc + "\n```\n",
        encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
