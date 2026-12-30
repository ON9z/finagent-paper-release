# ① 指令① 收口：**名册腿 + 权威源腿**已实测闭合；真缺口 = `dead`→`filter` 迁移**没有承运的判据**

> **产出者**：Agent ｜ **写入时刻（进程自取，⛔ 非手写）**：`2026-10-15 02:25:05 +0800`
> **性质**：**只读**复核 + 一次实测判据。⛔ 未改 `src/` · ⛔ 未改冻结件 · ⛔ 未写生产库 · ⛔ 未提交 · ⛔ 期货不碰。
> **触发**：Stop 钩子逐字点名「锚点自陈『⚠ ① 域 = 本会话 4 活行 + 10-11 §38–§49；⛔ **未重跑 34 条名册全集**』」。

## §1 名册腿 —— hook 点名的「34 条名册全集」，实测**已闭**

缺口出处逐字 `docs/audit-20261011/falseneg-audit-20261011.md:1546`：
「34 条候选中文件名只覆盖 11 | ⚠ 已补审下界 4 条（全非 FN）；**剩 19 条待下一批**」，
名册定义 `:1419` = `ls finagent-*.md | grep -iE "dead|falsif|no-|zero|fail|never"`。

⭐ **重算（⛔ 不抄「19」那个 10-13 快照）**：`falseneg-audit` §44–§49 已把这批吃掉 ⇒ 差集 = **0 条**。

| 量 | 值 | 怎么算的 |
|---|---|---|
| `finagent-*.md` 总数 | **324** | `MEM.glob` |
| 名册（重跑那把 grep） | **26**（⛔ 非 34 —— 11 天里**改名**过 ⇒ 名册【漂移】） | `roster_diff.py` |
| 名册里被任何 audit 具名引用的 | **26 / 26** | 去 `finagent-` 前缀后对 4 份 audit 全文匹配 |
| ⭐ **未判余量** | **0** | 同上 |

⚠ **本笔途中坏了两把量具（记下来，准则 08/10）**：
1. **前缀匹配**：审计件里写的是**去掉 `finagent-` 前缀**的名字（`composite-no-increment-float32`），而我按**全名**匹配
   ⇒ 一度报出「**11 条待判**」的**假缺口**（其中 `st-gate-dead`/`crocodile-zero-buy-rootcause` 等 7 条**逐字就在 §44/§45 的表里**）。
   ⇒ 判据：**同一对象在两个工件里可能有不同写法，匹配串必须两个方向都试**（准则 22 的同族）。
2. **关键字代理判为恒真**：我写了「A 栏 41 条里缺它自己判据要件的行」= **41/41 全红** ⇒ 一个把**全部**对象判「坏」的检查，
   与「全部判好」一样**不携带信息**（准则 06：问「这个检查在什么输入下会成立？」答不出 ⇒ 恒真/恒假）。**已弃用该探针**（准则 16：代理双向都错）。

## §2 权威源腿 —— 三本册**当场复现**（⛔ 不靠文件名）

| 册 | 读数 | 复现命令 |
|---|---|---|
| DB `factor_registry` | 50 行：`dead`=32 · `untested`=11 · `observing`=5 · `wired`=2 · ⭐**`filter`=0** | 见 §4 |
| `docs/falsified-registry.md` | **249 行 / 57556 B** · 入库 **85** = A 真死 **41** · B 有条件活 **27** · C 证据不足 **17** | `wc -lc` + 表头 |
| `src/agent/factor_registry.py` `DEAD_EVIDENCE` | 键数 **32**（= DB `dead` 数，两侧同） | 见 §4 |

⭐ 三册读数与 `:2007`（§58）**逐字同** ⇒ 权威源**无漂移**。

## §3 ⭐ 真缺口：`falsified-registry.md` B 栏 = ① 的**结论表**，而它**没有机器落点**，迁移也**没有承运的判据**

### (1) 该表 §0 **逐字就是 ① 的问法**（2026-09-13/14 产，⛔ 非我新发现）

> **① 单变量证伪谬误** ｜ **② 只认「正向选股」为活**：反向/回避/理解层/窄而真都必须单独计价 ｜ **③ 代理≠维度**

