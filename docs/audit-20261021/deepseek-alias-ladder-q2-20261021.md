# DeepSeek 咨询（2026-10-21）· alias ladder · Q2

> ⚠ 问题正文 = `logs/tmp/_mc4/_advisor_packet_20261021.md` 的 `## Q2` 段（切片发送，单一事实源）。
> ⚠ 本页**只是提问与答复** —— 落地另记，⛔ 不改任何预注册判据。

- 时间：2026-10-21 19:41:11
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，2216 字符

---

【先改两条前提】  
1. 「`L0b−L0 = 纯剂量`」不是造出 80 条控制行就自动成立。选 1–4 中任意一个，都会把内容、权重或标签频次带进 `L0b−L0`。  
2. `L2a` 的标签频次向量与 `L1` 相同，但它同时改了词身份、词数、每词份数；把它当「标签频次」的干净判定，会把「每词 20 份不够/4 词稀释」误读成「标签频次不是原因」。

---

## 【唯一结论 1】`L0b` 不选 1–4，选第五种：监督置零占位行

`L0b` 的 80 行 = `L1b` 注入块**逐字节同 `input` / `skeleton` / `slots` / `gold`**，位置也相同，但给这 80 行 `loss_weight=0`（或 collator 里 `is_ctrl=True`，在 `compute_loss` 里把该行 loss 乘 0）。  
这样：

- `L0b−L0` = 多了 80 行/多出来的优化器步进，**没有新内容、没有新词、没有标签频次移动、没有重复加权**；
- `L1b−L0b` = 这 80 行**被监督**产生的效应，不是「面板/信创 vs 另两个词」的词身份效应。

你的选项 4 应改名成 `L2c`，它是实验臂，不是 `L0b`。若把 4 当 `L0b`，`L1b−L0b` 会退化成「词不同」，且 `L0b−L0` 已含标签频次移动。

**可复算判据：**
- `diff(L0b.data, L1b.data)` 只允许出现在 `loss_weight` / `is_ctrl` 字段；`input`、`gold.tool`、`gold.args.industry`、`skeleton` 的逐行 diff 行数必须为 0。
- `total_opt_steps = (len(data)*epochs)//grad_accum` 必须与 `L1b` 相等；`L0b` 与 `L0` 的步数差 = `80*epochs//grad_accum`。
- 不要让零损失行稀释同窗口的 base 行：把 80 行放进独立的 `grad_accum` 窗口，或整体平移到 `0 mod grad_accum` 边界。检查字段 `len(data) % grad_accum` 与 `dataloader_drop_last`。
- 实现不要只用 `labels=-100` 交给默认 `CrossEntropyLoss(mean)`，全 ignore 可能出 nan；用 `loss_weight` 或自定义 `compute_loss` 乘 0。

---

## 【唯一结论 2】先造并跑 `L2c`，不要用 `L2a` 代替

`L2c` 定义：两个**不在 72 格被测词表内**的正确别名，各 40 份，分别落到 `电子` / `计算机`；`delete_ids` 与 `L1` 完全相同（`sorted(ids)[:80]`）；注入位置、`skeleton`、`gold.tool='get_industry_stocks'`、`gold.args.industry` 逐行与 `L1` 对应行相同。  
即 `L2c` 与 `L1` 的 10 个标签 count 向量完全相等，唯一差异是 `input` 里的别名 token。

**判据：**
- `set(l2c_words) & grid_words = ∅`；
- `for l in labels: count(L2c, l) == count(L1, l)`；
- `diff(L2c, L1)` 只出现在 `input` 的别名 token；
- `total_opt_steps` 与 `L1` 相等。

若 `L2c` 复现 `L1` 的损伤形状，则「标签频次 + 同剂量」足以解释，具体词身份不是必要条件；若不复现，则具体词身份是必要条件。

---

## 【`L2a` 什么时候不能用】

`L2a` 相对 `L1` 少的两维是：`num_words` 和 `copies_per_word`。单行 batch、无 shuffle 下，每词被监督事件数 = `copies_per_word * epochs`；这个量进入梯度强度。只要下面任一条件成立，`L2a` 的结论不可用：

1. `copies_per_word` 对目标标签的 logit margin 有非零斜率，即 20 份/词与 40 份/词不是饱和等价；
2. `num_words` 改变会让同一标签的别名表示发生稀释/竞争，即 4 词×20 与 2 词×40 不是同一干预；
3. `L2a−L0` 与 `L1−L0` 不同，你无法区分「标签频次不够」与「每词份数不够/词数稀释」；若相同，也不能排除两种效应抵消。

所以 `L2a` 只能当「词数×每词份数联合剂量」的补充臂，不能当「标签频次」的判定臂。没有预注册的零交互证据，就必须先造 `L2c`。

---

## 【你漏掉的第五种】

就是上面的**监督置零占位行**：有行、有步数、无梯度、无新内容。它不是 1–4 中任何一种；它是唯一能让 `L0b−L0` 接近纯剂量、同时让 `L1b−L0b` 只测「这 80 行被监督」的造法。
