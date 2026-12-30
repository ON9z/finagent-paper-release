# 量化/压缩面：NF4 vs bf16 的逐题配对差

> 第一行（复算入口）：这份结论由 `python -X utf8 docs/research/_lane-lifecycle-20261031/_calc_quant.py` 从
> `logs/tmp/_mc4/full_eval_20261009.json` + `logs/tmp/_mc4/full_eval_rest_20261009.json` 算出。
> 实测口径：只读、CPU-only、零 GPU、未加载任何模型。

## 0. 先说作用域（读任何数之前）

| 项 | 值 | 来源 / 怎么核 |
|---|---|---|
| 模型 | **Qwen2.5-3B-Instruct**（⛔ 不是 7B v6） | `full_adapter/TRAIN_MANIFEST.json` 的 `base` |
| adapter | `logs/tmp/_mc4/full_adapter`（119,801,528 B，2026-10-09） | 同上 `adapter_bytes` / `finished_at` |
| 训练语料 | `evals/frozen/mc4_corpus_v1`，`n_train=512` | 同上 `corpus` / `n_train` |
| 评测语料 | `evals/frozen/tool_contract_v1`，**n=203** | 两份 eval JSON 的 `corpus`；`tasks.jsonl` 203 行 |
| 训练/评测逐字重叠 | **0 / 203**（输入字符串精确交集） | 见 §0.1 的复算命令 |
| 解码 | greedy(do_sample=False)，`max_new_tokens=256` | 两份 eval JSON 的 `decoding` / `max_new_tokens` |

### 0.1 ⚠ 一条必须先拆掉的假前提

两份 eval JSON 的 `kind` 字段逐字写着 **「训练集拟合门禁（⚠ 评测集 = 训练集，N=32）」**。**这句话是过期的模板串，不成立**：

1. `full_adapter/TRAIN_MANIFEST.json` 写 `corpus = evals/frozen/mc4_corpus_v1`、`n_train = 512`；
2. 两份 eval JSON 写 `corpus = evals/frozen/tool_contract_v1`、n=203；
3. 我把两份 `tasks.jsonl` 的 `input` 取出来做精确集合交集：**0 / 203**。

复算：

```bash
python -X utf8 - <<'PY'
import json
def load(p): return [json.loads(l) for l in open(p,encoding='utf-8') if l.strip()]
tr=load('C:/Users/<USER>/finagent/evals/frozen/mc4_corpus_v1/tasks.jsonl')
ev=load('C:/Users/<USER>/finagent/evals/frozen/tool_contract_v1/tasks.jsonl')
tp=set(r['input'] for r in tr); ep=set(r['input'] for r in ev)
print('train',len(tr),'eval',len(ev),'exact input intersect',len(tp&ep))
PY
# 期望：train 512 eval 203 exact input intersect 0
```

⇒ 所以本面读的是「**换一份语料（同模板族、不同槽值）**」的迁移，⛔ 不是「训练集拟合」。
⚠ 但「模板/骨架层是否重叠」我**没有量**（评测侧没有 `skeleton_id` 字段）—— 标**未核**。
这直接决定了能否把下面的差读成「泛化」：**只能读成「在这份 203 题上有差」**。

## 1. 六个臂（文件自己声明的定义，逐字）

| 臂 | 定义（`arm_definition`） | n_ok / 203 |
|---|---|---:|
| `B_nf4` | NF4 底模，⛔ 无 adapter（量化基线） | **149** |
| `R_nf4` | NF4 底模 + 运行期 Δ，⛔ 不 merge（⭐ NF4 服务候选） | **162** |
| `M_nf4` | merge(dequant_NF4(base), Δ)，再 requant 回 NF4 | **145** |
| `B_bf16` | BF16 底模，⛔ 无 adapter（上限参照） | **156** |
| `R_bf16` | BF16 底模 + 运行期 Δ，⛔ 不 merge | **167** |
| `M_bf16` | merge(BF16 base, Δ) | **167** |

