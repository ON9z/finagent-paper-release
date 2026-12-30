# R2 第二段（`v5` @ `seed 20261020`）—— **开跑命令固定件**

- 写于 **2026-10-31 22:16**（`date` 当场读；同一时刻 R2 训练在跑，GPU 7875 MiB / 100%）
- 触发条件：`docs/audit-20261031/r2-ruling-20261031.md` §3 —— `F_P ≤ 3` ⇒ **第二段立刻起**
  （判据逐字：「**SEED-NOISE-SMALL** | `F_P ≤ 1` | …第二段开（`v5` @ `seed 20261020`）」/「**UNJUDGED-BAND** | `F_P ∈ {2,3}` | …第二段**照跑**」）
- ⛔ 本件**不**产生判决，只把「跑什么、用哪份语料、怎么评」钉死
  —— 原因是：裁决要求起第二段，而**盘上没有任何一处写着它的命令**；到 03:30 临场手搓 = 最可能搓错的一刻。

---

## 1. ⚠⚠ 先钉这条：这里的「v5」**不是** `corpus_v5`

盘上有**两个**都叫 v5 的语料，README 层面的说法会把人带到**错的**那一个：

| 候选 | 路径 | 是什么 | 用于本段？ |
|---|---|---|---|
| A | `logs/tmp/_mc4/magnet_corpus_v5_axes_20261026` | **v6 判据的 v5 基线 19/33 的语料** | ✅ **是这一个** |
| B | `logs/tmp/_mc4/corpus_v5` | 2026-10-11 那个 v5 sweep（`run_v5_arm.sh` 用） | ❌ ⛔ 不是 |

依据（⛔ 不是我记得，是那个臂自己的 MANIFEST 写的）：
`logs/tmp/_mc4/arms_v5_20261026/s20261019/TRAIN_MANIFEST.json`
→ `"corpus": "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"` · `n_train 1212` ·
`config {r16, alpha32, dropout 0.05, seq 1024, lr 1e-4, epochs 3, grad_accum 16, warmup_ratio 0.03, seed 20261019}`。

语料指纹**当场复验**（2026-10-31 22:16，与 MANIFEST 的 `corpus_sha256` 逐位比）：

| 文件 | MANIFEST | 盘上（**文本模式**，⛔ 非 `read_bytes`） | |
|---|---|---|---|
| `tasks.jsonl` | `68752dfbed4ee200…` | `68752dfbed4ee200…` | MATCH |
| `y_hard.jsonl` | `ecc64b1e81cdc700…` | `ecc64b1e81cdc700…` | MATCH |
| `train_prompts.jsonl` | `478879c8adc1376b…` | `478879c8adc1376b…` | MATCH |

⚠ **方法注**：我第一次用 `read_bytes()` 算，三个全 MISMATCH —— 那是**我的尺子错**，不是语料错。
`mc4_qlora_train._sha()` 哈希的是 **`read_text()` 之后的 str**（CRLF→LF 已归一），
`_ckpt_mismatch` 用的是**同一份计算**（`:520` 逐字）。⇒ 复核语料指纹**必须走文本模式**，否则每次都会假报「语料被换了」。

---

## 2. 开跑前的四条前置（⛔ 少一条就停，不「先跑着看看」）

1. **第一段的 `F_P` 已落盘且 `≤ 3`** —— 读 `logs/tmp/_mc4/p_group_flips_20261031.json` 的 `F_P.flips`。
   ⛔ `≥ 4` ⇒ 本文件**整份作废**，GPU 转「扩 n」（裁决 §3 第一行）。
2. **GPU 空闲** —— `nvidia-smi --query-compute-apps=pid,name --format=csv` 列空，
   且 `Get-CimInstance Win32_Process -Filter "Name='python.exe'"` 里无 `mc4_qlora_train.py` / `_eval_magnet_arm.py`
   （⚠ 用正向过滤 + 打印命令行，⛔ 不用子串 `-match`：它会匹配到查询自己）。