它自己的**分栏判据**亦逐字①形：「**A 真死** = 四问全过 + 多因素边际不显著 + 多执行方式全负 + 反向也≈0」·
「**B 有条件活** ★ **本栏最容易被误归「死」**」·「**C 证据不足 = 不该当结论用**」。
⇒ ⭐ **因子域的 ① 早已做过，产物就是这张表**。§5 还逐字列了「最容易被误归死的前 5 条」。

### (2) ⚠ 它的**消费面 = 0 个解析器**

`grep -rln "falsified-registry"` 命中 6 个码文件 —— **逐处读，全是注释 / docstring / 状态串**：
`composite_definer.py:40/46/47`（注释 + 状态字符串）· `factor_backtester.py:223`（注释）· `factor_library.py:461/554`（注释）·
`proxy_family.py:142`（docstring）· `_amihud_capacity_probe.py:5` / `_amihud_capacity_readonly.py:70`（docstring/字面量）。
⇒ ⛔ **无一处 `read` / `parse` 该文件**（准则 09：接线 ≠ 生效）。

### (3) ⭐⭐ B 栏里「**排除/回避过滤器**」那一族，在**唯一被机器消费的态表**里仍坐 `dead`；而 `filter` 是空的

| B 栏条目（本表自己判**有条件活**，逐字） | 本表给的活法 | DB `state` |
|---|---|---|
| **★4 `sector_rel_ret`** | 「**单边负向过滤器(真信号)**」· NWt −8.4 · 越窄越强 | **`dead`** |
| **B16 `gap`** | 「低开 = **排除过滤器**」「**过滤器用法(非 long α)**」 | **`dead`** |
| **B17 `debt_to_asset`** | 「高杠杆 = **排除过滤器**」「**排除项用法**」 | **`dead`** |
| **B18 `super_large_flow`** | 「资金流净流出 = **规避过滤器**」「非 long α」 | **`dead`** |
| B5 `main_net_flow` / `moneyflow_surge` | 「负α**唯一用法=排除项**」⚠ **但 B5 自陈已落 #30 闸** ⇒ 已另有承载 | **`dead`** |
| B15 `hot_north` | 「游资+北向拥挤 = 规避过滤器」 | ⛔ **不在 `factor_registry` 表里** |

⭐ `FILTER` 态是 **2026-09-25 专为这件事建的**（`factor_registry.py:82`，`:66` 自陈动机），
且它**有真消费者**（`check_summary_consistency.py:119` 计入 `atomic`；`_spike_dead_symmetry.py:196` 分支 `st in (DEAD, FILTER)`）
⇒ **落点是通的，只是空的（0 成员）**。

### (4) ⭐⭐ 决定性：**没有任何闸会因「该落 `filter` 的落了 `dead`」而变红**

`scripts/check_summary_consistency.py:140` 逐字：

```python
covered = dead_names | filter_names          # :138 dead_names · :139 filter_names
if covered != set(DEAD_EVIDENCE):            # :141 只对【并集】对账
```

⇒ 闸只要求「**在 dead 或 filter 里**」，⭐ **不区分哪个是哪个**（`:136` 自陈「零行 `FILTER` 时本式逐字等价于旧式 ⇒ **零行为变更**」）。
⇒ **`dead` → `filter` 的迁移是「哑的」**：迁了不变红，**不迁也不变红**。

### (5) ⇒ ① 的最终形状（措辞强度 = 证据强度）

- ⛔ **不存在「被判死但其实是对的」的新条目**（§1 余量 0 · §2 权威源无漂移）—— 这与 10-13 §45「新确证假阴性 = 0」同向。
- ⭐ **存在一个【落地缺口】**：B 栏（= ① 的结论表）里那一族「**回避/排除过滤器**」，**只以 markdown 存在**：
  ① 无人解析它（§3(2)）；② 机器面上它们是 `dead` 而专为它们建的 `filter` 是空的（§3(3)）；
  ③ ⭐ **且没有任何闸在检查这件事**（§3(4)）。
