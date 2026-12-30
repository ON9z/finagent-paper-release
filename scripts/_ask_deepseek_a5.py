# -*- coding: utf-8 -*-
"""向 DeepSeek 追问 `A-5` 的结论（⭐ 要结论、限 400 字 ⇒ 避免推理链吃掉 max_tokens）。

⚠ 本脚本是**一次性**的（前缀 `_`），⛔ 不是生产件。
⚠ 两个字段都收（`content` 与 `reasoning_content`）—— 上次只读 `content` 得到空，
  ⚠ 差点据此宣布「API 不可用」。⚠ 且第一次问时 `max_tokens=4000` **全被推理链吃掉**，
  `content` 长度 0 且推理链被截断 ⇒ ⛔ 拿不到答案。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """单机单人数据处理系统，每周维护任务（SQLite：建索引 -> ANALYZE -> VACUUM 整库重写）。
它有长期假成功：脚本用相对路径找配置，调度器没设工作目录 => 配置加载不到 => 回退到空的
默认目录 => 发现 0 个库 => 什么都不做，退出码 0 => 调度历史显示成功，已数月。
修 cwd 只需改一处。修好后会立刻看见真库：库A 10GB/1700万行/缺两索引，库B 15GB。
磁盘余量 442GB。有活进程在读库B。该路径上 VACUUM 无互斥（已知未修缺陷）。
我的判断：一、现状安全，不急；二、先让失败可见（非零退出码+根因），先不修路径依赖；
三、授权后先修互斥再修路径依赖。

请只给结论，不超过 400 字，不要展示推理过程。回答：
(1) 第一条第二条第三条里哪条最可能错，一句话说为什么。
(2) 如果只能做一件事，做哪件。
(3) 一个我没想到的风险维度。
(4) 活跃读者加 busy_timeout=5000 的情况下，VACUUM 最可能的失败形态是什么（一句话）。"""


def main() -> int:
    # ⚠ 2026-09-26 改：原先这里直接读 `.env`。⭐ 改成**调权威加载器**
    #   `llm_client._ensure_dotenv_loaded()` —— 它逐字做的就是「先 `.env`、再 `.env.local`
    #   覆盖（`override=True`）」⇒ ⭐ **顺序由它保证，⛔ 我不复制那段逻辑**（复制会漂）。
    #   ⚠ **理由与 `.env` 当前内容的形态无关**（⚠ 这一点很重要）：
    #     当晚 `.env` 曾被改成 tracked 空壳（`P11` 第二步），⚠ 22:56:47 又 **revert** 了
    #     （`994c8c8`：「它把一个清扫风险换成了【活故障】」）⇒ ⚠ 我不再拿那个当理由。
    #   ⭐ 留下的理由只有一条、且不依赖它：**与全仓读取方（`llm_client` / `ipo_reminder`）一致**，
    #     于是 `.env` 与 `.env.local` 的**优先级永远只有一处定义**。
    import os
    from src.agent.llm_client import _ensure_dotenv_loaded
    _ensure_dotenv_loaded()
    key = (os.environ.get("DEEPSEEK_API_KEY") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 8000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=240) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-a5-vacuum-20260926.md"
    t = p.read_text(encoding="utf-8")
    t += ("\n---\n\n## ⚠ 第一次提问【被截断】（照实记）\n\n"
          "「推理链吃掉了 max_tokens」：`max_tokens=4000` 时 "
          "`deepseek-v4-flash` 把**全部预算用在 `reasoning_content`** 上\n"
          "⇒ **`content` 长度 0**，且推理链末尾被截在「但提」\n"
          "⇒ ⛔ **它根本没生成最终答案**。\n\n"
          "⭐ 判据：**`max_tokens` 先截的是推理链** "
          "⇒ 要拿结论要么大幅调高，**要么直接要简短结论**。\n\n"
          "---\n\n## 第二次提问（要结论、限 400 字、max_tokens=8000）\n\n```\n"
          + Q + "\n```\n\n### 结论（`content`）\n\n" + (c or "（仍为空）") + "\n\n"
          "### 推理链（`reasoning_content`）\n\n" + rc + "\n")
    p.write_text(t, encoding="utf-8")
    print("appended to %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-1500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
