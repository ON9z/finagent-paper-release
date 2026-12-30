# -*- coding: utf-8 -*-
"""问 DeepSeek（第十二轮）：**把「等你点头」的 58 条【聚类成片】**（⚠ 顾问 Q1 的核心）。

⚠ **脱敏**：标题里的**路径 / 文件名 / 表名 / 模块名**先被替换成占位符（`<PATH>` / `<FILE>` / `<TABLE>` / `<MOD>`），
  ⛔ 不含凭据、⛔ 不含用户数据。⚠ 替换规则见 `scrub()`，⚠ 它是**白名单式**的（只替这些形状，⛔ 不猜）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-cluster-waiting-20260929.md"


def scrub(s: str) -> str:
    """⚠ 只替【有明确形状】的标识，⛔ 不猜、⛔ 不删内容。"""
    s = re.sub(r"\b[\w./\\-]+\.(py|json|md|db|ya?ml|bat|ps1|sh|txt|csv)\b", "<FILE>", s)
    s = re.sub(r"\b(src|docs|scripts|tests|logs|data|config|generated_factors)[/\\]\S*", "<PATH>", s)
    s = re.sub(r"\b[a-z_]{3,}(_[a-z_]{2,}){1,}\b", "<MOD>", s)      # snake_case 标识符
    s = re.sub(r"\b[A-Z][A-Za-z0-9]{3,}\b", "<SYM>", s)             # CamelCase 符号
    s = re.sub(r"\d{4}-\d{2}-\d{2}", "<DATE>", s)
    return s


def build() -> str:
    rows = json.loads((ROOT / "logs" / "tmp" / "_waiting_ids.json").read_text(encoding="utf-8"))
    lines = []
    for r in rows:
        lines.append("- %s | %s" % (r["id"], scrub(r["desc"])[:150]))
    items = "\n".join(lines)
    return """⭐ 直接给 **JSON**，⛔ 不要任何解释文字、⛔ 不要 markdown 代码块围栏之外的话。

【场景】单人-单机长期自动化系统；一个人类是唯一的裁决者；注意力是唯一稀缺资源。

【这些是什么】下面 **%d 条**，每一条都**在等这个人点头**（⛔ 没有别的出路 —— 不看就永远不会被裁）。
⚠ 它们现在被一次性丢给人看：**看 58 条 ⇒ 不可能**；**只看计数 ⇒ 等于没有入口**（看不清身份）。
⭐ 所以要把它们**聚类成【片】**：**一次点头能裁掉一整片**。

【要求（⭐ 这几条是硬判据，⛔ 不符合就等于没做）】
1. ⭐ **片的粒度 = 「一次点头动作」** —— 同一片里各条，人**做同一个动作**就能一起处置
   （🌰 「批准关闭」「选 A 还是 B」「确认风险后放行」「给一个数值」）。
2. ⭐⭐ **片名必须是【判定式】** —— 读片名就知道**要点头的是什么**
   （✅「批准关闭这 12 条已完成项」· ⛔ 禁止「其他」「杂项」「各种」这类片名）。
3. ⭐ **覆盖闭合**：**每一条都必须出现在【恰好一个】片里**（⚠ 不许漏、不许重复）。
   ⚠ **提不出动作的 ⇒ 放进 `"unclustered"`**（⛔ 别硬塞）。
4. ⭐ **片的条数分布**：**每片 3~15 条**（⚠ 少于 3 条不值得成片；多于 15 条说明粒度太粗）。
5. ⚠ **`effort` 字段**：给每片标 `low` / `medium` / `high` —— **人做这个动作要花多少注意力**。

【输出格式（⭐ 只输出这个 JSON）】
{
  "slices": [
    {"name": "<判定式的片名>", "ids": ["<id>", ...], "effort": "low|medium|high",
     "one_action": "<一句话：人要做的【那一个】动作>"}
  ],
  "unclustered": ["<id>", ...]
}

【待聚类的 %d 条（⚠ 标识符已脱敏成占位符）】
%s
""" % (len(rows), len(rows), items)


def main() -> int:
    Q = build()
    # ⚠ 自核：脱敏后不该再出现真路径 / 真模块后缀
    leaks = re.findall(r"\.py\b|\bsrc/|\bdocs/|\bscripts/", Q)
    if leaks:
        print("⛔ 脱敏后仍见标识：%s ⇒ 拒发" % sorted(set(leaks))[:6]); return 3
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
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第十二轮）：**把「等你点头」的 58 条聚类成片**\n\n"
        "> ⚠ **脱敏**：标题里的路径 / 文件名 / 符号 / 日期先被替换成占位符（`<PATH>` / `<FILE>` / `<MOD>` / `<SYM>` / `<DATE>`）；\n"
        "> ⛔ 不含凭据、⛔ 不含用户数据。⚠ 替换是**白名单式**的（只替这些形状，⛔ 不猜）。\n"
        "> ⚠ 用户逐字：「**你和deepseek共同研发直到最优**（…）**加快研发进程！**」\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
