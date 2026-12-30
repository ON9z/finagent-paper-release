# B→C 消融的混淆：外部文献 + 我自己语料的实测成分 — 2026-11-05 13:5x

> 外部文献经 `POST /v1/tools/fetch` 逐篇核验（10/10 通过，见
> `FINDING-DEEPSEEK-SEARCH-FETCH-20261105.md §4`）。
> 语料成分由确定性脚本当场算（`logs/tmp/_mc4/` 内联复跑，命令见 §6）。
> ⛔ 本文**不改** `PREREG-3ARM-PROCESS-ABLATION-20261105.md` 的任何判据/分母。

---

## §0 一句话

我预注册里写的「B→C 是两个自变量」**说轻了**：实测 C 臂 `steps` 里 **83.9% 的数字串是输入的原样回显**，
⇒ 「过程监督」在这份语料里**主要不是新信息，是把输入抄一遍**。
外部文献（EMNLP 2024）进一步说：**打乱这些 token 顺序、甚至只留少数关键 token，提升照样在**。
⇒ 臂 D（等长填充）是**必要但不充分**的；要归因给「过程」，还得补一个**顺序对照**。

---

## §1 我自己语料的实测成分（⛔ 先量再设计）

面：`logs/tmp/_mc4/mc4_corpus_v10process_n200_20261104`（= **C 臂**），`y_hard.jsonl` 里 200 行 `v8cmp`

`y_hard` 的形状（实测）：
```json
{"steps": ["<3 条字符串>"], "fields": {"answer": "<数>"}}
```

| 量 | 值 | 备注 |
|---|---:|---|
| `y_hard` 完整 JSON 字节（200 行合计） | **50,238 B** | ✅ 与预注册 §3.0 表的 50,238 **逐字节相符** |
| 其中 `fields`（= 裸答案，即 B 臂的目标） | **6,011 B** | ✅ 与预注册的 6,011 **相符** |
| ⇒ `steps` 实际占 | **44,227 B** | 占 C 的 v8cmp 目标的 **88.0%** |
| `steps` 里数字串总数 | 2,798 | |
| 其中**逐字出现在该题 `input` 里**的 | **2,348 = 83.9%** | ⇒ 这些 token 在输出里**没有任何新信息** |

### 1.1 分族（⚠ 这一列比总数重要）

| 族 | 数字串 | 回显 | 回显率 |
|---|---:|---:|---:|
| `med_close` | 1,053 | 953 | **90.5%** |
| `avg_close` | 1,025 | 915 | **89.3%** |
| `max_drop` | 520 | 440 | **84.6%** |
| `max_dd` | 120 | 40 | 33.3% |
| **`up_streak`** | 80 | **0** | **0.0%** |

⇒ ⭐ **两条截然不同的臂藏在同一个「C 臂」里**：
- `med_close` / `avg_close` / `max_drop`（**2,598 / 2,798 = 92.9% 的数字串**）：
  steps 基本是**把输入的价格串排一遍序/列一遍**，再在最后一步做一次除法。
- `up_streak`：**0 回显** —— 它的 steps 是**真的新数字**（连续计数）。

⚠ 但 `up_streak` 恰好是 **`p_max = 35.25%` 的先验塌缩族**
（`FINDING-GOLD-CARDINALITY-CENSUS-20261105.md §5`，金标众数 `answer=2` 占 35.25%）。
⇒ ⭐ **唯一「过程确实带新信息」的那一族，恰好是**结果指标读不出效应的**那一族。**

---

## §2 外部文献（已核验）

### 2.1 最要命的一篇：`arXiv:2406.14511`（EMNLP 2024）

**Wadhwa, Amir, Wallace — "Investigating Mysteries of CoT-Augmented Distillation"**
（提交 2024/06/20；页上编号 `2406.14511` 已核 ✅）

摘要逐字（我从 abs 页抓的原文，⛔ 非转述）：

