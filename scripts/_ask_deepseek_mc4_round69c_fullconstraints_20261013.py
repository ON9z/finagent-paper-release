# -*- coding: utf-8 -*-
"""MC-4 第 69c 轮咨询（DeepSeek）：喂【全部已闭轴 + §19/20/25/30/31】+ 新轴(乙)-c(前置 trace)。

⚠ 触发：即将更新【下一杠杆裁决/设计】。⛔ 不打印凭据。
动机：69 未含 (丙) 天花板 ⇒ 69b 撤回；69b 又未含 §25(训练路径已收线)+§30+§19/20
      ⇒ 69b 的「语义缺口专项」也可能欠喂。本轮把【所有已登记约束】一次喂全。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261013" / "deepseek-mc4-round69c-fullconstraints-20261013.md"

CLOSED = (
    "【已闭轴全表（每条带出处）】\n"
    "1. (甲) rank 放大：**已闭**。r64 4-seed 终审 pooled −3.21pp 净亏；rank 正分量(to_0039 3/3读表)=事后挑口径。\n"
    "2. (乙) 训练侧轨迹：**本轮闭**。(乙)-b(后置 `_trace` 结构化蓝图) Δ_yi=−10.30 pp DROP；探针证无截断、trace=与答案自洽的事后合理化(模仿)。\n"
    "3. (丙) 外置验器：**闭**。天花板≈0（题面逐字规则当 oracle ⇒ cl_tsign 11/11=替答=任务简化；6 语义无确定性规则可外置）。\n"
    "4. 7B teacher→3B 蒸馏：**停**。7B held-out cl_tsign 仅 14/60=23% ≪ 90% 门。\n"
    "5. 数据侧(更多措辞/同分布)：**§30「更多措辞」r≈0 判死** ⇒ 数据侧同分布整类死。\n"
    "6. 训练杠杆(加算力)：**§25 (4×算力)亦搬不动（TR3/9→6/9 · EV仍0/5）⇒ 训练路径收线**。\n"
    "7. iwencai_news 轴：**§19/§20 0%=题面候选工具名 `search_news` 挤占**（改描述无效·只改名字即 5/5·⛔不加训练）⇒ 换名=净0「任务简化」\n"
    "   ⇒ 该轴**换名/重复两杠杆搬不动**。\n"
    "8. 提示面脚手架：**已闭**(round-64)。\n"
    "9. §28 残败 20 行**全真错** ⇒ **有空间·未找到通道**。· §31 容量=①一条测量（大模型零样本解 3B 残败: iwencai_news 0→80 / cl_tsign 61→100；\n"
    "   ⚠ 与 round-52「容量不是瓶颈」未实测断言**相抵**）。\n"
    "10. 锁定 v3 = 停止条件（round-69 Q6 已给）。"
)
NEWAXIS = (
    "【我本轮新发现的一条可能的未测轴 · (乙)-c】\n"
    "⚠ (乙)-b 把 `_trace` 放在【最后】(y_hard 键序=[tool, args, _trace]) ⇒ 因果 LM 先吐答案、后吐 trace。\n"
    "round-69 Q1/Q2 据此裁「后置 trace **结构性**不能给答案 token 提供计算条件 ⇒ 最多是辅助正则」⇒ (乙) 闭轴。\n"
    "⭐ 但：**trace 的【位置】是我实现时选的，预注册只写「顶层 `_trace`、⛔ 不入 fields」——⛔ 未规定前后。**\n"
    "⇒ 若把 `_trace` 放**第一个键**（模型**先写推理、后写答案** = 真正的 scratchpad 序），顾问的「后置⇒结构不能当 scratchpad」论证**不适用**。\n"
    "  探针佐证该论证的机制：cf4_cl_0065 模型先吐 label=看多，再补 trace「门:题面; →结:看多」（**退化的假门**，没算 |t|<1）—— 是【先定答案、后编理由】的特征。\n"
    "⚠ 反证：D-COT 说 CoT 蒸馏致小模型 overthinking 退化（可能连前置也退）；§25 说加算力也搬不动 iwencai 轴；§30 说数据侧死。\n"
    "⚠ 但 §25/§30/§19 针对的是 iwencai_news 轴；cl_tsign 门(|t|<1)是另一族，其 G 门在 (乙)-b 下 3/12→6/12（靶上在动）。"
)
STATE = (
    "【用户指令③约束】逐字：『蒸馏、训练模型一定要做、一定要成功、长期做且不断进步直至成功（利用一切手段…我全部同意、无需询问）』\n"
    "  ⇒ 训练线**必须继续**在一条不违反禁区的线上（⛔ 禁区：改题面/尺/注册名当提分手段 · 替答 · oracle 外置）。\n"
    "【本轮盘上实测】(乙)-b：Δ_yi=−10.30 DROP · G门 3→6/12 · 12缺口 2→7/36(含★新解 to_0030/0032/0033)。\n"
    "【我另测】6 语义缺口(cl_0015+to_0030..0034)的【任务型】**已在训练语料**(search_iwencai channel: news 39/report 12/announce 12/investor 12；含 10 条「…的新闻」→channel=news 样板) ⇒ 「加该型数据」= §30/§25 已死轴。"
)

Q = f"""⭐ MC-4 第 69c 轮。**把你需要的所有已登记约束一次喂全**。只问一件：**(甲)(乙)(丙) 皆闭后，训练线往哪走？还是本子线已到停止条件（锁 v3）？** 请逐条裁，⛔ 别顺着我。

