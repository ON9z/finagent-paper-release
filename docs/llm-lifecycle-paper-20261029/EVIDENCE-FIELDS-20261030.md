# 证据字段化 + 抽样复跑（P2）· 2026-10-30

> ⚠ 本文件是**论文支线**产物。⛔ 不是主线判决，⛔ 不引用 v6 任何结论，⛔ 不动主线台账。
> ⛔ 没有跑 GPU、没有改 `src/**`、没有 commit/push、没有新增钩子或守卫。

---

## 0. 判决句（可直接引用）—— 这个仓唯一的自动核对器**只看文本，不看证据**

> **`check_claim_ids.py` 只核同号两行的文本同一性，不核证据成立 ⇒ 把 `source_file:line`
> 与 `source_cmd` 换成编造的，它照样 `RESULT: PASS` rc=0**
> —— 实测输出：`logs/tmp/p2-reverse-a-20261030/RUN.out`。

它的 docstring 自己划了域，逐字：「For every shared id the claim text must be the *full* sentence,
i.e. byte-identical to EVIDENCE.csv's `paper_sentence` after whitespace normalisation.」
⇒ 域里**没有** `source_file:line`，也**没有** `source_cmd`。
⚠ 另：它**没有 `--help`** —— `python … --help` 不会打用法，而是直接跑一遍并 rc=0（别把它读成「参数被接受」）。

这句结论要能站住，必须回答三件事：

### ① 反喂**改的是哪一格**（原文 → 改成什么）

`C35` 那一行的**两格**（其余 6 格含 `paper_sentence` 一个字节没动）：

| 列 | 原文（真账本逐字） | 改成 |
|---|---|---|
| `source_file:line` | `logs/tmp/_mc4/_decode_sweep/dec_summary.json:1` | `docs/does-not-exist-20261030.md:999` |
| `source_cmd` | `python -X utf8 docs/llm-lifecycle-paper-20261029/repro_decode_table.py` | `python -X utf8 -c "import sys;sys.exit(3)"` |

产物：`logs/tmp/p2-reverse-a-20261030/`（`CLAIMS-EVIDENCE.csv` + `EVIDENCE.csv` + `check_claim_ids.py` 的整目录副本）。
运行：`python -X utf8 logs/tmp/p2-reverse-a-20261030/check_claim_ids.py` ⇒

```
EVIDENCE=85 · CLAIMS=111 · 共有=85 · 逐字相同=85 · 截断=0
RESULT: PASS          rc = 0
```

⇒ **证据是编的、路径不存在、命令故意退出 3，它照样全绿。**
⚠ 一个不存在的路径 `docs/does-not-exist-20261030.md:999` 也没被打开过 ——
**它连「文件存不存在」都没问。**

### ② 同一份反喂里，**哪一格**改动让它真的红了

不是证据格 —— 是**文本格**。把 `C35` 的 `paper_sentence` 末尾截断并加 `…`（其余格不动）：

```
DIFF C35: len(EVIDENCE)=100 len(CLAIMS)=101 首个分歧点=100
   EVIDENCE: ... to 89.7 percent on 224 items.
   CLAIMS  : ... to 89.7 percent on 224 items.…
TRUNCATED C35: ends with an ellipsis
RESULT: FAIL          rc = 1
```

⇒ **它的牙长在文本轴上**：句子被截短会红，证据被编造不会红。
两格都喂过靶，方向相反、结果相反（A rc=0 / B rc=1），这一对才是这条判据的自证。
产物：`logs/tmp/p2-reverse/RUN.out`。

### ③ 真账本有没有被反喂污染

```
sha256  c6a385318e745db2e88a8938f358ceb69051dab23eb066a628f631d2d05cb207
bytes   72,969      数据行 111
```

与 `CITATION-CLOSURE-20261030.md` §0 记的**闭合前**同值 ⇒ **P1 前后、P2 反喂前后，四个时点同一个 sha**。
反喂只在 `logs/tmp/p2-reverse*/` 的整目录副本里跑，真件只被**读**过。

