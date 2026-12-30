# -*- coding: utf-8 -*-
"""问 DeepSeek：一个「政策→仓位乘数」的入选门，其兜底分支该怎么修（⛔ 只抽象化后问）。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-212-20260930.md"

Q = """⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。我要一个**取舍判决**。

【场景】单人-单机、长期自动运行的 A 股**纸面**交易系统（非实盘）。
有一条链路：**把「政策新闻」映射成一个仓位乘数 `policy_mult`（0.70~1.10），
与另一个宏观乘数叠乘，作用于【买入量】**。也就是说：**这条门的漏放会直接改变买入多少**。

它的入选门（`_qualify`）**按顺序**判 6 条，任一条不过就丢弃：

```
① dept ∈ {央行, 国务院, 证监会, 财政部}
② category ∈ {monetary, fiscal}
③ |impact_score| ≥ 3.5
④ 文本里出现【外国央行黑名单】任一词 ⇒ 丢弃       # 黑名单是【枚举】18 个写法
⑤ 文本里出现【分析/评论/预期软文标记】任一词 ⇒ 丢弃   # 如「如何」「是否」「或将」「？」「?」
⑥ 【兜底分支】：
     若 any(kw in text for kw in CHINA_ACTION): return True      # 中国特有动作词，如 降准/印花税/专项债/特别国债/赤字率
     若 ("中国人民银行" in text or "央行" in text) and any(kw in text for kw in ("降息","加息")): return True
     return False
```

⭐ **黑名单那一段自己的注释逐字写着**：
「外国央行黑名单（**用于「央行+降息/加息」分支排除外资央行误判**）」
⇒ 即：④ 的**存在目的**就是**给 ⑥ 的第二条兜底做排除**。

【我实测到的问题（一手，直接调那个函数扫了全量输入）】
在全部 **591** 条历史输入里，**只有 3 条通过**（⇒ 门总体有效，挡掉 99.5%），
⚠ **而其中 2 条是外国央行**，它们**都是被 ⑥ 的第二条兜底放行的**：

- 「澳新银行预计**澳大利亚央行**将于11月加息25个基点至4.6%」
  —— ⚠ 黑名单里写的是「**澳洲联储**」，而文章写的是「**澳大利亚央行**」⇒ 枚举没覆盖
- 「**高市政府**支持央行近期加息」（⚠ 高市＝日本首相）
  —— ⚠ 黑名单里根本没有这个写法 ⇒ 枚举没覆盖

⇒ 两条都含「央行」且含「加息」⇒ **兜底放行**。

【请你判】
Q1. 这个缺陷的**性质**是什么？请在下面三个里选一个并说明：
    (a) 是「黑名单枚举不全」⇒ 补几个词就行；
    (b) 是「**兜底分支的形状错了**」——它自己声明要「排除外资央行」，却把判据写成
        「文本里含『央行』」这种**几乎必然为真**的形式 ⇒ 修法应是**换形状**而不是补词；
    (c) 两者都是，但**先修哪个**有优先级。
Q2. 若按 (b)，请给**最小修法**：⭐ 要能兑现它自己那句注释（「排除外资央行误判」），
    ⛔ 不要引入需要维护的词表（⚠ 我已经实证：枚举会漏）。请写出**判据的形状**（伪码即可）。
Q3. ⚠ **一个我拿不准的语义问题**：外国央行的货币政策（如美联储加息）**确实会影响 A 股**。
    那么「**一律丢弃**」是不是本身就错了？是否应改成「**分国别/分权重**」而不是丢弃？
    ⭐ 请判：**在「本系统只有 3 条历史通过样本、且从未成交过」这个前提下**，
    做「分国别加权」这种**设计扩展**，是**值得**还是**过早**？
Q4. 我漏了什么？

【约束】单人维护，注意力是唯一稀缺资源；⛔ 不接受「要天天盯」；⛔ 不许静默降级。
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）")
        print(rc[-600:] if rc else "")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-30）：政策入选门的兜底分支该怎么修（`#212`）\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 顺序按用户授权：**先检索（网络/文献/开源）→ 再问 DeepSeek → 最后我的深度思考**。\n"
        "> ⚠ 检索通路记录：**两次都失败/无关**（general 那次返回字典词条；papers 那次返回 5 篇无关论文）\n"
        ">   ⇒ ⛔ **不写成「没有文献」，只写「通路没给出可用证据」**（本仓：工具层降级≠对象不存在）\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
