# MC-4 单一实验台账 · 生成于 2026-10-27T20:35:54

> `/goal` §三.3（调度决策：理由 + 预期收益）与 §八.1（实验台账：假设/数据版本/参数/种子/
> 依赖/命令/结果路径/指标/结论/失败原因/补救与部署决定）的**单一落点**。
> 
> ⛔ **本件不手写任何数值**：第 1–3 节全部由 `scripts/_mc4_ledger_20261027.py` 从
> `logs/tmp/_mc4/**/TRAIN_MANIFEST.json` 读出。要更新就重跑那条命令，⛔ 不要编辑表格。
> 
> 复现：`python -X utf8 scripts/_mc4_ledger_20261027.py --write`

---

## 1. 语料阶梯（按 id 配对，按整条内容哈希逐条比）

| 从 | 到 | 行数(前) | 共同 id | 逐条完全相同 | 内容不同 |
|---|---|---:|---:|---:|---:|
| v1 | v2 | 1195 | 1195 | 871 | **324** |
| v2 | v3c | 1212 | 1212 | 862 | **350** |
| v3c | v5 | 1212 | 1050 | 1050 | **0** |

⚠ 本链实际用的语料（取自两条链**源码**，⛔ 不是从目录名猜）：
`v3` 链 → `magnet_corpus_v3_contract_20261026`；`v5` 链 → `magnet_corpus_v5_axes_20261026`
（`_chain_v3_20261026.py:40` / `_chain_v5_20261026.py:47`）。

---

## 2. 机械校验（每条都带分母；**「无法算」单列，⛔ 不算通过**）

| 校验 | 通过 | 红 | 无法算 | 红名单 |
|---|---:|---:|---:|---|
| C1 步数=floor(n·ep/ga) | 123 | 0 | 3 | — |
| C2 corpus_sha256 三键齐 | 123 | 3 | 0 | _feed_faces/bad/_arms_7b/arms_FAKE/s20261001、_feed_faces/both/_arms_7b/arms_FAKE/s20261001、_feed_faces/good/_arms_7b/arms_FAKE/s20261001 |
| C3 adapter_bytes=盘上字节 | 123 | 0 | 3 | — |
| C4 finished_at 可解析 | 123 | 0 | 3 | — |
| C5 dropped_oversize 是 list | 126 | 0 | 0 | — |

⚠ 红名单里有 **3 处**落在 `_feed_faces/`（**喂靶专用假清单**，bad、both、good）——
它们本来就是残的（`config` 无 `epochs/grad_accum`、`corpus_sha256` 缺键），⛔ 不是真产物的缺陷。**去掉它们之后：本仓 123 份真清单上，红 = 0**。

**喂靶（准则 10：拿已知会坏的样本喂一遍，证明校验真的会红）**：

```
====================================================================================
喂靶：9 例 × 5 条校验（该红的必须红，且**不许**抓到不属于它的坏样本）
------------------------------------------------------------------------------------
  ✓ C1 步数=floor(n·ep/ga)             该红 2 实红 2
  ✓ C2 corpus_sha256 三键齐             该红 1 实红 1
  ✓ C3 adapter_bytes=盘上字节            该红 1 实红 1
  ✓ C4 finished_at 可解析               该红 1 实红 1
  ✓ C5 dropped_oversize 是 list       该红 2 实红 2
------------------------------------------------------------------------------------
SELFTEST PASS
```

---

## 3. 全部训练运行（126 条，按 `finished_at` 排序；数字全部来自各自清单）

| # | 臂目录 | 语料 | n_train | 步 | seed | ep/ga | 结束时刻 | 写入者 |
|---:|---|---|---:|---:|---:|---|---|---|
| 1 | `_feed_faces/bad/_arms_7b/arms_FAKE/s20261001` | `arms_L0` | 3 | 1 | — | —/— | — | `—` |
| 2 | `_feed_faces/both/_arms_7b/arms_FAKE/s20261001` | `arms_L0` | 3 | 1 | — | —/— | — | `—` |
| 3 | `_feed_faces/good/_arms_7b/arms_FAKE/s20261001` | `arms_L0` | 3 | 1 | — | —/— | — | `—` |
| 4 | `probe_adapter` | `mc4_probe_v1` | 32 | 4 | 20261008 | 2/16 | 2026-10-08T22:44:25 | `mc4_qlora_train.py` |
| 5 | `full_adapter` | `mc4_corpus_v1` | 512 | 96 | 20261008 | 3/16 | 2026-10-09T03:30:09 | `mc4_qlora_train.py` |
| 6 | `classify_only_adapter` | `corpus_classify_only` | 160 | 30 | 20261008 | 3/16 | 2026-10-10T00:16:09 | `mc4_qlora_train.py` |
| 7 | `sweep/s20261011` | `mc4_corpus_v1` | 512 | 96 | 20261011 | 3/16 | 2026-10-10T01:53:29 | `mc4_qlora_train.py` |
| 8 | `sweep/s20261012` | `mc4_corpus_v1` | 512 | 96 | 20261012 | 3/16 | 2026-10-10T02:18:16 | `mc4_qlora_train.py` |
| 9 | `sweep/s20261013` | `mc4_corpus_v1` | 512 | 96 | 20261013 | 3/16 | 2026-10-10T02:42:49 | `mc4_qlora_train.py` |
| 10 | `sweep/s20261014` | `mc4_corpus_v1` | 512 | 96 | 20261014 | 3/16 | 2026-10-10T03:07:27 | `mc4_qlora_train.py` |
| 11 | `arms/C0/s20261021` | `C0_corpus` | 330 | 61 | 20261021 | 3/16 | 2026-10-10T03:30:03 | `mc4_qlora_train.py` |
| 12 | `arms/C0/s20261022` | `C0_corpus` | 330 | 61 | 20261022 | 3/16 | 2026-10-10T03:51:05 | `mc4_qlora_train.py` |
| 13 | `arms/C0/s20261023` | `C0_corpus` | 330 | 61 | 20261023 | 3/16 | 2026-10-10T04:11:47 | `mc4_qlora_train.py` |
| 14 | `arms/C0/s20261024` | `C0_corpus` | 330 | 61 | 20261024 | 3/16 | 2026-10-10T04:32:44 | `mc4_qlora_train.py` |
| 15 | `arms/C0/s20261025` | `C0_corpus` | 330 | 61 | 20261025 | 3/16 | 2026-10-10T04:53:33 | `mc4_qlora_train.py` |
| 16 | `arms/A/s20261021` | `A_corpus` | 330 | 61 | 20261021 | 3/16 | 2026-10-10T05:12:37 | `mc4_qlora_train.py` |
| 17 | `arms/A/s20261022` | `A_corpus` | 330 | 61 | 20261022 | 3/16 | 2026-10-10T05:31:54 | `mc4_qlora_train.py` |
| 18 | `arms/A/s20261023` | `A_corpus` | 330 | 61 | 20261023 | 3/16 | 2026-10-10T05:51:06 | `mc4_qlora_train.py` |
| 19 | `arms/A/s20261024` | `A_corpus` | 330 | 61 | 20261024 | 3/16 | 2026-10-10T06:10:15 | `mc4_qlora_train.py` |
| 20 | `arms/A/s20261025` | `A_corpus` | 330 | 61 | 20261025 | 3/16 | 2026-10-10T06:28:59 | `mc4_qlora_train.py` |
| 21 | `arms/B/s20261021` | `B_corpus` | 362 | 67 | 20261021 | 3/16 | 2026-10-10T16:39:02 | `mc4_qlora_train.py` |
| 22 | `arms/B/s20261022` | `B_corpus` | 362 | 67 | 20261022 | 3/16 | 2026-10-10T17:04:48 | `mc4_qlora_train.py` |
| 23 | `arms/B/s20261023` | `B_corpus` | 362 | 67 | 20261023 | 3/16 | 2026-10-10T17:30:31 | `mc4_qlora_train.py` |
| 24 | `arms/B/s20261024` | `B_corpus` | 362 | 67 | 20261024 | 3/16 | 2026-10-10T17:56:05 | `mc4_qlora_train.py` |
| 25 | `arms/B/s20261025` | `B_corpus` | 362 | 67 | 20261025 | 3/16 | 2026-10-10T18:21:50 | `mc4_qlora_train.py` |
| 26 | `arms/B0/s20261021` | `B0_corpus` | 362 | 67 | 20261021 | 3/16 | 2026-10-10T18:47:26 | `mc4_qlora_train.py` |
| 27 | `arms/B0/s20261022` | `B0_corpus` | 362 | 67 | 20261022 | 3/16 | 2026-10-10T19:13:01 | `mc4_qlora_train.py` |
| 28 | `arms/B0/s20261023` | `B0_corpus` | 362 | 67 | 20261023 | 3/16 | 2026-10-10T19:38:51 | `mc4_qlora_train.py` |
| 29 | `arms/B0/s20261024` | `B0_corpus` | 362 | 67 | 20261024 | 3/16 | 2026-10-10T20:04:29 | `mc4_qlora_train.py` |
| 30 | `arms/B0/s20261025` | `B0_corpus` | 362 | 67 | 20261025 | 3/16 | 2026-10-10T20:30:07 | `mc4_qlora_train.py` |
| 31 | `sweep_v2/s20261011` | `mc4_corpus_v2` | 800 | 150 | 20261011 | 3/16 | 2026-10-11T00:36:17 | `mc4_qlora_train.py` |
| 32 | `sweep_v2fix/s20261011` | `mc4_corpus_v2` | 800 | 150 | 20261011 | 3/16 | 2026-10-11T01:35:17 | `mc4_qlora_train.py` |
| 33 | `sweep_v2fix/s20261012` | `mc4_corpus_v2` | 800 | 150 | 20261012 | 3/16 | 2026-10-11T02:30:04 | `mc4_qlora_train.py` |
| 34 | `sweep_v2fix/s20261013` | `mc4_corpus_v2` | 800 | 150 | 20261013 | 3/16 | 2026-10-11T03:15:34 | `mc4_qlora_train.py` |
| 35 | `sweep_v2fix/s20261014` | `mc4_corpus_v2` | 800 | 150 | 20261014 | 3/16 | 2026-10-11T04:00:09 | `mc4_qlora_train.py` |
| 36 | `sweep_ctrl800/s20261011` | `mc4_corpus_ctrl800` | 800 | 150 | 20261011 | 3/16 | 2026-10-11T04:45:49 | `mc4_qlora_train.py` |
| 37 | `sweep_v3/s20261011` | `mc4_corpus_v3` | 800 | 150 | 20261011 | 3/16 | 2026-10-11T13:04:42 | `mc4_qlora_train.py` |
| 38 | `sweep_v3/s20261012` | `mc4_corpus_v3` | 800 | 150 | 20261012 | 3/16 | 2026-10-11T13:49:22 | `mc4_qlora_train.py` |
| 39 | `sweep_v3/s20261013` | `mc4_corpus_v3` | 800 | 150 | 20261013 | 3/16 | 2026-10-11T14:34:09 | `mc4_qlora_train.py` |
| 40 | `sweep_v3/s20261014` | `mc4_corpus_v3` | 800 | 150 | 20261014 | 3/16 | 2026-10-11T15:19:09 | `mc4_qlora_train.py` |
| 41 | `sweep_v4/s20261011` | `corpus_v4` | 1172 | 219 | 20261011 | 3/16 | 2026-10-11T19:12:04 | `mc4_qlora_train.py` |
| 42 | `sweep_v4/s20261012` | `corpus_v4` | 1172 | 219 | 20261012 | 3/16 | 2026-10-11T20:13:14 | `mc4_qlora_train.py` |
| 43 | `sweep_v4/s20261013` | `corpus_v4` | 1172 | 219 | 20261013 | 3/16 | 2026-10-11T21:14:07 | `mc4_qlora_train.py` |
| 44 | `sweep_v4/s20261014` | `corpus_v4` | 1172 | 219 | 20261014 | 3/16 | 2026-10-11T22:16:59 | `mc4_qlora_train.py` |
| 45 | `sweep_v5/s20261011` | `corpus_v5` | 800 | 150 | 20261011 | 3/16 | 2026-10-11T23:09:16 | `mc4_qlora_train.py` |
| 46 | `sweep_v5/s20261012` | `corpus_v5` | 800 | 150 | 20261012 | 3/16 | 2026-10-12T00:19:32 | `mc4_qlora_train.py` |
| 47 | `sweep_v5/s20261013` | `corpus_v5` | 800 | 150 | 20261013 | 3/16 | 2026-10-12T01:29:56 | `mc4_qlora_train.py` |
| 48 | `sweep_v5/s20261014` | `corpus_v5` | 800 | 150 | 20261014 | 3/16 | 2026-10-12T02:40:02 | `mc4_qlora_train.py` |
| 49 | `sweep_v4u/s20261011` | `corpus_v4u` | 1172 | 219 | 20261011 | 3/16 | 2026-10-12T03:56:44 | `mc4_qlora_train.py` |
| 50 | `sweep_v4u/s20261012` | `corpus_v4u` | 1172 | 219 | 20261012 | 3/16 | 2026-10-12T04:56:07 | `mc4_qlora_train.py` |
| 51 | `sweep_v4u/s20261013` | `corpus_v4u` | 1172 | 219 | 20261013 | 3/16 | 2026-10-12T05:52:29 | `mc4_qlora_train.py` |
| 52 | `sweep_v4u/s20261014` | `corpus_v4u` | 1172 | 219 | 20261014 | 3/16 | 2026-10-12T06:50:16 | `mc4_qlora_train.py` |
| 53 | `probe_ep12/s20261011` | `mc4_corpus_v3` | 800 | 600 | 20261011 | 12/16 | 2026-10-12T13:48:27 | `mc4_qlora_train.py` |
| 54 | `distill_v2_train/s20261008` | `distill_v2_corpus` | 30 | 5 | 20261008 | 3/16 | 2026-10-12T17:14:08 | `mc4_qlora_train.py` |
| 55 | `distill_v2_mix/s20261011` | `distill_v2_corpus_mix` | 830 | 155 | 20261011 | 3/16 | 2026-10-12T17:48:33 | `mc4_qlora_train.py` |
| 56 | `distill_v2_mix/s20261012` | `distill_v2_corpus_mix` | 830 | 155 | 20261012 | 3/16 | 2026-10-12T19:13:38 | `mc4_qlora_train.py` |
| 57 | `distill_v2_mix/s20261013` | `distill_v2_corpus_mix` | 830 | 155 | 20261013 | 3/16 | 2026-10-12T20:32:54 | `mc4_qlora_train.py` |
| 58 | `distill_v2_mix/s20261014` | `distill_v2_corpus_mix` | 830 | 155 | 20261014 | 3/16 | 2026-10-12T21:30:15 | `mc4_qlora_train.py` |
| 59 | `distill_v2_scale71_arm/s20261011` | `distill_v2_corpus_mix71` | 871 | 163 | 20261011 | 3/16 | 2026-10-12T23:14:37 | `mc4_qlora_train.py` |
| 60 | `distill_v2_scale71_arm/s20261012` | `distill_v2_corpus_mix71` | 871 | 163 | 20261012 | 3/16 | 2026-10-13T03:11:14 | `mc4_qlora_train.py` |
| 61 | `distill_v2_scale71_arm/s20261013` | `distill_v2_corpus_mix71` | 871 | 163 | 20261013 | 3/16 | 2026-10-13T04:07:30 | `mc4_qlora_train.py` |
| 62 | `distill_v2_scale71_arm/s20261014` | `distill_v2_corpus_mix71` | 871 | 163 | 20261014 | 3/16 | 2026-10-13T05:06:15 | `mc4_qlora_train.py` |
| 63 | `_rank64_pilot/s20261011` | `distill_v2_corpus_mix71` | 871 | 163 | 20261011 | 3/16 | 2026-10-13T06:48:43 | `mc4_qlora_train.py` |
| 64 | `_rank64_pilot/s20261012` | `distill_v2_corpus_mix71` | 871 | 163 | 20261012 | 3/16 | 2026-10-13T07:57:01 | `mc4_qlora_train.py` |
| 65 | `_rank64_pilot/s20261013` | `distill_v2_corpus_mix71` | 871 | 163 | 20261013 | 3/16 | 2026-10-13T09:05:58 | `mc4_qlora_train.py` |
| 66 | `_rank64_pilot/s20261014` | `distill_v2_corpus_mix71` | 871 | 163 | 20261014 | 3/16 | 2026-10-13T10:08:14 | `mc4_qlora_train.py` |
| 67 | `_yi_arm_b/s20261011` | `distill_v2_corpus_yi_b` | 871 | 163 | 20261011 | 3/16 | 2026-10-13T11:27:44 | `mc4_qlora_train.py` |
| 68 | `_yi_arm_c/s20261011` | `distill_v2_corpus_yi_c` | 871 | 163 | 20261011 | 3/16 | 2026-10-13T13:02:47 | `mc4_qlora_train.py` |
| 69 | `distill_v2_scale71_arm_7b/s20261011` | `distill_v2_corpus_mix71` | 871 | 163 | 20261011 | 3/16 | 2026-10-13T20:15:45 | `mc4_qlora_train.py:224-241）` |
| 70 | `distill_v2_scale71_arm_7b/s20261012` | `distill_v2_corpus_mix71` | 871 | 163 | 20261012 | 3/16 | 2026-10-14T01:22:25 | `mc4_qlora_train.py:224-241）` |
| 71 | `distill_v2_scale71_arm_7b/s20261013` | `distill_v2_corpus_mix71` | 871 | 163 | 20261013 | 3/16 | 2026-10-14T03:31:58 | `mc4_qlora_train.py:224-241）` |
| 72 | `distill_v2_scale71_arm_7b/s20261014` | `distill_v2_corpus_mix71` | 871 | 163 | 20261014 | 3/16 | 2026-10-14T05:38:45 | `mc4_qlora_train.py:224-241）` |
| 73 | `distill_v2_scale71_arm_7b_dcell/s20261011` | `distill_v2_corpus_mix71_dcell` | 895 | 167 | 20261011 | 3/16 | 2026-10-14T10:37:14 | `mc4_qlora_train.py:224-241）` |
| 74 | `distill_v2_scale71_arm_7b_dcell/s20261012` | `distill_v2_corpus_mix71_dcell` | 895 | 167 | 20261012 | 3/16 | 2026-10-14T12:47:28 | `mc4_qlora_train.py:224-241）` |
| 75 | `distill_v2_scale71_arm_7b_dcell/s20261013` | `distill_v2_corpus_mix71_dcell` | 895 | 167 | 20261013 | 3/16 | 2026-10-14T15:02:25 | `mc4_qlora_train.py:224-241）` |
| 76 | `distill_v2_scale71_arm_7b_dcell/s20261014` | `distill_v2_corpus_mix71_dcell` | 895 | 167 | 20261014 | 3/16 | 2026-10-14T17:37:20 | `mc4_qlora_train.py:224-241）` |
| 77 | `distill_v2_scale71_arm_7b_s15_18/s20261015` | `distill_v2_corpus_mix71` | 871 | 163 | 20261015 | 3/16 | 2026-10-14T23:29:00 | `mc4_qlora_train.py:224-241）` |
| 78 | `distill_v2_scale71_arm_7b_s15_18/s20261016` | `distill_v2_corpus_mix71` | 871 | 163 | 20261016 | 3/16 | 2026-10-15T01:44:09 | `mc4_qlora_train.py:224-241）` |
| 79 | `distill_v2_scale71_arm_7b_s15_18/s20261017` | `distill_v2_corpus_mix71` | 871 | 163 | 20261017 | 3/16 | 2026-10-15T03:52:36 | `mc4_qlora_train.py:224-241）` |
| 80 | `distill_v2_scale71_arm_7b_s15_18/s20261018` | `distill_v2_corpus_mix71` | 871 | 163 | 20261018 | 3/16 | 2026-10-15T05:58:35 | `mc4_qlora_train.py:224-241）` |
| 81 | `distill_v2_scale71_arm_7b_s15_18/s20261019` | `distill_v2_corpus_mix71` | 871 | 163 | 20261019 | 3/16 | 2026-10-15T08:05:34 | `mc4_qlora_train.py:224-241）` |
| 82 | `distill_v2_magnet_arm_7b/s20261015` | `magnet_corpus_v1` | 1195 | 224 | 20261015 | 3/16 | 2026-10-15T14:32:47 | `mc4_qlora_train.py:224-241）` |
| 83 | `distill_v2_magnet_arm_7b/s20261016` | `magnet_corpus_v1` | 1195 | 224 | 20261016 | 3/16 | 2026-10-15T18:01:35 | `mc4_qlora_train.py:224-241）` |
| 84 | `distill_v2_magnet_arm_7b/s20261017` | `magnet_corpus_v1` | 1195 | 224 | 20261017 | 3/16 | 2026-10-15T21:22:37 | `mc4_qlora_train.py:224-241）` |
| 85 | `distill_v2_magnet_arm_7b/s20261018` | `magnet_corpus_v1` | 1195 | 224 | 20261018 | 3/16 | 2026-10-16T00:47:52 | `mc4_qlora_train.py:224-241）` |
| 86 | `distill_v2_magnet_arm_7b/s20261019` | `magnet_corpus_v1` | 1195 | 224 | 20261019 | 3/16 | 2026-10-16T04:26:39 | `mc4_qlora_train.py:224-241）` |
| 87 | `distill_v2_magnet_v2_arm_7b/s20261015` | `magnet_corpus_v2` | 1212 | 227 | 20261015 | 3/16 | 2026-10-16T12:32:06 | `mc4_qlora_train.py:224-241）` |
| 88 | `distill_v2_magnet_v2_arm_7b/s20261016` | `magnet_corpus_v2` | 1212 | 227 | 20261016 | 3/16 | 2026-10-16T16:29:40 | `mc4_qlora_train.py:224-241）` |
| 89 | `distill_v2_magnet_v2_arm_7b/s20261017` | `magnet_corpus_v2` | 1212 | 227 | 20261017 | 3/16 | 2026-10-16T19:56:10 | `mc4_qlora_train.py:224-241）` |
| 90 | `distill_v2_magnet_v2_arm_7b/s20261018` | `magnet_corpus_v2` | 1212 | 227 | 20261018 | 3/16 | 2026-10-16T23:25:36 | `mc4_qlora_train.py:224-241）` |
| 91 | `distill_v2_magnet_v2_arm_7b/s20261019` | `magnet_corpus_v2` | 1212 | 227 | 20261019 | 3/16 | 2026-10-17T02:55:09 | `mc4_qlora_train.py:224-241）` |
| 92 | `distill_v2_magnet_v3_arm_7b/s20261015` | `magnet_corpus_v3` | 1125 | 210 | 20261015 | 3/16 | 2026-10-17T14:56:22 | `mc4_qlora_train.py:224-241）` |
| 93 | `_arms_7b/arms_L0/s20261015` | `arms_L0` | 1212 | 227 | 20261015 | 3/16 | 2026-10-17T20:51:47 | `mc4_qlora_train.py:224-241）` |
| 94 | `_arms_7b/arms_L16/s20261015` | `arms_L16` | 1212 | 227 | 20261015 | 3/16 | 2026-10-18T00:37:50 | `mc4_qlora_train.py:224-241）` |
| 95 | `_arms_7b/arms_L31/s20261015` | `arms_L31` | 1212 | 227 | 20261015 | 3/16 | 2026-10-18T06:34:04 | `mc4_qlora_train.py:224-241）` |
| 96 | `_arms_7b/arms_L48/s20261015` | `arms_L48` | 1212 | 227 | 20261015 | 3/16 | 2026-10-18T10:01:34 | `mc4_qlora_train.py:224-241）` |
| 97 | `_arms_7b/arms_L0/s20261016` | `arms_L0` | 1212 | 227 | 20261016 | 3/16 | 2026-10-18T14:41:36 | `mc4_qlora_train.py:224-241）` |
| 98 | `_arms_7b/arms_L16/s20261016` | `arms_L16` | 1212 | 227 | 20261016 | 3/16 | 2026-10-18T18:53:22 | `mc4_qlora_train.py:224-241）` |
| 99 | `_arms_7b/arms_L31/s20261016` | `arms_L31` | 1212 | 227 | 20261016 | 3/16 | 2026-10-18T22:21:57 | `mc4_qlora_train.py:224-241）` |
| 100 | `_arms_7b/arms_L48/s20261016` | `arms_L48` | 1212 | 227 | 20261016 | 3/16 | 2026-10-19T02:16:32 | `mc4_qlora_train.py:224-241）` |
| 101 | `_arms_7b/arms_L0/s20261017` | `arms_L0` | 1212 | 227 | 20261017 | 3/16 | 2026-10-19T05:57:53 | `mc4_qlora_train.py:224-241）` |
| 102 | `_arms_7b/arms_L16/s20261017` | `arms_L16` | 1212 | 227 | 20261017 | 3/16 | 2026-10-19T09:34:56 | `mc4_qlora_train.py:224-241）` |
| 103 | `_arms_7b/arms_L0_rat/s20261019` | `arms_L0_rat` | 1212 | 227 | 20261019 | 3/16 | 2026-10-19T17:26:50 | `mc4_qlora_train.py:224-241）` |
| 104 | `_arms_7b/arms_L0/s20261019` | `arms_L0` | 1212 | 227 | 20261019 | 3/16 | 2026-10-19T19:59:42 | `mc4_qlora_train.py:224-241）` |
| 105 | `_arms_7b/arms_L0_rat_nodist/s20261019` | `arms_L0_rat_nodist` | 1212 | 227 | 20261019 | 3/16 | 2026-10-20T02:09:08 | `mc4_qlora_train.py:224-241）` |
| 106 | `_arms_7b/arms_L0_rat_s2/s20261020` | `arms_L0_rat` | 1212 | 227 | 20261020 | 3/16 | 2026-10-20T09:52:07 | `mc4_qlora_train.py:224-241）` |
| 107 | `_arms_7b/arms_L0_rat_s3/s20261016` | `arms_L0_rat` | 1212 | 227 | 20261016 | 3/16 | 2026-10-20T20:23:18 | `mc4_qlora_train.py:224-241）` |
| 108 | `_arms_7b/arms_L0_rat_s4/s20261017` | `arms_L0_rat` | 1212 | 227 | 20261017 | 3/16 | 2026-10-21T00:54:50 | `mc4_qlora_train.py:224-241）` |
| 109 | `_arms_7b/arms_L0_plus_norm_v1/s20261019` | `arms_L0_plus_norm_v1` | 1722 | 322 | 20261019 | 3/16 | 2026-10-21T08:03:38 | `mc4_qlora_train.py:224-241）` |
| 110 | `alias_ladder_arm/L1/s20261015` | `L1` | 1212 | 227 | 20261015 | 3/16 | 2026-10-21T11:39:42 | `mc4_qlora_train.py:224-241）` |
| 111 | `alias_ladder_arm/L1/s20261016` | `L1` | 1212 | 227 | 20261016 | 3/16 | 2026-10-21T15:13:08 | `mc4_qlora_train.py:224-241）` |
| 112 | `alias_ladder_arm/L1/s20261017` | `L1` | 1212 | 227 | 20261017 | 3/16 | 2026-10-21T18:42:02 | `mc4_qlora_train.py:224-241）` |
| 113 | `alias_ladder_arm/L1/s20261018` | `L1` | 1212 | 227 | 20261018 | 3/16 | 2026-10-21T22:28:35 | `mc4_qlora_train.py:224-241）` |
| 114 | `_arms_7b/arms_L0_plus_alias6/s20261019` | `arms_L0_plus_alias6` | 1218 | 228 | 20261019 | 3/16 | 2026-10-22T04:00:15 | `mc4_qlora_train.py:224-241）` |
| 115 | `_arms_7b/arms_L0_plus_placebo6/s20261019` | `arms_L0_plus_placebo6` | 1218 | 228 | 20261019 | 3/16 | 2026-10-22T08:02:02 | `mc4_qlora_train.py:224-241）` |
| 116 | `alias_ladder_arm/L1/s20261019` | `L1` | 1212 | 227 | 20261019 | 3/16 | 2026-10-22T16:22:34 | `mc4_qlora_train.py:224-241）` |
| 117 | `alias_ladder_arm/AN/s20261019` | `AN` | 1212 | 227 | 20261019 | 3/16 | 2026-10-24T02:50:46 | `mc4_qlora_train.py:224-241）` |
| 118 | `stock_arm/N1/s20261023` | `stock_industry_v1_train` | 3631 | 680 | 20261023 | 3/16 | 2026-10-24T04:29:29 | `mc4_qlora_train.py` |
| 119 | `chainA_arm/s20261019` | `CA` | 2182 | 409 | 20261019 | 3/16 | 2026-10-24T15:21:52 | `_train7b_chainA.py（猴补 T.SNAP=7B · 循环逐字照抄 _train7b_student.py）` |
| 120 | `_chainB_arm/s20261022` | `chainB_corpus` | 235 | 88 | 20261022 | 6/16 | 2026-10-25T19:48:40 | `_train7b_chainB.py（循环逐字照抄 _train7b_chainA.py）` |
| 121 | `dose_study/arm1/s20261026` | `arm1` | 1200 | 225 | 20261026 | 3/16 | 2026-10-26T15:37:04 | `mc4_qlora_train.py` |
| 122 | `dose_study/arm2/s20261026` | `arm2` | 1200 | 225 | 20261026 | 3/16 | 2026-10-26T16:07:18 | `mc4_qlora_train.py` |
| 123 | `stock_arm/N1_b26/s20261023` | `stock_industry_v1_train_blind26` | 3579 | 671 | 20261023 | 3/16 | 2026-10-26T19:01:10 | `mc4_qlora_train.py` |
| 124 | `arms_aa_20261026/s20261019` | `magnet_corpus_v2` | 1212 | 227 | 20261019 | 3/16 | 2026-10-27T02:03:24 | `mc4_qlora_train.py` |
| 125 | `arms_v3_20261026/s20261019` | `magnet_corpus_v3_contract_20261026` | 1212 | 227 | 20261019 | 3/16 | 2026-10-27T06:20:04 | `mc4_qlora_train.py` |
| 126 | `arms_v5_20261026/s20261019` | `magnet_corpus_v5_axes_20261026` | 1212 | 227 | 20261019 | 3/16 | 2026-10-27T11:22:20 | `mc4_qlora_train.py` |

