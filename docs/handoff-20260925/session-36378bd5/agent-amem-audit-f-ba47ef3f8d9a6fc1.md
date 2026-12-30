# 分片报告：mem-audit-f

> 队：session-36378bd5
> 描述：Audit memory for unverified assertions A
> 分身文件：`agent-amem-audit-f-ba47ef3f8d9a6fc1.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

审计完成。分片 = **299** 个 `finagent-*.md`（`ls .../memory/finagent-*.md | wc -l`）。全程只读，未写/改任何文件。

## 取证通路（可复核）

```bash
# 通路1（主）— 把全部 123 行命中读全
grep -n -E "慢|易封|已死|不稳定|不可用|不存在|不可能|只有.*一条|不支持" finagent-*.md   # → 123 行，逐行读过
# 通路2 — 否定形状
grep -n -E "没有(任何|免费|可用|现成|历史|接口|源|调用|消费|作业)" finagent-*.md
grep -n "从未" finagent-*.md
grep -n -E "(唯一|只有)(的)?(一)?(条)?(路|源|办法|方式|入口|手段|途径|通道)" finagent-*.md
grep -n -E "易(封|挂|超时|死|崩|被)" finagent-*.md
grep -n -E "封禁|黑名单|打死了" finagent-*.md
grep -n -E "跑不通|走不通|死路|不可行|用不了|访问不了|连不上|拿不到|取不到" finagent-*.md
```

## 发现（一行一条）

| 文件 | 行号 | 原文片段（≤120字） | 为什么算未验证（缺什么实测） | 严重度 |
|---|---|---|---|---|
| finagent-theme-engine-leader-dead.md | 44 | 「FinAgent 本就无打板策略, 连板龙头从未进买池, 不存在错杀」 | 买池缺席 = 存在性否定，全文无 query/grep/池快照；且它承载「#284 回避闸不需撤销」的判决（同句又抄进 finagent-overfalsification-review.md:52）⇒ **判错则闸门该撤** | **高** |
| finagent-819-runlog-fixes-20260824.md | 19 | 「日线慢时(**baostock 拖慢**)15:30 资金流跑在日线写完之前, 只匹配 530 只」 | **A34 同形姊妹**。给出了症状（530 只 vs 5191），但把根因归给「baostock 拖慢」无任何耗时实测；同一文件通篇没有 baostock 时延数字 | 中 |
| finagent-handoff-20260901.md | 22 | 「妙想 MCP 家族2/3：**家族1 已死**」 | 裸「已死」，无实测。**且与 [[finagent-miaoxiang-mcp]] 记载冲突**：该文件记 08-31 家族1(P0 研报评级)已落地、09-05 已挂 dashboard 面板+盘后预热+降级链 ⇒ 两记忆不可能同时为真 | 中 |
| finagent-dragon-tiger-seat-gap-fix.md | 16 | 「`fetch_dragon_tiger_seats()` 是**孤儿函数(全库无调用点)**, 席位明细只靠**不稳定旁路**喂, 故系统性滞后」 | 两条：①调用点缺席=否定结论，未贴 grep 命令/结果（[07] 要求换通路复核）；②「不稳定旁路」+「故系统性滞后」是因果归因，无旁路成功率/时延 | 中 |
| finagent-money-flow.md | 28 | 「**push2/push2his**：住宅 IP 连接级风控封禁（`RemoteDisconnected`），**历史回补死路, 勿再硬试**」 | 只有症状类型。缺「连续 N 次成功率」这类判据；同文件 :23 说另一 host「不易封」，两个「封/不封」判断都无可核数字 | 中 |
| finagent-sector-index-precious-metals.md | 30 | 「akshare **无** `stock_board_concept_cons_ths` 成分函数（collect_concept_boards.py 引用了这个不存在的函数 = bug）」 | 函数缺席=否定结论，未贴 `dir(akshare)`/AttributeError。对照：同文件 :32 对 tushare **贴了**报错原文「请指定正确的接口名」⇒ 这条是本文件里唯一没取到证据的一条 | 中 |
| finagent-baostock.md | 65 | 「regime.py 目前只有趋势/宽度/量/波动/**北向(已死)**」 | 括号里裸「已死」，本文件(08-20)无北向实测；且与 09-19 [[finagent-stale-tables-0919]]「伪缺口」定性的口径也不同 | 低 |
| finagent-analyst-rating-factor.md | 16 | 「`report_rc_target` **接口不存在**」 | 出现在一串「实测铁律」里，但只有这条无实测痕迹（同行其余项都有数字/日志名） | 低 |
| finagent-money-flow.md | 23 | 「host `datacenter-web` 独立于 push2his **不易封**」 | 「不易封」是预测型性质判断，无连续请求实测；相邻的「1.8s/5195只」是速度不是封禁率 | 低 |
| finagent-a7-guardian-landing-state.md | 36 | 「`(d)-(j)` 字母编号**在全仓无定义**（§4 引用了它，但没有任何清单）」 | 全仓否定结论，未贴 grep 命令/输出；本文件 :44 自己写了「要跑 `grep -rn` 看赋值而非命中」⇒ 方法在，证据没落 | 低 |
| finagent-web-server-crash-20260824.md | 14 | 「`setup_logging()` **从未被调用**」 | 调用点缺席型否定，未贴 grep（同段还有「崩溃无 traceback」等真观测） | 低 |
| finagent-morning-briefing-fix.md | 16 | 「**无盘前新闻源**…盘前**没有任何**隔夜/盘前新闻采集」 | 采集缺席型否定，无 grep；后被 08-21 修复证伪（新增 `_collect_premarket_context`），属当时未取证的即时判断 | 低 |
| finagent-llm-reliability.md | 23 | 「`sector_performances` 表空（**从未填充**）」 | 表空=DB 状态，全文无 `COUNT(*)`；是幻觉根因链的第一环 | 低 |
| finagent-5-strategies-data-triage.md | 22 | 「①②③=schema墙(**数据不存在,回补救不了**)」 | 「不存在」部分是 schema/空表可查事实，但「回补救不了」是外推判断，无「已穷举源空间」的取证（对照 [[negative-claim-gate]] 的要求） | 低 |
| finagent-sector-index-precious-metals.md | 29 | 「东财 push2.eastmoney.com: **仍** IP/域名级封（`RemoteDisconnected`, 校园网也不行）」 | 「仍」（复发）+「级封」是定性，只有异常类型；无 N 次尝试的成功率 | 低 |
| finagent-mairui-unused-endpoints.md | 20 | 含 `zj` 跌停封单资金=「**全项目唯一源**」 | 「唯一」= 单通路判断，未给穷举依据 | 低 |
| finagent-minute-data-infeasible.md | 18 | 「新浪/腾讯分钟线**同样无深度**」 | 【存疑】同句其余三源都有括号实测（baostock「2016返回0行」、akshare「直连报错」），唯这两源无数字 —— 不能排除是同文件别处的转述 | 低 |
| finagent-qfq-4yr-backfill.md | 37 | 「baostock **宕机/封禁**(周日凌晨, 连打 ~13k 请求触发 ~4000 次封禁)」 | 【存疑】「封禁」是归因（有 13k/4000 计数）；而 [[finagent-10yr-backfill-reverify]] 09-23 订正明写「**「封」是我叠加的**」⇒ 同一措辞在另一文件已被判无依据 | 低 |
| finagent-qfq-resume-skip-bug.md | 19 | 「既慢又**触发封禁风险**」 | 措辞是「风险」不是事实，最轻；仅登记 | 低 |

## 三点必须声明

1. **已知样本的正文残留**：`finagent-10yr-backfill-reverify.md:19` 仍原样写着「baostock 慢易封」（无标注），订正段在 :21-30。**已是你点名的 A34**，此处只记「正文未同步标注」，不算新发现。
2. **不要报的（已按你的规则排除）**：`finagent-baostock.md` 的 5万/天黑名单（自述「通读官网取证」）、`finagent-min-data-infeasible.md:13`（实测报错原文）、`finagent-qfq-4yr-backfill.md:15,33`（**同文件内有 3.9~6.9s vs 38~60s 实测 —— 这条是 A34 的正确对照组**）、`finagent-concept-board-chameleon.md`（:13 自己写明「『全量硬拉不可行』被修正」）、`finagent-pcf-source-availability.md`（:25 明写「**未核**」+ :37 实测订正）、`finagent-no-scheduled-deploy.md`（:12 有 286次/28天 + :14-19 换了通路复核四处）、`finagent-tqsdk-untapped-apis.md`（mtime+DB 计数实测）、`finagent-single-factor-to-composite.md:174`（自己点出「样本量从未实算」）。
3. **覆盖边界**：`没有`(49 文件)/`从未`(32)/`唯一`(106)/`只有`(77) 四组我**只按窄子模式**筛（见通路2），**不是逐行通读** ⇒ 用别的措辞写的单通路/缺失断言不在本次覆盖内。全部结论均为**读出来的**，无一条我替你复算过。

**凭据**：`finagent-miaoxiang-mcp.md:14,16` 含 `em_api_key` 描述与 key 长度，按约束**未摘录任何部分**。
