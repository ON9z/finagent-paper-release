# 「等条件」8 条 —— 条件现态判定（2026-10-30 12:1x）

⚠ 先说清口径与边界（免得被误读）：

- **分母 = 8**。来源：`scripts/check_pending.py` 自己的分类（🚧 节 · 域 = `_state_of ∉ {done, not_todo}`）。
  我用仓里的 `backlog_open_composition.classify()` 复现，它自报 **22 / 8 / 3**，与 `check_pending` 逐数一致
  （`python -X utf8 logs/tmp/_ct/dump_cond8_20261030.py` ⇒ `ids: ['A17','A80','A95','A107','A87','A71','A66','A114']`，rc=0）。
- 判定三值：**满足 / 未满足 / 判不了**。⛔ **判不了 ≠ 未满足**，也⛔ 不折进任何一边。
- ⛔ 本文件**不改** `docs/backlog-master-20260917.md` 任何状态格，⛔ **不改桶**（`doable-now 0 / needs-criterion 39 / needs-user 41` 冻结）。
- 「条件」列是从**那一格自己**逐字抄的（8 条都用 `grep -c` 在 `logs/tmp/_ct/cond8_dump_20261030.txt` 里核过**存在**，按 A17/A80/A107/A87/A71/A95/A66/A114 顺序命中数为 **1/1/2/2/1/1/1/1**）。
- 「判定命令」一律优先用**仓里自己的**量具；唯一两个我临时写的探针在 `logs/tmp/_ct/` 下（A66 复现 D12 判据、A114 喂靶），已在行内标注为「临时量具」。

## 1. 判定表

| id | 条件（逐字） | 判定命令 | 原始输出（关键行） | 满足? | 若满足则缺的最后一步 |
|---|---|---|---|---|---|
| **A17** | 「这条要等某个"每日该有"的源进来时再校准」 | `python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import freshness_sentinel as f;print(len(f.CALENDAR_RULES), f.CALENDAR_RULES)"` | `1 [('itick_daily', 'trade_date', 3, 'itick_daily 09:20 每日（含节假日, 故意不进 _TRADING_DAY_EVENTS）')]` rc=0 | **未满足** | — |
| **A80** | 「核对日（先到者）：2027-03-31 · 或 下一个 NARROW 因子通过时间门禁 · ⚠ 或 3–5% 区间出现（或确认没有）第二个显著因子时」 | `date "+%F %T"` ＋ `python -X utf8 -c "import json;[print(r['h'], r['net_t_nw'], r['verdict'], r['failed_gates']) for r in map(json.loads,open('scripts/_nw_t_rerun_results.jsonl',encoding='utf-8')) if r['factor']=='dt_inst_net']"` | `2026-10-30 12:12:11`；`5 2.444 FAIL ['DSR>=0.95(去膨胀,T=293)', '覆盖>=20%(非覆盖子集因子)']` · `10 2.491 FAIL [...]` · `20 1.503 FAIL [...]` | **未满足** | — |
| **A95** | 「当这 4 个因子要重新晋级 / 要归因时再跑」 | `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -c "import sys,json;sys.path.insert(0,'src');import agent.factor_library as fl;d=json.load(open('docs/factor-environment-map.json',encoding='utf-8'));fs=d['factors'];print(len(fs),sum(1 for f in fs if f.get('error')),len(fl.FACTORS),set(fl.FACTORS)-{f['factor'] for f in fs},{f['factor'] for f in fs}-set(fl.FACTORS))"` | `48 0 48 set() set()` rc=0（= map 因子 48 / error 0 / FACTORS 48 / 两向差集皆空） | **判不了** | — |
| **A107** | 「与 `#127` 的判定口径一起裁时再动」 | `python -X utf8 -c "import json;d=json.load(open('docs/audit-staleness-20260925/APPLY-G5.json',encoding='utf-8'));print([x for x in d if str(x['id'])=='127'])"` | （字段摘录，全文见 §4）`'verdict': 'T-真', 'decision': 'keep', 'new_lead': '⏳'`；另 `backlog_status.parse()` ⇒ `state= open \| lead= '⏳'` | **未满足** | — |
| **A87** | 「到 2028-08 或先到条件时复核」 | `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/prereg_due_sentinel.py` | `起点 2026-09-14 · 需要 466 个交易日 · 已过 **29** ⇒ 还剩 **437**` · `预计到期 ≈ **2028-08-14**` rc=0 | **未满足** | — |
| **A71** | 「本条不闭 —— 复核未完成」 | `python -X utf8 -c "import json;d=json.load(open('generated_factors/accrual_neut.json',encoding='utf-8'));print(len(d['rows']),d['elapsed_s'])"` ＋ `tail -3 logs/tmp/accrual_rerun_20261006.stdout` | `3 690.6` · `[neut] 完成 681s → logs/tmp/accrual_neut_rerun_20261006.json` · `EXITCODE=0` | **满足** | 只剩**收口动作**：翻首标记 `⏳`→`✅`（⚠ 需用户点名，见 §2） |
| **A66** | 「这 25 项算什么状态才叫做完」 | `python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as b;p=b.parse();print([(i['id'],i['trigger']) for s in p['sections'] for i in s['items'] if i['id']=='A66'])"` ＋ 临时量具 `python -X utf8 logs/tmp/_ct/probe_a66_numerator_20261030.py` | `[('A66', '用户点名')]`；探针打印 `分母：数字行 38 + 字母行 9 = 47` · `分子：末格含 ⏳/未落盘 = 3`（⚠ 47 是**我的宽域**，D12 自己的域是 **43**，见 §5.2） | **未满足** | — |
| **A114** | 「可闭条件 = 「未核」这类作用域第一次被写进一个【每轮必读且被机制强制】的面（NOW.md 或 `_check_block` 的内容级检查）」 | `grep -c "未核" docs/anchor/NOW.md` ＋ 临时量具 `python -X utf8 logs/tmp/_ct/probe_a114_feed2_20261030.py` | `0`（rc=1）；喂靶：`A 无「未核」 -> 🟢 放行（空清单）` / `B 带「未核」 -> 🟢 放行（空清单）`（两判决相同）+ 4 条正控全红 | **未满足** | — |