{CLOSED}

{NEWAXIS}

{STATE}

═══════ 请裁（⛔ 别顺着我；宁可说「你问错了」）═══════
【Q1】(乙)-c（**前置 trace** = 先推理后答案）—— 这是【合法未测杠杆】还是【已被 D-COT overthinking / §25 / round-69 结构论证覆盖】？给**唯一结论**。若是，(乙)-c 的【可证伪判据】是什么（能被一个输入弄红）？
【Q2】若 (乙)-c 也不行：在【(甲)(乙)(丙) 闭 · 7B 停 · §25 训练路径收线 · §30 数据侧死】之后，**训练线往哪走**才算不违反禁区、又满足指令③？给**一句话 + 判据**。还是说「不存在未闭的能力通道 ⇒ 锁 v3 是合格停止条件」？
【Q3】⭐ §31（容量=大模型零样本解 3B 残败）vs §25（4×算力搬不动）—— 这两条**是否矛盾**？若容量才是绑定的约束，3B QLoRA 子线是否**本来就没有通道**（应锁 v3、把蒸馏线转成「更大模型/更强 teacher」的另一子线）？给判据区分「容量绑定」与「覆盖/通道绑定」。
【Q4】给 Q2 所选（若存在）一个【可证伪判据】(一个输入弄红)。
【Q5】本子线【停止条件】(优化类只写停止条件) + 与「用户指令②还在查否定」并存。

════ 共同约束 ════
· 权威=**被喂全的那一轮**（⛔ 不是轮次号最大的；前两轮 69/69b 均因欠喂被本轮补）· 结论不随口径变就不该事后挑口径 ·
  可证伪要能被一个输入弄红 · 代理量当锚点双向错 · 判据粒度不得粗于事实粒度 · 优化类只写停止条件 ·
  一条不在通路(且没喂靶)的断言=不存在 · 未核就写未核 · 别用「如果效果好」。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))
    return k


def main() -> int:
    for tag, blk in (("CLOSED", CLOSED), ("NEWAXIS", NEWAXIS), ("STATE", STATE)):
        if len(blk.strip()) < 60 or "TODO" in blk:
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
        "# DeepSeek 咨询（2026-10-13 · 第 69c 轮）：喂全所有已闭轴 —— 训练线往哪走 / 是否锁 v3\n\n"
        "> ⚠ 触发：即将更新【下一杠杆裁决/设计】。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "---\n\n## 顾问答复\n\n(content)\n\n" + c + "\n\n"
        "---\n\n## 推理链（`reasoning_content`）\n\n```\n" + rc + "\n```\n",
        encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
