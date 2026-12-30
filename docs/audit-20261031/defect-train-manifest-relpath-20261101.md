# 缺陷：语料一进 junction，训练**跑完**才在最后一行崩 —— 41 分钟白烧

- 发现时刻：2026-11-01 08:4x（`date` 实读见第 6 节）
- 现场：后台任务 `bqi2i0ild`（重开自门控队列壳）**rc=1 · 输出为空**
- 首例代价：`_queue_batchform_20261031.sh` 的训练 **跑满 2476 s（41 分 16 秒）**，
  adapter 已落盘 **119,801,528 B**，然后在写 `TRAIN_MANIFEST.json` 时抛异常退出。

---

## 1. 症状（原样日志，⛔ 不是转述）

```
  ep0 opt_step 226/226 loss=0.0008 lr=5.10e-09 t=2466s
  ep0 opt_step 227/226 loss=0.0023 lr=0.00e+00 t=2476s
Traceback (most recent call last):
  File "C:/Users/<USER>\finagent\scripts\mc4_qlora_train.py", line 546, in <module>
    raise SystemExit(main())
  File "C:/Users/<USER>\finagent\scripts\mc4_qlora_train.py", line 519, in main
    "corpus": str(cdir.relative_to(REPO)).replace("\\", "/"),
  File "...\Lib\pathlib.py", line 730, in relative_to
    raise ValueError("{!r} is not in the subpath of {!r}"
ValueError: '<EXCLUDED_DATA_ROOT>\\_mc4_archive_20261101\\stock_batchform_corpus_20261031'
           is not in the subpath of 'C:/Users/<USER>\\finagent'
rc_train=1 03:44:25
```

## 2. 根因（两条，缺一不可）

| # | 位置 | 事实 |
|---|---|---|
| ① | `scripts/mc4_qlora_train.py:305` | `cdir = (REPO / a.corpus).resolve()` —— **`resolve()` 会跟穿 junction** |
| ② | `scripts/mc4_qlora_train.py:519` | `cdir.relative_to(REPO)` —— 只对**仓内**路径成立，仓外**直接抛 `ValueError`** |

触发条件（2026-11-01 02:07 出现）：`logs/tmp/_mc4/*` 下 **290 个目录**被改成指向
`<EXCLUDED_DATA_ROOT>\_mc4_archive_20261101\*` 的 junction。`logs/tmp/_mc4/stock_batchform_corpus_20261031`
就是其中之一（`ls -ld` 实测 `-> /d/FinAgentData/_mc4_archive_20261101/stock_batchform_corpus_20261031`）。
⇒ 命令行给的是**相对路径**（`--corpus logs/tmp/_mc4/stock_batchform_corpus_20261031`），
`resolve()` 把它变成 `D:\…` ⇒ 第 519 行炸。

⭐ 为什么它一直没炸（准则 20）：**不是「不存在这条路径」，而是「每一次都被默认值挡住」** ——
在此之前语料都是仓内真目录，`relative_to` 恒成立。**归档操作把默认值拿掉了，这条路径才现形**。

## 3. 事故半径（枚举过，⛔ 不是估的）

`logs/tmp/_mc4` 下实测（2026-11-01 08:4x，脚本逐目录 `resolve()` 比对）：

```
重定向目录 290（其中指向仓外 290）
含语料文件的 95，其中指向仓外(⇒训练必炸) 95
```

⇒ **95 个语料目录**上的任何一次训练，都会「跑完 → adapter 落盘 → 最后一行崩」。
⚠ 这**不是**只影响排队壳那一件。⛔ 也**不**影响评测：`_eval_magnet_arm.py` 里
`relative_to` 出现 **0** 次（grep 实测）⇒ 半径只在**训练**这一侧。

⚠ **本次「扩 n」三跑不在半径内**（已实测，⛔ 不是推断）：
`magnet_corpus_v5_axes_20261026` 与 `magnet_corpus_v6_distract_20261030` 的 `resolve()`
仍在 `C:/Users/<USER>\finagent` 之下，`relative_to` 正常返回相对路径。

## 4. 为什么代价是 41 分钟而不是 0 秒（结构性）

`mc4_qlora_train.py` 的顺序是：