> (1) Placing CoT sequences **after labels** (rather than before) realizes consistently better
> downstream performance — this means that **no student "reasoning" is necessary at test time**
> to realize gains.
> (2) …they **need not be coherent reasoning sequences** to yield improvements; performance
> increases are robust to **permutations of CoT tokens**.
> (3) a **small number of key tokens** are sufficient to achieve improvements equivalent to
> those observed when full rationales are used in model distillation.

⭐ ⇒ 三条**直接命中**我的 B→C：
1. 「不需要真的推理，只要那些 token 在训练时出现过」；
2. 「**打乱顺序**照样涨」；
3. 「**少数关键 token** 就够」。

⚠ **作用域差别（⛔ 不许直接搬）**：它做的是**把 CoT 追加在 label 之后**、
学生**测试时不生成 CoT**；我的 C 臂是**把 steps 放进目标里**。两者不是同一件事。
⇒ 但它的结论对我的设计**提出了一条必须排除的替代解释**，而不是替我下结论。

### 2.2 其余三篇（已核验，用作边界条件）

| arXiv | 标题（页上原文） | 与我的关系 |
|---|---|---|
| `2502.12143` | Small Models Struggle to Learn from Strong Reasoners | 小模型（≤3B）**长 CoT 反而更差**；我是 7B ⇒ ⚠ 结论可能不迁移，必须自己测 |
| `2502.18001` | Unveiling the Key Factors for Distilling CoT Reasoning | **粒度与格式**是独立因素；人类标注 CoT 反而不如模型生成 |
| `2607.22629` | Masked **Self**-Distillation: Internalizing the CoT | 剂量-反应 `k ∈ {0,100,1000}`；⚠ 其 `k>0` 仍把 token 数与内容混在一起 |

### 2.3 基础文献（编号已核验）

`2201.11903` Wei et al. CoT 提示 · `2212.08410` Magister et al. 教小模型推理 ·
`2305.02301` Hsieh et al. Distilling Step-by-Step · `2305.20050` Lightman et al. Let's Verify Step by Step ·
`2212.10001` Wang, Boshi 等 CoT 提示到底什么在起作用 · `2211.14275` Uesato et al. 过程 vs 结果反馈

---

## §3 我的设计缺口：臂 D 是必要的，但**不够**

预注册 §3.0 已点名臂 D（等长填充：同样的价格串、同样的步数，但**不做求和与除法**）。
⇒ 它隔离「**长度**」。**这是对的，保留。**

⚠ 但按 §2.1，光控长度不够 —— 因为「打乱顺序照样涨」意味着
**「长度」和「内容连贯性」之外还有第三个变量：token 的【身份】**（哪几个 token）。

⇒ ⭐ **建议补臂 E（本轮不排，GPU 已被 P1 占满；写下来免得事后编故事）**：

| 臂 | 目标 | 与 C 的差别 | 字节数 | 隔离什么 |
|---|---|---|---:|---|
| C | 答案 + 真 steps（阶 1 价格 → 阶 2 运算 → 阶 3 结果），键序 `steps,fields` | — | 50,238 | — |
| **D** | 答案 + 等长填充（同价格串、同步数、**无运算**） | 删掉运算 | ≈50,238 | **长度**（D vs B） |
| **E** | 答案 + **同样那 44,227 B 的 token，步内顺序打乱** | 只改顺序 | 50,238 | **连贯性**（E vs C） |
| **F** | 答案 + **只留最后一步**（那一句含答案的算式） | 只留关键 token | 大幅变小 | **token 身份**（F vs C） |
| **G** | 同 C，**键序换成 `fields,steps`** | 只改键序 | **完全相等** | **位置**（G vs C） |

⭐ **E 与 F 的成本极低**：字节数与 C **完全相同** ⇒ 排除了长度这个自变量，
   只改内容，**归因最干净**。
⚠ **F 是 Wadhwa 的第 (3) 条在我的域里的直接检验**：如果只留最后一句算式
   就拿到 C 的全部提升，那「过程监督」这个名字就不能用。

⚠ **一个几乎零成本的对照：键序**

`y_hard` 现在的键序是 `{"steps": …, "fields": …}` ⇒ **label 在 steps 之后**，
正是 Wadhwa §(1) 说的**较差**那种排法。

