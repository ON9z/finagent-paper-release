# 老师的失败是**接口**，不是**能力** —— 601 道逐题分解（2026-11-05 14:1x）

> 口径：本文每个数都是**本轮当场算的**（命令在 §5），⛔ 无转述。
> ⚠ 但见 §4「可比性缺口」——两份产物的 `meta` 不同壳，⛔ 不能当成同一条流水线出的。

---

## §0 一句话

在 `mc4_compute_v1` 的同一批 601 道上，「有工具契约」与「无工具契约」两种表达下，
**老师的失败集交集 = 0**。⇒ 老师的残差**不是「某些题不会」**，而是**换一种接口，错的题就换一批**。
⇒ ⭐ 它测出来的是**接口噪声**，⛔ 不是能力上限。

---

## §1 两份产物（⛔ 先列身份，再读数）

| | `mc4_compute_v1_teacher.json` | `s330_teacher_Tp_mc4_compute_v1.json` |
|---|---|---|
| `meta` 键 | **11 个**：`acc finish_reasons gated max_tokens model n peak_now prereg ruler side temperature`（⚠ **订正**，原文写「只有 `model`/`max_tokens`」是**错的**，见 §4 订正 A） | **15 个**：另加 `arm='Tp'` / `contract`(非空) / `done` / `n_done` / `n_total` / `peak_override` |
| 工具契约 | **无**（`meta` 里没有 `contract` 键 ⇒ 推断为无，⚠ 推断非实测） | 有：`{"calc": {"fn": …, "rows": […]}}`，**只输出 calc 不输出 answer** |
| n / ok | 601 / **597** | 601 / **599** |
| `recs` 键 | **12 个**：`agg answer code completion_tokens finish_reason id ok prompt_tokens raw reasoning_tokens stage why` | **11 个**：`agg calc code completion_tokens finish_reason id ok ok_raw raw why why_raw`（⚠ **不是同一组键**，见 §4 订正 B；**共有 8 个**） |

⚠ **`597/601` 与 `599/601` 不是矛盾，是两条臂**（见
[[work-style-two-denominators-both-correct]] 的第 8 个实例）。**两个分母都对，⛔ 不许相减。**

---

## §2 逐题分解 —— 失败集**不相交**

```
id 集相同: True   601 / 601
bare 错 4 · Tp 错 2 · 交集 0
```

| 产物 | id | 失败性质（读 `why` + `raw`） |
|---|---|---|
| bare | `cmpv1_002838_avg_close` | 算术错：期望 `22.97`，实得 `22.55` |
| bare | `cmpv1_600731_max_drop` | 算术错：期望 `-3.58`，实得 `-2.89` |
| bare | `cmpv1_600648_up_streak` | 计数错：期望 `4`，实得 `3` |
| bare | `cmpv1_688711_max_dd` | **不是模型错**：`why='调用异常 HTTPError'`，`raw=None`，`finish=None` |
| Tp | `cmpv1_000518_max_drop` | `why='无calc:rows 形状不对'`，`raw={"calc":{"fn":"max_drop","rows":[]}}` |
| Tp | `cmpv1_300568_avg_close` | 同上，`raw={"calc":{"fn":"avg_close","rows":[]}}` |

### 2.1 ⭐ 契约**救回了全部 4 道**，而且救法是显式列出全部行

```
bare 错而 Tp 对（4 道，含那道 HTTPError）:
  cmpv1_002838_avg_close   Tp.raw = {"calc":{"fn":"avg_close","rows":[1,…,20]}}
  cmpv1_600648_up_streak   Tp.raw = {"calc":{"fn":"up_streak","rows":[1,…,20]}}
  cmpv1_600731_max_drop    Tp.raw = {"calc":{"fn":"max_drop","rows":[1,…,20]}}
  cmpv1_688711_max_dd      Tp.raw = {"calc":{"fn":"max_dd","rows":[1,…,20]}}
```

⇒ 那 3 道**真算术错**在给了工具契约后**全部消失**（判分器替它算）。
⇒ 这也解释了既有的 `+226/+233 全部来自一个工具`：
**老师的算术本来就靠工具兜底，⛔ 不是靠推理。**

### 2.2 Tp 自己引入的 2 道，是契约没定义的第三种写法

契约**逐字**允许的写法是「**省略 `rows` 表示全部 20 行**」。实测老师在 601 道上用了三种写法：

| 写法 | 道数 | 占比 | 判分器 |
|---|---:|---:|---|
| 显式列出 `rows:[1..20]` | **381** | 63.4% | ✅ |
| **省略** `rows` | 218 | 36.3% | ✅ |
| 显式空 `rows:[]` | **2** | **0.3%** | ⛔ `无calc:rows 形状不对` |

⇒ ⭐ 同一件事有三种表达，老师**0.3% 的场合挑了判分器不接受的那一种**。
⚠ 而「`rows: []` 到底是『没有行』还是『全部行』」——**契约没写**。这是契约的空白，⛔ 不是模型的错。

