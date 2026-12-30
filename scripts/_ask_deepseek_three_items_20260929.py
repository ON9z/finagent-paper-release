# -*- coding: utf-8 -*-
"""问 DeepSeek（第五轮）：**三项待办的解决方案** —— 按用户要求「依次」。

① 合并 pytest 的落地（收益已量 4.5 s/次）
② Q_ext 覆盖缺口（独立集上三方都差 ⇒ 真问题是覆盖面）
③ 「16.3 s 是测试本身的实质工作量」⇒ 怎么找出并优化

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-three-items-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。三项**按序**，每项请给「怎么做 + 怎么证明它对了」。

【背景】单人-单机长期自动化系统；一个 Agent 会话式协作多日；无外部 CI。
「机制」= 提交前钩子（一个 36 KB 的 shell 脚本）· 会话启动钩子 · 断言闸门 · 一本账本 · 一个记忆库。

════ 项①：合并 pytest 调用的**落地**（⚠ 收益已量，⛔ 不是猜）════
**现状**（我读了钩子全段）：脚本里有一条测试循环，**逐个测试文件启动一次 python+pytest**，共 **12 个文件**：
```sh
for _grt in t1 t2 … t12 ; do
    if [ -f "$root/tests/$_grt.py" ]; then
        if ! _o=$(cd "$root" && "$PY" -X utf8 -m pytest "tests/$_grt.py" -q 2>&1); then
            _grfail="$_grfail $_grt"          # ⭐ 逐个记谁是红的
            _grout="$_grout
--- $_grt ---
$(echo "$_o" | tail -6)"                   # ⭐ 红了的才把最后 6 行贴出来
        fi
    fi
done
```
**实测**：逐个跑 12 个 = **20,800 ms** · 一次跑 12 个 = **16,277 ms** ⇒ **省 4,523 ms（21%）**。
⚠ 但**一次性跑仍然要 16.3 s** ⇒ ⭐ **那 16.3 s 是测试本身的实质工作量，进程启动只占 ~4.5 s**。
⚠ **硬约束**：① 失败时**必须逐条指名**（现在 `_grfail` 会列出红的文件 + 它的最后 6 行输出）；
② ⛔ 我**不推翻**这个钩子「不加门控、每次提交都跑」的决定（它注释里逐字给了理由：白名单闸对它之外的一切永远沉默；
且曾有「已知会红的样本也被放行」的实伤）；③ ⚠ 它是**安全闸**，改错会让**所有提交失败**、或更坏**闸静默失效**。
【Q1】⭐ 请给**具体的 shell 形状**：一次跑 12 个文件，但**仍然能逐条报出谁红了**（⚠ 怎么从 pytest 输出里可靠地解析？
  ⚠ 注意文件名/参数化 id 里可能有空格、斜杠、中文）。⚠ 以及**失败时该不该回退到逐个跑**（为了拿到每条的上下文）？
【Q2】⭐ 喂靶设计：我打算 ① 干净树跑一次 ⇒ 必绿；② **故意弄红其中一个测试** ⇒ 必须**指名道姓**地拦。
  ⚠ 够吗？**漏了什么**？（⚠ 我特别担心「静默失效」那个方向：闸还在、但它不再拦任何东西。）

════ 项②：独立查询集暴露的**覆盖缺口**（⚠ 比热冷之别更真）════
**背景**：我有一套记忆库（数百个 `.md`，每条一个事实）+ **两份「每会话自动加载」的索引**（散文行，指向各 `.md`）。
我最近把索引做了**热/冷分层**：hot 只放「指针 + 检索键」，散文进 cold。
- 用**从旧索引行生成**的冻结查询集测：hot 大幅胜出（recall 0.47/0.53 → **0.9067**）
- ⭐ 用**独立查询集**（源 = 各 `.md` **自己的 frontmatter `description`**，⛔ 不是索引行）重测：
  ⭐ **旧 A 0.1579 · 旧 B 0.1625 · hot 0.2517** ⇒ **热冷仍胜，但提升从 +0.44 缩到 +0.09**
  ⚠⚠ **而更真的是：三方在独立集上【都很差】**（0.16 / 0.16 / 0.25）
⇒ ⭐ 我的判断：**真问题是【覆盖面与匹配能力】，⛔ 不是热冷之别**（⚠ 独立集指向 437 个文件，而索引只指向约 400 个）。
【Q3】⭐ 请复核这个判断。⚠ 并给**可执行的诊断**：怎么区分「覆盖面缺」与「匹配算法弱」这两个成因？
【Q4】⭐ 若是**覆盖面**缺：我该不该把索引扩成**全量点名**？
  ⚠ 硬约束：索引是**每会话自动加载**的（⚠ 现在 hot 17 KB，而全量清单 96 KB）⇒ ⚠ **扩面 = 加税** ✓
  ⇒ 请给**形状**（⚠ 我能想到的是「热层保证召回，冷层保证完备」这种分工，⚠ 但不确定判据怎么定）。

════ 项③：那 16.3 s 的测试本身 ════
**背景**：12 个测试文件**一次跑**要 16.3 s ⇒ ⭐ 平均 **~1.4 s/文件**。
⚠ 这些测试都在**扫跟踪文件**（读全仓的 `.md`/`.py`、比对账本、检查 0 字节垃圾文件等）。
【Q5】⭐ 怎么**机器地**找出「这 16.3 s 花在哪」？⚠ 给可复跑的命令形状。
  ⚠ 我想到的是 `pytest <file> -q --durations=10`，请判断够不够，并给**在多文件场景**下的做法。
【Q6】⭐ 若瓶颈是「**每次都要重读全仓文件**」⇒ 请给**可执行形状**（⚠ 我要的是「快」且**不牺牲正确性**的方案，
  ⛔ 不接受「加缓存」这种没有失效判据的答案）。

════ 共同约束 ════
· **单人系统，注意力是唯一稀缺资源** ⇒ 便宜可维护，⛔ 不接受「要天天盯」。
· 元规则：**先量再改**·「跑了」≠「数据变了」· ⛔ 不许静默降级。
· ⚠ 我已付代价：**「以有限推全域」**（拿一个来源/实例/样本/代理量推出全域论断，然后当真）·
  ⭐ **「比较」本身没被检查**（我拿 A@输入1 去比 B@输入2，两次都差点报错）·
  **「自编尺子」**（旁边有权威判据时自己造了个未校准的版本）。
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
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）"); print(rc[-600:] if rc else ""); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第五轮）：三项待办的解决方案（⚠ 按用户要求「依次」）\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户逐字：「**相关做好记录，后面依次发给 deep seek，和结合你的深度思考，共同研发解决方案**」。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