---

## 4. 焦点臂的整文件指纹（161 MB/条，只对这三条算）

| 臂 | adapter_model.safetensors sha256 | 字节 |
|---|---|---:|
| v1 臂  distill_v2_magnet_arm_7b/s20261019 | `b95d1865887f17fbbee4f4b70a201e04bfe966441acd7671ed1c9ec6d56193a5` | 161533192 |
| 744 基线  distill_v2_magnet_v2_arm_7b/s20261019 | `b3960022c4735c8932eb30ff147fb1163c479bc4c4ca5428967f5c579a86736e` | 161533192 |
| A/A 臂  arms_aa_20261026/s20261019 | `b3960022c4735c8932eb30ff147fb1163c479bc4c4ca5428967f5c579a86736e` | 161533192 |

⚠ 结论见 PREREG **§34**：A/A 臂与 744 基线臂**逐字节相同** ⇒ `net_A/A` 在贪心解码下
**构造上期望为 0**，它只是**评测可复现性对照**，⛔ 不是训练噪声地板（R16）。

---

## 5. 本轮调度决策（§三.3：理由 + 预期收益）

| 时刻 | 决策 | 理由（可复核） | 预期收益 | 结果 |
|---|---|---|---|---|
| 02:11:45 | 脱离 harness 壳重起 v3 链 | 02:04:33 的 `die(14)` 是**闸的 bug**（list≠int），⛔ 不是训练坏；A/A 产物完好（清单全绿） | 复用已完成的 227 步训练，0 重训成本 | 02:12:45 过闸 |
| 02:12:45 | 保留监督器等 v3 链退出再起 v5 | GPU 8 GB 单卡，两 7B 同起实测 `rc=139` | 避免已知的并发崩溃 | 监督器在跑 |
| 02:1x | ⛔ **不因 §A1 改预注册判据** | 判据改动需用户授权；先量清事实 | 保住「不在看见数后挑口径」 | — |
| 02:15:51 | 追加 PREREG §33（撤回 R11） | 744 臂 = v2 语料的实测证据 | 消除一份自相矛盾的记录 | 已落盘 |
| 02:20:09 | 追加 PREREG §34（A/A ≠ 噪声地板） | 三个 adapter 的 sha256 实测 | 判决口径与「构造上为 0」对齐 | 已落盘 |
| 02:2x | **不**把 `_preflight_aa` 接进自动链 | 它还没在**真产物**上绿过；审计件 §A8 的教训是「从未绿过的闸第一次触发就误杀」 | 避免制造第二个这样的闸 | ⛔ 仍待 A/A 出数后手动跑 |
| 02:2x | 建**评估索引**（本件 §7） | 同一问题一晚给出 0 → 109 → 21 → 383 四个答案，全是尺子变 | 以后一条命令 | 383 份 / 覆盖 52 条 / 喂靶 8×4 全绿 |
| 02:29 | 用 `mc4_qlora_train.py --dry-run` **离线预判** v3 编码 | 链的 `die(18)` 要求 `n_train=1212`、`dropped_oversize=0`，而 v3 语料有 350 行与 v2 不同 | 避免白训约 25 分钟后被闸杀 | **0 丢弃**，`len` max **560** / `seq` **1024** |
| 10:5x | 用 **token×ms/tok** 建训练 ETA，⛔ 不用步速率外推 | 步时随该步 token 数走；旧尺子切片没复刻 `1212` 取模回绕，把唯一跨回绕的段报成虚高 63% | 事前给出区间而非单点 | 只用前 120 步校准 ⇒ 外推 16223 s vs 实测 **15746 s（+3.0%）** |
| 11:22:24 | 训练完 ⇒ 直接进评测，⛔ 不因 `_ckpt/STATE.json` 消失判「崩了」 | 链在同一行把臂目录 `s20261026_v5 → s20261019` 改名（链日志逐字） | 避免把正常改名误诊成事故 | 已按改名后的路径取件 |
| 12:12 | **先做污染审计再报达标** | `/goal` §九.2 要求「冻结集 + 样本外 + 污染审计」；id 互斥在 v1 已被证伪，⛔ 不能当证据 | 让「达标」这句话可审计 | 名字级两把镜，见 §8 |
| 12:1x | **不改判据、不重切判决**：格 B 照落 | 预注册判据是 K=906 单侧 McNemar；事后按子集重切 = 看见数后挑口径 | 保住判决的可信度 | 归因单列，判据原样 |
| 12:2x | v5 部署 = **观察池 + 条件触发**，⛔ 不升生产 | 增益 63/67 集中在 `exec_check` 那 400 题；无行业槽的 402 题净 **−12**；生产侧延迟未量 | 避免把「单族达标」当「全面达标」上线 | 见 §8 部署决定 |

---

## 6. 未核 / 缺口（⛔ 不许当结论用）

1. **训练侧噪声的大小** —— 四组同配方对照里 3 组逐字节相同、1 组不同（`arms_L0/s20261019`），
   四次清单字段完全一致 ⇒ 差异原因查不到。
2. **老师的重抽抖动**（1095 题 · 三票多数）—— 需重抽一次老师。
3. ✅ ~~v3 的污染审计~~ —— **12:2x 已跑**（同一支脚本，`--corpus` 指 v3 语料），读数见 §8。⚠ 仍是**未做**的：语料侧的**扩散**检查（名字未逐字出现、但句式与同义词几乎相同的那种）—— 现在的两把镜都要求字面命中。
4. **生产侧延迟/吞吐** —— 只量到评测侧（2.66 s·题、本地零 API 费）；服务化 SLO（§五.13）没有读数。
5. **题的非独立性** —— v5 的 B 组 249 题只对应 **20 个**行业实体；题级 p=1.91e-06，实体级符号检验 p=0.001（贴地板）。报数必须两个一起给。
6. §23 的 `channel=65` 原始定义 —— 找不到。

---

## 7. 评估索引（`/goal` §六.2 评测自动化 · 缓存与复用）

真评估件的判据取自**生产者源码** `scripts/mc4_probe_eval.py::_report`（`:259-288`）：
`arms` 是 dict 且至少一臂带 int 型 `n_ok`；题数取 `arms.*.n`（顶层 `corpus_n` 是后来加的）。
⛔ 不用 `kind`/`scale_warning`（那两格是生产者写死的字面量，产物自己在 `engine_label_warning` 里声明过）。
夹具按**路径**隔离（`_selftest` / `_fixt` / `_feed_faces` / `_badfeed`）。

⚠ 本节的判据在 02:2x 改过 **三次**：`0/124`（路径归一化 bug）→ `109/124`（任何带 `adapter` 字段的 json）→ `21 份`（只认顶层 `corpus_n`，漏掉 782 份旧格式）→ 本版。
⇒ 引用本节任何数，**必须连判据一起引用**。全文见 `docs/mc4-efficiency-diagnosis-20261027.md` §0。

| 校验 | 通过 | 红 | 无法算 | 红名单 |
|---|---:|---:|---:|---|
| E1 adapter 目录存在 | 378 | 11 | 1 | `logs/tmp/_mc4/_base3b_on_heldout.json`、`logs/tmp/_mc4/_base7b_on_cf7.json`、`logs/tmp/_mc4/_base7b_on_heldout.json`、`logs/tmp/_mc4/_base_on_cf7.json`、`logs/tmp/_mc4/_chk3b_surface.json`、`logs/tmp/_mc4/_chk3b_traincl.json`… |
| E2 sub_ids_sha256 是 64hex | 11 | 379 | 0 | `logs/tmp/_mc4/classify_only_eval.json`、`logs/tmp/_mc4/full_eval_20261009.json`、`logs/tmp/_mc4/full_eval_rest_20261009.json`、`logs/tmp/_mc4/probe_eval.json`、`logs/tmp/_mc4/_base3b_on_heldout.json`、`logs/tmp/_mc4/_base7b_on_cf7.json`… |
| E3 detailed 条数=臂自报 n | 388 | 1 | 1 | `logs/tmp/_mc4/_fedtarget_preflight_20261027/arm_drop1.json` |
| E4 max_new/decoding 已声明 | 389 | 1 | 0 | `logs/tmp/_mc4/_cmp_v3exam_plain_20261020.json` |

**覆盖**：训练臂 **126** 条中，有非夹具评估件引用的 **55** 条；没有的 **71** 条
（⚠ 这是「被引用」，⛔ 不是「被用来下过判决」—— 后者没有字段，判不了）。

**重复计算**（同 `adapter` + 同题集身份 + 同题数 + 同 `max_new` + 同解码，**且读数一致**）：**12** 组，共 **36** 份；
⚠ 题集身份：有 `sub_ids_sha256` 用 sha；**旧格式没有 sha** ⇒ 回退到 `corpus` 路径 + 题数。
⚠ 第一版漏了 `corpus` 和「读数一致」两个条件，把同一臂在不同语料上的**不同**评估并成一组，报出「可省 255」——假数，已修。
每组只留 1 份可省 **24** 次重算（分母 = 非夹具真评估件 390 份）。

| 份数 | 臂 | 题集 | n_ok | 路径 |
|---:|---|---|---|---|
| 4 | `arms_aa_20261026/s20261019` | `corpus:l` | [884] | `logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_aa_20261026.json`· `logs/tmp/_mc4/_fedtarget_preflight_20261027/arm_drop1.json`· `logs/tmp/_mc4/_fedtarget_preflight_20261027/arm_swap1.json`· `logs/tmp/_mc4/_readout_dryrun_20261027/s20261019_tc1095_arms_v3_20261026.json` |
| 4 | `distill_v2_magnet_v2_arm_7b/s20261015` | `corpus:l` | [279] | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 4 | `distill_v2_magnet_v2_arm_7b/s20261016` | `corpus:l` | [280] | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 4 | `distill_v2_magnet_v2_arm_7b/s20261017` | `corpus:l` | [290] | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 4 | `distill_v2_magnet_v2_arm_7b/s20261018` | `corpus:l` | [279] | `logs/tmp/_mc4/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 4 | `distill_v2_magnet_v2_arm_7b/s20261019` | `corpus:l` | [292] | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json`· `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 2 | `arms_l0/s20261015` | `corpus:l` | [220] | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler3_arms_L0.json`· `logs/tmp/_mc4/_st24/runs_fx/s20261015_ruler3_arms_L0.json` |
| 2 | `arms_l0/s20261016` | `corpus:l` | [213] | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler3_arms_L0.json`· `logs/tmp/_mc4/_st24/runs_fx/s20261016_ruler3_arms_L0.json` |
| 2 | `arms_l0/s20261017` | `corpus:l` | [222] | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler3_arms_L0.json`· `logs/tmp/_mc4/_st24/runs_fx/s20261017_ruler3_arms_L0.json` |
| 2 | `arms_l0_plus_norm_v1/s20261019` | `corpus:l` | [239] | `logs/tmp/_mc4/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json`· `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_arms_L0_plus_norm_v1.json` |
| 2 | `n1/s20261023` | `corpus:l` | [0] | `logs/tmp/_mc4/_stock_runs/s20261023_batchfull_BASE_nf4.json`· `logs/tmp/_mc4/_stock_runs/s20261023_batchfull_N1.json` |
| 2 | `n1/s20261023` | `8bc1beca` | [0] | `logs/tmp/_mc4/_stock_runs/s20261023_stock_b3b_N1.json`· `logs/tmp/_mc4/_stock_runs/s20261023_stock_b_BASE_nf4.json` |

### 7.1 ⚠ 已测到的一个隐患：**夹具带着真臂身份**

夹具目录里有 **392** 份件的 `adapter` 指向一个**真实存在**的训练臂目录：

| 夹具 | 它自称的 adapter |
|---|---|
| `logs/tmp/_mc4/_fixtures/selftest_one_fixed_one_new.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixture_norm/arm_green.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixture_norm/arm_main.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixture_norm/arm_nr1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_selftest/_aa_why_only_variant.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_selftest_fx/no_budget.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\stock_arm\N1\s20261023` |
| `logs/tmp/_mc4/_selftest_fx/no_trunc_key.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\stock_arm\N1\s20261023` |
| `logs/tmp/_mc4/_selftest_fx/ok.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\stock_arm\N1\s20261023` |
| `logs/tmp/_mc4/_selftest_fx/trunc3.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\stock_arm\N1\s20261023` |
| `logs/tmp/_mc4/_selftest_fx/two_arms.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\stock_arm\N1\s20261023` |
| `logs/tmp/_mc4/_selftest_v5/BAD_minus50.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261015_v3exam_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261016_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261016` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261017_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261017` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261018_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261018` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_echorule_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_labelArule3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_nodist_v1_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_nodist_v3_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ratrule3_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_rat_r1_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_rat_r3_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_rat_v6_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler3_AN.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\alias_ladder_arm\AN\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_alias6\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_norm_v1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_placebo6\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler3_L1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\alias_ladder_arm\L1\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_student_rule_r2_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_student_rule_v3_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_v6_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_v7b_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261019_v7_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261020_rat_s2_arms_L0_rat_s2.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_s2\s20261020` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/s20261020_v3exam_arms_L0_rat_s2.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_s2\s20261020` |
| `logs/tmp/_mc4/_fixt_partial_l1_20261020/_ruler_runs/_FEED_echo_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261015_v3exam_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261016_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261016` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261017_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261017` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261018_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261018` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_echorule_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_labelArule3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_nodist_v1_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_nodist_v3_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ratrule3_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_rat_r1_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_rat_r3_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_rat_v6_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler3_AN.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\alias_ladder_arm\AN\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_alias6\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_norm_v1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_placebo6\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler3_L1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\alias_ladder_arm\L1\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_student_rule_r2_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_student_rule_v3_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_v6_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_v7b_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261019_v7_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261020_rat_s2_arms_L0_rat_s2.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_s2\s20261020` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/s20261020_v3exam_arms_L0_rat_s2.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_s2\s20261020` |
| `logs/tmp/_mc4/_fixt_incons_l1_20261020/_ruler_runs/_FEED_echo_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf5_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf6_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_cf7_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler1_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v3_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v3_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler3_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261015_v3exam_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261015` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler1_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L31.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L31\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler3_arms_L48.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L48\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261016_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261016` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler1_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler3_arms_L16.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L16\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261017_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261017` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261018_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261018` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_cf5_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_cf5_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_cf6_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_cf6_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_cf7_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_cf7_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_echorule_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_labelArule3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_nodist_v1_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_nodist_v3_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ratrule3_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_rat_r1_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_rat_r3_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_rat_v6_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler1_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_v2_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler2_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler3_AN.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\alias_ladder_arm\AN\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_alias6\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_norm_v1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_placebo6\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler3_L1.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\alias_ladder_arm\L1\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler_distill_v2_magnet_arm_7b.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_magnet_arm_7b\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_ruler_distill_v2_scale71_arm_7b_s15_18.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b_s15_18\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_student_rule_r2_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_student_rule_v3_arm-R_nf4.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_v3exam_arms_L0_rat_nodist.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_nodist\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_v6_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_v7b_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261019_v7_arms_L0_rat.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat\s20261019` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261020_rat_s2_arms_L0_rat_s2.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_s2\s20261020` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/s20261020_v3exam_arms_L0_rat_s2.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_rat_s2\s20261020` |
| `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/_FEED_echo_arms_L0.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0\s20261019` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261011_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261011_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261011_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261012_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261012_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261012_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261013_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261013_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261013_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261014_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261014_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d0/s20261014_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261011_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261011_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261011_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261012_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261012_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261012_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261013_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261013_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261013_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261014_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261014_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d26/s20261014_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261011_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261011_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261011_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261012_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261012_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261012_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261013_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261013_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261013_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261014_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261014_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_d27/s20261014_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261011_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261011_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261011_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261012_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261012_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261012_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261013_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261013_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261013_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261014_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261014_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard13/s20261014_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261011_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261011_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261011_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261011` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261012_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261012_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261012_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261012` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261013_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261013_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261013_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261013` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261014_evalcf5.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261014_evalcf6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_h2sam/verdict/sam_guard14/s20261014_evalcf7.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\distill_v2_scale71_arm_7b\s20261014` |
| `logs/tmp/_mc4/_fixture_expA/harm_m6/s20261017_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/harm_m6/s20261017_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/harm_m6/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/harm_m6/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/incon_d3/s20261017_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/incon_d3/s20261017_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/incon_d3/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/incon_d3/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/one_d9/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/one_d9/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/pass_d9/s20261017_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/pass_d9/s20261017_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/pass_d9/s20261019_ruler3_arms_L0_plus_alias6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_fixture_expA/pass_d9/s20261019_ruler3_arms_L0_plus_placebo6.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_arms_7b\arms_L0_plus_norm_v1\s20261019` |
| `logs/tmp/_mc4/_badfeed_g24/readout/old1902.json` | `C:/Users/<USER>\finagent\logs\tmp\_mc4\stock_arm\N1\s20261023` |

⇒ 任何「glob 一批 json、按 `adapter` 认哪条臂的读数」的脚本，**分不出**夹具与真件；而它们的 `arms.*.n_ok` 可能**完全一样**（实测 `BAD_minus50` 与真件同为 884，只有 `detailed` 逐题结果被改过）。
⚠ 本索引靠**路径**隔离挡住它，⛔ 但这不是字段级的保证：新写一个手搓 glob 的人**不会自动**继承这条隔离。

### 7.2 非夹具评估件全表（390 份）

