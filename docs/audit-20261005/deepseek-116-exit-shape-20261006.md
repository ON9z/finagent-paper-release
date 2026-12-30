# DeepSeek 咨询（账本行 116 的出口形状）

- 时间：2026-10-06 11:01:01
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，4135 字符

---

## Q1 — ② 是不是第③类解冻（(a)/(b) 分开判）

**(b) 到期日口径：是第③类。** 判据两条同时成立即入类：① `check_date` 的**权威语义**是「该条应被回填之日」（证据：审计器只认它，回填器只按它算）；② 实测该字段有 **5 条落在非交易日**（2699–2703，`check_date`=2026-10-03，国庆休市）。字段值与它自己的语义矛盾 ⇒ 落盘字段错误 ⇒ 「数据一致性 / 错误落盘事故」。**与 2026-10-05 先例同族同型**（日期口径把数值标错，按第③类解冻并修）⇒ 援引成立。

复跑判据（(b)）：
```
python -X utf8 -c "
import pandas as pd,sqlite3
cal=set(pd.read_parquet('<仓内交易日历>').index.strftime('%Y-%m-%d'))
r=sqlite3.connect('file:agent_memory.db?mode=ro',uri=True)
print([(i,d) for i,d in r.execute(\"select id,json_extract(content,'\$.check_date') from memories where category='trade_decision' and id between 2699 and 2703\") if d not in cal])"
```
期望 5 条全非交易日 ⇒ 入类。**判据是「字段值 ∉ 交易日历」，不是「审计器报了 WARN」**——后者只是症状。

**(a) 总体错配：不是第③类，是隐患，只登记。** 第③类字面锚在「**事故**」（已发生）。你的实测「已掉出窗口的到期未回填 = 0」⇒ 该机制下**无一记录真正受害** ⇒ 无落盘错误 ⇒ 隐患。判据：
```
python -X utf8 -c "
import sqlite3
r=sqlite3.connect('file:agent_memory.db?mode=ro',uri=True)
a=set(x[0] for x in r.execute(\"select id from memories where category='trade_decision' and json_extract(content,'\$.check_date') is not null and json_extract(content,'\$.check_date')<=date('now')\"))
w=set(x[0] for x in r.execute(\"select id from memories where category='trade_decision' and json_extract(content,'\$.check_date') is not null and date>date('now','-17 day')\"))
print('out_of_window=',len(a-w))"
```
`=0` ⇒ 隐患。**判据是「差集」，不是「窗口/全量条数比」**——后者恒为常数，永远证明不了受害。

**「只算隐患 ⇒ 不许修，只能登记」——对，但登记要带触发器。** 不修代码 ≠ 什么都不做：在 #117 里落一句 `trigger: 上式 out_of_window>0 ⇒ 自动升格第③类，无需再论证`。⚠ **另一条硬约束：⛔ 不许搭车。** (a) 与 (b) 即便同文件同函数，解冻是**按事件**发的；把 (a) 塞进 (b) 的补丁 = 扩大解冻面，违反「修完自动回冻」。

⚠ 「我全部点头并授权」**不构成**第①类。`MECH-FROZEN` 逐字要求「明确说『允许改机制』」，而本句是对「收口」的授权；上下文里的授权面仍只有「翻状态格/关记录」。⇒ (b) 的解冻只能走**第③类**这条路，不能走「用户授权」这条路。

---

## Q2 — ⑤ 三件的授权面（判据不是结论）

判据先给死：**看 `git diff --name-only` 的前缀决定授权面**——

| 落点 | 授权面 | 判 |
|---|---|---|
| `src/**` | 机制冻结面 | ⛔ 需解冻三类之一 |
| `docs/**`、`*.md` | 描述面 | 可动，但见下 |
| `*.db`（含 `agent_memory.db`） | 生产库 | ⛔ 四类禁区 |
| 账本状态格 | 用户授权面 | ✅ |

**改名（`learn_from_dragon_tiger()`）**：落 `src/` ⇒ 机制面 ⇒ ⛔。且改名是**最劣修法**（调用方/测试/文档全碎）。正修方向应是「改 docstring 标注」或「改实现」，两者同样在冻结面。⇒ 不动。