**汇总：分母 8 · 满足 1（A71）· 未满足 6（A17 / A80 / A107 / A87 / A66 / A114）· 判不了 1（A95）。**

## 2. ⭐ 条件已满足（可提请用户只差一次确认）

**A71** —— 它等的就是「复核未完成」，而这一句在 2026-10-06 已经完成，且**它自己那一格也写了**：
格内逐字「本行自己写的『本条不闭 —— 复核未完成』，今天【已完成】；而它问的那个问题有答案了」。

可复制的提请句（一句）：

> `A71` 的「复核未完成」已于 2026-10-06 完成（`[neut] 完成 681s` / `EXITCODE=0` / `generated_factors/accrual_neut.json` 3 行 · elapsed 690.6s），且它未核的那个问题已有答案（是「慢」不是「失控」）—— 是否据此把 A71 收口（`_ledger_edit.py` 翻首标记 ⏳→✅）？

⚠ 只提请、⛔ 不动手：A71 的**触发条件列逐字是 `用户点名`**，收口是用户裁决（准则 11）。

## 3. ⚠ 判不了（1 条）

**A95** —— 条件逐字：「当这 4 个因子要重新晋级 / 要归因时再跑」。判不了的原因不是量不到，而是**这个条件本身就是「等一个将来才会被判定的事件」**：

- 仓里没有任何量具能回答「这 4 个因子**现在**需不需要重新晋级 / 归因」——那是一次**裁决**，`#` 无判据、无脚本。
- 能测到的只是**前提变了**：`docs/factor-environment-map.json` 现为 **48 个因子 / 0 个 error**，与 `factor_library.FACTORS`（48）**两边差集皆空**，mtime `2026-10-17 14:33:16` ⇒ 不再是「这 4 个因子从未跑过」的形态。
- 但「前提变了」⛔ ≠「触发条件满足」：⚠ 本条格的 2026-09-30 决策逐字是「⛔ 不跑」，理由是「这 4 个因子的回测结论【已在案】」。
- ⇒ 三值里**只能是「判不了」**：说「满足」会把一次未发生的裁决说成已发生；说「未满足」会把「我不判」伪装成「它没发生」。

使它可判的唯一办法（供裁，⛔ 我没做）：给「要归因」定一条可跑判据（例如「某因子在环境图里的 verdict 与 09-26 回测不一致」），或直接裁决「这 4 个因子归入不再跟踪」。

## 4. 逐条原始输出（命令原文 + 输出；⚠ 全文唯一的省略号是 `ls -l` 的属主/属组列）