⭐ **取字段自证**：6 个臂的 `arms[arm].n_ok` 与 `detailed[arm]` 里 `ok==true` 的逐题计数**逐一相等**（脚本开头打印 `OK`）⇒ 我没有取错字段。

## 2. 逐题配对（精确 McNemar，双侧）

> 定义：`b` = y 对 / x 错，`c` = x 对 / y 错；`m=b+c`；`p2 = min(1, 2·P(X≤min(b,c)))`，`X~Bin(m, 0.5)`。
> MDE80 用仓内预注册公式 `δ(题)=Z80·sqrt(π·n)`（`§9.2.4`），`Z80=2.4864749`；π 取**观测** `m/n`（`§9.2.5` 口径）。

| 比较（x → y） | x / y 通过 | 净差 | b | c | m | 观测 π | 精确双侧 p | MDE80（观测 π） |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `B_nf4` → `B_bf16` | 149 / 156 | **+7** | 19 | 12 | 31 | 15.3% | **0.281** | 13.84 题（6.8 pp） |
| `R_nf4` → `R_bf16` | 162 / 167 | **+5** | 10 | 5 | 15 | 7.4% | **0.302** | 9.63 题（4.7 pp） |
| `M_nf4` → `M_bf16` | 145 / 167 | **+22** | 31 | 9 | 40 | 19.7% | **0.00068** | 15.73 题（7.7 pp） |
| `R_bf16` → `M_bf16` | 167 / 167 | **0** | 0 | 0 | 0 | 0% | **1** | 0 |
| `R_nf4` → `M_nf4` | 162 / 145 | **−17** | 11 | 28 | 39 | 19.2% | **0.00948** | 15.53 题（7.6 pp） |

## 3. ⭐ 这条面真正的机制结论（不是「NF4 掉点」）

把上表拆成两条正交的轴：

1. **底模量化本身 + 运行期 Δ**（`R_nf4` vs `R_bf16`）：净差 **−5**，p=0.302，**未过任何闸** ⇒ 在这份 203 题上**测不出底模 NF4 的损失**。
2. **merge 操作**（`M` 路径 vs `R` 路径，同一份 Δ）：
   - 在 **bf16** 上：`R_bf16` 167 → `M_bf16` 167，**逐题差 0**（脚本实测 `per-question diff count: 0`）；
   - 在 **NF4** 上：`R_nf4` 162 → `M_nf4` 145，**净 −17**，精确双侧 **p=0.00948**。

⇒ 那个被记成「量化吃掉 −22」的总差（`M_nf4` 145 vs `M_bf16` 167），按聚合可分解为
**merge 效应 −17** + **底模量化效应 −5**；且**只有 merge 那一段过了闸**。
⛔ 注意这是**聚合差的可加分解**（167−145 = 22 = 17+5），⛔ **不是**说两组翻转题恰好不相交 —— 翻转集合我没有要求它可分。

**论文能写的一句**：*On a 203-item frozen tool-contract set, NF4 base + runtime LoRA delta is statistically indistinguishable from bf16 (162 vs 167, exact McNemar p=0.30); the entire observed degradation of the merged arm (145 vs 167, p=0.0007) is produced by merge-then-requant, which is exactly zero-effect in bf16 (167 vs 167, 0/203 flips).*

⚠ 这是 **3B、单 seed、单语料、n=203** 上的结果；⛔ 不能外推到 7B v6，也⛔ 不能外推到 1095 面（那份测量**不存在**，见 §5）。

## 4. 逐类型净差（y − x）

| 比较 | classify (50) | extract (50) | format (50) | tool_call (53) |
|---|---|---|---|---|
| `R_nf4` vs `R_bf16` | +3 | 0 | 0 | +2 |
| `M_nf4` vs `M_bf16` | **−5** | **+11** | +1 | **+15** |
| `R_nf4` vs `M_nf4` | **+8** | **−11** | −1 | **−13** |

