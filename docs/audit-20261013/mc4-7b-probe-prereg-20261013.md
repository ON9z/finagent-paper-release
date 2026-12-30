# MC-4 本地大 base 零样本探针 —— 预注册（2026-10-13，**跑前冻结**）

> 服务：指令①（走、确保最优）+ 指令②（复核负结果）+ 指令③（蒸馏/训练必须成功）。
> 缘起：finding_14（§31 的「容量」证据 = 蒸馏老师自解自题 = 污染）⇒ 改跑**【本地】**大 base 独立复核；顾问 **r61** 设计定案（`deepseek-mc4-round61-probe-design-20261013.md`）。
> ⛔ 本件在**跑之前**冻结判据；⛔ 跑后不得改判据（改 = 事后挑口径）。

## 1. 装置（与既有读数**逐字同口径**）

- **底座**：`Qwen2.5-7B-Instruct`（同族控变量）· **bnb-NF4**（与 3B 参考臂**同量化档** ⇒ apples-to-apples）。
- **尺**：`logs/tmp/_mc4/confirm_v7_eval_dir`（cf7，288 题）—— 与 `_base_on_cf7.json`（3B-NF4 参考）**同一把尺**。
- **prompt / scorer / 生成参数**：复用**冻结**的 `scripts/mc4_probe_eval.py`（`build_prompt` · `SCORERS` · 贪心 `do_sample=False` · `max_new_tokens=256`），经 `logs/tmp/_mc4/_base7b_on_cf7.py` **猴补** `SNAP` 切换底座（⛔ 不改源文件）。
- **臂**：`B_nf4`（NF4 底座，⛔ 无 adapter）。
- **参考臂**：3B-NF4 零样本 = **215/288**（`_base_on_cf7.json`，on-disk）。
- ⚠ ⛔ **不并 GPU**（须等放大臂判决出、GPU 空）；⛔ 不写生产库。

## 2. ⭐ 冻结的硬核集（**13 条** = 对照臂 `sweep_v3` 的 **12 格全败**；`_hardcore_items.py` 现算）

| # | id | type | 期望 | (对照臂实得) |
|---|---|---|---:|---|
| 1 | `cf4_to_0030` | tool_call | `search_iwencai{query:"自由现金流 为正",channel:"news"}` | `search_news` |
| 2 | `cf4_to_0031` | tool_call | `search_iwencai{query:"应收账款 下降",channel:"news"}` | `search_news` |
| 3 | `cf4_to_0032` | tool_call | `search_iwencai{query:"商誉 占比 低",channel:"news"}` | `search_news` |
| 4 | `cf4_to_0033` | tool_call | `search_iwencai{query:"回购 注销 金额 大",channel:"news"}` | `search_news` |
| 5 | `cf4_to_0034` | tool_call | `search_iwencai{query:"量价齐升 突破",channel:"news"}` | `search_news` |
| 6 | `cf4_to_0039` | tool_call | `query_index_data{index_code:"399005"}` | `399001`（⚠ 对照表逐字在题面） |
| 7 | `cf4_to_0051` | tool_call | `get_recent_news{category:"policy"}` | `get_latest_policies` |
| 8 | `cf4_to_0060` | tool_call | `query_iwencai_stocks{query:"自由现金流 为正"}` | `"自由现金流 > 0"` |
| 9 | `cf4_cl_0015` | classify | `事件面` | `基本面`（⚠ 可能题面歧义） |
| 10 | `cf4_cl_0019` | classify | `事件面` | `基本面`（⚠ 可能题面歧义） |
| 11 | `cf4_cl_0065` | classify | `中性`（`|t|<1` 门） | `看多` |
| 12 | `cf4_cl_0067` | classify | `看多` | `看空` |
| 13 | `cf4_cl_0071` | classify | `中性`（`|t|<1` 门） | `看空` |

- **无歧义子集**（判「容量确认」用）：去掉 #9/#10（题面疑歧义）⇒ **11 条**。
- ⚠ #6 是本探针**最干净**的一条：答案（`中小100→399005`）**逐字印在题面**，答错 = 连读表都没做 ⇒ 与「容量/注意力」最同构。

## 3. ⭐ 判据（预注册 · 单侧 · **相对底模**，顾问 r61 Q2）