### A17（未满足）
```
$ python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import freshness_sentinel as f;print('CALENDAR_RULES =', f.CALENDAR_RULES);print('条数 =', len(f.CALENDAR_RULES))"
CALENDAR_RULES = [('itick_daily', 'trade_date', 3, 'itick_daily 09:20 每日（含节假日, 故意不进 _TRADING_DAY_EVENTS）')]
条数 = 1
rc=0
```
判读：注册表里**只有 1 条**，且它**就是**格子里点名的那条「现已到期」的 `itick_daily` ⇒ 没有新的「每日该有」源进来 ⇒ 未满足。

### A80（未满足）
```
$ date "+%Y-%m-%d %H:%M:%S"
2026-10-30 12:12:11

$ python -X utf8 -c "import json;[print(r['h'], r['net_t_nw'], r['verdict'], r['failed_gates']) for r in map(json.loads,open('scripts/_nw_t_rerun_results.jsonl',encoding='utf-8')) if r['factor']=='dt_inst_net']"
5 2.444 FAIL ['DSR>=0.95(去膨胀,T=293)', '覆盖>=20%(非覆盖子集因子)']
10 2.491 FAIL ['DSR>=0.95(去膨胀,T=294)', '覆盖>=20%(非覆盖子集因子)']
20 1.503 FAIL ['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', 'DSR>=0.95(去膨胀,T=295)', '覆盖>=20%(非覆盖子集因子)']
rc=0
```
（⚠ 上表把这条命令写成了 `grep`；`grep` 也命中同样三行，只是行长被终端截断 —— 这里贴的是**不截断**的那一版。）
三条腿逐一夹逼（条件是「先到者」的**析取**，任一条真 ⇒ 满足；要判未满足必须三条都假）：

1. **2027-03-31** —— 今天是 **2026-10-30** ⇒ 未到。
2. **下一个 NARROW 因子通过时间门禁** —— `scripts/_nw_t_rerun_results.jsonl` **99 行 / verdict 全 FAIL / PASS 因子 = []**（⚠ 该文件 mtime `2026-09-17 12:43`，是 09-17 的快照，不是今日新跑）；5 个 NARROW 候选（`smart_analyst`/`dt_inst_net`/`block_inst_net`/`block_premium`/`insider_net`）里 **PASS 的 = []**。
3. **3–5% 区间出现（或确认没有）第二个显著因子** —— 本条**格内**2026-10-01 的实测（⚠ 转述，⛔ 我未复算，那要跑 7 分钟的 `_probe_coverage_distribution.py`）记着 `dt_inst_net h5=3.8363%` **就在 3–5% 内**；而格内同时挂着两处口径歧义（「显著」未定 / 「出现」是否指 09-19 之后）。⭐ **两个读法都给出「假」**：按「显著」⇒ 上证 `dt_inst_net` **verdict=FAIL**（DSR 不过）；按「出现」⇒ 它本来就是 09-19 决策页的**标定锚**，⛔ 不是新出现。

⇒ 三条腿全假 ⇒ **未满足**。

### A95（判不了）
```
$ C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -c "import sys,json;sys.path.insert(0,'src');import agent.factor_library as fl;d=json.load(open('docs/factor-environment-map.json',encoding='utf-8'));fs=d['factors'];print(len(fs),sum(1 for f in fs if f.get('error')),len(fl.FACTORS),set(fl.FACTORS)-{f['factor'] for f in fs},{f['factor'] for f in fs}-set(fl.FACTORS))"
48 0 48 set() set()
rc=0

$ ls -l --time-style=+%Y-%m-%d_%H:%M:%S docs/factor-environment-map.json
-rw-r--r-- 1 <USER> 197609 297989 2026-10-17_14:33:16 docs/factor-environment-map.json
```
见 §3。

