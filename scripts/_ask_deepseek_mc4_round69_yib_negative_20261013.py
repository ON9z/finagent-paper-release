# -*- coding: utf-8 -*-
"""MC-4 第 69 轮咨询（DeepSeek）：(乙)-b pilot 判决后 —— 负结果是真还是伪？下一杠杆？

触发：即将更新【下一杠杆裁决/设计】。
⚠ 本页只提问与答复；动作另记。⛔ 不打印凭据（只打 key 长度）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261013" / "deepseek-mc4-round69-yib-negative-20261013.md"

# ⭐ 本轮实测（全部来自盘上工件，非转述）
YIB_VERDICT = (
    "Δ_yi = -10.3009 pp（cf5 -10.7639 / cf6 -10.7639 / cf7 -9.3750；单 seed s20261011）\n"
    "  veto(任一 Δ_sub≤-1.5) = tool_call -20.8889 / classify -15.4930 / format -4.2254；extract +0.0000（71/71 保住）\n"
    "  ⇒ 冻结件 §3 判决 = DROP（(乙) 在 s11 无正信号 ⇒ ⛔ 不扩 4 seed）\n"
    "  同臂 12 真缺口（cf5/6/7 合计解数≤3）：base 2/36 → (乙)-b 7/36（Δ解 +5）\n"
    "    其中 ★新解 cf4_to_0030 0/3→2/3 · cf4_to_0032 0/3→2/3 · cf4_to_0033 0/3→2/3；↓丢 cf4_to_0005 2/3→1/3\n"
    "  红判据 G（cl_tsign gold=中性 · 12 条）：base 3/12 → (乙)-b 6/12（Δ +3）⇒ pre-reg §4 = BETWEEN（带内）"
)
REGTAX = (
    "35 条回归（base✓→cand✗）在 cf5 与 cf6 上【逐条逐字节相同】⇒ 确定性、非噪声：\n"
    "  classify 标签错 ×12（开仓→加仓×4 · 价量→事件面×2 · 拒绝↔通过×2 · 下降→震荡×2 · 震荡→上升×1 · 看多→看空×1）\n"
    "  tool_call 缺必填参数 ×11（channel×8 · days×2 · category×1）· 期望不调用工具却调用 ×5 · 工具错 ×3（get_recent_news→search_news）\n"
    "  format 键 'pct' 类型错 ×3（期望 number 实得 str）· tool_call 参数值截断 ×1（'002027'→'0027'）"
)
PROBE = (
    "原样输出探针（逐字复刻 mc4_probe_eval.gen_reply：SYSTEM/build_prompt/贪心/MAX_NEW=256 · bf16 base+运行期Δ）· 6 条：\n"
    "  · `_trace` 【确实在推理时吐出】（6/6）—— 但**答案在前、`_trace` 在后**\n"
    "  · **⛔ 无截断**：gen_tokens=23–57（max=256）· hit_cap=False · ends_with_brace=True（6/6）\n"
    "    ⇒ **截断假说被实测证伪**（pre-reg §5 自己登记的截断风险，未发生）\n"
    "  · `_trace` = **与答案自洽的事后合理化，不是计算**：cf4_to_0050 答案 tool=search_news 且 trace=「工:search_news」；\n"
    "    cf4_cl_0001 答案 label=加仓 且 trace=「判:加仓」；cf4_cl_0065 trace=「门:题面; →结:看多」（`门:题面` 是**退化的假门**，没算 |t|<1）\n"
    "  · 每条 prompt 都【印着工具表】gold 工具确在其中（cf4_to_0050 gold=get_recent_news 与 search_news **都在**表中）；\n"
    "    cf4_cl_0065 的**题面逐字写着**「规则：|t| < 1 ⇒「中性」；否则 te_ex>0⇒「看多」, <0⇒「看空」」⇒ ⛔ 不是尺子缺陷，是规则跟随失败"
)
CORPUS = (
    "语料自审（(乙)-b 生成器 · 871 条）：`_trace` 与 gold 【不冲突】—— trace「工:<名>」与 gold tool 不符 = **0 条**；\n"
    "  仅 3 条 args={} 时 trace 写「参:无」（良性别名）。⇒ ⛔ 不是「语料把答案教错」"
)
DILUTION = (
    "loss 覆盖面（读 mc4_qlora_train.py）：`encode()`=`json.dumps(row['answer'])`，而 `answer`=`y_hard`（:87）；\n"
    "  遮罩=「system+user+`<|im_start|>assistant\\n` 全 -100；loss=JSON+`<|im_end|>`」⇒ **loss 覆盖 `_trace`**。\n"
    "  dry-run loss-tok：**(乙)-b 23/64 vs base 6/16**（≈4×）⇒ **answer token 占梯度的份额被 trace 稀释到 ~1/4**。\n"
    "  ⭐ 已核：若把 trace【从 loss 里遮掉】= **无操作**（推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它）；\n"
    "    「trace 放 prompt（输入侧脚手架）」这条路 round-64 已闭。⇒ 唯一未测的修法 = **给 answer token 加权（降 trace 权重）**。"
)
LIT = (
    "步2（外网/文献，全部 engine-extracted 片段，非综合）：\n"
    "  · arXiv 2602.21786v1 (D-COT)：CoT 蒸馏【常致小模型 overthinking】⇒ **性能退化 + token 消耗上升**。\n"
    "  · arXiv 2609.09707v1 (Token-Trimming)：SFT 对**全部 target token 施加均匀交叉熵**，而不同 token 学习信号不等 ⇒ 均匀处理欠优。\n"
    "  · arXiv 2605.11651v4 (Hide to See)：**reasoning-prefix masking** 有助蒸馏。\n"
    "  · arXiv 2605.02028v2（旧）：机制 = **模仿非执行**。· arXiv 2605.21127v2（旧）：轨迹塌陷，须另报轨迹结构指标。"
)

Q = f"""⭐ MC-4 第 69 轮。只问一件：**(乙)-b 结构化蓝图轨迹的负结果（总闸 DROP / 靶上却 +5）是真结果还是伪阴性？下一杠杆取哪条？** 请逐条裁，⛔ 别顺着我。

