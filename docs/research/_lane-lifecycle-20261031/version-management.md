# 版本管理面：数据 / 配置 / 依赖 / 产物 各自版本化到哪一步

> 第一行（复算入口）：这份结论由下列只读命令算出 —— 读
> `logs/tmp/_mc4/arms_v6_20261030/s20261019/TRAIN_MANIFEST.json`、
> `logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/TRAIN_MANIFEST.json`、
> `logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json`、
> `pyproject.toml`、`.gitignore:163`，加 `git ls-files` 与一次 sha256 重算。
> 实测口径：只读、CPU-only、零 GPU。

## 1. 总表：每一类到底版本化了没有

| 类别 | 有没有版本化 | 具体证据 | 缺口 |
|---|---|---|---|
| **数据（语料内容）** | ✅ **有** | manifest `corpus_sha256` 记 3 个文件的 sha256（v6 与 R1 **逐字相同**：`tasks` ee4460…、`y_hard` 0b9d6c…、`train_prompts` 28714a…） | 只有 3 个文件；语料目录本身在 `logs/tmp/`（被 gitignore），无法靠 git 复原 |
| **配置** | ✅ **有** | manifest `config` 9 键（r/alpha/dropout/seq/lr/epochs/grad_accum/warmup_ratio/seed）+ `base_snapshot` + `quant` + `system_prompt` + `loss_mask` + `target_modules` | 无 |
| **基座** | ✅ **有** | `base = Qwen2.5-7B-Instruct`，`base_snapshot = a09a3545…`（HF commit） | 无 |
| **adapter 产物** | ⚠ **只记字节数，不记 sha** | manifest 有 `adapter_bytes = 161533192`，**没有 `adapter_sha256` 字段** | ⭐ **内容一致性无字段可查**；我手工算了两份的 sha（见 §2） |
| **依赖（训练环境）** | ❌ **没有** | manifest 无 `python_version / torch / bitsandbytes / transformers / peft / CUDA / GPU` 任何字段；`pyproject.toml` 只有 **下界**（`transformers>=4.30`、`torch>=2.0` 等），**全仓无 lock/freeze 文件** | ⭐ 换一天重装环境，无法证明是同一套库 |
| **训练器代码版本** | ❌ **没有** | manifest `by = "scripts/mc4_qlora_train.py"`（只有路径） | 无 git commit，无法把结果绑到某版训练器 |
| **评测产物 ↔ adapter** | ❌ **没有** | eval JSON 的 `adapter` 只有**路径**；文件里 sha 字段数 = **0**（`grep -o '"[a-z_]*sha[a-z_]*"'` 无命中） | ⭐ 评测输出无法用字段绑到具体 adapter 字节 |
| **产物进 git** | ❌ **没有** | `git ls-files logs` = **0**；`.gitignore:163` 整棵忽略 `logs/` | ⭐ 所有 manifest / adapter / eval 都在版本控制之外 |
| **冻结评测集进 git** | ✅ **有** | `git ls-files evals/frozen` = **8** 个文件 | 无 |
| **断点状态** | ✅ **有** | manifest `ckpt = {resumed:false, from_opt_step:0, saves_ok:11, saves_failed:0, optimizer_restored:null, rng_restored:null}` | 无 |

## 2. ⭐ 独立复算：v6 与 R1 的 adapter 逐字节相同（补上 manifest 缺的那个字段）

```bash
python -X utf8 -c "
import hashlib,os
for p in ['C:/Users/<USER>/finagent/logs/tmp/_mc4/arms_v6_20261030/s20261019/adapter_model.safetensors',
          'C:/Users/<USER>/finagent/logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/adapter_model.safetensors']:
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    print(os.path.getsize(p),h.hexdigest())
"
```

实跑输出（两份相同）：

```
161533192 534910a902901ce001e6a4b7f9800dcce48eefb8983016ab0a94aa7bd8e24efa
161533192 534910a902901ce001e6a4b7f9800dcce48eefb8983016ab0a94aa7bd8e24efa
```

