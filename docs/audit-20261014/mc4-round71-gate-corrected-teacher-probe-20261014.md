# MC-4 · round-71 单输入门 —— **订正后的实测**：teacher 轴有**余量**（2026-10-14）

> 缘起：round-71 顾问裁「容量梯度通道未闭 ⇒ 下一实验 = (b) 换更强 teacher 重造 SFT」，
> 并给了单输入判据「喂 `cf4_cl_0015` 给候选更强 teacher 零样本，红 ⇒ 锁 v3」。
> 本件**执行该门**，并**订正**它的两处口径。⛔ 不改冻结件 · ⛔ 不打印凭据 · ⛔ 不把 teacher 答案写回评测。

## 0. 一句话

按 round-71 的判据形状实测：**门 = 绿**（teacher 解 `cf4_cl_0015`）⇒ **不触发「锁 v3」** ⇒ 容量/teacher 子线**未闭**。
⚠ 且 round-71 原句点的项 `cf4_cl_0015` 本仓预注册 §2 逐字标「题面疑歧义」⇒ **换非歧义项重测**（订正①）。
⚠ 且必须用**本仓自己的** `evals/run.py:build_prompt`（含 tools_hint + 输出契约）——**手搓 prompt 会双向错**（订正②，见 §4）。

## 1. 目标集：7B 学生的 **cf7 稳定残败**（4 seed 全败）

`_resid_7b_cf7.py`（只读）：3B 学生 cf7 稳败 **15** 条；**7B 学生 cf7 稳败 = 4 条**：

| id | 骨架 | 类型 | 标歧义？ |
|---|---|---|---|
| `cf4_cl_0057` | sk2_cl_ma | classify(规则可算) | — |
| `cf4_cl_0015` | sk2_cl_factor | classify | ⚠ 预注册 §2「题面疑歧义」 |
| `cf4_cl_0019` | sk2_cl_factor | classify | ⚠ 同上 |
| `cf4_to_0051` | sk2_tc_news_cat | tool_call | — |

⇒ **非歧义稳定残败 = 2 条**（`cf4_cl_0057` · `cf4_to_0051`）。

## 2. 单输入门实测（faithful · temperature=0 · 两个 teacher 各一次）

`_probe_teacher_resid.py <model>`（prompt 由 `evals/run.py:build_prompt` 构造）：

| id | gold | teacher=`deepseek-v4-flash` | teacher=`deepseek-reasoner` | 7B 学生 | teacher 解? |
|---|---|---|---|---|---|
| `cf4_cl_0057` | 震荡 | **震荡** | **震荡** | 上升 | **✅** |
| `cf4_cl_0015` | 事件面 | **事件面** | **事件面** | 基本面 | **✅** |
| `cf4_cl_0019` | 事件面 | **事件面** | **事件面** | — | **✅** |
| `cf4_to_0051` | get_recent_news | `get_latest_policies` | `get_latest_policies` | `get_latest_policies` | **❌** |

⇒ **3/4 残败：teacher 解、学生不解** ⇒ **teacher 轴有余量**（⛔ 无须"更强"teacher，**现 teacher 已够**）。
⇒ 1/4（`cf4_to_0051`）：**teacher 与学生【同选争名者】** `get_latest_policies` ⇒ §20 争名者机制 ⇒ ⛔ 非 teacher/容量可解。

## 3. 语料覆盖（决定"覆盖缺"还是"泛化缺"）

`distill_v2_corpus_mix71/tasks.jsonl` = 871 条；残败 4 条的**题面逐字 \(\notin\) 语料**（= held-out ✓）。

| 残败族 | 语料里同族条数 | 读法 |
|---|---|---|
| `sk2_cl_ma`（cl_0057） | **12 条** | 骨架**有覆盖** ⇒ 学生**学过了同规则仍错** ⇒ **泛化/模仿缺** |
| `sk2_cl_factor`（cl_0015/0019） | **0 条** | 骨架**零覆盖** ⇒ **覆盖缺** |
| `sk2_tc_news_cat`（to_0051） | **0 条** | 零覆盖 + 争名者 ⇒ 学生与 teacher **同错** |

## 4. ⚠ 订正②：**手搓 prompt 会双向错**（本件实伤，已记录）

我**第一版**探针手搓 prompt（只喂 `task["input"]`）⇒ `cf4_cl_0015` 得到 **`基本面`**，据此差点写下
「gold 事件面可疑、该题疑误标」的结论。**改用仓自己的 `build_prompt`**（它追加了
`label 只能取以下之一：价量 / 基本面 / 资金面 / 事件面`）⇒ teacher 回答 **`事件面`**（= gold）。
⇒ 同理 `cf4_to_0051`：手搓版漏了 `tools_hint()` 工具清单 ⇒ teacher 凭空造 `get_news`；faithful 版才见真相。
⭐ 教训：**量具必须是被评对象的原装构造器** —— 与 `[[work-style-endpoint-formula-lives-with-its-producer]]` 同族。

## 5. 对 round-71 四问的落点

- **Q1（通道是否未闭）**：**未闭**（本件独立支持：teacher 有余量 + §12 缺口在学生上 3/12→11/12）。
- **Q2（下一实验取哪条）**：round-71 选 (b)「换**更强** teacher 重造 SFT」——**部分订正**：实测**现 teacher 已解**这 3 条
  ⇒ 无须更强 teacher；缺口是 **(i) 覆盖缺**（`sk2_cl_factor` 族 0 条语料）＋ **(ii) 泛化缺**（`sk2_cl_ma` 族有 12 条仍错）。
- **Q3（判据）**：**门 = 绿**（teacher 解 cl_0015 与 cl_0057）⇒ **不锁 v3**。⚠ 原句点名的 `cf4_cl_0015` 是**疑歧义项**，⛔ 不宜单独当门。
- **Q4②（红 ⇒ 锁 v3）**：**未触发**（门绿）。

## 6. ⛔ 本件不做

⛔ 不 launch 任何训练 · ⛔ 不重造语料 · ⛔ 不改冻结件/评测/尺 · ⛔ 不写生产库 · ⛔ 期货不做。
⇒ 下一步（**取哪条**）仍须走五步流程 + 落 prereg（⛔ 本件只到「有依据」为止）。

## 7. 判据（可复跑）

```bash
cd /c/Users/<USER>/finagent
python -X utf8 logs/tmp/_mc4/_resid_7b_cf7.py                 # ⇒ 7B 学生 cf7 稳败 = 4 条
python -X utf8 logs/tmp/_mc4/_probe_teacher_resid.py          # ⇒ 3/4 teacher 解 · to_0051 同选争名者
python -X utf8 logs/tmp/_mc4/_probe_teacher_resid.py deepseek-reasoner
python -X utf8 logs/tmp/_mc4/_gap12_student_7b.py             # ⇒ 3B 学生 30/144 · 7B 学生 93/144
```
