# -*- coding: utf-8 -*-
"""问 DeepSeek（第三十七轮）：**部署路径要不要补** —— 「检测到了」与「自动让它变新」之间那一格。

⚠ 提问已抽象化（⛔ 不含凭据、⛔ 不含用户数据）。⚠ 喂它的**全是实测**（⛔ 非推断）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-deploy-path-20260930.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。⛔ 不接受「都对」—— 有错直说哪条错。

【背景】单人-单机系统，一个 Agent 维护；人是唯一用户兼运维。
⭐ 本仓常设：**`MODE=MECH_FROZEN`** —— **机制变更须由解冻事件驱动**（① 人类明确指令
② 可复现的任务阻塞 ③ 安全/数据一致性/错误落盘事故）✓ ⚠ 而人本轮**已授权**「遇到待裁决、设计、
决策等问题…决策最优后执行」⇒ 视作 ① ✓

════ 问题：**「跑着的代码是不是最新的」这件事，只有检测、没有部署** ════

**病（本仓自己记的，⚠ 我逐字引它自己的 docstring）**：
> 「全仓**工作日没有任何按时刻的部署路径**…`watchdog.bat` 只有 DOWN / FROZEN / HUNG 三条路，
> **无时刻表**…⇒ 实测 **代码改动一直是靠「崩溃/冻结」顺带部署的** ⇒ 而 N10（冻结根治）治的正是
> 那一族 ⇒ **这条顺带路径会被削掉，而没有任何东西补上**」

⭐⭐ **我这一轮实测出来的（⚠ 与上面那段框不完全一样，请判我有没有读错）**：
· `watchdog.log` 跨度 **08-23 → 09-29（35 天）**，**302 次重启 ⇒ 均值 8.6 次/天** ✓
· ⭐ **按原因分**：`Server DOWN` **263** · `Daemon FROZEN` **22** · `Web server HUNG` **17** ✓
  ⇒ ⭐ **冻结那一族只占 39/302 = 13%** ✓
· ⭐ **近 8 天的逐日**：重启 2/4/1/3/2/1/4/1 次；⚠ **而其中 FROZEN/HUNG = 2/0/0/0/0/0/2/0**
  ⇒ ⭐ **有 6 天【一次冻结都没有】，而那天照样重启了**（全是 `Server DOWN`）✓
⇒ ⭐⭐ **我的读法**：**「顺带部署」那条路的主力是 `Server DOWN`（≈8 次/天）**，
  ⛔ **不是冻结那一族** ⇒ ⚠ **所以「N10 修好 ⇒ 这条路被削掉」这个推论，量的可能不是主项** ✓
  ⚠ **请判我读得对不对**；⚠ **若我对，那段 docstring 的结论就该重写**（⚠ 它现在会让人以为
  修完冻结就没人部署了）✓

**已有的那一半（⭐ 实测）**：
· ⭐ **检测器已存在且【在通路上】**：`scripts/check_pending.py:448 check_deploy_staleness`
  —— 它量 **「跑着的 web_server 进程启动时刻 vs 最新 `src/` 文件 mtime」**，
  三态（端口无人听 / 取不到提交时刻 / 取不到 PID ⇒ **报「无法判定」，⛔ 绝不报 OK**）✓
  ⭐ 它被 `check_pending.main()` 调用（`:1036`），而 `check_pending` **每会话开始会被跑** ✓
  ⭐ 它还有**双向自测**（`:785/:787`：`force_start_epoch=0` ⇒ 应报旧；`=now+3600` ⇒ 应报新）✓
· ⛔ **而没有部署器**：工作日**没有任何按时刻的**重启/重载路径 ✓
· ⚠ **另有一个我不知道算不算数的路径**：`src/web_server.py` 的重启是否**重载 `.py`**？
  本仓另有一条实测：`trading_daemon.force_restart` 是**线程级**重建、**不重载 `.py`** ✓

**我这轮的候选（⭐ 请批判，⚠ 也请给第四种）**：
· ⭐ **(a) 什么都不加**：⚠ 理由：`Server DOWN` ≈8 次/天 ⇒ **进程本来就在天天重启** ⇒
  部署事实上很频繁；⭐ **而且检测器已在通路上**（会话一开始就会告诉你「跑着的是旧的」）⇒
  ⭐ **「知道」已经够了，⛔ 不必自动动手** ✓
· ⭐ **(b) 加一个按时刻的重启**（🌰 每天 08:00 一次，本仓部署窗口本来就是一天一个）✓
· ⭐ **(c) 只在【有未部署改动】时才重启**（⭐ 那要求检测器能**驱动动作** —— ⚠ 那是把一个
  **只读检测**升级成**写操作**）✓
· ⚠ **我倾向 (a)**：⚠ 理由：① **重启本身有代价**（8 次/天已经在发生，再加一次未必更好）
  ② **本仓 09-29 刚把「崩溃/冻结顺带部署」当成一条【隐性路径】记下来**
  ⇒ ⭐ **而本仓明训是「修好一个故障会移除一条依赖它的隐性路径」** —— ⚠ 那么反过来：
  **为了让那条路径继续存在而【故意不修冻结】，是错的**；⭐ **正确动作是【把那条路径显式化】，
  ⛔ 不是保留故障** ✓
  ③ ⚠ **自动重启是【写操作】**，⭐ 而 `MECH_FROZEN` 下加一个自动动作，代价与收益要算清 ✓

**请判**：
【Q1】⭐ **我那条读法**（主力是 `Server DOWN`、冻结只占 13%）**对不对**？⚠ 若对，那段 docstring 该怎么改？
【Q2】⭐⭐ **(a)(b)(c) 选哪个**？⚠ **若你选 (b)/(c)，请给出：① 它凭什么比"检测器已在通路上"更好
  ② 它会不会**掩盖**真正的故障**（⭐ 重启一个正在崩溃的进程会把它【暂时治好】—— 那是本仓最怕的
  「**看起来在工作**」）**③ 一个可复跑的判据 / 喂靶** ✓
【Q3】⚠ **有没有第四种**？（🌰 ⭐ 「**把『需要部署』做成一条会响的告警，而部署仍归人**」——
  ⚠ 而检测器**已经在做这件事了** ⇒ 请判「那是不是已经够了」）✓
【Q4】⭐ **一段【只检测不动作】的守卫，在什么条件下算够、什么条件下算半个修复**？
⚠ 请给判据（⚠ 本仓有先例：有的检测器被评过「**假安慰**」）✓

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数 ·
  ⛔ **不许把「重启」当成修复**（⭐ 它会掩盖故障）✓
· ⚠ 我已付代价：「**改了文件 ≠ 行为变了**（跑着的那份可能还是旧的）」·
  「**接线 ≠ 生效**」·「**一条不在自动通路上的断言 = 不存在**」·
  「**修好一个故障会移除一条依赖它的隐性路径**」·「**看起来在工作**」✓
· ⚠ 检索披露：本机网络**部分不通**（过往实测有站 000 超时）⇒ ⛔ 不把「搜不到」写成「没有」✓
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
        "# DeepSeek 咨询（2026-09-30 · 第三十七轮）：**部署路径要不要补**\n\n"
        "> ⚠ 提问已**抽象化**。⚠ 用户本轮逐字：「…**决策最优后执行。（我授权）**」✓\n"
        "> ⚠ **我喂它的全是实测**（⛔ 非推断）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
