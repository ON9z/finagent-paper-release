# 508 面泄漏：答案级穷举在 **s110o 语料**上的第一次读数 — 2026-11-05 13:2x

> 补 `AUDIT-F-C-LEAKAGE-20261105.md` 的**另一条通路**。
> 该审计做的是**题面级**（0/508）；记录的 12/508 出自 `LEAK-AUDIT-FACE508-20261104.md`，
> 对象是 **v7full 语料**。⚠ **答案级穷举从没在 s110o 语料上跑过** —— 本文补这一格。
> 全部数当场算（§4 复跑）。⛔ 零 GPU、零 API。

---

## §0 一句话

s110o 语料上答案级穷举 = **12 / 508（2.4%）**，与旧审计的 12 **数值相同**。
⭐ 而这 12 道**三臂全对**（底模 12、老师 12、学生 12）⇒ 它们对「学生超过老师」的净差**贡献恰好为 0**。
⇒ **两条通路不矛盾**：它们是不同的通道，都指向「泄漏不解释 +99」。

---

## §1 我在这条上先算错过一次（逐字留证）

第一版我用 `criteria.args_any`（**全部可接受答案**）比对，得到 **501/508 = 98.6%**。
⚠ 我当场把它标成**不可信**并丢弃，理由：判据粒度粗于事实粒度（准则 29）。

### 1.1 为什么 501/508 是平凡上界（不是泄漏）

| 量 | 值 |
|---|---:|
| 训练语料里 `get_industry_stocks` 覆盖的行业名 | **31** |
| 508 面**全部可接受**行业名（`args` ∪ `args_any` 去重） | **65** |
| 语料覆盖 ⊇ 面可接受集 **整集**的题 | **67 / 508 = 13.2%** |

⇒ 「某道题**至少有一个**备选答案在语料里」在 42 个申万一级行业的封闭答案空间里**几乎必然成立**
⇒ 它量的是「答案空间够不够小」，⛔ 不是「这道题被抄了」。
⭐ 这正是准则 29 说的：**判据单位（答案值）比事实单位（哪道题）粗 ⇒ 只能出候选集，⛔ 不能出计数。**

---

## §2 正确的判据（与旧脚本逐字一致）

`logs/tmp/_mc4/_s416_leak_face508_20261104.py:75,82` 用的是

```python
tr.add((y["tool"], norm(y.get("args"))))                      # 只取 y_hard.args
hit = [t for t in face if (t["criteria"]["tool"],
                           norm(t["criteria"].get("args"))) in tr]   # 只取 criteria.args
```

⇒ **单个标准答案**，⛔ 不用 `args_any`。两条守卫原样带过来：
`（负控）假行业键不在 tr` · `（真值）hit 非空` —— 两条都通过。

| 对象 | 语料 | 命中 |
|---|---|---:|
| 旧审计（`LEAK-AUDIT-FACE508-20261104`） | `mc4_corpus_v7full_mixed_20261102` | **12 / 508** |
| **本文（首次）** | `magnet_corpus_v6_distract_20261030`（s110o 训练语料，1212 行 / 483 去重键） | **12 / 508** |

⭐ 两份**不同的语料给出同一个数** ⇒ 这 12 道是「标准答案式」的题（`criteria.args` 正好等于语料里的某一行），
与语料版本无关。

---

## §3 ⭐ 方向：这 12 道对净差贡献 = 0

| 组 | n | 底模 | 老师 | 学生 |
|---|---:|---:|---:|---:|
| **答案级命中** | 12 | **12** | **12** | **12** |
| 其余 | 496 | 127 | 380 | 479 |
| 全 508 | 508 | 139 | 392 | 491 |

⇒ 剔除这 12 道后：**学生 479 · 老师 380**，净差 **+99 → +99**（12−12=0），与旧审计的结论逐字一致。

### 3.1 ⚠ 一个必须写下的读法

这 12 道**三臂全对**不是巧合：它们就是「题面里的口语名**逐字等于**`criteria.args`」的那批，
底模本来就会。⇒ **泄漏若是真的，它也只泄漏了「大家都会的题」**。

⛔ 但**不许**由此说「没有泄漏」：
- 本文只排除**答案级逐字重合**这一条通道。
- ⛔ 不排除 `AUDIT-F-C-LEAKAGE §6.2` 那条**分布级耦合**（构建者看得见评测集、按题族取舍）。
- ⛔ 不排除「语料教了别的映射、模型由那批推出这批」。

