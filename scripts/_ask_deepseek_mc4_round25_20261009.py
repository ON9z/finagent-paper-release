# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十五轮）：MC-4 **权重层审计 + 剂量–响应**已跑完，落成设计变更前的外部复核。

⛔ 触发（记忆规矩「决策更新五步流程」+「问 DeepSeek 是动作触发」）：
   本轮实测把顾问第 24 轮 G1 的**三分支**裁死了（命中 ③），并把 (i) 的**机制**量化了
   ⇒ 这是「更新裁决 / 设计」类，落地前**必须**过外部视角。
⚠ 事实**逐条标性质**（本轮当场实测 / 转述），⛔ 不混；⚠ 本轮我**自己**踩了两个口径错，也一并喂进去。
⛔ 只读 .env 的 key，只打印**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第二十五轮）：MC-4 的**权重层审计**与**剂量–响应**跑完了。⛔ 别和稀泥；我哪儿想错了直接说。

═══ 0. 事实，**逐条标了性质** ═══

【本轮当场实测】(产物在仓里，可复跑；数字唯一来源 = 那两个 json)
F1. 七臂得分（同一 32 题**训练集**；greedy；max_new_tokens=256）。
    臂名/定义**逐字**取自产物 `arm_definition` 字段，⛔ 不是我起的：
      `B_bf16`(BF16 底模,无 adapter,上限参照)=28 · `R_bf16`(BF16 底模+运行期 Δ,不 merge)=31
      `M_bf16`(merge(BF16 base,Δ))=29 · `B_nf4`(NF4 底模,无 adapter)=25
      `R_nf4`(NF4 底模+运行期 Δ,不 merge)=31 · `M_dqnf4_fp16`(merge(dequant_NF4,Δ),保持 bf16)=31
      `M_nf4`(merge(dequant_NF4,Δ),再 requant 回 NF4)=25
F2. 六个 Δ（逐字字段）：`delta_train_f16=1` · `delta_runtime_f16=3` · `delta_quant_burden_B=3`
      · `delta_runtime_nf4=6` · `delta_merge_requant_nf4=0` · `delta_dequantbase_merge_bf16=3`；`cond2_pass=true`。
      ⚠ 注意 `delta_runtime_nf4=6` **大于** `delta_runtime_f16=3` —— 我**不**拿它做因果推断（见 F8）。
F3. ⭐ **权重审计**（252/252 层，分母 = LoRA 层数 252，skip=0；脚本内三条下界断言全过）：
      · 我**忠实复刻**了 G1 伪码（`W=dequantize_4bit(Wq,qs)` → `Δ=scaling*(B@A)` → `quantize_4bit(W+Δ,...)`，
        全程**无 bf16 降位**；因为 W 是 bf16、Δ 是 fp32 ⇒ 自动提升 fp32）。
      · **复刻 == peft `merge_and_unload()` 的落盘**：packed 指纹 **252/252** 相同，
        **且 `absmax`（尺度码）指纹也 252/252 相同**（独立探针另证：我的 absmax 码 vs peft 的 **0/8192 不同**）。
      · `Qm.packed == B_nf4` 只在 **232/252** 层成立 ⇒ 另 **20 层**的 NF4 data code **真的变了**。
      · `M_nf4 != B_nf4` 也在**同样那 20 层**。
      · 那 20 层 = **`gate_proj`×10 + `up_proj`×10**（= layers 1–9 各 2 个 + layer 34/35 各 1 个）。
F4. code 变化比例（NF4 code byte）：逐层**平权均值** 0.00318 · **元素加权池化** 0.00651198 ·
      **单层最大** 0.284545（layer 1 `gate_proj`）· **逐层 ≥1% 的层数 = 10**。
F5. 反量化逐元素差异比例（两侧**强制同一 bf16** 后比）：code 相同的 232 层 =
      平权 **0.105305** / 池化 **0.059398**；code 不同的 20 层 = 0.252155（两口径同值）；
      全 252 层 = 平权 0.11696 / 池化 0.090723。
F6. ⭐ **剂量–响应**（把 Δ 乘标量 α 后重新量化，数 code 变了几层）：
      探针自校准：`quantize(W)` 往返重现底模 code 的层数 = **248/252** ⇒ **4 层**在 α=0 就有变化。
      **逐层减掉它自己的 α=0 基线**后：
        α=0 → 0 层 / 0.000000 ；α=0.25 → 14 层 / 0.000307 ；α=0.5 → 16 层 / 0.001053 ；
        **α=1（= 真实 Δ）→ 20 层 / 0.003131** ；α=2 → 21 层 / 0.007111 ；
        α=4 → 27 层 / 0.012170 ；α=8 → 113 层 / 0.017134。
      ⇒ ⭐ **139/252 层，Δ 放大到 8 倍都一个 code 都不变**；⛔ 但 20 层在 α=1 就变。
F7. 「为什么是这 20 层」我量到的**部分**解释 + **未测的残余**：
      · 这 20 层的 `|Δ|/|W|` 中位 **2.03e-3**、范围 **[1.037e-3, 1.434e-2]**；全 252 层中位 **1.177e-3**。
        ⚠ 20 层的**最小值 ≈ 全模型中位** ⇒ 量级**不能干净分开**两组。
      · ⛔ **「宽矩阵更容易变」这个混淆被排除**：`down_proj` 与 `gate/up_proj` **同元素数**，却 **0/36 层变化**，
        且 `down_proj` 的 `|Δ|` 中位**最小**（1.03e-05）。
      · ⚠ **残余**：layer 9 的 `gate_proj` 在 `|Δ|/|W| = 1.037e-3`（≈ 全模型中位）**仍然变了**
        ⇒ 剩下的是「元素相对 per-block 格边界的落位」。**⛔ 本条我未测。**
