# -*- coding: utf-8 -*-
"""问 DeepSeek（第 30 轮）：Dolly 回放剂量的**落地形状** —— 用户要的 `--dolly-label-tok 1210` 我实测【做不到】。

⚠ 触发（动作触发，⛔ 不是"想起来才问"）：用户 2026-10-10 逐字「剂量加 `--dolly-label-tok 1210` 模式，
   按 token 预算选行重建并重新冻结」。我按**最小改动**（冻结的分层抽规则一字不改，只让行数 D 由预算反解）
   实现完，实测**结构上够不到目标** ⇒ 形状必须换，而**形状类错测试抓不到**。⇒ 动手前问。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261010" / "deepseek-mc4-round30-dose-shape-20261010.md"

Q = """⭐ MC-4，接第 29 轮（B 臂落地形状）。这轮**更窄**：只问一件 —— **"按 token 预算选行"这个剂量口径该长什么样**。

【A. 现状·一句话】§8.2 的 B 臂 = C0（330 行 / label_tok **6857**）逐字 + Dolly 回放。doc `:435/:455/:149`
    三处都写「~15% **tokens**」的通用/回放切片。用户先要「17 行」，再要「26 行（真 15% tokens）」，
    再（本轮）逐字要「加 `--dolly-label-tok 1210` 模式，**按 token 预算选行**重建并重新冻结」。
    ⚠ B/B0 两条臂的**读数至今为零**（`arms/B`、`arms/B0` 目录不存在）⇒ 看数前改口径，合法。

【B. 我实测到的四件事实（⛔ 全是当场量的，脚本 `logs/tmp/_mc4/_dose_curve.py`，输出可复跑）】

（1）**"行数 ⇒ token 占比"是不稳定映射，已三次实抽证明**。池 = Dolly 非 holdout 且不超 seq 的
    **12,228 行**（15,011 里丢 89 行超长）。池 label_tok/行 = **均值 75.2 · 中位 45 · p90 172 · max 891**
    ⇒ **重尾**。三次真抽：58 行→4135 tok（71.3/行）· 17 行→783（46.1/行）· 26 行→2049（**78.8/行**）。
    同一目标反推行数：按 26 行那次需 15.4 行、按 17 行那次需 26.2 行 ⇒ **差 1.7×**。

（2）⭐ **我按"最小改动"做的那个模式【结构上够不到目标】**。做法：**冻结的分层抽规则一字不改**
    （`per[c] = int(D * rows_c / N)` + 顶部补齐到 D，再对每类 `random.Random(seed).sample(...)`，
    最后 `picked[:D]`），只把 **行数 D 由预算反解**：扫 D=1..200，取 |Σlabel_tok − 1210| 最小。
    实测这条 **D ⇒ Σlabel_tok 曲线是【阶梯 + 非单调】的**：
      · 单步最大跳 **+454**（D=21→996，D=22→**1450**，一步**跳过整条 ±10% 带**）；
      · 200 个 D 里 **39 次** Σ 反而**变小**（因为每换一个 D 就是一次**全新抽样**，不是累加）；
      · **落在 1210±10%（1089–1331）内的 D：【一个都没有】**；最接近 D=21 → 996，**差 214（17.7%）**。
    ⇒ ⛔ 失败的不是我的扫法，是「**让行数变、抽出新样本**」这个形状**在原理上控制不了 token**。

（3）⭐ **第二件结构事实：按"行数占比"折算的 token 配额，对【长行类别】在算术上装不下**。
    池按类别（行数 / token 总量 / 均值 tok/行）：
      brainstorming 1762 / 137677 / 78 · classification 2134 / 77118 / **36** · closed_qa 1715 / 69361 / **40**
      · creative_writing 693 / 132561 / **191** · general_qa 2187 / 263749 / 121 · open_qa 3737 / 239057 / 64
    行数占比 vs token 占比差到 **2×**（classification：行 17.5% 但 token 只占 8.4%）。
    ⇒ creative_writing 的 token 配额 = 1210 × (693/12228) = **68.5 tok**，而它**单行均值就是 191**
    ⇒ **配额装不下哪怕一行**。（我试的"配额填"实现里，id 序那一版为它抓了**一行 399 tok**，
    占掉总预算的 **32%**。）

（4）**B0 对照的硬约束**（⛔ 改剂量时必须保住）：B0 = 同一批 prompt、response 在同类别内**环状移位 1**
    ⇒ B0 的 response **多重集与 B 逐字相同** ⇒ **label_tok 完全相等**（比"容差内匹配"强）。
    实测 58/17/26 三次都是 `B == B0`（如 26 行 = 2049 = 2049）。任何新选行规则都必须保住这条。

