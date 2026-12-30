# -*- coding: utf-8 -*-
"""问 DeepSeek：MC-4 老师答案的**双条件闸**在 `tool_call` 上结构性不成立 —— 该怎么改形状。

⚠ 触发：本仓明规「凡我自己定的实现形状/口径边界，动手前先问；判『不需要问』也要写下理由」。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
⚠ 本问**不改任何东西**，只求裁形状。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261009" / "deepseek-mc4-teacher-gate-20261009.md"

Q = """⭐ 直接给结论 + 可执行形状。我会照着动手，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。

【场景】为一个小本地模型（0.5–1.5B，SFT）造训练语料。任务分 4 类：
`tool_call`（选工具+填参数）/ `classify` / `extract` / `format`。
每题都自带 `criteria`（标准答案），且有一个**确定性函数** `good_of(task)` 把 criteria 归一成
「规范答案」（JSON，键排序后比字符串）。

【你已经冻结过的形状（第 21 轮 · H4）】老师（一个云端强模型）答卷，**只有同时满足**
  ① `score_*(task, 老师答) == 1`（判分器通过）
  ② `canonical(老师答) == canonical(good_of(task))`（**逐字等价**）
才采纳 `teacher_answer`；否则写 `null`。**且**：某一类的采纳率 < 0.70 ⇒ **该类整体不接入**（全写 null）。
你当时的理由逐字：「缓解是双条件：只过 `score_*` 不够」（怕判分器太松，教出错的标签）。

【我实测到的（32 题探针，8 题/类；⛔ 不是推测）】
```
  tool_call 采纳 0/8  (score_ok 8 · eq 5)  ⛔ 整体不接入
  classify  采纳 6/8  (score_ok 6 · eq 6)
  extract   采纳 8/8  (score_ok 8 · eq 8)
  format    采纳 8/8  (score_ok 8 · eq 8)
```
⭐ 注意 `tool_call`：**判分器 8/8 全过**，但 `eq` 只过 5/8 ⇒ 5/8 = 0.625 < 0.70 ⇒ **整类清零**。

【我查到的根因（复现过，⛔ 不是猜）】两个判据的**作用域不一样**：
  · `score_*` 只要求：工具名对 · **必填**参数都在且值对 · 无「禁止参数」。**多给的参数不管**。
  · `good_of` 返回的是 criteria 里那几个键的**最小集**；`eq` 比的是**整个 args 字典逐字相等**。
  ⇒ 老师只要**多给一个可选参数**（哪怕完全合法），就 `score=1 而 eq=0`。
  逐字实例（我复跑抓到的原始输出）：
```
criteria      = {"tool":"search_iwencai","args":{"query":"高股息 破净","channel":"news"}}
老师 raw      = {"tool":"search_iwencai","args":{"query":"高股息 破净"}}                      <- 少了 channel
good_of       = {"tool":"search_iwencai","args":{"query":"高股息 破净","channel":"news"}}
另一题：
criteria      = {"tool":"query_index_data","args":{"index_code":"000016"}}
老师 raw      = {"tool":"query_index_data","args":{"index_code":"000016","days":30}}          <- 多给了 days
```
⭐ 而且提示词里给模型看的工具清单是**从工具注册表自动生成**的，可选参数**不带必填星号**
  ⇒ 老师**没有理由知道** `channel` 是必填、`days` 是不该给的。

【我实测到的第二件事（同一次探针）】老师**不是确定性的**（`temperature=0`）：
同一道题、**同一份 prompt**，连问 4 次 ⇒
  · 题 A：**3 种不同输出**（差异全在可选参数上：`size` 10 / 20 / 缺省）
  · 题 B：**4/4 完全一致**
⇒ ⚠ 你冻的那道闸是**单次采样**的 ⇒ 它量的可能**不是「这题难不难」，是「这一次抽到什么」**。

【我在权衡的四条路 —— 请批判，⛔ 别顺着我说】

(A) **把 `eq` 的作用域缩到「criteria 里那几个键」**（老师多给的可选参数不参与比较）
    ⇒ 于是 `eq` 与 `score_*` 对 `tool_call` **变成同一条判据**（双条件退化为单条件）。
    ⚠ 我看见的反论：那你就白提了「只过 `score_*` 不够」这条 —— 对 `tool_call` 它**结构上无法**不同。

(B) **保留双条件，但把采样改成 R 次多数票**（R=5，与你早先冻过的多数票口径一致），
    多数票通过才采纳。⚠ 反论：它**只治噪声，不治 (A) 那条结构矛盾** ——
    若老师**每次都**多给 `days`，5 次也全 `eq=0`。

(C) **改题而不是改闸**：让 `good_of` 也把工具声明为可选的那些参数**写进期望值**（用注册表的默认值）。
    ⚠ 反论：那 `good_of` 就不再是 criteria 的函数，而要读工具注册表 ⇒ 多一个耦合面。

(D) **`tool_call` 这一类整体不用老师**：训练目标直接就是 `good_of` 的**最小集**（确定性、永远可得），
    老师只用来**确认能答对**（`score_*`），不进语料。
    ⚠ 反论：那我到底在「蒸馏」什么？如果目标是确定性函数，直接写规则即可，训小模型的意义在哪？

【问题】
【Q1】⭐⭐⭐ (A)/(B)/(C)/(D) 选哪个（可组合）？请给**判据**，⛔ 别用「看情况」。
      并正面回答我卡住的那个点：**`tool_call` 这一类的「训练目标」到底是什么** ——
      是 `good_of` 的最小集，还是老师的自然输出？若是前者，蒸馏的意义在哪？
【Q2】⚠ 「某类采纳率 < 0.70 ⇒ 整类清零」这条门，在 **n=8/类**（探针）上成立吗？
      请你算：真值 0.75 的一类，在 n=8 上被误杀的概率是多少？⇒ 该不该**只在完整语料（n=128/类）上**应用它？
【Q3】⭐ 「老师非确定性」这件事，**该不该写进语料的元数据**（例如记下每题的采样次数与一致率）？
      还是说它只是噪声、记了反而是负担？
【Q4】⭐ 如果只能做**一件事**，你选哪件？为什么？
【Q5】⚠ **什么观察会证明「按你判的做」是错的**？请给**可观测信号**，⛔ 别给「出问题就回滚」。

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
· 本项目的可引用反制（若相关请引用）：
  「**存在 ≠ 有意**：代码库是沉积层，不是考古现场」·
  「**隐患被一个默认值挡着：它看起来像不存在**」·
  「**判据的粒度不得粗于事实的粒度** —— 否则你只能输出候选，不能输出计数」·
  「**优化类任务没有『完成』，只有『停止』**」·
  「**可见的阈值会被优化掉**」·
  「**在变化前后读数相同的证据，判不了这次变化**」。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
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
        "# DeepSeek 咨询（2026-10-09）：MC-4 老师答案双条件闸在 `tool_call` 上的形状\n\n"
        "> ⚠ 触发：本仓明规「我自己定的实现形状/口径边界，动手前先问」。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
