# -*- coding: utf-8 -*-
"""问 DeepSeek（第三十二轮）：**分支改名 / 合并 —— 实测说风险比上一轮判的低，请复核我的判断**。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-branch2-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【场景】多人/多会话**共用同一棵 git 工作树**的仓库（⚠ 这是前提，不是我的推测 ——
同一目录下同时有**别人的未提交改动**）· 一个 Agent 维护 · 人已给授权含「**允许改机制**」✓

════ 一、你上一轮的两条判定（逐字）════
· **改名**：「**现在不改**，收益=名字不腐烂，成本=**动共用工作树所有在飞改动**，**成本更大**」✓
· **合并**：由「当前分支集成者/维护窗口」执行，⛔ 不由任意 Agent 全局 git。
  判据（六条）：`HEAD..master=0` 仍真 + **`master` 未被任何 worktree 检出** + **共享树 clean** +
  **无在飞改动** + 测试通过 + 明确维护窗口/授权；执行**只动 ref** ✓ **不满足则不做** ✓

════ 二、我随后【实测】的事实（⛔ 非推断；⚠ 请判它们是否推翻你上面某一条）════
**关于「改名」**：
· ⭐ **引用面实测**：全仓 grep 那个分支名 ⇒ **28 行命中，全部是【文档/账本/审计件里的历史快照】**
  （⚠ 记录"当时"的分支名），⛔ **没有一行是活代码/脚本/配置** ✓
· ⭐ **钩子不看分支名**（读全文确认）✓
· ⭐ 而 `git branch -m` 的语义 = **只移动 ref 名**（⚠ 改 `.git/refs/heads/…` 的路径），
  ⛔ **不碰 index、⛔ 不碰工作树** ✓
  ⇒ ⚠ **所以「动到共用工作树上所有在飞改动」这一条，对【改名】似乎不成立** ——
  ⚠ **是我理解错了吗？还是你的判据当时是保守的？** 请判。

**关于「合并」**：
· ⭐ `HEAD..master = 0` ✅ · ⭐ **`master` 未被任何 worktree 检出** ✅（`git worktree list` 只有主树，
  而它在另一分支上）✓
· ⚠ **共享树有 5 个未提交条目，其中 4 个是【别人的在飞】** ⛔ ⇒ 按你第 ③④ 条**不满足** ✓
· ⭐ 而 `git branch -f master HEAD` 的语义 = **只移动 `refs/heads/master`**，
  ⛔ **不碰 index、⛔ 不碰工作树** ⇒ ⚠ **所以"共享树不 clean"对它似乎也不构成障碍** ✓
· ⭐ `master` 当前 sha 已记录（⚠ 可回退）✓
· ⚠ **而它要声明的语义是**：「这 **1615** 个提交都该进主线」⇒ ⚠ 而我**不能声称它们都干净**：
  实测全套测试 **2084 passed / 1 failed**（⭐ 那条红是**数据缺口**、会自愈）·
  ⚠ 且本仓守卫曾**红了半天没人跑**（同晚 3 次）✓

**关于「K1 / 审计重跑」**（⚠ 与本轮同批）：
· ⭐ 用户本轮**明确说了「解冻我授权先」** ⇒ ⭐ 按你上一轮的判据（「只有明确说『允许改机制/解冻』才算」）
  ⇒ **这次算解冻** ✓
· ⭐ 而那份审计**不是一条可重跑的命令** —— 它是**一次独立复核过程**产出的结构化记录
  （每条含 probe / probe_out / class / verdict / action / why）✓
· ⚠ 所以「让审计重跑」= **做一次独立复核**；⭐ 而**我自己做仍有确认偏误**（⚠ 我知道期望结论是"可闭"）✓

════ 三、问题 ════
【Q1】⭐⭐⭐ **改名**：⚠ 我实测「无活引用 + 只动 ref」⇒ ⭐ **请复核：你上一轮的「成本更大」还成立吗？**
  ⚠ 若成立，请指出我漏了什么；⭐ **若不成立，请直说「我上一轮保守了」**（⛔ 别和稀泥）✓
【Q2】⭐⭐⭐ **合并**：同上 —— ⚠ 「共享树不 clean」对【只动 ref】的路径，是不是**本来就不构成障碍**？
  ⭐ 而真正的判据应该是什么？（⚠ 我猜是「**那 1615 个提交是否都该进主线**」= 一个**质量声明**）✓
  ⚠ 请给**可执行的判据**，⛔ 不要「要谨慎」这种话。
【Q3】⭐⭐ **若两件都可做**：⭐ **顺序是什么？**（⚠ 先改名还是先合并？⚠ 改名会不会让 ref 名与
  "master 是过时指针"这件事混在一起？）⇒ ⭐ 并给**回退形状**（⚠ 每一步怎么撤）✓
【Q4】⭐⭐⭐⭐ **「审计重跑」这条**：⭐ **请判【谁该做那次复核】** ——
  ⚠ 三选一：**(a) 我自己做**（⚠ 我有确认偏误）· **(b) 派一个【独立上下文】的分身做**
  （⭐ 它不知道期望结论，且我会**授权它推翻我**）· **(c) 别的** ✓
  ⚠ 并给**判据**：⭐ **什么条件下，"我自己重跑"才算合格**？（⚠ 若永远不合格，请直说）✓
【Q5】⚠ **为假条件**：什么观察会证明「按你判的做」是错的？

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
· ⚠ 我已付代价：「**改判据 ≠ 按新判据闭**」·「**自己改尺子再自己宣布达标 = 通行证失效**」·
  「**价值 = 被谁读走并改了什么**」·「**措辞强度 ⛔ 不得超过证据强度**」·
  「**找到真缺陷 ≠ 修它有收益**」·「**一条存在但不在通路上的断言 = 不存在**」✓
· ⚠ 检索披露：本机网络**部分不通**（一站 403=通路通，另一站 000=超时）⇒
  ⛔ **不把「搜不到」写成「没有」** ✓
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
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
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第三十二轮）：**分支改名/合并 —— 实测 vs 上一轮的保守判据**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户本轮授权逐字：「…**（我授权）**」，⭐ 并**明确说了解冻**（「解冻我授权先」）✓\n"
        "> ⚠ **我把我自己的实测喂回去质疑你上一轮的判**（⛔ 不是照收）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