3. **`--out` 目录不存在** —— `logs/tmp/_mc4/arms_v5_r2_20261031/s20261020`。
4. **可用内存 ≥ 10.0 GiB** —— 与 `_r2_chain_20261031.py` 的 G6 同一件量具（`psutil.virtual_memory().available`）。
   ⚠ 这条地板只挡**起跑**，挡不住跑中死亡（见 `r2-kill-rootcause-20261031.md` §5）。

---

## 3. 命令（逐字照抄，⛔ 不夹带任何 `--resume`）

```bash
cd /c/Users/<USER>/finagent
PYV="C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
AUXPY="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"

# ① 训练（≈ 227 × 72.1 s ≈ 4.55 h；与 v5 基线唯一差别 = seed）
"$PYV" -X utf8 logs/tmp/_mc4/run_seed.py 20261020 \
    logs/tmp/_mc4/arms_v5_r2_20261031/s20261020 \
    --corpus logs/tmp/_mc4/magnet_corpus_v5_axes_20261026 --epochs 3

# ② MANIFEST 闸（⛔ 不接受「rc=0 就够了」，要 seed 对得上）
"$AUXPY" -X utf8 logs/tmp/_mc4/_manifest_gate_20261031.py \
    --arm logs/tmp/_mc4/arms_v5_r2_20261031/s20261020 --expect-seed 20261020

# ③ 评测（≈ 41 min；⚠ `--max-new 4096` 必须与 R1/R2/基线**同档**，否则不是配对量）
"$PYV" -X utf8 logs/tmp/_mc4/_eval_magnet_arm.py \
    --arm logs/tmp/_mc4/arms_v5_r2_20261031 \
    --seed 20261020 --tag tc1095v5r2 \
    --corpus logs/holdout/tc1095_run_20261026 \
    --outdir logs/tmp/_mc4/evals_v5_r2_20261031 \
    --max-new 4096
# ⇒ 产物 logs/tmp/_mc4/evals_v5_r2_20261031/s20261020_tc1095v5r2_arms_v5_r2_20261031.json
# ⚠⚠ `--arm` 给的是【父目录】，⛔ 不是 `…/s20261020` —— 脚本 `:246` 自己会拼 `f"s{seed}"`；
#    给叶子目录会解析成 `…/s20261020/s20261020` ⇒ rc=2（"adapter 缺"）。R2 链用的也是父目录。

# ④ 配对读出（⛔ 主判决量 = 裁决 §3 写的那个 |Δ(v6_s2 − v5_s2)|）
"$AUXPY" -X utf8 logs/tmp/_mc4/_p_group_flips_20261031.py \
    --a logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json \
    --b logs/tmp/_mc4/evals_v5_r2_20261031/s20261020_tc1095v5r2_arms_v5_r2_20261031.json
# ⇒ F_P.n=33 · ok_a（v6_s2 的 P 组通过数）· ok_b（v5_s2）· flips（= b+c）
#    |Δ| = ok_a − ok_b。⚠ 工具输出的是【整组】读数，⛔ 它不判「稳定效应」，判决仍在人/裁决文件
```

⚠ 第 ④ 步的 `--a` / `--b` 文件名在 R2 评测跑完后**当场 `ls` 核一遍**再照抄：
`_eval_magnet_arm.py:266` 的产物名 = `s{seed}_{tag}_{Path(--arm).name}.json`，
`--arm` 的**末段**（`s20261020`）才是那个 `arm_name`，⛔ 不是父目录名。

---

## 4. 为什么这四步就够（口径对得上）

- **训练**：`run_seed.py` 只把 `CONFIGS['full']['seed']` 换掉，再**原样调** `mc4_qlora_train.main()`
  ⇒ 超参/loss 遮罩/题面源/落盘清单与 v5 基线**逐字相同**（本件 §1 已核 config 字典相等，除 seed）。
  `CONFIGS['full']` 当场读出 = `{r16, alpha32, dropout 0.05, seq 1024, lr 1e-4, epochs 3, grad_accum 16, warmup_ratio 0.03}` —— 与 MANIFEST 一致。
- **评测**：v5 基线的评测件 `evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json` 自记
  `corpus = logs/holdout/tc1095_run_20261026` · `max_new_tokens = 4096` · `corpus_n = 1095`
  ⇒ 第二段用同一份题、同一预算 ⇒ `|Δ|` 才是配对量。
