# MC-4 开跑前 ①②③ 的**一手执行证据**（2026-10-08 14:0x–14:1x）

> ⭐ 本件是 `docs/mc4-training-exception-sheet-20261008.md` §3.2/§3.3/§3.4 的**实测回执**。
> ⛔ 本件**不改**例外单的授权面：**只训练 + 盲测**，⛔ 不接路由、⛔ 不写生产库。
> ⛔ 全部动作**只落在新建的 venv 里**（`C:/Users/<USER>\venvs\train-qlora`）+ 一个仓内只读脚本。

## §1 做了什么（三步，⛔ 顺次）

| 步 | 动作 | 结果 |
|---|---|---|
| ① | `python -m venv --system-site-packages C:/Users/<USER>\venvs\train-qlora`（⚠ 用 Python311 解释器） | ✅ rc=0 · `3.11.9` |
| ①' | venv 内 `pip install --dry-run --report` 四包 | ✅ would-install **与父环境那次逐字相同（8 条）** |
| ② | venv 内真装 `peft==0.21.2 accelerate==1.15.0 bitsandbytes==0.50.2 datasets==5.1.0` | ✅ 8 条，无 uninstall 到父环境 |
| ③ | 运行期自证 `scripts/mc4_qlora_smoke.py`（round11 Q3 硬门禁） | ✅ **PASS**（含喂靶，见 §4） |
| ③' | 从**父环境本身**复核版本 | ✅ 仍 `5.15.1 6.0.0` |

## §2 ⭐ 父环境**零改动**（判据：改动**前**快照 vs 改动**后**，逐字比）

⚠ 基线**在第一次写入之前**拍（⛔ 不是事后回算）：
`logs/tmp/parent-freeze-BEFORE-20261008.txt`（150 行 · sha256 `cb6e07d7cd9511335840b19ac38c973e2a89fc198559fe38fd42f929bf95e3ba`）。

```
$ diff -q parent-freeze-BEFORE-20261008.txt parent-freeze-AFTER-20261008.txt
  ✅ 逐字相同（150 行）⇒ 父环境零改动
```

⭐ **一条关键实测**（⛔ 非推断）：装 `huggingface_hub 1.33.0` 时 pip **明确拒绝**动父环境那份 —— 逐字：

```
  Attempting uninstall: huggingface_hub
    Found existing installation: huggingface_hub 1.28.0
    Not uninstalling huggingface-hub at c:\Users/<USER>\appdata\local\programs\python\python311\lib\site-packages,
    outside environment C:/Users/<USER>\venvs\train-qlora
    Can't uninstall 'huggingface_hub'. No files were found to uninstall.
```

⇒ ⭐ venv 取 **1.33.0**，父环境**仍是 1.28.0** —— 这正是 `--system-site-packages` 想要的形状。
⚠ 但它同时意味着 **venv 里是一个「父环境从未测过」的组合**（`transformers 5.15.1` × `huggingface_hub 1.33.0`）
⇒ ⭐ 所以 §3 的运行期自证**不是形式**：它正是这一对的唯一探针。

## §3 `pip check` 的 5 条红 —— ⭐ **父环境本来就有的**（⛔ 不是本次装出来的）

venv `pip check` rc=1，报 5 条。⚠ **换通路复核**：在**父环境**跑同一条命令，输出**逐字相同**：

```
prettytable 3.18.0 requires wcwidth, which is not installed.
akquant 0.3.58 has requirement numpy>=2.2.2, but you have numpy 1.26.4.
mootdx 0.11.7 has requirement httpx<0.26.0,>=0.25.0, but you have httpx 0.28.1.
mootdx 0.11.7 has requirement tenacity<9.0.0,>=8.1.0, but you have tenacity 9.1.4.
opencv-python 5.0.0.93 has requirement numpy>=2; python_version >= "3.9", but you have numpy 1.26.4.
```

⇒ ⭐ **5 条全部是父环境的既存状态，与本次 4 包无关**（4 包一个都不在这 5 条里）
⇒ ⛔ **不许**把它读成「训练栈装坏了」；⚠ 也不许读成「父环境很健康」（它本来就有 5 条未解的红）。

⚠ **为什么 venv 的 `pip check` 会把父环境的病也报出来**：`--system-site-packages` ⇒ 它检查的是
**可见全集**，⛔ 不是「venv 自己的那 8 个」。⇒ 判据 = **要问「这些包是谁装的」，跑父环境对照**。

## §4 ⭐ 硬门禁的**双向**证据（准则 10：拿已知坏的喂一遍）

⚠ 只跑绿的**不算证过** —— 必须证明**入口条件不成立时它也会红**。

**喂靶（⛔ 已知坏：用父环境解释器跑，那里没有 peft）**：

```
$ Python311/python.exe -X utf8 scripts/mc4_qlora_smoke.py
python      = C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe
sys.prefix  = C:/Users/<USER>\AppData\Local\Programs\Python\Python311
⛔ 自证 FAIL ⇒ **不准进入 6 GB 权重下载步骤**（round11 Q3 硬门禁）
   当前解释器不是 train-qlora venv ⇒ 跑错解释器了（父环境没有 peft/accelerate/bitsandbytes/datasets）
>>> rc=1     ⭐ **红了**
```

**真跑（venv）**：

```
$ venvs/train-qlora/Scripts/python.exe -X utf8 scripts/mc4_qlora_smoke.py
python      = C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe
sys.prefix  = C:/Users/<USER>\venvs\train-qlora
torch                  2.6.0+cu124 | cuda_avail True | cuda 12.4
transformers           5.15.1
sentence_transformers  6.0.0
peft                   0.21.2
accelerate             1.15.0
bitsandbytes           0.50.2
datasets               5.1.0
SentenceTransformer import OK
trainable params: 2,048 || all params: 100,672 || trainable%: 2.0343
loss = 4.885385513305664
✅ 自证 PASS: transformers + bitsandbytes 4bit(nf4) + peft + torch forward/backward/PagedAdamW8bit step 全通
>>> rc=0
```

⭐ **它是「值」不是「行数」**（[[work-style-smoke-test-must-verify-values]]）：`loss = 4.885`，
而**随机初始化**的 128 词表模型熵 ≈ `ln(128) = 4.852` ⇒ **loss 落在理论值上** ⇒ 是**真跑通了前向**，
⛔ 不是「脚本没报错所以算过」。⚠ `trainable%` **2.03%**（2,048 / 100,672）⇒ LoRA 确实只挂了 adapter。

## §5 ⛔ 本件**未做**的事（⚠ 别读成「已在跑」）

- ⛔ **未下载任何 HF 权重**（自证全程 `HF_HUB_OFFLINE=1`，只造随机小模型）。
- ⛔ **未训练**、⛔ **未合成数据**、⛔ **未接路由**、⛔ **未写任何库**。
- ⛔ **未改仓内任何既有文件的代码**：本件只**新增** `scripts/mc4_qlora_smoke.py`。
- ⚠ **残留**：`bnb_4bit_compute_dtype` 本轮取 **`torch.float16`**（round10 写 bf16 / round11 写 fp16）
  ⇒ ⭐ **已按 round11 的口径记录在脚本输出里**；⚠ 若日后改 bf16，**必须重跑本门**（脚本已把这句话打进成功行）。

## §6 复跑指引（⚠ 一行）

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/mc4_qlora_smoke.py
```
⛔ 用父环境的 `python` 跑它，**必然也是红**（这就是 §4 的喂靶）—— 那不是故障，是**在提醒你跑错解释器**。