- ⇒ 按准则「**一条不在自动通路上的断言 = 不存在**」，对系统而言这些「有条件活」**等于不存在**。
  ⚠ 而「本应该是对的，却导致失败」的**机械形态**正是：**它们本应以 `filter` 参与排除逻辑，实际在机器面上是 `dead`。**

- ⚠ **未核（准则 08，⛔ 不写成结论）**：这些「实坐 `dead`」是否**实际造成决策损失**（有没有下游按 `dead` 把标的从「可回避」名单里剔掉）——
  **我没量**。⚠ 且已知 `_spike_dead_symmetry.py` 把 `DEAD|FILTER` **合支** ⇒ 至少那一个消费者**不受影响**。

## §4 判据（整节可复跑 · ⛔ 只读）

```bash
# (1) 名册腿：名册 = 26 条，未判余量 = 0
python -X utf8 logs/tmp/_goal1/roster_diff.py            # 应打印「去前缀后被 audit 提及 = 全部」= 0 条待判

# (2) 权威源①DB（应 dead=32 · untested=11 · observing=5 · wired=2 · filter=0 · 共 50）
python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('SELECT state,COUNT(*) FROM factor_registry GROUP BY state').fetchall())"

# (3) 权威源②falsified-registry（应 249 行 / 57556 B · 85 = 41+27+17）
wc -lc docs/falsified-registry.md && sed -n '5p' docs/falsified-registry.md

# (4) ⭐ 本笔的核心判据：B 栏「过滤器族」是否已落 filter —— 今天必红
python -X utf8 -c "
import sqlite3
c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True)
s=dict(c.execute('SELECT factor,state FROM factor_registry'))
SHOULD_FILTER=['sector_rel_ret','gap','debt_to_asset','super_large_flow']   # falsified-registry B4/B16/B17/B18 逐字
bad=[(f,s.get(f)) for f in SHOULD_FILTER if s.get(f)!='filter']
print('应落 filter 却非 filter 的 =',bad)
assert not bad, 'B 栏过滤器族未落 filter 态'
"
# 今天预期：AssertionError（4 条全坐 dead）—— 这正是【还没做】的证据，⛔ 不是脚本坏了

# (5) 消费面：falsified-registry.md 无解析器（6 处引用全为注释/状态串）
grep -rn "falsified-registry" --include=*.py src/ scripts/ | grep -vE ":#|:\s*#|\["|'"
```

## §5 待裁（**可复制短句** · 用户 2026-10-08 规矩）

> **把 `factor_registry` 里这 4 个因子从 `dead` 改成 `filter`：`sector_rel_ret`、`gap`、`debt_to_asset`、`super_large_flow`（依据 `docs/falsified-registry.md` B 栏 B4/B16/B17/B18 逐字判「排除/回避过滤器」）。**

⚠ 为什么**必须点名**（⛔ 我不能自行做）：`src/agent/factor_registry.py:78-90` 自己逐字写着
「**把因子从 `dead` 挪进 `filter` 是【写生产库】⇒ 需用户逐条点名**」。⛔ 用户 2026-10-07「存量回补不再点名」那条授权面**只含**已 characterized 的回补，
其边界逐字仍含「schema/权限/**机制面**」⇒ 本动作在边界外。

## §6 局限

- ⚠ §1 的「名册」本身是**坏量具**：它只能找**文件名**含标记词者，而实测 audit 真判过的 `finagent-*` 里**有 51 条不含**那些词
  （反方向差集）⇒ **「名册余量 0」⛔ 不等于「全部负判决已判完」**，只等于「这一把 grep 的域已判完」。
  真正的「全部」只能靠 §2 那种**权威源枚举**（DB / 表 / 记忆全文），而**记忆全文那一腿我未做**（323→324 个文件逐条读 = 另一个量级）。
- ⚠ §3(3) 的「实坐 `dead`」是**时点量**（查于本件写入时刻）· ⛔ 非状态量。
- ⛔ 未改 `src/` / 闸 / 尺 / 账本 / 冻结件 · ⛔ 未提交 · ⛔ 期货不碰。