| n_ok | 臂（末两段） | 分母 | 题集 sha | max_new | 结束时刻 | 文件 |
|---:|---|---:|---|---:|---|---|
| 293 | `（空）` | None | `<缺>` | None | None | `logs/tmp/_mc4/_cmp_v3exam_plain_20261020.json` |
| 1 | `n1/s20261023` | 1 | `ea1a9e1b5373` | 4096 | 2026-10-26T13:23:33 | `logs/tmp/_mc4/_smoke_runs/s20261023_smoke3b_N1.json` |
| 1 | `distill_v2_magnet_v2_arm_7b/s20261019` | 2 | `d1f6ef05a95b` | 4096 | 2026-10-26T19:05:42 | `logs/tmp/_mc4/_smoke_tc1095/s20261019_tc1095smoke_distill_v2_magnet_v2_arm_7b.json` |
| 3 | `none_unused` | 8 | `<缺>` | 256 | 2026-10-13T06:03:15 | `logs/tmp/_mc4/_chk3b_surface.json` |
| 4 | `none_unused` | 8 | `<缺>` | 256 | 2026-10-13T06:03:58 | `logs/tmp/_mc4/_chk7b_surface.json` |
| 7 | `distill_v2_scale71_arm/s20261011` | 11 | `<缺>` | 256 | 2026-10-13T06:10:20 | `logs/tmp/_mc4/_diag_tsign_base.json` |
| 6 | `distill_v2_scale71_arm/s20261011` | 11 | `<缺>` | 256 | 2026-10-13T06:10:59 | `logs/tmp/_mc4/_diag_tsign_scaf.json` |
| 18 | `distill_v2_scale71_arm/s20261011` | 23 | `<缺>` | 256 | 2026-10-13T10:40:18 | `logs/tmp/_mc4/_diag_binding_r16_base.json` |
| 15 | `distill_v2_scale71_arm/s20261011` | 23 | `<缺>` | 256 | 2026-10-13T10:41:03 | `logs/tmp/_mc4/_diag_binding_r16_v1.json` |
| 20 | `distill_v2_scale71_arm/s20261011` | 23 | `<缺>` | 256 | 2026-10-13T10:41:49 | `logs/tmp/_mc4/_diag_binding_r16_v2.json` |
| 18 | `_rank64_pilot/s20261011` | 23 | `<缺>` | 256 | 2026-10-13T10:42:36 | `logs/tmp/_mc4/_diag_binding_r64_base.json` |
| 16 | `_rank64_pilot/s20261011` | 23 | `<缺>` | 256 | 2026-10-13T10:43:24 | `logs/tmp/_mc4/_diag_binding_r64_v1.json` |
| 18 | `_rank64_pilot/s20261011` | 23 | `<缺>` | 256 | 2026-10-13T10:44:11 | `logs/tmp/_mc4/_diag_binding_r64_v2.json` |
| 17 | `distill_v2_scale71_arm_7b/s20261011` | 23 | `<缺>` | 256 | 2026-10-14T07:34:23 | `logs/tmp/_mc4/_diag_binding_7b_base.json` |
| 17 | `distill_v2_scale71_arm_7b/s20261011` | 23 | `<缺>` | 256 | 2026-10-14T07:35:28 | `logs/tmp/_mc4/_diag_binding_7b_v1.json` |
| 16 | `distill_v2_scale71_arm_7b/s20261011` | 23 | `<缺>` | 256 | 2026-10-14T07:36:27 | `logs/tmp/_mc4/_diag_binding_7b_v2.json` |
| 0 | `n1/s20261023` | 24 | `8bc1beca712f` | 4096 | 2026-10-24T04:32:49 | `logs/tmp/_mc4/_stock_runs/s20261023_stock_b_BASE_nf4.json` |
| 0 | `n1/s20261023` | 24 | `8bc1beca712f` | 4096 | 2026-10-26T13:35:50 | `logs/tmp/_mc4/_stock_runs/s20261023_stock_b3b_N1.json` |
| 10 | `none_unused` | 30 | `<缺>` | 256 | 2026-10-13T06:01:13 | `logs/tmp/_mc4/_chk3b_traincl.json` |
| 15 | `none_unused` | 30 | `<缺>` | 256 | 2026-10-13T06:02:12 | `logs/tmp/_mc4/_chk7b_traincl.json` |
| 2 | `arm1/s20261026` | 30 | `<缺>` | 512 | 2026-10-26T16:27:39 | `logs/tmp/_mc4/_stock_runs/s20261026_dosebatch_arm1.json` |
| 3 | `arm2/s20261026` | 30 | `<缺>` | 512 | 2026-10-26T16:32:39 | `logs/tmp/_mc4/_stock_runs/s20261026_dosebatch_arm2.json` |
| 0 | `arm1/s20261026` | 30 | `<缺>` | 512 | 2026-10-26T16:35:54 | `logs/tmp/_mc4/_stock_runs/s20261026_dosebatch_BASE_nf4.json` |
| 28 | `_mc4/probe_adapter` | 32 | `<缺>` | 256 | 2026-10-08T23:19:33 | `logs/tmp/_mc4/probe_eval.json` |
| 0 | `n1/s20261023` | 50 | `4650776f7a6a` | 4096 | 2026-10-24T04:30:45 | `logs/tmp/_mc4/_stock_runs/s20261023_stock_s_BASE_nf4.json` |
| 43 | `n1/s20261023` | 50 | `4650776f7a6a` | 4096 | 2026-10-26T13:25:18 | `logs/tmp/_mc4/_stock_runs/s20261023_stock_s_N1.json` |
| 0 | `n1/s20261023` | 50 | `4650776f7a6a` | 4096 | 2026-10-26T13:30:14 | `logs/tmp/_mc4/_stock_runs/s20261023_stock_s3b_BASE_nf4.json` |
| 15 | `none_unused` | 60 | `<缺>` | 256 | 2026-10-13T05:57:31 | `logs/tmp/_mc4/_base3b_on_heldout.json` |
| 14 | `none_unused` | 60 | `<缺>` | 256 | 2026-10-13T05:58:44 | `logs/tmp/_mc4/_base7b_on_heldout.json` |
| 56 | `c0/s20261021` | 91 | `<缺>` | 256 | 2026-10-10T03:39:34 | `logs/tmp/_mc4/arms/C0/s20261021/eval_dev.json` |
| 57 | `c0/s20261022` | 91 | `<缺>` | 256 | 2026-10-10T04:00:11 | `logs/tmp/_mc4/arms/C0/s20261022/eval_dev.json` |
| 57 | `c0/s20261023` | 91 | `<缺>` | 256 | 2026-10-10T04:20:45 | `logs/tmp/_mc4/arms/C0/s20261023/eval_dev.json` |
| 57 | `c0/s20261024` | 91 | `<缺>` | 256 | 2026-10-10T04:41:44 | `logs/tmp/_mc4/arms/C0/s20261024/eval_dev.json` |
| 57 | `c0/s20261025` | 91 | `<缺>` | 256 | 2026-10-10T05:02:39 | `logs/tmp/_mc4/arms/C0/s20261025/eval_dev.json` |
| 59 | `a/s20261021` | 91 | `<缺>` | 256 | 2026-10-10T05:21:47 | `logs/tmp/_mc4/arms/A/s20261021/eval_dev.json` |
| 62 | `a/s20261022` | 91 | `<缺>` | 256 | 2026-10-10T05:40:55 | `logs/tmp/_mc4/arms/A/s20261022/eval_dev.json` |
| 62 | `a/s20261023` | 91 | `<缺>` | 256 | 2026-10-10T06:00:03 | `logs/tmp/_mc4/arms/A/s20261023/eval_dev.json` |
| 59 | `a/s20261024` | 91 | `<缺>` | 256 | 2026-10-10T06:19:09 | `logs/tmp/_mc4/arms/A/s20261024/eval_dev.json` |
| 60 | `a/s20261025` | 91 | `<缺>` | 256 | 2026-10-10T06:37:56 | `logs/tmp/_mc4/arms/A/s20261025/eval_dev.json` |
| 52 | `b/s20261021` | 91 | `<缺>` | 256 | 2026-10-10T16:48:04 | `logs/tmp/_mc4/arms/B/s20261021/eval_dev.json` |
| 52 | `b/s20261022` | 91 | `<缺>` | 256 | 2026-10-10T17:13:57 | `logs/tmp/_mc4/arms/B/s20261022/eval_dev.json` |
| 52 | `b/s20261023` | 91 | `<缺>` | 256 | 2026-10-10T17:39:31 | `logs/tmp/_mc4/arms/B/s20261023/eval_dev.json` |
| 52 | `b/s20261024` | 91 | `<缺>` | 256 | 2026-10-10T18:05:05 | `logs/tmp/_mc4/arms/B/s20261024/eval_dev.json` |
| 52 | `b/s20261025` | 91 | `<缺>` | 256 | 2026-10-10T18:30:38 | `logs/tmp/_mc4/arms/B/s20261025/eval_dev.json` |
| 52 | `b0/s20261021` | 91 | `<缺>` | 256 | 2026-10-10T18:56:15 | `logs/tmp/_mc4/arms/B0/s20261021/eval_dev.json` |
| 52 | `b0/s20261022` | 91 | `<缺>` | 256 | 2026-10-10T19:21:59 | `logs/tmp/_mc4/arms/B0/s20261022/eval_dev.json` |
| 52 | `b0/s20261023` | 91 | `<缺>` | 256 | 2026-10-10T19:47:49 | `logs/tmp/_mc4/arms/B0/s20261023/eval_dev.json` |
| 52 | `b0/s20261024` | 91 | `<缺>` | 256 | 2026-10-10T20:13:32 | `logs/tmp/_mc4/arms/B0/s20261024/eval_dev.json` |
| 52 | `b0/s20261025` | 91 | `<缺>` | 256 | 2026-10-10T20:39:05 | `logs/tmp/_mc4/arms/B0/s20261025/eval_dev.json` |
| 127 | `arms_l0_rat/s20261019` | 144 | `<缺>` | 256 | 2026-10-19T18:00:16 | `logs/tmp/_mc4/_ruler_runs/s20261019_rat_v6_arms_L0_rat.json` |
| 131 | `arms_l0_rat/s20261019` | 144 | `<缺>` | 256 | 2026-10-19T20:23:38 | `logs/tmp/_mc4/_ruler_runs/s20261019_v7_arms_L0_rat.json` |
| 132 | `arms_l0/s20261019` | 144 | `<缺>` | 256 | 2026-10-19T20:28:15 | `logs/tmp/_mc4/_ruler_runs/s20261019_v6_arms_L0.json` |
| 131 | `arms_l0_rat/s20261019` | 144 | `<缺>` | 256 | 2026-10-19T21:29:05 | `logs/tmp/_mc4/_ruler_runs/s20261019_v7b_arms_L0_rat.json` |
| 0 | `n1/s20261023` | 190 | `<缺>` | 4096 | 2026-10-26T17:02:29 | `logs/tmp/_mc4/_stock_runs/s20261023_batchfull_N1.json` |
| 0 | `n1/s20261023` | 190 | `<缺>` | 4096 | 2026-10-26T17:16:10 | `logs/tmp/_mc4/_stock_runs/s20261023_batchfull_BASE_nf4.json` |
| 149 | `_mc4/full_adapter` | 203 | `<缺>` | 256 | 2026-10-09T03:45:35 | `logs/tmp/_mc4/full_eval_20261009.json` |
| 145 | `_mc4/full_adapter` | 203 | `<缺>` | 256 | 2026-10-09T04:10:48 | `logs/tmp/_mc4/full_eval_rest_20261009.json` |
| 153 | `_mc4/classify_only_adapter` | 203 | `<缺>` | 256 | 2026-10-10T00:24:48 | `logs/tmp/_mc4/classify_only_eval.json` |
| 172 | `sweep/s20261011` | 203 | `<缺>` | 256 | 2026-10-10T02:00:18 | `logs/tmp/_mc4/sweep/s20261011_eval.json` |
| 174 | `sweep/s20261012` | 203 | `<缺>` | 256 | 2026-10-10T02:24:56 | `logs/tmp/_mc4/sweep/s20261012_eval.json` |
| 174 | `sweep/s20261013` | 203 | `<缺>` | 256 | 2026-10-10T02:49:40 | `logs/tmp/_mc4/sweep/s20261013_eval.json` |
| 172 | `sweep/s20261014` | 203 | `<缺>` | 256 | 2026-10-10T03:14:02 | `logs/tmp/_mc4/sweep/s20261014_eval.json` |
| 174 | `c0/s20261021` | 203 | `<缺>` | 256 | 2026-10-10T03:36:45 | `logs/tmp/_mc4/arms/C0/s20261021/eval_ruler.json` |
| 175 | `c0/s20261022` | 203 | `<缺>` | 256 | 2026-10-10T03:57:29 | `logs/tmp/_mc4/arms/C0/s20261022/eval_ruler.json` |
| 174 | `c0/s20261023` | 203 | `<缺>` | 256 | 2026-10-10T04:18:03 | `logs/tmp/_mc4/arms/C0/s20261023/eval_ruler.json` |
| 174 | `c0/s20261024` | 203 | `<缺>` | 256 | 2026-10-10T04:39:04 | `logs/tmp/_mc4/arms/C0/s20261024/eval_ruler.json` |
| 175 | `c0/s20261025` | 203 | `<缺>` | 256 | 2026-10-10T04:59:57 | `logs/tmp/_mc4/arms/C0/s20261025/eval_ruler.json` |
| 175 | `a/s20261021` | 203 | `<缺>` | 256 | 2026-10-10T05:18:57 | `logs/tmp/_mc4/arms/A/s20261021/eval_ruler.json` |
| 179 | `a/s20261022` | 203 | `<缺>` | 256 | 2026-10-10T05:38:13 | `logs/tmp/_mc4/arms/A/s20261022/eval_ruler.json` |
| 175 | `a/s20261023` | 203 | `<缺>` | 256 | 2026-10-10T05:57:21 | `logs/tmp/_mc4/arms/A/s20261023/eval_ruler.json` |
| 176 | `a/s20261024` | 203 | `<缺>` | 256 | 2026-10-10T06:16:30 | `logs/tmp/_mc4/arms/A/s20261024/eval_ruler.json` |
| 176 | `a/s20261025` | 203 | `<缺>` | 256 | 2026-10-10T06:35:17 | `logs/tmp/_mc4/arms/A/s20261025/eval_ruler.json` |
| 173 | `b/s20261021` | 203 | `<缺>` | 256 | 2026-10-10T16:45:25 | `logs/tmp/_mc4/arms/B/s20261021/eval_ruler.json` |
| 174 | `b/s20261022` | 203 | `<缺>` | 256 | 2026-10-10T17:11:18 | `logs/tmp/_mc4/arms/B/s20261022/eval_ruler.json` |
| 172 | `b/s20261023` | 203 | `<缺>` | 256 | 2026-10-10T17:36:51 | `logs/tmp/_mc4/arms/B/s20261023/eval_ruler.json` |
| 173 | `b/s20261024` | 203 | `<缺>` | 256 | 2026-10-10T18:02:25 | `logs/tmp/_mc4/arms/B/s20261024/eval_ruler.json` |
| 173 | `b/s20261025` | 203 | `<缺>` | 256 | 2026-10-10T18:28:00 | `logs/tmp/_mc4/arms/B/s20261025/eval_ruler.json` |
| 173 | `b0/s20261021` | 203 | `<缺>` | 256 | 2026-10-10T18:53:38 | `logs/tmp/_mc4/arms/B0/s20261021/eval_ruler.json` |
| 172 | `b0/s20261022` | 203 | `<缺>` | 256 | 2026-10-10T19:19:20 | `logs/tmp/_mc4/arms/B0/s20261022/eval_ruler.json` |
| 169 | `b0/s20261023` | 203 | `<缺>` | 256 | 2026-10-10T19:45:10 | `logs/tmp/_mc4/arms/B0/s20261023/eval_ruler.json` |
| 176 | `b0/s20261024` | 203 | `<缺>` | 256 | 2026-10-10T20:10:53 | `logs/tmp/_mc4/arms/B0/s20261024/eval_ruler.json` |
| 173 | `b0/s20261025` | 203 | `<缺>` | 256 | 2026-10-10T20:36:30 | `logs/tmp/_mc4/arms/B0/s20261025/eval_ruler.json` |
| 162 | `sweep_v2/s20261011` | 203 | `<缺>` | 256 | 2026-10-11T00:42:19 | `logs/tmp/_mc4/sweep_v2/s20261011_eval203.json` |
| 186 | `sweep_v2fix/s20261011` | 203 | `<缺>` | 256 | 2026-10-11T01:41:36 | `logs/tmp/_mc4/sweep_v2fix/s20261011_eval203.json` |
| 179 | `distill_v2_magnet_arm_7b/s20261015` | 224 | `<缺>` | 256 | 2026-10-16T04:35:36 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler_distill_v2_magnet_arm_7b.json` |
| 191 | `distill_v2_magnet_arm_7b/s20261016` | 224 | `<缺>` | 256 | 2026-10-16T04:44:24 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler_distill_v2_magnet_arm_7b.json` |
| 196 | `distill_v2_magnet_arm_7b/s20261017` | 224 | `<缺>` | 256 | 2026-10-16T04:53:27 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler_distill_v2_magnet_arm_7b.json` |
| 189 | `distill_v2_magnet_arm_7b/s20261018` | 224 | `<缺>` | 256 | 2026-10-16T05:02:30 | `logs/tmp/_mc4/_ruler_runs/s20261018_ruler_distill_v2_magnet_arm_7b.json` |
| 187 | `distill_v2_magnet_arm_7b/s20261019` | 224 | `<缺>` | 256 | 2026-10-16T05:11:03 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler_distill_v2_magnet_arm_7b.json` |
| 198 | `distill_v2_scale71_arm_7b_s15_18/s20261015` | 224 | `<缺>` | 256 | 2026-10-16T07:46:04 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler_distill_v2_scale71_arm_7b_s15_18.json` |
| 203 | `distill_v2_scale71_arm_7b_s15_18/s20261016` | 224 | `<缺>` | 256 | 2026-10-16T07:54:41 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler_distill_v2_scale71_arm_7b_s15_18.json` |
| 205 | `distill_v2_scale71_arm_7b_s15_18/s20261017` | 224 | `<缺>` | 256 | 2026-10-16T08:03:30 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler_distill_v2_scale71_arm_7b_s15_18.json` |
| 210 | `distill_v2_scale71_arm_7b_s15_18/s20261018` | 224 | `<缺>` | 256 | 2026-10-16T08:12:05 | `logs/tmp/_mc4/_ruler_runs/s20261018_ruler_distill_v2_scale71_arm_7b_s15_18.json` |
| 194 | `distill_v2_scale71_arm_7b_s15_18/s20261019` | 224 | `<缺>` | 256 | 2026-10-16T08:20:39 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler_distill_v2_scale71_arm_7b_s15_18.json` |
| 218 | `arms_l0/s20261015` | 224 | `<缺>` | 256 | 2026-10-17T21:00:55 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler1_arms_L0.json` |
| 216 | `arms_l16/s20261015` | 224 | `<缺>` | 256 | 2026-10-18T00:46:55 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler1_arms_L16.json` |
| 198 | `arms_l31/s20261015` | 224 | `<缺>` | 256 | 2026-10-18T06:42:54 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler1_arms_L31.json` |
| 213 | `arms_l48/s20261015` | 224 | `<缺>` | 256 | 2026-10-18T10:10:29 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler1_arms_L48.json` |
| 219 | `arms_l0/s20261016` | 224 | `<缺>` | 256 | 2026-10-18T14:50:53 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler1_arms_L0.json` |
| 182 | `arms_l16/s20261016` | 224 | `<缺>` | 256 | 2026-10-18T19:01:50 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler1_arms_L16.json` |
| 212 | `arms_l31/s20261016` | 224 | `<缺>` | 256 | 2026-10-18T22:31:09 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler1_arms_L31.json` |
| 214 | `arms_l48/s20261016` | 224 | `<缺>` | 256 | 2026-10-19T02:26:18 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler1_arms_L48.json` |
| 219 | `arms_l0/s20261017` | 224 | `<缺>` | 256 | 2026-10-19T06:06:51 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler1_arms_L0.json` |
| 221 | `arms_l16/s20261017` | 224 | `<缺>` | 256 | 2026-10-19T09:44:11 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler1_arms_L16.json` |
| 201 | `arms_l0_rat/s20261019` | 224 | `<缺>` | 256 | 2026-10-19T17:37:58 | `logs/tmp/_mc4/_ruler_runs/s20261019_rat_r1_arms_L0_rat.json` |
| 221 | `arms_l0/s20261019` | 224 | `<缺>` | 256 | 2026-10-19T20:09:26 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler1_arms_L0.json` |
| 210 | `arms_l0_rat_nodist/s20261019` | 224 | `<缺>` | 256 | 2026-10-20T02:26:51 | `logs/tmp/_mc4/_ruler_runs/s20261019_nodist_v1_arms_L0_rat_nodist.json` |
| 21 | `arms_l0_rat/s20261019` | 224 | `<缺>` | 16 | 2026-10-20T04:53:28 | `logs/tmp/_mc4/_decode_sweep/dec_k16.json` |
| 158 | `arms_l0_rat/s20261019` | 224 | `<缺>` | 24 | 2026-10-20T05:00:59 | `logs/tmp/_mc4/_decode_sweep/dec_k24.json` |
| 186 | `arms_l0_rat/s20261019` | 224 | `<缺>` | 32 | 2026-10-20T05:08:54 | `logs/tmp/_mc4/_decode_sweep/dec_k32.json` |
| 201 | `arms_l0_rat/s20261019` | 224 | `<缺>` | 48 | 2026-10-20T05:16:50 | `logs/tmp/_mc4/_decode_sweep/dec_k48.json` |
| 220 | `arms_l0/s20261015` | 240 | `<缺>` | 256 | 2026-10-17T21:09:54 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler3_arms_L0.json` |
| 220 | `arms_l0/s20261015` | 240 | `<缺>` | 256 | 2026-10-17T21:09:54 | `logs/tmp/_mc4/_st24/runs_fx/s20261015_ruler3_arms_L0.json` |
| 213 | `arms_l48/s20261015` | 240 | `<缺>` | 256 | 2026-10-18T10:19:07 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler3_arms_L48.json` |
| 213 | `arms_l0/s20261016` | 240 | `<缺>` | 256 | 2026-10-18T15:00:10 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler3_arms_L0.json` |
| 213 | `arms_l0/s20261016` | 240 | `<缺>` | 256 | 2026-10-18T15:00:10 | `logs/tmp/_mc4/_st24/runs_fx/s20261016_ruler3_arms_L0.json` |
| 221 | `arms_l48/s20261016` | 240 | `<缺>` | 256 | 2026-10-19T02:35:51 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler3_arms_L48.json` |
| 222 | `arms_l0/s20261017` | 240 | `<缺>` | 256 | 2026-10-19T06:16:07 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler3_arms_L0.json` |
| 222 | `arms_l0/s20261017` | 240 | `<缺>` | 256 | 2026-10-19T06:16:07 | `logs/tmp/_mc4/_st24/runs_fx/s20261017_ruler3_arms_L0.json` |
| 194 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 256 | 2026-10-19T17:51:10 | `logs/tmp/_mc4/_ruler_runs/s20261019_rat_r3_arms_L0_rat.json` |
| 194 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 512 | 2026-10-19T17:51:10 | `logs/tmp/_mc4/_st24/bad_maxnew.json` |
| 194 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 256 | 2026-10-19T17:51:10 | `logs/tmp/_mc4/_st24/good.json` |
| 216 | `arms_l0/s20261019` | 240 | `<缺>` | 256 | 2026-10-19T20:18:42 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_arms_L0.json` |
| 216 | `arms_l0/s20261019` | 240 | `<缺>` | 256 | 2026-10-19T20:18:42 | `logs/tmp/_mc4/_ruler_runs/_FEED_echo_arms_L0.json` |
| 216 | `arms_l0/s20261019` | 240 | `<缺>` | 256 | 2026-10-19T20:18:42 | `logs/tmp/_mc4/_st24/runs_fx/s20261019_ruler3_arms_L0.json` |
| 200 | `arms_l0_rat_nodist/s20261019` | 240 | `<缺>` | 256 | 2026-10-20T02:18:21 | `logs/tmp/_mc4/_ruler_runs/s20261019_nodist_v3_arms_L0_rat_nodist.json` |
| 171 | `distill_v2_magnet_arm_7b/s20261020` | 240 | `<缺>` | 256 | 2026-10-20T05:28:25 | `logs/tmp/_mc4/_ruler_runs/s20261020_base_v3_arm-B_nf4.json` |
| 204 | `arms_l0_rat_s2/s20261020` | 240 | `<缺>` | 256 | 2026-10-20T10:01:36 | `logs/tmp/_mc4/_ruler_runs/s20261020_rat_s2_arms_L0_rat_s2.json` |
| 211 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 256 | 2026-10-20T11:13:34 | `logs/tmp/_mc4/_ruler_runs/s20261019_ratrule3_arms_L0_rat.json` |
| 211 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 256 | 2026-10-21T01:06:29 | `logs/tmp/_mc4/_ruler_runs/s20261019_student_rule_v3_arm-R_nf4.json` |
| 195 | `arms_l16/s20261015` | 240 | `<缺>` | 256 | 2026-10-21T02:20:20 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler3_arms_L16.json` |
| 131 | `arms_l16/s20261016` | 240 | `<缺>` | 256 | 2026-10-21T02:27:30 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler3_arms_L16.json` |
| 213 | `arms_l16/s20261017` | 240 | `<缺>` | 256 | 2026-10-21T02:36:10 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler3_arms_L16.json` |
| 137 | `arms_l31/s20261015` | 240 | `<缺>` | 256 | 2026-10-21T02:45:42 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler3_arms_L31.json` |
| 200 | `arms_l31/s20261016` | 240 | `<缺>` | 256 | 2026-10-21T02:54:31 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler3_arms_L31.json` |
| 239 | `arms_l0_plus_norm_v1/s20261019` | 240 | `<缺>` | 256 | 2026-10-21T08:12:57 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_arms_L0_plus_norm_v1.json` |
| 209 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 256 | 2026-10-21T22:44:23 | `logs/tmp/_mc4/_ruler_runs/s20261019_student_rule_r2_arm-R_nf4.json` |
| 200 | `arms_l0_rat/s20261019` | 240 | `<缺>` | 256 | 2026-10-21T22:59:31 | `logs/tmp/_mc4/_ruler_runs/s20261019_echorule_arms_L0_rat.json` |
| 239 | `arms_l0_plus_norm_v1/s20261019` | 240 | `<缺>` | 256 | 2026-10-21T23:43:31 | `logs/tmp/_mc4/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json` |
| 186 | `arms_l0_plus_alias6/s20261019` | 240 | `<缺>` | 256 | 2026-10-22T04:09:34 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_arms_L0_plus_alias6.json` |
| 197 | `arms_l0_plus_placebo6/s20261019` | 240 | `<缺>` | 256 | 2026-10-22T08:17:29 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_arms_L0_plus_placebo6.json` |
| 202 | `l1/s20261019` | 240 | `<缺>` | 256 | 2026-10-22T16:32:07 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_L1.json` |
| 214 | `an/s20261019` | 240 | `<缺>` | 4096 | 2026-10-24T03:00:02 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_AN.json` |
| 215 | `arms_l0/s20261019` | 240 | `<缺>` | 256 | 2026-10-24T04:48:55 | `logs/tmp/_mc4/_ruler_runs/s20261019_labelArule3_arms_L0.json` |
| 171 | `n1/s20261023` | 240 | `18a53177f3ee` | 4096 | 2026-10-26T14:09:20 | `logs/tmp/_mc4/_stock_runs/s20261023_ctrl240_s3b_N1.json` |
| 233 | `n1/s20261023` | 247 | `<缺>` | 4096 | 2026-10-26T15:07:53 | `logs/tmp/_mc4/_stock_runs/s20261023_train200_N1.json` |
| 192 | `sweep_v2/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T00:49:19 | `logs/tmp/_mc4/sweep_v2/s20261011_evalcf.json` |
| 236 | `sweep_v2fix/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T01:50:12 | `logs/tmp/_mc4/sweep_v2fix/s20261011_evalcf3.json` |
| 173 | `sweep/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T01:58:36 | `logs/tmp/_mc4/sweep/s20261011_evalcf3.json` |
| 238 | `sweep_v2fix/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T02:38:47 | `logs/tmp/_mc4/sweep_v2fix/s20261012_evalcf3.json` |
| 167 | `sweep/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T02:47:13 | `logs/tmp/_mc4/sweep/s20261012_evalcf3.json` |
| 233 | `sweep_v2fix/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T03:24:03 | `logs/tmp/_mc4/sweep_v2fix/s20261013_evalcf3.json` |
| 171 | `sweep/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T03:32:31 | `logs/tmp/_mc4/sweep/s20261013_evalcf3.json` |
| 233 | `sweep_v2fix/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T04:08:48 | `logs/tmp/_mc4/sweep_v2fix/s20261014_evalcf3.json` |
| 169 | `sweep/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T04:17:10 | `logs/tmp/_mc4/sweep/s20261014_evalcf3.json` |
| 191 | `sweep_ctrl800/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T04:54:21 | `logs/tmp/_mc4/sweep_ctrl800/s20261011_evalcf3.json` |
| 233 | `sweep_v2fix/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T12:09:24 | `logs/tmp/_mc4/sweep_v2fix/s20261011_evalcf4.json` |
| 235 | `sweep_v2fix/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T12:19:38 | `logs/tmp/_mc4/sweep_v2fix/s20261012_evalcf4.json` |
| 229 | `sweep_v2fix/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T12:28:08 | `logs/tmp/_mc4/sweep_v2fix/s20261013_evalcf4.json` |
| 230 | `sweep_v2fix/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T12:36:41 | `logs/tmp/_mc4/sweep_v2fix/s20261014_evalcf4.json` |
| 238 | `sweep_v3/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T13:13:09 | `logs/tmp/_mc4/sweep_v3/s20261011_evalcf4.json` |
| 239 | `sweep_v3/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T13:21:36 | `logs/tmp/_mc4/sweep_v3/s20261011_evalcf3.json` |
| 233 | `sweep_v3/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T13:57:51 | `logs/tmp/_mc4/sweep_v3/s20261012_evalcf4.json` |
| 239 | `sweep_v3/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T14:06:16 | `logs/tmp/_mc4/sweep_v3/s20261012_evalcf3.json` |
| 233 | `sweep_v3/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T14:42:38 | `logs/tmp/_mc4/sweep_v3/s20261013_evalcf4.json` |
| 238 | `sweep_v3/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T14:51:05 | `logs/tmp/_mc4/sweep_v3/s20261013_evalcf3.json` |
| 227 | `sweep_v3/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T15:27:38 | `logs/tmp/_mc4/sweep_v3/s20261014_evalcf4.json` |
| 235 | `sweep_v3/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T15:37:51 | `logs/tmp/_mc4/sweep_v3/s20261014_evalcf3.json` |
| 265 | `sweep_v3/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T16:01:19 | `logs/tmp/_mc4/sweep_v3/s20261011_evalcf5.json` |
| 264 | `sweep_v3/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T16:10:00 | `logs/tmp/_mc4/sweep_v3/s20261012_evalcf5.json` |
| 261 | `sweep_v3/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T16:18:48 | `logs/tmp/_mc4/sweep_v3/s20261013_evalcf5.json` |
| 259 | `sweep_v3/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T16:27:49 | `logs/tmp/_mc4/sweep_v3/s20261014_evalcf5.json` |
| 267 | `sweep_v3/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T16:38:52 | `logs/tmp/_mc4/sweep_v3/s20261011_evalcf6.json` |
| 267 | `sweep_v3/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T16:47:42 | `logs/tmp/_mc4/sweep_v3/s20261012_evalcf6.json` |
| 261 | `sweep_v3/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T16:56:17 | `logs/tmp/_mc4/sweep_v3/s20261013_evalcf6.json` |
| 261 | `sweep_v3/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T17:04:52 | `logs/tmp/_mc4/sweep_v3/s20261014_evalcf6.json` |
| 268 | `sweep_v3/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T17:26:19 | `logs/tmp/_mc4/sweep_v3/s20261011_evalcf7.json` |
| 268 | `sweep_v3/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T17:35:12 | `logs/tmp/_mc4/sweep_v3/s20261012_evalcf7.json` |
| 269 | `sweep_v3/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T17:44:00 | `logs/tmp/_mc4/sweep_v3/s20261013_evalcf7.json` |
| 267 | `sweep_v3/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T17:52:45 | `logs/tmp/_mc4/sweep_v3/s20261014_evalcf7.json` |
| 266 | `sweep_v2fix/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T18:01:45 | `logs/tmp/_mc4/sweep_v2fix/s20261011_evalcf7.json` |
| 266 | `sweep_v2fix/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T18:10:29 | `logs/tmp/_mc4/sweep_v2fix/s20261012_evalcf7.json` |
| 270 | `sweep_v2fix/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T18:19:20 | `logs/tmp/_mc4/sweep_v2fix/s20261013_evalcf7.json` |
| 269 | `sweep_v2fix/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T18:28:04 | `logs/tmp/_mc4/sweep_v2fix/s20261014_evalcf7.json` |
| 260 | `sweep_v4/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T19:20:37 | `logs/tmp/_mc4/sweep_v4/s20261011_evalcf6.json` |
| 254 | `sweep_v4/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T19:29:13 | `logs/tmp/_mc4/sweep_v4/s20261011_evalcf7.json` |
| 259 | `sweep_v4/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T20:21:41 | `logs/tmp/_mc4/sweep_v4/s20261012_evalcf6.json` |
| 251 | `sweep_v4/s20261012` | 288 | `<缺>` | 256 | 2026-10-11T20:30:14 | `logs/tmp/_mc4/sweep_v4/s20261012_evalcf7.json` |
| 259 | `sweep_v4/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T21:22:40 | `logs/tmp/_mc4/sweep_v4/s20261013_evalcf6.json` |
| 253 | `sweep_v4/s20261013` | 288 | `<缺>` | 256 | 2026-10-11T21:31:15 | `logs/tmp/_mc4/sweep_v4/s20261013_evalcf7.json` |
| 257 | `sweep_v4/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T22:25:38 | `logs/tmp/_mc4/sweep_v4/s20261014_evalcf6.json` |
| 245 | `sweep_v4/s20261014` | 288 | `<缺>` | 256 | 2026-10-11T22:34:16 | `logs/tmp/_mc4/sweep_v4/s20261014_evalcf7.json` |
| 203 | `sweep_v5/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T23:18:51 | `logs/tmp/_mc4/sweep_v5/s20261011_evalcf4.json` |
| 251 | `sweep_v5/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T23:27:44 | `logs/tmp/_mc4/sweep_v5/s20261011_evalcf5.json` |
| 255 | `sweep_v5/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T23:36:32 | `logs/tmp/_mc4/sweep_v5/s20261011_evalcf6.json` |
| 266 | `sweep_v5/s20261011` | 288 | `<缺>` | 256 | 2026-10-11T23:45:29 | `logs/tmp/_mc4/sweep_v5/s20261011_evalcf7.json` |
| 212 | `sweep_v5/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T00:28:45 | `logs/tmp/_mc4/sweep_v5/s20261012_evalcf4.json` |
| 258 | `sweep_v5/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T00:37:53 | `logs/tmp/_mc4/sweep_v5/s20261012_evalcf5.json` |
| 263 | `sweep_v5/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T00:46:41 | `logs/tmp/_mc4/sweep_v5/s20261012_evalcf6.json` |
| 271 | `sweep_v5/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T00:56:00 | `logs/tmp/_mc4/sweep_v5/s20261012_evalcf7.json` |
| 212 | `sweep_v5/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T01:39:11 | `logs/tmp/_mc4/sweep_v5/s20261013_evalcf4.json` |
| 258 | `sweep_v5/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T01:47:44 | `logs/tmp/_mc4/sweep_v5/s20261013_evalcf5.json` |
| 262 | `sweep_v5/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T01:56:34 | `logs/tmp/_mc4/sweep_v5/s20261013_evalcf6.json` |
| 270 | `sweep_v5/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T02:05:29 | `logs/tmp/_mc4/sweep_v5/s20261013_evalcf7.json` |
| 210 | `sweep_v5/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T02:49:06 | `logs/tmp/_mc4/sweep_v5/s20261014_evalcf4.json` |
| 258 | `sweep_v5/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T02:57:36 | `logs/tmp/_mc4/sweep_v5/s20261014_evalcf5.json` |
| 262 | `sweep_v5/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T03:06:33 | `logs/tmp/_mc4/sweep_v5/s20261014_evalcf6.json` |
| 269 | `sweep_v5/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T03:16:19 | `logs/tmp/_mc4/sweep_v5/s20261014_evalcf7.json` |
| 269 | `sweep_v4u/s20261011` | 288 | `<缺>` | 256 | 2026-10-12T04:05:50 | `logs/tmp/_mc4/sweep_v4u/s20261011_evalcf6.json` |
| 269 | `sweep_v4u/s20261011` | 288 | `<缺>` | 256 | 2026-10-12T04:15:29 | `logs/tmp/_mc4/sweep_v4u/s20261011_evalcf7.json` |
| 250 | `sweep_v4u/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T05:04:37 | `logs/tmp/_mc4/sweep_v4u/s20261012_evalcf6.json` |
| 245 | `sweep_v4u/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T05:13:05 | `logs/tmp/_mc4/sweep_v4u/s20261012_evalcf7.json` |
| 263 | `sweep_v4u/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T06:01:03 | `logs/tmp/_mc4/sweep_v4u/s20261013_evalcf6.json` |
| 268 | `sweep_v4u/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T06:09:49 | `logs/tmp/_mc4/sweep_v4u/s20261013_evalcf7.json` |
| 265 | `sweep_v4u/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T06:59:30 | `logs/tmp/_mc4/sweep_v4u/s20261014_evalcf6.json` |
| 268 | `sweep_v4u/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T07:08:30 | `logs/tmp/_mc4/sweep_v4u/s20261014_evalcf7.json` |
| 215 | `none_unused` | 288 | `<缺>` | 256 | 2026-10-12T16:36:28 | `logs/tmp/_mc4/_base_on_cf7.json` |
| 263 | `distill_v2_mix/s20261011` | 288 | `<缺>` | 256 | 2026-10-12T18:02:35 | `logs/tmp/_mc4/distill_v2_mix/s20261011_evalcf5.json` |
| 265 | `distill_v2_mix/s20261011` | 288 | `<缺>` | 256 | 2026-10-12T18:14:34 | `logs/tmp/_mc4/distill_v2_mix/s20261011_evalcf6.json` |
| 272 | `distill_v2_mix/s20261011` | 288 | `<缺>` | 256 | 2026-10-12T18:26:39 | `logs/tmp/_mc4/distill_v2_mix/s20261011_evalcf7.json` |
| 266 | `distill_v2_mix/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T19:45:22 | `logs/tmp/_mc4/distill_v2_mix/s20261012_evalcf5.json` |
| 267 | `distill_v2_mix/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T19:54:02 | `logs/tmp/_mc4/distill_v2_mix/s20261012_evalcf6.json` |
| 268 | `distill_v2_mix/s20261012` | 288 | `<缺>` | 256 | 2026-10-12T20:02:57 | `logs/tmp/_mc4/distill_v2_mix/s20261012_evalcf7.json` |
| 263 | `distill_v2_mix/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T20:42:21 | `logs/tmp/_mc4/distill_v2_mix/s20261013_evalcf5.json` |
| 266 | `distill_v2_mix/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T20:51:13 | `logs/tmp/_mc4/distill_v2_mix/s20261013_evalcf6.json` |
| 269 | `distill_v2_mix/s20261013` | 288 | `<缺>` | 256 | 2026-10-12T21:00:03 | `logs/tmp/_mc4/distill_v2_mix/s20261013_evalcf7.json` |
| 266 | `distill_v2_mix/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T21:39:47 | `logs/tmp/_mc4/distill_v2_mix/s20261014_evalcf5.json` |
| 268 | `distill_v2_mix/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T21:48:40 | `logs/tmp/_mc4/distill_v2_mix/s20261014_evalcf6.json` |
| 266 | `distill_v2_mix/s20261014` | 288 | `<缺>` | 256 | 2026-10-12T21:57:57 | `logs/tmp/_mc4/distill_v2_mix/s20261014_evalcf7.json` |
| 263 | `distill_v2_scale71_arm/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T02:22:33 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261011_evalcf5.json` |
| 265 | `distill_v2_scale71_arm/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T02:31:27 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261011_evalcf6.json` |
| 272 | `distill_v2_scale71_arm/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T02:40:34 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261011_evalcf7.json` |
| 267 | `distill_v2_scale71_arm/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T03:19:50 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261012_evalcf5.json` |
| 270 | `distill_v2_scale71_arm/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T03:28:31 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261012_evalcf6.json` |
| 269 | `distill_v2_scale71_arm/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T03:37:15 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261012_evalcf7.json` |
| 266 | `distill_v2_scale71_arm/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T04:16:28 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261013_evalcf5.json` |
| 268 | `distill_v2_scale71_arm/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T04:25:33 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261013_evalcf6.json` |
| 270 | `distill_v2_scale71_arm/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T04:34:49 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261013_evalcf7.json` |
| 265 | `distill_v2_scale71_arm/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T05:16:30 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261014_evalcf5.json` |
| 266 | `distill_v2_scale71_arm/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T05:26:46 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261014_evalcf6.json` |
| 268 | `distill_v2_scale71_arm/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T05:37:05 | `logs/tmp/_mc4/distill_v2_scale71_arm/s20261014_evalcf7.json` |
| 245 | `none_unused` | 288 | `<缺>` | 256 | 2026-10-13T05:46:41 | `logs/tmp/_mc4/_base7b_on_cf7.json` |
| 267 | `_rank64_pilot/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T06:59:39 | `logs/tmp/_mc4/_rank64_pilot/s20261011_evalcf5.json` |
| 268 | `_rank64_pilot/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T07:10:11 | `logs/tmp/_mc4/_rank64_pilot/s20261011_evalcf6.json` |
| 264 | `_rank64_pilot/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T07:20:45 | `logs/tmp/_mc4/_rank64_pilot/s20261011_evalcf7.json` |
| 254 | `_rank64_pilot/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T08:11:35 | `logs/tmp/_mc4/_rank64_pilot/s20261012_evalcf5.json` |
| 256 | `_rank64_pilot/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T08:21:39 | `logs/tmp/_mc4/_rank64_pilot/s20261012_evalcf6.json` |
| 259 | `_rank64_pilot/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T08:31:57 | `logs/tmp/_mc4/_rank64_pilot/s20261012_evalcf7.json` |
| 260 | `_rank64_pilot/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T09:16:12 | `logs/tmp/_mc4/_rank64_pilot/s20261013_evalcf5.json` |
| 263 | `_rank64_pilot/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T09:25:35 | `logs/tmp/_mc4/_rank64_pilot/s20261013_evalcf6.json` |
| 257 | `_rank64_pilot/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T09:34:32 | `logs/tmp/_mc4/_rank64_pilot/s20261013_evalcf7.json` |
| 249 | `_rank64_pilot/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T10:17:49 | `logs/tmp/_mc4/_rank64_pilot/s20261014_evalcf5.json` |
| 251 | `_rank64_pilot/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T10:27:24 | `logs/tmp/_mc4/_rank64_pilot/s20261014_evalcf6.json` |
| 250 | `_rank64_pilot/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T10:36:35 | `logs/tmp/_mc4/_rank64_pilot/s20261014_evalcf7.json` |
| 232 | `_yi_arm_b/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T11:44:42 | `logs/tmp/_mc4/_yi_arm_b/s20261011_evalcf5.json` |
| 234 | `_yi_arm_b/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T12:01:20 | `logs/tmp/_mc4/_yi_arm_b/s20261011_evalcf6.json` |
| 245 | `_yi_arm_b/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T12:18:19 | `logs/tmp/_mc4/_yi_arm_b/s20261011_evalcf7.json` |
| 221 | `_yi_arm_c/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T13:22:00 | `logs/tmp/_mc4/_yi_arm_c/s20261011_evalcf5.json` |
| 223 | `_yi_arm_c/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T13:42:04 | `logs/tmp/_mc4/_yi_arm_c/s20261011_evalcf6.json` |
| 234 | `_yi_arm_c/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T14:02:52 | `logs/tmp/_mc4/_yi_arm_c/s20261011_evalcf7.json` |
| 264 | `distill_v2_scale71_arm/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T20:27:25 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261011_nf4_evalcf5.json` |
| 267 | `distill_v2_scale71_arm/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T20:37:40 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261011_nf4_evalcf6.json` |
| 269 | `distill_v2_scale71_arm/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T20:48:03 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261011_nf4_evalcf7.json` |
| 275 | `distill_v2_scale71_arm_7b/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T20:57:50 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261011_evalcf5.json` |
| 274 | `distill_v2_scale71_arm_7b/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T21:07:22 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261011_evalcf6.json` |
| 273 | `distill_v2_scale71_arm_7b/s20261011` | 288 | `<缺>` | 256 | 2026-10-13T21:17:16 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261011_evalcf7.json` |
| 262 | `distill_v2_scale71_arm/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T21:40:41 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261012_nf4_evalcf5.json` |
| 264 | `distill_v2_scale71_arm/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T21:53:56 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261012_nf4_evalcf6.json` |
| 264 | `distill_v2_scale71_arm/s20261012` | 288 | `<缺>` | 256 | 2026-10-13T22:05:46 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261012_nf4_evalcf7.json` |
| 262 | `distill_v2_scale71_arm/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T22:16:27 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261013_nf4_evalcf5.json` |
| 265 | `distill_v2_scale71_arm/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T22:26:49 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261013_nf4_evalcf6.json` |
| 268 | `distill_v2_scale71_arm/s20261013` | 288 | `<缺>` | 256 | 2026-10-13T22:37:16 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261013_nf4_evalcf7.json` |
| 263 | `distill_v2_scale71_arm/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T22:48:06 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261014_nf4_evalcf5.json` |
| 265 | `distill_v2_scale71_arm/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T22:58:40 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261014_nf4_evalcf6.json` |
| 270 | `distill_v2_scale71_arm/s20261014` | 288 | `<缺>` | 256 | 2026-10-13T23:09:26 | `logs/tmp/_mc4/distill_v2_scale71_arm_nf4_3b/s20261014_nf4_evalcf7.json` |
| 279 | `distill_v2_scale71_arm_7b/s20261012` | 288 | `<缺>` | 256 | 2026-10-14T05:48:28 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261012_evalcf5.json` |
| 279 | `distill_v2_scale71_arm_7b/s20261012` | 288 | `<缺>` | 256 | 2026-10-14T05:57:31 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261012_evalcf6.json` |
| 278 | `distill_v2_scale71_arm_7b/s20261012` | 288 | `<缺>` | 256 | 2026-10-14T06:06:40 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261012_evalcf7.json` |
| 276 | `distill_v2_scale71_arm_7b/s20261013` | 288 | `<缺>` | 256 | 2026-10-14T06:16:10 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261013_evalcf5.json` |
| 276 | `distill_v2_scale71_arm_7b/s20261013` | 288 | `<缺>` | 256 | 2026-10-14T06:25:08 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261013_evalcf6.json` |
| 280 | `distill_v2_scale71_arm_7b/s20261013` | 288 | `<缺>` | 256 | 2026-10-14T06:34:14 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261013_evalcf7.json` |
| 281 | `distill_v2_scale71_arm_7b/s20261014` | 288 | `<缺>` | 256 | 2026-10-14T06:43:43 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261014_evalcf5.json` |
| 280 | `distill_v2_scale71_arm_7b/s20261014` | 288 | `<缺>` | 256 | 2026-10-14T06:52:44 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261014_evalcf6.json` |
| 279 | `distill_v2_scale71_arm_7b/s20261014` | 288 | `<缺>` | 256 | 2026-10-14T07:01:51 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261014_evalcf7.json` |
| 283 | `distill_v2_scale71_arm_7b_dcell/s20261011` | 288 | `<缺>` | 256 | 2026-10-14T17:50:02 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261011_evalcf5.json` |
| 282 | `distill_v2_scale71_arm_7b_dcell/s20261011` | 288 | `<缺>` | 256 | 2026-10-14T18:01:12 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261011_evalcf6.json` |
| 280 | `distill_v2_scale71_arm_7b_dcell/s20261011` | 288 | `<缺>` | 256 | 2026-10-14T18:10:54 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261011_evalcf7.json` |
| 279 | `distill_v2_scale71_arm_7b_dcell/s20261012` | 288 | `<缺>` | 256 | 2026-10-14T18:21:36 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261012_evalcf5.json` |
| 278 | `distill_v2_scale71_arm_7b_dcell/s20261012` | 288 | `<缺>` | 256 | 2026-10-14T18:31:19 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261012_evalcf6.json` |
| 282 | `distill_v2_scale71_arm_7b_dcell/s20261012` | 288 | `<缺>` | 256 | 2026-10-14T18:42:31 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261012_evalcf7.json` |
| 273 | `distill_v2_scale71_arm_7b_dcell/s20261013` | 288 | `<缺>` | 256 | 2026-10-14T18:52:52 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261013_evalcf5.json` |
| 273 | `distill_v2_scale71_arm_7b_dcell/s20261013` | 288 | `<缺>` | 256 | 2026-10-14T19:03:08 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261013_evalcf6.json` |
| 279 | `distill_v2_scale71_arm_7b_dcell/s20261013` | 288 | `<缺>` | 256 | 2026-10-14T19:12:50 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261013_evalcf7.json` |
| 280 | `distill_v2_scale71_arm_7b_dcell/s20261014` | 288 | `<缺>` | 256 | 2026-10-14T19:23:10 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261014_evalcf5.json` |
| 280 | `distill_v2_scale71_arm_7b_dcell/s20261014` | 288 | `<缺>` | 256 | 2026-10-14T19:32:38 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261014_evalcf6.json` |
| 281 | `distill_v2_scale71_arm_7b_dcell/s20261014` | 288 | `<缺>` | 256 | 2026-10-14T19:42:05 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_dcell/s20261014_evalcf7.json` |
| 282 | `distill_v2_scale71_arm_7b_s15_18/s20261015` | 288 | `<缺>` | 256 | 2026-10-15T08:15:13 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261015_evalcf5.json` |
| 281 | `distill_v2_scale71_arm_7b_s15_18/s20261015` | 288 | `<缺>` | 256 | 2026-10-15T08:24:05 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261015_evalcf6.json` |
| 284 | `distill_v2_scale71_arm_7b_s15_18/s20261015` | 288 | `<缺>` | 256 | 2026-10-15T08:33:09 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261015_evalcf7.json` |
| 279 | `distill_v2_scale71_arm_7b_s15_18/s20261016` | 288 | `<缺>` | 256 | 2026-10-15T08:42:30 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261016_evalcf5.json` |
| 278 | `distill_v2_scale71_arm_7b_s15_18/s20261016` | 288 | `<缺>` | 256 | 2026-10-15T08:51:25 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261016_evalcf6.json` |
| 281 | `distill_v2_scale71_arm_7b_s15_18/s20261016` | 288 | `<缺>` | 256 | 2026-10-15T09:00:25 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261016_evalcf7.json` |
| 281 | `distill_v2_scale71_arm_7b_s15_18/s20261017` | 288 | `<缺>` | 256 | 2026-10-15T09:09:51 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261017_evalcf5.json` |
| 280 | `distill_v2_scale71_arm_7b_s15_18/s20261017` | 288 | `<缺>` | 256 | 2026-10-15T09:18:46 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261017_evalcf6.json` |
| 279 | `distill_v2_scale71_arm_7b_s15_18/s20261017` | 288 | `<缺>` | 256 | 2026-10-15T09:28:01 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261017_evalcf7.json` |
| 282 | `distill_v2_scale71_arm_7b_s15_18/s20261018` | 288 | `<缺>` | 256 | 2026-10-15T09:37:59 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261018_evalcf5.json` |
| 281 | `distill_v2_scale71_arm_7b_s15_18/s20261018` | 288 | `<缺>` | 256 | 2026-10-15T09:47:36 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261018_evalcf6.json` |
| 282 | `distill_v2_scale71_arm_7b_s15_18/s20261018` | 288 | `<缺>` | 256 | 2026-10-15T09:57:24 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261018_evalcf7.json` |
| 280 | `distill_v2_scale71_arm_7b_s15_18/s20261019` | 288 | `<缺>` | 256 | 2026-10-15T10:07:32 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261019_evalcf5.json` |
| 279 | `distill_v2_scale71_arm_7b_s15_18/s20261019` | 288 | `<缺>` | 256 | 2026-10-15T10:17:12 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261019_evalcf6.json` |
| 282 | `distill_v2_scale71_arm_7b_s15_18/s20261019` | 288 | `<缺>` | 256 | 2026-10-15T10:27:07 | `logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261019_evalcf7.json` |
| 274 | `distill_v2_magnet_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-16T05:20:47 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf5_distill_v2_magnet_arm_7b.json` |
| 276 | `distill_v2_magnet_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-16T05:30:26 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf6_distill_v2_magnet_arm_7b.json` |
| 277 | `distill_v2_magnet_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-16T05:40:12 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf7_distill_v2_magnet_arm_7b.json` |
| 272 | `distill_v2_magnet_arm_7b/s20261016` | 288 | `<缺>` | 256 | 2026-10-16T05:49:49 | `logs/tmp/_mc4/_ruler_runs/s20261016_cf5_distill_v2_magnet_arm_7b.json` |
| 275 | `distill_v2_magnet_arm_7b/s20261016` | 288 | `<缺>` | 256 | 2026-10-16T05:59:28 | `logs/tmp/_mc4/_ruler_runs/s20261016_cf6_distill_v2_magnet_arm_7b.json` |
| 274 | `distill_v2_magnet_arm_7b/s20261016` | 288 | `<缺>` | 256 | 2026-10-16T06:09:13 | `logs/tmp/_mc4/_ruler_runs/s20261016_cf7_distill_v2_magnet_arm_7b.json` |
| 270 | `distill_v2_magnet_arm_7b/s20261017` | 288 | `<缺>` | 256 | 2026-10-16T06:18:45 | `logs/tmp/_mc4/_ruler_runs/s20261017_cf5_distill_v2_magnet_arm_7b.json` |
| 272 | `distill_v2_magnet_arm_7b/s20261017` | 288 | `<缺>` | 256 | 2026-10-16T06:28:19 | `logs/tmp/_mc4/_ruler_runs/s20261017_cf6_distill_v2_magnet_arm_7b.json` |
| 279 | `distill_v2_magnet_arm_7b/s20261017` | 288 | `<缺>` | 256 | 2026-10-16T06:38:09 | `logs/tmp/_mc4/_ruler_runs/s20261017_cf7_distill_v2_magnet_arm_7b.json` |
| 278 | `distill_v2_magnet_arm_7b/s20261018` | 288 | `<缺>` | 256 | 2026-10-16T06:47:43 | `logs/tmp/_mc4/_ruler_runs/s20261018_cf5_distill_v2_magnet_arm_7b.json` |
| 277 | `distill_v2_magnet_arm_7b/s20261018` | 288 | `<缺>` | 256 | 2026-10-16T06:57:27 | `logs/tmp/_mc4/_ruler_runs/s20261018_cf6_distill_v2_magnet_arm_7b.json` |
| 275 | `distill_v2_magnet_arm_7b/s20261018` | 288 | `<缺>` | 256 | 2026-10-16T07:07:20 | `logs/tmp/_mc4/_ruler_runs/s20261018_cf7_distill_v2_magnet_arm_7b.json` |
| 275 | `distill_v2_magnet_arm_7b/s20261019` | 288 | `<缺>` | 256 | 2026-10-16T07:17:21 | `logs/tmp/_mc4/_ruler_runs/s20261019_cf5_distill_v2_magnet_arm_7b.json` |
| 277 | `distill_v2_magnet_arm_7b/s20261019` | 288 | `<缺>` | 256 | 2026-10-16T07:27:27 | `logs/tmp/_mc4/_ruler_runs/s20261019_cf6_distill_v2_magnet_arm_7b.json` |
| 280 | `distill_v2_magnet_arm_7b/s20261019` | 288 | `<缺>` | 256 | 2026-10-16T07:37:26 | `logs/tmp/_mc4/_ruler_runs/s20261019_cf7_distill_v2_magnet_arm_7b.json` |
| 273 | `distill_v2_magnet_v2_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-17T04:01:03 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf5_distill_v2_magnet_v2_arm_7b.json` |
| 272 | `distill_v2_magnet_v2_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-17T04:10:45 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf6_distill_v2_magnet_v2_arm_7b.json` |
| 271 | `distill_v2_magnet_v2_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-17T04:20:25 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf7_distill_v2_magnet_v2_arm_7b.json` |
| 274 | `distill_v2_magnet_v2_arm_7b/s20261016` | 288 | `<缺>` | 256 | 2026-10-17T04:30:02 | `logs/tmp/_mc4/_ruler_runs/s20261016_cf5_distill_v2_magnet_v2_arm_7b.json` |
| 275 | `distill_v2_magnet_v2_arm_7b/s20261016` | 288 | `<缺>` | 256 | 2026-10-17T04:39:41 | `logs/tmp/_mc4/_ruler_runs/s20261016_cf6_distill_v2_magnet_v2_arm_7b.json` |
| 278 | `distill_v2_magnet_v2_arm_7b/s20261016` | 288 | `<缺>` | 256 | 2026-10-17T04:49:33 | `logs/tmp/_mc4/_ruler_runs/s20261016_cf7_distill_v2_magnet_v2_arm_7b.json` |
| 272 | `distill_v2_magnet_v2_arm_7b/s20261017` | 288 | `<缺>` | 256 | 2026-10-17T04:59:09 | `logs/tmp/_mc4/_ruler_runs/s20261017_cf5_distill_v2_magnet_v2_arm_7b.json` |
| 269 | `distill_v2_magnet_v2_arm_7b/s20261017` | 288 | `<缺>` | 256 | 2026-10-17T05:08:55 | `logs/tmp/_mc4/_ruler_runs/s20261017_cf6_distill_v2_magnet_v2_arm_7b.json` |
| 273 | `distill_v2_magnet_v2_arm_7b/s20261017` | 288 | `<缺>` | 256 | 2026-10-17T05:18:40 | `logs/tmp/_mc4/_ruler_runs/s20261017_cf7_distill_v2_magnet_v2_arm_7b.json` |
| 266 | `distill_v2_magnet_v2_arm_7b/s20261018` | 288 | `<缺>` | 256 | 2026-10-17T05:28:24 | `logs/tmp/_mc4/_ruler_runs/s20261018_cf5_distill_v2_magnet_v2_arm_7b.json` |
| 267 | `distill_v2_magnet_v2_arm_7b/s20261018` | 288 | `<缺>` | 256 | 2026-10-17T05:38:10 | `logs/tmp/_mc4/_ruler_runs/s20261018_cf6_distill_v2_magnet_v2_arm_7b.json` |
| 267 | `distill_v2_magnet_v2_arm_7b/s20261018` | 288 | `<缺>` | 256 | 2026-10-17T05:48:03 | `logs/tmp/_mc4/_ruler_runs/s20261018_cf7_distill_v2_magnet_v2_arm_7b.json` |
| 272 | `distill_v2_magnet_v2_arm_7b/s20261019` | 288 | `<缺>` | 256 | 2026-10-17T05:57:45 | `logs/tmp/_mc4/_ruler_runs/s20261019_cf5_distill_v2_magnet_v2_arm_7b.json` |
| 271 | `distill_v2_magnet_v2_arm_7b/s20261019` | 288 | `<缺>` | 256 | 2026-10-17T06:07:25 | `logs/tmp/_mc4/_ruler_runs/s20261019_cf6_distill_v2_magnet_v2_arm_7b.json` |
| 274 | `distill_v2_magnet_v2_arm_7b/s20261019` | 288 | `<缺>` | 256 | 2026-10-17T06:17:21 | `logs/tmp/_mc4/_ruler_runs/s20261019_cf7_distill_v2_magnet_v2_arm_7b.json` |
| 276 | `distill_v2_magnet_v3_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-17T15:17:55 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf5_distill_v2_magnet_v3_arm_7b.json` |
| 279 | `distill_v2_magnet_v3_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-17T15:27:40 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf6_distill_v2_magnet_v3_arm_7b.json` |
| 276 | `distill_v2_magnet_v3_arm_7b/s20261015` | 288 | `<缺>` | 256 | 2026-10-17T15:39:18 | `logs/tmp/_mc4/_ruler_runs/s20261015_cf7_distill_v2_magnet_v3_arm_7b.json` |
| 300 | `arm1/s20261026` | 300 | `<缺>` | 512 | 2026-10-26T16:14:06 | `logs/tmp/_mc4/_stock_runs/s20261026_dose_arm1.json` |
| 300 | `arm2/s20261026` | 300 | `<缺>` | 512 | 2026-10-26T16:19:57 | `logs/tmp/_mc4/_stock_runs/s20261026_dose_arm2.json` |
| 0 | `arm1/s20261026` | 300 | `<缺>` | 512 | 2026-10-26T16:23:00 | `logs/tmp/_mc4/_stock_runs/s20261026_dosebase_BASE_nf4.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261015` | 304 | `<缺>` | 256 | 2026-10-17T03:06:47 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261015` | 304 | `<缺>` | 256 | 2026-10-17T03:06:47 | `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261015` | 304 | `<缺>` | 256 | 2026-10-17T03:06:47 | `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261015` | 304 | `<缺>` | 256 | 2026-10-17T03:06:47 | `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 280 | `distill_v2_magnet_v2_arm_7b/s20261016` | 304 | `<缺>` | 256 | 2026-10-17T03:17:52 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 280 | `distill_v2_magnet_v2_arm_7b/s20261016` | 304 | `<缺>` | 256 | 2026-10-17T03:17:52 | `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 280 | `distill_v2_magnet_v2_arm_7b/s20261016` | 304 | `<缺>` | 256 | 2026-10-17T03:17:52 | `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 280 | `distill_v2_magnet_v2_arm_7b/s20261016` | 304 | `<缺>` | 256 | 2026-10-17T03:17:52 | `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261016_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 290 | `distill_v2_magnet_v2_arm_7b/s20261017` | 304 | `<缺>` | 256 | 2026-10-17T03:28:50 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 290 | `distill_v2_magnet_v2_arm_7b/s20261017` | 304 | `<缺>` | 256 | 2026-10-17T03:28:50 | `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 290 | `distill_v2_magnet_v2_arm_7b/s20261017` | 304 | `<缺>` | 256 | 2026-10-17T03:28:50 | `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 290 | `distill_v2_magnet_v2_arm_7b/s20261017` | 304 | `<缺>` | 256 | 2026-10-17T03:28:50 | `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261017_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261018` | 304 | `<缺>` | 256 | 2026-10-17T03:40:13 | `logs/tmp/_mc4/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261018` | 304 | `<缺>` | 256 | 2026-10-17T03:40:13 | `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261018` | 304 | `<缺>` | 256 | 2026-10-17T03:40:13 | `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 279 | `distill_v2_magnet_v2_arm_7b/s20261018` | 304 | `<缺>` | 256 | 2026-10-17T03:40:13 | `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261018_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 292 | `distill_v2_magnet_v2_arm_7b/s20261019` | 304 | `<缺>` | 256 | 2026-10-17T03:51:26 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 292 | `distill_v2_magnet_v2_arm_7b/s20261019` | 304 | `<缺>` | 256 | 2026-10-17T03:51:26 | `logs/tmp/_mc4/_negctl_alias_read3/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 292 | `distill_v2_magnet_v2_arm_7b/s20261019` | 304 | `<缺>` | 256 | 2026-10-17T03:51:26 | `logs/tmp/_mc4/_negctl_alias_read2/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 292 | `distill_v2_magnet_v2_arm_7b/s20261019` | 304 | `<缺>` | 256 | 2026-10-17T03:51:26 | `logs/tmp/_mc4/_negctl_alias_read/_ruler_runs/s20261019_ruler2_distill_v2_magnet_v2_arm_7b.json` |
| 196 | `distill_v2_scale71_arm_7b_s15_18/s20261015` | 304 | `<缺>` | 256 | 2026-10-17T06:28:33 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler2_distill_v2_scale71_arm_7b_s15_18.json` |
| 207 | `distill_v2_scale71_arm_7b_s15_18/s20261016` | 304 | `<缺>` | 256 | 2026-10-17T06:39:57 | `logs/tmp/_mc4/_ruler_runs/s20261016_ruler2_distill_v2_scale71_arm_7b_s15_18.json` |
| 207 | `distill_v2_scale71_arm_7b_s15_18/s20261017` | 304 | `<缺>` | 256 | 2026-10-17T06:51:04 | `logs/tmp/_mc4/_ruler_runs/s20261017_ruler2_distill_v2_scale71_arm_7b_s15_18.json` |
| 216 | `distill_v2_scale71_arm_7b_s15_18/s20261018` | 304 | `<缺>` | 256 | 2026-10-17T07:02:16 | `logs/tmp/_mc4/_ruler_runs/s20261018_ruler2_distill_v2_scale71_arm_7b_s15_18.json` |
| 196 | `distill_v2_scale71_arm_7b_s15_18/s20261019` | 304 | `<缺>` | 256 | 2026-10-17T07:13:39 | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler2_distill_v2_scale71_arm_7b_s15_18.json` |
| 186 | `none_unused` | 304 | `<缺>` | 256 | 2026-10-17T07:21:48 | `logs/tmp/_mc4/_ruler_runs/base_ruler2.json` |
| 281 | `distill_v2_magnet_v3_arm_7b/s20261015` | 304 | `<缺>` | 256 | 2026-10-17T15:08:17 | `logs/tmp/_mc4/_ruler_runs/s20261015_ruler2_distill_v2_magnet_v3_arm_7b.json` |
| 274 | `arms_l0_rat/s20261019` | 390 | `<缺>` | 256 | 2026-10-20T11:01:43 | `logs/tmp/_mc4/_ruler_runs/s20261019_v3exam_arms_L0_rat.json` |
| 293 | `distill_v2_magnet_arm_7b/s20261020` | 390 | `<缺>` | 256 | 2026-10-20T11:36:05 | `logs/tmp/_mc4/_ruler_runs/s20261020_v3exam_arm-B_nf4.json` |
| 271 | `arms_l0_rat_nodist/s20261019` | 390 | `<缺>` | 256 | 2026-10-20T11:53:32 | `logs/tmp/_mc4/_ruler_runs/s20261019_v3exam_arms_L0_rat_nodist.json` |
| 273 | `arms_l0_rat_s2/s20261020` | 390 | `<缺>` | 256 | 2026-10-20T12:15:54 | `logs/tmp/_mc4/_ruler_runs/s20261020_v3exam_arms_L0_rat_s2.json` |
| 304 | `arms_l0/s20261019` | 390 | `<缺>` | 256 | 2026-10-20T12:44:16 | `logs/tmp/_mc4/_ruler_runs/s20261019_v3exam_arms_L0.json` |
| 307 | `arms_l0/s20261015` | 390 | `<缺>` | 256 | 2026-10-20T13:12:52 | `logs/tmp/_mc4/_ruler_runs/s20261015_v3exam_arms_L0.json` |
| 884 | `distill_v2_magnet_v2_arm_7b/s20261019` | 1095 | `f01ea4437f9e` | 4096 | 2026-10-26T19:46:39 | `logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json` |
| 479 | `distill_v2_magnet_v2_arm_7b/s20261019` | 1095 | `f01ea4437f9e` | 4096 | 2026-10-26T20:16:22 | `logs/holdout/tc1095_run_20261026/s20261019_tc1095_base_BASE_nf4.json` |
| 884 | `arms_aa_20261026/s20261019` | 1095 | `<缺>` | 4096 | 2026-10-27T02:49:07 | `logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_aa_20261026.json` |
| 884 | `arms_aa_20261026/s20261019` | 1095 | `<缺>` | 4096 | 2026-10-27T02:49:07 | `logs/tmp/_mc4/_fedtarget_preflight_20261027/arm_drop1.json` |
| 884 | `arms_aa_20261026/s20261019` | 1095 | `000000000000` | 4096 | 2026-10-27T02:49:07 | `logs/tmp/_mc4/_fedtarget_preflight_20261027/arm_fakesha.json` |
| 884 | `arms_aa_20261026/s20261019` | 1095 | `<缺>` | 4096 | 2026-10-27T02:49:07 | `logs/tmp/_mc4/_fedtarget_preflight_20261027/arm_swap1.json` |
| 884 | `arms_aa_20261026/s20261019` | 1095 | `<缺>` | 4096 | 2026-10-27T02:49:07 | `logs/tmp/_mc4/_readout_dryrun_20261027/s20261019_tc1095_arms_v3_20261026.json` |
| 941 | `arms_v3_20261026/s20261019` | 1095 | `<缺>` | 4096 | 2026-10-27T06:57:05 | `logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_v3_20261026.json` |
| 1015 | `arms_v5_20261026/s20261019` | 1095 | `<缺>` | 4096 | 2026-10-27T12:11:51 | `logs/tmp/_mc4/evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json` |
| 1353 | `n1/s20261023` | 1902 | `<缺>` | 4096 | 2026-10-26T15:02:45 | `logs/tmp/_mc4/_stock_runs/s20261023_full1902_N1.json` |

---

## 8. v5 实验记录（`/goal` §八.1 · 全部字段从盘上产物读出）

| 字段 | 值 |
|---|---|
| 假设 | 在 A 轴（细分行业名 → 申万一级）上补足剂量、且尺子用 `exec_check` 白名单堵住「照抄口语名」，7B 学生能在冻结的 K=906 上超过 DeepSeek-Flash |
| 数据版本 | `logs/tmp/_mc4/magnet_corpus_v5_axes_20261026` · tasks.jsonl sha256 `68752dfbed4ee200…` |
| 超参 | r=16 α=32 dropout=0.05 seq=1024 lr=0.0001 ep=3 ga=16 warmup=0.03 · batch 1 |
| 基座 / 量化 | `Qwen2.5-7B-Instruct` @ `a09a35458c70` · 4bit NF4 double_quant, compute_dtype=bfloat16 |
| 语料 / 步数 | n_train **1212** · opt_steps **227** · dropped_oversize [] |
| 结束 / 写入者 | `2026-10-27T11:22:20` · `scripts/mc4_qlora_train.py` |
| 种子 | 20261019（臂目录 `arms_v5_20261026/s20261019`） |
| 命令 | `logs/tmp/_mc4/v5_experiment_20261026/chain_v5.log` 逐行记录；读数四件 = `logs/tmp/_mc4/_readout_v5_20261027.py` |

**判决**：格 **B** —— 确认性达标（p<0.025）⇒ 第一次达标：写台账+快照+goal-10sections §九；v5 照常（作二次确认+轴分解）。⛔ 宣布「全面超越老师」—— 只对 K 层 906 题、冻结老师读数成立（R5/R6）

**对照读数（件内已存）**：n_K **906** · 学生 K 对 **850** · 老师 K 对 **783** · 底模 K 对 **744**

**主指标（§37.1，K=906，单侧精确 McNemar）**：学生 **850** / 老师 **783** · b=114 c=47 · 净 **+67** · **p = 6.589297e-08**

⚠ 件里的 `p_arm_gt_base` / `p_student_gt_teacher` 存成 **0.0**，那是显示/取整，⛔ 不是真值；精确值按上面这条（整数组合数与对数域递推两条独立通路复核，相对差 5.7e-14）。

**污染审计（名字级 · 两把镜：槽位 + 行业训练行正文）**

| 组 | 题 | 学生 | 老师 | b | c | p(单侧) |
|---|---:|---:|---:|---:|---:|---:|
| A2_名字在行业训练行正文里 | 18 | 18 | 16 | 2 | 0 | 2.50e-01 |
| A_槽对在训练槽位里 | 237 | 226 | 168 | 68 | 10 | 4.85e-12 |
| B_真留出(名字从未出现在行业训练行) | 249 | 248 | 229 | 19 | 0 | 1.91e-06 |
| D_无行业槽 | 402 | 358 | 370 | 25 | 37 | 9.51e-01 |
| 合计 | 906 | 850 | 783 | 114 | 47 | 6.59e-08 |

⚠ A 组的名字逐字在训练里 ⇒ ⛔ 不能当泛化证据；只有 B 组（名字从未出现在行业训练行）支持泛化。D 组（无行业槽）学生**落后**。实体数（题级 p 会把同一实体的 N 种措辞当独立样本）见 JSON 的 `_entities`。

**v3 污染审计（同一支脚本；12:2x 补跑，闭合第 6 节缺口 3）** —— 语料 `magnet_corpus_v3_contract_20261026`（(industry,sw) 槽对 102 个 · 行业训练行 280 条）

| 组 | 题 | 学生 | 老师 | 净 | 实体数 |
|---|---:|---:|---:|---:|---:|
| A2_名字在行业训练行正文里 | 49 | 44 | 40 | +4 | 4 |
| A_槽对在训练槽位里 | 61 | 60 | 34 | +26 | 15 |
| B_真留出(名字从未出现在行业训练行) | 394 | 358 | 339 | +19 | 30 |
| D_无行业槽 | 402 | 328 | 370 | -42 | —（本组无行业槽） |
| 合计 | 906 | 790 | 783 | +7 | —（本组无行业槽） |

⭐ **可跨臂比的那一格**：D（无行业槽）的成员由**评测题自身**决定，与语料无关 ⇒ 两臂是**同一批 402 题**。v3 学生 328 → v5 学生 358（**+30**），老师两臂都是 370。

⚠ ⛔ **A/A2/B 三组不许跨臂比**：它们的分组依赖各自语料的槽位，v3 与 v5 的成员不同（v3 A 61 题 / v5 A 237 题）。⚠ 这也说明 **v5 语料把评测名字空间的覆盖从 110/906 提到 255/906** —— 增益的来源就在这里，⛔ 不是「模型学会了泛化」。

**回归对照（vs A/A 底模，n=1095）**：双双对 871 · 增益 144 · 回归 13 · 双双错 67 ⇒ 净 **+131**

回归按机械类：C 工具名错 1 · D 缺必填 2 · E1 值不在接受集 6 · E2 单值错 2 · F 白名单外 2

**部署决定**：**观察池 + 条件触发**，⛔ 不升生产。
理由（三条，缺一条都不足以放行）：① 增益 63/67 集中在带 `exec_check` 的那 400 题；② 无行业槽的 402 题学生净 **−12**（`ex4_s7_tool` −6 · `pr4b_q5_conflict` −5 · `pr4b_q6_name2code` −4）；③ 成本与延迟只量到评测侧（v5 评测 48.5 分钟 / 1095 题 ≈ 2.66 s·题，本地零 API 费；老师 896.4 s / 3285 次调用 ≈ 0.27 s·次、需 3 票）—— 生产侧延迟未量。

**下一轮补救靶**（按族，数见本表 D 组）：`ex4_s7_tool` / `pr4*_conflict` / `pr4b_q6_name2code`。⚠ `pr4_p3_name2code` 老师 **0%**（学生 85%，+17）—— 先查尺子/老师侧，⛔ 别记成能力差。

---

## 9. v5 亏损面逐族（D 组 = 评测题自身没有行业槽的 402 题）

> ⚠ **为什么只切 D 组**：A/A2/B 三组的分组依赖**各自语料的槽位**（v3 教了 110/906 个名字、v5 教了 255/906）⇒ 跨臂不可比；**D 组只由评测题自身决定**，两臂是同一批 402 题，可跨臂比。

| 族 | 题 | 学生 | 老师 | 净 | b | c | p(单侧) | 老师% | v3 净 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ex4_s7_tool | 48 | 40 | 46 | -6 | 2 | 8 | 9.89e-01 | 96% | -17 |
| pr4b_q5_conflict | 20 | 14 | 19 | -5 | 1 | 6 | 9.92e-01 | 95% | -5 |
| pr4b_q6_name2code | 20 | 16 | 20 | -4 | 0 | 4 | 1.00e+00 | 100% | -6 |
| pr4c_a7_conflict | 20 | 16 | 19 | -3 | 1 | 4 | 9.69e-01 | 95% | -4 |
| F1a_行业三件套 | 15 | 13 | 14 | -1 | 0 | 1 | 1.00e+00 | 93% | -1 |
| pr4_p5_conflict | 20 | 14 | 15 | -1 | 2 | 3 | 8.12e-01 | 75% | -3 |
| F2_问财碰撞 | 12 | 11 | 11 | +0 | 1 | 1 | 7.50e-01 | 92% | -1 |
| t_ctrl | 12 | 12 | 12 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| t_iwpick | 11 | 10 | 10 | +0 | 1 | 1 | 7.50e-01 | 91% | +0 |
| t_related | 10 | 10 | 10 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| t_stock_ind | 10 | 10 | 10 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| tmpl_A_corpus | 16 | 16 | 16 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| tmpl_B_v1 | 16 | 16 | 16 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| tmpl_C_query | 16 | 16 | 16 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| tmpl_D_days | 16 | 16 | 16 | +0 | 0 | 0 | 1.00e+00 | 100% | +0 |
| pr4_p3_name2code | 20 | 17 | 0 | +17 | 17 | 0 | 7.63e-06 | 0% | +4 |
| **合计** | **402** | **358** | **370** | **-12** | 25 | 37 | 9.51e-01 | 92% | — |

⚠ 只列 n≥10 的族（共 16 个）；另有 51 个小族合计 -9（单族最大 n=9）。

### 9.1 配对轴 `NAME2CODE`：同一批实体，题面只差一句「`symbol` 必须传 6 位代码」

| 版本 | 题 | 学生 v5 | 老师 | 学生 v3 |
|---|---:|---:|---:|---:|
| `pr4_p3`（**没有**那句契约） | 20 | 17 | 0 | 4 |
| `pr4b_q6`（**有**那句契约） | 20 | 16 | 20 | 14 |

⭐ **这张表说明的不是能力差，是「老师要不要被告诉」**：老师的读数从 **0% → 100%** 只因为题面多了一句契约；学生两版几乎持平。⇒ ⛔ 不许把 `pr4_p3` 上学生 +17 记成「学生会、老师不会」。
⇒ **D 组剔除 `pr4_p3` 之后是 -29**（382 题），不是表面上的 -12。

### 9.2 失败原因普查（K=906 域内，按评分器自己的 `why` 分类）

| 原因 | 学生 v5 错 | 老师 错 |
|---|---:|---:|
| 白名单/不可执行 | 4 | 71 |
| 值错 | 20 | 32 |
| 参数不匹配 | 8 | 20 |
| 缺参数 | 18 | 0 |
| 其他 | 6 | 0 |
| **合计** | **56** | **123** |

⚠ 老师的错集中在 **白名单/不可执行** —— 那是 A 轴（细分名 → 申万一级）的口径，学生的增益正是从这里来的（§8）。

### 9.3 「缺必填参数」逐条复核（默认值取自工具自己的签名，⛔ 不取我的猜测）

| 判 | 条数 |
|---|---:|
| 真失败（默认值 ≠ 金标，或参数本身必填） | 18 |
| ⚠ **假阴性**（默认值 == 金标 ⇒ 按已立规矩应判对） | 0 |
| 合计「缺必填参数」 | 18 |

⚠ **词面缺陷（不是评分缺陷）**：`18` 条里 `days` / `limit` 这类参数在真签名里**是有默认值的**，所以「缺必填参数」这句话本身是错的措辞 —— 但**判决仍然对**（默认值 ['20', '60', '7'] ≠ 金标）。⇒ 建议把评分器的文案改成「省略了请求里明确要求的取值（默认 X ≠ 期望 Y）」，⛔ 别改判决。

---

## 10. R+1.A · 第二能力面（金融文本结构化抽取）

> 预注册：`docs/mc4-round-next-prereg-20261027.md` §1（先写后跑）。
> 口径与勘误：`logs/tmp/_mc4/extract_face_20261027/EXTRACT_SCORER_DECISION_20261027.md`。
> ⛔ 本节数字**不改手写**；重跑 `python -X utf8 scripts/_mc4_ledger_20261027.py --write`。

| 冻结件 | sha256（**LF 文本口径**，与训练器 `_sha` 同） |
|---|---|
| `EXTRACT_SCHEMA_FROZEN_20261027.json` | `3e35710188e328c7c6bdd9193d1f344c5565b07557403a424c98bde3de7b2cd8` |
| `tasks_extract_20261027.jsonl` | `32a89ecac11ea4e68cb6fdf1cb1fe7ed8cdbaca1d2bb1192940b2c2e75866a9b` |
| `EXTRACT_SCORER_DECISION_20261027.md` | `ad78a38be544d47f4583ec5c684b22f534b5a5e611d18c399595477604ea67f1` |

⚠ 口径说明：三个文件盘上都是 CRLF；按**字节**算与任何 LF 口径都对不上。
  §6.1 已记过这条假警报 ⇒ 本节统一按 **LF 文本**算，⛔ 不与字节哈希混用。

⚠ **尺口径**：两臂都读 `_RESCORED_v2`（`score_v2`，快照 sha256 `2265a34e…`）。
  未重判的 `*_v2_20261027.json` 的 `_scorer` 是**尺 v1**，同题给老师 **210**，⛔ 两个数不可混用、也不可相减。

### 10.1 判决（冻结判据：逐字段全对 all-7）

| 量 | 值 |
|---|---:|
| 题数 | 379 |
| 实体（文档证券代码） | 196 |
| 学生通过 | 39 (10.3%) |
| 老师通过（3 票多数） | 209 (55.1%) |
| 学生赢 b / 老师赢 c / 净 | 1 / 171 / **-170** |
| 题级 单侧精确 McNemar p | **1** |
| 实体级 符号检验 p（不一致 111 个） | 1 |
| 敏感性：删 3 条瑕疵后（376 题）净差 / p | -170 / 1 |

⚠ **两个 p 一起报**：题级受伪重复撑大（379 题只来自 196 个实体），实体级更保守。

⛔ **OOM 31/379 = 8.2% > 5% ⇒ 上表不作判决**（预注册 §11.3.2；按 §15.2 重跑 OOM 题后重算）。

### 10.2 量具健康（⚠ 与「能力」分开记）

| 项 | 值 | 含义 |
|---|---:|---|
| 老师 空回答 | 16 / 1137 票 | >2% ⇒ 预算仍不足，读数不许当判决 |
| 老师 解析失败（非空但非 JSON） | 1 / 1137 票 | 与空回答**分列** |
| 学生 截断（n_new ≥ 1024） | 0 / 379 题 | >0 ⇒ 按决定件 §12 只重跑这几题 |
| 学生 OOM（`err=oom`，显存 ⛔ 不是能力） | 31 / 379 题 | **>5% ⇒ 本读数不作判决**（预注册 §11.3.2 / §15.2） |

⛔ **OOM 比例 > 5% ⇒ 上面的判决表不作判决**（那是显存，不是学生不会）。按预注册 §15.2 重跑 OOM 题后重算。

### 10.3 污染审计（`scripts/_extract_contamination_20261027.py::measure()`，含负控）

| 镜 | 题级（超集 / 子集） | 值级 distinct |
|---|---:|---:|
| 正文镜（正文前 40 字去空白） | **0 / 379 · 0 / 379** | — |
| 名字镜（金标证券简称） | 4 / 379 · 4 / 379 | 3 / 188 |
| 代码镜（金标证券代码） | 6 / 379 · 6 / 379 | 5 / 189 |

负控（准则 10：先证镜**会红**，否则「0」是恒假）：正文镜 ✅ 命中非恒假 · 名字镜 ✅ 命中非恒假（宁德时代）

语料指纹（LF 文本口径）：**全部一致**

### 10.4 结论与部署决定

- 题级**学生不优于老师**（净 -170）⇒ 进观察池。
- 部署：本面**不进生产**，先作为能力面的第二个数据点留档；
  它的价值是「第二面能否复现 A 轴的超越」—— 单面显著**不构成**全域结论（`/goal` §九.2）。


---

<!-- 手工段：本文件由 `scripts/_mc4_ledger_20261027.py --write` **整份重写**，本段不在生成器里 ⇒ 每次 --write 之后必须从 `logs/tmp/_mc4/ledger_manual_s10.md` 重新追加。 -->
> ⚠ **本节是手工追加的**（生成器 `--write` 会整份重写并把它抹掉）。
> 重放命令：`python -X utf8 - <<'EOF'`（模板见 `logs/tmp/_mc4/ledger_manual_s10.md`）。
> 本节编号原为「§10」，因生成器现在自带 §10（R+1.A）而改号为 **§11**。

## 11. §8 主指标的**复算**与老师口径敏感性 —— 2026-10-27 18:02

⚠ 为什么有这一节：§8/§9 的 `p = 6.589297e-08` 此前在多处文档里被**引用**。按准则 02（转述必须当场复算），本节从两个冻结件**重新配对算一遍**，并补一个 §8 没记的稳健性维度。

**输入（盘上原样，未改动，路径已 `ls` 核过存在）**
- 老师：`logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json`（668,902 B；逐题三票读数，`meta.repeat=3`）
- 学生：`logs/tmp/_mc4/evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json`（`detailed.R_nf4`，贪心 1 次）
- 题集：`logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json`（**906 题，两臂都命中，缺 0**）

**复算结果（单侧精确 McNemar，H1 = 学生 > 老师）**

| 老师口径 | 老师 | 学生 | both | b | c | 净 | p |
|---|---:|---:|---:|---:|---:|---:|---:|
| `raw`（冻结件自述口径 = §8 用的那一个） | 783 | 850 | 736 | 114 | 47 | +67 | **6.589e-08** |
| 三票多数（`ok_votes ≥ 2`） | 783 | 850 | 736 | 114 | 47 | +67 | **6.589e-08** |
| 仅第 1 票 | 774 | 850 | 727 | 123 | 47 | +76 | **2.46e-09** |

⇒ ✅ **与 §8 逐位一致**（`6.589297e-08`）⇒ §8 的主指标**可复现**。
⇒ ✅ **新增证据（§8 未记）**：该结论对老师抽签口径**不敏感** —— 三种口径同向、同量级；换成更严的「仅第 1 票」学生只会更好。⇒ 不存在「靠老师三票里的运气」这条解释。

**覆盖范围（⛔ 不许外推，与 §8 的部署决定一致）**
- ✅ 覆盖：冻结 K906 · 工具调用面 · 工具名+必需参数判据 · 配对检验。
- ⛔ 不覆盖：其它面（抽取面本日实测学生大幅落后；理解/合规/多轮/校准/拒答率尚未建尺）。
- ⛔ 不覆盖：稳健性（§8 已记：增益集中 `exec_check` 族；D 组 402 题净 **−12**，剔除 `pr4_p3` 后 **−29**）。
- ⛔ 不覆盖：成本/延迟的生产侧（§8 已记只量到评测侧）。
⇒ **部署结论不变：观察池 + 条件触发，⛔ 不升生产。**

---

<!-- 手工段：本文件由 `scripts/_mc4_ledger_20261027.py --write` **整份重写**，
本段不在生成器里 ⇒ 每次 --write 之后必须重新追加（模板 `logs/tmp/_mc4/ledger_manual_s12.md`）。 -->

## 12. R+1.B · hard-slot 探针：`n_hard = 3` ⇒ **0 训练臂**（2026-10-27 20:44）

**为什么做**：v6 的设计想用「金标有、模型漏」的题当剂量载体。这个池子必须先**量**出来，
⛔ 不能从别的臂的漏写率推广。

**读数（143 题全跑完 · `_complete=true` · 落盘 `logs/tmp/_mc4/v6_hardslot_20261027.json`）**

| 量 | 值 |
|---|---:|
| 槽位题 | 143 |
| 金标含该参数（`gold_has_slot`） | 124 |
| 学生真写出该参数（`pred_has_slot`） | **121** |
| **`n_hard`** | **3** |
| 截断 / 解析失败 / OOM | 0 / 0 / 0 |

分层：`days` 88 题 hard **0** · `limit` 53 题 hard **3**。

**预注册规则（§7.3）已触发**：`n<96` ⇒ 不执行训练臂、不声称 108 槽位主效应可识别、
只交探针与降级声明。`δ_MDE(3) = 1.98/√3 ≈ 1.14`（原设计 δ0≈0.19）。
⇒ **本轮 `v6a / v6b / v6c_b` 一条都不训**；GPU 线空出。

**归因**：不是模型不行，也不是剂量假设不成立 —— 是**前提的故事**错了。
「漏写可选参」在 `mc4_exam_v3` 上**底模 0/96**、`hard_ruler_v1` 上**纯答案臂 0/29**，
只在**换过提示格式的 `rat` 臂**上高（54/96）⇒ 本节是那条已落盘记忆的**第四个同向测量**
（v5 答案格式臂：3/124 = 2.4%）。

⚠ **覆盖范围**：这 143 道是 **v5 训练分布内**的题 ⇒ 正确读法是「这批题已被学会」，
⛔ 不是「模型在任意题上都会传可选参」；⛔ held-out 漏写率未测。

**三条 hard 里只有 2 条是设计假设的漏写**，第 3 条（`v5d_0159`）是**值塞进自由文本参数**
（`{"query":"…16 只"}` 而 `args.limit` 仍缺）—— 另一种失效形状，⛔ 不许并成一类。

---

## §13 R+2 / 设计 D：预注册的窗口几何**训不动**，已换 120/280/220（2026-10-27 21:48）

**假设**：抽取轴走「滑窗 + 跨窗聚合」：把长公告切成「200 字表头 + 440 字窗（步长 376）」，
逐窗让学生抽 7 字段，再按预注册规则聚合。信息上限已量：`C_A(440)=60.4%`、`C_D=100%`。

**先量到的（⛔ 不是估算）**：`d1_mix` 用真实 tokenizer 逐行量整段对话 ⇒ **窗口行 87%（783/900）超 `seq=1024`**，
而训练器 `encode()` 超长时**从左边砍题面** = 砍掉 **system 段 + 7 条逐字段规则**。
⇒ 那 783 条的训练题面 ≠ 评测题面（评测时规则都在）。⭐ 这是「题面必须逐字节等于 `build_prompt`」
那条规矩在**长度维度**上的同一条要求 —— 它不报错，只会静默地换掉训练分布。

**候选几何实测（60 篇 × 全部窗口，含真实金标答案）**

| 几何 | 窗/篇 | 中位 token | 最长 | ≤1024 |
|---|---:|---:|---:|---:|
| 200/440/376（原预注册） | 9.9 | 1,102 | 1,282 | 2% |
| **120/280/220（采用）** | 16.0 | 948 | 1,169 | 94.5% |
| 100/240/190 | 18.3 | 910 | 1,102 | 98.3% |

**换几何后重算上限**（⛔ 不沿用旧几何的数）：`C_A(120)=35.4%` · **`C_D=379/379=100%`**（平均 16.1 窗/最多 37）。

**改动三处**（都已落盘）：窗口推理/语料/合并三件同步改几何并**在文件名里带几何**
（旧几何产物改名留档，⛔ 不覆盖）；合并件加**长度闸**：>1,024 的窗口行**丢掉不左砍**
⇒ 丢 50/900 = 5.6%，`d1_mix` = **2,062 条**（v5 1,212 + 窗口 850），步数 ≈ **1.70×**。

**旧几何那一跑**：停在 233 窗 / 22 题完整（1 过），⛔ **不作判决**（几何训不动），只记两条**与几何无关**的机制：
① 窗内金额召回 **34.2%**（86 个逐字含金额的窗里只给出 26 个，6 条假阳）；
② 依据语句与金额**同窗耦合**，金额一空两字段一起挂。

**成本**：D0（96 题 × 16.1 窗 ≈ 1,587 窗）≈ **3.0 h**；D1 训练 ≈ 1.70× 步数；D1 评测同 D0。

---

## §14 R+2 / 设计 D：D1 的**实测**成本 9–18 h；必要判据改用同一批 96 题的**配对基线 9/96**（2026-10-27 22:00）

**假设**：设计 D 的对照臂 `D0`（v5 adapter + 滑窗 + 跨窗聚合，零训练）跑完后，按 §13.7 进 D1 训练。

**先量的三件事（⛔ 都不是估算）**

1. **D1 语料过训练器自己的加载器/编码器**（`mc4_qlora_train.py --dry-run`，venv python）：
   `rows=2062`、`len 107/1023`、**`dropped=0`**、遮罩断言全过 ⇒ §13.4 的长度闸在**训练器的口径**下成立。
2. **逐行 token**（调 `load_corpus`+`encode`，⛔ 不自编尺子）：v5 均值 **408.9** / `d1_mix` 均值 **630.4**（1.54×）；
   步数 227 → 386（1.70×）⇒ 算量 **2.62×（下界）～ 4.03×（二次注意力主导的上界）**。
3. **v5 自己的每步耗时（两次独立读数）**：04:00 那次 12,076 s/220 步 = **54.9 s/步**；
   07:00 那次自己的 `_ckpt/STATE.json`：`opt_step=220, elapsed_s=15155.6` = **68.9 s/步**。
   ⚠ 同语料同配置两次差 1.25×（第二次机器上有别的活）⇒ 取区间 55–69，⛔ 不取平均当事实。

⇒ **`D1` ≈ 386 步 × (55–69) × (1.54–2.37) = 32,700–63,000 s = 9.1–17.5 h**（⚠ 推算，不是实测；
   落地后按 RUN 日志第一次出现的 `elapsed` 重算并回填本行）。

**必要判据的口径换了（在 D0 出分之前换的）**：原写「相对 39/379 = 10.3%」，而 D0 只跑 96 题
⇒ 两个分母不配对。已用**同一次抽样的重放**（表达式与 `_r2_window_student_20261027.py:222-224` 逐字相同，
前 6 个 id 做同一性校验）算出**同一批 96 题上的单次全文 = 9/96 = 9.4%**，
逐字段未过：依据语句 56 · 金额 41 · 单位 33 · 公告类型 27 · 简称 24 · 代码 15 · 解析 11 · 关联 5。

**停机规则（写死在预注册 §16.3）**：D0 ≤ 4/96 ⇒ 停 D1（判「滑窗把推理侧打坏」）；≥ 5 ⇒ 进 D1。
⚠ 4 那条线是按「与基线同分布（p≈0.094）」算的：`P(X≤4)=3.5%`、`P(X≤5)=11%` ⇒ 取 5 会误停 11%。

**§二 归因**：本轮没有失败项；但有一处**我自己的旧估算错**——先前说 D1「1.5–3 h」，
实测复算后是 **9–18 h**（准则 02：转述自己的数也要复算）。归因 = **假设错（成本假设）**，已订正。

**风险**：① 10–16 h 的连续跑在这台机器上**已经死过一次**（04:00 那次 06:20 进程消失、
无 manifest）；缓解 = `--ckpt-every 20`（默认）+ `--resume`。② 若该后台任务被内存回收器杀掉，
⛔ 我不自行重启（harness 明令），只报告。

---

## §15 同一批 96 题上的**参照阶梯**（2026-10-27 22:05，D0 尚未出分）

⚠ 全部 96 题 = 预注册 §11.3 那次抽样（`seed=20261019`，前 6 个 id 与 D0 在跑那次的打印逐字相同）。

| 行 | 读数 | 来源（各自落盘件） | 口径 |
|---|---:|---|---|
| **`C_D`** 滑窗并集 oracle | **96/96 = 100.0%** | `_window_ceiling_geo120-280-220.json` 的 `_D_ids` ∩ 96 | 信息上限（oracle，⛔ 不是模型） |
| `C_A` 前 120 字 oracle | 31/96 = 32.3% | 同件的 `_A_ids` | 信息上限（oracle） |
| **老师**（3 票取多数） | **49/96 = 51.0%** | `teacher_extract_votes_v2_RESCORED_v2.json`（`score_v2`） | 模型 |
| **学生 · 单次全文** | **9/96 = 9.4%** | `student_extract_RESCORED_v2.json`（`score_v2`） | 模型（= D0 的配对基线） |
| `D0` 滑窗零样本 | 在飞（50+/1,575 窗） | — | 模型 |

⚠ 两点必须同时说：
1. oracle 那两行**不是模型**：`C_D=100%` 只说明「信息在窗里齐全」，⛔ 不说明任何模型拿得到。
2. 老师在同一批 96 题上 **51.0%**，而全量 379 上是 55.1% ⇒ 这 96 题**略偏难**，
   ⇒ 拿 96 题的读数去对 379 题的 10.3% 会系统性低估，必须跟 **9/96** 比（§16.2）。

---

## §16 D1 语料的**污染审计**（2026-10-27 22:10，⛔ 全部当场重算，不引用脚本自己打印的结论）

判据：评测域 = `EVAL_DOMAIN_PINS_20261027.json` 的 379 条 pin（按 `url` 与 `content_sha256` 两个键都比）。

| 对象 | n | 命中 pin | 备注 |
|---|---:|---:|---|
| 评测域 pin 自身 | 379 | — | 唯一 `url` 378 · 唯一 `sha` 378（⇒ 有 1 对重复件，与「重复件只算一篇」的已知口径一致） |
| 训练快照 `corpus_snapshot.jsonl` | 6,141 | **0** | 窗口语料的**唯一来源** |
| 窗口语料 `win_h120_w280_N900.jsonl` | 900 | **0** | 来自 **300** 篇不同文档（每篇 ≤3 窗） |
| v5 主语料 1,212 行 | 1,212 | 不适用 | ⚠ 它的行**没有 `doc` 字段** ⇒ 按 url/sha 比是**恒 0**（准则 06：这条判据对它恒真）⇒ 改用**内容**判：v5 的 `extract` 158 行是**模板槽位题**（input 中位 **40 字**，最长 57，带 `skeleton_id`/`slots`），⛔ 不是公告正文 ⇒ 结构上不可能是 379 篇公告里的任何一篇 |

⇒ 结论（**可断言的范围**）：`d1_mix` 的 2,062 条里，**没有任何一条来自评测的 379 篇公告**。
⚠ 不可断言的范围：`tool_call`/`classify`/`format` 三类与评测域**在语义上**是否相关（它们是模板题，不存在文档级泄漏问题，
但「训练见过的工具调用形态」当然会在评测里复现 —— 那是能力不是泄漏，与本轴判据无关）。

---

## §17 **稳定性事件**：D0 被内存回收器杀掉（⛔ 不是崩溃）· 139/1,587 窗已落盘 · 原地待授权（2026-10-27 22:0x）

**事实**
- 后台任务 `bdiyfzgep`（D0，`--run --sample 96`）在 **22:02** 被 Claude Code **内存压力回收器**停止：
  原文 = 「stopped because the system is running low on memory … while the session was idle」。
  ⛔ 不是脚本崩溃，也不是模型 OOM —— 日志里**没有** traceback，最后一行停在 `100/1575 窗 · 6.1 s/窗`。
- 落盘保留：`window_D0_geo120-280-220_20261027.jsonl` = **139 窗**（12 断点 + 127 本次）。
- 机器现状（22:03 实测）：GPU **541 MiB / 3%**（那点显存属于 `python -m src.web_server`，PID 5344，
  18:44 起，⛔ 不是我的孤儿）；内存 **5.8 GB 空闲 / 15.7 GB**。
- 按 harness 明文规矩：**不自行重启**，只报告；重启需用户点头。

**恢复成本（实测，⛔ 不是估）**：`--agg-only` 已跑通且**逐字复现**（同参下 0/8、文件同为 13,699 字节）
⇒ 断点续跑从第 139 窗接着走，剩 1,448 窗 × 6.1 s/窗 ≈ **2.5 h**。

**这一段里已完成的可复用动作（不需要 GPU）**
1. `_r2_window_student_20261027.py` 加 `--adapter` 与 `--tag`：D1 评测走同一个脚本、同一种几何，
   ⛔ 不会覆盖 D0 的产物（产物名 = `window_<tag>_<geo>_20261027.*`）。**回归已实测**：默认路径下
   `--agg-only` 的输出与改动前**逐字相同**（同 0/8、同 13,699 字节）。
2. `_r2_d0_rescore_v2_20261027.py` 在 8 题上跑通：v1 与 v2 **同为 0/8**，
   落盘 `pass` 与我复算的 v1 **0 条不一致** ⇒ 尺对齐工具可信。
3. 8 题（**是样本里的前 8 题，⛔ 不是随机 8 题**）的失败面：金额 6 · 依据语句 6 · 单位 5 · 简称 2 ·
   关联 1 · 代码 1 ⇒ 与全文臂的失败面同构（金额/依据语句打头）。

**部署决定**：D0 维持原判据（预注册 §16.3），⛔ 不因为中断就改规则；中断只影响**要不要现在付这 2.5 h**，
不影响任何阈值。**下一切片**：用户点头 ⇒ 重起（或改分块前台跑）；不点头 ⇒ 本轮停在「D0 未完成」，
按 §九.3 记为**未过闸（未测）**，⛔ 不写成「设计 D 不行」。

---

## §18 GPU 队列与**代价对照**（2026-10-27 22:15，⛔ 不改预注册；只把「如果预算不够」的选项与代价写下来）

公式：`步数 = (行数×epoch)//16`（`grad_accum=16`）· 每步 = **(55–69 s) × (1.54–2.37)**
（55/69 = v5 两次独立读数；1.54 = 行均 token 比 630.4/408.9；2.37 = 其平方，二次注意力上界）。