【A. 本轮实测 · (乙)-b pilot 判决（s20261011 · 训+评 cf5/6/7 全跑完）】
{YIB_VERDICT}

【B. 回归形状 · 已核确定性】
{REGTAX}

【C. 归因 · 三条已核 + 一条已排除】
(C1) 原样输出探针：
{PROBE}
(C2) 语料自审：
{CORPUS}
(C3) loss 覆盖面（稀释）：
{DILUTION}

【D. 步2 外网/文献】
{LIT}

【E. 我（步3 二次思考）倾向、请推翻】
· 我把 (乙)-b 的负读成【**真·权重级退化**】：探针证明无截断、trace 是自洽合理化（模仿），语料不与 gold 冲突 ⇒ −10.3pp 是训练把答案分布改坏了（工具选错/漏参/标签翻/pct 变字符串），与 D-COT「小模型 overthinking→退化」一致。
· ⚠ 但**靶在动**：12 真缺口 base 2→7/36（+5，含 ★新解 to_0030/0032/0033）· G 门 3→6/12。
· ⭐ **我的自我怀疑（准则29 判据粒度）**：我用 §3【总闸】(Δ_yi≤−1.5) 判 DROP，而这个杠杆的**设计靶**是那 6 题规则可算缺口 + G 门。总闸对「靶向杠杆」是否**失明**（把 bulk 的伤当全部）？⇒ 该不该给 (乙) 一类【靶向杠杆】单列判据，还是「总闸 DROP 就是最终、靶上 +5 不足以翻案」？

═══════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）═══════
【Q1】(乙)-b 的 DROP 判决对不对？**负结果是真的（权重级）还是伪阴性（还有未隔离因子）**？给**唯一结论**。
  ⚠ 我已核/已排的四条见 §C（截断=证伪 · 语料=无冲突 · trace=模仿 · 稀释=真但遮掉=无操作）。若你判「伪」，请指出**我漏的那条通路**是什么、如何用一个输入证它。
【Q2】(乙) 是否已被**两条独立通路关闭**（r64 输入侧脚手架 + r68 输出侧轨迹）⇒ 该登记为【已闭轴】？还是「唯一未测的 answer-加权修法」值得一跑？（一句话裁 + 判据）
【Q3】(乙)-b 在**它自己的靶**上为正（12 缺口 +5 · G +3），总闸却 DROP ⇒ 这是【真负】(总闸为准) 还是【判据粒度错】(该给靶向杠杆单列口径)？给判据区分「靶向杠杆」与「靠靶挑口径（事后挑口径）」。
【Q4】(甲)(乙) 后的**下一杠杆**：(丙) 外置验器 / 锁 v3 / 把 rank 正分量单独立成训练杠杆 / 7B 支 / **别的**？一句话 + 判据。（⛔ 别用「如果效果好」。）
【Q5】给所选杠杆一个【可证伪判据】(能被**一个输入**弄红)。
【Q6】若最终就是【锁 v3】：写出本子线【停止条件】(优化类只写停止条件)，并说清它与「用户指令②还在查否定」如何并存。

════ 共同约束 ════
· 结论不随口径变就不该事后挑口径 · 可见阈值会被优化掉(准则21) · 代理量当锚点双向错(准则16) ·
  判据粒度不得粗于事实粒度(准则29) · 优化类任务只写停止条件 · 一条不在通路(且没喂靶)的断言=不存在 ·
  先读它自己声明的规矩 · 判据会不会恒真/恒不开 · 轮次号大≠更权威（以被喂全那轮为准）· 未核就写未核。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度
    return k


def main() -> int:
    # ⭐ 防护：被喂全才发（⛔ 不让占位/空块过闸）
    if "<<R64_FINAL>>" in Q or "<<DIAG_BINDING>>" in Q:
        print("⛔ 欠喂：仍含 placeholder ⇒ 拒跑"); return 3
    for tag, blk in (("YIB_VERDICT", YIB_VERDICT), ("PROBE", PROBE),
                     ("CORPUS", CORPUS), ("DILUTION", DILUTION), ("LIT", LIT)):
        if len(blk.strip()) < 40 or "TODO" in blk:
            print(f"⛔ 欠喂：{tag} 过短/含 TODO ⇒ 拒跑"); return 3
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
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); print(c[:400]); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-13 · 第 69 轮）：(乙)-b 负结果真伪 + 下一杠杆\n\n"
        "> ⚠ 触发：即将更新【下一杠杆裁决/设计】。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "---\n\n## 顾问答复\n\n(content)\n\n" + c + "\n\n"
        "---\n\n## 推理链（`reasoning_content`）\n\n```\n" + rc + "\n```\n",
        encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
