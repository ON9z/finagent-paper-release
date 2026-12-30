# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十轮）：P3 的 **harness 已建成并跑通模型-free 全绿**，请裁它的落地形状。

背景：用户 2026-10-08「继续推，然后完成LLM所有相关」；上一轮（第十九轮）裁了「先建 harness 再填哈希」。
⚠ 本轮我在**动手定形状**之前先把我的判 + 疑点问清（记忆：形状类错**测试抓不到**）。
⚠ 事实逐条标性质（本轮当场实测 / 转述），⛔ 不混。

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第二十轮）：按你上一轮的裁决建好了 `evals/run_p3.py`，模型-free 全绿、喂靶全红。
现在请裁它的**落地形状** —— 尤其是我**擅自改了你原话**的那处。⛔ 别和稀泥。

═══ 0. 事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上, 可复跑)
G1. 新建 `evals/run_p3.py`（⛔ **未动** `evals/run.py` 一个字节）。三个哈希由它**算出并写回**协议件
    （⛔ 不是手填）：`system_sha256=7bb972cc…` · `template_sha256=46a73c0a…` ·
    `schema_sha256=7b1e0ed4…`；另记 `shot_bank_sha256=3ea3cbfc…` 与 `harness_sha256`（随文件变）。
    `template_sha256` 的输入 = `{builder:"evals/run.py:build_prompt@<git blob sha1>", shot_renderer{src_sha256},
    shot_order_rule, wrapper_bytes}`，全按你 Q1 写的。
G2. `run_p3.py check` = **11 条模型-free 红判据全绿**；另一份一次性喂靶件拿**已知坏样本**喂 13 条
    ⇒ **13/13 当场变红**（含：删 decode.temperature · temperature=0.7 · shot 与 203 分叉 ·
    shot_id 落进 P3 · 分母 61 · 模板数≠6 · 某模板 N≠10 · 臂间 prompt 分叉 · 跨任务答案泄漏 ·
    未冻却有跑批产物 · 未冻却已有冻结戳 · extract 自泄漏）。
G3. ⚠⚠ **我改了你 Q2 的原话判据，请重点裁这一条**。你的原话 (a)：
    「extract：`normalize(expected) in normalize(prompt)` 且不是查找题 ⇒ 红」。
    我拿它**喂靶**（把期望值 `2.5` 原样写进它自己的题面）—— **它不红**。
    根因（我读了 `evals/run.py:44-77` 的 `_norm`）：`_norm()` **只在整串能解析成数时**才归一成
    `#num#2.500000`；作用在**整份 prompt** 上它永远不是数 ⇒ `_norm(prompt)` 里那个 `2.5` 仍是字面的
    `2.5` ⇒ `#num#2.500000` **永不出现** ⇒ 这条判据对**数值型**答案**恒真**（准则06）。
    ⇒ 我改成**按 token 归一**（把 prompt 切成 token 再逐个 `_norm`，`2.5` 独立成 token 时才变 `#num#…`），
      并把**你原话那条的结果同时打印**（⛔ 不静默替换）。现在：token 口径 0/20、原话口径 0/20（后者**不是证据**）。
G4. ⚠ `cmd_run` **直连 ollama 原生 `/api/chat`**，⛔ **不走** `LLMClient`。三条理由（都是实测）：
    ① `LLMClient.chat()` 的 payload 只透传 `temperature` 与 `max_tokens`（`llm_client.py:756-761`）
       ⇒ 你/协议冻的 `num_ctx=8192 · seed=0 · top_p=1 · top_k=1 · num_predict=512` **一个都不生效**；
    ② `chat()` 只返回 `choices[0].message.content` 一个字符串 ⇒ 取不到 `done_reason` 与
       `prompt_eval_count` ⇒ 协议件 `red_conditions` 第 1 条与 `num_ctx_overflow_evidence.detector` **不可执行**；
    ③ `LLMClient` 每次调用 `_record_llm_call()` 往 `llm_calls` 表落一行（`llm_client.py:297`）⇒ 离线评测会给生产库添行。
    ⚠ **代价（如实写进文件头）**：P3 的基线与 `evals/run.py` 的 L2 基线**不同器**，两个数不可直接比。
G5. 你 Q6#8 落成**两栏**：`semantic_correct` 与 `schema_valid` 逐次都记进 jsonl，两栏分开打印。
G6. 两侧冻结位仍是 `false`。⚠ 我把**阻塞理由**从**手写清单**改成了**派生**：
    `_gen_p3_semantic_v1._frozen_state()` 从「协议件三哈希 + shot_ids + `gold_labels.jsonl` 条数」当场算，
    `run_p3.py --write` **调同一个函数**写进协议件 ⇒ 两侧同源、不可能分叉。现状只剩一条真阻塞 =
    **人工金标 0/60**。（改之前 MANIFEST 里手写的三条里有两条**早已不成立**却还挂着。）
