# 老师 bar（deepseek-flash）冻结哈希 —— 判据 B 的比对靶

> **追加件**（2026-10-16）· ⛔ **不改**冻结预注册 `docs/mc4-magnet-v2-prereg-20261016.md`
> （其 `:140` 逐字：「⛔ 本件落盘后，**语料 / 尺 / 生成器 / 本预注册** 一律视为冻结：后续任何改动都是**新预注册**」）。
> 本件**只补登记**一个此前**不在任何冻结清单里**的证据件的哈希 —— 它对预注册的**判决口径一字未动**，故不构成新预注册。

## 1. 登记对象

| 件 | 路径 | 字节 | sha256（全） | sha256[:16] |
|---|---|---|---|---|
| 老师 bar（deepseek-flash） | `logs/tmp/_mc4/hard_ruler_v2/deepseek-flash_teacher.json` | 185,782 | `de04a7b42069b56ac05cc8a38ec3a13f72f1c1a6a07b359ffdfd9f33b361babb` | `de04a7b42069b56a` |

- 登记时刻盘上 `mtime` = `2026-10-16T21:14:23`（本件写入前读自 `stat`）。
- ⚠ 该件位于 `logs/tmp/_mc4/`（**gitignored**，不入库）；**入库存的是本哈希登记件** —— 与冻结预注册 `.sha256` 登记 `hard_ruler_v2/tasks.jsonl`（同样在 gitignored 的 `logs/` 下）**同一模式**。

## 2. 为什么此刻补（审计 §8.4 · 用户 2026-10-16 授权）

- **判据 B**（「在领域内超越老师」）的**唯一参照数**来自本件：`contract_collq` `ok=17 / n=72` ⇒ `t_acc = 0.2361`（审计 §16.2 用与裁决器**同一个** `rate()` + 同一 `sub_axis` join 实测复算）。
- 而本件**不在**预注册 §7 冻结清单里（清单只列 `magnet_corpus_v2/*` · `hard_ruler_v2/tasks.jsonl` · `hard_ruler_v2/META.json` · 两个生成器）⇒ 参照靶此前**不可复验**：⚠ 若它被改动，判据 B 会比错靶而**无任何告警**。

## 3. 复算（可复跑 · 一行）

```bash
python -c "import hashlib;print(hashlib.sha256(open(r'logs/tmp/_mc4/hard_ruler_v2/deepseek-flash_teacher.json','rb').read()).hexdigest())"
# 期望（逐字）：de04a7b42069b56ac05cc8a38ec3a13f72f1c1a6a07b359ffdfd9f33b361babb
```

## 4. ⚠ 边界 / 未做

- ⛔ **未**把本件并进冻结预注册的 `.sha256` —— 那会**改冻结证明本身**（按 `:140` 需开新预注册）。本件是**旁挂登记**，非并入。
- ⛔ 本件**不改**任何判决、阈值、口径。
- ✅ 哈希值**由本窗自算**（准则 02：不复述审计里的 `[:16]`）；`185,782 B` 与审计所记一致。
