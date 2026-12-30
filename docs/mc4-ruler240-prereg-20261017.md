# 预注册冻结 · δ 三支的第二把尺 `hard_ruler_v3`（240 题 / 16 簇，2026-10-17）

> **用户裁决（逐字）**：「14. 先造尺：先花 CPU 造 240 题 / ≥16 簇的 magnet_collq 尺并预注册冻结，再开四臂 GPU 运行（≈115 GPU h）。」
> **冻结时刻**：`2026-10-17 12:30:00`（⚠ 取自写入时的 `date`，与写盘同一个命令 —— 见 §7）。
> **冻结对象**：`evals/_gen_mc4_hard_ruler_v3.py`（生成器）· `logs/tmp/_mc4/hard_ruler_v3/{tasks.jsonl,META.json}`（产物）·
> `docs/marathon/four_arm_verdict.py`（δ 支读数）· `logs/tmp/_mc4/_chain_four_arms.sh`（评测协议）。
> **⛔ 本件不新增任何守卫 / 钩子 / 自动动作**；只冻结一把尺、一条读数路径与一个评测协议。

---

## 0. 它禁止什么 / 它强制作出什么可测差别

| 项 | 内容 |
|---|---|
| **禁止** | 拿 **48 题主尺**的 Δ 去判 δ 三支（`MDE(48)=0.330 > δ=0.15` ⇒ 结构上判不了）。旧读法会打出「Δ=−0.05 ⇒ 次出口不达标」这种**看起来像结论、其实是噪声**的话。 |
| **禁止** | 把 δ 支的不可判**外溢**成主出口不可判（规矩 4 的原始病形）。 |
| **强制** | δ 三支（次出口 `Δ(A3−A0)` / OT 等价 / LOSE−Δ）**只**读 `hard_ruler_v3`（240 题 / 16 簇），且**只读 L∈{0,48}**。 |
| **强制（可测）** | 器缺件 ⇒ 打印 `[SECOND] Δ(A3−A0)=**判不了**` 且 `delta_decidable=False`；主出口照旧可判。 |
| **可测差别** | `four_arm_verdict.py --selftest` 的 **δ 仪器 4 格**：① 第二把尺上 LOSE ⇒ Δ 支必须起（`rev=[]`、`delta_label=ruler3`、`n=240`）；② 同峰 ⇒ WIN 且 `secondary_ok=True`；③ 缺件 ⇒ 主出口 WIN、δ 支 `None`；④ strict/lenient 在 Δ 支上判反 ⇒ `flip=True`。**若实现退回主尺读 Δ，① 必红**（主尺 n=48 ⇒ `delta_decidable=False`，Δ 支起不来）。 |
| **⛔ 不动** | 主出口两条检验、`REV_FLOOR=0.033`、`REV_SEED_AGREE=5`、`ARMS={0,16,31,48}`、`c` 向量、`δ=0.15`、主尺 `hard_ruler_v1` 的 48 题 / 8 簇 —— **一个都不改**。 |

---

## 1. 构造（⛔ 先写死，再生成）

**16 簇 × 15 句式 = 240 题**，全部 `sub_axis=magnet_collq`；每题 `gold=get_industry_stocks(industry=申万一级名)`，
`criteria.args_any=[{口语名},{申万一级名}]`（lenient 读法；**strict 另按 `slots.sw` 判** —— 与 `four_arm_verdict.py` 规矩 7 同口径）。

| # | 申万一级（`slots.sw`） | 口语名 | 来源 |
|---|---|---|---|
| 1–8 | 食品饮料 / 电子 / 电力设备 / 国防军工 / 非银金融 / 房地产 / 医药生物 / 家用电器 | 白酒 / 半导体 / 光伏 / 军工 / 券商 / 地产 / 医药 / 家电 | `v1-heldout`（沿用 v1 的 held-out 口语名） |
| 9–16 | 有色金属 / 建筑材料 / 机械设备 / 煤炭 / 交通运输 / 社会服务 / 商贸零售 / 轻工制造 | 锂矿 / 玻璃 / 机床 / 动力煤 / 物流 / 餐饮 / 百货 / 包装 | `v3-new`（**训练语料 0 次出现**，生成时当场断言） |

