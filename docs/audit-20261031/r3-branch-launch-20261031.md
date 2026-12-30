# `F_P ≥ 4` 分支的起跑命令 —— **开跑固定件**（R3 @ `seed 20261021`）

- 写于 **2026-10-31 22:20**（⭐ **订正**：本行原写「22:30（`date` 当场读）」—— 那句**是假的**，我落盘时没有跑 `date`；同一手法我在 21:2x 的 `r2-kuo-n-branch-prereg` 里已经犯过一次并当场订正过。现在这行是**同一个命令里**先取 `datetime.now()` 再写进去的）
- 触发条件：`r2-ruling-20261031.md` §3 第一行 —— `F_P ≥ 4` ⇒ 「⛔ 第二段不跑；GPU 转**扩 n**」
- 动作定义出处：`r2-kuo-n-branch-prereg-20261031.md` §3 **选项 A（默认）**
  「再训一个 **R3 @ `seed 20261021`**（同一语料同一配置），得到 3 对 `F_P`」
- ⚠ 状态：**写于 `F_P` 产生之前**（第一段此刻仍在训练）。⛔ 本件不改任何阈值、不预言 `F_P` 落哪一档。
- ⛔ 本件与 `r2-segment2-launch-20261031.md` **互斥**：两条分支只有一条会跑，⛔ 不许都跑。

---

## 1. 为什么不直接复制 `_r2_chain_20261031.py`

因为复制一份 300 行的链 = 一份**永远不会被执行的死代码**，而且以后两份会漂移。
⇒ 本件写的是**「复制 + 恰好 6 处常量替换 + 一条差异断言」**：复制是机械的，差异是**可核的**。

## 2. 六处替换（⛔ 只有这六处；多改一处 = 改了实验）

| # | 位置（`_r2_chain_20261031.py` 行号） | 原值 | R3 值 |
|---|---|---|---|
| 1 | `:46` `SEED1, SEED2 = …` | `SEED2 = 20261020` | `SEED2 = 20261021`（`SEED1` **保持 20261019 不变**） |
| 2 | `:49` `R2_OUT` | `REPO / "logs/tmp/_mc4/arms_v6_r2_20261031/s20261020"` | `REPO / "…arms_v6_r3_20261031/s20261021"` |

⚠ **替换串必须带 `REPO / "` 前缀**（本件 22:20 实测：裸 `arms_v6_r2_20261031/s20261020` 在文件里出现 **2 次** ——
另一次在 `:11` 的文档字符串里 ⇒ `assert count==1` 会当场炸；带前缀后 6 条各出现 **1 次**，
模拟跑下来差异恰好 **12 行**、无副作用）。⛔ 别把那条断言放宽成 `>=1`：放宽就把「顺手改到别处」也放过去了。
| 3 | `:50` `R2_DIR` | `arms_v6_r2_20261031` | `arms_v6_r3_20261031` |
| 4 | `:57` `R2_EVAL` | `evals_v6_r2_20261031/s{SEED2}_tc1095r2_arms_v6_r2_20261031.json` | `evals_v6_r3_20261031/s{SEED2}_tc1095r3_arms_v6_r3_20261031.json` |
| 5 | `:214` `--tag` | `"tc1095r2"` | `"tc1095r3"` |
| 6 | `:216` `--outdir` | `logs/tmp/_mc4/evals_v6_r2_20261031` | `logs/tmp/_mc4/evals_v6_r3_20261031` |

⚠ 替换**范围**：只动这六处；`:11-13` 的文档字符串可以顺带改（⛔ 但不改也无害，它不参与执行）。

## 3. 命令