---

## §3 这改变了三件事

### 3.1 老师在上文信息面上的错误，**逐条重新归类**（`mc4_compute_v1` 这一面）

| 类别 | 道数 | 能否靠训练消掉 | 能不能当「学生超越老师」的依据 |
|---|---:|---|---|
| 真算术 / 计数错（bare 臂） | 3 | 工具契约已消掉 ⇒ 不需要训练 | ⛔ 不能：一条契约就够，⛔ 不是能力 |
| 契约边界空白（Tp 臂） | 2 | 补一句契约就消掉 | ⛔ 更差：这是**改题面**，不是改模型 |
| 基础设施（HTTPError） | 1 | 重跑就消掉 | ⛔ 完全不行 |

⇒ ⭐ **这一面 601 道里，没有一道失败是「金融知识不会」。**

### 3.1b 另外三面也逐条看过（2026-11-05 14:2x 补，⛔ 同一轮内新增，不是新实验）

| 面 | 件 | recs 有 `ok` | 错 | 逐条性质 |
|---|---|---:|---:|---|
| `mc4_exam_v5` | `evals/frozen/mc4_exam_v5/deepseek-flash_teacher.json` | ✅ | **1** | `ex5_k09_C_08`：`ok_votes=[True,False,False]` ⇒ **3 票里 2 票错**，真错 |
| `mc4_abstain_v1` | `evals/frozen/mc4_abstain_v1/deepseek-flash_teacher.json` | ✅ | **0** | — |
| `mc4_composed_v1` | `logs/tmp/_mc4/mc4_composed_v1_teacher.json` | ✅（与 `ADJUDICATION` §1 的旧说法**相反**） | **0** | 600/600；⚠ 但 `max_tokens=3000`，**与其余三面 8192 不同壳** |

⚠⚠ **一条我自己差点写错的推断（留档，⛔ 不删）**：
`ex5_k09_C_08` 的 `raw` 逐字是 `{"fields":{"value":379.52,"premium":-71.26}}`，
**里面就是期望值 −71.26**，而 `why` 说「实得 28.74」。
我因此一度判「这是判分 bug，不是模型错」。⭐ **那个判断不成立**：
- 该条 `ok_votes=[True,False,False]` ⇒ **它是三票制**，而件里**只留了一份 `raw`**；
- 那份 `raw` **很可能就是投 True 的那一票**（⚠ 推断，未核）。
⇒ 正确句子：**「同一件里既有对票又有错票时，单份 `raw` 无法区分『模型错』与『判分错』」。**
⛔ 不许拿 `raw` 里出现期望值当「判分 bug」的证据。

### 3.1c 那么「5 错」应该怎么读

| 读法 | 数 | 依据 |
|---|---:|---|
| 表面 | **5** | 四面 `ok=False` 条数之和 |
| **扣掉基础设施** | **4** | 减去 `cmpv1_688711_max_dd`（`HTTPError`，`raw=None`） |
| 扣掉「工具契约可消」 | **1** | compute 那 3 道真算术错在 Tp 臂**全对** |

⚠ **⛔ 不许把最后一列读成「老师只错 1 道」**：Tp 臂是**另一种问法**，
而按 §2 的事实，换问法错的题就换一批（交集 0）。「扣掉」只在**同一个问法**内合法。
⇒ ⭐ 唯一稳的表述：**「模型真错 4 道 / 1825（0.22%）；其中 3 道是算术，给它一个计算器就没了。」**

### 3.2 对「超越老师」的直接影响：这一面**结构上不许出正号**

学生若被训练成「永远显式列 `rows:[1..20]`」，在 Tp 口径下 601 vs 599 **赢 2 道**——
⚠ 这是**纯格式伪影**，且它**恰好满足** `finagent-surpass-is-prompt-artifact-20261105` 描述的形状。
⇒ 把它写进 §K2（学生凭什么会）的反例清单：**K2 答不出「它在训练里见过同族」就不许报赢**。

### 3.3 修正我今天早些时候写下的一个数（⛔ 不静默改）

`finagent-teacher-incontext-error-base-rate-20261105` 记的是 **compute 597/601**。
本轮订正（**只订正，不推翻**）：那 4 道里 **1 道是 HTTPError**（`cmpv1_688711_max_dd`），
⇒ 老师**真实**错 = **3**，剔基础设施后的分母 = **600** ⇒ **3/600 = 99.50%**。
⭐ **14:2x 补：另外三面本轮也逐条复算了**（见 §3.1b）——
`exam_v5` 1 错（真错，三票里 2 票错）· `abstain_v1` 0 错 · `composed_v1` 0 错（⚠ 3000 预算壳）。
⇒ 记忆里的 **1825 / 错 5** 是**表面口径**；扣基础设施后 **1825 / 错 4**。
⛔ 但**四面不是同一个 `meta` 壳**（composed 3000、其余 8192），所以「1825」这个合计数本身
只能当**上界式的汇总**，⛔ 不能当「同一协议的 1825 次独立观测」（[[work-style-missing-harness-hash-means-not-comparable]]）。

