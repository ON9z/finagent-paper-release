# -*- coding: utf-8 -*-
"""问 DeepSeek（第 67 轮）：放大臂 STOP 的维度分解 —— 判据【49% 恒定 100%】+ 三把尺不独立
⇒ 「硬类真增益被 ~4× 压缩」这个结论站不站得住、下一轮 prereg 该怎么设计。⛔ 别顺着我。

⚠ 触发（动作触发）：我即将把「饱和类压缩功效」写成【下一轮 prereg 的出数前设计注记】= 设计更新 ⇒ 动手前问。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261013" / "deepseek-mc4-round67-saturation-20261013.md"

Q = """⭐ MC-4 第 67 轮。只问一件：**放大臂判 STOP 后，我做了维度分解，得到两个结构事实；请裁我从中得出的结论站不站得住，以及下一轮 prereg 该怎么设计。**

【A. 我实测的两个结构事实（可复跑·逐字从盘上算）】
判据 macro = 4 类等权通过率均值：tool_call(75 item) / classify(71) / extract(71) / format(71) = 288。
① **49% 的 macro 恒定 100%**：控制组(4 seed × cf5/6/7)在 **extract 与 format 上全 284/284 = 100%**，
   候选臂也一样 ⇒ 两类对 Δ 恒贡献 0，且它们的 veto【恒不可触发】。
② **三把尺 cf5/6/7 不是独立测量**：同一 288 id；逐 item 比 cf5↔cf6↔cf7 的 ok，
   **分歧项 100% 落在 tool_call**（base 7/53/50 · cand 8/44/36），classify/extract/format 分歧 = 0。
   ⇒ 三把尺 = 1 条 3 类测量 + 3 份 tool_call 变体；n=12「配对」里 9 个是复制。
③ 观测数：cf7 Δmacro = +0.6076pp，而其中 tool_call Δ = +3.33pp、classify Δ = −1.06pp、extract/format Δ = 0。
   算式 (3.33 − 1.06)/4 = +0.57 ✓。

【B. 我从中得出的结论（请逐条推翻或确认；⛔ 别顺着我）】
· C1：`Δmacro = (Δ_tool_call + Δ_classify + 0 + 0)/4` ⇒ **硬类上的真实增益被约 4× 压缩**；
  预注册门槛「macro ≥ +1.5pp」等价于要求**硬类 ≥ ~+6pp** ⇒ **结构性低功效**。
  ⚠ 我怀疑这正是用户指令②要找的「本应该是对的却失败」的一种形状。
· C2：但 ⛔ 这【不能】用来翻本臂判决（改尺/加权=事后挑口径，准则 21 + 常设禁令）。
  ⇒ 只能落成【下一轮 prereg 的出数前设计注记】。
· C3：三把尺冗余 ⇒ σ_71 的独立性被高估；诚实 n_eff 更接近 4（seed）而非 12。
  ⚠ 但 STOP 对此稳健：per-seed(n=4) sd=0.688 · thr=max(1.376,1.5)=1.5 ⇒ Δ=0.926 ≤ 1.5 仍 STOP。
· C4：classify 退化 = 2 个确定项(cl_0050/cl_0062·三把尺同) ⇒ 修它最多把 cf7 macro 抬到 +0.83 < 1.5 ⇒ 不足以过线。

【C. 背景约束（本仓既有规矩）】
· ⛔ 不许把「改题面/改尺/改注册名」当提分手段 · 可见阈值会被优化掉（准则 21）· 加开关=制造事后挑口径空间。
· 门槛与口径由【冻结的计划文件】定；出数后不得新铸/挑口径（本案已出数）。
· 预注册要求出处：`docs/preregistration-layered-validation.md`(V4.1) + `docs/v3-preregistry.jsonl`（哈希链）。

════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）════
【Q1】「4 类等权 macro 里有 2 类恒定 100% ⇒ 4× 压缩」——这是【设计缺陷】还是【正确的、防挑口径的选择】？
      换言之：一个包含饱和类的等权 macro，其低功效到底是 bug 还是 feature？给判据。
【Q2】若下一轮 prereg 要处理饱和，**具体怎么做**才不制造「事后挑口径的门」？给「1 文件 + 1 断言」级配方。
      ⚠ 特别要能回答：怎样做到「出数前就写死」，而不是出数后按 Δ 挑类？
【Q3】三把尺不独立（只有 tool_call 重采）—— n=12 的 σ/CI 该怎么诚实报？per-seed n=4 够吗，
      还是应当把「尺」当【重复测量】建模（如 seed 为随机效应、尺为嵌套）？给一个不需要重跑训练的最小做法。
【Q4】C4：修掉 2 个 classify 确定项仍不够过线 —— 这说明【臂本身】增益就是不够，还是【判据】把它压住了？如何区分这两者？
【Q5】⚠ 什么**可观测信号**证明我 C1（4× 压缩）是错的？⛔ 不要「如果效果不好」。给一个能被数据否掉的判据。
【Q6】给定上述全部，**下一条最值得跑的实验**是什么（容量 7B 零样本 / 数据侧 / rank / 别的）？一句话 + 判据。

════ 共同约束 ════
· 结论不随口径变就不该事后挑口径 · 可见阈值会被优化掉 · 代理量当锚点双向错 ·
  约束粒度不得粗于事实粒度 · 优化类任务只写停止条件 · 一条不在通路上（且没被喂靶）的断言=不存在 ·
  先读它自己声明的规矩再下断言 · 半个修复比没有修复更误导 · 判据会不会恒真/恒不开。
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
        "# DeepSeek 咨询（2026-10-13 · 第 67 轮）：放大臂维度分解 —— 饱和类压缩 + 三把尺不独立 ⇒ 下一轮 prereg 怎么设计\n\n"
        "> ⚠ 触发：即将把「饱和类 4× 压缩功效」写成【下一轮 prereg 出数前设计注记】= 设计更新 ⇒ 动手前问。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
