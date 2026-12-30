# -*- coding: utf-8 -*-
"""问 DeepSeek：L2「格式层下沉」该下沉到哪、以及它与「先做规则层校验/重试」的先后顺序。

⚠ 只读 .env 里的键；⛔ 永不打印其值。⚠ max_tokens 给足（本仓 #163）。⛔ 空响应不落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-a129-l2-route-20260928.md"

Q = """请只回结论与要点，不要长篇推理。

【背景：一个单人 A 股量化系统】
1. 本机已部署一个本地小模型：qwen2.5-3b-instruct（3.4B，q4_k_m 量化，2.1GB），服务在跑。
2. 它已被评过（32 题三元组）：本地 72% vs 云端 deepseek-flash 97%（且题目里有 3 条已归因为出题/prompt 问题）。
   分能力：format 5/6 通过、tool_call 7/10 通过、classify 5/8、extract 6/8。
3. 一份设计文档里写着唯一「活的待办」：【L2 的格式层下沉】的路由代码还没写
   —— 即：把「格式/JSON/工具路由/摘要/草稿抽取」这类**格式层**调用，从云端 deepseek 改走本地小模型；
   语义层（因子语义、未来函数识别、批评、参数决策、最终接受/拒绝）继续留在云端。这一步还没做。
4. 两个候选目标：(A) 下沉到本地 3B（72% 准确率，零 API 费用）；
   (B) 下沉到云端 qwen-turbo（系统里已有 6 个调用点走这档，仍要付费）。
   这两条被认定为「同一个决定的两个选项」。
5. 另有外部先前给的判据（逐字）：「qwen 可接受 = 格式/JSON/工具路由/摘要/草稿抽取；
   不可接受 = 因子语义/未来函数识别/批评/参数决策/最终接受拒绝」。
6. ⚠ 用户最新的方向是：**先把「规则层的降级/校验/重试」做出来**
   —— 理由是那一层「零训练成本、不需要 GPU、可立即做」，而且它是「反馈可验证」那条路的前提
   （没有规则验证器就没有反馈，也就没有标签，也就没有可训练的东西）。
   ⚠ 用户同时把「训练议题」暂时裁掉了。
7. 系统现状：因子挖掘是唯一活着的 alpha 杠杆，但首跑 3 个因子 t = -0.16 / -0.44 / +0.96（阈值 2），
   假设库 17 行 100% 被拒；最近一次评估器对照显示评估器本身没坏（正控一度 |t|>=2 且复现历史记录）。

【请判三件】
(1) 这个「格式层下沉」现在该做吗？还是应当排在第 6 条（规则层校验/重试）之后？给一个可执行的排序判据，
    ⛔ 不要只说「都重要」。
(2) 如果做，选 (A) 本地 3B 还是 (B) 云端 qwen-turbo？请给判据（尤其：72% 与 97% 的差距落在哪些维度
    才是可接受的？「格式层」本身有多大概率被 72% 拖累，而它的失败是否可被规则层兜住？）
(3) 下沉带来的【输出质量变更】应当用什么**可复跑的量**去守住（⛔ 不是「跑完看看」）？
    并指出这个决定里【最容易被忽略的隐藏代价】。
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
    if not c or fin == "length":
        print("⛔ 空响应 / 被截断 ⇒ 不落盘")
        print(rc[-800:] if rc else "")
        return 2

    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-28 晚）：`A129` —— L2 格式层下沉【去哪】＋【与规则层校验的先后】\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户 2026-09-28 授权：「**有什么问题、设计等问题，问 deep seek**」。\n"
        "> ⚠ 本条的性质：`A129` 是**决策页上挂了 6 天、账本里没有条目**的那个「活的待办」\n"
        "> （⭐ 即：**决策页不会每轮被读，账本才会**）⇒ 本次一并把它接进帐本可查的记录里。\n"
        "> ⚠ 本轮**只登记方案与判据，⛔ 未动任何代码**（下沉 = 输出质量变更，需用户点头）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
