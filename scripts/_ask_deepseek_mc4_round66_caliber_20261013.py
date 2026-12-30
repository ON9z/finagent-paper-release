# -*- coding: utf-8 -*-
"""问 DeepSeek（第 66 轮）：MC-4 **两套互相冲突的冻结判决口径** ⇒ 有没有假阴性 + r64-vs-r16 怎么判。

⚠ 触发（动作触发，⛔ 不是想起来才问）：我即将对 r64-vs-r16（4-seed *pilot*）出判决，而它
   **无预注册**；同时发现本仓两套冻结口径**方向相反**（gate 禁用 `max(2σ,1.5)`；放大线就靠它）。
   ⇒ 口径/设计边界，动手前问（用户长设「利用一切手段进行研究·我全部同意·无需询问」）。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261013" / "deepseek-mc4-round66-caliber-20261013.md"

Q = """⭐ MC-4 第 66 轮。只问一件：**本仓存在【两套互相冲突的冻结判决口径】，其中一方更严 ⇒ 有没有已经/将要产生【假阴性】；以及 r64-vs-r16 这一对（无预注册·4-seed）该怎么判。**

【A. 两套口径（我逐字从盘上读的）】
· §8.2 混配比线：`docs/mc4-analysis-plan-20261010.json` 与 `...-BB0-...json` + 官方门 `scripts/mc4_decision_gate.py`。
  口径 = `paired_t_ci`：**胜 ⟺ 95% 下界 L > δ_min(=0.015)**；三值 胜/负/不可区分；
  ⭐ 门 `:502` **k<5 ⇒ 胜降为「不可区分」**（顾问 Q2：k≤4 只算 pilot）。
  ⚠ 门 `:465/468` **逐字**把 `max(2σ,δ_min)` 标为「**仅作诊断显示，⛔ 不参与判决**」。出处 = 顾问第 28 轮。
· 蒸馏放大线：`docs/mc4-distill-v2-scale71-prereg-20261012.md` §3 + `docs/audit-20261012/deepseek-mc4-round54-scaleup-20261012.md:16`
  **逐字**「**本线 WIN 口径 = 4 seed 配对 macro ≥ +1.5pp 且 Δ > max(2σ,1.5pp)**」。
  ⇒ 两条线口径**方向相反**（一个禁用 max(2σ,1.5)，一个正靠它）。

【B. 我实测的实例】
蒸馏 v2 pilot：4-seed 配对 grand Δ = **+0.6366pp**，σ=1.078（n=12，逐尺 cf5 +0.78 / cf6 +0.87 / cf7 +0.26）。
· 按放大线口径：0.6366 ≤ max(2×1.078, 1.5) = 2.156 ⇒ **未达 WIN**（= 当时我落盘的结论）。
· 按门口径：L = 0.6366 − t(11)=2.201 × 1.078/√12 = 0.6366 − 0.685 = **−0.048** < δ_min ⇒ **也 fail**。
⇒ 此实例**两口径同向·无翻**。⚠ 但我**只查了这一个实例**。

【C. 我的怀疑（请逐条推翻或确认；⛔ 别顺着我）】
· D1：放大线口径**更严**（要【点估计】> 2σ，而非【CI 下界】> δ_min）⇒ 用严口径**系统性地**可能把真增益判成
  「未达 WIN」= **假阴性**（用户指令② 正是要我找这个）。
· D2：但两条线可能**故意不同** —— 放大线那套是「**是否继续递归放大**」的**停止规则**，
  ⛔ 不是确认性 WIN（准则30：优化类任务只写停止条件）⇒ 也许根本不该统一。
· D3：r64-vs-r16（rank 消融：同一 71 条语料，r=64 vs r=16，4 seed）**无预注册**
  （两份 plan 都是 §8.2 臂·seeds=20261021-25；prereg 只覆盖放大臂**自身**）⇒ 无官方口径。
  我已倾向：**描述性判**（真问题 = 退化「r16 随 sign(t) · r64 随 sign(te_ex)」**是否跨 seed 复现**）
  + 两法并列，**结论 = 非增益**（两口径同向；k=4 两法都不可能得「胜」）⇒ ⛔ 不事后挑口径。
· D4：我怀疑真缺陷不是「哪套口径对」，而是「**一刀切口径跨线复用**」—— 两条线回答**不同问题**，
  却共用「WIN」这个词 ⇒ 一处读错就串味。

════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）════
【Q1】放大线的 `Δ > max(2σ,1.5)` 是**停止规则**还是**确认性 WIN 口径**？二者若混用，会在**哪个方向**上产生假阴性？
【Q2】**已经存在**的负判决里（我能枚举的：蒸馏 v2 pilot 未达 WIN · 3B 数据侧六败 · rank64 非增益），
      有哪一条**在更宽口径下会翻正**？请给**可复跑的判据**（⛔ 不给「大概不会」）。
【Q3】r64-vs-r16 无预注册·4-seed，该怎么判才**不违反「⛔ 不事后挑口径」**？给**唯一**做法（⛔ 不说「看情况」）。
【Q4】若①与②必须统一：**谁改谁**、在**出数前还是出数后**、要**冻什么**？给「1 文件 + 1 断言」级清单。
【Q5】⚠ 什么**可观测信号**证明「统一口径这件事本身就是错的」（= 该保留两套）？⛔ 不要「如果效果不好」。

════ 共同约束 ════
· 结论不随口径变就不该事后挑口径（加了开关=制造事后挑口径的空间）· 可见阈值会被优化掉 ·
  代理量当锚点双向错 · 约束粒度不得粗于事实粒度 · 优化类任务只写停止条件 ·
  一条不在通路上（且没被喂靶）的断言=不存在 · 先读它自己声明的规矩再下断言 · 半个修复比没有修复更误导。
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
        "# DeepSeek 咨询（2026-10-13 · 第 66 轮）：MC-4 两套冲突判决口径 ⇒ 假阴性？+ r64-vs-r16 怎么判\n\n"
        "> ⚠ 触发：即将对 r64-vs-r16（4-seed pilot·无预注册）出判决，而两套冻结口径方向相反 ⇒ 动手前问。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