✅ **已核（2026-11-05 13:5x）**：训练器 `scripts/mc4_qlora_train.py:126-131` 的 `encode()` 里是

```python
msgs = [..., {"role": "assistant", "content": json.dumps(row["answer"], ensure_ascii=False)}]
```

而 `row["answer"]` 直接来自 `json.loads(y_hard.jsonl)`（`:110`）。
Python 的 `json.loads` **保留文件里的键序**，`json.dumps` **原样输出**，中间**没有任何重排**。
⇒ ⭐ **键序是一个真实、可动、且【字节数完全不变】的自变量。**

⇒ **臂 G（键序对照）**：`{"fields": …, "steps": …}` —— 内容一字不改、字节数完全相等、
   只把 label 提到 steps 之前。⚠ 它与 C 的唯一差别就是顺序。
   ⇒ 若 Wadhwa 的结论在金融域成立，**G 应当 ≥ C**。
   ⛔ 这是一条**可证伪的预测**：若 G < C，说明该结论在我这个域、这个 7B 模型上**不迁移**。

⚠ 但注意：**F（只留关键 token）与 G（键序）回答的是两个不同的问题** ——
   F 问「是不是只要那几个 token 在」，G 问「token 的位置算不算数」。两者都要。

---

## §4 ⚠ 这条混淆**会不会解释掉**已有读数（⛔ 我不下判决）

- A→B 的净变化**不涉及**长度（B 只加裸答案 6,011 B，与 A 同为答案粒度）
  ⇒ ⚠ 但 B 比 A 多了 **200 道题的监督**（行数变了）⇒ 那不是长度混淆，是**样本量**混淆。
- B→C 的 +55.9% 字节里，**88.0% 是 steps**，而 steps 的 **83.9% 数字串是回显**
  ⇒ ⭐ 「更多监督量」这句话应当被更精确地写成
    「**更多【重复输入】的 token + 一次真运算**」。
- ⛔ 我**不**据此宣布 B→C 无效 —— 它的读数还没出（P1 在跑，75/264）。
  本文只是把**替代解释预先分配好**（预注册 §3.4 的同一做法）。

---

## §5 ⛔ 本件不做的

- ⛔ **不改预注册**。§3 的臂 D/E/F 是**新增对照**，⛔ 不替换已写死的 B→C 判读规则。
- ⛔ 不许把 `2406.14511` 的结论**直接搬到**我的域：它测的是「CoT 追加在 label 后、测试时不生成」，
  我的 C 是「steps 在目标里」。作用域不同已在 §2.1 写明。
- ⛔ 不许把「83.9% 回显」读成「过程监督没用」。它只说**这份语料的过程监督主要不是新信息**。
- ⛔ 本轮不排 D/E/F（GPU 7614/8188 MiB、100% util，P1 在跑）。

---

## §6 复跑

```bash
# 语料成分（§1 全部数字）
python -X utf8 -c "
import json,pathlib,re
d=pathlib.Path('logs/tmp/_mc4/mc4_corpus_v10process_n200_20261104')
rows=[json.loads(l) for l in (d/'y_hard.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
tasks={json.loads(l)['id']:json.loads(l) for l in (d/'tasks.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()}
v8=[r for r in rows if str(r['id']).startswith('v8cmp')]
print('完整 JSON 字节 =',sum(len(json.dumps(r['y_hard'],ensure_ascii=False).encode()) for r in v8))
NUM=re.compile(r'-?\d+(?:\.\d+)?'); tot=echo=0
for r in v8:
    inums=set(NUM.findall(tasks[r['id']].get('input','') or ''))
    for s in (r['y_hard'].get('steps') or []):
        for x in NUM.findall(s):
            tot+=1; echo+= (x in inums)
print('数字串 %d / 回显 %d = %.1f%%'%(tot,echo,100*echo/tot))
"

# 文献核验
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_ds_web_20261105.py verify 2406.14511 2502.12143 2502.18001 2607.22629
```
