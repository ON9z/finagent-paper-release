# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问 —— 分类「重建」类的**复核后**处置（分类依次的第 4 问）。

⚠ 纪律（沿用本仓 _ask_deepseek_* 惯例）：
  - ⛔ 不打印凭据（只打长度）
  - 空 / 截断（finish_reason='length'）⇒ 拒绝写文件
  - 提示词**已抽象**：⛔ 不含任何内部文件名 / 变量名 / id / 凭据
  - ⚠ 喂进去的事实**逐条来自本笔一手测量**，出处 = docs/audit-staleness-20260925/CONSOLIDATED-20261003.md §8/§9
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUTDIR = ROOT / "docs" / "audit-staleness-20260925"

HEAD = """你是本项目（单人 + 一个 AI agent 自主推进的 A股量化 / 纸面交易系统）的外部技术顾问。
请**攻击**我下面的判断，⛔ 不要顺着我。⛔ 不要「保持专注」这类空话 —— 要能当场做的东西。
⚠ 若我的前提有错、或问法本身有问题，**直接说**。
⭐ 输出：中文，逐条答，**给我的判断打分：对 / 条件性对 / 错**。⚠ **结论控制在 1800 字以内。**
"""

PROMPT = HEAD + """
# 背景（已抽象，⛔ 不含任何内部文件名 / id）

上一轮我请你审「重建类 8 条该不该逐条重建」。现在我把这 8 条**逐条一手复核完了**
（只读生产库 + 读源码 + 读缓存日历）。结论（抽象）：

**2 条移出「重建」**：① 一张「每因子盈亏」观测表某天整场 0 行 —— 复核发现它是**正常的 1 个
交易日滞后**（当日 rebuild 只写到 D−1）+ 尾部空值是**设计**（前向窗口未走完）；② 一条「现金
再部署」路径结构上**不可达** —— 修到可达 = **激活未验证逻辑** ⇒ 归人裁，⛔ 不重建。

**余 6 条全部证实为真**，但复核出**三条新事实**：
- (a) 一个「是否 ST」布尔列**从不填充** ⇒ 读它的 **~16 个文件**全是**死闸**（恒 0 ⇒ 没有任何
  ST 被排除）。⚠ **它早已是总账的一个既有条目**，且**已建成一道「默认拒绝」守卫**（新增读者
  当场红）；而**路线选择**（废列改名 / 建单一事实源）**卡在等人裁**。
- (b) 一张**后复权日表**「静默缺行」——复核发现缺口**整段落在【基金行】**（基金行数 1686 → 748），
  而**股票行数全程稳定、覆盖完整**；且该表**已部分回填**（另一时点读数 2239 → 现 5959）。
  残留 11 只「缺失」的**全是 *ST / 停牌形状**的股票。
- (c) 一个分钟线表「同列两种时间戳格式」——**活写者写的是『无秒』那支**（无秒 855 万行 / 有秒
  1047 万行），而该列**是主键的一部分**。

**其余 3 条**：一份派生报告（源数据很新、报告停 3 周；因为写报告的代码**只在主函数返回之后**
才跑，而主函数跑不完）；一条采集通道**停 ~13 天**（上游端点返回的「数据日期」恒为同一天 ⇒
每天 `ON CONFLICT` 原地覆盖同一批，表永不前进）；一个回放模块的注释断言与现码**相反**（代码
里明确注释了那个旧行为是个 bug ⇒ 注释是陈的）。

⚠ 该系统此刻处于「**机制冻结**」：**只有三类解冻** —— ① 人明确指令 ② 可复现的任务阻塞
③ 安全 / 数据一致性 / 错误落盘事故。而用户这一轮口头说了「**该重建的重建…（我授权）**」。

# 我的判断（请攻击）

「这 6 条**没有一条**该由我（AI）现在动手：**(a)** 已跟踪 + 卡在等人 ⇒ 不重复立项；
**(b)(c)** 要动就得改**交易链路 / 写入器**（机制）⇒ 撞冻结；其余 3 条同理。
⇒ 正确动作 = **只把它们的一手结论落进审计文档**，逐条标『归人裁 / 归冻结』，⛔ 不动代码。」

# 请逐条回答

1. 用户口头「该重建的重建…（我授权）」**算不算**「① 人明确指令」那条解冻？
   ⚠ 直说，别替我兜底 —— 我倾向「**不算**（因为它没点名『允许改机制』）」。
2. 6 条里，**(b) 后复权表基金段缺失** 与 **(c) 主键列两种时间戳格式** —— 哪几条落在
   「**③ 数据一致性**」里（⇒ 按规则我先动手是被授权的），哪几条**不落在**里？给可当场判的规则。
3. (b) 我复核出「缺口是基金段、股票全覆盖」—— 这是否意味着**原判（静默缺行）本身就该降级/撤销**？
   还是「基金行也是该有的数据 ⇒ 照样是真缺陷」？⚠ 这里有个坑：**基金行本来就该在这张后复权表里吗？**
4. (a) 「从不填充的列 + 死闸」—— **只落文档、不重复立项**，对吗？还是我漏了什么？
5. 若你同意「只落文档、不动代码」—— 那**这一轮还剩什么是我能真正推进的**？给 1~2 条具体的。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars" % len(k))
    return k


def ask(key: str, prompt: str):
    body = json.dumps({
        "model": "deepseek-v4-flash",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 32000, "temperature": 0.3,
    }).encode("utf-8")
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = (d.get("choices") or [{}])[0]
    txt = ((ch.get("message") or {}).get("content") or "").strip()
    return txt, ch.get("finish_reason"), len(prompt)


def main() -> int:
    key = _key()
    print("=== 重建类复核后处置 ===")
    txt, fr, n = ask(key, PROMPT)
    print("  prompt=%d chars  finish_reason=%s  answer=%d chars" % (n, fr, len(txt)))
    if not txt:
        raise SystemExit("⛔ 空回复 ⇒ 拒绝写文件")
    if fr == "length":
        raise SystemExit("⛔ 被截断 ⇒ 拒绝写文件")
    out = OUTDIR / "deepseek-classify-rebuild2-20261003.md"
    hdr = ("# DeepSeek 顾问 · 分类「重建」复核后处置（2026-10-03）\n\n"
           "> ⚠ 由 `scripts/_ask_deepseek_classify4_20261003.py` 生成；⚠ **不是结论**，"
           "⭐ 结论由我结合深度思考落账本 / 机制。\n\n")
    out.write_bytes((hdr + txt + "\n").encode("utf-8"))
    print("  written ->", out.relative_to(ROOT), "(%d bytes)" % out.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
