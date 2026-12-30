# 读数：计算面「超越老师」第三条通路也关闭（确定性消费者）

**跑于 2026-11-06 16:4x（`date` 读数 16:48），零 GPU · 零 API · 只读盘上产物。**
器械 `logs/tmp/_mc4/_s767_surpass_census_20261106.py`（含 `--selftest`，三项全过）。

---

## 1. 问的那一个问题

历史结论是 **学生对 ⊆ 老师对**（三个老师口径下都成立）⇒ 互补性 = 0。
但那个结论是在 **`exact` 尺、裸判**下得到的。本件换一条通路问同一个问题：

> 把模型**自己写出来的 20 个数**交给 `scripts/mc4_trace_calc.py`（确定性，只读模型输出、⛔ 不读题面表）
> 算最后一步 —— 有没有**任何一道题**，老师错、而学生接住之后对？

若没有 ⇒ 「超越老师」在这条面上**不是尺子问题，也不是消费者问题**。

---

## 2. 口径（⛔ 跑后未改）

- 面：`evals/frozen/mc4_compute_v1`（601 道）
- 判分：`evals/run.py` 的 **`parse_json_reply` + `SCORERS['extract']`**（官方入口那两个函数，⛔ 未换尺、⛔ 未调容差）
- 老师失败集 = **三份工件都错**（对老师最有利的口径）
- 学生的「接住后」= `answer_from_trace(raw, family)`；`source=="trace"` 才用它的答案，
  否则**保留原判**（⛔ 不用 fallback 兜底）

### 2-bis. ⚠ 一次当场拦下的读错：`ok` 不是一个可跨工件比较的量

第一版直接读 `recs[i]["ok"]`，输出是：老师三份 `ok` 之和 = 597 + 0 + 599 = 1196，
而「三份全错」= **0 道、任一份错 = 601 道** —— 两个数自相矛盾。查 `why` 才发现：

| 工件 | `ok` 的度量 | `ok_raw` 的度量 | 真正的「答案对不对」 |
|---|---|---|---|
| `mc4_compute_v1_teacher.json` | fields = **597/601** | — | `ok` |
| `s330_teacher_C_mc4_compute_v1.json` | **calc 口径**（没吐 `calc` ⇒ 601 全 False） | fields = **599/601** | `ok_raw` |
| `s330_teacher_Tp_mc4_compute_v1.json` | fields = **599/601** | 「没有 fields 对象」= 601 全 False | `ok` |

⭐ **哪个叫 `ok` 随臂不同** ⇒ 按字段名取必错。修法：按每条 `why` 的**措辞**认
（`无calc` 前缀 = calc 口径，其余 = fields 口径），并**两路对账**：

```
teacher.json         n=601  fields口径 597  raw自判 597  一致 601/601
s330_teacher_C       n=601  fields口径 599  raw自判 599  一致 601/601
s330_teacher_Tp      n=601  fields口径 599  raw自判   0  一致   2/601
```

`Tp` 的 raw 自判 0 **不是缺陷**：它的 `meta.contract` 声明了 v2 工具契约 ——
模型只吐 `{"calc": …}`，**答案由 harness 算完再判** ⇒ raw 单独复现不了它自己的 `ok`，
这与 [[work-style-multivote-artifact-raw-must-reproduce-its-ok]] 指向的是两种不同形状。

---

## 3. 老师的 8 道错（并集；**没有一道是三份全错**）

| id | 族 | 错在哪 | 性质 |
|---|---|---|---|
| `cmpv1_002838_avg_close` | avg_close | 老师 22.55 · 期望 22.97 | **答错** |
| `cmpv1_600648_up_streak` | up_streak | 老师 3 · 期望 4 | **答错** |
| `cmpv1_600731_max_drop` | max_drop | 老师 −2.89 · 期望 −3.58 | **答错** |
| `cmpv1_600757_max_dd` | max_dd | 老师 1.74 · 期望 2.27 | **答错**（`teacher_C`） |
| `cmpv1_688428_med_close` | med_close | 老师 27.36 · 期望 26.99 | **答错**（`teacher_C`） |
| `cmpv1_000518_max_drop` | max_drop | 没吐 `fields`（吐了坏 `calc`） | **契约形状错** |
| `cmpv1_300568_avg_close` | avg_close | 同上 | **契约形状错** |
| `cmpv1_688711_max_dd` | max_dd | `调用异常 HTTPError` | **没跑**（⛔ 不是答错） |

