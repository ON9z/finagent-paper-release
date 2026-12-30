# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十四轮）：MC-4 探针**实测出一个设计级现象** —— 训练增益在 NF4 上归零。

⛔ 触发（记忆规矩「决策更新五步流程」+「问 DeepSeek 是动作触发」）：
   探针实测给出一个**会改变设计/推荐**的结果（f16 上 Δ=+1，NF4 上 Δ=0 且**逐条相同**）
   ⇒ 它直接质疑 §5 第 0 步要问的那个等式 ⇒ 落地任何设计变更之前**必须**先问。
⚠ 事实**逐条标性质**（本轮当场实测 / 转述），⛔ 不混。
⛔ 只读 .env 的 key，只打印**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第二十四轮)：MC-4 探针**实测**出一个设计级现象。⛔ 别和稀泥；我某处想错了就直接说错在哪。

═══ 0. 事实，**逐条标了性质** ═══

【本轮当场实测】(命令/输出都在我手上，可复跑；数字唯一来源 = `logs/tmp/_mc4/probe_eval.json`)
F1. 探针 adapter 已训成（§6.6 Q4 逐字：32 条 / 8 每类 / r=8,alpha=16,seq=512,lr=2e-4,2 epoch）。
      实测：`adapter_model.safetensors` = 59,933,632 B · trainable 14,966,784 (0.4827%) ·
      4 个优化步 · loss 0.0001/0.0059/0.0001/0.0009。
F2. ⭐ 四臂评测（评测集 = 那 32 条训练实例；greedy；max_new_tokens=256；`SCORERS` 原样判分）。
      **臂名以「读回的表示」为准，⛔ 不以我起的名为准**（读回块 `arm_repr_measured`）：
      · `B_bf16`  底模 bf16              → 读回 `n_quant_layers=0`（全精度）      → **S=28/32**
      · `B_nf4`   底模 4-bit NF4         → 读回 `Linear4bit=252/uint8/bnb_quantized=True` → **S=25/32**
      · `T_bf16`  `merge(bf16 底模, Δ)`  → 读回 `n_quant_layers=0`（全精度）      → **S=29/32**
      · `T_nf4`   `merge(dequant_NF4 底模, Δ)` → 读回 `Linear4bit=252/uint8/True` → **S=25/32**
F3. ⭐⭐ **关键对照（逐条，不是计数巧合）**：
      · `T_nf4` 与 `B_nf4` 的 32 条通过/失败**逐条完全一致**（同样 7 条红：
        to_0003/0004/0006/0008 · cl_0006 · fo_0006/0007）⇒ **adapter 的 Δ 在 NF4 上 = 0**。
      · `T_bf16` vs `B_bf16`：**只有 1 条**由红转绿（`tr_to_0006`）、**0 条**转红 ⇒ **f16 增益 = +1 条**。
      · 量化负担：`S(B_bf16)−S(B_nf4)=3` · `S(T_bf16)−S(T_nf4)=4` ⇒ 交互项 **+1**。
F4. ⚠ peft 自己 warn（逐字）：`Merge lora module to 4-bit linear may get different generations due to rounding errors.`
F5. ⚠ 机制（我读源码，⛔ 未独立复核）：peft `tuners/lora/bnb.py:396-402` 先 `kwargs["bnb_quantized"]=False`，
      随后 `self.get_base_layer().weight = bnb.nn.Params4bit(w_data.to("cpu"), **kwargs).to(weight.device)`
      ⇒ `.to(device)` **惰性把合并后的权重重新量化回 NF4**。
F6. ⚠ 量级上限（**必须一起读**）：n=32 · **4 个优化步** · 单 seed · 底模 f16 已 28/32（**天花板效应**，只余 4 条余量）
      ⇒ 这是**信号不是测量**，⛔ 不足以单独改设计。