---

## §4 两条通路合并后的口径（⭐ 这两句必须一起出现）

| 通道 | 粒度 | 对象 | 读数 |
|---|---|---|---:|
| **题面级**（`AUDIT-F-C-LEAKAGE`） | 同一道**题的文本** | s110o | **0 / 508** |
| **答案级**（本文） | 同一 `(tool, criteria.args)` | s110o（首次）· v7full（旧） | **12 / 508**，三臂全对 |

✅ **可写**：
> 在中心 508 面上，s110o 训练语料与评测题**题面级零重合**；
> **答案级穷举**重合 12 道（2.4%），而这 12 道**底模/老师/学生三臂全对**，
> 剔除后师生配对判决不变（+99，z=+9.23）。
> ⇒ **泄漏不解释「同题面（裸 vs 裸）」口径下的 +99。**

⚠ **必带（口径）**：上面这个 +99 是 `DEFINITION-SURPASS` 的 **D-A（裸题面）**。
该文件同时给了 **D-C（各自最好题面）= +2，z=+0.53，打平**；
508 面上**双方跑同一份 159 字契约原文**（X-D）是 **488 vs 494，净 −6，p=0.28628** ⇒ **判不了**
（`FINDING-INDUSTRY-ARM-MATRIX-20261104.md:61`，该件自己标注「508 子格无功效」）。
⇒ ⛔ **不许把 +99 写成不带口径的「学生超过老师」**，也 ⛔ 不许写成「泄漏不解释超越」——
学生的优势**在 X-D 上不存在**，本文只排除**泄漏**这一条替代解释。

⚠ **必带**：这两条都是**逐字重合**检测，⛔ 都不是「这个能力有没有被教」的检测。

---

## §5 ⛔ 本件不做的

- ⛔ 不据此外宣布「无泄漏」。逐字重合 ⊂ 泄漏的一小部分。
- ⛔ 不改 `AUDIT-F-C-LEAKAGE` / `LEAK-AUDIT-FACE508` 的任何已发布数（本文是**加法**，不是订正）。
- ⛔ 不使用 501/508 这个数（§1 已作废，留档只为记录我算错过一次）。

---

## §6 复跑

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -c "
import json,pathlib
F=pathlib.Path('C:/Users/<USER>/finagent'); R=F/'logs/holdout/tc1095_run_20261026'
C=F/'logs/tmp/_mc4/magnet_corpus_v6_distract_20261030'
n=lambda a: json.dumps(a or {},ensure_ascii=False,sort_keys=True)
tr={(y['tool'],n(y.get('args'))) for y in (json.loads(l).get('y_hard') or {} for l in (C/'y_hard.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()) if isinstance(y,dict) and y.get('tool')}
K=json.loads((R/'K_SET_906_20261026.json').read_text(encoding='utf-8')); ks=set(K) if isinstance(K,list) else set(K.get('ids') or [])
T={json.loads(l)['id']:json.loads(l) for l in (R/'tasks.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()}
face=[i for i in T if i in ks and (T[i].get('criteria') or {}).get('tool')=='get_industry_stocks']
hit=[i for i in face if (T[i]['criteria']['tool'],n(T[i]['criteria'].get('args'))) in tr]
assert ('get_industry_stocks',n({'industry':'__不存在的行业__'})) not in tr
assert len(hit)>0
b={x['id']:x['ok'] for x in json.loads((R/'s20261019_tc1095_base_BASE_nf4.json').read_text(encoding='utf-8'))['detailed']['B_nf4']}
t={x['id']:bool(x['ok']) for x in json.loads((F/'logs/tmp/_mc4/s110d_toolchoice_A.json').read_text(encoding='utf-8'))}
s={x['id']:bool(x['ok']) for x in json.loads((F/'logs/tmp/_mc4/evals_s110o_20261102/s110o_S0.json').read_text(encoding='utf-8'))}
print('答案级命中 %d/%d | 这 12 道 BASE %d 老师 %d 学生 %d'%(len(hit),len(face),sum(b.get(i,0) for i in hit),sum(t.get(i,0) for i in hit),sum(s.get(i,0) for i in hit)))
"
```