⚠ **三类不可相加**：真答错 5 道 · 契约形状错 2 道 · 传输失败 1 道。
⛔ 把 8 写成「老师错了 8 道」会把 1 次网络异常算成能力缺陷（[[work-style-early-return-bucket-is-unmeasured-not-impossible]] 的同族）。

---

## 4. 读数（分母 = 该臂自己的条数）

| 学生臂 | n | 原判 | 接住后 | Δ | trace 命中 | 落在老师错题上的 |
|---|---:|---:|---:|---:|---:|---:|
| `s212_dose_n200` | 601 | 59 | 59 | +0 | 0 | **0** |
| `s212_dose_n0` | 601 | 30 | 30 | +0 | 0 | **0** |
| `s301_base` | 601 | 43 | 43 | +0 | 0 | **0** |
| `s299_S4` | 601 | 18 | 20 | +2 | 3 | **0** |
| `s193b_v7exp` | 601 | 20 | 20 | +0 | 0 | **0** |
| `s193b_v6` | 601 | 15 | 15 | +0 | 0 | **0** |
| `s317_prefill` | **121** | 6 | **52** | **+46** | **47** | **0** |
| `s320_prefill_base` | **121** | 15 | 18 | +3 | 3 | **0** |

- ⚠ `s317`/`s320` 只有 **121** 条 ⇒ ⛔ 不与 601 比、⛔ 不进主结论。
  ⭐ 它**不是单族**：五族都有（**avg_close 46 / max_dd 11 / max_drop 29 / med_close 6 / up_streak 29**）。
  ⇒ `s317` 的 52 恰好 = 可被 `trace_calc` 覆盖的两族之和（46+6）也解释了 `+46` 的来源：
  **它把「能接住的那 52 道」几乎全变成对的了**（见 §6）。
- ⚠ `up_streak` 族无论读数如何都⛔不进结论（金标基数 5、122 道里 93 道同值）。

---

## 5. 结论

**⛔「超越老师」在这条面上，第三条通路也关闭。**

- 通路 ①（`exact` 尺裸判）：已知 —— 学生正确集 ⊆ 老师正确集
- 通路 ②（确定性消费者 `answer_from_trace`）：**本次实测 —— 8 道老师错题，任何学生臂接住后一道都没对**
- 通路 ③（逐次跑对照：老师在某一次跑里错、学生同题对）：**0/4 · 0/2 · 0/2**

⇒ 这条面上任何「超越」措辞都**没有算术立足点**。
⭐ 但它**不是**「学生更强只是尺子看不见」—— 学生最好的 601 条臂是 59/601（9.8%），
老师是 597–599/601（99.3–99.7%）。

---

## 6. ⭐ 本文**没有**覆盖、但读数里冒出来的一个真信号

`s317_prefill` 在 121 道上：**6 → 52（+46）**，`trace` 命中 **47/121**。
拆开看（逐族实测，`extract_runs` 数 20 串）：

| 族 | 这臂的 n | 吐出 20 串的 | 能不能被 `trace_calc` 接住 |
|---|---:|---:|---|
| `avg_close` | 46 | **44** | ✅ 能 |
| `med_close` | 6 | **5** | ✅ 能 |
| `max_dd` | 11 | 3 | ⛔ 该族不支持 |
| `max_drop` | 29 | **0** | ⛔ 该族不支持 |
| `up_streak` | 29 | **0** | ⛔ 该族不支持 |

⇒ 52 = 46+6，**等于可接住两族的全部** ⇒ 这臂在这两族上接住后基本全对。
⭐ 机制是**「让它把 20 个数写出来」**，而不是「让它算得更准」。
⚠ 剩下 69 道（另三族）它**一个序列都没吐** ⇒ 瓶颈在**「让它吐有序序列」**，
⛔ 不在计算器（那三族今天 121 道里只有 3 道有 20 串，扩计算器最多捞 3 道）。
⚠ 这与 [[finagent-s110o-net-is-tool-discipline-not-knowledge-20261103]] 同族，
但**这一条样本只有 121 道、且是单族子集** ⇒ 现在是**候选**，⛔ 不是结论。
若要立项：必须在一个**全族 601 道**的臂上复现，且对照臂跑同一个 `--max-new`。

