# -*- coding: utf-8 -*-
"""问 DeepSeek：五件待裁（⭐ A60 给最多篇幅）。⚠ 抽象化：⛔ 无项目细节、⛔ 无凭据。"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """你是一位资深的**LLM 工程 / 平台可靠性**架构师。请**深度思考**并**主动指出我没想到的**。
**只给结论，不超过 1000 字，⛔ 不展示推理过程。**

## 背景（已抽象化）

单人维护的自动化系统，用一家 LLM 服务商作主模型。**五件待决**。

**(甲) ⭐ 退役模型名硬编码了 4 处**（⭐ 请给最多篇幅）
⭐ 我已核实服务商官方当前页（今天强制刷新过，非缓存）：
· 规范名 = `A-flash`（小写、无版本号）；⚠ 旧名 `X-v4-flash` **仍被接受**，但**对应模型已退役**
  —— 官方逐字：「legacy names … are still accepted, but the corresponding models have been retired,
  their requests are served by the **A-V4.1-Flash** model and billed at the Flash price」
· ⚠ 另一个模型 `X-v4-pro` **仍是规范名**（不用改）
⚠ 现在这 4 处里只有【旧名那一族】：① `llm_client.py` 的 provider 表 `"model": "X-v4-flash"`
② 同文件的**计价表**键 ③ `llm_router.py` 的两处**注释** ④ `config/default.yaml` 的 `model:`
⚠ 另：官方页写「**thinking (default)**」——⭐ 该模型**默认走思考模式**，而本仓代码里另有一句注释说
「`X-v4-*` 是推理模型 —— token 先被推理吃」（⚠ 意思是 token 预算会被思考链吃掉）。

**问 (甲)**：① 该改吗（⚠ 官方说旧名**仍被接受** ⇒ 不改也能跑）？② 若改，**改哪几处**、按什么顺序？
③ ⭐ **该硬编码一个具体模型名，还是引入一层「别名→当前版本」的间接**（⭐ 并说清它各自的失效模式）？
④ ⭐ **计价表**该不该跟着改 —— 而**我量不出本仓那张表的单位**（⚠ 官方是美国美元/百万 token，
而本仓的表注释写「谷价」但没写币种，⚠ 数值量级对不上）⇒ ⭐ 在这种**单位不明**的情况下，
正确动作是什么？⑤ 一个我没想到的维度。

**(乙) 一个「提交前必须全套测试绿」的强制该不该加**
· 现状：**没有**这道强制。一晚两个并行会话各自**提交时是绿的、之后被别人的改动弄红**。
· ⚠ 我已驳「加阻断闸」：**那次红不是提交者造成的** ⇒ 阻断闸会把人**挡在别人的破坏上**，
  而正确处置是「**别动别人的文件**」⇒ ⚠ 那闸会把人推向**改别人的文件**；
  且成本（全套约 3 分钟 × 每次提交）会把人推向绕过（⚠ 本仓有「常红会让所有人对红色脱敏」的判据）。
· ⭐ 我的反建议：判据改成「**全套在【你最后一次改动之后】跑过吗**」（⭐ 差别是**归属**），且**警告优先**。
  ⚠ 但「按归属阻断」**做不到**：本仓**所有会话都提交成同一个 git author**（我实测）⇒ 归属判不出来。
**问 (乙)**：① 我的反建议对吗？② 有没有**既便宜又不可绕过**的第三种形状？③ 一个我没想到的维度。

**(丙) 一个生效中的风控开关的注释**
它有个降级开关（`X=True` 时「只记录不真挡」），⚠ **但实测拨过去也无效**（第二道条件已过期 ⇒ 恒假）。
⚠ 源码**自己写着**这件事（「两重失效叠在一起」），⚠ **但只说它「inert（不被读取）」**，
⛔ **没说「你主动拨到 True 也会失败」**。
**问 (丙)**：该不该把注释补成后者？（⭐ 纯注释、⛔ 不动行为）

**(丁) 一个「拦措辞」的闸**（正则/词表扫描报告文本，命中就拦），它**分不清「断言」与「引用」**
—— 一晚被误拦 5 次，**5 次全是我在【引用】含关键词的原话**。
⚠ 外部意见已给过判词：⛔ 「把出口做便宜」是错的（会把**误拦成本**换成**漏放成本**）·
⭐ 替代架构是「报告**按字段渲染**、闸**只扫断言字段**」· ⭐ 且「**误拦有痛感、漏放无痛感** ⇒
必须**抽样审计『已放行』样本**」。
**问 (丁)**：⭐ 只剩一个抉择 —— **先做架构重构，还是先做「放行样本抽样审计」**？由什么决定？

**(戊) 一处参数：本机某个维护脚本的 SQLite `busy_timeout` 是 5 秒，而同仓其它地方都是 30 秒。**
⚠ 该脚本会对 10GB+ 的库做长写，且并发场景**已真实发生过一次「database is locked」**
（同一次事故把别处都改成了 30 秒）。
**问 (戊)**：⭐ 改成 30 秒够吗，还是该更长/该换别的机制？一句话说为什么。"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 12000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-pending-five-20260926.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-26 深夜）：**五件待裁**（⚠ 甲 = `A60`，用户点名「确保最优」）\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部细节、⛔ 不含任何凭据）。\n"
        "> ⭐ 用户 2026-09-26 逐字：「**仍待你点头清单：都问 deep seek 结合你的思考，A60 动 LLM 确保是最优**」\n"
        "> ⭐ **甲的事实基础是【今天强制刷新过的官方页】**（`cached: false` · `http_status: 200`），"
        "⛔ 不是缓存。\n"
        "> ⚠ 模型名已用 `A-flash` / `X-v4-pro` 代字（⛔ 不写真实产品名，保持抽象化）。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-2000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
