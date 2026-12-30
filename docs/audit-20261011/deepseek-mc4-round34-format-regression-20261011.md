# DeepSeek 咨询（2026-10-11）MC-4 第三十四轮：覆盖层修好了目标却在 format 上塌了

> ⚠ 触发：round-33 落地后**首次同 seed 实测评测**（v2 修好 14 题、塌了 18 题 format）。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-11 00:52:35
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3387 字符

---

## Q1 机制

**唯一结论：(c) 内容干扰是主因，且是“短 JSON 键数先验”被覆盖层拉低；(a) 是放大条件，(b) 不是主因。**

判据：v2 的 format 失败不是解析失败、类型失败，而是“缺必填键 X”。这对应生成分布里“输出键集合变小”的先验漂移。v1 的 format 在 50/50 饱和，v2 的 format 行数、每行 epoch 内曝光次数未减，单靠占比从 9.4% 到 6.0% 很难把 18 题打成系统性缺键；步数 96→150 也不会只打 format 且集中打必填键。覆盖层 classify/extract 的 1~2 键短 JSON 是直接键数信号。

**最省 GPU 的可证伪判别实验，序贯三臂，能分开 (a)/(b)/(c)：**

冻结字段：`B=1, GA=16, lr=1e-4, cosine, dropout=0.05, r=16, alpha=32, seq=1024, seed=20261011, greedy, 203 题`。

- 臂 K 测 (c)：数据同 v2，`N=800`，类条数同 v2。只改覆盖层 classify/extract 输出：把输出键数分布强制匹配 v1 同类键数分布；补键只能从 v1 同类键集合池采样，不引入新键名。`epochs=3, max_steps=150, total_steps=150`。若 `format ≥ 48/50`，则 (c) 成立，(a)(b) 被排除。
- 臂 T 测 (b)：数据同 v2，`max_steps=96, lr_scheduler.total_steps=96`，其余同 v2。若 `format ≥ 48/50`，则 (b) 成立。
- 臂 R 测 (a)：数据同 v2，但按 v1 类占比重采样到 `N=800`：`tc=325, cl=250, ex=150, fmt=75`，`max_steps=150`。若 `format ≥ 48/50`，则 (a) 成立。

判决：先跑 K。K 不恢复再跑 T。T 不恢复再跑 R。K/T/R 全不恢复，则落到 (d)，查每步 format 类的梯度范数和训练中输出键数熵。

可复算判据：`Δ_format = acc_format^臂 - acc_format^v2`。`Δ_format ≥ 16/50` 视为该臂恢复等价于回到 v1 format 水平；`Δ_format < 2/50` 视为该因子不解释。

---

## Q2 重建口径

**唯一结论：重建为“替换型 v2'”，不保持 v1 行集超集，只保持契约空间超集。**  
否则“v1 超集 + 新增覆盖”必然改变总行数、类占比或优化步数，三者至少夹带一个。

冻结构成：

| 类别 | v1 条数 | 覆盖层替换条数 | 保留 v1 条数 | 重建总数 |
|---|---:|---:|---:|---:|
| tool_call | 208 | 117 | 91 | 208 |
| classify | 160 | 90 | 70 | 160 |
| extract | 96 | 54 | 42 | 96 |
| format | 48 | 27 | 21 | 48 |
| 合计 | 512 | 288 | 224 | 512 |

规则：

- `N=512`，四类条数严格等于 v1：`n_tc=208, n_cl=160, n_ex=96, n_fmt=48`。
- 覆盖层 288 行按 v1 类占比分配：`tc=117, cl=90, ex=54, fmt=27`。
- 覆盖层内容覆盖 `contract(v1) ∪ target_contract`，必须包含 format 的必填键集合、键顺序、嵌套键；format 近饱和也要造，否则类占比和契约空间仍被夹带。
- 替换选择：按类内契约槽位分层哈希，从 v1 中删 288 行，保留 224 行；被删行的契约槽位必须被覆盖层重新覆盖。
- 训练：`epochs=3, B=1, GA=16, steps=ceil(512/16)*3=96, lr_scheduler.total_steps=96`。
- 冻结字段：`manifest_sha256`, `contract_pool_hash`, `replace_hash`, `seed`, `total_steps=96`, `per_step_class_exposure_c=(n_c/512)*16`。

这样唯一变量是“288 个槽位的输出契约内容”，size、类占比、优化步数、每行 epoch 内曝光次数全与 v1 相同。

若坚持 v1 行集超集，则只能做 `N=800`、类占比同 v1、`max_steps=96`、总曝光 `96*16=1536` 的版本；但它每行平均曝光不是 3 次，不如替换型干净。唯一结论仍选替换型。

---

## Q3 确认集

**唯一结论：确认集必须覆盖四类；类占比按最终 203 尺子的宏平均口径，不是按 v1 训练占比。**  
因为最终指标是四类 macro，确认集若缺 format，就结构性看不见 format 伤害。

冻结公式：

`n_c = round(N_conf * n_c^{203} / 203)`

取 `N_conf=288`，203 尺子四类为 `53/50/50/50`，则：

`n_tc=75, n_cl=71, n_ex=71, n_fmt=71`，合计 288。  
若要求整除，则四类各 72。

冻结顺序：

1. 写死 `confgen.py`：`seed`, 排除 203 题, 四类配额, 契约槽位来自尺子契约解析，不读 v2 预测。
2. 运行一次，生成 `conf_v3.jsonl`。
3. 计算 `sha256(conf_v3.jsonl)`，写 `FREEZE.md`，记录时间、`scorer_hash`、每类条数。
4. 冻结后才训练 v3。
5. v2 在旧确认集上的结果标记为 `post_hoc`，不参与任何筛选、阈值、早停。

你已看过 v2 的 format 失败，不算污染的条件是：format 题由契约生成器产生，不由 v2 失败题反推；确认集的类配额由 macro 口径推出，不由 v2 输出决定。若做不到“未看”，就预注册 manifest，并声明决策规则早于 v2 结果。

---

## Q4 成功判据

**唯一结论：不再只用“同 seed + 四类 macro ≥ 1.5pp”。必须加“format 类非劣”，而且同 seed 不够，必须同优化步数、同 lr schedule 总步数、同每步类曝光。**

可复算公式：

`steps = ceil(N/(B*GA))*epochs`  
`E_c^step = (n_c/N)*B*GA`

要求 v1 和 v3 的：

`steps`, `lr_scheduler.total_steps`, `E_c^step` 逐类相等。

配对差：

`d_i = 1[correct_v3(i)] - 1[correct_v1(i)]`  
`Δ_c = (1/n_c) Σ_{i∈c} d_i`  
`Δ_macro = (1/4) Σ_c Δ_c`  
`SE_c^2 = var(d_i)/n_c`  
`SE_macro = (1/4) sqrt(Σ_c SE_c^2)`

成功判据：

`Δ_macro ≥ δ_pre`  
且 `Δ_macro - 1.96*SE_macro > 0`  
且 `Δ_format ≥ 0`

`δ_pre` 必须预注册，不能用事后看到的 1.5pp 反填。若 Q2 用替换型 `N=512, epochs=3, steps=96`，则同 seed 自动同步数；若动 epochs/步数，同 seed 不干净，必须用 `max_steps` 固定，且 `total_steps` 和 `E_c^step` 与 v1 一致。