```bash
cd /c/Users/<USER>/finagent
SRC=logs/tmp/_mc4/_r2_chain_20261031.py
DST=logs/tmp/_mc4/_r3_chain_20261031.py
[ -e "$DST" ] && { echo "⛔ $DST 已存在，先人工看一遍再决定（⛔ 不覆盖）"; exit 9; }
python -X utf8 - "$SRC" "$DST" <<'PY'
import sys, pathlib
src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
s = src.read_text(encoding='utf-8')
pairs = [
    ('SEED1, SEED2 = 20261019, 20261020', 'SEED1, SEED2 = 20261019, 20261021'),
    ('REPO / "logs/tmp/_mc4/arms_v6_r2_20261031/s20261020"',
     'REPO / "logs/tmp/_mc4/arms_v6_r3_20261031/s20261021"'),
    ('REPO / "logs/tmp/_mc4/arms_v6_r2_20261031"', 'REPO / "logs/tmp/_mc4/arms_v6_r3_20261031"'),
    ('logs/tmp/_mc4/evals_v6_r2_20261031/s{SEED2}_tc1095r2_arms_v6_r2_20261031.json',
     'logs/tmp/_mc4/evals_v6_r3_20261031/s{SEED2}_tc1095r3_arms_v6_r3_20261031.json'),
    ('"--tag", "tc1095r2"', '"--tag", "tc1095r3"'),
    ('"logs/tmp/_mc4/evals_v6_r2_20261031"', '"logs/tmp/_mc4/evals_v6_r3_20261031"'),
]
for old, new in pairs:
    assert s.count(old) == 1, (old, s.count(old))
    s = s.replace(old, new)
dst.write_text(s, encoding='utf-8')
print('written', dst)
PY

# ⭐ 差异断言（⛔ 不做这一步 = 不知道复制时顺手改了什么）
diff <(python -X utf8 -c "print(open('$SRC',encoding='utf-8').read())") \
     <(python -X utf8 -c "print(open('$DST',encoding='utf-8').read())") | grep -E '^[<>]' | wc -l
# 预期：**恰好 12**（六处 × 2 行；22:31 已按这六条模拟跑过：ALL-UNIQUE · 12 行 · 无副作用）
# ⛔ 不是 12 ⇒ 停，逐条读差异（多出来的一定是「顺手改到了别处」）

# ① 起跑（五道闸全过才会开训；≈301 min + 评测 ≈41 min）
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 \
    logs/tmp/_mc4/_r3_chain_20261031.py > logs/tmp/_mc4/_r3_chain_20261031.log 2>&1

# ② R3 落地后，**两对**配对读出（⚠ 工具写的是**固定路径**，每次调用都覆盖 ⇒ 当场改名）
AUXPY="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
FPT=logs/tmp/_mc4/_p_group_flips_20261031.py
R1E=logs/tmp/_mc4/evals_v6_r1_20261031/s20261019_tc1095r1_arms_v6_r1_20261031.json
R2E=logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json
R3E=logs/tmp/_mc4/evals_v6_r3_20261031/s20261021_tc1095r3_arms_v6_r3_20261031.json
"$AUXPY" -X utf8 "$FPT" --a "$R1E" --b "$R3E" && cp logs/tmp/_mc4/p_group_flips_20261031.json \
    logs/tmp/_mc4/p_group_flips_20261031.r1_vs_r3.json
"$AUXPY" -X utf8 "$FPT" --a "$R2E" --b "$R3E" && cp logs/tmp/_mc4/p_group_flips_20261031.json \
    logs/tmp/_mc4/p_group_flips_20261031.r2_vs_r3.json
```

## 4. 判据（⛔ 本件不新增；逐字引自 prereg）

`r2-kuo-n-branch-prereg-20261031.md` §3 选项 A 要回答的是：
「**F_P=4 是一次坏抽样，还是这台机器的稳定噪声地板**」。
⇒ 三对 `(R1,R2)` `(R1,R3)` `(R2,R3)` 的 `F_P` 若**同档**，就是**地板**；若 `(R1,R3)` 骤降，R2 那次是**离群**。
⚠ **prereg 没有为「三对不一致」写判决行** ⇒ 那一刻按 `r2-kuo-n-branch-prereg` §4 的措辞纪律写
「本尺在这个效应量上判不了」，⛔ 不许临场造一条新判据。

## 5. 本件**不**证明什么

- ⛔ 不预言 `F_P` 会 ≥4（第一段此刻 180+/227 步，无读数）；
- ⛔ 不证明 R3 一定比「扩题（选项 B）」优先 —— B 是零 GPU 并行项，它的预注册**仍需另立**；
- ⛔ 不覆盖 `F_P ≤ 3` 的路径（那条在 `r2-segment2-launch-20261031.md`）。
