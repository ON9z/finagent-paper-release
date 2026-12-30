# -*- coding: utf-8 -*-
"""问 DeepSeek（第十一轮 · **窄问**）：把**依赖图**喂回去 —— 第十轮 Q2=(c) 会打断一个活着的消费者。

为什么必须问（[[work-style-facts-fed-to-outsider-need-selfcheck]] 的**第二次**同形状）：
第十轮我告诉它「`transformers 5.15.1` 已装、训练栈全缺」，但**没给依赖图**
⇒ 它裁 (c)「把 transformers 降到 4.46.3」。
⚠ 而本仓 **`sentence-transformers 6.0.0` 已装且已接线**（`src/agent/memory.py:105/134`），
它的元数据要求逐字 `transformers<6.0.0,>=5.0.0` ⇒ ⛔ 降级会打断**记忆/向量嵌入子系统**（活着的生产件）。
⚠ 且我跑 `pip install --dry-run --report`（只解析、不装）⇒ `peft 0.21.2` **能零改动**配 `transformers 5.15.1`
⇒ 它 Q2 的**前提句被解析器证伪**。
⇒ ⛔ 不许把一条**建立在我漏报的事实上**的处方直接写进例外单（与 round10 触发原因同一形状）。

⛔ 只重裁 Q2（安装/版本/位置）。Q1（判据）/Q3（数据）/Q4（轮次）不问、不改。
⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十一轮 · **窄问**：把**依赖图**喂回去 —— 你第十轮的 Q2=(c) 会打断一个【活着的消费者】。
⛔ 本轮**只**重裁 Q2（安装集 / 版本 / 装在哪）。Q1（判据）/Q3（数据）/Q4（轮次）不问、不改。）

═══ 先认错：我上一轮**没给你依赖图**（我的失误 —— 与 round10 触发的同形状）═══
第十轮我告诉你：`transformers 5.15.1` 已装；`peft/accelerate/bitsandbytes/datasets/trl` 全缺。
你据此裁 Q2=(c)：「**先把 transformers 降级到 4.46.3**」，配 peft==0.13.2 / accelerate==1.1.1 /
bitsandbytes>=0.45.0,<0.46 / datasets==3.1.0。
⚠ 我**漏报了一条事实**，现在补上（⛔ 全是实测/元数据逐字，非我估计）：

  ⭐ **`sentence-transformers 6.0.0` 是【已安装且已接线】的**。
     它的元数据 `Requires-Dist` 逐字：`transformers<6.0.0,>=5.0.0`。
     消费者 = `src/agent/memory.py:105`（`import sentence_transformers`）· `:134`
     （`from sentence_transformers import SentenceTransformer`）—— 即**记忆 / 向量嵌入子系统**。
     ⚠ 且它是本仓**登记在案的网络出口**：`tests/test_tick_path_network_registry.py:403` 逐字
     「加载型出口（`SentenceTransformer`）**允许，但必须被 `HF_HUB_OFFLINE` 兜着**」。
  ⇒ ⛔ 降到 4.46.3 **直接违反**它的约束 ⇒ 要么打断这个活着的消费者，要么让 pip 强制降 sentence-transformers。

═══ 第二条：一条**实测**（⛔ 不是我的意见，是解析器的输出）═══
我跑了 **`pip install --dry-run --report`**（⚠ 只解析依赖、**不下载安装、不改任何文件**）：
  `python -m pip install --dry-run --report <f> peft accelerate bitsandbytes datasets`
  ⇒ 逐字 `Would install` 行：
  `accelerate-1.15.0 bitsandbytes-0.50.2 datasets-5.1.0 dill-0.4.1 huggingface_hub-1.33.0
   multiprocess-0.70.19 peft-0.21.2 xxhash-4.0.1`
  ⇒ ⭐ **`transformers` 不在 would-install 里；也【没有任何 would-uninstall】**
  ⇒ ⭐ **即：`peft 0.21.2` 可直接配 `transformers 5.15.1`，零改动、零冲突。**
  ⚠ 这**证伪**了你 Q2 的前提句「当前 `peft` 直接配 5.15.1 的兼容风险高，不该赌」
  —— 解析器说 peft **0.21.2** 就是为 transformers 5.x 造的。
  ⚠ 附带事实：解析会把 `huggingface_hub 1.28.0 → 1.33.0`
  （sentence-transformers 允许 `<2.0.0,>=1.3.0` ⇒ 1.33.0 ✓）。

═══ 第三条：环境是**共享**的 ═══
`src.web_server` **正在跑**（常驻进程）。本机只有**一个** Python 环境
（`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/`）。
⇒ 我**不愿意**往这个共享环境里装训练栈（⚠ 即使只是新增包）。
⇒ 我拟：`python -m venv --system-site-packages <dir>` —— 新装的 4 个包落进 venv，
  `torch` / `transformers` / `sentence-transformers` 仍从父环境取 ⇒ **⛔ 父环境零改动**。

═══ 请你裁（⛔ 各选一个，不要视情况）═══
Q1. 综合上面三条，`transformers` 到底动不动？
    ⇒ (a) ⛔ **不动**（你 Q2 的前提已被解析器证伪；装完 4 个包后 transformers 仍是 5.15.1）
    ⇒ (b) **仍要降** ⇒ ⚠ 请说明：`sentence-transformers 6.0.0`（要求 `>=5.0.0`）怎么办？
        你是要我**把记忆/嵌入子系统一并降级或停用**吗？（⚠ 那是活着的生产件、且是登记在案的网络出口）
    ⇒ (c) 别的（写明）。
Q2. 训练栈放 **venv** 还是**直接装主环境**？
    ⇒ (a) **venv**（`--system-site-packages`；父环境零改动）—— 我拟这个
    ⇒ (b) 直接装进主环境（⚠ 请说明为什么共享 env 可接受）
    ⇒ (c) 别的（⚠ 若你选 (b)，请回答：`src.web_server` 正在跑，为什么不怕）
Q3. ⚠ **解析成功 ≠ 运行期兼容**。在**下载 6 GB 权重之前**，请给**最小运行期自证序列**
    （要能照抄的具体 import / 构造步骤），证明 `peft + bitsandbytes + transformers(+torch)` 三者真能协同。
Q4. ⚠ **版本冲突**：你第十轮写 `bitsandbytes>=0.45.0,<0.46`；而**解析器要装 `bitsandbytes 0.50.2`**。
    谁赢？⇒ (a) `0.50.2`（解析器为准）· (b) 钉回 `0.45.x`（说明为什么值得钉）· (c) 别的。
Q5. 既然 `transformers` 大概率**不动**（Q1=(a)），你第十轮的 **Q1=(b) QLoRA 处方**要不要改？
    （⚠ 你当时以为我会降 transformers；现在那条前提没了。）
    ⇒ (a) 不改（QLoRA 处方与 transformers 版本无关）· (b) 改（写明改哪几条）· (c) 别的。

⛔ 别写「视情况」。⛔ 不知道的写「不知道」并说差什么。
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
           / "deepseek-mc4-round11-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十一轮（窄问：把**依赖图**喂回去，只重裁 Q2）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round11_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 为什么要问：第十轮 Q2=(c)「把 transformers 降到 4.46.3」**建立在我漏报的依赖图上** ——\n"
        "> 本仓 `sentence-transformers 6.0.0` **已装且已接线**（`src/agent/memory.py:105/134`，\n"
        "> 记忆/向量嵌入子系统，登记在案的网络出口），其元数据逐字 `transformers<6.0.0,>=5.0.0`\n"
        "> ⇒ 降级会打断一个**活着的生产件**。\n"
        "> ⚠ 且 `pip install --dry-run --report` 实测：`peft 0.21.2` 可**零改动**配 `transformers 5.15.1`\n"
        "> ⇒ 第十轮 Q2 的**前提句被解析器证伪**。\n"
        "> ⛔ 本轮**只**重裁 Q2（安装集/版本/位置）；Q1/Q3/Q4 不问、不改。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