---

## 7. 到期与核对

```
P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
$P -X utf8 -u logs/tmp/_mc4/_s767_surpass_census_20261106.py --selftest   # 三项自证，rc=0
$P -X utf8 -u logs/tmp/_mc4/_s767_surpass_census_20261106.py              # 读数
```

- **核对日**：`_s762` 配对两臂出结果那天（预计 2026-11-07）
- **核对方式**：`_s767` 的「老师三份全错」不为 0 **且**对应学生臂里出现命中 ⇒ 本结论被推翻

---

## 8. 补记（2026-11-07 01:1x，零 GPU，只读既有工件）

本节补两条 §1–§7 没有分开写、但会改变**处方方向**的读数。
⛔ 本节不新增任何主张，也不动 §5 的结论。

### 8.1 老师**按族**的 `ok_raw`（= 无工具、无 calc 契约、题面逐字 = `build_prompt`）

| 族 | 老师 | 学生 BASE（`s301_base_mc4_compute_v1.json`） |
|---|---:|---:|
| `avg_close`  | **121 / 121** | 0 / 121 |
| `med_close`  | **113 / 114** | 2 / 114 |
| `max_drop`   | **122 / 122** | 0 / 122 |
| `up_streak`  | **122 / 122** | 41 / 122 |
| `max_dd`     | **121 / 122** | 0 / 122 |
| **合计**     | **599 / 601** | **43 / 601** |

复现：
```bash
P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
$P -X utf8 -c "
import json,collections
f=lambda r: next(k for k in ('avg_close','med_close','max_drop','up_streak','max_dd') if r['id'].endswith(k))
for p,fl in [('logs/tmp/_mc4/s330_teacher_C_mc4_compute_v1.json','ok_raw'),
             ('logs/tmp/_mc4/s301_base_mc4_compute_v1.json','ok')]:
    d=json.load(open(p,encoding='utf-8')); r=d['recs'] if isinstance(d,dict) else d
    t=collections.Counter(f(x) for x in r); h=collections.Counter(f(x) for x in r if x.get(fl))
    print(p, sum(h.values()), {k:(h[k],t[k]) for k in t})"
```

⭐ **两族定义面上是 243/244 对 0/244**（`max_dd` + `max_drop`）。
⇒ 「定义 / 指令遵循」这条病在**学生侧是整族归零**，而题面里印着公式。
⚠ 它同时说明：**「再补算术数据」对这个病无效**（分子不是算术）。

### 8.2 ⭐ 学生 BASE 根本**没有进入计算模式**：输出中位数只有 **14 个 token**

`s301_base_mc4_compute_v1.json` 全 601 条的 `n_out`：**p50 = 14 · p95 = 14 · max = 15**。
样本原文（`id` / `ok` / `n_out` / `raw`）：

```
cmpv1_300317_avg_close  False  13  {"fields": {"answer": 3.88}}
cmpv1_300317_max_drop   False  14  {"fields": {"answer": -15.42}}
cmpv1_300317_up_streak  True   10  {"fields": {"answer": 2}}
```

对照老师同题：`s330_teacher_C` 该题 `completion_tokens = 310`。

⇒ ⭐ **43/601 不是「算得差」，是「根本没算」** —— 底座只吐一个 JSON 就结束。
⚠ 这把 §6 那条候选信号的**机制**说清楚了一半：
`s317_prefill` 的 +46 **不是**让它算得更准，而是**把「立刻作答」改成「先写有序序列」**
（§6 已实测：接住的两族 44/46 与 5/6 都吐出了 20 串）。

⚠ **非主张**：本小节**不**证明「强制写过程就能在 601 道上提升」。
`_s317` 只有 121 道、且只有两族能被 `trace_calc` 接住。
**这件事的全脸读数 = `_s770`（已预注册，未跑）**：
`docs/research/marathon-20261103/PREREG-PREFILL-FULLFACE-20261106.md`。
⭐ 判据在 `_s770` 里，⛔ 不在本小节里。
- **不成立意味着什么**：若本结论被推翻，说明「超越」在计算面上重新开口；
  若成立（预期），计算面上唯一还活着的「超越」定义只剩**成本/延迟轴**或**老师在 99% 以下的面**