### A107（未满足）
```
$ python -X utf8 -c "import json;d=json.load(open('docs/audit-staleness-20260925/APPLY-G5.json',encoding='utf-8'));print([x for x in d if str(x['id'])=='127'])"
[{'id': '127', 'lead': '⏳', 'verdict': 'T-真', 'decision': 'keep', 'new_lead': '⏳', 'k_rules': ['K5'], 'reason': '该类只修了 2 处；按更严的类别判据实跑仍得 13 处（账本 22 处口径更宽，两数不可比）⇒ 半个修复。', 'evidence': '上轮 AST 类别扫描（json.load 所在 Try 的 handler 直接 return {}/[]/None/0）→ 13 处；逐点读码 account_optimizer.py（except: return {}）、constraint_judge.py（except: return []）、sqlite_cache.py（return None）。⚠ 建议账本删掉会腐烂的字面量 22、改附命令（账本自己已写『写命令别写数字』）'}]
rc=0

$ python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as b;p=b.parse();print([(i['id'],b._state_of(i['status']),b._lead_mark(i['status'])) for s in p['sections'] for i in s['items'] if i['id']=='127'])"
[('127', 'open', '⏳')]
rc=0
```
判读：`#127` 的处分是 **decision=keep / new_lead=⏳**，且它**今天仍是 open** ⇒ 「判定口径」这件事没有被裁掉 ⇒ 条件未满足。

### A87（未满足）
```
$ C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/prereg_due_sentinel.py
  ⏳ main 净流入修正（判据 (a)）—— 满 466 交易日「一次性判定」
     起点 2026-09-14 · 需要 466 个交易日 · 已过 **29** ⇒ 还剩 **437**
     预计到期 ≈ **2028-08-14**（⚠ **估算**：按已观测 244 交易日/年投影，⛔ 不是日历事实 —— 本仓日历上界只到 2026-12-31）
  ✅ 无到期项（⚠ 这是「还没到」，⛔ 不是「不用管」）
rc=0
```

### A71（满足）
```
$ python -X utf8 -c "import json;d=json.load(open('generated_factors/accrual_neut.json',encoding='utf-8'));print(len(d['rows']),d['elapsed_s'])"
3 690.6

$ tail -3 logs/tmp/accrual_rerun_20261006.stdout

[neut] 完成 681s → logs/tmp/accrual_neut_rerun_20261006.json
EXITCODE=0

$ ls -l generated_factors/accrual_neut.json
-rw-r--r-- … 2542 2026-10-06_11:20:39 generated_factors/accrual_neut.json
```
⚠ 边界（⛔ 不许读宽）：这只是**条件**满足（复核跑完了）；它被闸门判成什么样是另一回事 —— 3 行 `neut_t = 2.2129 / 2.2758 / 2.2389` 且 `failed_gates` 四门全在（含 `DSR>=0.95`）⇒ **跑完 ≠ 通过**。

### A66（未满足）
```
$ python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as b;p=b.parse();print([(i['id'],i['trigger']) for s in p['sections'] for i in s['items'] if i['id']=='A66'])"
[('A66', '用户点名')]
rc=0

$ python -X utf8 logs/tmp/_ct/probe_a66_numerator_20261030.py     # ⚠ 临时量具，复现 D12 判据
分母：数字行 38 + 字母行 9 = 47  （D12 记的是 43）
分子：末格含 ⏳/未落盘 = 3
行 59  编号 24  末格全文：⛔ **未落盘** —— …
行 60  编号 25  末格全文：⏳ 分片报告**被 harness 截断两次**，已再索取
行 71  编号 b   末格全文：⏳ 已向分片索取**点名哪一行、改前改后的 `status`/`_is_done`**；⛔ 弄清前不宣布 P0 成功
编号 16  现在仍命中? False
```
判读：条目**自己的触发条件列逐字是「用户点名」**，而没有任何用户点名 ⇒ 条件未满足。⚠ 但**有便宜的路**（见 §5.1）。

### A114（未满足）
```
$ grep -c "未核" docs/anchor/NOW.md
0
$ echo $?   ⇒ 1

$ python -X utf8 logs/tmp/_ct/probe_a114_feed2_20261030.py    # ⚠ 临时量具（喂靶）
本脚本此刻 = 12:11 （与下面的 round 行同一次调用生成）
A 无「未核」 -> 🟢 放行（空清单）
B 带「未核」 -> 🟢 放行（空清单）
正控① 缺 risks -> ["缺字段 'risks'"]
正控② 超字节  -> ['块 8517 字节 > 上限 4096（⭐ 「O(1)」的判据就是这一条）']
正控③ round 占位符 15:3x -> ['⚠ `round:` 里的钟点 `15:3x` **含占位符 x** ⇒ ⛔ 那不是时刻，是【没去量】 …']
正控④ round 早 60 分钟 -> ['⚠ `round:` 写 **11:11**，而本脚本此刻 … 是 **12:11** ⇒ 差 **61 分钟** …']
rc=0
```
判读：条件的两个分支**都不成立** —— ① `NOW.md` 里「未核」出现 **0** 次；② `_check_block`（`scripts/anchor_handoff.py:182-196`，我读到函数末尾）只查**字节上限 / 四字段存在 / `round` 行钟点**，**没有内容级检查**；喂靶两版**判决相同**（都绿）⇒ 它对「作用域在不在」这一维**零分辨力**。⚠ 4 条正控全红 ⇒ 这个绿**不是恒放行**造的（非平凡）。