| 臂 | 行 × epoch | 步 | 墙钟 | 它能回答什么 / 不能回答什么 |
|---|---|---:|---:|---|
| **`D1`（预注册）** | 2,062 × 3 | 386 | **9.1–17.5 h** | 主判据 `D1 vs D0` 配对 McNemar；v5 剂量不变（抗遗忘） |
| `D1-lite` | 2,062 × 1 | 128 | **3.0–5.8 h** | 也答主判据（对照臂是 D0，⛔ 不是 v5）；⚠ 但 v5 行只曝光 1 次 ⇒ 与「已训好的 v5 学生」不可比，只能内部比 |
| `D1-winonly` | 900 × 3 | 168 | 4.0–7.6 h | ⛔ **不采用**：破坏「加一个轴、其他剂量不变」的前提，且直接风险是灾难性遗忘 |

**队列（GPU 单卡，严格串行）**
1. `D0` 剩余 **1,448 窗 ≈ 2.5 h**（139 已落盘；被回收器中断，⛔ 未获授权不重起）。
2. `D0` 出分 ⇒ `--agg-only`（CPU，分钟级）⇒ `_r2_d0_rescore_v2_20261027.py --write` ⇒ 判 §16.3。
3. 进则 `D1`（9.1–17.5 h，`--ckpt-every 20` + 可 `--resume`）⇒ `D1` 评测 96 题（≈2.5 h，`--adapter --tag D1`）。
4. 预算不足时的**唯一**降级项是 `D1-lite`（3.0–5.8 h）—— ⚠ **它必须在看到 D0 结果之前选定**，
   否则就是事后挑口径（准则：加开关 = 制造事后选择的空间）。⇒ 若要降级，现在说；不说就按 `D1` 走。

