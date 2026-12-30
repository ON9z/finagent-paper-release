# -*- coding: utf-8 -*-
"""问 DeepSeek（第六轮）：**测试本身那 12.5 s** —— snapshot 落地形状 + 遗漏 + token/冗余的下一个大头。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ 承接上一轮：合并 pytest 的补丁**已落地并测过多次**（21,101 → 17,237 ms，N=3）。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-test-bottleneck-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【已落地并实测】上一轮你给的「合并 pytest 调用」我已落地：**21,101 → 17,237 ms（N=3，省 18.3%）**，
三个喂靶全过（干净绿 / 故意红且指名 / fail closed）。⚠ 但那 17.2 s 里**约 16.3 s 是测试本身**。

════ 我这一轮新量的数（⚠ 全部实测，⛔ 不是估算）════
**A. 分离 collection 与 run（每个测试文件各跑一次）**：
`--collect-only -q` 恒定 **632–657 ms**（8 个样本）· `-q` 为 **728–3,679 ms**。
⇒ ⭐ **12 文件 × ~640 ms ≈ 7.7 s** 是「进程启动 + 收集」那一块（⚠ 已被上一轮的合并解掉大部分）。

**B. 一次性跑 12 个文件：共 15.58 s / 54 passed / 1 xfailed**，最慢的 12 条 durations：
```
2.06s  <被测对象 A>  ::test_every_call_passes_skip_slippage_explicitly_KNOWN_RED
2.02s  <被测对象 A>  ::test_census_is_not_vacuous
0.90s  <被测对象 B>  ::test_census_is_not_vacuous
0.79s  <被测对象 C>  ::test_task_name_census_is_not_vacuous
0.77s  <被测对象 C>  ::test_no_ops_doc_names_a_phantom_task
0.76s  <被测对象 C>  ::test_checker_is_not_vacuous_on_a_known_bad_line
0.75s  <被测对象 B>  ::test_no_new_readers_beyond_the_allowlist
0.65s  <被测对象 B>  ::test_allowlist_entries_still_exist
0.48s/0.47s/0.46s/0.40s  （四个更小的）
```
⭐⭐ **关键观察**：⭐ **`test_census_is_not_vacuous` 这个形状出现在【4 个不同的测试文件】里**
（⚠ 分别 2.02s / 0.90s / 0.79s / 0.40s）⇒ ⭐ **它们各自都在【独立扫全仓的跟踪文件】** ✓

**C. 这些测试在干什么**（⚠ 从它们的 docstring 读来的）：都在**扫跟踪文件**——
统计某类东西（0 字节垃圾 / 悬空引用 / 幽灵任务名 / 死读者 / 账本标记歧义），
⭐ 而且**每一条都自己带一个「下界断言」**（`visited >= 3000` 之类）防「扫描器坏了 ⇒ 空满足」。

════ 问题 ════
【Q1】⭐⭐ 请给**落地形状**（⚠ 你的上一轮回复里给了 `conftest.py` 的 session-scoped snapshot +
  `repo_unchanged` 断言；这次请给**能不能用、以及要改哪些地方**）：
  ⇒ ⭐ 12 个测试文件里**有几个能改用同一个 snapshot**？⚠ 请给**判定规则**
  ⚠ 特别是：有的测试**可能故意要看「未经快照」的原始状态**（⚠ 例如「0 字节垃圾」那条要能看见**新冒出来的**文件）
  ⇒ ⭐ **快照该在什么时候取**（⚠ 取早了会看不见「跑测试期间被创建的东西」）✓
【Q2】⭐ **喂靶设计**：⚠ 我上一轮踩过一个坑（⚠ 我的探针文件名带扩展名 ⇒ 扩展名里的 ASCII 字母让它**恒不为命中** ⇒
  我以为「闸坏了」）⇒ ⭐ **请给这套改动的喂靶清单**，⚠ 并特别指出**「快照改坏了会怎么表现」**（⚠ 我担心它变成**静默漏扫**）。
【Q3】⭐⭐ **「大幅减少机制拖累」的下一个大头在哪？** ⚠ 请给**排序**（⚠ 我现在的账）：
  · 提交前钩子 **17.2 s/次**（⚠ 本会话 76 笔 ≈ 22 分钟）—— ⚠ 其中测试本身 ~16.3 s
  · 会话启动链 **3.46 s/次**
  · 每会话自动加载 **约 28 KB**（项目指令 11.1 KB + 记忆索引热层 17 KB）—— ⚠ 从 52.3 KB 降下来的
  · ⭐ 记忆索引的**匹配能力弱**（⚠ 独立查询集上 recall@5 仅 0.25；⚠ 你上一轮算过：覆盖只解释 ~8.5pp，匹配弱是大头）
  · ⚠ 本会话 76 笔提交里「机制类」= 49 笔（⚠ 但那是我自己分类的，**是代理量**）
【Q4】⭐ **token 方向**：⚠ 上面「自动加载 28 KB」是**字节**，⛔ 不是 token ⇒
  ⭐ **请给一个「在无外部工具的情况下，估 token」的可执行形状**（⚠ 我要的是**同口径可比**，⛔ 不是精确）。
【Q5】⚠ **我漏了什么**？（请主动列，⛔ 别只答我问的。）
【Q6】⚠ **为假条件**：什么观察会证明你给的方案是错的？

════ 共同约束 ════
· 单人系统，注意力是唯一稀缺资源 ⇒ 便宜可维护，⛔ 不接受「要天天盯」。
· 元规则：**先量再改**·「跑了」≠「数据变了」· ⛔ 不许静默降级。
· ⚠ 我今晚**同一个形状的仪器错犯了 7 次**（⚠ 内容没变，是我的尺子/引用/比较坏了）⇒
  ⭐ 所以**凡是你给的判据，请连「怎么知道它坏了」一起给** ✓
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
        "# DeepSeek 咨询（2026-09-29 · 第六轮）：测试本身那 16.3 s —— snapshot 落地 + 下一个大头\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户逐字：「**优化解决，提高效率，优化 token，减少冗余、大幅度减少机制拖累任务执行速度**」。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