⚠ merge 的伤害不是均匀的：它集中在 **extract（+11）与 tool_call（+15）**，而 **classify 反而 −5**（`M_nf4` 40 vs `M_bf16` 35，merge 后更好）。⇒ 「merge 掉点」不能写成「全面退化」。

## 5. 一个必须写下的「不存在」

主论文件 §5.3 第 4 行（`:500`）已实测：两份 **1095** 评测件的 `arms` **只有 `R_nf4`，没有 bf16/f16 臂**；全仓 n≥1000 的 nf4-vs-bf16 对照文件 **0 份**。我复核了这两份文件的 `arms` 键，确认只有 `R_nf4`（`evals_v6_20261030`）与该结论一致。
⇒ **「量化在 1095 上的真实效应」= 未测，⛔ 不是「已测但小」。** 本文件只覆盖 203 题面。

## 6. 多重比较（⛔ 只报 p=0.00068 是不诚实的）

本表一次做了 5 个配对检验。Bonferroni α=0.05/5=**0.01**：
- `M_nf4 vs M_bf16` p=0.00068 **过**；
- `R_nf4 vs M_nf4` p=0.00948 **刚过**（离 0.01 只差 0.0005）；
- 其余三个不过。

⇒ 可以写「merge 在 NF4 上显著更差」，但那条「刚过」的要在正文里带出 Bonferroni 修正。

## 7. 复算命令（原样可跑）

```bash
python -X utf8 C:/Users/<USER>/finagent/docs/research/_lane-lifecycle-20261031/_calc_quant.py
```

期望输出（关键行）：

```
B_nf4   vs B_bf16        x=149 y=156 net= +7 b=19 c=12 m=31 pi=15.27% p2=0.281 ...
R_nf4   vs R_bf16        x=162 y=167 net= +5 b=10 c= 5 m=15 pi= 7.39% p2=0.302 ...
M_nf4   vs M_bf16        x=145 y=167 net=+22 b=31 c= 9 m=40 pi=19.70% p2=0.00068 ...
R_bf16  vs M_bf16        x=167 y=167 net= +0 b= 0 c= 0 m= 0 pi= 0.00% p2=1 ...
R_nf4   vs M_nf4         x=162 y=145 net=-17 b=11 c=28 m=39 pi=19.21% p2=0.00948 ...
```

## 8. 本节怎么算我错

1. **若 `ok` 字段不是「判对」而是「解析成功」** ⇒ 上面所有通过率都会被高估。**已核一半**：脚本自证 `summary.n_ok == sum(detailed.ok)`（6/6 相符），但 `ok` 的判定语义来自 `evals/run.py` 的 `_score_*`，我**没有重读那个判分器**。⇒ 标**半未核**。
2. **若这 203 题与训练语料的「骨架/模板」高度重叠** ⇒ "换语料" 的迁移解释不成立，只能读成「同分布重测」。**未核**（评测侧无 `skeleton_id`，我没有做模板级去重）。
3. **若 `M_nf4` 的 merge 实现有 bug（不是量化本身）** ⇒ §3 的机制归因错。**未核**：我没有读 merge 代码，也没有用第三个独立实现复算 `M_nf4`。
4. **若 203 题的难度分布与 1095 面差很远** ⇒ 不能把「NF4 无损失」的结论外推。**已核其不存在**：1095 上根本没有 bf16 臂（§5），所以外推本来就不该做。
5. **若 π=m/n 的 MDE 口径不适用**（`§9.2.5` 自己标了"未核"）⇒ 表里的 MDE 列只是事后诊断，⛔ 不能当预注册闸。**已在 §2 表头标明**；保守 π=0.5 的 MDE 是 **25.05 题（12.3 pp）**，按那把尺连 `M_nf4 vs M_bf16` 的 22 题都不够 —— 这两种读法**必须同时写**。
