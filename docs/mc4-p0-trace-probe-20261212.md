# P0 轨迹扰动（base 模型，in-context，不训练）

> 同一题给**别的题**的示例轨迹；full vs 打乱/截头/截尾/数字占位/无示例/别型示例。
> 判据：答案值对金标（容差 max(0.01, 1e-3|gold|)）。

| 条件 | 正确/总数 | 准确率 |
|---|---|---|
| full | 3/6 | 0.500 |
| shuffle | 2/5 | 0.400 |
| head_cut | 2/5 | 0.400 |
| tail_cut | 2/5 | 0.400 |
| placeholder | 3/5 | 0.600 |
| none | 1/5 | 0.200 |
| wrong_type | 2/5 | 0.400 |

## full 配对差（同题 full − 该条件）

- shuffle: n=5 差=0.0 t=None
- head_cut: n=5 差=0.0 t=None
- tail_cut: n=5 差=0.0 t=None
- placeholder: n=5 差=-0.2 t=-1.0
- none: n=5 差=0.2 t=1.0
- wrong_type: n=5 差=0.0 t=None

## 读法

- full 显著高于 shuffle/head_cut/tail_cut ⇒ 轨迹的**步骤结构**是因果的；
- full ≈ shuffle ⇒ 模型只用了示例的**格式/答案**，不是步骤；
- placeholder 掉很多 ⇒ 数字必须被读入并参与计算（不是抄示例）。
