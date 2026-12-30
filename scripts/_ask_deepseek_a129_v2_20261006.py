# -*- coding: utf-8 -*-
"""A129 第二次咨询 —— 带【实测反例】回去问（第一次咨询的第 1 步前提已被实测推翻）。

落盘：docs/audit-20261005/deepseek-a129-v2-shape-20261006.md
⚠ 只打印 key 长度，⛔ 不打印值。
"""
import json, os, re, sys, urllib.request, urllib.error, time
from pathlib import Path

ENV = {}
for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")

Q = r"""# 背景
你在 2026-10-06 给过一份 A129「本地 3B 下沉」的执行形状（deepseek-a129-exec-shape-20261006.md），
其中**第 1 步**是：「选 B：新增 `chat_structured`，**先迁移『写生产库公告解析』这类云路径**，
schema 不可用则拒绝写/云兜底」。

我按你的流程去落地前的**第一个动作是实测**（不是直接写码）。实测把第 1 步的**前提推翻了**，现在是带反例回来问。

# 实测 A —— 云的 `response_format: json_schema` 支持情况（逐个 provider 实测，非推测）
用本仓 `src/agent/llm_client.py` 里 `PROVIDERS` 表的**实名**逐个发请求：

| provider | model | response_format=json_schema | json_object |
|---|---|---|---|
| deepseek | deepseek-flash | **HTTP 400** `This response_format type is unavailable now` | 200 OK |
| deepseek-reasoner | deepseek-v4-pro | **HTTP 400** 同上 | 200 OK |
| qwen / qwen-plus | qwen-turbo/-plus | （本机 .env **无** DASHSCOPE_API_KEY） | - |
| glm | glm-4-flash | （无 ZHIPUAI_API_KEY） | - |
| openai | gpt-4o-mini | 网络不可达（WinError 10060）；有 key |
| ollama（本地） | qwen2.5-3b-instruct | **200 OK 且真的执行**（见实测 B） | 200 OK |

⇒ ⭐ **本仓【能连上的唯一云端】= deepseek，而它【不接受】json_schema。**
⇒ ⭐ 你的第 1 步逐字执行的话：迁移后云端**永远** `schema 不可用` ⇒ **永远拒绝写** ⇒
   **公告解析停止写库** = 我自己制造的停机。

# 实测 B —— 本地 `json_schema` 确实在生效（换了判据，不是看「跑了没」）
同 prompt 同参数发两次，唯一差别是 response_format：
- `json_schema` 回来的键序 = **schema 里声明的顺序**（importance, sentiment, summary）
- `json_object` 回来的键序 = **prompt 里写的顺序**（summary, importance, sentiment）
- 24 条输出**逐字节 0/24 相同** ⇒ 两条通路**确实不同**，schema 路径不是「接了线没生效」。

# 实测 C —— 在【生产任务的真实 prompt】上量结构 vs 语义（8 个真公告 × 每配置 3 次 = 24）
用 `announcement_parser._SYSTEM` / `_PROMPT` 逐字（含「1 到 5 都要用到，不要一律给 2 分」）。
结构判据（机械）：json 可解析 · 三键齐 · sentiment∈枚举 · importance 是 1..5 整数。

| 配置 | 结构 24 条通过 | 语义命中（|imp-期望|≤1）| importance 分布 |
|---|---|---|---|
| 本地 + json_schema | **24/24** | 18/24 = 75% | {1:15, 4:3, 5:6} |
| 本地 + json_object | **24/24** | 18/24 = 75% | {1:15, 4:3, 5:6} |
| 云 + json_object | **24/24** | **24/24 = 100%** | {1:9, 3:5, 4:4, 5:6} |

逐 case（期望档位是我按 prompt 自己的rubric 判的软参考）：
```
减持计划(期望3)   本地[1,1,1]  云[3,3,3]
监管函  (期望3)   本地[1,1,1]  云[3,4,3]
业绩预亏(期望5)   本地[5,5,5]  云[5,5,5]     ← 本地并非「无视 rubric」
重大重组(期望5)   本地[5,5,5]  云[5,5,5]
```
⇒ ⭐ **在本任务上：① 本地结构 24/24（结构不是问题）· ② `json_schema` 相对 `json_object` 结构/语义**都**零增益**· ③ 本地的缺陷是**语义**的：**稳定**地把「需关注的变化=3」两案（减持/监管函）压到 **1**，跨 3 次重复**零抖动** —— 这是**系统性偏置**，schema 结构上够不着。

# 我据此的三个判断（请你证伪）
1. 你的第 1 步**不能按字面执行**：不是「先迁云端」而是「**云端根本没有 schema 可迁**」。
2. `chat_structured` 的形状**仍值得做**，但它的价值**不在 schema**，而在**拿到信封**：
   ① provider 支持就语法约束、不支持就 `json_object` + **本地按 schema 校验** ② 校验失败 **retry 一次**
   ③ 信封里 `schema_valid/degraded/errors` 显式 ④ **调用方必须看 `schema_valid`**（⛔ 不 `.get()`）。
   ⇒ 这能杀掉「键错 ⇒ `.get()` 返回 None ⇒ 写空串」那条**静默写坏**的路 —— **与 provider 无关**。
3. **本任务不该下沉本地**（本地语义 75% < 云 100%，且偏置稳定）⇒ 与你原结论「没有任何调用点该现在切本地」**同向**，
   而现在的支撑从「闸这么要求」升级成「**实测本地更差**」。

# 请回答（要具体到形状与判据）

**Q1.** 云端「不接受 schema」这一点，是否应当**写进 `chat_structured` 的能力探测**（首跑探测 + 缓存），
      还是**按 provider 名硬编码**一张能力表？两者的失败模式各是什么？（硬编码表会腐烂；探测会把「网络抖动」读成「不支持」）
      `degraded=True` 的**定义**建议逐字给我。

**Q2.** 对**写生产库**的调用点（announcement_parser），校验失败时：
      (a) **拒绝写**（抛错/跳过该条，留待补齐）· (b) **照写但打标**（`ai_quality=degraded`）· (c) **云兜底后写**。
      我倾向 (a)。⚠ 但我的校验器是**新代码**，若它对「多云出来的键」判失败 ⇒ 会**误拒真正常应答** ⇒ 制造停机。
      **校验器的严格度**你建议定在哪一档？（`additionalProperties` 要不要 False？）请给**可复跑判据**。

**Q3.** 本地那个**系统性语义偏置**（减持/监管函→1）—— 这是「3B 的容量不够」还是「**prompt/rubric 可修**」？
      在**不下沉生产写库**的前提下，它值不值得修？若要修，**最小实验**是什么（⛔ 不要建议 fine-tune）？
      ⚠ 我只有 8 case × 3 rep，我**不主张**「本地=75%」是普适值，只主张「这两案上稳定偏置」。

**Q4.** 你原方案第 2 步「shadow double-run」：现在云端拿不到 schema、而本地结构已 24/24，
      ⇒ shadow 该**比什么**才有信息量？（我猜：不是一个 config 的 struct 率，而是**同一 case 两 provider 的 importance/sentiment 分歧清单**。
      请给 shadow 的**产出字段**与**判定规则**。）

**Q5.** 一句话：**A129 的「完成」应当是什么？**（我理解 = 机制落地 + 一条可复跑证据 + 「不切流」这个**决定**落盘；
      ⛔ 不是「本地通过了金色集」。请纠正或确认。）
"""