**调度决策记录（§三.3）**：本轮**不**并行任何第二个 GPU 任务 —— 8 GB 卡上并行已被实测证伪
（`work-style-idle-gate-is-not-a-mutex`：两个 7B 同时起跑 ⇒ 双双 rc=139 崩在 Loading weights 0%）。

---

## §19 用户裁决（2026-10-27 22:11，逐字两问两答）· 重起 D0 + D1 维持预注册（不降级）

| 问 | 选 |
|---|---|
| D0 怎么跑完剩下 1,448 窗 | **A 整段后台重起**（断点从第 139 窗续；再被回收则只报告、不自动重起） |
| D1 预算不够时是否降级 `D1-lite` | **按预注册 D1（9–18 h）**，⛔ 不降级 ⇒ 台账 §18 的降级选项**作废** |

⚠ 这条裁决把 §18 末行那个「事后挑口径」的口子**关掉了**：D1 = `d1_mix × 3 epoch`、`--config full`、
seed 20261019，步数 386，成本 9.1–17.5 h —— 不再讨论替代臂。

⚠ **写入事故（当场发现并订正，2026-10-27 22:12）**：上一版是用**未加引号的 heredoc** 追加的，
反引号被 shell 当命令替换执行了 ⇒ 表格里 `D1-lite` 与正文 `D1 = \`d1_mix × 3 epoch\`、\`--config full\`、`
被**吞成空白**（stderr 有 3 条 `command not found`）。本条用编辑工具改回。
⭐ 教训正对本仓既有那条：**中间层会改写你的文本 ⇒ 含中间层自己解释的字符时，改道写**。