【转述】(⛔ 本轮未复现)
F7. §6.6 Q4 过门条件逐字（三选一）：① `adapter_model.safetensors` 存在且 >1 MB；② **f16 上 `S(M)−S(base) >= 1`**（≥32 题）；
      ③ `S(M_merge)−S(base_q4)` 与 `S(M_f16)−S(base_f16)` **差可观测**。⇒ 现状：①✅ ②✅（贴线 +1）③⛔未测。
F8. §5 第 0 步的三臂 + 核心问题逐字：三臂 = `S(base_q4)` · `S(M-merge)` · `S(M-f16)`；
      核心问题 = `S(M-merge) − S(base_q4)  ≟  S(M-f16) − S(base_f16)`。
F9. §3.5 甲/乙逐字：甲 = `merge(BF16 base, Δ)`（底模替换对照）；乙 = `merge(dequant_NF4(base), Δ)`（训练一致 merge）；
      R3=丙 ⇒ **两个都做**；并记 `dequant_NF4(base) − BF16 base` 当噪声尺。
F10. §3.2 L11（逐字大意）：训练增益可能被**再量化**吃掉。
F11. ⛔ `_q4` 两臂 / 条件③ 仍被「用户裁『不建 llama.cpp』」挡住，须用户点名才能跑（§7③）。

═══ 1. 请你只答这四问，⛔ 别和稀泥 ═══

G1.（这现象是真的吗）F3 的「NF4 上逐条相同、f16 上 +1」——请裁它是**真信号**还是**假象**，并**点名判据**。
    我脑子里有两个互相竞争的机制，请判哪个对（或都说不对）：
      (i) **「Δ 小于 NF4 的取整格」**：LoRA 的 Δ 本来就小（4 步、r=8），merge 进 4-bit 底模后被取整抹平 ⇒ 0 是**真**；
      (ii) **「合并路径有 bug」**：peft 那句 warn（F4）说明 4-bit merge 本来就是「may get different generations」
           ⇒ 我量到的 0 可能只是**这条特定实现路径的产物**，⛔ 不能推广成「量化会吃掉训练增益」。
    ⭐ 请给一个**便宜且能区分 (i) 与 (ii) 的实测**（我手上只有一张 8GB 4060 笔记本 + 本机 HF 缓存 + 无 llama.cpp）。

G2.（要不要改 §5 第 0 步）F8 那个等式，现在已知右边（f16）≈ +1、而 NF4 侧 = 0。
    请裁：§5 第 0 步**照原样跑**（等用户点名 llama.cpp 再补 `_q4`），还是**先加一条新臂**？
    若要加，请给**臂的定义**（例如「f16 底模 + **不 merge**、运行期直接挂 adapter」）。

G3.（服务侧分叉）**服务/服务格式**这件事现在有两路：
    (a) `merge` 进底模再量化（= 我现在的 `T_nf4`，F2）—— 实测训练增益 = 0；
    (b) f16 + 挂 adapter **不合并**（或 f16 合并、⛔ 不量化）—— 实测训练增益 = +1。
    ⭐ 请裁 MC-4 **该按哪一路**继续推，并说明：这算不算**改了 §3.5 甲的语义**（甲原来是「底模替换对照」，
      现在被我用成「f16 服务臂」）？如果要改语义，请给**新的臂名与定义**，⛔ 别让我自己起。

G4.（诚实的上限）在 F6 那个量级（n=32 / 4 步 / 单 seed / 天花板 28/32）下，
    ⭐ 什么**才够**支撑「训练增益被再量化吃掉」这句话？请给**可执行的最低实验**（会话数/样本数/重复数/判据），
    ⛔ 不要「多跑点」这种没有数字的要求。若你认为**在当前硬件 + 无 llama.cpp 约束下根本不够**，请直说。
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
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "temperature": 0}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d finish=%s" % (len(c), fin))
    if len(c) < 300 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc4-round24-probe-result-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第二十四轮（MC-4 探针实测结果：NF4 上训练增益归零）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round24_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 触发：探针实测出一个**会改变设计/推荐**的现象 ⇒ 落地前必经外部视角。\n"
        "> ⚠ 事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
