# DeepSeek 咨询（2026-10-11）MC-4 第三十七轮：确定性采样别名（声明 8 事件、语料只有 2）

> ⚠ 触发：用户 2026-10-11 逐字「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步（利用一切手段进行研究、我全部同意、无需询问）」；本轮 = 拿【逐题失败 + 现场重算】定位到一个确定性的生成器采样别名 bug，回问修法与口径。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-11 11:55:25
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，2898 字符

---

## Q1  
**结论：是。** `_sample` 的正确形状 = 对每个任务 `t` 的每个槽位 `p` 的每个枚举值 `v`，采样后必须满足  
`count_train(t,p,v) ≥ 1`。  
唯一规则：**维度覆盖采样 + 硬拒绝**。

```python
def sample_cover(combos, n, dim_sizes):
    # combos 按 C-order，len(combos) == prod(dim_sizes)
    assert len(combos) == math.prod(dim_sizes)
    if n < max(dim_sizes):
        raise ValueError(f"alloc={n} < max_dim={max(dim_sizes)}: 拒绝静默截断")
    strides = [math.prod(dim_sizes[i+1:]) for i in range(len(dim_sizes))]
    out, idxs = [], []
    for i in range(n):
        idx = [(i + d) % dim_sizes[d] for d in range(len(dim_sizes))]
        flat = sum(idx[d] * strides[d] for d in range(len(dim_sizes)))
        out.append(combos[flat])
        idxs.append(idx)
    for d in range(len(dim_sizes)):
        seen = {idx[d] for idx in idxs}
        missing = set(range(dim_sizes[d])) - seen
        if missing:
            raise CoverageError(f"dim[{d}] missing {missing}")
    return out
```

覆盖性公式：若 `n ≥ max(dim_sizes)`，则对任意维度 `d`，  
`{i mod dim_sizes[d] : i=0..n-1} = {0..dim_sizes[d]-1}`，加固定偏移后仍为全集，故每个值至少出现一次。  
若 `n < max(dim_sizes)`，直接 `ValueError`。

**自证：**  
输入 `combos=96, n=24, dim_sizes=[12,8]`。旧 `_sample` 取 `(i*4)%8`，只得到 `{0,4}`，缺 `{1,2,3,5,6,7}`。把旧输出喂给上面的覆盖自检，抛  
`CoverageError: dim[1] missing {1,2,3,5,6,7}`。  
新 `sample_cover` 得到 `(i+d)%8`，8 个事件值全覆盖，每个至少 3 次。若把 `n` 改成 `7`，新函数直接抛 `ValueError: alloc=7 < max_dim=12`。

---

## Q2  
**结论：同修同建 `confirm-v4`。`v3` 降为历史/dev，不作最终裁决尺。**

判据：  
- `∀t,∀p,∀v∈enum_p: count_confirm_v4(t,p,v) ≥ 1`。  
- `extract.event_type` 的 8 个声明事件全出现：  
  `|{v: count_confirm_v4(extract,event_type,v) > 0}| = 8`。  
- 生成 `confirm-v4` 必须与训练语料共用修复后的 `sample_cover`，且在训练前生成，冻结  
  `sha256(confirm_v4.jsonl)`。  
- `v3` 不删除，但只用于历史对照；新模型选择、失败归因、报告全部走 `confirm-v4`。

理由不是“看着 v3 失败改尺子”，而是：`v3` 的 `event_type` 分布 `{回购, 财报披露, 解禁}` 是旧 `_sample` 在 `96/36=2.667` 下的等距别名伪影，只覆盖 3/8；它本身就是坏尺子。修 `_sample` 由生成器自身 `_EV_SPEC` 的 8 事件声明与 round-33 全量覆盖原则背书。

---

## Q3  
**杠杆：留一槽位记忆探针。**  
对 37 个训过仍败题，按关键 `(t,p,v)` 在训练语料中留出 1 条同槽位值样本作为 probe，其余同槽位值样本仍参与训练，用相同 QLoRA 超参、相同 4 seed 重训，测留出 probe 的确定性打分准确率。

定义：  
`A_mem = (1/S) Σ_{s=1}^{S} (1/|F|) Σ_{q∈F} EM(M_s^{-q}, q)`  
其中 `F` 为 37 个失败题，`M_s^{-q}` 是留出 `q` 对应 `(t,p,v)` 的一条训练样本后训练的 seed `s` 模型，`EM` 为确定性打分器的 exact match。

**可证伪判据：**  
- 若 `A_mem ≥ 0.90`，判**数据不够**：3B 容量足够拟合这些槽位映射，失败来自确认集上下文/分布覆盖不足。  
- 若 `A_mem < 0.90`，判**3B 容量天花板**：模型连训练集内同槽位值的留一都学不会。

可复算命令：  
`python probe_leave_one_slot.py --corpus mc4_corpus_v2 --failures F37 --seeds 0,1,2,3 --metric exact_match`  
输出一个数 `A_mem`，当场分开。

---

## Q4  
**唯一下一步动作：**  
把 `_sample` 替换为 Q1 的 `sample_cover`，用同一修复生成 `confirm-v4` 并冻结 `sha256`，再重生成 `mc4_corpus_v3`，用相同 QLoRA 超参重训 4 seed，在 `confirm-v4` 上评估。

**停止条件：**  
当 `coverage_gap = 0`（即 `∀t,∀p,∀v∈enum_p: count_train(t,p,v) ≥ 1` 且 `count_confirm_v4(t,p,v) ≥ 1`），并且连续 2 次覆盖层扩增（每次 `+96` 条）带来的 `Δmacro_confirm4 < 0.5pp`，且 4 seed 的 `std(macro) < 1pp`，则停止当前采样修复迭代，转入 Q3 的留一槽位记忆探针。否则继续修采样与扩覆盖层。