**改文档（`ARCHITECTURE.md`、`.claude/skills/finagent.md`）**：落 `*.md` ⇒ 描述面，不在四类禁区。**但判据再收一格：若改的是行为描述 ⇒ 可；若改的是接口/契约声明 ⇒ 升格为机制面。** 且**只许「加标注」，不许「改描述」**——把「龙虎榜」改成「涨幅榜」会**消灭证据**（标签已扩散是事实，削掉就追不回）。可做形状：`⚠ 名实不符：实体为深市主板涨幅榜前 20，非 Dragon Tiger Board；见 #119`。

**改那条 insight 文案**：判据 = **该动作是否对运行时库产生 INSERT/UPDATE/DELETE**。可复跑：
```
sqlite3 "file:agent_memory.db?mode=ro" "select id from memories where id=?"   # 能跑通=只读
```
任何改文案必须走 `mode=rw` ⇒ **写生产库 ⇒ ⛔**。且那是**已有历史记录**，改写 = 篡改 + 写库，双重 ⛔。⇒ 唯一合法止损是**在文档层标注**，不在库层动。

---

## Q3 — 116 的出口形状（就地改写，⛔ 不 append）

**顺序硬约束：先落 #117/#118/#119，再翻 116。** 反了就 open 减 1 而无债可追。

**116（原地替换正文，不追加）**：
```
| 116 | 打包行已拆（2026-10-06 第 5 次调查）。① 已修 2026-09-26；②→#117；③ 判为伪需求（词级代
理误判，能力以别名 excess_vs_sector 存在于 src/agent/attribution.py:334），不立行；④→#118；⑤→#119。
原始出处 docs/audit-staleness-20260925/TRIAGE-G6.md:94 | ✅ |
```
**首标记 = `✅`（done）。** 判据：四值定义里 `done` = 「本行职责已终结且无残留动作悬在本行上」。116 的职责**单一且只有一条**——拆包；拆包已可验证完成（3 条 id 落账）。⚠ 若翻 `⏳`，计数器不减，正撞用户发火点；若翻 `📝`，等于宣称「不需要做」，但那三条缺陷明明要做。

**新行模板（逐字段可填）**：
```
| 117 | ② T+N 永久 WARN。(b) 到期日口径[第③类事故，可修]：check_date 写日历日、回填要第 h 个交
易日 ⇒ 假期内报警不可行动。where: <check_date 生成处，待定位；入口=trade_decision 写入路径> +
src/agent/memory_auditor.py。判据: Q1(b) 复跑命令 ⇒ 5 条非交易日。授权: 第③类，援引 2026-10-05。
(a) 总体错配[隐患，仅登记，⛔ 不搭车]：触发条件 = Q1(a) 差集 >0。 | ⏳ |
| 118 | ④ 双计 dimension。where: src/agent/attribution.py::_persist_stats + 唯一读者
cumulative_weaknesses。判据: gate 101==101（真双计）/ signal 428≠529（两总体混标）。 | ⏳ |
| 119 | ⑤ 名实不符。where: src/agent/learn/*.py:4/:41/:107 + learn_from_dragon_tiger()。判据:
API 前 8 code 与 stock_daily 深市主板 change_pct desc 逐位同序。授权: 改名 ⛔(机制面)、insight
文案 ⛔(生产库)、文档标注 ✅(仅加⚠)。 | ⏳ |
```
这一屏自足 ⇒ 满足「不用重读 8500 字符」。

---

## Q4 — 只 append：是，恰恰在制造用户最烦的现象

判据：状态格字符数 **↑** 而 `_state_of(116)` **不变** ⇒ 纯噪声，正是「格越来越长、计数器不动」。⛔ 别写那 3800 字符。

**替代动作**：那 3800 字符**不是 116 的东西**，是 #117/#118/#119 的**正文**。写进各自新行，116 只留索引行（见 Q3）。同一笔动作同时满足：不追记、计数器真减 1、下一个人读到的是分好类的三条。

---

## Q5 — 紧接着做什么（一句话）

**116 落定后立刻 `python -X utf8 scripts/close_admit.py --dry-run` 扫剩余 ~114 条，把过闸的批量翻 ✅，未过闸的只分两桶——「等日期」（写死触发日）与「等人类逐字授权」（写死要哪一句）——不再留任何无触发的 open。**
