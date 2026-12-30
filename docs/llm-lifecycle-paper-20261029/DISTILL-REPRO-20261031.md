# DISTILL-REPRO-20261031 — 面 #2「蒸馏」补上重跑入口

> ⚠ **论文支线**产物。⛔ 不是主线判决，⛔ 不动 `docs/backlog-master-20260917.md`，⛔ 没跑 GPU、没改 `src/**`、没 commit。
> 本件闭合的是 `FACES-COVERAGE-MATRIX-20261030.md` §1-bis 里 `蒸馏` 那一格：
> 「一条可复跑的**词表扫描** … 现在账行 C97 只 `print` A5 那一行」。
> 10-30 那份矩阵是**带闸的日期快照**（`check_matrix_tally_20261030.py` 逐面钉住标记），⛔ 本轮不改它；
> 面状态的变化记在本件与 `PAPER-DRAFT.md`，快照保持原样。

## 0. 一句话

在**训练器全域**（含 `.backward()` 的 15 个文件）与**目录全域**（1559 个 `.py`）里，
KD 专有机制名（`kl_div` / `KI*` / 软标签 / 教师 logits / `distill_loss`）**命中 0**；
每个训练器的损失都是 `ModelForCausalLM(..., labels=<硬标签>).loss`。
扫描器带自证：**拿真实训练器副本追加一行 KD 损失 ⇒ 必然变红**（见 §2）。

## 1. 判据（先写死）

- **红**：`FALSIFIER` 词表在训练器域任意命中 > 0 ⇒ 「蒸馏面 = 硬标签 SFT」这句必须撤回。
- **判不了**：任一选中文件读失败，**或**该文件连 `labels=`/`ForCausalLMLoss` 都没有
  （= 没读到损失行）⇒ `INDETERMINATE`，⛔ 不许印成 0、也不许印成绿。
- **绿**：0 个 KD 专有命中，且每个训练器文件都出现了硬标签 CE 记号。
- **域怎么选**：主判域 = `scripts/mc4_*.py` ∪ `logs/tmp/_mc4/**/*.py` 里含 `.backward()` 的文件。
  ⚠ 判据不是 `model(`：实测该写法会把 `_logitskeep_check.py` 漏掉
  （它用 `orig_fwd(...)` + `ForCausalLMLoss(logits=…)` 算损失，不直呼 `model(`）——
  第一版就是这样把分母从 15 悄悄缩成 14 的，已修（准则：零命中要区分「源里没有」和「我调不通」）。

## 2. 自证（`--selftest`，2026-10-31 实跑）

```
$ python -X utf8 docs/llm-lifecycle-paper-20261029/check_distill_mechanism_20261031.py --selftest
① synthetic known-bad (kl_div)       VERDICT: RED            expects=RED            ⇒ PASS
② synthetic known-good (labels=)     VERDICT: GREEN          expects=GREEN          ⇒ PASS
③ missing path                       VERDICT: INDETERMINATE  expects=INDETERMINATE  ⇒ PASS
④ real trainer + appended KD         VERDICT: RED            expects=RED            ⇒ PASS
SELFTEST: PASS   (rc=0)
```

- ① 命中行逐字：`HIT …bad_kd.py:2: [kl_div] loss = F.kl_div(F.log_softmax(student_logits, -1), teacher_soft, reduction='batchmean')`
- ④ 是 `scripts/mc4_qlora_train.py` 的**副本** + 末尾一行 `torch.nn.KLDivLoss()(…)`，
  命中行 `real_plus_kd.py:548` ⇒ 证明**读路径在真实文件形状上也灵**，不是只对玩具文件灵。
- ③ 证明「路径不存在」落在 `INDETERMINATE` 而不是 `GREEN` —— 否则「没读」会被印成「没有」。

## 3. 主读数（2026-10-31 实跑）

```
$ python -X utf8 docs/llm-lifecycle-paper-20261029/check_distill_mechanism_20261031.py ; echo RC=$?
[domain] candidates=1559 with_backward(trainers)=15 discovery_read_errors=0
=== PRIMARY: trainer domain (has .backward()) ===
[denominator] files_scanned=15 bytes=161993
[falsifier] KD 专有机制名词表命中 = 0
[ambiguous] 不进判决的同形词命中 = 6      （全是 logits_to_keep 显存诊断 / ForCausalLMLoss 的 logits= 形参）
[data-distill] 教师产数据类记号（不产梯度）= 9
VERDICT: GREEN
=== SECONDARY: whole domain (weak evidence, no CE requirement) ===
[denominator] files_scanned=1559 bytes=7806373
[falsifier] KD 专有机制名词表命中 = 0
VERDICT: GREEN
VERDICT-OVERALL: rc=0 (primary=GREEN secondary=GREEN)
RC=0
```

