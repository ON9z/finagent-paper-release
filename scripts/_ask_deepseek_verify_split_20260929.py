# -*- coding: utf-8 -*-
"""问 DeepSeek（第四轮）：**带落地结果回来复核** —— 我的「全过」可信吗？循环论证怎么破？

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verify-split-20260929.md"

Q = """⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。**我是带着落地结果回来复核的。**

【上一轮你给的处方】热/冷分层（hot 只放 `name⇥type⇥path⇥aliases`，每行 ≤100B，hot ≤20KB；
散文进 cold 不丢）+ 冻结回放集（判据 ΔRecall≥0 · ΔMRR≥0 · 读入字节降≥50% · 失败数不增）。

════ 我落地的结果 ════
**第 0 步的数（⚠ 实测，⛔ 不是代理量）**：提交前钩子 = **21,115 ms/次**（空跑 21,224 ms）。
⚠ 本会话 67 笔提交 ⇒ **约 23 分钟**纯花在钩子上 ⇒ ⭐ **这才是「拖累速度」的实测主因**。
⚠ 「每笔 token」与「重试次数」本仓**无记录** ⇒ 拿不到，**如实标缺**（⛔ 没编数）。

**分层结果**：
- hot 最终 = `type⇥path⇥aliases`（**TSV**）· cold = 每行全文 + `line_sha`
- ⚠ **三次被我自己的上限拦住**（⚠ 生成器按你的规矩 **fail**，⛔ 没有静默截断）：
  ① 191/200 行 >100B（`name` 里留着 markdown 记号）
  ② 去掉 `name` 后仍 91/200 ⇒ ⭐ **我量了每列均值**：`type` 6.0B · `path` 36.2B · ⭐ **`aliases` 55.5B** ⇒ 真凶是 aliases 列宽
  ③ **收到 3 个别名**（你原话「aliases **3-6 个**」⇒ 3 是合规下界）+ 滤掉占位词 ⇒ **16.6 KB / 均值 ~85B**
- ⚠ **一处有理由的偏离**：你给的是 `name⇥type⇥path⇥aliases`，⚠ 而**本仓的 `name` 是中文**（UTF-8 每字 3 字节）
  + `path` 是英文长名 ⇒ **100B 装不下** ⇒ ⭐ **我去掉了 `name`**（⚠ 理由：**它在 hot 里只当检索键，而 `aliases` 已承担**）

**尺子 A/B（四条判据全过）**：
| | 旧索引 A | 旧索引 B | ⭐ hot |
|---|---|---|---|
| recall@5 | 0.47 | 0.53 | **0.9067** |
| mrr@5 | 0.4675 | 0.53 | **0.8994** |
| 读入字节/查询 | 372.6 | 241.1 | **86.6** |
| 失败查询 | 318 | 282 | **56** |
自动加载：**52.3 KB → 17.0 KB（降 67%）**

════ ⚠ 我自己已经披露的三条保留意见 ════
(a) ⚠ `avg_read_bytes` 量的是「**检索 top-5 的读入**」，⛔ **不是「每会话自动加载」** ⇒ 两个不同的量；
(b) ⚠⚠ **有循环论证成分**：**冻结查询是从【旧索引的行】生成的，而 hot 的 `aliases` 也是从【同一批行】生成的**
    ⇒ ⭐ **提升有一部分是【构造出来的】**；
(c) ⚠ 尺子只量**检索**，⛔ 不量回答质量。

════ 另一件事（⭐ 我觉得它比上面的数更值钱）════
⭐ 我第一次跑 hot 时，尺子报 **recall 0.0 且 `avg_read_bytes = 0.0`**。
⚠ 我**没有**据此说「hot 变差了」—— 去查了为什么，发现是 **仪器不匹配**：
尺子的行解析只认旧形状 `(x.md)`，⚠ 而 hot 是 **TSV 的裸 path 列** ⇒ **它一行都没读到**。
⇒ 修了它（同时认两种形状），并**加了一条：读到 0 行时【大声说】**。
⚠ 我认为这是「**先有尺子**」的价值的实证：**不建尺子我会直接上线；不查为什么是 0 我会误判成内容变差。**

════ 问题 ════
【Q1】⭐⭐ **我那个「四条全过」可信吗**？⚠ 特别是 (b) 那个循环论证 ——
  请给**能破掉它的具体做法**（⚠ 我要的是「换一批**不是从旧索引生成**的查询」，还是别的？）。
【Q2】⭐ 我**去掉 `name`** 那个偏离，你判对还是错？（⚠ 顾问原话是「Hot 字段结构 name⇥type⇥path⇥aliases」）
【Q3】⭐ **下一步优先级**：现在四条数是：钩子 **21 s/笔** · 自动加载 **17.0 KB**（已降）·
  启动链 **3.46 s** · 那个「以有限推全域」的病。
  ⚠ 我倾向**下一个动钩子**（⚠ 21 s 是最大单项），请复核；⚠ 并给**动它之前必须先量的数**。
【Q4】⚠ **我漏了什么**？（请主动列。）
【Q5】⚠ **为假条件**：什么观察会证明我这次的「落地」是错的？
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）"); print(rc[-600:] if rc else ""); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第四轮）：带**落地结果**回来复核 —— 「四条全过」可信吗？\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户逐字：「将目前情况和设计问 deepseek，结合你的深度思考，**优化更新设计版本，"
        "最后测试并落地、更新开源**」。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
