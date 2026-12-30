# -*- coding: utf-8 -*-
"""账本行 116（5 子项打包）—— ②③④⑤ 已全部拿到符号之后，**出口形状**该怎么落。

落盘：docs/audit-20261005/deepseek-116-exit-shape-20261006.md
⚠ 只打印 key 长度，⛔ 不打印值。
"""
import json, re, sys, time, urllib.request
from pathlib import Path

ENV = {}
for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")

Q = r"""# 0. 你的角色

资深量化工程顾问。**只回答出口形状与授权判断**，⛔ 不要复述我的话、不要客套。

# 1. 背景（一句话）

一个单人维护的 A 股量化仓（纸面交易）。账本 571 条，每条形如 `| id | 正文 | 状态格 |`，
权威计数器 `scripts/backlog_status.py::_state_of()` **只读状态格的关记录标记** ⇒ 一行会停在 open 直到有人翻格。

# 2. 现场：账本行 `116` 是一个 **5 子项的打包行**

原始清单出处（我已找到）：`docs/audit-staleness-20260925/TRIAGE-G6.md:94` 逐字
「**116** —— 该条目是一个 5 子项打包行（`_validate_content` 静默丢记忆 / T+N 永久 WARN / 归因无 beta 分解 /
双计 dimension / `trade_learner` 单位与榜单错标）。我只抽核了 3 项…建议队长先拆包再逐项定性。」

**本行自己的规矩（逐字，写在状态格里）**：「⛔ **在拿到符号之前不要拆**」（拆 = 造 4 条没有 `where` 的空行）；
以及「拿到符号的唯一正路是回到产出这 5 个子项的那份原始清单」。

**⚠ 这一行已经被【四次】调查过，四次都停在「未定位」**（2026-09-26 / 09-27 / 10-02 / 本轮）。
今天是第五次，**②③④⑤ 全部拿到了符号**。事实如下（全部一手、可复跑）：

- **① `_validate_content` 静默丢记忆 = ✅ 2026-09-26 已修**（新增 `_reject_reason()` + 三处 `logger.warning`；43 passed）。
- **②「T+N 永久 WARN」= ✅ 已定位，且【订正了本行自己的一处错归因】**：
  本行 09-27 写「② 成因归 `A111`」⇒ **实测不成立**。`agent_memory.db` 里 `trade_decision` 共 87 条：
  `context` 非 dict/None **0** · **缺字段 63** · **字段齐全 24**；今天报警的 5 条**全在【字段齐全】组**
  （id 2699–2703，`signal_date`=2026-09-30、`check_date`=2026-10-03、全 SELL）⇒ **不走 `A111` 那两条守卫**。
  更强的一条：那 63 条**缺字段组合 100% 同一组（四个字段全缺）**，其中带 `check_date` 的 = **0** ⇒
  审计器（只认 `check_date`）对它们**结构性失明** ⇒ **它们永远不产生这条 WARN**。
  ⇒ 真机制两条：(a) **总体错配** —— 审计器扫 `WHERE category='trade_decision'`（无窗口），
  而回填函数 `backfill_tn_outcomes` 扫 `WHERE … AND date >= today-(h+14)` ⇒ 实测**今天 10 条 / 全量 87 条**；
  任何「已到期但 17 天内算不出」的记录 ⇒ 永久 WARN，而它自己给的处方（手动重跑回填）**对它够不着**。
  ⚠ 边界：实测「已掉出窗口的到期未回填条 = 0」⇒ 这半边是**推断**不是实测。
  (b) **到期日口径**：`check_date` 写成 `signal_date + h` **日历日**，而回填要的是**第 h 个交易日**收盘 ⇒
  这 5 条的 `check_date`=10-03（国庆假期内），真结算日是 **10-12** ⇒ 审计器从 10-03 起报警，
  而回填在 10-12 之前**无论如何算不出** ⇒ **报警不可行动，且每逢假期复发**。
  🔧 复跑：`python -X utf8 -c "from src.agent.memory_auditor import MemoryAuditor;print(MemoryAuditor().check_tn_backfill('2026-10-06'))"` ⇒ `{'status':'warn','overdue':5}`。
- **③「归因无 beta 分解」= ✅ 已定性：它的原判据是【词级代理】**：
  原判据逐字 =「期望 `grep -n "beta" src/agent/attribution.py` 非空」⇒ 实测 **0 命中 / rc=1**（864 行文件）。
  ⚠ 两个方向都不牢：**假阴性** —— 该能力以**别名**存在（设计文档逐字列着「相对板块超额」，
  实现于 `:334`、落盘于 `:379` 的 `excess_vs_sector`，且**早于**审计）；
  **假阳性** —— 加一行 `# TODO: beta 分解` 就能变绿而零代码。
  ⚠ 且该模块**自己声明** V1 只填 gate/signal/universe 三列（其余归「Piece 2b」，而 Piece 2b 全仓只出现这一次、从未建）。
  ⭐ 副产品：`excess_vs_sector` 全仓**只有它自己的赋值那一处，0 个读者**（`top_misses` 同）。
- **④「双计 dimension」= ✅ 定位到候选，带实测指纹**：`attribution.py::_persist_stats` 在同一 dimension 下
  既写汇总行（`detail=''`）又写明细行；唯一读者 `cumulative_weaknesses` **只对 gate/execution 排除汇总**、
  **对 signal 两条都留**。实测指纹：2026-09-30 `dimension='gate'` 总 **101 == 子项和 101**（真双计），
  而 `dimension='signal'` 总 **428 ≠ 子项和 529**（**两个不同总体**混在一个标签下）。
- **⑤「`trade_learner` 单位与榜单错标」= 单位半 2026-10-02 已核清（那一列至少三种口径并存；⚠ 修无收益，
  因为源端本就停披露）· 榜单半 = ✅ 本笔已定位**：⭐⭐ **前四次的「未定位」根因是【只 grep 了中文】**——
  「榜单」就在那个文件里，写着**英文**：`:4` 与 `:41` docstring 逐字 `Dragon Tiger Board (龙虎榜)`、
  `:107` 注释 `1. Dragon Tiger Board`。实体 = `learn_from_dragon_tiger()` **名实不符**：
  声明返回 `{symbol, name, buy_amount, sell_amount, net, reason}`（**四个全不产出**），
  实际 GET `push2.eastmoney.com/api/qt/clist/get`、`fid=f3`（涨跌幅）、`fs=m:0+…`（**深市**）⇒ 本笔**只读 GET + 与库内比对**：
  API 前 8 个 code 与 `stock_daily` 深市主板按 `change_pct desc` 的**逐位同序** ⇒ 它是**深市主板涨幅榜前 20**。
  对照组：本仓真正的龙虎榜写者用**另一个端点** `RPT_DAILYBILLBOARD_DETAILSNEW`。
  后果：写入记忆的 insight「主力资金今日买入: …」（importance 0.55）真实语义 = 「深市主板涨幅榜前 20 里主力买入额最高的 5 只」
  ⇒ 选择偏差 + 名实不符，且标签已扩散到 `ARCHITECTURE.md` 与 `.claude/skills/finagent.md`。

# 3. 约束（本仓硬规矩，⛔ 不可动）

- 用户授权面（逐字）只有 **「翻状态格 / 关记录」**；⛔ 不变的四类 = 改权限 · **解冻机制冻结面** · 改 schema · 写生产库。
- `docs/anchor/MECH-FROZEN.md` 回冻 ON：解冻**只有三类** —— **① 人类明确指令 ② 可复现的任务阻塞 ③ 安全/数据一致性/错误落盘事故**；
  「修完自动回冻」。⛔ 不生成待办、⛔ 不新增闸。
- 该文件同时逐字写着：「**人类点名问题 ≠ 解冻，除非明确说『允许改机制』**」。
- 参考先例：2026-10-05 曾把「T+N 把 T+1 收益标成 T+3」按**第③类**（错误落盘事故）解冻并修掉了夹逼那一半。
- 用户本轮指令逐字：「把未收口中（除了观察项目、等日期等等）全部推完并收口，不要浪费时间」+「我全部点头并授权」。

# 4. 我的判断（请证伪或补强）

**J1** 本行**不能关**：②④⑤ 是**三条仍未修的缺陷**（有符号、有实测）。
**J2** 本行**应当拆成 3 条新 id**（每个缺陷一条），理由：本行的规矩只在「没有符号」时禁止拆，而符号现在有了；
且不拆的话，下一个人还得再读 8500 字符才能找到那三条。
**J3** 我倾向**不自己修**那三处（都是生产代码 / 机制面）—— 但我**不确定 ② 是否算第③类解冻**。
**J4** 我最怕的失败模式：这一行**第六次**被调查。所以我想要一句**能被下一个人直接复用**的判据。

# 5. 请你回答（逐条编号，具体到形状与判据）

**Q1** ② 的两半（(a) 总体错配 · (b) 到期日口径）**是否算** `MECH-FROZEN` 的第③类解冻事件
      （「安全 / 数据一致性 / 错误落盘事故」）？⚠ 请分开判 (a) 与 (b)，并各给一句可复跑的**判据**
      来证明它属于/不属于该类。⚠ 特别地：**(a) 我实测「已发生 0 条」⇒ 它算不算「事故」？
      还是只算「隐患」？** 若只算隐患，是否就意味着**不许修**、只能登记？

**Q2** ⑤ 的三件（改名 / 改文档 / 改那条 insight 文案）**分别**落在哪个授权面？
      ⭐ 我尤其不确定：**改一条写进 AI 记忆的文案**算不算「写生产库」？⚠ 请给判据，⛔ 别只给结论。

**Q3** 行 116 的**出口形状**：给我一个**逐字段可填的模板**（⛔ 不要「先拆再逐项定性」这种空话）。
      ⚠ 必须同时满足：① 本行的规矩（拿到符号才拆）② 计数器 `open` 会**真的减 1** ③ 下一个人
      **不需要重读 8500 字符**。⚠ 请明确：**拆完之后 116 这一行本身该翻成什么首标记**（`✅` / `📝` / `⏳` / `🧊`）？
      本仓的判据是「读首标记 + 无标记默认拒绝」，而四值是 `done / not_todo / open / unknown`。

**Q4** 我打算 append 一段约 3800 字符的实测记录到 116 的状态格（⛔ 不翻格、⛔ 不改代码）。
      ⚠ 但本仓有一条**已有实伤**：这种「只 append 不翻格」的追记，会让**格越来越长、而计数器不动**
      —— 而**计数器不动**正是用户本轮发火的点。⇒ **只 append 是不是恰恰在制造用户最烦的那个现象？**
      如果是，请给我**替代动作**（要么这一笔就把 116 处置掉，要么就别写）。

**Q5** 一句话：**这一笔做完之后，我应该紧接着做什么**（⚠ 现场还有约 114 条未收口，而 `close_admit.py`
      这道只读准入闸已经建成并用它关掉了 2 条）。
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
    el = time.time() - t
    ch = resp["choices"][0]
    ans = ch["message"]["content"]
    fr = ch.get("finish_reason")
    print("elapsed=%.1fs finish=%s answer_chars=%d usage=%s" % (el, fr, len(ans), resp.get("usage")))
    if not ans.strip() or fr == "length":
        sys.exit("⛔ 回复为空或被截断（finish=%s）⇒ 不落盘" % fr)
    out = Path("docs/audit-20261005/deepseek-116-exit-shape-20261006.md")
    hdr = ("# DeepSeek 咨询（账本行 116 的出口形状）\n\n"
           "- 时间：%s\n- 模型：deepseek-flash\n- 顾问回复 finish_reason=%s，%d 字符\n\n---\n\n"
           % (time.strftime("%Y-%m-%d %H:%M:%S"), fr, len(ans)))
    out.write_text(hdr + ans + "\n", encoding="utf-8")
    print("落盘:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
