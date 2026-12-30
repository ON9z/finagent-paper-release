# MC-4 4-seed 判决器【自证】—— 四个方向都真的会动（2026-10-14）

> 触发：Stop-hook 续跑（③「直至成功」要求判决真的落对）· 准则 09（接线≠生效）· 10（拿已知会红的样本喂一遍，贴输出）· 05（双向夹逼）·「红的是哪一条」须隔离。

## 被测对象
`logs/tmp/_mc4/_judge_7b_4seed.py` —— 冻结 §3 判决器，读 `docs/mc4-distill-v2-7bstudent-4seed-prereg-20261013.md` 的口径：
`Δ_7b = mean_{s∈{20261011..14}, r∈{cf5,cf6,cf7}}(7B_nf4_ok − 3B_nf4_ok)/288*100`；`WIN ⇔ Δ_7b > max(2σ,1.5) 且无 veto`；否则 `STOP`；缺任一读对 ⇒ `INFEASIBLE`。

## 复跑命令（可复现）
```
python -X utf8 logs/tmp/_mc4/_judge_selftest.py
```
合成树落【系统临时目录】（⛔ 仓外，准则 31：生成物不得落在自己的扫描命名空间），跑完自删。

## 四方向实测（贴输出）

**① RED · 真数据 ⇒ INFEASIBLE（每轮都在跑的那条）**
```
[4-seed 判决] ⛔ INFEASIBLE —— 完整对 3/12（缺 9 个读数）：
    · 7B s20261012 cf5 · 7B s20261012 cf6 · 7B s20261012 cf7
    · 7B s20261013 cf5 · 7B s20261013 cf6 · 7B s20261013 cf7
    · 7B s20261014 cf5 · 7B s20261014 cf6 · 7B s20261014 cf7
```

**② GREEN · 合成 WIN**（真 3B 件为底，7B 翻 +10/格）
```
  Δ_7b = +3.4722 pp   σ_7b = 0.0000   阈值 max(2σ,1.5) = 1.5000
  veto = any(Δ_sub <= -1.5pp): 无
  ⇒ **判决 = WIN**
```

**③ 合成 STOP-Δ**（7B 不动 ⇒ Δ=0）：`⇒ **判决 = STOP**` ✓

**④ 合成 STOP-veto**（翻 +10/格，但 `classify` −2）
```
  Δ_7b = +2.7778 pp   σ_7b = 0.0000   阈值 max(2σ,1.5) = 1.5000
    classify   Δ_sub=-2.8169 pp
  veto = any(Δ_sub <= -1.5pp): ['classify']
  ⇒ **判决 = STOP**
```
⭐ ④ 的 Δ_7b=+2.78 **已过阈值**（本该 WIN）⇒ 它停在 STOP **只可能因为 veto** —— 断言被隔离，⛔ 不是被别的条蕴含（教训 `fed-target-must-isolate-the-assertion`）。

## 前提现算（准则 02，⛔ 非转述）
- 冻结件 sha256 `d3a02b00…` 实算 = `d3a02b00847354442042d9ebf9fee9252bfdaaacbd677587897736fe7b6c86f6` ✓（未改）
- `distill_v2_scale71_arm_nf4_3b/` **12/12** 在盘 ✓ · `distill_v2_scale71_arm_7b/` 现 **3/12**（seed 11 的 cf5/6/7）✓

## 附 · 交付契约复核（准则 09：接线≠生效）
链路「训练 ⇒ 评测 ⇒ 判决」的**文件名契约**逐字核对（`_eval_scale71_arm_nf4.py` 的 `out_name()` 与判决器 `load_arm()` 对读）：
- 评测器 `for v in (5,6,7)` ⇒ 每 seed 写 **3** 件；命名 = 7B `s{seed}_evalcf{v}.json` / 3B `s{seed}_nf4_evalcf{v}.json`。
- 判决器读 = `ARM7/{s}_evalcf{v}.json` · `A3N/{s}_nf4_evalcf{v}.json` —— **逐字同** ✓
⇒ 链 ③ 跑完必产判决器所需的 **12 件**（4 seed × 3 cf）⇒ ⛔ 不会「DONE 后判决器仍 INFEASIBLE」（除非某次 eval rc≠0，那会被 `rc_all` 带出）。
⚠ 幂等：评测器对已在盘的 cf 会 `skip`（`:68`）✅。

## 结论
判决器**四向可动**（INFEASIBLE / WIN / STOP-Δ / STOP-veto）+ 交付契约逐字吻合 ⇒ DONE 之后直接跑它即出 `WIN/STOP`，⛔ 不会「没跑被读成通过」。

## 边界
⛔ 本条**不是判决本身**（链未完，DONE=0）· ⛔ 不改任何入参/冻结件 · ⛔ 不碰链/GPU · 合成样本在仓外且已清。