⇒ 这复现并**加强**了主文件 **C1**：不只"某个地方记了 sha"，而是**今天从盘上的字节重算**，两份相同。
⚠ 但这正说明缺口：**这个 sha 是外部临时算的，manifest 自己没有**。若没人手工跑这一条，manifest 无法自证两份 adapter 相同。

## 3. ⭐ manifest 级复现：v6 与 R1 只差 `finished_at`

```bash
python -X utf8 -c "
import json
a=json.load(open('C:/Users/<USER>/finagent/logs/tmp/_mc4/arms_v6_20261030/s20261019/TRAIN_MANIFEST.json',encoding='utf-8'))
b=json.load(open('C:/Users/<USER>/finagent/logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/TRAIN_MANIFEST.json',encoding='utf-8'))
print('key set equal:',set(a)==set(b))
print('differing keys:',[k for k in a if a[k]!=b[k]])
"
```

实跑：`key set equal: True` · `differing keys: ['finished_at']`（`00:42:18` → `16:11:59`，相隔 **15.5 h**）。
⇒ **配置/语料/基座/字节数/metadata 全部逐字相同**，只有完成时刻不同。这是「同配置重跑」的 metadata 级证据。

## 4. 版本管理的「时点量」陷阱（我复算到的现状）

主文件 `§8.2.1` 第 7 行记的是 **133 / 117 / 114**（`_ruler_runs` 文件数 / 带 adapter / 落到含 `TRAIN_MANIFEST.json` 的目录）。**我今天复算得到 136 / 119 / 116**，且仍在增长：

```bash
python -X utf8 -c "
import json,glob,pathlib
root=r'C:/Users/<USER>/finagent/logs/tmp/_mc4/_ruler_runs'
fs=glob.glob(root+'/*.json'); ad=land=0
for f in fs:
    d=json.load(open(f,encoding='utf-8')); a=d.get('adapter')
    if a:
        ad+=1
        if (pathlib.Path(a)/'TRAIN_MANIFEST.json').exists(): land+=1
print('ruler files',len(fs),'adapter',ad,'manifest_in_seed',land)
"
```

⇒ **136 / 119 / 116**（`2026-10-31 17:4x`）。⚠ 任何引用这三个数的地方**必须带日期**；它和 adapter 无 sha 是同一类问题：**目录会烂（只增），数字不会自己提示已过期**。
（顺带：`adapter` 字段里还有 `NONE_UNUSED` 这种哨兵值，以及 `distill_v2_magnet_arm_7b/s20261020` 这类**目录存在但没有 `TRAIN_MANIFEST.json`** 的条目 —— 所以 119−116=3 的差里不全是"该有而没有"，有一份是哨兵。）

## 5. 一句话结论（可写进论文的方法学部分）

**这份工程把「数据内容」和「配置」版本化得很好（sha256 + 9 键 config + base commit），但把「产物、依赖、训练器代码」留在了版本控制之外** —— 于是「逐位可复现」这件事目前依赖的是**外部手工重算**，而不是 manifest 自证。

## 6. 本节怎么算我错

1. **若 `logs/` 之外还有一份受 git 管理的 manifest 镜像** ⇒ "产物不进 git" 判错。**未核**：我只查了 `git ls-files logs`，没查全仓所有 `TRAIN_MANIFEST*.json` 的 tracked 状态。
2. **若 venv 内有 `pip freeze` 快照而我没找到** ⇒ "依赖无版本" 判错。**已核一半**：我在仓库根 maxdepth 3 找了 `*.lock / requirements*.txt / environment*.yml`，只找到运行时锁文件（`.watchdog.lock` 等，与依赖无关）；**没有查 venv 目录本身**。
3. **若 adapter sha 在别的文件（而非 manifest）里有记录** ⇒ "无字段可查" 只对 manifest 成立，不对全仓成立。**未核**：我没有全仓 grep adapter sha 的所有可能写法。
4. **若 `136/119/116` 在我写完后又被新的 eval 改变** ⇒ 这是**时点量**，下次引用必须重跑。**已写明**，但本文件本身也只是一个快照（`2026-10-31 17:4x`）。
5. **若 `device_map={"":0}` 之外还有隐式多卡路径**（例如推理端另起 device_map） ⇒ 拓扑结论不完整。本文件只对**训练路径**下断言。