## 5. 副产物 / 口径观察（⛔ 不据此改任何东西）

### 5.1 A66：一条**现成但未被采纳**的做完判据
仓里其实已经写好了「这 25 项算什么状态才叫做完」的答案 —— `docs/audit-staleness-20260925/D12-OUT-D1.json#A66` 逐字：

> `criterion`: 「跑一条只读解析命令统计 `docs/session-findings-20260924.md` 的编号行：末格含 ⏳/未落盘 的行数 ⇒ 期望 0（今日 4/43：16、24、25、b）〔…中间省略…〕且编号行总数仍 = 43（防靠删行/合并把分子刷成 0）。每条的终态定义：✅已处置 / 已挂总账+id / ⛔不修+写明理由。」

但它是**审计产出物**，⛔ 不是被采纳的口径 —— 条目自己的触发条件列仍写 `用户点名`，`docs/audit-20261006/redecide-c01-20261006.md:187` 仍判「差一条做完判据」。⇒ A66 判**未满足**，但提请成本很低：用户只需在
**（甲）采纳上面这条终态枚举（现测 3/43，补完 3 条即 0）** 与 **（乙）整条按 `📝` 归档** 之间点一个。

### 5.2 两个分母都对，⛔ 不许相减
D12 的水平是 **43**（= 数字行 34 + 字母行 9），我第一版量出 **47**（= 数字行 38 + 字母行 9）。差的 4 行是 §10.5 那张表的**局部编号 1–4**（另一套编号空间）。两个域**都对**，⛔ 不相减、⛔ 不用 47 去「纠正」43。分子 3 在两个域下相同。

### 5.3 `scripts/prereg_due_sentinel.py`：**CLI 默认模式**丢 rc —— ⚠ 作用域已收窄（⛔ 不是「接线的传感器瞎了」）

⚠⚠ **本条的初版把作用域写宽了，这里订正**（team-lead 2026-10-30 指出，我复核实测后接受）。

**事实（3.14 实跑）：**
```
$ python -X utf8 scripts/prereg_due_sentinel.py      # 用的是 3.14，⛔ 不带 --strict
rc(3.14)=0
  ⚠️⚠️ **哨兵没跑成**（ModuleNotFoundError: No module named 'pandas'）—— 这是「没有传感器」，⛔ 不是「一切正常」
```
根因在 `main()`（`scripts/prereg_due_sentinel.py:180-187`，`def main` 在 180、病行在 187）：
```python
    res = evaluate(_Cal(), datetime.date.today())
    rc = report(res)
    return rc if "--strict" in args else 0     # ⭐ report() 的 2 被丢掉了
```

**⭐ 但作用域只有 CLI 默认模式：消费者走的是另一条路。** `scripts/check_pending.py:1323-1327` 是
```python
_rc4 = _ps.report(_ps.evaluate(_ps._Cal(), __import__("datetime").date.today()))
if _rc4 == 2:
    pass          # ⚠ 哨兵自己已经把「没跑成 / 登记表空」大声印出来了
```
它**直接调 `report()`**，⛔ **不经过 `main()`**。⚠ 精确说：它拿到 `rc4` 之后**并不拿它做动作**（`pass`），失败信号走的是 `report()` 的 **print** —— 注释里写明这是有意设计（「哨兵自己已经…大声印出来了」），⛔ 不是漏判。我用**消费方原样的那串调用**（`spec_from_file_location` /
`module_from_spec` / `exec_module` / `report(evaluate(...))`）复刻并实测（`logs/tmp/_ct/probe_prereg_wired_path_20261030.py`）：

```
module.__name__ = 'prereg_due_sentinel' （⭐ 不是 '__main__' ⇒ 文件末尾那句 SystemExit(main()) 不执行）
  ⚠️⚠️ **哨兵没跑成**（ModuleNotFoundError: No module named 'pandas'）—— 这是「没有传感器」，⛔ 不是「一切正常」
report(...) 返回 rc = 2
main 被调用次数 = 0
判决：接线路径 不经过 :187（main 未被调用，拿到的是 report() 的真 rc）
rc=0
```

