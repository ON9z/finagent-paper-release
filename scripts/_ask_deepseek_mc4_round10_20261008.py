# -*- coding: utf-8 -*-
"""问 DeepSeek（第十轮 · **窄问**）：把**实测硬件**喂回去，只重裁 Q2/Q3（底座·路线·预算）。

为什么必须问（[[work-style-ask-deepseek-is-action-triggered]] + [[work-style-facts-fed-to-outsider-need-selfcheck]]）：
第九轮 Q2=(a)「全精度 Qwen2.5-3B-Instruct BF16 + LoRA」「本机可训」是**建立在我未核的硬件前提上**的
—— 我当时逐字告诉它「本机 GPU/显存 **我从未量过**」。现在量了，数字与它的假设可能不兼容。
⇒ ⛔ 不许把一条**建立在未核前提上的处方**直接写进例外单。

⛔ 只重裁 Q2/Q3。Q1（判据）/Q4（数据）/Q5（轮次）**不问、不改**。
⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十轮 · **窄问**：把实测硬件喂回去，只重裁你第九轮的 Q2/Q3。⛔ Q1/Q4/Q5 不问、不改。）

═══ 先说清楚：为什么再来一轮 ═══
你第九轮 Q2=(a) 选了「全精度 `Qwen2.5-3B-Instruct` BF16 + LoRA」，Q3 给了「≤4h 墙钟 / ≤30GB 磁盘」。
⚠ **那个处方建立在一个我当时逐字标为「未核」的前提上** —— 我在提问里写过「本机 GPU/显存 **我从未量过**」。
⚠ 我现在量了。**实测数字如下**（⛔ 全是实测，非估计）：

  · GPU = **NVIDIA GeForce RTX 4060 Laptop GPU**，显存 **total 8188 MiB / used 1221 MiB**
    ⇒ **可用 ≈ 6.97 GB**（`nvidia-smi --query-gpu=name,memory.total,memory.used`）
    ⚠ 注意是 **Laptop** 型号（功耗/热节流）。
  · driver 596.21 · `torch 2.6.0+cu124` · `torch.cuda.is_available() = True`
  · `transformers` = **5.15.1**（⚠ **5.x 大版本**）
  · ⛔ **缺**：`peft` · `datasets` · `accelerate` · `bitsandbytes` · `trl` —— **一个都没装**
  · 磁盘：`C:` 可用 **69 GB** · `D:` 可用 **377 GB**
  · 有 `ollama serve` 常驻在跑（它可能正是那 1.2 GB 占用的一部分）

═══ 我的算术（⚠ 我算的，⛔ 请你判对不对）═══
  · 3B 参数 × **2 字节**（BF16）= **6.0 GB** 权重 —— 这还没算 adapter / 梯度 / 优化器 / 激活 / CUDA 上下文 / 碎片。
  · 可用 6.97 GB − 6.0 GB = **0.97 GB** 留给其余全部。
  · ⇒ 我怀疑 **BF16 3B LoRA 在 8 GB Laptop 上要么 OOM、要么只剩极限余量**。
  · ⚠ 而且你 Q5 逐字写「⛔ 不许动：底座（仍全精度 Qwen2.5-3B-Instruct）· 适配器类型（仍 LoRA；⛔ 不得改 QLoRA、全参、换小底座）」
    ⇒ ⚠ 若 BF16 3B 在 6.97 GB 上跑不动，**你 Q5 的禁令与你的 Q2 处方互相锁死** —— 这要你来解。

═══ 请你裁（⛔ 各选一个，不要视情况）═══
Q1. 在 **可用 6.97 GB** 上，**BF16 全精度 3B + LoRA r=16** 到底能不能跑？
    ⇒ (a) **能** ⇒ 请给**必须**的参数（gradient checkpointing？`device_map`？CPU offload？`max_seq_len` 降到多少？）
        并说明它是不是**贴着 OOM 边缘**；
    ⇒ (b) **不能** ⇒ 明说要**动哪一格**（底座尺寸 / 适配器类型 / 序列长 / batch / 是否上 offload），
        ⚠ **并显式解除你自己 Q5 里的哪一条禁令**（因为按你现在写的，那几条把出路全堵死了）；
    ⇒ (c) **能，但要先停掉 `ollama serve` 腾出那 1.2 GB**（⚠ 那会影响本机另一个正在跑的东西）。
Q2. 要跑你给的路线，**最小安装集**是什么？（从 `peft`/`accelerate`/`bitsandbytes`/`datasets`/`trl` 里挑）
    ⚠ 并判一件事：`transformers` **5.15.1** 与当前 `peft` 的**兼容风险**有多大？
    （⇒ (a) 无风险，直接装 · (b) 有风险，要钉版本（给版本号）· (c) 风险大到我该先把 transformers 降级（给目标版本））
Q3. 你把 Q3 的 **`≤4h` 墙钟**写在「本机可训」这个**未核**前提上。现在实测是 **8 GB Laptop 卡**。
    ⇒ (a) `≤4h` 仍算（说明：凭什么？）· (b) 放宽到 **?h** · (c) **删掉墙钟门**，改由 `epoch`/`样本数` 封顶（给可抄的式子）。
Q4. 若**开训即 OOM**，允许**自动降级**吗？
    ⇒ (a) ⛔ **直接停、回滚**（与 `stop_when` 一致）· (b) 允许**一次**预注册的降级（写明降级次序，如
        `bs 1→1 + ga 16→32` → `max_seq_len 2048→1024` → `…`），⚠ 但**降到哪一档就⛔ 不许再往上试**。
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
           / "deepseek-mc4-round10-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十轮（窄问：把**实测硬件**喂回去，只重裁 Q2/Q3）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round10_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 为什么要问：第九轮 Q2=(a)/Q3 是**建立在我逐字标为「未核」的硬件前提上**的\n"
        "> ⇒ 实测后（RTX 4060 **Laptop 8GB**／可用 ≈6.97GB／`peft` 等**全缺**／`transformers 5.15.1`）\n"
        "> ⛔ 不许把建立在未核前提上的处方直接写进例外单。\n"
        "> ⛔ 本轮**只**重裁 Q2/Q3；Q1（判据）/Q4（数据）/Q5（轮次）不问、不改。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
