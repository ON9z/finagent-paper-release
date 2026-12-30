# P-16 / A3 对照臂：**语料已建、判据已冻结、⛔ 尚未训练**（2026-10-31 21:14:21 +0800 · 零 GPU）

> 来源：`logs/tmp/_blk_1550_20261031.md` §15.50.8 的预注册（P-16，⛔ 未跑）。
> 本件只做一件事：**在拿到 A3 任何读数之前**，把「造哪 6 行」这个唯一的研究者自由度**写死并存哈希**。
> ⛔ 未训练 · ⛔ 未碰 `arms_L0`（冻结件）· ⛔ 未改任何 `src/` · ⛔ 未 commit · ⛔ 未写生产库。

## 1. 要分开的是哪两件事

| 臂 | 语料行数 | 总优化步 | warmup | v3 口径 | 来源 |
|---|---:|---:|---:|---:|---|
| A0 `arms_L0` | 1212 | 227 | 6 | **216** | §15.50.8 |
| A1 `arms_L0_plus_alias6` | 1218 | 228 | 6 | **186** | §15.50.8 |
| A2 `arms_L0_plus_placebo6` | 1218 | 228 | 6 | **197** | §15.50.8 |
| **A3 `arms_L0_plus_dup6`** | **1218** | **228** | **6** | **？** | **本件（新建）** |

⇒ **A1/A2 相对 A0 掉的 19–30 分，是「那 6 行的内容」造成的，还是「多 6 行 ⇒ 多 1 步 + 打乱」这类纯机械变量造成的？**
A3 把 6 行换成**语料里本来就有的行**（逐字复制），行数/步数/打乱与 A1/A2 **全等**。

## 2. 判据（⛔ 看到任何 A3 读数后不许改）

```
|A3 − 216| ≤  3   ⇒ 破坏来自【新增行的内容】（A1/A2 的跌落是真的）
|A3 − 216| ≥ 15   ⇒ 破坏来自【行数/步数/打乱】这类纯机械变量
                    ⇒ A1 − A2 的 +7 必须重新解释，⛔ 不许再当剂量证据
 4 … 14           ⇒ 判不了（无主带，⛔ 不许事后挑一边）
```
⚠ 上限侧的**仪器地板**：跨 seed 波动 2–5 分 ⇒ ≤3 与 ≥15 之间的 4–14 是**主动承认「这把尺分不开」**，⛔ 不是留给事后挑边的余地。

## 3. 选哪 6 行（本轮唯一的研究者自由度 —— 在拿读数前写死）

规则，按顺序执行，**无人工挑选**：

1. 只看 `arms_L0/tasks.jsonl` 里 `skeleton_id == "mc_ind_collq"` 的 **96** 行 —— 与 A1/A2 新增行**同一个 skeleton、同样两种措辞**；
2. 按**文件出现顺序**扫描，取 `criteria.args.industry` **不在**尺金标 16 个申万一级里的**前 3 个不同行业**；
3. 每个行业取**它在文件序里最前的两行**（= 第一个别名的两种措辞）⇒ 恰好 **6 行**；
4. ⚠ 若那两行**在 base 里本来就有同文重复**（复制会成三份）⇒ **跳过该行业**，顺延下一个（实测因此跳过了 `钢铁`）。

**结果**（`BUILD_INFO.json` 逐字记录）：

| 新 id | 源 id | 题面 |
|---|---|---|
| `a6_dup_00` | `mc_0097` | 猪产业行业有哪些股票？ |
| `a6_dup_01` | `mc_0098` | 列出猪产业行业的所有成分股。 |
| `a6_dup_02` | `mc_0105` | 化工行业有哪些股票？ |
| `a6_dup_03` | `mc_0106` | 列出化工行业的所有成分股。 |
| `a6_dup_04` | `mc_0119` | 纺织行业有哪些股票？ |
| `a6_dup_05` | `mc_0120` | 列出纺织行业的所有成分股。 |

⚠ **为什么带「不在尺金标里」这个过滤**：A2 的安慰剂正是这么选的（`_build_alias6_placebo_20261021.py` 自己的断言）。若复制的行指向尺**会测**的行业，复制本身就可能在**抬高** A3，把「机械变量」的读数污染成「内容有效」。

⚠ **为什么不选「文件前 6 行」**：实测那样选出来的是 **6 行 `sk_tc_mkt` 行情题**（`v3_0000…v3_0005`）—— skeleton 与 A1/A2 的 `mc_ind_collq` 不同，「形状」就没对齐，唯一变量就不再唯一。

## 4. 落盘与自证（全部 rc 取自**无管道**的运行）