- 15 个句式：前 4 = v1 的 4 句式；后 11 新写。**生成器不靠手写名单**判重叠 —— 它从 v2 语料里**抽出全部
  `get_industry_stocks` 题的句式**（`slots.industry` / `slots.sw` / `args_any` 三处取名字做归一化），再与本尺句式比。
- **F7 句式重叠 = 4/15 = 26.7% < 50%**（`META.json` 的 `template_overlap_with_training`）。
  ⚠ 实测订正（2026-10-17，造尺过程中）：生成器一度有一个「从题面里 行业 之前抽名字」的兜底，会把
  「列出食品饮料」整段当名字 ⇒ 归一化后把 `列出{N}行业的所有成分股。` 变成 `{N}行业的所有成分股。`
  ⇒ 重叠被**低估成 3/15**；删掉兜底后回到 4/15。**少算重叠 = 泄漏方向的失明**，故按 4/15 冻结。
- **每簇恰好 15 题**、`id`/`input` 唯一、`build_prompt` 产出唯一 —— 全在 `validate()` 里，`--selftest` 喂了 5 条已知坏（重复 id / 15 簇 / 某簇 14 题 / 新名落回训练别名「软件」/ 句式重叠 8/8）**全部按预期红**，真构造**绿**（rc=0）。

### 泄漏审计（逐字命令 + 实测输出）

```bash
python -X utf8 -c "
import pathlib
R=pathlib.Path('logs/tmp/_mc4/magnet_corpus_v2')
fs=[R/'tasks.jsonl',R/'y_hard.jsonl',R/'train_prompts.jsonl']
txt=[p.read_bytes().decode('utf-8') for p in fs]
print('files',[p.name for p in fs],'bytes',[len(t) for t in txt])
for n in ['锂矿','玻璃','机床','动力煤','物流','餐饮','百货','包装']:
    print(n, sum(t.count(n) for t in txt))
"
```
实测（2026-10-17 12:26）：
```
files ['tasks.jsonl', 'y_hard.jsonl', 'train_prompts.jsonl'] bytes [284972, 98832, 822181]
锂矿 0
玻璃 0
机床 0
动力煤 0
物流 0
餐饮 0
百货 0
包装 0
```
⚠ **口径边界（诚实写法）**：这 8 个名字的断言是「三份训练语料的**任何字符位置**出现 0 次」。
前 8 个 `v1-heldout` 名字**不**作这个强断言 —— 实测它们在语料里出现过（白酒 10 / 半导体 22），
但那**不在 `get_industry_stocks` 的口语名→正式名映射位上**（是新闻检索题的关键词内容）。
它们的 held-out 性沿用 v1 尺的既有论证（`A5 §4.4` / `P2.5`），**本件不重开那个论证**。

---

## 2. 为什么是 240 题：MDE 必须 ≤ δ

δ 三支的效应阈值是 `δ=0.15`（`A5 §4.4`）。配对 McNemar 的 MDE = `Z_SUM_AEFF · sqrt(PI_MAX / n)`，
两个常数**从生产者 `a5_llm_instantiation.py` 读**（⛔ 不在这里重写公式）。

```bash
python -X utf8 -c "import sys;sys.path.insert(0,'docs/marathon');import a5_llm_instantiation as a;print('Z=%.16f PI_MAX=%.16f'%(a.Z_SUM_AEFF,a.PI_MAX));print('MDE(48)=%.6f  MDE(240)=%.6f'%(a.Z_SUM_AEFF*(a.PI_MAX/48)**0.5,a.Z_SUM_AEFF*(a.PI_MAX/240)**0.5))"
```
实测输出（2026-10-17）：
```
Z=2.8015852181129683 PI_MAX=0.6666666666666666
MDE(48)=0.330170  MDE(240)=0.147657
```
⇒ `MDE(48)=0.3302 > 0.15`（δ 支不可判）· `MDE(240)=0.1477 ≤ 0.15`（δ 支可判）。
**240 是满足 `MDE ≤ δ` 的最小 16 的倍数**（n=224 ⇒ MDE 0.1528 > δ；n=240 ⇒ 0.1477）。