- **容量确认（⇒ 支2）**：7B-NF4 解出 **≥1 条【3B 底模也败】的硬核题**。
  - ⚠⚠ **必须是相对判据，⛔ 不是绝对条数** —— 自证抓出：**3B 底模自己就解了 `to_0051` + `cl_0019`**（绝对判据「解 ≥1 条硬核」⇒ 底模自己就过 ⇒ **不判别**）。
  - 首选子集 = `to_0039`→`399005` · `cl_0065/0067/0071`→`中性` · `to_0030-0034`→`search_iwencai`（底模对首选 4 条**全败**）。
- **只能判「上界 > 7B」（⛔ 非「非容量」）**：7B-NF4 相对底模**0 条新解** ⇒ 7B 仍可能在容量线以下，⛔ 不能反推「非容量」。
- ⚠ **单侧性**：零样本 pass 是**存在性证明**（7B 解 ⇒ 3B 的败可归因容量）；零样本 fail **不是不存在性证明**。
- **判决器**：`logs/tmp/_mc4/_judge_7b_probe.py`（v2 · 相对基线）—— **已双向自证**（已知坏样本=底模 ⇒ 0/13 变红；合成 `to_0039` 正例 ⇒ 变绿）。

## 4. 下游（顾问 r61 Q3 · ⚠ 两步边界，⛔ 不预建第二步）

1. **先**：跑本探针。若 **0 解** ⇒（依 r61 Q3）**锁 v3**，本轴收手。
2. **后**：若 **≥1 无歧义解出** ⇒ 改走「7B-NF4 当**本地教师** → 给残败族产标签 → **蒸回 3B**」smoke（⛔ 不需训 7B —— 8GB 边缘且未核）。
   ⇒ ⚠ 若 7B-NF4 **推理**都 OOM/超时 ⇒ r61 Q3 反例：本地教师路线同死 ⇒ **锁 v3**。

## 5. 附：稳健性读数（报告但不判决）

- 全尺 cf7 总分（288）—— 与 3B-NF4 的 215/288 对账（⚠ 是**同量化档零样本**对比，⛔ 非 bf16 绝对分）。
- 逐类 per_type —— 看 7B 是否只在 extract/format（天花板类）涨、而 tool_call/classify 不长（那样即便总分涨也不支持「容量解残败」）。

## 6. ⭐ 显存可行性（跑前算 · 解风险②「8GB 装得下吗」）

从已下载的 7B `config.json` 实算（`num_hidden_layers=28` · `hidden=3584` · `inter=18944` · `heads=28` · `kv_heads=4` · `vocab=152064` · `tie_word_embeddings=False`）：
- 参数量 ≈ **7.62 B** ⇒ **NF4 线性权重 ≈ 3.81 GB**。
- ⚠ 依 3B 的实测 repr（`n_quant_layers=252 = 36×7` ⇒ bnb **只量化每层 7 个 Linear**，⛔ **不量化** `embed_tokens`/`lm_head`）：
  - `embed_tokens` bf16 ≈ **1.09 GB** + `lm_head` bf16 ≈ **1.09 GB**（`untied`）⇒ 静态 ≈ **5.99 GB**。
- KV(bf16) 极小（cf7 输入短）：T=512 ⇒ 0.03 GB · T=2048 ⇒ 0.12 GB。
- ⇒ **总 ≈ 6.0 GB 静态 + ~0.5 GB（CUDA 上下文+激活）≈ 6.5 GB**，对上 **8188 MiB** 卡（放大臂 3B QLoRA **训练**峰值实测 **7329 MiB**）。
- **判**：**紧但可能装下**；⚠ **OOM 风险为真**。
- **退路（若 OOM，⛔ 仍不改源文件）**：`_base7b_on_cf7.py` 再猴补 `M._load`（把 `device_map={"":0}` 换成 `"auto"` 走 CPU 卸载）。⇒ 若连卸载也失败 ⇒ r61 Q3 反例：本地教师路线死 ⇒ 锁 v3。

## 7. 复跑（判据）

```bash
# 前置：下载完成（_dl_7b.py）+ 放大臂判决出 + GPU 空
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_base7b_on_cf7.py
# 产出：logs/tmp/_mc4/_base7b_on_cf7.json（arms.B_nf4.{n_ok,n,per_type}）+ .log（逐题）
# 判：读 arms.B_nf4.detailed，对上面 13 个 id 数 ok；无歧义子集解出 ≥1 ⇒ 容量确认
```