| 项 | 读数 |
|---|---|
| 输出目录 | `logs/tmp/_mc4/arms_L0_plus_dup6/`（**新建**；⛔ 不写进 `arms_L0`） |
| 行数 | `tasks.jsonl` / `y_hard.jsonl` / `train_prompts.jsonl` 各 **1218** |
| 步数 | `1218 × 3 // 16` = **228**（与 `_train7b_student.py:96` 同一公式；⛔ 非推算） |
| sha8 | tasks `ffcaa694` · y_hard `e35889aa` · train_prompts `dda669b0` |
| base sha8 | tasks `d5831955` · y_hard `84c5d630` · train_prompts `49f74f7d` |
| 建盘件 | `logs/tmp/_mc4/_build_dup6_20261031.py` · 运行 `TRUERC=0` |
| 读回复核 | 三份件 id 相等 · `y_hard == criteria` · `prompt == build_prompt` · **新增 6 行逐字 == 源行** |
| 反泄漏 | 复制行与尺 240 题 `input` 逐字重合数 = **0** |
| 基线不动 | 前 1212 行的 id 顺序与 `arms_L0` 完全一致；`train_prompts.jsonl` 前 1212 行 **`diff` = 0 行** |

⚠ **行尾口径（必须写明，否则「逐字节」会被读大）**：`arms_L0/tasks.jsonl` 是 **CRLF**（369100 B，sha8 `d5831955` = A5 冻结值 `d5831955f36a`）。本件与 A1/A2 走同一条写入口（`newline="\n"`）⇒ **LF**。⇒ 与 `arms_L0` 的 tasks 件**仅行尾不同**；`train_prompts.jsonl` 本来就是 LF ⇒ 那一份**逐字节可比**（实测 diff 0 行）。

## 5. ⭐ 本轮抓到的三处**会静默出错**的地方（都是我自己踩的）

1. **解释器错 ⇒ 语料会静默丢掉工具清单。**
   `python`（3.14）下 `evals.run.tools_hint()` 抛 `No module named 'structlog'`，被它自己的 `except` 兜成一句
   **`（取工具 schema 失败：…）`** 写进 prompt —— 长度 43，而正常是 **916**。
   ⇒ 若没有「基线 prompt 重算必须 == 盘上那份」这条断言，1212 行会**整批换掉**，而文件照样能解析、训练照样能跑。
   ✅ 正解：建盘**必须**用 `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（或 `venvs/train-qlora`），两者实测都返回 916 字符。
2. **原地改 id ⇒ 改的是 `base` 里那批 dict 本身**（`extra` 里存的是 `base` 的**引用**）。
   第一次跑就撞上 `⛔ id 重复`。✅ 修法 = 复制前 `json.loads(json.dumps(t))` 深拷贝。
3. **`source_ids` 在改 id 之后才采集 ⇒ 全写成 `a6_dup_00<-a6_dup_00`**（来源丢失）。
   ✅ 修法 = 改名**之前**先存 `src_ids`。

## 6. 起跑命令（⚠ 等 GPU 空档；本机单卡 8 GB，7B QLoRA ≈ 6 h）

```
# 前置：同一 seed s20261019（与 A0/A1/A2 同一个），评测尺 hard_ruler_v3 240 题
"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 scripts/mc4_qlora_train.py \
  --corpus logs/tmp/_mc4/arms_L0_plus_dup6 \
  --out    logs/tmp/_mc4/arms_L0_plus_dup6_run/s20261019 \
  --config full --seed 20261019 --base 7b --epochs 3