⚠ **上面那行「哨兵没跑成」以及 `rc = 2`，是探针跑在 3.14 上的产物，⛔ 不是被探对象的性质**（team-lead 2026-10-30 指出，我复核后接受）：
3.14 那份 `python` 没装 pandas ⇒ 任何走 `src.utils.calendar` 的东西都那样失败。钩子真正用的解释器是 **Python311**
（`C:/Users/<USER>/.claude/settings.json:31` 逐字 `"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 "C:/Users/<USER>/finagent/scripts/check_pending.py"`）；
⭐ **同一条探针用 Python311 跑** ⇒ `report(...) 返回 rc = 0` · `main 被调用次数 = 0` · 哨兵是活的（`已过 29 ⇒ 还剩 437`）。
⇒ ⭐ **本条承重的只有 `main 被调用次数 = 0` 那一行**（它在两个解释器下都成立）；`哨兵没跑成` / `rc=2` 两行是**环境产物**，⛔ 别据此得出「接线路径有一个瞎掉的传感器」。

**⇒ 准确的说法（⛔ 别读成「夜间体检有一个瞎掉的传感器」）：**
- 是 **`main()` 的 CLI 默认模式丢 rc** ⇒ 后果 = **我手动敲它时会被误导**；
- **接线路径实测不经过 `:187`** ⇒ 拿到的是 `report()` 的**真 rc**（形状：没跑成/登记表空 = `2`；**今日 Python311 实测 = `0`**）
- 而且它**并不静默** —— `report()` 自己就印「跑不成 ≠ 一切正常」，`check_pending` 的 `except` 也会大声打。

⚠ 初版我写成「违反它自己声明的『跑不成 ≠ 没问题』」，那句只在 **CLI 默认模式**下成立。⛔ 我未改代码（现在不动）。

### 5.4 ⛔ 作废（我先报错了一版，留档防重提）：NOW.md **没有**超限
我先用 `anchor_handoff._disk_bytes()` 量得 **4099 B** > 4096，准备报「NOW.md 超自己的硬限」——⭐ **那是错口径**：
`_disk_bytes()` 是**交接块**的 **CRLF** 口径（`:70-82` 逐字「它量的是即将写盘的那串字节」，且写盘用 `write_text`），
而 **NOW.md 自己的口径是显式 LF**（`anchor_handoff.py:96-102` 注释逐字「NOW.md 口径 = 显式 LF（2026-10-19）」；
`anchor_now_commit.py:65` 同）。按 NOW.md 自己的量具实测：

```
$ python -X utf8 -c "import sys,os;sys.path.insert(0,'scripts');import check_pending as cp, anchor_handoff as ah;print(ah.MAX_NOW_BYTES, os.path.getsize(os.path.join(str(ah.A),'NOW.md')));print(repr(cp.check_anchor_budget()))"
4096 4071
None
rc=0
```
⇒ **4071 ≤ 4096，合规，闸静默**（该函数只 print、不 return 值，`None` 不代表判决；判据是**一行输出都没有** = 「合规即静默」）。⛔ **此条作废，不许重提**。
⚠ 留档理由：这是「同一个对象两套口径」的现场 —— 4099 与 4071 **两个都对**（LF vs CRLF），⛔ 相减就得出一条假缺陷。

### 5.5 A17 的两个口径不一致（都报，⛔ 不选一个）
- `_state_of(status)` = **unknown**（首标记 `🔁`，不在任何一张表里）；
- `_is_done(status)` = **True**（走的是「格内不含 OPEN_MARKS ⇒ 算已收口」那个兜底）。
⇒ 四值口径把它当**未分类**，二值口径把它当**已收口**。⚠ 这就是本仓 `_state_of` docstring 自己记的「两处口径各说各话」的同族实例；⛔ 我不改桶、⛔ 不改标记。

### 5.6 我自己的一处工具失误（照实记）
`logs/tmp/_ct/list_cond8_20261030.py` 在打印第 2 条时 `KeyError: 'desc'` **崩掉（rc=1）**，而它已经先打印了口径计数行。
⇒ 本文件用的 8 个 id 取自 `dump_cond8_20261030.py`（rc=0）的输出，⛔ 不是那个半截输出。
