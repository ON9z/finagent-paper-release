#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""问 DeepSeek：三处**实现形状**（A3 的 PIT 表形状 · A97 的判别器 · A108 的改判）。

⚠ 触发：本仓明规「凡我自己定的实现形状/口径边界/按推荐动手，动手前先问」。
⚠ 提问已抽象化：⛔ 不含凭据、⛔ 不含真实路径/标识符。
"""
from __future__ import annotations

import json
import os
import pathlib
import urllib.request

Q = """我在一个 A 股量化系统里做三件事，都已**只读实测**过，现在卡在「实现形状」上，请你判形状并指出失败模式。

## 背景约束（不可违反）
- 有一条硬红线：**不允许写生产数据库**（DDL/DML 都不行）。允许在临时库/只读副本上跑。
- 系统有一条既有协议：这类事「先做非生产准备（可跑脚本 + dry-run 证据 + 回滚 + 目标表/行数/影响报告 + 只读校验），然后停下等点名」。

## 问题一：点对点（point-in-time）财务表的表形状
供应商提供一个 as-of 接口：给定交易日 D 和报表类型 T，返回「截至 D 已发布的最新一期」财务数据。实测：返回带 `pubDate`（公告日）与 `statDate`（报告期）两列，且 as-of 语义正确（D 越早看到的报告期越旧，无前视）。五种报表类型返回的列数差异极大（26 / 71 / 18 / 12 / 26 列）。

我打算落成**一张长表**：
`pit(table_name, as_of, code, statDate, pubDate, payload_json)`，主键 `(table_name, as_of, code)`，把原始行整体塞进 `payload_json`。
理由是：宽表会随源改列而炸，长表 as-of join 只要 `WHERE as_of <= :d GROUP BY code HAVING max(as_of)`。

**请判**：(a) 这个形状对吗？(b) 它的失败模式是什么？(c) 有人之前给过一条意见：「建 PIT 表是**必要** schema，但在稀疏源下**不是充分**真修 —— 还需要 as-of join + 无未来回退 + 覆盖阈值/缺失处理」。这个长表形状**满足**那条意见吗？如果不满足，缺的是哪一环、该怎么补？

## 问题二：一批 100 倍错值的存量修复，选判别型还是近似型
一个日频表的 5 个数值列里，实测有尖峰（某列在 `abs(x)=1.0` 上的行数是邻近 8 个小格基线的 67~137 倍，显然有第二个生成过程：原始值是个整数哨兵 ±1，被漏除 100）。代码那半边已经修好（删掉了旧启发式），只剩**存量**没回改。

实测（只读）净污染 ≈ **2,011,017 行**，分布在 **3 个列**（另一个只 1 列 ≈470K 的旧估计低估了 ~4 倍）。

两个方案：
- **(a) 重取源**：按 `(代码, 日期)` 从源头重拉，源说 0.01 而库里是 1.0 ⇒ 确定是污染。**判别型**。代价：要写生产库。
- **(b) 邻格近似**：直接把所有 `abs(x)=1.0` 的行除 100。代价：已知会**误伤**邻近基线里的**真值**（实测约 5.6K~9.8K 行），且**不可逆**。

我推荐 (a)（判别型、无损，而 (b) 有一个已知假阳性类）。

**请判**：(a) 我的推荐对吗？(b) 有没有第三条路（例如先在临时库上跑 (b)、再拿 (a) 的结果做**差异审计**，只落两边一致的那些行）？(c) 如果最终必须写生产库，最小的可回滚形状是什么（先备份受影响行？先建影子列？）？

## 问题三：一条账本条目「前提被证伪」，我该判它已解决吗
账本里有条待办，原文断言两件事构成因果链：① 一张 1780 万行的大表**缺**某个索引；② 唯一会建该索引的脚本在计划任务路径下**够不到**那个库 ⇒ 索引一直没建 ⇒ 表一直全表扫。

我今天只读实测：
- 该索引**存在**，DDL 就是预期的 `(code, timestamp)`；
- 查询计划实测是 `SEARCH … USING INDEX <该索引>` ⇒ 不只是存在，**被用上了**；
- ② 那半边也已修：脚本里已有 `os.chdir(仓库根)` + `finally` 切回。

真库实测 11.05 GB / 19,023,843 行（原文写 10.19 GB / 17,829,911 行 ⇒ 索引是在那之后建的）。

**请判**：(a) 我判它「已解决、条目陈旧」对吗？(b) 有什么**残余**是我这样测不出来的？我担心的是：索引可能是**人工**建的而不是机制建的 ⇒ 那么「机制仍然够不到库」这个病还在，只是被一次手工动作掩盖了。**怎么用只读手段区分这两者？**

请给出：每一问的**判决**、**理由**、**可执行的下一步（含判据）**，以及**你不同意我的地方**。"""
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs/audit-20261006/deepseek-a3-a97-a108-shape-20261006.md"


def _key() -> str:
    k = os.environ.get("DEEPSEEK_API_KEY")
    if k:
        return k
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY"):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("no DEEPSEEK_API_KEY")


def main() -> int:
    key = _key()
    print("key length =", len(key))          # ⛔ 只打长度，永不回显值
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
    OUT.parent.mkdir(parents=True, exist_ok=True)
    q = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-06）：A3 的 PIT 表形状 · A97 的判别器 · A108 的改判\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。\n"
        "> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。\n\n"
        "## 我的提问（全文）\n\n" + q + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