F8. ⚠⚠ **我本轮自己犯了两个口径错，都已被修**（喂进来是因为它们影响上面哪些数可信）：
      (a) **dtype 口径**：`dequantize_4bit` 的输出精度取自 `quant_state.dtype`；peft 从 **fp32** 再量化
          ⇒ `M_nf4` 的 dtype=**fp32**、`B_nf4` 的=**bf16** ⇒ ⛔ 直接对减 = 比「fp32 值 vs bf16 值」= **0.8929**。
          我一度把它读成「权重被改掉 89%」。强制同 bf16 后才是 F5 那些数。
      (b) **加权口径**：同一 232 层，逐层**平权** 0.105305 vs **元素加权池化** 0.059398（差 1.8×）。
          ⛔ 不是测量误差（独立探针已证两侧逐层相等）⇒ 只是**加权**；大 MLP 层元素多而比例低 ⇒ 平权偏高。
      (c) 我一度拿 `snap_err = |W − dequant(quantize(W))|` 当「到格距离」—— 而 W **恰好落在格点上**
          ⇒ 那量**恒为 0**、比值未定义（真跑出 `ZeroDivisionError`）⇒ 已改成 F6 那条剂量–响应。

【转述】(⛔ 本轮未复现)
F9. 你第 24 轮 G4 逐字：n=32 / 4 优化步 / 单 seed / 底模 f16 已 28/32（天花板）⇒「最多是**现象提示**」；
      最低实验 = ≥3 个独立 seed、训到 f16 held-out 增益 ≥10pp、**held-out** 每 seed ≥512 条
      （5pp ⇒ ≥2048；~3pp ⇒ ≥3000+）、底模准确率须在 50–80%、**6 条 CI 判据**；
      **判据⑤** = 「权重审计：`Q_nf4(W_deq+Δ)` 相对 `B_nf4` 的 **NF4 code 改变比例 <1%**」。
F10. 你第 24 轮 G2/G3 逐字：「**先加 `R_nf4` 再跑 §5。不要等 `_q4` / llama.cpp。**」；
      「**MC-4 不应现在就按 (a) 继续当唯一路线**」；`M_bf16` 是「底模替换对照」**⛔ 不是服务臂**。
F11. ⛔ `_q4` 双臂与 §7③ 过门条件**仍须用户点名 llama.cpp**（用户早先裁过「不建 llama.cpp，诊断臂砍掉」）。
F12. 同件产物 `kind` 字段逐字：「**训练集拟合门禁（⚠ 评测集 = 训练集，N=32；⛔ 这不是泛化）**」。

═══ 1. 请你只答这五问，⛔ 别和稀泥 ═══

G1.（我的判决对不对）我据此裁：**分支 (ii)「merge 路径没按预期落权重」被否证**
    （因为复刻与落盘 **packed + absmax 双 252/252 一致**）；**分支 (i) 逐字被否**
    （因为 `Qm.packed == B_nf4` 只有 232/252，20 层 code 真的变了）；**命中分支 ③**
    （`Qm == M_nf4 != B_nf4` 而同分 ⇒ 权重变了、输出不敏感）。
    ⭐ 请判：这三条**各自**的推理有没有越界？特别是「双 252/252 一致」够不够否证 (ii)？
    以及 ③ 里那句「**同分**」我只在 **n=32** 上量过 —— 它够不够支撑「评测/输出不敏感」这个措辞？

G2.（机制）F6 的剂量–响应，我读成：**「Δ 小于取整格」作为全模型断言不成立，作为逐层现象在 139/252 层上成立**。
    ⭐ 请判这个读法对不对。以及：**用标量 α 放缩 Δ** 算不算合法探针？（我担心它同时放大所有层、所有元素
    ⇒ 可能只是「整体平移」，⛔ 不能代替逐元素证明。）若不算，请给**能在 8GB 4060 上跑**的正确做法。

G3.（配方要口径）**判据⑤「NF4 code 改变比例 <1%」**，实测两个读法**相反**：
    全模型**池化** = **0.651%**（<1%，过）；**逐层** = **10 层 ≥1%**、最坏单层 **28.45%**（不过）。
    ⭐ 请裁这条判据**该用哪个口径**，并把口径**写成判据的逐字形式**（我要照抄进文档，⛔ 不想自己挑一个好看的）。

G4.（残余）F7 那个残余 ——「元素相对 per-block 格边界的落位」—— 请给一个**便宜且能定性**的测法，
    判据要能回答「这 20 层为什么变、其余 232 层为什么不」，⛔ 而不是再报一个比例。

G5.（下一步的**诚实**答案）在 8GB 4060 + 无 llama.cpp 的约束下：
    ⛔ 我够不到你 G4 那 6 条判据（3 seed × held-out ≥512–3000）。
    ⭐ 请裁：(a) 就这么**明说够不到**并停在这（现象提示 + 权重层实测），还是
       (b) 有一条**当前硬件够得到、且真的朝那 6 条判据推进**的最小动作？若有，请给**具体形状 + 判据**；
       若你认为 (a) 才对，请直说 —— ⛔ 我不要「多跑点」这种没有数字的要求，也⛔ 不要「先做点别的」这种绕。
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
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261009"
           / "deepseek-mc4-round25-weight-audit-20261009.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "# DeepSeek 顾问 · 第二十五轮（MC-4 权重层审计 + 剂量–响应）（2026-10-09）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round25_20261009.py`（⛔ 未含任何凭据）。\n"
        "> 触发：本轮实测把第 24 轮的三分支**裁死**（命中 ③）⇒ 落成设计变更前必经外部视角。\n"
        "> ⚠ 事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混；⚠ 我本轮犯的两个口径错也在 F8。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
