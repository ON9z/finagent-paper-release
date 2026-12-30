# -*- coding: utf-8 -*-
"""问 DeepSeek：**一个「恒不报错的检查工具」修不修 + 在「授权第三档」约束下怎么办**。

⚠ 提问**已抽象化**：⛔ 不含项目内部文件名/id、⛔ 不含任何凭据。
⭐ 带上我自己的推荐（A）+ 我自己已发现的一个约束（授权第三档），并请它直接说我的推荐有没有问题。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**工程治理 / 平台可靠性**架构师。请**深度思考**，**只给结论，不超过 1600 字**，⛔ 不展示推理过程。

## 背景（已抽象化）

单人维护的自动化系统。有一个**检查脚本**（下称 `C`），它有一个 `--check` 开关。
⭐ 它的 **docstring 自称「CI/巡检用」**。
⚠ **实测（已复现多次）**：`C --check` **无条件返回 `0`** ——
因为它的两条代码路径**走同一个生成函数**，唯一差别是"写不写文件"；
**脚本里根本没有 `sys.exit`，也不做任何比较** ⇒ ⭐ 它**永远不红**。

⭐ **而实测还有一条**：一个**真正的过期闸「在别处」** —— 另一个检查脚本 `D`
**自己会做那个比较**、**发现问题时会打印「🔧 索引过期 ⇒ 去跑 `C`」并调用 `C` 重算**；
而且 `D` **已经进了 pre-commit 钩子**。
⇒ ⭐ 所以**今天没有实际危害**（有人会说「今天没有活洞」）。

⚠ **但一个未核的前提**：那条「今天没有活洞」的结论，**依赖于「有人会跑那个 `D`（带 `--strict`）」**。
⚠ 而**这个前提我至今没有核过**。

## ⭐ 三个候选（别人给的，而我要选一个）

- **案 A（推荐）**：让 `C --check` **真报错** —— 统计行与实算不符时 `exit 1` 并打印差异（与它自称的用途一致）
- **案 B**：**不动出口码**，只改 docstring —— 删掉「CI/巡检用」，写明「真正的过期闸在 `D`，本开关只打印」
- **案 C**：两案都不做，只登记

⚠ 而改 `C` 的**成本**是这样描述的：「**两案都动 `C`（它有 pre-commit 消费者）** ⇒ 属授权第三档」
⚠ 而「授权第三档」在本项目的定义逐字是：
> 「**「用户说了」也不够 —— 还要【点名了那个动作】；`blanket`「全部点头/按你推荐」覆盖不了
> 【未逐项列过的动作】」」

⭐ 即：用户刚说过「**有什么问题、要裁决就问，我授权，你推荐就执行**」——
⚠ 而按上面那条定义，**这句 blanket 覆盖不了「改 `C` 的出口码」这个未被逐项列过的动作**。

## ⭐ 请回答（只给结论，⛔ 不要顺着我）

1. ⭐ **`A` / `B` / `C` 该选哪个？** ⚠ 请特别注意：**真闸已在别处且已进 pre-commit**——
   那么修 `C` 是「**消除一道将来可能被误接的假闸**」，还是「**重复建设**」？
2. ⚠ **「将来被误接成一道永远不红的闸」这个风险，值不值得动一个【有 pre-commit 消费者】的脚本？**
   （⚠ 我担心的是：改它可能**把一道真的不红的闸换成一道会误红的闸**——而后者更贵）
3. ⭐ **「有人会跑 `D --strict`」这个未核前提，该怎么核？** 有没有比「等它跑一次」更直接的办法？
4. ⭐⭐ **最关键的一问**：在一个有「**授权第三档**」（= 某个动作必须被**逐项点名**）规矩的系统里，
   ⚠ **一个维护者发现「这个动作应该做，而用户只给了 blanket 授权」，他该怎么做？**
   我想到三条路：**(i)** 写进待裁清单等点名 · **(ii)** 做**不改那个脚本**的等效替代（例如在别处加一道探针，
   专门检测「有没有人把这个开关接进 CI」）· **(iii)** 只登记风险，不动手。
   ⭐ **请说这三条哪条对，或者有没有第四条。**
5. ⚠ **如果要选 (ii)**：一个「**专门检测『有没有人误接这个开关』**」的探针，具体该查什么？
"""


def main() -> int:
    env = dict(re.findall(r"^\s*([A-Z_]+)\s*=\s*(.*)\s*$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 16000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=420) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = (ROOT / "docs" / "audit-staleness-20260925"
         / "deepseek-a76-options-20260927.md")
    p.write_text(
        "# DeepSeek 咨询（2026-09-27）：**一个「恒不报错的检查工具」修不修 + 授权第三档约束下怎么办**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部文件名/id、⛔ 不含任何凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「**有什么问题、要裁决等问 deep seek。详细交给 deep seek 获得优化，"
        "补充，结合你的深度思考，得到最优方案然后执行（我授权）**」\n"
        "> ⚠ 而提问里**带上了我自己的约束**：本项目的「授权第三档」逐字是"
        "「**「用户说了」也不够 —— 还要【点名了那个动作】；`blanket`「全部点头/按你推荐」覆盖不了"
        "【未逐项列过的动作】**」⇒ ⭐ 所以我把「我授权」也当成**不能覆盖**那个动作 ✓\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-2500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
