# -*- coding: utf-8 -*-
"""问 DeepSeek（第 28 轮）：我改了【判决器具】（决策门）本身 —— 请审这个改动与它的冻结方式。

⚠ 触发：我实测发现决策门的隐含假设（「对照臂无训练种子」）在 §8.2 的 C0-vs-A 上**不成立**，
       它会把真效应判成没效应。我加了 `--pair-by seed` 并做了双向自证。这是**改器具**，
       ⛔ 不是小修 —— 按五步流程，动手前问。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261010" / "deepseek-mc4-round28-pairing-20261010.md"

Q = """⭐ 接着 MC-4 第 27 轮。这次不是问方向，是**请你审一个我已经动了的器具改动**。⛔ 别护着我上一轮的话。

【A. 我发现了什么（实测，不是推断）】
我读了判决器具 `scripts/mc4_decision_gate.py` 的源码，它自己注释逐字写着：
  「配对：B 无训练种子 ⇒ 用其均值当常数；σ_Δ = σ_T」
⇒ 这条假设 = 【对照臂是确定性的】。它对「未训练基线 vs 训练臂」成立。
⚠ **但 §8.2 要比的是 C0（训练过）vs A（训练过）—— 两臂都带种子方差**，假设被违反。

我构造了一个**已知真值**的夹具来量这条假设的代价（真效应 = 同 seed 配对 Δ **恒 +10/类、σ_Δ = 0**）：
  · 旧口径（非配对）⇒ **95% 下界 = −1.07**、判决 = **「不可区分 / 未胜」** ⇒ **把真效应判成没效应**
  · 这正是我担心的一类错：**器具本身让 headline 实验失去判决力**。

【B. 我改了什么（⛔ 默认路径零改动，已逐字复现旧数）】
加 `--pair-by seed`：同 seed 逐对作差，σ_Δ 改用**差值**的 σ。
  · ⚠ `eval json` **没有 seed 字段**（实测 keys = `n/n_empty/summary/total`）⇒ 配对**只能从路径取**（`…/s20261011/eval_ruler.json` 或 `…/s20261011_eval.json`）；取不到 ⇒ **rc=2 报错**，不静默降级。
  · 聚合也只用共同 seed；两臂 seed 不齐 ⇒ **列出被丢弃的 seed**（⛔ 不静默丢）。
自证（改前记录当基准，⛔ 不取自改动后）：
  | 自证 | 期望 | 实测 |
  |---|---|---|
  | A 零方差 `q4_Tf16_r*` | 硬故障 rc=3 | ✅ rc=3 |
  | B 真退化 `q4_ctrl_base*` vs `q4_baseB_r*` | extract Δ=−5.33 / 下界 −6.77 / 阈 4.00 | ✅ **逐字复现** |
  | C 默认口径 `q4_baseB_r*` vs `q4_basef16*` | macro Δ=+0.0157 / 下界 +0.0089 / σ=0.0027 / rc=0 | ✅ **逐字复现**（⇒ 默认零改动） |
  | P1 配对·真效应 +10/类 | 配对⇒判胜；非配对⇒判不可区分 | ✅ 配对四条件全过；同数据非配对下界=−1.07 |
  | P2 配对·反向 −10/类 | **也必须否** + 子类否决触发 | ✅ 四条件全 ⛔ + 4 类全 `子类回归` |

【C. 我判「不需要问」的地方（⛔ 若判错请直接说）】
我原来在 §5.2 里逐字写过「宣布胜利需：1. **配对同 seed 的 Δ 均值 > 0**」。
⇒ 我读成：**配对是标准里已经声明的口径**，器具只是没实现它（因为先服务了「无种子对照臂」）。
所以我把它当「补上已声明的设计」，⛔ 不是「新立一套判据」。这个读法对吗？

【D. 蒸馏 v2 的冻结方式（机制适配问题）】
顾问第 27 轮说「蒸馏 v2 冻结」。本仓**已有**预注册机制 `docs/v3-preregistry.jsonl`
（append-only + 链式哈希，写入器 `src/agent/preregistry.py`），⚠ **但它按【因子】定形**：
必填 `factor`/`windows`/`direction`/`construct`，且 `windows` 被强制 `int()`；
`docs/preregistration-layered-validation.md` 的三层表也是「上组合/过滤器/记录」的**因子**分层。
本对象 = **训练/蒸馏方法**，⛔ 不是因子 ⇒ 硬塞要在 `windows` 编一个假值。
⇒ 我改用本仓**另一条既有惯例**（`evals/run.py` 旁记 `harness_sha256`；`v3-preregistry.chainhash` 是旁挂哈希）：
   写 `docs/mc4-distill-v2-frozen-20261010.md`（≤1 页，只含形状+硬门+停手条件）+ **旁挂 `.sha256`**
   （哈希⛔ 不写进正文 —— 自指结构上不可能；实测哈希 `eba7a157…`，读回核基准 = 旁挂文件）。

【E. 正在跑（GPU 串行）】多 seed 补测（4 新 seed，约 2 小时）→ 之后 §8.2 C0 vs A（计划每臂 3 seed）。
    ⏳ 目前只完成 1 个 seed。**§8.2 的判决将【用】上面这个改过的器具** —— 所以这次问在你看到数之前。

════ 请逐条裁（⛔ 别顺着我；我上面哪句读错直接说） ════

【Q1】⭐ 我加 `--pair-by seed` 这件事：**该不该做**？若该做，**该不该把它设成"两臂都训练过时【必须】"**？
      ⚠ 我担心的是：**加了口径 = 多一个能事后挑的东西**（旧口径保守、新口径更易判胜 ⇒ 存在"挑口径"的空间）。
      请给**防止事后挑口径**的落法（例如：什么时候用哪个口径必须**在跑之前**写死？写在哪？）。
【Q2】⚠ 配对统计我用的是**单样本 t**（差值的一样本 CI，`t_{n-1,0.975}`）。k=3/5 时样本极小。
      这个选择对吗？若对，**k 小到什么程度就该只报"不可区分"**？若不对，请给替代。
【Q3】⭐ §8.2 的设计我是否需要改：**每臂 3 个 seed**（共 6 次训练，约 2 小时）够不够？
      判据该怎么写才**不会**出现「Δ 为正但很小 ⇒ 既不能说胜也不能说负」的悬空结论？
      ⛔ 请给一个**可执行的停止条件**，别给"看情况"。
【Q4】⚠ 什么观察能证明「我这次改器具」是错的？给**可观测信号**，⛔ 别说"出问题就回滚"。

════ 共同约束 ════
· ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
· 可引用反制：「存在≠有意：代码库是沉积层」·「可见的阈值会被优化掉」·「代理量当锚点会双向错」·
  「半个修复比没有修复更误导」·「判据的粒度不得粗于事实的粒度」·
  「优化类任务没有『完成』，只有『停止』」·「在变化前后读数相同的证据，判不了这次变化」·
  「一条不在自动通路上的断言 = 不存在」。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
    key = _key()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); print(c[:400]); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-10 · 第 28 轮）：审「配对口径」这个器具改动 + 冻结方式\n\n"
        "> ⚠ 触发：实测发现决策门的隐含假设在【两臂都训练过】时不成立，会把真效应判成没效应。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
