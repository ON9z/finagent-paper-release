# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十四轮）：**一条「死代码」条目该怎么办**（⚠ 用户常设授权后的第一次裁决）。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ **我喂它的全是本轮当场 grep 出来的**（⛔ 非推断）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-87-verdict-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【场景】单人-单机长期自动化系统（Python）；一个 Agent 做维护；一个人是唯一裁决者；
⭐ **人刚刚给了常设授权**：「遇到待裁决、设计等问题，你先分析 → 顾问 → 深度思考 → **决策后执行**」✓

════ 一、这条待裁项是什么 ════
⭐ 一条账本条目，**正文只有一句**：「某函数是不可达死代码（**某属性 `X` 从未赋值**）」✓
⚠ 它列的【做完判据】是二选一：
  ⭐ **⑴ 删掉那条不可达分支**（判据 = `grep -c "self\.X"` **归零** 且 那个函数的调用仍在）
  ⭐ **⑵ 给它赋一个真值并说明语义**（判据 = `self.X` **有赋值点** 且 有一条测试断言那条路径真的会走）
⚠ **而它自己写「本笔⛔ 不动（改交易链路 ⇒ 归用户点名）」** ⇒ ⭐ **现在归我了** ✓

════ 二、我当场 grep 出来的（⚠ 全部实测，⛔ 非推断）════
⭐ **`self.X` 在被怀疑的那个类里【只命中 2 处，而两处都是另一个方法 `self.X_something(...)`】**（⚠ **同名前缀的另一个方法**，⛔ 不是该属性）✓
⭐⭐ **而那条路径真正用的是 `obj.X.commit()`** —— ⚠ `obj` 是**传进来的另一个对象**（⛔ 不是 `self`）；
  ⭐ **调用点也是 `obj.X.commit()`** ✓
⭐⭐ **而 `obj.X` 【有赋值】**：那个对象的类里逐字 `self.X: Session = get_session()` ⇒ ⭐ **那条路径【能跑】** ✓
⚠ 另：全仓搜那个属性名，**那个类是唯一一个没有赋值点的**（⚠ 而它也不用它）✓

════ 三、我的判断（⚠ 请你压力测试）════
⭐ **本条判据【指错了对象】** ⇒ ⚠ **「不可达死代码」这个结论【未被它的判据支撑】** ✓
⚠ 而 **「真的不可达」这种事【本来就难判】** —— ⭐ 我搜到的公开材料里，
  能被机器判的**只有语法级**（🌰 return 之后的语句）；⭐ **语义级（「这条路径会不会被走到」）
  需要全程序分析，且一般不可判定** ⇒ ⚠ **所以我倾向：⛔ 不要声称「它不可达」** ✓

════ 问题 ════
【Q1】⭐⭐⭐ **这条该【撤回】，还是该【补证据】，还是【改成别的形状】？** ⚠ 请**选一个 + 给判据**（⛔ 不接受「看情况」）。
  ⚠ 若选「补证据」：⭐ **在一个不可判定的问题上，「证据」长什么样才算够？**
【Q2】⭐⭐ **「不可达死代码」这类断言，在本场景（单人、无 CI、只有文件系统）里，
  该怎么写才【可复跑 + 不会被下一轮推翻】？** ⚠ 请给形状（🌰 是不是该改成
  「**在 N 条已知入口里，没有一条走到它**」+ 列出那 N 条？）✓
【Q3】⚠ **这条的【老账】**：⭐ 它已经挂了很久，而**它卡住的原因**是「判据指错对象 + 改动归用户」
  ⇒ ⭐ **请给一个不依赖「有人来改代码」的收口形状** ✓
【Q4】⚠ **为假条件**：什么观察会证明「撤回它」是错的？

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级。
· ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
  「**判据的粒度不得粗于事实的粒度**」·「**只给诊断不给判据的条目【结构上永远关不掉】**」·
  「**存在 ≠ 有意**（代码库是沉积层，⛔ 注释不算设计证据）」。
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
        "# DeepSeek 咨询（2026-09-29 · 第二十四轮）：**一条「死代码」条目该怎么裁**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户常设授权逐字：「**遇到待裁决、设计等问题……决策最优后执行。（我授权）**」\n"
        "> ⚠ **我喂它的全是本轮当场 grep 出来的**（⛔ 非推断）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