---

## §20 第二次回收 + 用户裁决改**分块前台跑**（2026-10-27 23:48）

- **第二次回收**：同一内存回收器在 23:2x 再次杀掉后台任务（`bx4fpwn20`），当时跑到 **786 / 1,587** 窗
  （统计口径：本轮 `600/1448` + 断点 139 + 余量；jsonl 实测行数与之对齐）。⛔ 仍非崩溃（无 traceback）。
- **用户裁决（逐字）**：跑法 = **「B 分块前台跑（推荐）」** ⇒ 每次 `--max-windows`，前台调用不被空闲回收器杀；
  代价 = 每块重载模型。
- **分块规格（实测标定）**：首块 `--max-windows 70` 用时 < 600 s（**5.1 s/窗**，比后台时的 6.4 s 快）；
  第二块改 95 窗时**超过 600 s 上限被移到后台**（不是被杀，进程继续；落盘逐窗 flush ⇒ 不丢）。
  ⇒ 后续每块定为 **70 窗**（≈450 s + 装载），⛔ 不再贪大。

**中途读数（⚠ 非随机子集，⛔ 不许当结论）**：首块结束后 55 题齐全 ⇒ `D0 = 11/55 = 20.0%`（OR 口径），
同批 §10.4 众数口径 `10/55 = 18.2%`。⚠ 这 55 题是**样本顺序里的前 55 题**，
预注册 §16.3 的判决仍只在**全 96 题**上做，且以 `score_v2` 离线重判为准（§17）。

## §21 D0 跑完 + v2 判决：19/96 · 配对精确 McNemar p=0.0065 ⇒ 按 §16.3 进 D1（2026-10-28 01:04）

**D0 完成**：1,587/1,587 窗 · 96/96 题齐全 · 未齐全 0 · 窗内 OOM 0。
分块前台跑（用户 22:0x 裁「B 分块前台跑」）共 11 块，块大小 60 窗，每块 rc=0；
第 13 块打印「本次要跑 36 窗（已完成 1551）」⇒ 末块自然收尾，**不是提前停**。

**判据（预注册 §16.3 写死在 D0 出分之前）**：`D0 ≤ 4/96 ⇒ 停 D1`；`≥ 5/96 ⇒ 进 D1`。
实测 **19/96** ⇒ **进 D1**。⚠ 这条是**成本闸**，⛔ 不是科学闸。

**双尺各算一次**（预注册 §17：落盘件是尺 v1，基线是 v2，判决用 v2）

| 口径 | 尺 v1 | 尺 v2 | 基线（同 96 题） |
|---|---:|---:|---:|
| OR（§12 修订：关联交易=OR） | 19/96 = 19.8% | **19/96 = 19.8%** | 9/96 = 9.4% |
| §10.4 众数 | 18/96 | 18/96 | — |

- ⭐ v1→v2 **翻转 0 条**：`score_v2` 是严格叠加层（只绿→红），本次它没红任何一条 ⇒ 这个读数不是尺放宽换来的。
- ⚠ 落盘 `pass` 与我离线复算 v1 **不一致 0 条**（尺同一份 ⇒ 应为 0，实测 0）。

**配对精确 McNemar（单侧 H1: D0 > 基线）**
- 只在 D0 过 **b=12** · 只在基线过 **c=2** · 双双过 7 · 双双不过 75
- **p = 0.00647** ⚠ 翻转总数 b+c=14 只是噪声地板；**b−c = 10 才是效应**

**逐字段未过（v2，OR，分母 96）**：依据语句 45 · 首个金额_元 44 · 金额单位原文 29 · 证券简称 26 · 公告类型 25 · 证券代码 16 · 是否关联交易 8。

**在参照阶梯上的位置（同 96 题，预注册已记）**：`C_D` oracle 96/96 · 老师 49/96 = 51.0% · **D0 19/96** · 学生单次全文 9/96 · `C_A` 31/96。
⇒ D0 吃掉的是「基线→老师」那 40 题缺口里的 **10 题（25%）**，**零训练**、纯靠把同一篇公告切开逐窗问 + 跨窗聚合。

**可断言的范围（⛔ 不外推）**
- ✅ 可断言：在**这 96 题、这个几何（120/280/220）、这个未训练底座**上，滑窗+聚合把逐题通过率从 9.4% 提到 19.8%，配对 p=0.0065。
- ⛔ 不可断言：①「所以 D1 也会涨」——D1 是另一件事（训练会不会把窗口能力学进去），要自己过判据；
  ②「19/96 是设计 D 的天花板」——`C_D`=96/96，天花板远未触及；③ 对 379 题全集、对别的几何、对别的底座的外推。

## §22 D1 已起训 + 两个新工具各自喂靶（2026-10-28 01:1x）

**D1 启动实测**（不是推断，取自训练日志第一段）：
```
base        = Qwen2.5-7B-Instruct  (--base 7b)
⚠ 超参覆盖: {'epochs': 3, 'lr': 0.0001, 'seed': 20261019} · 原值: {.., 'seed': 20261008}
python      = C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe
corpus      = logs/tmp/_mc4/r2_corpus_20261027/d1_mix
config      = full {'r':16,'alpha':32,'dropout':0.05,'seq':1024,'lr':1e-4,'epochs':3,'grad_accum':16,'warmup_ratio':0.03,'seed':20261019}
rows        = 2062 {'tool_call':861,'classify':131,'extract':1008,'format':62}
```
- 起法：`DETACHED_PROCESS`（⛔ 不属于 harness 后台壳 ⇒ 收割器没有对象可收；这是 10-26 / 10-27 两次被收割后的既定做法）。
- 断点：`--ckpt-every 20 --resume`；⚠ 崩溃恢复**不自动重起**，只报告。
- ⚠ 一处自伤并已修：首次起跑时 stdout 是**磁盘文件不是 tty** ⇒ 默认 8 KB 块缓冲 ⇒ **起了 2 分钟日志仍是 0 字节**
  （崩溃时会把诊断一起吞掉）。改法 = 给子进程环境加 `PYTHONUNBUFFERED=1` 并重启（此时 GPU 未加载、OUT 目录为空 ⇒ 无状态损失）。

**工具① · 哨兵**（`logs/tmp/_mc4/_sentinel_d1_20261028.py`，只读 STATE，⛔ 不重启任何东西）
- 判活用 **`psutil.pid_exists(pid)`**：⛔ 不用 `os.kill(pid,0)`（Windows 上它**会杀进程**，记忆 `windows-os-kill-zero-terminates`）；
  ⛔ 不用命令行子串（会数到旁观者）。
- **喂靶（负控）实跑**：
  - 死 pid ⇒ `ALERT: pid=999999 不在且无 TRAIN_MANIFEST.json` · **rc=2** ✓
  - 无 psutil 的解释器（base 3.14）⇒ `ALERT: 无 psutil ⇒ 判不了活` · **rc=4** ✓
    ⭐ 这条是**当场抓到的真缺陷**：原实现写的是「ImportError ⇒ return True（当作活着）」——
    那是「判不了」静默变成「绿」，正是本仓反复踩的那一类。已改成**出声退出**。
- ⚠ 未喂靶的分支：**DONE**（预建 `TRAIN_MANIFEST.json` 会污染真跑）⇒ 登记为「已声明、未证明」。

**工具② · 逐题输出 diff 率**（`scripts/_r2_diff_arms_20261028.py`，预注册 §18.5 第 3 行要求**先于 p 值**看）
- 判读门槛写死在件里：**逐题全同率 ≥ 95% ⇒ 「训练没改变窗口行为」，p 值不参与判决**。
- **三次喂靶实跑**：
  - 自己 vs 自己 ⇒ **96/96 = 100.0%** + 走 ⛔ 分支 ✓
  - 人工改 3 题 1 字段 ⇒ **93/96 = 96.9%** + ⛔ 分支 + 3 条样例逐字段打出 ✓
  - 人工改 10 题 ⇒ **86/96 = 89.6%** + 走 ✓ 分支 ✓（⇒ **两条分支都不是恒真**）

## §23 D1 成本实测把推算**推翻**（9.1–17.5 h → ≈5.2–5.8 h）· 第三次内存收割（这次只收了我的等待器）（2026-10-28 02:00）

**实测读数**（取自 `_ckpt/STATE.json`，⛔ 不是推算）
| opt_step | elapsed_s | 该段每步 |
|---:|---:|---:|
| 20 | 1,197.3 | — |
| 40 | 2,172.7 | **48.8 s/step**（20→40 段） |

- 平均到第 40 步：`2172.7 / 40 = 54.3 s/step` ⇒ 386 步 ≈ **5.8 h** ⇒ **ETA ≈ 06:55**
- 按最近一段速率 48.8 s/step：386 步 ≈ **5.2 h** ⇒ **ETA ≈ 06:40**
- ⚠ 两个都是**线性外推**（前 40 步）；后面若变慢会漂。**核对日 = D1 结束时刻**，核对方式 = `STATE.json.elapsed_s` 的终值。

**为什么推算错了（归因 = 假设，⛔ 不是「机器变快了」这句话就完了）**
预注册 §15.3 的 9.1–17.5 h = `386 步 × (55–69 s/step) × (1.54–2.37 长度因子)`。
实测 **48.8–54.3 s/step 且已经包含了更长的行** ⇒ 那个「长度因子按二次注意力上界 2.37 放大」的乘法假设不成立：
`d1_mix` 的行更长（630.4 vs 408.9 token）**没有**让每步按 1.54–2.37× 变慢。
⭐ 这正是**乘法式复合估算**的老毛病（记忆 `work-style-composite-quantity-is-not-its-part`）：
两个数各自量对了，但把它们**相乘**这一步没有任何实测支撑。

**第三次内存收割（02:0x）**
- 被收掉的是我那个**等待器**（`until grep … sentinel.log`，只读、只睡），**不是** D1 训练、**不是**哨兵。
- ⭐ 训练与哨兵都活在 `DETACHED_PROCESS` 下 ⇒ 收割器**没有对象可收**：实测两 pid（12208 训练 / 19696 哨兵）**仍在**，
  GPU 7,676 MiB / 100%，STATE 单调前进（20 → 40 步）。
- ⛔ 按 harness 明示的规矩：**不自行重启任何被杀的后台命令**。等待器不重起；进度改由我自己查 `STATE.json` / `sentinel.log`。
- ⚠ 这同时是「DETACHED 防收割」这条做法**第一次拿到正面对照**：同一时刻，harness 后台壳里的进程死了、detached 的没死。

## §24 D0 失败面拆解：**聚合再好也只到 30/96**，其余 66 题是模型没读出来（2026-10-28 02:01）

工具：`scripts/_r2_agg_oracle_20261028.py`（只读 D0 落盘件 + 逐窗 JSONL，尺 `score_v2`，⛔ 不跑模型）。
提问：D0 的 19/96 里，多少是**聚合规则**丢的、多少是**模型没读出来**丢的？

| 口径 | 值 | 含义 |
|---|---:|---|
| D0 实测（OR） | 19/96 = 19.8% | 基线 |
| `C_win` 选对一个窗（整组字段） | 24/96 = 25.0% | 「只要选对窗」的上界 |
| `C_agg` 逐字段上界拼接 | 23/96 = 24.0% | 任意逐字段聚合规则的上界（**一种**构造） |
| **并集上界** | **30/96 = 31.2%** | **纯改聚合规则的天花板** |

**⇒ 缺口拆解：聚合可救 ≤11 题 · 模型没读出来 66 题**（19 已过）。
⇒ **聚合不是主杠杆**：即使有金标挑窗（现实里不可能），也只到 31%，而老师是 51%。⇒ **D1 训练的方向是对的**（这一条在 D1 出分前就已量出，⛔ 不是事后找的理由）。

⚠ **我的拼接件不是最优构造**：`C_agg`(23) < `C_win`(24) —— 逐字段拼接会把**互相依赖**的字段（首个金额/金额单位/依据语句）拆到不同的窗，拼出来的件本身可能被判红。所以取**并集**作上界，而不是取大者当精确值。

**两条「无金标」候选规则（探索，⛔ 不是判决）**
- ① 取「非空字段最多」的窗 ⇒ **18/96**（低于 D0 的 19）
- ② 取「依据语句最长」的窗 ⇒ **7/96**（远低于）
⇒ 我猜的两条规则**都比现在的 OR 差**。记下来，⛔ 不许因为它们不好看就不写（准则：失败/否定结果必须入账）。

**逐字段「某窗判对但聚合后丢了」（分母 96，⚠ 这是**字段级**，⛔ 不能相加成题级）**
证券代码 87→80（丢 7）· 证券简称 71→70（丢 1）· **公告类型 87→71（丢 16）** · 是否关联交易 91→88（丢 3）·
首个金额 57→52（丢 5）· 金额单位 72→67（丢 5）· **依据语句 76→51（丢 25）**。
⚠ 字段丢失数**不能相加**：一题要 7 个字段同时对才过，丢 7 个字段 ≠ 丢 7 题（本题域题级上界见上表 30/96）。

**可断言的范围**
- ✅ 可断言：在这 96 题上，把学生逐窗的原话**事后按金标**重排，题级上界 = 30/96。
- ⛔ 不可断言：①「30/96 是聚合算法的真实上限」（我的构造不是最优，且金标挑窗现实中不可得）；
  ② 任何由这 96 题**看出来的规则**可直接上线 —— 必须先在**其余 283 题**上做留出验证（⛔ 不许在同一批上挑规则又报成绩）。

## §25 聚合规则探索：**四条候选规则全部不如现状**（R3/R4/R5 净 −9，b=0）（2026-10-28 02:0x）

工具：`scripts/_r2_agg_rules_20261028.py`（读同一份 D0 落盘件 + 逐窗 JSONL，尺 v2，⛔ 不跑模型）。
⚠ **样本内**：这 96 题已经用来量过 D0，所以这里的任何分数都**不是**新证据，只能用来决定「值不值得去留出验证」。

| 规则（全部无金标） | 通过 | vs D0 |
|---|---:|---|
| R0 现状 OR（落盘） | **19/96 = 19.8%** | — |
| R0' 现状 §10.4 众数（落盘） | 18/96 | −1 |
| R1 非空字段最多的窗 | 18/96 | −1 |
| R2 依据语句最长的窗 | 7/96 | −12 |
| R3 金额锚窗（第一个金额非空的窗）+ 缺字段从别窗补 | 10/96 | 配对 b=0 · c=9 ⇒ **净 −9** |
| R4 金额锚窗，只取该窗 | 10/96 | b=0 · c=9 ⇒ **净 −9** |
| R5 金额锚窗 + 其余字段众数补 | 10/96 | b=0 · c=9 ⇒ **净 −9** |

**两个否定结论（都必须入账）**
1. ⭐ **「取有金额的那个窗」这个看起来很对的直觉是错的**：三条以它为骨架的规则**一道都没赢，还输掉 9 道**。
   可能的机制（**未核**，标出来）：锚窗常常是模型**编了一个金额**的窗 —— 它带着错的金额，挤掉了本来靠 OR 从别的窗拿到正确字段的机会。
   ⇒ 要证实必须逐题看那 9 道被输掉的题（**未做**）。
2. `C_win`=24 那个上界**不是靠「挑窗」能拿到的**：规则只能看**模型自己吐的字段**，而金标挑窗用了**答案**。

**⇒ 对 D2 的含义**：在 96 题内，聚合规则这条路**已被四条独立候选否定**（含我原本最看好的那条）。
⚠ 但这**不等于**「聚合维度到此为止」：上界 30/96 仍比现在高 11 题，只是我**猜不出**那条规则；
任何后续想法都必须先留出验证（其余 283 题），⛔ 不许在这 96 题上反复试到好看为止（多重检验）。

## §26 D1 评测链已挂好（detached）+ 三个新工具各自喂靶（2026-10-28 02:03）

**为什么挂链**：D1 训练 ≈5–6 h、D1 评测 ≈3 h（1,587 窗）。今晚 harness 的后台壳已被内存收割 **3 次**，
逐段守着我手动起不现实 ⇒ 整条链挂 `DETACHED_PROCESS`，逐窗断点续跑。