- **读出**：`_p_group_flips_20261031.py` 的判决域 = `is_distract()` 族（n=33），与 §49.2 的 P 组是同一个分母。

---

## 5. GPU 归属已写进排队壳（2026-10-31 22:20 补写；⛔ 本行原写「22:18 加」= 我凭记忆写的，文件 mtime 实测 `_fp_gate_20261031.py` 22:17:34 · `_queue_batchform_gated_20261031.sh` 22:17:47）

22:16 的锚点块里我写的是「把闸做成 `F_P` 感知 = 新增守卫，⛔ 不擅自动手」。
**22:18 改了口径并已执行**，理由：`gpu-owner-after-r2-chain-20261031.md` §3-3 已经把
「`F_P ≤ 3` ⇒ 第二段拿卡 / `F_P ≥ 4` ⇒ 重开门壳」**写成裁决**；把它读出来照做，是**执行裁决**，
⛔ 不是新造一条阈值（阈值 4 在 `r2-ruling-20261031.md` §3 里，本件没有新增任何数）。

落点两处：

1. `logs/tmp/_mc4/_fp_gate_20261031.py` —— 读 `F_P` 件，三条同时满足才 `ALLOW`（rc=0）：
   件存在 · `b` 路径含 `evals_v6_r2_20261031`（防拿到上一轮 R1-vs-v6 的旧件）· `flips ≥ 4`。
   其余一律 `BLOCK:<原因>` rc=3（**失败即不放行**）。
2. `logs/tmp/_mc4/_queue_batchform_gated_20261031.sh:31+` —— R2 链退出后先跑它，rc≠0 就 `exit 0`，⛔ 不 `exec` 内层队列。

**自证（⛔ 不是「我以为它会红」）**：

| 喂进去的样本 | 结果 | rc |
|---|---|---|
| 文件不存在 | `BLOCK:缺件 …` | 3 |
| 旧件（`b` = `evals_v6_20261030/…`） | `BLOCK:旧件 …` | 3 |
| 本次形状但 `flips=0` | `BLOCK:F_P.flips=0 < 4` | 3 |
| 本次形状但 `flips=3` | `BLOCK:…=3 < 4` | 3 |
| 本次形状 `flips=4` | `ALLOW:F_P.flips=4 >= 4` | **0** |
| 缺 `F_P` 键 | `BLOCK:F_P.flips 不是整数（None）` | 3 |

壳级联调（把 `LOG`/`INNER`/`PS` 三个常量换掉再跑，其余**逐字相同**）：
- 负控（**真**的 `p_group_flips_20261031.json`，现内容是 21:28 那次 R1-vs-v6，`flips=0`）
  ⇒ `[gate] F_P 归属判定 rc=3 · BLOCK:旧件…` ⇒ `GPU ⛔ 不归本队列，退出`，**未 exec 内层**。
- 正控（夹具 `flips=5`）⇒ `rc=0 · ALLOW` ⇒ `=== GPU 归本队列 ===` ⇒ `exec`。
  ⚠ 第一次跑正控时**假红**了：夹具路径带反斜杠，`FPJSON=C:\…` 在 bash 里被吃掉反斜杠 ⇒ 变成「缺件」。
  改用正斜杠后转绿。⇒ 若哪天把 `FPJSON` 改成 Windows 原生路径，这个闸会**静默变成永远 BLOCK**。

现状态（22:19）：壳已按新版本重启（单实例，PID 22236），仍在等 R2 链退出；R2 训练在跑（GPU 7875 MiB / 100%）。

---

## 6. 本件**不**证明什么

- ⛔ 不证明 `F_P ≤ 3` 一定会发生（它取决于今晚第一段）；
- ⛔ 不证明第二段一定产出「+2 是否稳定」的判决 —— 它只把**噪声从差里抵掉一半**，
  `|Δ|` 若仍 ≥ 2 就照裁决写「不成立，除非更大 n」；
- ⛔ 不覆盖「v5 配置自己的 seed 敏感度」（§49 承认的代价：本设计只测 v6 一族的 seed 噪声）。