G7. dry 冒烟跑通（**临时副本**上把冻结位翻 true）：60 行、每题一个独立 `final_prompt_sha256`、
    冻结戳已落；翻回 false ⇒ `rc=2` 拒绝。⚠ 顺带**抓到一个真 bug 并修了**：`cmd_run` 写冻结戳时
    **没建父目录** ⇒ 真跑首次会 `FileNotFoundError`（而它是**冻结后**才第一次执行的路径 ⇒ 那个 bug
    本来会**恰好**在第一次真跑时炸）。

【转述】(⛔ 本轮未复现)
G8. 用户裁决：金标 = 主标注单人 + ≥30 条子集第二人盲标审计；分歧率分母不剔；> 0.20 按预注册件 `:256` 停。
G9. 协议件冻的解码 = `temp 0 / top_p 1 / top_k 1 / seed 0 / repeats 5 / 逐题多数票 ≥3/5 /
    max_new_tokens 512 / num_ctx 8192`；门 = P3(N=60) 上 `sum(arm_i − base_i) ≥ 6`。

═══ 1. 请你只答这五问，⛔ 别和稀泥：若我某个判断是错的，直接说错在哪、正确形状是什么 ═══

H1. **G4 直连 ollama 那条路对不对？**
    ⚠ 我拿不准的后果是：门⑤ 的臂间比较**与 203 的 L2 基线不同器** ⇒「训练增益」这个量在两个门上**不可比**。
    我自己的判：**不影响** —— 门⑤ 只在自己域内比 arm vs base，与 203 无关。
    请你判：对不对？若你认为「必须同器」，请说明在那三条实测约束下**怎么**同器（要可执行）。
    ⚠ 并请说：`（3）不写生产库` 这条理由站得住吗，还是我在**为了干净而制造不可比**？

H2. **G3 我改了你原话的判据 —— 方向对不对？**（本轮最重要的一问）
    ⚠ 我的顾虑是**改过头**：token 口径会不会**过宽**（题面里**恰好**出现同一个数就被判泄漏，
    而那其实不是泄漏）？请给一个**同时挡住两边错**的形状：
    · 一边：数值型答案的判据**恒绿**（原话那条）；
    · 另一边：把「数值巧合」误判成泄漏 ⇒ 我会去改一条**没必要改**的题（而那个动作本身会污染 P3）。
    ⛔ 若你认为「按 token 归一」仍然错，请直接给我正确的谓词。

H3. **G6「阻塞理由派生」这个形状对吗？**
    还是你要求「阻塞理由必须**由人写死**、⛔ 不许自动变」（理由是：**派生**的阻塞理由可能因为
    某个我没想到的输入而**自己变空**，于是冻结位在没人注意时被判定为「齐了」）？
    ⚠ 我的现状是**双重保险**：派生函数只**报**缺什么，`is_frozen` 仍要**人**显式翻，
    且 harness 见到「函数说齐了而 is_frozen 仍是 false」会**主动报错**。请判这个形状够不够。

H4. **G7 的 dry 冒烟够不够？** ⚠ 我担心它只证「通路不崩」，不证「跑出来的是对的」——
    但真跑要等冻结。你有没有一条**冻结前**能做的、**更强**的检查？（⛔ 不许违反「冻结前不让模型见 P3」。）

H5. 请指出我这轮**没问到的**、会**静默偏掉门⑤**的自由度 —— ⛔ 不要重复你上一轮 Q6 已列过的 20 条，
    只列**因为「改成了直连 ollama」或「改成了 token 口径」而新出现/变形的**那些，每条配一个会变红的判据。
"""


def _key() -> str:
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
            return k
    return ""


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 2
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({
            "model": "deepseek-v4-flash",
            "messages": [{"role": "user", "content": Q}],
            "temperature": 0,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    rc = ch.get("reasoning_content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if len(c) < 300 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc4-round20-run-p3-shape-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第二十轮（run_p3.py 的落地形状）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round20_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 触发：用户 2026-10-08「继续推，然后完成LLM所有相关」。\n"
        "> ⚠ 本轮喂出去的事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。\n"
        "> ⚠ 关键：我**擅自改了上一轮顾问原话**的一条判据（G3）⇒ 本轮重点是请它裁方向。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