def _key():
    k = ENV.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    k = _key()
    print("provider=deepseek model=deepseek-flash  key_len=%d  prompt_chars=%d" % (len(k), len(Q)))
    body = {"model": "deepseek-flash", "max_tokens": 32000, "temperature": 0.3,
            "messages": [{"role": "system", "content": "你是资深金融量化工程顾问，回答用中文，给可执行的形状与判据，不要客套。"},
                         {"role": "user", "content": Q}]}
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + k})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode())
    el = time.time() - t
    ch = resp["choices"][0]
    ans = ch["message"]["content"]
    fr = ch.get("finish_reason")
    print("elapsed=%.1fs finish=%s answer_chars=%d usage=%s" % (el, fr, len(ans), resp.get("usage")))
    if not ans.strip() or fr == "length":
        sys.exit("⛔ 回复为空或被截断（finish=%s）⇒ 不落盘" % fr)
    out = Path("docs/audit-20261005/deepseek-a129-v2-shape-20261006.md")
    hdr = ("# DeepSeek 咨询（A129 第二次 · 带实测反例）\n\n"
           "- 时间：%s\n- 模型：deepseek-flash\n- 顾问回复 finish_reason=%s，%d 字符\n\n---\n\n"
           % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)))
    out.write_text(hdr + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
