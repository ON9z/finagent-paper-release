# -*- coding: utf-8 -*-
"""台账块的**落笔前自问** —— 由块自己的文字触发，⛔ 不判对错，只把该回答的问题摆到眼前。

## 为什么是「提问」而不是「拦截」

2026-10-29 一晚，我在**刚写完的自查块里**又重犯了同一条错。四类缺陷都长一个样：
**结论的强度超过了证据的强度**。四类（都在真实材料上确认过，不是编的）：

  A 结论强度 > 分辨力   p=1.00 被写成「零增益」（实为 95% 区间 ±11 题）
  B 循环投影            把「本次实验要检验的量」当作已知输入代进投影
  C 分段量当总量         L 档单 token 快 29% → 写成「已明显更快」（累计只快 11%）
  D 口径不同却直接相比   我引来的「30 秒/千token」是整档均值，却拿去比前 9 步的均值

⛔ 为什么不做成**阻断**（想过，否决了）：
  关键词闸的阈值是可见的，可见的阈值会被优化掉（本仓准则 21）—— 我会去加白名单词而不是去补证据。
  **提问**没法靠加词消掉：要让它闭嘴，只能真的回答它。所以本件只打印，永不 return 非零。

## 失效条件（⛔ 写在这里，否则它会看起来永远在工作）

若某次它**触发了、我仍然照原样写入**，且事后被证明是超证据 —— 那说明「提问」这一档不够，
应升级为「块里必须出现对应的**量**」的硬校验。**这条升级条件本身就是要被检查的对象。**

用法（由 `_append_ledger.py` 自动调用，也可单独喂一段文本）：
    python -X utf8 scripts/_ledger_checklist_20261029.py --file <块文件>
    python -X utf8 scripts/_ledger_checklist_20261029.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

# (名字, 触发正则, 白名单正则, 要问的话)
RULES = [
    ("A 结论强度>分辨力",
     r"零增益|零效应|无增益|无差异|无影响|已证明|证明了|已证实|已排除|可以排除|证明不|"
     r"说明无关|等于\s*0(?![.\d])|为零|"
     r"(增益|效应|收益|差异|差值|提升)\s*[为是＝=]?\s*0(?![.\d])",
     r"分辨力|上界|下界|置信区间|区间半宽|区间\s*[≈=]|最小可测|未观察到|\bsd\b|\bSE\b|±",
     "这个实验**最多能测到多大的效应**？文中写了 sd / 区间 / 最小可测效应吗？"
     "（p=1 是「差异的证据不足」，⛔ 不是「无差异的证据」；⛔ p 与 n 本身不算分辨力）"),
    ("A2 极值措辞",
     r"明显更[快慢高低优]|显著优|大幅|远超|全面超越|大幅领先|彻底解决",
     r"分辨力|上界|下界|置信区间|区间半宽|区间\s*[≈=]|最小可测|未观察到|\bsd\b|\bSE\b|±|同窗|累计",
     "「明显/大幅」是**谁和谁比、比的是哪一段**？给的是分段量还是总量？"),
    ("B 循环投影",
     r"预计.{0,24}(完成|结束|跑完|小时|h)|投影|ETA|外推",
     r"情景|分支|上界.{0,8}下界|range|含塌陷|不含塌陷",
     "投影里每一个速率，**它的成立条件**与「本次实验正在检验的假设」是同一件事吗？"
     "若同一件事 ⇒ 这是循环论证，必须改成分支表。"),
    ("D 口径不同却相比",
     r"秒/千\s*tok|秒/千token|准确率|命中率|召回" ,
     r"同窗|同一窗口|同一步|同批|口径|分母",
     "被比较的两个数，各自的**窗口/分母**写清了吗？是同一套吗？"
     "（⛔ 前 9 步的均值 ≠ 整个 epoch 的均值）"),
]


def check(text: str) -> list[tuple[str, str]]:
    """返回 [(规则名, 要问的话)]；⛔ 不返回布尔 —— 这个检查不判对错。"""
    fired = []
    for name, trig, allow, ask in RULES:
        if re.search(trig, text) and not re.search(allow, text):
            fired.append((name, ask))
    return fired


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()
    if not a.file:
        ap.error("要么 --file，要么 --selftest")
    t = pathlib.Path(a.file).read_text(encoding="utf-8")
    fired = check(t)
    if not fired:
        print("（自问：四条都没触发。⚠ 这不等于「没问题」，只等于「没命中这四个形状」）")
        return 0
    print("⚠ 落笔前自问（%d 条被这段文字触发）：" % len(fired))
    for i, (name, ask) in enumerate(fired, 1):
        print("  %d) [%s] %s" % (i, name, ask))
    print("  ⭐ 查已有产出： python -X utf8 scripts/mc4_find_tool.py <关键词>")
    return 0


# ── 自证：已知坏样本必须触发，已知好样本必须不触发（准则 10）────────────────
BAD = {
    "A 零增益": "ratfmt_v3 = 216 = L0，b+c=6，精确 McNemar p = 1.00 ⇒ **净增益 0**。",
    "A 已证明": "已证明理由通道对本指标无影响。",
    "A2 明显更快": "D2 到第 84 步为止**已明显更快**。",
    "B 点投影": "每个后续 epoch ≈ 16,800 s；预计 2026-10-30 08:00 前后结束。",
    "D 跨口径": "D2 的 16–21 秒/千token，对照台账记的 30 秒/千token，快得多。",
}
GOOD = {
    "A 带区间": "净差 0，但 n=1 ⇒ 95% 区间 ≈ [−11, +11] 题；本设计对 |Δ|≲11 无分辨力。",
    "A2 带同窗": "同窗对拍（步 76→84）：D1 20.63 / D2 14.63 秒/千token；累计到第 84 步只快 11%。",
    "B 分支表": "三情景：不塌陷 13.9 h / 塌陷复现 28.3 h / 完全复现 34.5 h。",
    "D 带口径": "同窗（步 60→75，两臂逐字相同）秒/千token：8.99 vs 8.97。",
}


def _selftest() -> int:
    bad = 0
    for k, v in BAD.items():
        hit = check(v)
        ok = bool(hit)
        print("%s 坏样本 %-12s ⇒ 触发 %d 条 %s"
              % ("✅" if ok else "⛔", k, len(hit), " ".join("[" + n + "]" for n, _ in hit)))
        bad += 0 if ok else 1
    for k, v in GOOD.items():
        hit = check(v)
        ok = not hit
        print("%s 好样本 %-12s ⇒ 触发 %d 条 %s"
              % ("✅" if ok else "⛔", k, len(hit), " ".join("[" + n + "]" for n, _ in hit)))
        bad += 0 if ok else 1
    print("\n%s 坏样本 %d/%d 触发 · 好样本 %d/%d 不触发"
          % ("✅ 全过" if bad == 0 else "⛔ 失败 %d 条" % bad,
             len(BAD) - sum(1 for v in BAD.values() if not check(v)), len(BAD),
             sum(1 for v in GOOD.values() if not check(v)), len(GOOD)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