```
515  model.save_pretrained(...)          ← 不可逆产物，先写
516-517  adapter 尺寸
518-533  组装 man dict（⚠ 第 519 行在这里炸）
534  (outdir/"TRAIN_MANIFEST.json").write_text(...)
```

⇒ **一个纯字符串拼接的失败，排在全流程最贵的步骤之后**。
这就是用户 ③「缝缝补补、效率低下」的同一个形状：**便宜的先不查，贵的跑完才炸**。

## 5. 修法（⛔ 尚未施加 —— 见 5.3 的阻塞理由）

### 5.1 前向修（最小面）

第 519 行换成：

```python
"corpus": _rel(cdir, REPO),
```

并加在 `main()` 之前：

```python
def _rel(p: pathlib.Path, base: pathlib.Path) -> str:
    """仓内 ⇒ 相对路径（同旧行为）；仓外（junction/归档/外盘）⇒ 绝对路径。

    ⚠ 2026-11-01 实伤：`relative_to(REPO)` 对仓外语料直接抛 ValueError，
      而那一行在 `save_pretrained` **之后** ⇒ 41 分钟训练报废。
    ⚠ 判据（可证伪）：仓内路径的输出必须与旧实现**逐字相同**（否则是回归）。
    """
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        return p.as_posix()
```

### 5.2 结构性修（更该做的那一条）

把「只依赖 `cdir` 的字符串字段」提到**训练开始之前**就构造好（fail-fast），
让「语料路径不可表示」这类错误在 0 秒暴露，⛔ 不是在 41 分钟之后。
⚠ 但那会动 `main()` 的变量顺序，属于比 5.1 大的改动 ⇒ 单独立项，⛔ 不混进同一个补丁。

### 5.3 为什么现在不施加（硬约束，⛔ 不是拖延）

- ⛔ **绝不编辑正在运行的脚本**：`mc4_qlora_train.py` 此刻正被「扩 n」链的 job 1 跑着。
- ⛔ 且本链三次跑的预注册判据是「**只差 `seed`**」（`expand-n-prereg-20261101.md` §1）。
  中途改脚本会让 job2/job3 与 job1 跑的**不是同一份代码** ⇒ 整组作废。
- ⇒ **阻塞到「扩 n」三跑全部落盘之后**，再打补丁 + 重跑一次 batchform。

### 5.3.1 ⭐ 回归已**离线**做完（2026-11-01 08:47，⛔ 未碰在跑的脚本）

`logs/tmp/_mc4/_rel_regress_20261101.py` —— **8/8 PASS · rc=0**。它把 5.1 的 `_rel()`
单独证成，全部判据都可证伪：

```
R1 逐字同旧 mc4_qlora_train.py / tc1095_run_20261026 /
   magnet_corpus_v5_axes_20261026 / magnet_corpus_v6_distract_20261030 / <REPO 自身>   PASS
R3 旧实现对仓外路径必须抛 ValueError        PASS   ← ⭐ 负控：不抛就不是这条缺陷路径
R2 仓外 ⇒ 绝对 posix 且不抛             PASS
R2b 真实 junction 解析后不抛             PASS
```

⇒ ⭐ 补丁**已经是被证过的形状**，剩下的是「什么时候施加」，⛔ 不是「改得对不对」。
施加后仍需跑的只有**端到端**那一次（batchform 重跑，让它自己写 manifest）。

### 5.4 首例产物怎么处理（⛔ 不手搓 `TRAIN_MANIFEST.json`）

adapter 在盘上（`logs/tmp/_mc4/stock_batchform_20261031/sbf/s20261031/adapter_model.safetensors`
= 119,801,528 B，03:44）。⚠ 但 `man` 里的 `ck`（存盘计数）等量只存在于**那次进程的内存**里，
事后补写 = **编造一个闸要读的产物**（准则 08）⇒ ⛔ 不做。
⭐ 正解：补丁后**重跑一次**（同语料、同 seed、无 shuffle ⇒ 可复现同一份 adapter），让脚本自己写 manifest。

## 6. 到期核对

