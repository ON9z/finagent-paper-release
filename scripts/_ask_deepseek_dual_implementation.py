# -*- coding: utf-8 -*-
"""问 DeepSeek（**第四轮**）：「同一个概念在两处被不同地实现」—— 有没有客观普查法。

⚠ 抽象化提问（⛔ 无项目文件名/id、⛔ 无凭据）· ⭐ 两个字段都收 · 落盘 docs/audit-staleness-20260925/。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深**工程治理**架构师。请**深度思考**，**只给结论，不超过 1200 字**，⛔ 不展示推理过程。

## 背景（已抽象化）

单人维护的日频数据 + 模拟交易系统。⭐ 我照你上两轮给的方法（**修复传播扫描** + **义务存在 = 操作原语 ∧ 风险条件 ∧ 保护缺失**）连做了 6 件修复。

## ⭐⭐ 而我今天所有【真缺陷】都是【同一个形状】——请重点答这一条

把它们摆在一起，我发现**它们不是 6 个不同的 bug，而是 1 个形状的 6 个实例**：

| # | 同一个概念 | 它在【A 处】的实现 | 它在【B 处】的实现 | 后果 |
|---|---|---|---|---|
| ① | 「取多少条」 | `limit = 0` 表示 **全量**（该文件里写了三遍，含注释 `0 = ALL`） | 同一个 `0` 被原样传进 SQL 的 `LIMIT` ⇒ ⭐ **零行** | ⛔ 池子永远空，而调用方报「全都做完了」= **假成功** |
| ② | 「盘后时段结束了吗」 | 函数 `f()` **含 TTL**（我今天加的） | 同一文件另一处**直接读裸标志**（⛔ 绕过 TTL） | ⛔ 同一次运行里两处答案不同 ⇒ 一个不再等、另一个**无限等** |
| ③ | 「随机取样」 | 函数 docstring 自称「**防过拟合的疫苗**」 | 调用方给的池子是「固定序 `LIMIT 500`」⇒ **不是随机** | ⛔ 疫苗只覆盖 **5.8%**，而它**每一秒都看起来在工作** |
| ④ | 「失败要留痕」 | 一半修了（加告警） | 另一半仍是裸 `except: pass` | ⛔ 「失败」与「本来就没信号」不可区分 |
| ⑤ | 「VACUUM 要能等锁」 | 一处加了超时 | 另两处没有 | ⛔ 不等锁 = **从来没生效过** |
| ⑥ | 「未做」的含义 | 注释里「我这半没做」= **待办** | 注释里「未接线」= **有意**（接线是另一件事、要授权） | ⚠ 我把后者也当待办 ⇒ **去查一个刻意不做的东西** |

⇒ ⭐ **我给的共同形状是**：**一个概念在系统里有【两个实现】，两者对「同一个输入」给出不同语义，
而两条路径都「看起来正常」。**

## 请答三问（⚠ 要可执行，⛔ 不要原则）

**① 这个形状有没有【名字】、有没有【已被命名的普查法】？**
⚠ 我给它起的名字是「**双实现语义漂移**」。⭐ 若业界已有更强的名字/方法，请给出来（⚠ 我要能搜前提）。

**② 有没有一条【客观、可批量】的判据，能找出「同一个概念被实现了两次」？**
⚠ 我现在的做法是**靠事故倒推**（⚠ 出一件、查一件），⛔ 这不是普查。
⭐ 我试过按「同一 API 调用点」聚类（⚠ 太宽：一处告警就 711 个）、
⭐ 也试过按「注释自述」（⚠ 精度崩：全仓 78 个候选、抽到的全是「描述已修」）。
**问：有没有第三条路** —— 比如按「**同一个名字/同一个常量/同一个哨兵值**出现在几个地方」聚类？
⚠ 或者按「**同一份契约的两个消费者**」？

**③ 若我只能做一件事来【预防】第 7、8、9 个实例**，那件事是什么？**
⚠ 前提：这套系统里**没有**类型系统、**没有**契约测试、**没有** CI 强制（单人维护）。

## ⚠ 最后一条（⚠ 请你直说）

⭐ 我今天另外学到一条：**「我自己加的注释满足了我自己的判据」** ——
⭐ 我为某处修复加了一段注释，而注释里写着那个参数名；⚠ 然后我把代码里的修复删掉、注释留着 ⇒ **我的闸照样绿**。
⇒ 我改成「判据先剥掉注释再判」。
**问：按你这个思路，我今天这几种「假绿」（注释满足判据 / 喂靶只喂旁支 / 判据读错介质）——
它们是不是也是【同一个形状】的实例？如果是，那个形状是什么？**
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
    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-dual-implementation-20260927.md"
    p.write_text(
        "# DeepSeek 咨询（第四轮，2026-09-27）：「同一个概念被实现了两次」的形状与普查法\n\n"
        "> ⚠ 提问已抽象化。⭐ 用户：「继续推…有什么问题问 deep seek」\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论\n\n" + (c or "（空）") + "\n\n### 推理链\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘", p.name)
    print()
    print(c or rc[-2500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