`_chain_d1_eval_20261028.py`（pid 19,724）的四步：
1. 等 `TRAIN_MANIFEST.json`；**训练 pid 不在而无 manifest ⇒ rc=2 且⛔不开评**（不评半截 adapter）。
2. 分块评测（每块 60 窗，块间重启进程 ⇒ 断点必落盘），以**落盘件自己报的 `_n_incomplete`** 判是否跑完（⛔ 不用我的推断）。
3. **主判据** `_r2_paired_20261028.py`（尺 v2 · D1 vs D0 配对精确 McNemar）。
4. **先于 p 值**量逐题 diff 率（预注册 §18.5 第 3 行）。

**工具③ `_r2_paired_20261028.py`（主判据）—— 两次喂靶**
- A vs A ⇒ 19/96 vs 19/96 · b=0 c=0 · **p=1** ✓
- B = D0 + 前 5 道失败题**填金标** ⇒ 24/96 · b=5 c=0 · **p=0.03125**（与手算 2⁻⁵ 一致）✓
  ⭐ 这条同时证明：**尺能认金标**（不是一把谁也过不了的尺）。

**工具④ `_r2_agg_rules_20261028.py`（聚合规则）** —— 见 §25，四条候选全负。

**链的入口守卫喂靶**：死 pid 且无 manifest ⇒ `ALERT: … 不评半截 adapter，退出` · **rc=2** ✓

⚠ **一处必须记的口径**：`_r2_d0_rescore_v2_20261027.py` 落的是**固定文件名** `_d0_rescore_v2_20261027.json` ⇒
拿它算 D1 会**覆盖 D0 的读数**。已把它从链里剔除（新建 `_r2_paired` 并列存在，两者可互相复核）。

## §27 尺的严格性审计（任务令 §二.1b）：**不是闸门过严** —— 但我的怀疑本身是量具错（2026-10-28 02:1x）

工具：`scripts/_r2_ruler_strictness_20261028.py`（只把**失败理由原文**归桶 + 打样例，⛔ 不改尺）。

**D0 失败的理由分布（尺 v2，分母 96）**
| 字段 | 未过 | 主要桶 |
|---|---:|---|
| 依据语句 | 45 | 不含金标金额（**取错句**）31 · 不是原文子串（**幻觉**）7 · 无金额题不含证券代码 7 |
| 公告类型 | 25 | 「其它 ↔ 具体类」的互错：其它→董事会决议 8 · 业绩与财务→其它 5 · 其它→对外投资 4 · 风险提示→其它 3 · 资产重组→对外投资 2 · 其余各 1 |
| 证券简称 | 26 | 多数是 **金标为 null 而模型给了名字**；另有 `*ST 岭南` vs `*ST岭南` 的空格差 7 题 |
| 证券代码 | 16 | 几乎全是 **金标为 null 而模型给了 6 位代码** |
| 是否关联交易 | 8 | true/false 互错（5 假阴 / 3 假阳） |

**金标为 null 的题（= 模型必须答 null，答了就是幻觉）**
证券代码 17/96 · 证券简称 17/96 · **首个金额 32/96** · 金额单位 32/96 · 依据语句 9/96。
失败题里**唯一失败原因就是「金标 null 而模型给了值」**的：**9/77**。

### §27.1 ⚠ 我在这里犯了一个量具错，必须记下来

我先用 `re.findall(r'(?<![0-9])[036][0-9]{5}(?![0-9])', input)` 去查「doc 里到底有没有代码」，
得到「17 个金标 null 的题里 **4 个** doc 里有代码」⇒ 差点写成**金标 bug**。
**复核后推翻**：那 4 个「代码」全是从**提示词模板自己**里匹配出来的 ——
模板里写着「万元 ×**10000**、亿元 ×**100000000**」，`000000` 正好被我的正则吞下。
⇒ 真相 = **0 个**金标 bug。判据必须是「换一条不含模板的通路」再查一次（准则 07）。

### §27.2 逐个复核那 3 个「可疑题」的原文（不是推断，是逐字读）

例 `exd_0270`：正文写的是「（股票简称：广发证券；**股票代码：000776.SZ**、01776.HK）」。
- 尺的金标解析只认 `证券代码[:：]?\s*(\d{6})` ⇒ null。
- **提示词自己声明的规则**（尺内 `build_prompt` 第 1 条）："文档开头「证券代码：」后的 6 位数字 … 找不到填 null"。
⇒ 按**它自己声明的契约**，金标 null 是对的；模型把「股票代码」当成了「证券代码」= **违反契约**。
⇒ ⛔ 不是闸门过严；⭐ 这恰好是本仓一贯的能力主题（**读懂契约**，记忆 `finagent-structural-aid-is-one-sided-20261027`）。

### §27.3 两处**候选**（都已实测，⛔ 都还没动尺）
1. **`*ST 岭南` vs `*ST岭南` 的空格差**：实测 **7 题**只差空白就被判红
   （尺的比对是 `c.strip() == g.strip()`，**只削首尾**；而金标侧 `_name_of` 会把 ST 名中间的空格**粘掉**）。
   ⭐ **但题级影响 = 0**：实测这 7 题里**没有一题**「证券简称是唯一失败字段」（都还挂着金额/依据语句/公告类型）。
   ⇒ 记为一个**真实但本次不改变判决**的过严点；要不要修 = 下一次**预注册**的事，⛔ 不在 D1 出分前动。
2. **公告类型的「其它 ↔ 具体类」互错 24 题**：金标规则是「**【公告标题】**里第一个命中词」。
   若模型按**正文**命中，就会系统性偏向具体类。⇒ 这不是尺松/紧，而是**契约差**，应作为分析维度而不是改尺理由（**未核**：我没有逐题读标题去证实这条机制）。

⚠ 本件**不改尺**：在 D1 出分前动尺 = 事后挑口径。

## §28 老师·滑窗协议已量（51/96）+ ⚠ 老师旧读数与今天的尺不是同一把（210 vs 239）（2026-10-28 02:50）

**为什么要跑**：`老师 49/96` 是**单次全文**口径；D0/D1 是**滑窗**口径。拿两个不同协议的读数并列，
就把「协议差」算进了「能力差」。⇒ 老师也在**同一批窗、同一份题面**上量一次。

**做法（⛔ 不另造协议）**
- 题面/窗：逐字复用 `_r2_window_student_20261027.split_doc / windows_of / window_task` + `evals/run.py::build_prompt`
- 抽样：逐字复用学生的 `sorted(Random(seed).sample(range(len(plan)), n))` —— **实测与 D0 产物 96 个 id 同序**（自证打印）
- 判决：**每一票 = 一次完整的滑窗作答**（跨窗聚合用同一个 `aggregate()`），题级 = **3 票 ≥2 过**
  （= 老师全文基线的 `pass = n_ok >= 2`）。⚠ 我原打算「逐窗逐字段取多数票」，那会**同时改两件事**（窗口 + 字段级集成）⇒ 已弃
- 成本：**4,761 次调用**（1,587 窗 × 3 票）· 实测 **0.43–0.65 s/调用**（8 线程）· 4 个前台块 ≈ 37 分钟
  · 失败 **37 次（0.78%）**：全部 `finish=length` 且 `reasoning_tokens≈4000`（= 已知的「思维链吃满预算」）；另 1 次非 JSON
  ⇒ 按「没过」计，⛔ 不剔除

**喂靶（准则 10）**：`_feed_teacher_agg_20261028.py` 造三份合成件
| 样本 | 期望 | 实得 |
|---|---|---|
| 每窗每票都答金标 | 满分 | **96/96** ✓ |
| 每窗每票都答空 `{}` | 低但非 0 | **0/96** ✓（⇒ 判据非恒真；全 null 金标题也不足以过） |
| 只有第 0 票答金标 | 0 | **0/96** ✓（⇒ ≥2/3 那条规则真在拦） |

⚠ **我在这里又犯了一个量具错**（第 3 次，同一个晚上）：`parse_json_reply` 回的是**原样 JSON**
（`{"fields":{…}}` 或裸对象），我直接把它喂 `aggregate` ⇒ **七个字段全读成 None** ⇒ 试点报「老师 0/8」。
**复核方式**：把落盘的头两行**原样打出来**读 —— 每窗都答对了 `000756 / 新华制药 / 产品与资质`。
修法 = 用尺 v2 自己声明的 `_inner` 剥壳；**修完三份喂靶读数一字未变**（证明我不是在松判据）。

**读数（分母 96，今天的尺）**
| 臂 | 协议 | 尺 v2 · 关联=OR | 尺 v2 · 众数 | 尺 v1 · OR |
|---|---|---:|---:|---:|
| 老师 DeepSeek-Flash 3 票 | **滑窗**（表头120/窗280/步长220） | **51/96 = 53.1%** | 47/96 | 54/96 |
| 老师 3 票 | 全文 | **56/96 = 58.3%** | — | 56/96 |
| 学生 D0（贪心单次） | 滑窗 | 19/96 = 19.8% | — | — |

配对（同一把尺 · 同一批 96 题 · 精确 McNemar）：
- **滑窗 vs 全文（老师自己）**：b(全文独过)=7 · c(滑窗独过)=2 · 双侧 p=**0.18** ⇒ 窗口对老师**略亏但不显著**
- **老师滑窗 vs D0**：b(老师独过)=**33** · c(D0 独过)=**1** · 单侧 p=**2.0e-09** ⇒ **本面上学生落后，差距不是噪声**

⭐ 结论（只对本面、只对本协议）：**抽取面「超越老师」不成立，也不接近**。这条要写进后续所有涉及本面的措辞。

### §28.1 ⚠⚠ 顺带查到一个**口径漂移**（本晚最重要的治理发现）

我想核对「老师 49/96」这个记忆值时发现：产物 `teacher_extract_votes_v2_20261027.json` 自己记的
`n_pass_majority = 210/379`（2026-10-27 13:04 生成），而用**今天的** `_extract_ruler_20261027.py`
重判**同一批 `cand`** = **239/379**。

| 复算通路 | 结果 |
|---|---|
| 用产物**自带的逐票 `ok`** 复算 ≥2 | **210**（与落盘一字不差） |
| 用**今天的 v1** 重判同一批 `cand` | **239** |
| 换三种 doc 构造（纯正文 / 带 `\n` / `doc_of` 标题+正文） | **都是 239** ⇒ 差异不来自 doc 构造 |

`ls` 实测：`scripts/_extract_ruler_20261027.py` 的 mtime = **2026-10-27 18:11**（晚于 13:04）；
且 `git status` 显示该文件是 **`??` 未跟踪** ⇒ **没有历史，我无法回答「改了什么」**（未核）。
⇒ ⛔ 「老师 49/96」与今天任何读数**不是同一把尺**；本文件里所有老师读数都已用今天的尺重报。
⭐ 治理含义：**评测尺不在版本控制里 = 判据可以无声变化而所有产物看起来都正常**。
⚠ 这是候选整改项（把尺纳入版本控制），⛔ 本轮**不擅自提交**（提交需用户点头）。

### §28.2 ⚠ D1 训练速率第二次上修（成本声明再错一次）

| 区间 | 实测 |
|---|---|
| opt_step 1–40 | 54.3 s/step |
| opt_step 41–80 | **93.7 s/step** |
| 外推（余 306 步 @93.7） | 总计 ≈ **9.6 h**（ETA ≈ 10:50，⛔ 不是先前的 07:20） |

⇒ 本臂成本已被**两次**低估（预估 9.1–17.5 h → 修到 5.2–5.8 h → 实测外推 9.6 h）。
⚠ 我上次「修到 5.2–5.8 h」用的 48.8–63.7 s/step 只覆盖了**前 40 步** —— 那是个**时点量**（记忆
`work-style-point-in-time-vs-state`）。这里是第二次同形错：**拿一段早期速率外推全程**。

## §29 哨兵 v1 的假警报（它自己把唯一的监视器带走了）+ v2 自校准（2026-10-28 02:52）

**实伤（02:40，日志逐字）**
```
✓ opt_step=60 elapsed=3526.918665409088s  mtime=02:09:49   ×7
ALERT: opt_step=60 连续 6 次不前进（≈30 分钟）⇒ 疑似卡死
```
**而训练当时完全正常**：02:49:42 存到 `opt_step=80`，GPU 一直在算。

**根因（机制级，⛔ 不是「阈值调小了」）**
`opt_step` **只在存断点的时候前进**，间隔 = `--ckpt-every 20` × 单步耗时。
单步实测从 **54.3 s 漂到 93.7 s** ⇒ 断点间隔 ≈ **31 分钟** > v1 写死的 **30 分钟**。
⇒ 形状 = 「**阈值按某个 n 标定后套到另一个 n**」：v1 的 30 分钟是**按早期步速**标出来的。
⭐ 更坏的第二半：v1 **一报警就 `return 3` 退出** ⇒ 一次假警报把**唯一的监视器**带走，
   此后的 8 小时里没有任何东西在看这条训练（真卡死也不会有人知道）。

**v2（`_sentinel_d1_v2_20261028.py`，pid 16,460，已起）**
- 判据换成**自校准**：`now - STATE.mtime > max(2.5 × 实测断点间隔, 25 分钟)`；
  间隔 = 它自己的更新史里相邻两次 `opt_step` 变化的墙钟差（⛔ 不再写死分钟数）。
- 卡死**不退出**，同一条件只报一次（⛔ 不许一次假警报带走监视器）；**进程消失**仍 `rc=2` 退出。
- 已喂三靶（⚠ 第一遍两个对照**喂错了**：`--pid $$` 拿到的是 MSYS 的 shim pid，Windows 侧判为不存在
  ⇒ 三个对照全走了「死 pid」那条路。改用真训练器 `pid 12208` 重喂）：

| 对照 | 期望 | 实得 |
|---|---|---|
| 死 pid（999999）+ 无 manifest | rc=2 ALERT | **rc=2** ✓ |
| 活 pid + 陈旧 STATE（60 分钟前） | stall ALERT 且**不退出** | ALERT 一次 + 持续 `·` 行，rc=124（被 timeout 掐）✓ |
| 活 pid + 新鲜 STATE | **不**报 ALERT | 只有 `· idle=0/25` ✓（⇒ 判据非恒真） |

⚠ 记一条口径：**「活 pid」必须用真的 Windows pid** —— bash 的 `$$` 是 MSYS shim，`psutil` 判它不存在，
  两个对照于是**退化成同一个对照**，而输出看起来完全正常。这正是「喂靶要先证明靶是对的」。

## §30 缺口分解（逐字段 + 类别剂量 + 数据隔离复核）—— D2 的候选靶点由**测得**的数决定（2026-10-28 02:53）

⛔ 本节**不立 D2**：D1 还没出分，D2 的预注册必须在看到 D1 判决之后、训练之前另写。

### §30.1 逐字段（同 96 题 · 同一把尺 v2 · 工具 `_r2_field_gap_20261028.py`）

| 字段 | 学生 D0 | 老师滑窗 | 差距 | 「只差这一个字段」的题（学生 / 老师） |
|---|---:|---:|---:|---:|
| 依据语句 | 51/96 = 53.1% | 84/96 = 87.5% | **+34.4pp** | 5 / 3 |
| 首个金额_元 | 52/96 = 54.2% | 72/96 = 75.0% | **+20.8pp** | 1 / 5 |
| 证券简称 | 70/96 = 72.9% | 85/96 = 88.5% | +15.6pp | 2 / 4 |
| 证券代码 | 80/96 = 83.3% | 93/96 = 96.9% | +13.5pp | 0 / 0 |
| 金额单位原文 | 67/96 = 69.8% | 80/96 = 83.3% | +13.5pp | 0 / 0 |
| 是否关联交易 | 88/96 = 91.7% | 94/96 = 97.9% | +6.2pp | 2 / 0 |
| 公告类型 | 71/96 = 74.0% | 76/96 = 79.2% | +5.2pp | **9** / **13** |

⭐ 两条读数必须一起看：
- **绝对差距**最大的是 `依据语句`（+34.4pp）与 `首个金额`（+20.8pp）；
- 但**单点修复的确切收益**最大的是 `公告类型`：学生 **9 题**「只差它」、老师 **13 题**「只差它」。
  ⇒ 它是两臂**共同的**残余瓶颈，而且是个**封闭 8 值分类**（最容易补）。
- 学生 77 道失败题里只有 **19 道**是「单字段失败」⇒ 其余 58 道失败 ≥2 字段 ⇒
  ⛔ **单点修复的天花板很低**（把 7 个字段都修到老师水平也不是相加关系）。

### §30.2 数据隔离复核（**先查污染，再谈提升**）

| 检查 | 结果 |
|---|---|
| 训练 r2win 行覆盖的文档（去重） | **300** |
| 评测面文档（去重） | **378** |
| 两集合交集（按 `symbol+ann_date+url`） | **0** |

⇒ ✅ 窗口训练行与评测题**没有文档级重叠**（这一步是必须的：若重叠，D0/D1 的读数全部作废）。

### §30.3 `公告类型` 的**类别剂量**（训练 850 窗 vs 评测 379 题）

| 类别 | 训练 850 | 评测 379 | 密度比（训练/评测） |
|---|---:|---:|---:|
| 其它 | 697 (82.0%) | 291 (76.8%) | 1.07 |
| 业绩与财务 | 73 (8.6%) | 27 (7.1%) | 1.21 |
| 风险提示 | 34 (4.0%) | 25 (6.6%) | **0.61** |
| 关联交易 | 20 (2.4%) | 15 (4.0%) | **0.59** |
| 资产重组 | 9 (1.1%) | 14 (3.7%) | **0.29** |
| 产品与资质 | 3 (0.4%) | 5 (1.3%) | **0.27** |
| 对外投资 | 8 (0.9%) | 2 (0.5%) | 1.78 |
| 董事会决议 | 6 (0.7%) | 0 (0.0%) | n/a |

⭐ 学生 `公告类型` 的失败方向（台账 §27）正是这几类：「其它→董事会决议 8 · 业绩与财务→其它 5 ·
   其它→对外投资 4 · 风险提示→其它 3 · 资产重组→对外投资 2」——**与剂量不足的类别高度重合**（未核：这是
   模式吻合，不是逐题因果；要坐实必须做一次剂量消融）。

### §30.4 D2 候选靶点（⚠ 只是候选，⛔ 尚未预注册）

| 候选 | 依据（本节实测） | 预期上限 | 成本 |
|---|---|---:|---|
| ① `公告类型` 类别分层过采样（4 个欠剂量类） | 密度比 0.27–0.61 | 学生 **≤9 题** | 零新标注（可从 snapshot 重抽窗） |
| ② `依据语句` 选句训练（含金额的原句） | +34.4pp 差距 · 学生 5 题只差它 | ≤5 题（单点）/更大（连带金额） | 需构造「正确句 vs 近邻错句」对 |
| ③ `null` 纪律（金标为 null 时必须答 null） | 32/96 金额 null · 9/77 唯一失败原因 | 未测 | 低 |
| ④ 什么都别做，先把 D1 的判决读出来 | — | — | 0 |

⚠ 排 ④ 在最前是**故意的**：在没有 D1 判决之前选 ①②③ 中的任何一个都是「凭印象挑靶」。

## §31 关掉一个反对意见：老师的优势**不是**三票投票带来的；外加 D1 的显著性门槛表（2026-10-28 02:54）

### §31.1 投票优势 = 0.3 题

有人会说「老师是 3 票多数、学生是单次贪心 ⇒ 协议偏向老师」。实测（同一批敲窗结果，按票拆开判）：

| 判法 | 老师 |
|---|---:|
| 只看第 0 票 | 50/96 |
| 只看第 1 票 | 49/96 |
| 只看第 2 票 | 53/96 |
| **3 票 ≥2 过**（采用） | **51/96** |
| 3 票全过 | 43/96 |

⇒ 三票集成只比**平均单票（50.7）**高 **+0.3 题**。**教师的领先不是投票买来的**。
⚠ 因此「学生单次贪心 vs 老师三票」这个不对称**不构成**对 33:1 差距的解释（它最多解释 0.3 题）。
⭐ 反过来也说明：**给学生也上三票投票不会救它** —— 这一条在 D2 选靶时可以直接排除一个方案。

### §31.2 D1 的显著性门槛（用判据工具自己算，⛔ 不手算）

单侧精确 McNemar `p<0.05` 所需的最小 `b`（`b` = D1 独过的题数，`c` = 对照臂独过的题数）：

| c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| **b ≥** | 5 | 7 | 9 | 10 | 12 | 13 | 15 | 16 |

⚠ 两个检验都用这张表：
- **D1 vs D0**：D0 独过 `c` 预期很小（D0 只有 19 题过）
- **D1 vs 老师 51/96**：`c` = 老师独过、D1 不过 —— 只有在 D1 接近 51 时才可能小
  ⇒ **若 D1 落在 30 附近，c 会有 20+，b 根本不可能到 20+** ⇒ 那时**不用算 p 也知道判负**，
  ⛔ 但**仍要报 b/c 原值**（⛔ 不许用「显然不行」代替读数）。

## §32 把预注册 §19.2 第 2 条接进**自动通路**（否则它只是一句愿望）（2026-10-28 02:55）

问题形状：评测链 `_chain_d1_eval_20261028.py` 只做 **D1 vs D0**；预注册 §19.2 要求的第二个检验
（**D1 vs 老师 51/96**）若只写在我脑子里，就属于「一条不在自动通路上的断言 = 不存在」。

**新增两件（都只读、都不占 GPU）**
| 件 | 作用 | pid |
|---|---|---|
| `scripts/_r2_d1_vs_teacher_20261028.py` | 配对精确 McNemar：D1（`per_task[].agg` → 尺 v2）vs 老师（`pass_v2_or`） | — |
| `logs/tmp/_mc4/_watch_d1_vs_teacher_20261028.py` | 等 D1 落盘件自己报 `_n_tasks_scored==96 且 _n_incomplete==0` ⇒ 自动跑上一件并落盘 | **13,372** |

**喂靶（用 D0 产物冒充 D1，与已知读数对拍）**
```
★ D1 19/96 = 19.8%   vs   老师 51/96 = 53.1%
  b(D1 独过)=1  c(老师独过)=33  净 -32  单侧 p(D1>老师)=1
```
⇒ 与 `_r2_window_teacher_agg` 那条通路算出的 `b(老师独过)=33 c(D0 独过)=1` **互为镜像** ✓
（两条独立实现给出同一组 b/c，这是我今晚唯一一次「两个通路对上」的自证）。

⚠ 顺带记一个**环境事实**（本窗口踩到两次）：`python` = **3.14.6，且没有 torch/transformers/psutil**；
能跑模型的解释器只有 `C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe`（**3.11.9** · torch 2.6.0+cu124 ·
transformers 5.15.1 · peft 0.21.2 · bitsandbytes 0.50.2）。
⇒ D0 的评测**只可能**是这个 venv 跑的（base 解释器根本 import 不了 torch），**所以链里的 PY 是对的**，
  D0 与 D1 的**量具解释器相同**（这一条原本是我担心的混淆项，实测排除）。
⚠ 但产物里**没有**记解释器/库版本 ⇒ 已把它列进 §19.4 的同一条整改（产物留痕）。

## §33 失败/否定结果的**逐项审计**（任务令 §二 · 抽取面，2026-10-28 03:00）

⚠ 范围 = 本轮抽取面这条线（D0/D1 · 老师基线 · 尺）。每一项给 **结论 / 证据 / 补救方案 / 部署方式 / 归因分类**，
并按 §二.1 的 a（遗漏因素）b（误判）c（连锁）d（干预用尽）四问各答一遍；答「不适用」要写理由。

### §33.0 先写这一条：**闸门曾经过严**，它改写了 §27 的结论

| 项 | 内容 |
|---|---|
| 事实 | `_amount_forms` v2.0 **只**接受「由换算值重建的写法」（`8.06 元`→`8元`），而原文里根本没有 `8元` |
| 后果 | 逐字抄原文的**正确答案**被判红 ⇒ 这些题对**任何**模型都不可答 |
| 实测（新） | 全 379 题面 **72 题**金标自己的 `依据语句` 过不了旧接受集；**本 96 抽样里 20 题（20.8%）** |
| 逐字例 | `exd_0020`：金标 `首个金额_元=8`／单位`元` · 旧接受集 `['8元']` · 原文逐字 `' 8.06 元'`（换回 = 8 元） |
| 修复状态 | **盘上已有**（v2.1，`doc_text` 里的同值 token 也进接受集；docstring 自证：金标喂回本尺 75 题红） |
| 修复的**边界** | 只加「**换算后确实等于金标**」的原文 token ⇒ 不会把错金额放绿（我逐字核过 `int(round(float(tok)*MULT))==gold`） |

**修复对两条臂的影响（同一产物、同一聚合、同一尺，只切 `doc_text` 有无）**

| 臂 | v1 修订后 | v1 修订前 | v2 **判决口径** 修订后 | v2 修订前 | 差 |
|---|---:|---:|---:|---:|---:|
| 老师·滑窗 3 票 | 54/96 | 46/96 | **51/96** | **43/96** | **+8** |
| 学生 D0 | 19/96 | 16/96 | **19/96** | **16/96** | **+3** |

⇒ ⭐ **修尺没有偏袒学生**：差距从 27 题**扩大到 32 题**（老师 43→51，学生 16→19）。
⇒ ⭐ 因此 §27「**不是闸门过严**」这句必须**限定作用域**：它成立于 **v2.1**；
   在 **v2.0** 下本面确实有 **20/96 不可答**。**§27 的结论我没有推翻，我给它加了条件。**

⚠ **§27 为什么没抓到**（准则 29：判据粒度粗于事实粒度）：§27 按「失败理由原文」分桶，
`不含金标金额（取错句）31` 这**一个桶**里同时装着「模型取错句」和「尺根本没法让任何句子通过」——
桶的名字把我自己的尺错**读成了模型错**。⭐ 正确分桶必须先问「**金标自己能不能过**」，再问模型。

**残留风险（已记，未修）**：`_extract_ruler_v2_20261027.py` 在 **import 时**把 v1 `exec_module` 进**自己私有的
`R1`**（模块名 `_extract_ruler_v1`）⇒ 长跑进程内改盘上的 v1 **不会**传进 v2（准则 14：改了文件 ≠ 行为变了）。
本轮我**自己的量具**就栽在这上面（见 §33.4）。

### §33.1 逐项表

| 项 | 结论 | 证据 | 补救方案 | 部署方式 | 归因分类 |
|---|---|---|---|---|---|
| **N1** D0 = 19/96（远低于老师全文 56/96） | 负结果**成立**，不是量具错 | §21/§28：配对自证同序 · 数据隔离 300∩378=0 · 同解释器（base 无 torch） | D1 已训；D2 按预注册 §20 程序选靶 | **重新设计实验**（D0 留作基线，⛔ 不淘汰） | **数据（剂量）+ 维度缺失（无选句训练）** |
| **N2** 聚合上界 = 30/96 | 「聚合能救」被否：**事后按金标挑窗**也只到 30 | §24（构造 + 逐题重排实测） | 无（方向关闭） | **淘汰** | **假设**（聚合是杠杆） |
| **N3** 四条聚合规则全负（R3/R4/R5 净 −9） | 金额锚窗会**丢**信息，单向劣 | §25：**b=0 · c=9** ⇒ 双向夹逼成立（新规则没有独过的题、却独失 9 题） | 无 | **淘汰** | **假设** |
| **N4** 尺严格性 | **v2.1 不过严；v2.0 曾经过严**（20/96 不可答） | §33.0 表 + 72/379 | 已在 v2.1 修；指纹入产物（§19.4） | **条件触发**：改尺必须重跑**所有**臂（§20.2 已写死） | **闸门问题** |
| **N5** 老师 51/96 · 旧读数 210 vs 今天 239 | 漂移根因**已定位**（就是 §33.0 的 v2.1 修订），不再是「未核」 | 本文 §33.0；§28 中三条构造全给 239 | 老师基线**随尺版本重报**为 51/96（滑窗）· 56/96（全文） | **观察池** | **闸门问题（口径漂移）** |
| **N6** 类别剂量缺口 0.27–0.61× | 缺口**测得**；⚠ 但「剂量低 ⇒ 该类别失败多」**未证**（我没有做逐类别失败率的配对） | §30.3 | D2 候选 = 类别分层过采样，**由 §20.1 决定是否立** | **条件触发** | **数据** |
| **N7** 投票不解释差距（+0.3 题） | 否定结论**成立**且可**用于排除** | §31：单票 50/49/53 ⇒ 3 票 ≥2 = 51（+0.3） | 无 | **淘汰**（D2 不必试投票） | **假设**（集成能补） |
| **N8** 预注册 §19.3：7B+QLoRA 打不平 19→51 | 预测已写，**核对点 = D1 出分** | `docs/mc4-r2-extract-prereg-20261027.md` §19.3 | — | **观察池**（到点核对，⛔ 不提前改口） | **容量** |

