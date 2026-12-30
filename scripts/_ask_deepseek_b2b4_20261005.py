# -*- coding: utf-8 -*-
"""问 DeepSeek 两条【实现形状】：
B2 —— handoff 块的「≤4 KB」守卫量的是 LF 字节，写盘却是 CRLF ⇒ 该修成什么形状？
B4 —— 缺陷闸否定式失明的【回放集】该怎么建（顾问上一轮已定了判定形状，这里只问回放集设计）

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘；
⚠ 提问已抽象化（⛔ 无凭据、⛔ 无用户数据、⛔ 无第三方真实标识符）。
⚠ 喂进去的实测本笔已自核（我自己跑过字节三口径计数 + 索引字段读法）。
⚠ 触发点：用户 2026-10-04「分析 → 外部顾问 → 决策最优 → 执行到底」，且我要【自己定实现形状/口径边界】。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261004" / "deepseek-b2b4-shapes-20261005.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。每条请给【动手条件 / 停手条件 / 判据】。

背景：Windows 11 上的单人量化项目，Python 3.11，纯文本工件（Markdown / JSONL），git 工作树混用 LF 与 CRLF。

────────────────────────────────────────
【问题 A】一个「每块 ≤ 4096 字节」的守卫，量与写的口径差一个「行数」

工件：一个跨轮交接机制，每轮把一块 ≤4KB 的 Markdown 追加进 docs/anchor/handoff/NNNNNN.md，
并把该块登记进 docs/anchor/INDEX.jsonl（字段：round / ts / handoff / bytes / sha8）。
「块 ≤ 4096 字节」是它自称的 O(1) 保证。

实测（我本人跑的三口径计数，478 块）：
  · 盘上字节 = 内存里 len(text.encode('utf-8'))（LF 口径）+ 该块行数
  · 实测 478 块里 33 块【盘上】> 4096 字节（其中 1 块 > 4096 字符）
  · INDEX.jsonl 的 bytes 字段 = LF 口径（= 内存大小，⛔ 不等于盘上 stat().st_size）

机制：守卫写的是 n = len(text.encode("utf-8"))（str 读进来已经过通用换行归一 = LF），
而写盘用 Path.write_text(text)，Windows 上 newline=None ⇒ 把每个 \n 转成 \r\n
⇒ 盘上比守卫量到的多【行数】个字节。INDEX 里登记的也是同一个 LF 数。

后果：① 上限守卫对 >4096 的块静默放行；② 任何拿 INDEX.bytes 对盘上 stat().st_size 的对账必然对不上。

我想到的分叉（我列的两个，未必对）：
  (a) 守卫改量「即将写盘的字节」；并且**把 INDEX.jsonl 里 478 条既有 bytes 重算成盘上大小**
      ⇒ 全库一个口径。⚠ 代价：要重写一个已提交进 git 的数据文件（可从盘上纯机械重算，可逆）。
  (b) 守卫改量盘上字节；INDEX 保留原 bytes 字段（LF 口径）**另加** disk_bytes 字段
      ⇒ 不动历史行。⚠ 代价：同一个文件里两个口径并存（但名字不同）。

另一个我不确定的点：要不要把 writer 从 write_text 改成
  data = text.replace("\\r\\n","\\n").encode("utf-8"); disk = data.replace(b"\\n", b"\\r\\n"); dst.write_bytes(disk)
—— 这样「量到的」与「写下去的」**由构造相等**，且在任何平台都固定 CRLF；
还是保留 write_text 而让守卫去【预测】它本平台会写多少？

请回答：
A1. 选 (a) 还是 (b)？为什么？（⚠ 本项目有一条自己的教训：「半个修复比没有修复更误导」）
A2. writer 要不要改成 write_bytes + 显式 CRLF？⛔ 有没有我没想到的副作用（比如 git autocrlf 会在
    checkout 时再转一次、或某个消费者按 LF 解析）？
A3. 重算 478 条历史 INDEX 的 bytes 时，怎么保证「量的是真正的写者产出的那份」（本项目有条教训：
    「读回核」的比对基准⛔ 不能取自改动后的对象）？

────────────────────────────────────────
【问题 B】一个 Stop 钩子（拦「下缺陷断言」的闸）对否定式失明 —— 你上一轮已给定形状（分句级极性 +
证据槽）。这一轮只问【回放集】该怎么建。

现状（我实测）：
  · 该闸只有纯子串判定：消息里出现「缺陷」这类词 ⇒ 判「它在下缺陷断言」⇒ 拦。
  · 历史判定日志 logs/*.jsonl 共 777 行，每行是 {session, decision, reason, text...}。
  · ⚠ 这 777 行里约 37%（286 行）是【喂靶/单测】写进去的（同一批 fixture 会话 id + PYTEST-* 前缀）
    ⇒ 已知污染，且那 286 行是历史数据，清理它属于「改生产工件」，我这份授权不含。
  · 拦截率 18.8%（146/777）。
  · 已知假阳性形态：「本轮未发现缺陷。」「检查完毕：没有缺陷。」「没有任何失效模块。」
  · 已知真阳性形态：「本轮发现一个缺陷：daemon 静默丢单。」
  · 你的停手条件逐字是：「不能审计放行样本，就不要扩大自动放行；最多降级为提醒。」
  · 你的判据逐字是：「回放靶上假阳性降 ≥80%，真阳性漏放 = 0。」「线上每周抽样已放行样本。」

请回答：
B1. 这 777 行里哪些能用、哪些不能用？（⚠ 我担心：喂靶行是【构造样本】，拿它们当「真实分布」
    会重复本项目一条已被记下的教训 —— 「短样本外推：一个实例只够提假设、不够定类」。）
B2. 回放集的最小形状是什么？需要多少条、怎么分层（真阳性/假阳性/双重否定/转折/纯情态动词/日常用语）？
    ⭐ 有没有办法【不用】777 行历史、直接从零构造一个够用的回放集？
B3. 「审计已放行样本」在只有我一个人的场景下怎么落地成一个【可复跑的命令】，⛔ 不是「下次记得看」？
B4. 一句话：这 777 行已知含 37% 污染，会不会让「假阳性降 ≥80%」这个判据本身失稳？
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
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-05 · 第二轮）：B2 字节口径形状 + B4 回放集设计\n\n"
        "> ⚠️ 提问已**抽象化**（⛔ 无凭据、⛔ 无用户数据、⛔ 无第三方真实标识符）。\n"
        "> ⚠️ 喂进去的实测**本笔已自核**（字节三口径计数 + 索引字段读法）。\n"
        "> ⚠️ 触发点：用户 2026-10-04「分析 → 外部顾问 → 决策最优 → 执行到底」，且我要自己定实现形状/口径边界。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