15 个训练器（逐文件 CE 记号命中 1–6，**没有一个为 0**）：

```
_f2p_gradctrl · _f2prime_equiv · _gc_check · _logitskeep_check · _seq_calib_20261030
_smoke_feed_baddtype · _train7b_chainA · _train7b_chainB · _train7b_smoke · _train7b_smoke2
_train7b_student · _train7b_student_sam · mc4_preflight_gate · mc4_qlora_smoke · mc4_qlora_train
```

**覆盖面论证**（为什么 15 个就够了）：域内**没有**自定义 `Trainer` 子类 / `compute_loss` /
`SFTTrainer`（实测 `compute_loss|class \w*Trainer|SFTTrainer|TrainingArguments|training_step|loss_fn`
命中 0；只有 11 处 `model.train()`）。判定式 = 「梯度必经 `.backward()`」⇒ 15 个文件就是**完整损失路径**。

⚠ **比 A5 的口径宽**：A5 §2.5.2b 只扫了 `mc4_qlora_train.py` + `_train7b_student.py` 两个训练器。
本轮把 chainA / chainB / SAM / smoke / 诊断全算进来，结论不变 ——
即「不是那两个文件碰巧没有，而是**整个训练路径都没有**」。

## 4. ⛔ 本件不主张的事

1. 词表扫描证明的是「**没有以这些名字出现的 KD 机制**」，⛔ 不是数学上「不可能蒸馏」。
2. ⛔ **不否认教师存在**：教师**产数据**是真的（`distill`/`teacher_reference` 类记号在语料生成侧，
   域内 727 处；`_a3_loss_census_20261019.py` 读 `deepseek-flash_teacher.json` 是**离线分析**）。
   本件只说：**教师不产梯度** —— 没有任何损失项读教师软标签。
3. ⛔ 不评价蒸馏**效果**。`DRAFT-SECTION-MARATHON.md:40` 那条
   「base 171 / teacher 136 …」是**数据级**对照，与本件的机制断言是两个问题，不可互相替代。
4. 主判域的 `AMBIGUOUS` 只有 **6 处**，已逐条人工看过（§3 括注：全是 `logits_to_keep` 显存诊断，
   或 `ForCausalLMLoss(logits=…)` 的形参名）；副判域的 `teacher` 1195 处是散在工具/文档里的散文与
   数据指针，不构成梯度路径（结构论证见 §3：域内无自定义 `Trainer`/`compute_loss`）。

## 5. 对论文的影响（⛔ 不是「让数字好看」，是把移动写出来）

- §2.2 表的第 1 行：证据从 `[C97]`（只重印 A5 的句子）扩到 `[C97]` + `[C112]`（本轮实跑）。
- §4.1 的三值计数：`recomputed 10 · reprinted 5` → **`recomputed 11 · reprinted 4`**（分母仍是 15）。
- §4.5「只有散文的面」：5 → **4**（蒸馏移出）。
- §4.6 缺口 13 → **12**；形状 B 由 `{蒸馏, 版本管理}` 变 `{版本管理}`；
  「who acts」轴的 `write documentation only` 由 0 → **1**（蒸馏）。
- ⚠ 这个移动是**写完论文之后补的仪器**造成的，论文里已加一句明写此事，
  ⛔ 不把它装扮成「一开始就测过」。
- ⚠ `SECTION3-DRAFT-20261030.md` 是 10-30 的**日期草稿**，仍写 5 面 / 13 面 / 1+2+2+3+3+2；
  以 `PAPER-DRAFT.md`（本轮已更新）为准，本件不追改那份快照。
- ⚠ `EVIDENCE-FIELDS-20261030.csv` 同样是 10-30 快照（其 11 行从**当天的捕获文件**
  `logs/tmp/p2-rerun-20261030.out` 里按固定抽样取），**不含 C112**；⛔ 不重生成 ——
  重生成会把抽样位移到别的行，那是另一件事，不是本面的收口。

## 6. 复现 / 到期

```
python -X utf8 docs/llm-lifecycle-paper-20261029/check_distill_mechanism_20261031.py --selftest   # 应 rc=0
python -X utf8 docs/llm-lifecycle-paper-20261029/check_distill_mechanism_20261031.py              # 应 rc=0, VERDICT: GREEN
```

- **到期/作废条件**：出现任一情况即重跑并改判 ——
  ① 新增/改动任何含 `.backward()` 的训练器；② 语料侧出现读教师 logits 的生成器；
  ③ 有人把损失换成 `Trainer.compute_loss` 自定义路径（本件当前的覆盖面论证就会失效）。
- **已知残余**：词表驱动，新增同义词不会自动被认出 —— 这是本方法的固有上限，已写在 §4.1。