---

## §4 可比性缺口（⛔ 不许等审稿人指出）

1. **两份产物的 `meta` 不同壳**：bare 件 **11 键**（含 `ruler=side=teacher`、`temperature`、`n`、`prereg`、`acc`），
   Tp 件 **15 键**（另加 `arm`/`contract`/`done`/`n_done`/`n_total`/`peak_override`）
   ⇒ **不是同一条流水线出的**，且**都没有 `harness_sha256`**
   （[[work-style-missing-harness-hash-means-not-comparable]]）。
   ⚠⚠ **订正 A（2026-11-05 14:1x 复算）**：本节原文逐字写「bare 件只有 `model`/`max_tokens`」——**那是错的**。
   实测该件 `meta` 有 **11 个键**，而且**含 `prereg`**（指向 `PREREG-DOSE-COMPUTE-20261103.md §6`）。
   ⇒ 后果**不是**「更不可比」，而是**相反**：bare 那一条**有预注册出处**，比原文描述的更可追溯。
   ⚠⚠ **订正 B（同一轮）**：本节原文逐字写「两者的 `recs` **键集完全相同** ⇒ 判分器输出模式一致」——**那也是错的**。
   实测 bare **12 键** / Tp **11 键**，**共有 8 个**（`agg code completion_tokens finish_reason id ok raw why`）：
   bare 独有 `answer prompt_tokens reasoning_tokens stage`，Tp 独有 `calc ok_raw why_raw`。
   ⇒ **那条「模式一致」的旁证作废** —— 它们**判的不是同一个对象**：
   bare 把模型吐的 `answer` 与金标比，Tp 把模型吐的 `calc` **交给工具执行**后再比（契约逐字：「系统会替你计算并填进 answer」）。
   ⭐ **而这恰好就是本研究要说的那件事**：两条臂的差别**不在模型，在「模型要吐什么」**。
2. **「无契约」是推断**：bare 件 `meta` 里**没有 `contract` 键**，我据此推它没给契约。⛔ 没读到生成它的脚本。
3. **单次采样**（无 votes）⇒ 0.3% 的 `rows:[]` 频率本身有抽样噪声。
4. ~~**只看了 compute 一面**（601 道）。其它面的同类分解**本轮未做**。~~
   ⚠ **本条已过期**：§3.1b 已把另外三面（exam / abstain / composed）逐条看过。
   ⛔ 但**只剩「A/B 两臂」这一步没做** —— 那三面**各只有一条臂**，
   ⇒ 「换接口失败集就换一批」这件事**只在 compute 一面被验过**，⛔ 不许外推到另外三面。

---

## §5 复跑（逐条可机械重算，⛔ 不含任何手抄数）

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -c "
import json,pathlib
M=pathlib.Path('C:/Users/<USER>/finagent/logs/tmp/_mc4')
def load(n):
    d=json.loads((M/n).read_text(encoding='utf-8'))
    return {r['id']:r for r in d['recs']}
bare=load('mc4_compute_v1_teacher.json'); tp=load('s330_teacher_Tp_mc4_compute_v1.json')
bb={i for i,r in bare.items() if r.get('ok') is not True}
bt={i for i,r in tp.items() if r.get('ok') is not True}
print(len(bare),len(tp),'交集',len(bb&bt))
for i in sorted(bb): print('bare错',i,bare[i].get('why'))
for i in sorted(bt): print('Tp错  ',i,tp[i].get('why'))
"
```

### 5.1 ⚠ 复算 §2.2 的写法普查时**必须先 `json.loads(raw)`**（2026-11-05 14:1x 我第一次复算就踩了）

`recs[].raw` 是**字符串**（`'{"calc": {"fn": "max_drop", "rows": []}}'`），⛔ 不是 dict。
我第一次写 `isinstance(raw, dict)` ⇒ 落进 else 分支，打印出 **`其他(NoneType) 601 100.0%`** ——
⚠ **它读起来像「601 道全都没有 calc」，而真相是我没解析**（[[work-style-placeholder-must-not-look-like-a-reading]]）。
`json.loads` 之后逐项复现：**显式 `rows` 列表 381（63.4%）· 省略 218（36.3%）· 空 `rows:[]` 2（0.3%）**，
且 **381 个显式列表的长度全是 20**（唯一值）。

⚠ **判据（本件的，⛔ 不是新闸）**：只报**道数**与**id**；⛔ 不把 2 道算成「老师掉到 99.67% 所以有余量」。
余量 = `老师真实错 ÷ 分母`，而这里**真实错 = 3/601（bare）· 2/601（Tp）中之一，且两者不相交** ——
⇒ 「老师的真实错」**不能把两个臂的错相加**（那是同一个老师、同一批题、两种问法）。