【C. 我试过的候选（⛔ 若全错请直接给第四条）】

· **C1 保冻结规则、D 反解** = 上面 (2)。**实测不可行**（±17.7% 是做不到的下限）。⛔ 我不打算用它。
· **C2 改成"按 token 配额分层填"**：把 1210 tok 按【行数占比】分给六类，类内按预注册顺序
  （id 序 或 seed 洗牌序）累加直到该类配额，得到 corpus。实测：**id 序 → 1164 tok（差 −46，3.8%）· 26 行**；
  **seed 洗牌序 → 791 tok（差 −419，32%）· 19 行**（洗牌序一撞到长行就提前停）。⚠ 但 (3) 说它的配额形状本身有问题。
· **C3 改成"按 token 质量占比分层填"**：配额 ∝ 各类别的 **token 总量占比**（brainstorming 15.0% ·
  classification 8.4% · closed_qa 7.5% · creative_writing 14.4% · general_qa 28.7% · open_qa 26.0%），
  类内同 C2。⚠ 我没有实测这一条。
· **C4 接受近似**：就取"最大不超过 1210 的那个 D"（= D=21 / 996 tok = C0 的 **14.5%**）。
  ⚠ 巧合：这个数恰好贴合 **"回放占 MC-4 部分的 15%"** 这一读法（15% × 6857 = **1029**）。

【D. 我自己的怀疑（请逐条裁或推翻）】

· **D1 目标数本身可能有两读**：doc 的 "~15% tokens" 是 ⒜ 占**总**混合语料 15% ⇒ 回放 = 1210
  （用户给的正是 1210）· 还是 ⒝ 占 **MC-4 部分** 15% ⇒ 回放 = **1029**？两读差 18%。
· **D2 "token 精确"未必是"更好"**：池重尾 ⇒ 在 ~1200 tok 这个**小**预算上，精确 = 让 1–2 行巨长的样本
  支配整个回放切片（C2 实测：1 行 399 tok = 预算的 32%）。⚠ 这看起来像"把剂量做准了、把**多样性**做没了"。
· **D3 会不会我把问题搞复杂了**：也许正解是**放弃"行数"这个旋钮**，直接把剂量定义成
  「一个**固定的、预注册的** 1210-token 切片」并让它**与类别分布无关**（例如全池按 id 序累加到 1210），
  只用一条规则、无配额、无扫描。

════ 请逐条裁（⛔ 别顺着我；宁可说"你问错了"）════

【Q1】**该用哪个形状？** 请点名 C1–C4 之一，或给第四条，并给**可执行判据**（⛔ 不要说"看情况"、
      ⛔ 不要"两种都行"）。判据请写成：给定池 + seed ⇒ 唯一的行集合。
【Q2】目标数：**1210 还是 1029**？判据 = 你按 doc 三处原文（`~15% tokens` / `~15% 通用指令回放` /
      `B（通用/回放切片 ~15%）`）判它相对**什么**取 15%。若你认为两读都不对，请给正确分母。
【Q3】D2 的反问：在 ~1200 tok 的小预算 + 重尾池下，**"token 精确"和"类别多样"哪个该优先**？
      若你选精确，请给一条**防"单行吃掉 1/3 预算"的上限**（并说它与"精确"冲突时怎么办）。
【Q4】这套改动要在**读数仍为零**时重新冻结计划并换旁挂哈希。请明说：**除了重新冻结，还必须同时改什么**
      （例如 doc 是否要标"行数口径已作废"、B0 配对断言要不要加一条、要不要把三次行数冻结写进 prior_freezes）？
【Q5】⚠ 什么观察能证明**"费这个劲把剂量做到 token 精确"这件事本身就是错的**？给**可观测信号**。

════ 共同约束 ════
· ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
· 可引用反制：「可见的阈值会被优化掉」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」·
  「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·
  「在变化前后读数相同的证据，判不了这次变化」·「一条不在自动通路上的断言 = 不存在」·
  「照你看见过的那一次失败造的守卫，只在那个方向上有效」·「先读它自己声明的规矩，再下断言」。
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
        "# DeepSeek 咨询（2026-10-10 · 第 30 轮）：Dolly 回放剂量的落地形状（`--dolly-label-tok 1210` 实测做不到）\n\n"
        "> ⚠ 触发：用户逐字要「剂量加 `--dolly-label-tok 1210` 模式，按 token 预算选行重建并重新冻结」；\n"
        "> 我按最小改动实现后**实测结构上够不到目标**（曲线阶梯+非单调，±10% 带内**无解**）⇒ 形状必须换 ⇒ 动手前问。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