⚠ **为什么主出口不换这把尺**：`REV_FLOOR=0.033` 是在 **48 题**上实测冻结的
（`docs/mc4-fourarm-reversal-prereg-20261017.md` §5 逐字：换尺 ⇒ 噪声基线**必须重测并重新冻结**）。
⇒ 主出口与反序支**继续读 `hard_ruler_v1`**；本尺只当 δ 仪器。**两把尺服务两套分支，⛔ 不混。**

---

## 3. 评测协议（只加 12 件，⛔ 不加训练）

| 项 | 主尺（不变） | δ 尺（本件新增） |
|---|---|---|
| 尺 | `hard_ruler_v1` 48 题 / 8 簇 | `hard_ruler_v3` 240 题 / 16 簇 |
| 臂 | L ∈ {0,16,31,48} | **L ∈ {0,48}**（δ 只用 `score(48)−score(0)`） |
| seed | 6 | 6 |
| 产物 | `_ruler_runs/s{seed}_ruler1_arms_L{L}.json`（24 件） | `_ruler_runs/s{seed}_ruler3_arms_L{L}.json`（**12 件**） |
| 缺件 | 主判 rc=2 | **δ 三支判不了；主出口不受影响** |

- 评测器**冻结不改**（`_eval_magnet_arm.py`，`--corpus` 换尺 + `--tag ruler3`；它自己会跳过已存在的产物 ⇒ 幂等续跑）。
- 链脚本 `logs/tmp/_mc4/_chain_four_arms.sh` 已改：24 训 + 24 主尺评 + **12 δ 尺评**；
  干跑（无 `--go`）逐条打印全部命令 —— 实测 `rc=0`，末行 `干跑结束`。
- ⚠ 评测单件耗时**未实测**（⛔ 不写死）：240 题 ≈ 主尺 48 题的 5 倍题量，12 件 ≈ 2.5 个主尺评的当量；
  训练侧约 **115 GPU h**（24 × 4.79 h，pilot 实测 76 s/步 × 227 步）。

---

## 4. 一行复算（尺的构造与泄漏，任意时刻可重跑）

```bash
python -X utf8 evals/_gen_mc4_hard_ruler_v3.py --selftest && python -X utf8 evals/_gen_mc4_hard_ruler_v3.py
```
⚠ 第二条会**重写** `logs/tmp/_mc4/hard_ruler_v3/`（确定性：seed=20261017 + 固化列表 ⇒ 逐字节可复现；
旁挂哈希给出唯一判据：重跑后 `sha256sum -c` 必须仍 OK）。

---

## 5. 什么时候可以改（复活 / 重裁条件）

- **重测噪声基线**：尺换了（题数/簇结构变）⇒ `REV_FLOOR` 必须重测（本条对**主尺**的分支尤其要紧）。
- **δ 仪器换尺**：只有两条合法路径 —— ① `MDE(n) ≤ δ` 且 `n ≥ 240` 的新尺；② 增大 seed 数（MDE 与 n 同量纲，
  但 seed 数变了 `G7` 与 `REV_SEED_AGREE` 都要重算）。⛔ **不许因为「Δ 不显著」去换尺** —— 那正是这把尺存在的目的。
- **不构成重裁理由**：四臂跑出来判决不好看；`Δ` 落在 δ 附近。

---

## 6. 本件**不**声称的事

- ⛔ 不声称「240 题尺能替代主尺」；⛔ 不声称「16 簇 = 16 个独立总体」（簇间相关性未测，符号翻转检验按簇独立近似 —— 与 A5 §4.4 同一近似，**本件不改进也不加重**）。
- ⛔ 不声称 OT 分支已实现：`A5 §4.4` 写了 OT 等价支，但**没有给出检验定义**，`four_arm_verdict.py` 也**未实现**它 ——
  ⭐ 这是**已记录的开口**（`A5 §4.4` 与代码的差），本件**不发明**一个 OT 定义去把它填上。

---

## 7. 冻结方式

- 旁挂哈希：`docs/mc4-ruler240-prereg-20261017.sha256`（覆盖：本件 · 生成器 · 判决器 · 链脚本 · 产物 `tasks.jsonl` 与 `META.json`）。
- **写入时刻**：见文首 `冻结时刻`（⭐ 与 `date` **同一个命令**里读出来并写进本件，⛔ 不是事后补写）。
- 校验：`sha256sum -c <(grep -v '^#' docs/mc4-ruler240-prereg-20261017.sha256)` ⇒ 全部 OK。
