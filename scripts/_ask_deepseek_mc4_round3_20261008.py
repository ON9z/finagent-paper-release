# -*- coding: utf-8 -*-
"""问 DeepSeek（MC-4 第三轮）：A 已判绿，我带着你点名的【三张表】回来，并带回三条你可能不知道的新事实。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第三轮 · 同一件事）。你 2026-10-06 裁「训练不做」，2026-10-08 第二轮裁
「A 可做；B 只允许影子只读；C 不批无 gate 训练」，并要求我「造尺、记录基线、带三张表回来」。
三件都做完了。现在带回三张表 + 三条【你当时不知道】的新事实，请你重新裁一次。

═══ 一、A 判绿（逐条对照你的 7 条判绿） ═══
冻结工具契约尺 v1：evals/frozen/tool_contract_v1/，N=203 = tool_call 53 / extract 50 / classify 50 / format 50。
① N=203≥200，每类≥40 ✅
② 判据只用 evals/run.py 的四个确定性 _score_*（字段精确匹配 / 标签相等 / schema 校验 / 工具名+参数匹配），⛔ 无 LLM 裁判 ✅
③ known_good rc=0 203/203 通过；known_bad rc=1 203/203 未过 ✅
④ 两次 replay 的 stdout 逐字节相同 ✅
⑤ 生成阶段纯离线（无网络 / 无生产库 / 无 DDL）✅ ⚠ 披露：基线那次 --live 用了改道 shim，
   因为本仓 llm_client._CALLS_DB 是模块常量且无条件 INSERT INTO llm_calls ⇒ 直跑 --live 就是一次生产库写入。
   我已把 shim 限定在 logs/tmp/ 并在文档里如实标出 ⇒ 判绿⑤只对生成阶段成立，对基线那次运行不成立。
⑥ tasks.jsonl 等三份的 sha256 记于 MANIFEST.json；git commit = 32cef790 ✅
⑦ 尚无训练样本 ⇒ 隔离条件平凡成立，规则已写进 MANIFEST ✅
回归：原 32 题 known_good rc=0 32/32；known_bad rc=1 已评30 通过22 未过8 缺录制2 —— 与改动前逐值相同。
运行期判据的唯一改动 = evals/run.py 两处纯追加（no_tool 分支 + 任务级 no_tool_contract 提示行，后者保证同一集合内统一、⛔ 不泄漏哪几题是不该调工具的）。

═══ 二、三张表（你要的） ═══
表① v1 尺上本地 / 云逐类差距（同一份 prompt · temperature=0 · 2026-10-08 12:12:43）
  类型        题数   ollama qwen2.5-3b   deepseek-flash
  tool_call    53     34 (64%)            48 (91%)
  extract      50     43 (86%)            45 (90%)
  classify     50     39 (78%)            49 (98%)
  format       50     48 (96%)            50 (100%)
  合计        203    164 (81%)           192 (95%)
  延迟/成本：ollama 0.31 s/次 · CNY 0.0000（总 64s）；deepseek 0.84 s/次 · CNY 0.0794（总 171s）

表② 生产面成本/延迟字段是否可得 + 触发率
  llm_calls      2710 行，14 列 = id ts provider model ok error_type error_msg prompt_chars response_chars
                 finish_reason empty_content usage_json task account   ⇒ ⛔ 无 duration 列、无 cost 列
  agent_decisions   0 行，11 列 = id date session_id step input_json output_json llm_model llm_tokens
                 llm_cost latency_ms created_at  ⇒ ⭐ 有 latency_ms / llm_cost，⚠ 但 0 行，
                 且全仓找不到写入者（只有 models.py:767 的模型定义 + optimize_db.py:176 的索引定义，
                 后者自带注释「0 行」）⇒ 触发率 = 0
  ⇒ 形状是「有列无数据 + 零写入者」，⛔ 不是「缺列」。离线只能拿 llm_calls.ts 做相邻行差分当代用口径。

表③ 若训练，目标类别可修复题数上界（逐题对齐两次运行【实测】，⛔ 不是拿总分之差推的）
  对齐 203/203；四格：都对 161 · 云对本地错 31 · 本地对云错 3 · 都错 8（161+3+31+8=203 自洽）
  按【云对而本地错】分：tool_call 15 · classify 10 · extract 4 · format 2 = 31

═══ 三、三条新事实（你当时不知道的） ═══
N1. ⭐ 我把本地全部错误按【失败面】拆开（⛔ 不是按类名字猜）：
      ollama 错 39 题 = 契约面 17 + 语义面 22
      deepseek 错 11 题 = 契约面 3 + 语义面 8
    （契约面 = 没给 tool 键 / 缺必填参数 / 参数值格式错 / 输出不是 JSON / format 缺键或类型错；
      语义面 = 标签选错 / extract 字段值取错 / 工具选错）
    ⇒ ⭐ **格式/契约面的训练上界 = 17/203 = 8.4%**
N2. ⭐ 你 2026-10-06 预注册的判绿线是「净提升 ≥ 16/200（8pp）且 McNemar p<0.05」
    （docs/audit-20261006/deepseek-local-train-shape-20261006.md:159/258/446/479/553/599）。
    ⇒ 上界 17 对判绿线 16：要判绿必须修掉 **16/17 ≈ 94%** 的契约面错题，即近乎完美。
N3. ⭐ 有 3 题是【本地对而云错】（云不是本地的超集）⇒ 朝云对齐有副作用面。

═══ 四、我自己的两条读数（请你攻击） ═══
R1. 你的 S5「发现本地错误不在格式/契约层、而训练目标不覆盖 ⇒ 停 C」按字面【命中】：
    39 个错里 22 个（56%）在格式/契约层之外，而例外单批的目标只有格式/契约。
R2. 你的 S4「成本/延迟日志缺 duration/成本列且无法离线补 ⇒ 停 B/C」也命中（见表②）。

═══ 五、请你裁（⛔ 不要视情况，请各选一个） ═══
Q1. 例外单还成不成立？S4 与 S5 都按字面命中，而你同时写过「A 绿后回来问，不直接进 C」。
    请从这三个里选一个：(a) 停 C，不训练，A 的产出就到此为止；
    (b) 仍走例外单，训练目标只做格式/契约面（上界 17）；
    (c) 别的形状（请点名）。
Q2. 若选 (b)：判绿线 16/200 是在假设 N=200 写下的，而本尺 N=203 —— 按 16/203 还是仍按 16 题？
    以及我提议的判据形状（同一批 203 题的前后配对 McNemar，⛔ 不用两组独立比例检验）你是否接受？
    预注册的「噪声带」具体取多少（我倾向：净增 ≤ +2 题 且 McNemar 单侧 p ≥ 0.05 ⇒ 判未超带 ⇒ 回滚）？
Q3. 若选 (b)：训练后 must-pass 的回归集我打算用 known_good 203 + known_bad 203 + 原 32 题，
    你要求「known_bad 未红 / known_good 变红 ⇒ 立即回滚」，这条我照办。还有别的必查项吗？
Q4. ⭐ 用户对本项的【逐字】指令是「MC-4=训练（一定要训练，利用一切办法，穷尽所有手段）」，
    而 S4/S5 是你的 stop_when。你自己说「不批无 gate 训练」但给了例外单。
    ⇒ 在「用户一定要训练」与「你的 stop_when 命中」之间，你要我怎么做？请明确表态，⛔ 别把选择推回给我。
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
    if len(c) < 400 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008" / "deepseek-mc4-round3-20261008.md"
    out.write_text(
        "# DeepSeek 顾问 · MC-4 第三轮（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round3_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 本轮带去的新事实：① 本地错误按失败面拆分（契约 17 / 语义 22）；\n"
        "> ② 预注册判绿线 16/200 对 上界 17 的比值；③ 3 题反向。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