---

## 0-bis. ⚠ 量具会把**我自己的改动**算成数据（`--paper` 指向目录外时）

这是同一把尺子的第二种坏法，**和 §0 的坏法无关**，所以单独成段：

- 用 `--paper C:/…/logs/tmp/paper-draft-pre-p1-20261030.md`（目录**外**的快照）重算闭合前的读数时，
  量具**第一次跑出 `cited_in_siblings=37 · nowhere=3`**。
- 修好之后（按**文件名**排除论文本体）同一个快照跑出 **`33 · 7`**。
- ⇒ 假数是 **37/3**，真数是 **33/7**。

**假数是怎样长出来的**：`sibling_scan()` 只把「兄弟文档里的标签」与 `uncited` 集合取交集
（`check_citations_20261030.py:73-93`）。`--paper` 指向目录外时，目录里那份**已经被我改过**的
`PAPER-DRAFT.md` 就成了「兄弟文档」，它新加的标签落进 `uncited` ⇒ 被数成旁证。

**⚠ 差额不是「本轮改动量」**：本轮改了 **8** 处引用，但差额只有 **+4**（33→37，7→3）。
两者的关系是：**+4 = 那 8 个新 id 里，原本就在 `nowhere` 里的 4 个**（`C93`–`C96` ——
它们原本谁也不引，论文一加标签就被算成「有人在引」）；另外 4 个 id 原本已被别的兄弟文档引用过，
加进论文**不会改变集合大小**（`hit` 是 set）。
⇒ ⛔ 别把「差额=改动量」当判据 —— 本次两个数**不相等**，而它们都算得出来。

**为什么这条要单独写**：将来任何人**用旧版脚本**复算闭合前的读数，得到的**就是 37/3**。
那个数比真值大、且大得不多、看起来完全像数据 —— 它唯一的破绽是**恰好等于本次改动的某一子集**。
⇒ 读到的数比旧数大、且差额可以**逐 id** 解释成「本轮新加的标签」时，先怀疑量具，不是先相信数据。
⚠ 诚实标注：**37/3 那一次的原始 stdout 没有落盘** ⇒ 它在本文件里只能记成**事件**；能复现的只有 33/7。

---

## 1. 7 列字段形状

`docs/llm-lifecycle-paper-20261029/EVIDENCE-FIELDS-20261030.csv`
**54,523 bytes · 111 行 + 1 表头 · 7 列 · CRLF 112 · 裸 LF 0 · 无 BOM** · sha256 `54003bcf…`

| 列 | 来源 | 本轮填法 |
|---|---|---|
| `claim_id` | 账本照抄 | 111/111 |
| `断言逐字` | 账本 `claim_text` 照抄 | 111/111 |
| `证据件路径` | 账本 `source_file:line` 照抄 | 111/111 |
| `复跑命令` | 账本 `source_cmd` 照抄 | 111/111 |
| `实测读数` | **本轮真的跑出来的输出摘录** | **10/111**（其余 `—`） |
| `分母` | 只填输出自己写出来的分母 | 6/111（其余 `—`） |
| `未核标记` | `RERUN-OK` / `RERUN-FAIL:…` / `NO-CMD` / `NOT-RERUN` | 111/111 |

⚠ **照抄不是手抄**：生成器 `build_evidence_fields_20261030.py` 写完后重新读盘，
逐行比对这 4 列与原账本 ⇒ `copied-cell mismatches: 0 (of 444 cells)`。
⚠ **`实测读数` 不许是转述**：每个摘录必须在 `logs/tmp/p2-rerun-20261030.out` 里**逐字出现**，
否则生成器 **REFUSING rc=2**（已喂靶：`--runlog` 指向空文件 ⇒
`REFUSING: excerpt for C05 not found verbatim …` rc=2）。

**状态分布（分母 111）**：`RERUN-OK 9` · `RERUN-FAIL 1` · `NO-CMD 1` · `NOT-RERUN 100`