# 训练日志里必须出现 data=1218 total_opt_steps=228 warmup=6 —— 三者任一不等 ⇒ ⛔ 不得开始评测
```

⚠ **起跑前的三条硬前置**（写在这里，⛔ 临场不许放松）：
1. 日志行 `data=… total_opt_steps=228 warmup=6` **逐字**出现（⛔ 不认「差不多」）；
2. MANIFEST 闸 `--expect-seed 20261019` 绿；
3. 评测口径与 A0/A1/A2 **同一条命令、同一个 `--max-new`**（⛔ 不许临时改）。

## 7. 本件**不证明**什么

- ⛔ 不预测 A3 会落在 216 还是 190（本节只有判据，没有读数）；
- ⛔ 不证明 A1/A2 的跌落「是内容造成的」；
- ⛔ 不覆盖 A0 与 A1/A2 之间那 **1 步**的差（预注册文件早就写「A0 只作描述性参照」）；
- ⛔ 不解决 C58 的「本仓无法把格式与内容分开归因」—— 那是另一条缺口（需要格式对照臂）。

## 8. 〔2026-10-31 21:2x 补记〕把「228 / warmup 6」钉到**产出它的那个函数**上

§6 里那条硬前置要求日志逐字出现 `total_opt_steps=228 warmup=6`。⚠ 但那个数**不能**只是我在 §4 里推算的 —— 必须来自训练器自己那一行：

- `scripts/mc4_qlora_train.py:407` 逐字 `total_steps = max(1, (len(data) * cfg["epochs"]) // cfg["grad_accum"])`
- `:408` 逐字 `warm = max(1, int(total_steps * cfg["warmup_ratio"])) if total_steps > 1 else 0`
- `:409` 逐字 `print(f"data={len(data)} epochs={cfg['epochs']} total_opt_steps={total_steps} warmup={warm}")`
- `:529` 把同一个 `total_steps` 写进 `_ckpt/STATE.json`

⇒ A3：`1218 × 3 // 16` = **228**，`int(228 × 0.03)` = **6** —— 与 §4 的 228 一致（准则 32：量到的那一份 = 写下的那一份，且出自同一函数）。

⭐ **独立交叉自证（不是我自己的算术）**：同一公式在**正在跑的** R2 臂上已有实测落盘值 ——
`arms_v6_r2_20261031/s20261020/_ckpt/STATE.json` 实测 `n_train 1212 · total_opt_steps 227`，
而 `1212 × 3 // 16` = 227 ⇒ 公式在**同一训练器、同一 `--config full`、同一 `epochs 3`** 下已被一次真实运行复现。
⚠ A3 与 R2 臂的差别只有 `len(data)`（1218 vs 1212）与 `--base`（7b vs 7b，相同）。

**复核（21:2x，无管道）**：`arms_L0_plus_dup6` 三件 sha8 仍为 `ffcaa694 / e35889aa / dda669b0`（与 `BUILD_INFO.self_sha8` 全等）· `tasks.jsonl` 行数实测 **1218**。

⚠ 本补记**不改变** §2 的判据、§3 的选行规则、§6 的三条硬前置 —— 只把它们要断言的数**钉到源函数**。

## 9. 〔2026-10-31 22:1x 补记〕§6 硬前置③ 里那个「同一个 `--max-new`」**钉死 = 256**（⚠ 默认值会骗人）

§6 只写了「与 A0/A1/A2 同一条命令、同一个 `--max-new`」，**没写那个数是多少**。现在查实：

```
"…/_eval_magnet_arm.py" --seed 20261019 --arm logs/tmp/_mc4/_arms_7b/<臂> \
  --corpus logs/tmp/_mc4/hard_ruler_v3 --tag ruler3 --max-new 256
```

⚠ **必须显式写 `--max-new 256`**：`_eval_magnet_arm.py:243` 的默认值是 **4096**，不写就**不是** A0/A1/A2 的口径。

### 9.1 三条证据，都从产出物自己读（⛔ 不靠回忆）

1. **启动器没传这个 flag**：`logs/tmp/_mc4/_queue_expA_20261021.sh:106-107` 逐字只有
   `--seed / --arm / --corpus / --tag`，**没有** `--max-new`。
2. **产物记账 = 256**：`_ruler_runs/s20261019_ruler3_arms_L0.json` / `…_plus_alias6.json` /
   `…_plus_placebo6.json` 三份**全部** `max_new_tokens: 256`。
3. ⭐ **它真的没被截断（直接量，不是代理）**：三臂的 `_raw/s20261019_ruler3_<臂>/details_raw.jsonl`
   共 240 行，`raw` 是最长 **65 字符**（A0 最长 61、众数 61，共 189 条）。
   ⇒ 256 token ≈ 700+ 字符，**答案离预算差一个数量级 ⇒ 截断在这三臂上不可能发生**。

### 9.2 ⚠ 一个**会骗人的**警告，已经有人登记过

`_eval_magnet_arm.py:245` 的 help 逐字：

> ⚠ 冻结引擎是 256，实测 256 档有 **19/240** 次 length 截断 ⇒ 「256 档的数是截断产物」，⛔ 不要用默认 256 做对照

⚠ 这句话若被单独引用，会把 A3 推向 4096 —— 那**恰好会破坏与 A0/A1/A2 的可比性**。
本仓**早就登记过**它不适用：`docs/llm-lifecycle-transfer-formal-spec-20261022.md:470` 逐字

> ⚠ **但⛔ 不能推广**：记忆里「256 档有 19/240 次 length 截断」来自**另一族语料**（`hard_ruler_v1`）

⇒ `hard_ruler_v3` 的 A 系列**不受这条影响**；§9.1 第 3 条是它在这批臂上为假的直接实测。

### 9.3 普查（⛔ 别把上面当抽样）

`_ruler_runs/*ruler3*.json` 共 **16 份**：**15 份 `max_new_tokens: 256`**、**1 份 4096**
（`s20261019_ruler3_AN.json`）。⇒ 整个 `hard_ruler_v3` 的 L/A 系列都是 256 档，
A3 要在同一档上比，否则「A3 − 216」比较的是两把尺。

### 9.4 A3 起跑前的完整清单（⛔ 现在跑不了：GPU 被 R2 占着，22:09 起 227 步 ≈ 4.55 h）

1. 训练：§6 那条命令原样（`--corpus logs/tmp/_mc4/arms_L0_plus_dup6 --out …/s20261019 --seed 20261019`）；
2. 日志**逐字**出现 `data=1218 total_opt_steps=228 warmup=6`；
3. MANIFEST 闸 `--expect-seed 20261019` 绿；
4. 评测：**`--max-new 256` 显式写**（见 §9.1），`--corpus logs/tmp/_mc4/hard_ruler_v3 --tag ruler3`；
5. 比对的基线数是 **A0=216 / A1=186 / A2=197**（240 题，256 档）。

⚠ **本节的边界**：⛔ 不预测 A3 落在哪；⛔ 未核 `_raw` 里那 2 条 14 字符的输出是什么（可能是拒答/空）；
⛔ 未核 A0/A1/A2 三份产物除 `max_new_tokens` 外是否有别的口径差 —— 只核了它、`decoding` 与 `corpus`。