### §33.2 §二.1 a–e 四问，逐项答

| 项 | a 遗漏因素？ | b 本应成立却被判失败？ | c 连锁效应？ | d 干预用尽？ |
|---|---|---|---|---|
| N1 | **是（部分）**：类别剂量已量；**时间段/数据源维度未量（未核）** | **是**：20/96 闸门不可答（§33.0），修后 19→19 不变不等式 | 窗几何→聚合→尺 三段都量过；**解码预算 k 未动** ⇒ 「k 是不是瓶颈」**未核** | **否**：D1 在跑、D2 未定；投票已排除 |
| N2 | 否（构造已覆盖窗级选择） | 否（上界是**乐观**方向，只会高估） | 否 | **是**（事后按金标挑窗 = 最强干预） |
| N3 | 否（三条规则覆盖锚窗的三种取法） | 否（b=0 ⇒ 没有「被误杀」的题） | 否 | **是** |
| N4 | 否（已扫全 379 题面） | **是 —— 这就是本条本身** | 是：尺错会同时压两条臂（本次实测 +8/+3，**不对称**） | 部分（v2.1 修了金额写法；`*ST 岭南` 空格 7 题 **仍未修**，题级影响 0） |
| N5 | 否 | 否 | 是（旧读数不能与新读数混用） | **是** |
| N6 | **是**：只量了密度比，没量逐类别失败率 | 未知 | 未量 | **否**（D2 未做） |
| N7 | 否 | 否 | 否 | **是** |
| N8 | 否 | — | — | — |

**e 归因汇总**：数据 ×2（N1 部分、N6）· 假设 ×3（N2/N3/N7）· 闸门问题 ×2（N4/N5）· 容量 ×1（N8）· 实现/维度缺失 ×1（N1 部分）。
⭐ **本面没有一条「市场或任务不匹配」** —— 若迟早要下这个结论，必须先有「机制已穷尽」的证据，现在没有。

### §33.3 部署方式汇总（每项只有一种，⛔ 不许含糊）

- **淘汰**：N2 · N3 · N7（三条方向正式关闭，⛔ 不再花算力）
- **重新设计实验**：N1（D1 在跑）
- **条件触发**：N4（改尺 ⇒ 全臂重跑）· N6（§20.1 挑中才立 D2）
- **观察池**：N5（老师基线随尺重报）· N8（D1 出分时核对预测）
- ⛔ **没有被包装成「通过」的项**

### §33.4 我自己这一轮的两条量具错（归因 = 实现，⛔ 不记到模型头上）

1. **把 3 票规则套到 1 票的臂上** ⇒ D0 读出 **0/96**（真值 19/96）。
   本件第一版写死 `len(oks)==VOTES`，而 D0 是**一次**聚合作答。⇒ 它量的是**我的规则**，不是产物。
   **修法**：题级规则按该臂实际票数用（3 票 ⇒ ≥2；1 票 ⇒ 1）。
2. **补丁没到 v2 里** ⇒ 「v2 修订前后差 0」这个**假结论**。
   根因：`_extract_ruler_v2` 私藏一份 v1 副本，我只补了自己那份。⇒ 换个方向读会得出「修尺无影响」。
   **修法**：两处都补（`R1` 与 `R2.R1`）—— 改完 v2 立刻出现 +8/+3，与 v1 侧同向同量。
   ⭐ 这一条同时是**尺的架构隐患的实证**：任何人补 v1 而不知道 v2 有副本，都会读到「没变化」。


## §34 全生命周期 16 面 · 本轮（D1 训练期）逐条（任务令 §五，2026-10-28 03:01）

⚠ 分母 **16 面**（旧「15 面」表漏了用户点名的 `硬件/拓扑`，订正见 `docs/lifecycle-face-census-20261018.md` §复核㉝）。
⚠ 每面 8 列（周期/负荷/回滚/评估节点/峰值/防退化/观测/失败模式）的**权威版**仍在
`docs/marathon/A6-lifecycle-four-layer-20261022.md`；⭐ **本节只写「本轮有没有动它、动了什么」**，
⛔ 不复制旧结论充数（复制会把「没变」写成「又验了一遍」）。

| # | 面 | 本轮判决 | 本轮**实际发生的事**（证据） | 下一动作 |
|---|---|---|---|---|
| 1 | 设计 | 实测（不变） | 未触碰。D2 的**选靶程序**已预注册（§20），但靶**未定** ⇒ 设计决策押后到 D1 出分 | D1 出分后按 §20.1 走分支 |
| 2 | 蒸馏 | 外部（不变） | 未触碰：本面是**训练**臂，不是蒸馏臂 | — |
| 3 | 部署 | 实测（不变），**本轮首次全自动串联** | 链 `pid 19724`（等 manifest → 分块评 D1 → D1 vs D0 → diff）+ 守 `pid 13372`（等 D1 齐 → D1 vs 老师）⇒ 训练结束后**无人值守**也能出两条配对判决 | ⚠ 两者都**不重启**训练（有意）：训练真死只报警 |
| 4 | 结构 | 实测（不变） | 未触碰（7B + QLoRA r16/α32，配置冻结在 `_ckpt/STATE.json:key`） | — |
| 5 | 语料构建 | 实测（不变） | 未触碰；D2 若走「类别分层过采样」，重抽窗仍从**同一份** `corpus_snapshot.jsonl`（零新标注） | 待 §20.1 分支 |
| 6 | 对齐/RLHF | 收线（不变） | 未触碰 | — |
| 7 | 推理/解码 | 实测（不变） | 未触碰：本轮所有臂共用同一解码设置；**k 未做消融** ⇒ 「k 是不是本面瓶颈」**未核**（§33.2 N1 c 列） | D2 之前若要动 k，必须先预注册 |
| 8 | **评测/课程** | 实测（不变）· ⭐ **本轮抓到并定位一条已修缺陷** | §33.0：尺 v2.0 让 **20/96 不可答**（金标自己的句子过不了）；v2.1 已修；同一产物切换后 **老师 43→51 · D0 16→19**（差距 27→32，**修尺放大差距**） | ①D1 出分后用**同一把尺**重判 ②改尺必须**全臂重跑**（§20.2 已写死） |
| 9 | 上下文/记忆 | 实测（不变） | 未触碰（本轮是抽取任务，无 RAG） | — |
| 10 | 量化/压缩 | 实测（不变） | 未触碰；D1 走 QLoRA NF4 训练，**不是**推理期量化对比 | — |
| 11 | 持续学习/抗遗忘 | 实测（不变） | 未触碰；⚠ 本面**没有跨臂遗忘监测**：D1 只在抽取题上评，**没测**它是否损害 K 层能力 | ⭐ **待办**：D1 出分后必须补一次 K 层抽样（否则「没退化」是未核） |
| 12 | 多模态 | 收线（不变） | 未触碰 | — |
| 13 | 安全/护栏 | 半实测（不变） | 未触碰 | — |
| 14 | 服务化/观测 | 实测（观测半，不变）· ⭐ **新增一条失效模式** | 哨兵 v1 在 02:40 假警报后**自己退出**，把唯一的监视器带走 ⇒ v2 自校准（阈值 = max(2.5×实测断点间隔, 25 min)）且卡死**不退出**。已喂三靶（活 pid + 新 STATE ⇒ 不报警） | 保持 v2；⚠ v2 只观察、不重启 |
| 15 | **版本管理** | 实测（不变），**但承重件仍未入库** | 两份尺 `git status` = **`??`（untracked）**；D0 产物**没有** ruler 指纹键（写于 §19.4 之前）；新产物已有 `_ruler_sha256`。本轮把全量指纹记进本台账（下方） | ⛔ **我没有 commit**（harness 规则 + 用户 2026-10-17 选择暂挂）⇒ **待用户裁** |
| 16 | 硬件/拓扑 | 部分（不变） | 单卡 4060Laptop（8188 MiB）⇒ **GPU 任务串行**：D1 独占 03:00–≈10:50，其余全部走 CPU | — |

**版本管理面本轮新增的可核对指纹**（⚠ 前缀会漂移，**全量**在此；重算：`sha256sum <文件>`）

```
_extract_ruler_20261027.py    cd753bd1a350a7d223a4653263a29608fd5a2b8ce38f60d54d877314190ac7d6  (mtime 10-27 18:11 = v2.1 修订)
_extract_ruler_v2_20261027.py 2265a34ee247de88a8f0f5868379873aa4acd49773a72f8dac77e48933cc30c7  (mtime 10-27 12:59)
```

⇒ ⭐ **这就是「判据不在版本控制里」的临时替代**：文件丢了不能恢复，但**被改过**能立刻发现（比没有强，⛔ 不叫可复现）。
⚠ 而且它挡不住**已经发生**的那次漂移（210→239）：那次改动**早于**本条记录，我只有产物侧证据（§28/§33.0）把它追回来。

## §35 本轮五阶段研究循环（任务令 §七）+ 任务队列与调度理由（§三.2/§三.3）

### §35.a 初始思考与假设（本轮 = D1 训练期这一轮）

**H1**：抽取面「学生 ≪ 老师」的主体是**模型读不出**，不是聚合算法差。
　判据：若聚合是瓶颈，事后按金标挑窗应能大幅提高 ⇒ 实测上界 **30/96**（+11）。
**H2**：差距会在**逐字段**上高度集中，因此单点修复有可观收益。
　判据：逐字段表 + 「只差这一个字段」题数（§30）。
**H3**（本轮新增，由 H1/H2 逼出来）：**尺本身可能是差距的一部分**。
　判据：把**金标自己**喂回尺，若判红 ⇒ 该题对任何模型不可答（准则 10 的自证形态）。

### §35.b 外部检索与工具验证

- 本轮**没有**为 H3 做新的外部检索。**理由（⛔ 不是省事）**：H3 是**本仓尺的实现级**问题，
  外部文献无法判定「金标金额 `8元` 是否出现在这篇公告里」；能判它的只有**确定性工具**（金标自喂 + 逐字 token 核对）。
  外部检索在**上一轮**已覆盖本面的方法论部分（QLoRA/7B 抽取能力上限、配对检验选型），本轮无新增外部问题。
- **工具验证（本轮的替代通路，强于文献）**：
  ① 金标自喂 ⇒ 379 题里 **72 题**判红；② 96 抽样里 **20 题**；③ 逐字复核 `exd_0020`（金标 8 元 / 原文 `8.06 元` / 换回同值）。
  ⚠ 三条都**不是推断**，是当场跑出来的读数。
- ⚠ 外部检索的**缺口**照写：本面没有「7B+QLoRA 在中文公告结构化抽取上的公开 SOTA」对照 ⇒
  「19/96 是不是这规模模型的正常水平」**我不知道**（未核）。这会影响「该不该继续投本面」的判断，记在这里。

### §35.c 二次思考与实验设计

- 由 ①②③ 得出：**先修尺、再判模型**。修尺已由前一轮完成（v2.1），本轮只做**归因**，不改尺。
- 设计：同一产物 × 同一聚合 × 只切 `_amount_forms` 的 `doc_text` 有无 ⇒ 干净的**单变量对照**。
- ⚠ 设计上踩到两个坑（都已记 §33.4）：票数规则错、补丁没进 v2 私有副本。

### §35.d 多角色红队（本轮实际提出的反对意见与处置）

| 角色 | 反对意见 | 处置 |
|---|---|---|
| 统计 | 「老师 3 票 vs 学生 1 次」是**协议差**，不是能力差 | ✅ 已用**同协议**量老师（滑窗 3 票 = 51/96），并证明投票只值 +0.3 题（§31） |
| 数据 | 「训练文档泄漏进评测」 | ✅ 实测 300∩378 = **0**（§30.2） |
| 评测 | 「尺可能过严/过松」 | ✅ **过严已证实**（20/96，已修）；过松方向：金额 token 必须**同值**才进接受集（逐字核过） |
| 训练 | 「ETA 估错三次，成本声明不可信」 | ✅ 已把「必须用最后一个完整断点区间」写进预注册 §20.3 |
| 部署 | 「自动通路若 silently 失败等于没有」 | ⚠ **部分未解**：两条自动通路只在**落盘齐全**时才判；超时只 ALERT、⛔ 不判（有意），但**没有人会收到那个 ALERT**（只在日志里）⇒ 记为**已知缺口** |
| 安全 | 「改尺 = 事后挑口径」 | ✅ 改尺发生在 D0 出分**之前**（18:11 vs 01:04），且对所有臂一致；本轮只归因不改尺 |

### §35.e 最终裁决 / 执行 / 记录（本轮）

1. **裁决**：§33 的 8 项否定结果逐项定性完成；**没有一项被包装成通过**。
2. **执行**：不改尺、不改训练、不重启任何被收割的进程；只新增**只读**诊断件（`_drift_attr_20261028.py`）。
3. **记录**：§33（审计）· §34（16 面）· §35（本文）· 三份全部 append-only。
4. **下一轮**：等 D1 出分 ⇒ 三条读数（D1 vs D0 / D1 vs 老师 / 逐题 diff）⇒ §20.1 选靶。

### §35.2 任务队列与优先级（§三.2）

| 优先级 | 任务 | 前置 | 资源 | 预算/停止条件 | 失败快停 |
|---|---|---|---|---|---|
| P0 | D1 训练收尾 | — | **GPU 独占** | ETA ≈10:50（386−80 步 × 最后区间 93.7 s/step） | 哨兵报 stall ⇒ 人工看，⛔ 不自动重启 |
| P0 | D1 评测（96 题 × 16.5 窗） | P0 | GPU | ≈90 min（D0 实测外推） | 落盘件自报 `_n_incomplete>0` ⇒ 不判 |
| P1 | D1 vs D0 / D1 vs 老师 / 逐题 diff | 上一行 | CPU | 分钟级 | b/c 与 §32 的镜像对不上 ⇒ 停 |
| P1 | §20.1 选靶（D2 或「不立 D2」） | 上一行 | CPU | 一条命令 | `only_F < 5` ⇒ 不立 |
| P2 | D1 的 K 层抽样（§34 #11 的未核项） | D1 出分 | GPU | 待定 | — |
| P2 | 待用户裁：`web_server` 重启 · 公告回补（540/684）· 尺入库 | — | — | — | ⛔ 我不自行重启（曾被内存收割） |

**调度理由（§三.3）**
- **GPU 串行**：单卡，D1 独占。本轮所有工作（审计/统计/文档）**零 GPU、零 API**。
- **API 静默时段**：北京时间 09:00–12:00 / 14:00–18:00 ⇒ 老师的 96×3 次调用**已全部在夜间完成**，不在窗口内。
- **内存压力**：任何被收割的后台进程**我都不自行重启**（harness 明令）；本轮只起前台短进程。


### §35.3 外部检索（补做，2026-10-28 03:02）—— ⚠ 结论是「查不到可对标数」，⛔ 不是「没有先例」

我在 §35.b 里写了「本面没有 SOTA 对照」。**补做了一次检索**，结论要说准：

| 找到的 | 它量的是什么 | 能不能拿来给 19/96 定「正常水平」 |
|---|---|---|
| ICE-FLARE / ICE-INTERN-7B（中英双语金融基准，含抽取任务） | 「加抽取任务训练 ⇒ 能力增益最大」这一**训练结论** | ⛔ 不能：它没有给出**逐字段严格匹配**下的绝对值 |
| Qwen2.5-7B + QLoRA 做 FinQA 程序生成（Mr-Rosen） | Execution Acc **59.90%** / Program Acc **55.97%** | ⛔ 不能：**英文**·答案空间是程序·无「逐字原文+必须含金额」约束 |
| Open-FinLLM 综述里的 XBRL 抽取 | 报 **>98%** | ⛔ 不能：XBRL 是**模板填槽**，且是**单值**抽取；本面 7 字段 + null 纪律 + 依据语句子串 |

⇒ ⭐ **本轮仍不能回答「19/96 是不是 7B 这个规模在该任务上的正常水平」。** 记为**未核**（⛔ 不写成「模型容量不够」当结论）。
⇒ 但有一条**弱**推论可以留：同规模模型在**更宽松的抽取契约**下能到 56–60%（FinQA）或 >98%（XBRL），
　 而本面契约（逐字子串 + 金额同值 + 枚举 + null 纪律）显著更严 ⇒ **「19.8% 是尺的严格性造成的」这个假设没有被排除**，
　 只能在**同一把尺**下做臂间比较（本轮所有比较都是这样做的），⛔ 绝对水平不可跨基准读。

来源：
- [ICE-FLARE / ICE-INTERN-7B（OpenReview）](https://openreview.net/attachment?id=Wbz3H4WIvc&name=pdf)
- [Qwen2.5-7B FinQA RAG + QLoRA（Hugging Face）](https://huggingface.co/Mr-Rosen/Accuracy-Is-Not-Enough-FinQA-RAG-QLoRA)
- [Open-FinLLMs 综述](https://www.emergentmind.com/topics/open-finllms)
- [QLoRA 原论文（NeurIPS 2023）](https://papers.nips.cc/paper_files/paper/2023/file/1feb87871436031bdc0f2beaa62a049b-Paper-Conference.pdf)

### §33.5 把 §33.2 里那格「解码预算 k 未核」**当场量掉**（2026-10-28 03:02）

§33.2 的 N1 c 列写着「k 未动 ⇒ 是不是瓶颈**未核**」。等待 D1 的空档量了，结论**两边都有**：

**学生侧（D0，1587 个窗，`_max_new=1024`）—— ⛔ k 不是瓶颈**

| 读数 | 值 |
|---|---|
| 窗数 / err | 1587 / **0** |
| 响应字符长度 | min **117** · p50 **133** · p90 180 · p99 254 · **max 355** |
| 不以 `}` 结尾 | **0** |
| JSON 解析失败 | **2（0.13%）** |

⇒ 逐窗作答只有百来字符，离 1024 token 的墙**远得很**。
⇒ ⭐ **记忆里那条「解码预算 k 是一台假阴性机器」（同 adapter 只改 k：acc 9.38%→89.73%）**——
   **在这张面上不成立**。它是**任务特异**的：那条读数的任务答案长、含推理；本面答案是**短 JSON**。
   ⛔ 不许把那条教训套到这里，也⛔ 不许因为它在这不成立就说那条教训是错的（作用域 = 任务形态）。

**老师侧（4761 个窗，`max_tokens≈4096`）—— ⚠ 有 0.78% 被截断，方向**对老师不利**

| 读数 | 值 |
|---|---|
| 截断窗 (`finish=length`) | **37 / 4761 = 0.78%** |
| 受影响题 | **21 / 96**（其中 3 题各有 3 个截断窗） |

⇒ 截断窗的 `fields` 多半残缺 ⇒ 那几票的聚合变差 ⇒ **老师的 51/96 是下界**，
   ⇒ 因此 **32 题的差距没有被「老师被截断」夸大**，反而可能被**低估**。
   ⚠ 我没有去「补跑」那 37 个窗：那会让老师换协议（重跑的温度/上下文不同），**不划算且破坏同协议**。

**修法（对本面）**：⛔ 不需要调 k。⭐ 但**D1 的评测必须用同一个 `_max_new=1024`**（链已如此），
否则 D1 与 D0 之间就多了一个变量。
⚠ 唯一保留的未核：**老师侧的 4096 与学生侧的 1024 本身不同** —— 但两侧都**没触顶**（学生 max 355 字符，老师截断仅 0.78%），
所以它不是本轮任何比较的混淆项。

## §36 ⚠ **公告类型的金标与题面规则是两套**（20/96 不可由契约推出）—— 这笔账必须记在 **D2 定靶之前**（2026-10-28 03:04）

工具：`logs/tmp/_mc4/_type_contract_20261028.py`（只读 · ⛔ 不改金标 · ⛔ 不改尺）。

### §36.1 缺口

- 题面（`FIELD_RULE_TEXT` 第 3 条，逐字）：「判定依据 = **【公告标题】**里出现的第一个命中词，命中顺序按上面这个列表的顺序；都不命中 = 其它。」
- 金标（`gold_of` `:87-90`）：`if any(k in title for k in KW[cand])`，而 **`KW` 是一张关键词表，题面里从头到尾没有出现过**：
  `产品与资质 ← 注册证书/批准/认证/资质/许可` · `风险提示 ← 风险提示/异常波动/退市风险/警示` ·
  `资产重组 ← 重组/购买资产/重大资产/收购` · `业绩与财务 ← 业绩/年度报告/…/利润分配/分红` 等。
- ⇒ 一个**只按题面**作答的模型，在标题写「…药品**注册证书**的公告」时只能答「其它」，而金标是「产品与资质」。

| 读数 | 值 |
|---|---|
| 金标 ≠ 题面规则解 | **全 59/379** · **96 抽样 20/96（20.8%）** |
| 老师「只差公告类型」且答的正是题面规则解 | 9 题 |
| 学生 D0 同上 | 4 题 |

### §36.2 敏感性（⚠ 不是新判决）：把该字段换成「题面规则解」再判一遍

| 臂 | 现行金标 | 换成题面规则解 | 升 | 降 | 净 |
|---|---:|---:|---:|---:|---:|
| 老师·滑窗 | 51/96 | **52/96** | 8 | 7 | **+1** |
| 学生 D0 | 19/96 | **20/96** | 7 | 6 | **+1** |

⭐ **翻转 15 题 / 13 题，净只有 1 题** —— 这正是「翻转总数是噪声、净差才是效应」的教科书例子。
⇒ 结论要分两句说（⛔ 不许合成一句）：
1. **对两臂的配对比较：无实质影响**（各 +1，方向一致）⇒ §21/§28/§30 的**臂间**结论**不被动摇**。
2. **对该字段的通过率：不可读作能力**。两个臂各自都在「按题面」与「按隐藏表」上分裂；
   老师并不比学生更懂契约，它只是恰好命中隐藏表的次数多。

### §36.3 第二类缺陷（同字段，另一个机制）：字面匹配漏掉自然写法

例：`第九届董事会第十次会议决议公告` —— 枚举值是「董事会决议」，标题里**没有**这个连续串
⇒ 题面规则解 = 其它，`KW` 也 = 其它，金标 = **其它**。而任何人类都会答「董事会决议」。
⇒ 学生这 13 题「答错」里，至少有若干是**金标错而不是模型错**（我只逐字读了 4 条标题就 4/4 成立 ⇒ ⚠ 未全量核）。

### §36.4 ⭐ 对 D2 的**决策后果**（这是本节存在的理由）

§20.1 的分支写着：**F = 公告类型 且 only ≥ 5 ⇒ D2 = 类别分层过采样**。
⚠ 按上面的实测，这条路会把 D2 变成「**训练模型去背那张没写在题面里的关键词表**」：
在评测上分数会涨，涨的却不是能力 ⇒ 触碰红线（评测污染 / 虚假归因）。

⇒ **本节的裁决建议（已写进预注册 §21，⛔ 不是事后改口，D1 尚未出分）**：
1. **公告类型 从 D2 候选里剔除**，无论 §20.1 算出 `only_F` 是多少。
2. 该字段的**所有历史读数**加一行注释：「含 20/96 契约缺口，字段级通过率不可读作能力」（⛔ 不改数）。
3. 若将来要修，只有两条正路，且**都必须先预注册**：
   ① 把 `KW` 表写进题面（改任务契约）· ② 把金标改成题面规则解（改金标）。
   任一条落地后 **必须重跑所有臂**（§20.2），⛔ 不许只重跑实验臂。

⚠ **局限（照写）**：本节没有重跑 D1；D1 出分后必须用同一把尺 + 同一金标再核一次，
确认它的公告类型表现**不是**靠命中隐藏表得来的。

### §36.5 第三类：**题面规则本身把语义正确的答案判红**（13 题逐条读过标题）

学生 D0 在这个字段上「金标 = 题面规则解、模型答错」的 13 题，我逐条读了标题：

| 类 | 题数 | 例 | 判断 |
|---|---:|---|---|
| 模型答「董事会决议」，金标「其它」 | **8** | `第九届董事会第四次会议决议公告` · `2026年第四次临时股东会决议公告` · `第六届董事会独立董事专门会议2026年第三次会议决议` | ⭐ **任何人类都会答「董事会决议」**；金标判「其它」是因为枚举串是「董事会决议」而标题里是「董事会第十次会议决议」，**连续串不存在** |
| 模型答「对外投资」 | 4 | `关于使用闲置自有资金进行委托理财的公告` · `关于为控股子公司提供担保的进展公告` | 可争：规则里没有这两类，模型在**外推** |
| 模型答「关联交易」 | 1 | `…对控股子公司提供财务资助的核查意见` | 模型外推，金标「其它」站得住 |

⇒ ⭐ **这个字段同时被两套东西扭曲**：
1. **隐藏表**（20/96）：金标比题面多认一批词；
2. **字面匹配**（≥8/96）：题面比语义少认一批词（`董事会…会议决议` / `股东会决议`）。
⇒ **合计 ≥28/96（29%）的题，答案不由「会不会分类」决定，而由「站哪一套」决定。**
⇒ 这**不是**尺松/尺紧的问题，是**契约本身自相矛盾**：它奖励「机械照抄一个错误的字面规则」。

⚠ 措辞边界（⛔ 别再往下推）：这只说明**本字段**不能用来衡量能力；
　 **不说明**整个抽取面不可用 —— 其余六个字段的契约一致性已核（预注册 §21.4）。
　 也**不说明**模型「分类能力强」—— 那需要一把语义正确的尺，而我没有造过。

## §37 状态快照（任务令 §一.2，2026-10-28 03:05）

| 项 | 内容 |
|---|---|
| **目标** | 金融域蒸馏/训练出**超越老师**的 LLM（推理除外）；交付须可复现、可审计、可迭代 |
| **在跑** | ① D1 训练 `pid 12208`（**80/386** opt_step · 最后区间 93.7 s/step · ETA ≈10:50）② 评测链 `pid 19724`（等 manifest）③ 老师配对守护 `pid 13372` ④ 哨兵 v2 `pid 16460`（12/25 分钟 idle，正常） |
| **阻塞点** | **GPU 单卡被 D1 独占** ⇒ 任何需要模型的验证都得等。本时段只能做 CPU/文本侧的测量与记录 |
| **上次结论** | D0 = **19/96**（v2 判决口径）· 老师滑窗 **51/96** · 老师全文 **56/96** · 配对 b(老师独过)=33 / c(D0 独过)=1 |
| **本轮新增结论** | ① **尺 v2.0 曾使 20/96 不可答**（已修，修后差距 27→32，**放大**了差距）② **公告类型 ≥28/96 的答案由「站哪套契约」决定**（隐藏表 20 + 字面匹配 8）⇒ **已排除出 D2 候选**（预注册 §21）③ **解码预算 k 不是本面瓶颈**（学生逐窗最大 355 字符 / 1587 窗全部正常收尾）④ 老师 0.78% 窗被截断 ⇒ 51 是**下界** |
| **待办** | ① 等 D1 出分 → 三条读数 → §20.1/§21 选靶 ② D1 的 **K 层抽样**（否则「没退化」是未核）③ 回填 §15.4/§28.2 的 `elapsed` ④ **待用户**：`web_server` 重启 · 公告回补 540/684 · 两份尺是否入版本控制 |
| **风险** | ① 两条自动通路的 ALERT **只在日志里**，没人会收到 ② 尺未入库：被改能发现（sha 在 §34），**丢了不能恢复** ③ 若 D1 不涨，本面只剩 D2 一次额度（§20.3 停两臂即停） ④ 「19/96 是否该规模正常水平」**仍未核**（§35.3） |
| **红线遵守** | 未用未来数据 · 未改冻结语料 · 未改金标 · 未改尺（只归因）· 未把负结果写成通过 · 未重启被内存收割的进程 |