---

## 2. 抽样规则（先定后跑，⛔ 不挑容易的）

账本顺序，取 0 基下标 **4, 14, 24, …**（每 10 行取 1），得 **11 条**：

```
C05, C15, C25, C35, C45, C55, C65, C75, C85, C95, C105
```

覆盖 `inferred` 2 条 / `measured` 8 条 / `cited` 1 条，跨 §2.2 / §3.1 / §3.3 / §3.6 / §4.2 /
§4.4 / §6.4 / §6.6 / §8 —— 不是挑「好跑的那几个」。

### 2.1 结果（完整捕获：`logs/tmp/p2-rerun-20261030.out`）

| id | rc | 实测读数（逐字摘自捕获） | 分母 | 标记 |
|---|---:|---|---|---|
| C05 | 2 | `syntax error near unexpected token` | — | **RERUN-FAIL**：`复跑命令` 字段是散文，不是命令 |
| C15 | 0 | `（3 个假阳）` | — | RERUN-OK |
| C25 | 0 | `我**没有**独立复核的 9 条` | 9 条（自报） | RERUN-OK |
| C35 | 0 | `total gain k=16 -> k=48 : 180 items` | 224 | RERUN-OK |
| C45 | 0 | `G1 臂集覆盖两个候选 argmax（plain=31 / lrweighted=48） : PASS` | 10 道闸 | RERUN-OK |
| C55 | 0 | `[(10, 'D1'), (13, 'D2'), (15, 'D3'), (17, 'D4'), (19, 'D3')]` | 5 行定义 | RERUN-OK |
| C65 | 0 | `blocklevel hit/applicable [('D1', 4, 5), ('D2', 16, 24), ('D3', 1, 2), ('D4', 31, 56)]` | 5/24/2/56 | RERUN-OK |
| C75 | 0 | `n 240 ok==third 215 okT/thirdF 17 okF/thirdT 8` | 240 | RERUN-OK |
| C85 | 0 | `RESULT: CALLER-CENSUS-OK` | 16 行 / 5 面 | RERUN-OK |
| C95 | — | `—` | — | **NO-CMD**（`source_cmd` 为空；外部文献） |
| C105 | 0 | `L0 45/48 = 0.9375 · L16 43/48 = 0.8958 · L31 36/48 = 0.7500 · L48 39/48 = 0.8125` | 48/臂 | RERUN-OK |

**9 OK / 1 FAIL / 1 NO-CMD**（分母 11）。

### 2.2 两处**行为观察**（⚠ 不是缺陷判决）

1. **C05**：`复跑命令` 那一格不是命令，是「NOT RECOMPUTABLE - …」的一段散文，末尾才跟着两条 `sed`。
   bash 直接报语法错误（`(` 未转义）⇒ **照写跑不通**。
2. **C25**：`source_file:line` 指 `:2759-2773`，那段里表格只有 **7 行**；标题说「9 条」。
   实测 `sed -n '2774,2782p'` 里还有 **2 行**（`ledger:1143`、`ledger:1077`）+ 一句「这 9 条我一条都没复算」。
   ⇒ **引用区间少了两行**，但结论（9 条未核）不变。⚠ 这是「指针没盖住它指的整张表」，不是「多报」。

---

## 3. 字段形状的普查（分母 111）

判据（写死在生成器 `census()` 里）：`source_cmd` 的**首个非空 token** 是否属于命令工具集
（`python/sed/grep/ls/cat/wc/head/tail/awk/jq/sha256sum/diff/find/git/sqlite3/comm/sort/uniq/cut/tr/echo/cd/…`）。

```
census: source_cmd empty=7 ['C87', 'C90', 'C91', 'C92', 'C93', 'C94', 'C95']
census: source_cmd starts with prose=6 ['C02', 'C05', 'C48', 'C61', 'C107', 'C109']
census: non-executable as written = 13 of 111
```

