# -*- coding: utf-8 -*-
"""116 出口形状 v2 —— 拿【新实测】复核上一轮顾问的两个结论（⚠ 其中一个我实测推翻了）。
落盘：docs/audit-20261005/deepseek-116-exit-shape-v2-20261006.md
⚠ 只打印 key 长度。
"""
import json, re, sys, time, urllib.request
from pathlib import Path

ENV = {}
for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")

Q = r"""# 0. 角色
资深量化工程顾问。上一轮你就「账本行 116 的出口形状」给了答案。**本轮只做三件事**：
① 复核我实测推翻你的那一条；② 修正一个你没被问到、但会让你的方案直接失败的事实；③ 给最终可执行形状。
⛔ 不要客套、不要复述。

# 1. ⭐ 我的新实测 —— 它推翻了你 Q1(b) 的结论

你上一轮判：**(b) 到期日口径 = `MECH-FROZEN` 第③类（错误落盘事故）**，判据是
「`check_date` 字段值 ∉ 交易日历 ⇒ 字段值与其语义矛盾 ⇒ 落盘错误」。并给了复跑命令，期望「5 条全非交易日 ⇒ 入类」。

我照你的判据跑了，但**把口径从「那 5 条」扩到【全部 24 条】**（⛔ 只量 5 条 = 我按结果挑的子集）：

```
交易日 9  /  周末 12  /  工作日但非交易日(假日) 3        （分母 = 有 check_date 的 trade_decision = 24）
⇒ 非交易日 = 15 / 24 = 62.5%
```

`check_date` 的生成处逐字是 `reflector.py` 的 `check_date = (target_date + timedelta(days=tn_horizon_days)).isoformat()`
—— 即 `signal + 3` **日历日**。⇒ ⭐ **它落在周末的概率按构造就是 2/7，而实测 62.5% 更是远超**。

**我的判断**：一条判据若把**过半数**的行判成「落盘错误」，那它描述的是**设计常数**，⛔ 不是**事故**。
⇒ ⭐ 因此 **(b) 也不是第③类，只是隐患/口径缺陷**，⛔ 不许据此解冻。⚠ 请判我对不对，并给判据。

⚠ 如果你同意，那么**② 的两半 (a)(b) 都不入第③类** ⇒ **我这一笔不许改任何代码**，
只能登记 + 请裁 —— 而这一行已经被调查**五次**了。

# 2. ⚠ 一个会让你的方案【直接失败】的事实（你没被问到，但必须知道）

你 Q3 让我「先落 `#117`/`#118`/`#119`，再翻 116」。**这三个编号全部已被占用**（我 grep 了账本）：

- `117` = `weekend_pipeline` 无 timeout + 交易日 fallback + 按端口杀进程（**已收口**）
- `118` = `migrate_cache` 在弱校验下删源 JSON（**已收口**）
- `119` = `optimize_db`/`vacuum_db` 单库锁失败即中止全部（**已收口**）

⚠ 本仓有**编号空间撞车**的实伤史：撞车后**按编号自动动作会静默串味**（把 A61 归一成 #61 产生 16 条假阳性）。
⇒ 新号必须【当场实测为空】。

**现状（我实测）**：纯数字 id 共 234 个，最大 **213**；缺号里有 `124`（已实测 0 命中）。
⚠ 而 `125` / `126` / `127` **各已被占用**（各 1 命中）。
⇒ ⭐ **本仓的编号不是「取 max+1」**。请给我一条**编号选取规则**（⛔ 不许「随便挑一个空号」）。

# 3. ⚠ 第二个你没被问到的事实：你 Q5 给的那条命令【不存在】

你 Q5 写「立刻 `python -X utf8 scripts/close_admit.py --dry-run` 扫剩余 ~114 条，把过闸的**批量翻** ✅」。
实测该脚本的 CLI 逐字只有：`[--id ID] [--row ROW] [--probe PROBE] [--text-file TEXT_FILE] [--selftest]`
⇒ ⛔ **没有 `--all`、⛔ 没有 `--dry-run`、⛔ 没有批量翻格能力**（翻格只走 `_ledger_edit.py`，**一条一条**）。

⚠ 而且用户逐字保留过一条边界：「**⛔ 不批量关，一条一条**」。
⇒ ⭐ 请把你 Q5 的建议改成**在这条 CLI 与这条边界下真能执行的形状**。

# 4. 约束（不变）
- 授权面（逐字）：只有「翻状态格 / 关记录」；⛔ 改权限 · 解冻机制冻结面 · 改 schema · 写生产库。
- `MECH-FROZEN` 回冻 ON；解冻只三类：① 人类明确指令（须逐字「允许改机制」）② 可复现任务阻塞 ③ 安全/数据一致性/错误落盘事故。
- 用户逐字：「⛔ 不批量关，一条一条」。

# 5. 请你回答（逐条编号，⛔ 要形状与判据，不要结论）

**Q1'** 我第 1 节的推翻对不对？请给**一句话的可复跑判据**（形如「分母 = X，命中率 > Y ⇒ 判为设计常数而非事故」），
       ⛔ 并说明**在什么输入下你的这条判据会给出相反答案**（我要它双向可证伪）。

**Q2'** 若 (a)(b) 都不入第③类 ⇒ **116 这一笔在【不改任何代码】的前提下能做到的最强处置是什么？**
       ⚠ 给我**逐字段可填**的两样：㈠ 116 那一行**翻成什么首标记**（四值是 done/not_todo/open/unknown）；
       ㈡ 那三条待裁缺陷**落到哪里**（新行？一张待裁文档？都要？）—— ⛔ 不要「先拆再逐项定性」这种空话。
       ⚠ 硬约束：① 计数器 `open` 要**真的减 1** ② 下一个人**不需要重读 8500 字符** ③ ⛔ 不批量关。

**Q3'** 给我**编号选取规则**（第 2 节）。⚠ 本仓实测：不是 max+1，且已有撞车实伤。

**Q4'** 我打算**在 116 原格里就地改写**（把 8500 字符旧格【逐字】移进本行第 2 格归档，状态格换成索引行；
⚠ 本仓对 #86/#152 就是这么做的，工具是 `_ledger_edit.py update-cell --col 2` 然后 `update-cell --set-lead`）。
       ⚠ 但 `update-cell` 是**破坏性**的。请判：**这个就地改写 + 归档，是否比「新建 3 行、116 只加一行指针」更差？**
       ⛔ 给判据，不要结论。

**Q5'** 一句话：**这一笔执行完之后，我下一步该做什么**（⚠ 现场还有约 114 条未收口，准入闸 `close_admit.py` 只支持一条一条）。
"""


def _key():
    k = ENV.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def main():
    k = _key()
    print("provider=deepseek model=deepseek-flash  key_len=%d  prompt_chars=%d" % (len(k), len(Q)))
    body = {"model": "deepseek-flash", "max_tokens": 32000, "temperature": 0.3,
            "messages": [{"role": "system", "content": "你是资深金融量化工程顾问，回答用中文，给可执行的形状与判据，不要客套。"},
                         {"role": "user", "content": Q}]}
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + k})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode())
    ch = resp["choices"][0]; ans = ch["message"]["content"]; fr = ch.get("finish_reason")
    print("elapsed=%.1fs finish=%s answer_chars=%d" % (time.time()-t, fr, len(ans)))
    if not ans.strip() or fr == "length":
        sys.exit("⛔ 回复为空或被截断（finish=%s）⇒ 不落盘" % fr)
    out = Path("docs/audit-20261005/deepseek-116-exit-shape-v2-20261006.md")
    out.write_text("# DeepSeek 咨询（116 出口形状 v2 —— 复核上一轮）\n\n- 时间：%s\n- finish_reason=%s，%d 字符\n\n---\n\n"
                   % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)) + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