| 我可能错在 | 怎么查 | 不成立意味着什么 |
|---|---|---|
| 「95 个语料会炸」是推断 | 第 3 节那段逐目录 `resolve()` 脚本可重跑并打印名单 | 若某些语料另走绝对路径分支 ⇒ 半径要缩 |
| junction 是 02:07 才出现的 | `ls -ld` 的时刻戳（`Nov  1 02:07`） | 若更早 ⇒ 之前就有同类事故被误读成「OOM/环境问题」 |
| 本次三跑安全是推断 | 已跑 `resolve()` + `relative_to`，两个语料都在仓内 | 若不成立 ⇒ 三跑会在 5 h 后逐个崩在第 519 行 |

## 7 · 2026-11-17 02:32:53 ⚠⚠ 追加：这个缺陷在仓里有**三处**同类站点，本件当初只枚举了一处；其中一处比训练件更糟

### 7.1 枚举（准则 23/24：先把这个域的名字列全，⛔ 不靠猜）

判据 = 「对**语料目录**取 `relative_to(REPO)`，且结果写进产物」。
全仓 `grep -rn "relative_to(REPO)" --include=*.py .` 命中 **55** 处；按上面判据筛出**同一类**的：

| # | 站点 | 病句 | 后果 |
|---|---|---|---|
| ① | `scripts/mc4_qlora_train.py` **:525** | `"corpus": str(cdir.relative_to(REPO))` | 训练**跑完**、adapter 已落盘，才崩；manifest 不写（本件 §1） |
| ② | `scripts/mc4_probe_eval.py` **:275** | 同上（在 `_report()` 里） | **比 ① 更糟**，见 7.2 |
| ③ | `scripts/mc4_qlora_train_memfix_20261112.py` **:579** | 同上 | 同 ① |

⚠ **本件 §2 的表格只写了 ①**，而 ②③ 在同一个仓、同一个形状、同一个触发源下（准则 17：改一处 ≠ 修一类）。
⚠ 另：① 的行号已从 **519 → 525** 漂了 6 行（本件正文引用的是 519）⇒ 以后按**符号**引用，⛔ 不按行号。

### 7.2 ② 为什么更糟：它把**崩溃安全机制本身**变成了崩溃点

`mc4_probe_eval.py:225-229`：`write_json()` 每跑完一条臂就落一次盘，注释逐字写着
「⚠ 每臂落一次盘 —— 崩溃/中断也留得下已完成的臂（⛔ 不把全部产出押在最后一步）」。
而 `write_json()` 的**第一件事**就是 `_report(...)`，`_report()` 里就有 `:275` 的病句。
⇒ 只要语料在仓外，**第一条臂跑完就抛 `ValueError`**：
   - 没有异常处理 ⇒ 进程退出、`rc≠0`；
   - `p.write_text(...)` **一行都没执行** ⇒ **连部分产出都不落**。
⇒ 「每臂落一次盘」这条设计在仓外语料上**结构性失效**，而且**失效得看不出来**——
   日志里只有一条 `ValueError`，读起来像「参数写错了」，而 GPU 那几条臂的算力已经花掉了。

⚠ 这与本件 §4 的机制**同族但不同**：训练件是「先存 ckpt 再崩」（至少有 adapter），
   评估件是「**还没落任何东西**就崩」（什么都没留下）。⛔ 不能把两件的代价混为一谈。

### 7.3 事故半径（2026-11-17 02:32 实测，⛔ 不是转述旧数）

`logs/tmp/_mc4` 下子目录逐条 `resolve().is_relative_to(REPO)`：

```
子目录总数 482 · 仓外 290 · 仓内 192
```
⇒ 任何语料落在这 **290** 个里的评估/训练，都会走到这一句。
⭐ **冻结评测目录安全**（实测）：`evals/frozen/mc4_probe_v1` / `evals/frozen/mc4_compute_v1` 均 `INSIDE=True`
⇒ 当前在跑的 sumiso / kladder 两件**不在半径内**。

### 7.4 处置：⛔ 不改件（`mc4_probe_eval.py` 是冻结件），只做绕行

- 绕行：语料**先复制进仓内**再评估，或对产物路径改用「仓内则相对、仓外则绝对」的写法（③ 的修法在 §5.1 已经写过）。
- ⛔ 不手搓缺的产物（准则 08）。
- 本节的核对日 = **下次有任何评估/训练指向 `logs/tmp/_mc4/*` 语料时**；核对方式 = 跑完后
  `ls <产物路径>` **必须存在**，且 `rc=0`。任一条不成立 ⇒ 就是本缺陷复发了，⛔ 不是新 bug。