- 7 条**空**（C87/C90/C91/C92/C93/C94/C95）—— 其中 C93/C94/C95 正是 P1 补了引用的外部/时点类 claim。
- 6 条**以散文开头**：4 条自我声明 `NOT RECOMPUTABLE`（C02/C05/C48/C61），2 条写 `see <文档> §`（C107/C109）。
  ⚠ 其中 C05 的散文**后面**跟着可跑的两条 `sed`；C107/C109 指向的文档里**可能**有脚本 ——
  「字段不是命令」⛔ 不等于「没有命令」，本轮**没有**逐条去把它挖出来。

⇒ **13/111 的 `复跑命令` 按字面跑不起来**。这是**形状**缺口，⛔ 不是证据缺口。

---

## 4. 本轮的**工具**缺陷（两条，都记下来，因为它们会假造「复跑失败」）

1. **shell 选错**：第一版运行器用 `shell=True`，Windows 下是 `cmd.exe`，`;` 不分割
   ⇒ C65 报 `ls: cannot access '…csv;'`、rc=2。**那不是行的问题，是我的量具。**
   改成 POSIX shell 后 C65 rc=0。
2. **`bash` 不是 bash**：改 POSIX 后写 `["bash","-c",cmd]`，Python 解析到的**不是** Git Bash
   ⇒ 11 条全 rc=1、stdout 与 stderr **双空**（看起来像「全部失败」）。
   实测修法：`cygpath -w /usr/bin/bash` ⇒ `D:\Git\usr\bin\bash.exe`，写死该路径后 9 条 rc=0。
   ⇒ ⚠ **报 rc 必须先说「哪条解释器 / 哪个 shell」**（同族：报 rc 必须先说哪条 python）。

两条都写进了运行器注释，`logs/tmp/p2_run_sample_20261030.py`。

---

## 5. ⚠ 本文件不主张的事

1. **`NOT-RERUN` = 100/111**。本轮只**实测**了抽样 11 条；其余 100 条的读数**没有**被我复跑，
   它们原来的 `source_cmd` 是否可跑，**只有 §3 的普查口径**那一层的信息。
   ⛔ 不许把「CSV 有 111 行、7 列都非空」读成「111 条证据都核过了」。
2. **`分母` 列 6/111**：只有输出自己打出分母的那几行才填。`—` 的意思是「这行的输出没有给分母」，
   ⛔ 不是「分母是 0」也不是「没有分母」。
3. **`check_claim_ids.py` 的 PASS 与证据无关**（§0 的反喂已证）。它仍然是**文本同一性**闸，且仍然有效。
4. 抽样 11 条**不代表**另外 100 条的质量；本文件没有对它们做任何推断。
5. C25 的「少两行」是**观测**（我用 `sed` 读到了 2774–2775 还有两行），
   ⛔ 不是「该行结论错了」——结论（9 条未核）在散文里逐字成立。

---

## 6. 复跑

```
python -X utf8 docs/llm-lifecycle-paper-20261029/build_evidence_fields_20261030.py
python -X utf8 logs/tmp/p2_run_sample_20261030.py logs/tmp/p2-rerun-20261030.out
python -X utf8 docs/llm-lifecycle-paper-20261029/build_evidence_fields_20261030.py --runlog <空文件>   # 必须 REFUSING rc=2
python -X utf8 docs/llm-lifecycle-paper-20261029/check_claim_ids.py                                   # rc=0
python -X utf8 logs/tmp/p2_make_reverse_a_20261030.py                                                 # 重建假证据副本
python -X utf8 logs/tmp/p2-reverse-a-20261030/check_claim_ids.py                                      # 必须 PASS rc=0（=没牙）
python -X utf8 logs/tmp/p2-reverse/check_claim_ids.py                                                 # 必须 FAIL  rc=1（=有牙，在文本轴）
```

⚠ 两条反喂的 `rc` **必须相反**（0 / 1）。两条都 rc=0 或都 rc=1，说明喂靶没打到那个轴上。

第一条**幂等**：连跑两次 sha256 相同（`54003bcf…`）。
