# 每池噪声地板登记（2026-11-02）

> 起因：2026-11-02 发现一个方法缺陷 —— 把某个池上测出来的噪声地板，用到过另一个分母的池上。
> 实例：`_s133` 拿 1095 池的地板 39 去比 888 池上的余量 6（两份文件末尾 §5 已订正）。
> 本文的目的：**给每一个我们报过净差 / 判过「读得出·读不出」的池，登记它自己的地板**；
> 找不到重复运行对的，就写「地板未测」—— ⛔ 不估、⛔ 不拿同类池推、⛔ 不跨池缩放。

生成方式：全只读，零 GPU，零 API。数据源 = 仓内既有评测工件。

---

## 1. 口径（读表前先读这一节）

**地板（flip floor）定义**
> 同一批题面的两次重复运行之间，逐题判分结果的翻面数 ÷ 该次对比的题数。

**配对成立的四个条件（缺一不算）**

| # | 条件 | 判据 |
|---|---|---|
| 1 | 同一 id 集 | 两次运行的 `id` 集合完全一致 |
| 2 | 题面未被改写 | 涉及题面版本变化的，只取 `input` 字段**逐字相同**的子集（本文单列） |
| 3 | 是运行，不是副本 | 整份文件 sha256 去重；**同一 `finished_at` 但内容不同的，判为人工改写的夹具**，不算运行 |
| 4 | 对齐键 = `id` | 逐题按 id 配，⛔ 不按行序 zip（仓里已有行序无关的池，按位置配对会造出假翻面） |

**变异源必须分层 —— 它们量的是三件不同的事**

| 变异源 | 含义 | 能不能当「地板」 |
|---|---|---|
| greedy 同权重重跑 | 同一 adapter、同一 decoding、同一 max_new，隔一段时间再跑 | ✅ 最干净的地板 |
| 不同训练 seed / 不同训练批 | adapter 目录不同，题面与解码相同 | ✅ 是地板（题目随训练批次变的那部分） |
| 采样（temp>0，多次 draw） | 同一 adapter 同一题，`do_sample=true` 多次抽取 | ✅ 是地板，但**只对同温度成立** |
| 换题面版本 / 换 arm | 题面文本或提示块被改写 | ❌ **不是地板，是效应**（本文只用它证明「换题面」的方向，不进地板表） |

**关于「39」**
> 仓里**没有找到** 1095 池地板 39 的推导出处（源文件、分母、配对标都没有）。
> 本文实测的 1095 池 seed 对落在 26–43 翻面（2.37%–3.93%），39 落在量程内 ——
> 但「39」这个具体数**来源未核**，不能当既有事实引用。

**关于副本**
> 扫描 1,166 份评测工件（`logs/tmp/_mc4`、`logs/holdout`、`<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101`），
> 按**整份文件 sha256** 去重后只剩 **576 份**唯一内容。
> 典型如 `_fixture_h2sam/verdict/sam_d0|d26|d27|guard13|guard14/` 是对同一份运行的 5 份人工改写（`finished_at` 相同、ok 不同）；
> 这类副本若不去重，会把「1 次运行」数成「5 次运行」。

---

## 2. 主表：已测出地板的池

> 所有路径相对仓根 `C:/Users/<USER>/finagent/`。
> 「可复算?」= 按 §5 的脚本能逐题复现；✔ 表示本次已实跑并给出数字。

| 池 | 分母 | 配对来源件 A / B | 对齐键 | 翻面数 | 率 | 可复算? | 变异源 |
|---|---:|---|---|---:|---:|---|---|
| tc1095 | 1095 | `logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json` / `logs/tmp/_mc4/evals_v6_rerun_20261031/s20261019_tc1095r0_arms_v6_20261030.json` | `id` | **0** | **0.00%** | ✔ | greedy 同权重、同 adapter 目录，隔 6.4h 重跑 |
| tc1095 | 1095 | 同上 A / `logs/tmp/_mc4/evals_v6_r1_20261031/s20261019_tc1095r1_arms_v6_r1_20261031.json` | `id` | **0** | **0.00%** | ✔ | greedy 重跑（另一份导出权重） |
| tc1095 | 1095 | 同上 A / `logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json` | `id` | 33 | 3.01% | ✔ | 不同训练 seed |
| tc1095 | 1095 | `logs/tmp/_mc4/evals_v5n2_20261101/s20261020_tc1095v5n2_arms_v5_n2_20261101.json` / `logs/tmp/_mc4/evals_v5n3_20261101/s20261021_tc1095v5n3_arms_v5_n3_20261101.json` | `id` | 26 | 2.37% | ✔ | 不同训练 seed（最小） |
| tc1095 | 1095 | 上面 v6 A / `logs/tmp/_mc4/evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json` | `id` | 28 | 2.56% | ✔ | 不同训练 seed |
| tc1095 | 1095 | `logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json` / `logs/tmp/_mc4/evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json` | `id` | 43 | 3.93% | ✔ | 不同训练 seed（最大） |
| tc1095 | 1095 | `logs/tmp/_mc4/evals_s3_20261102/s20261019_s3_t070_v6_d0.json` / `..._v6_d1.json` | `id` | 63 | 5.75% | ✔ | 采样 temp=0.7（该配置 3 对：56/61/63） |
| tc1095 | 1095 | `logs/tmp/_mc4/evals_s3_20261102/s20261019_s3_t100_v6_d0.json` / `..._v6_d1.json` | `id` | 125 | 11.42% | ✔ | 采样 temp=1.0（该配置 3 对：115/125/130） |
| **K-906** | **906** | `logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json` 落到上面 v6 / v6_rerun 两份 | `id` ∩ K 集 | **0** | **0.00%** | ✔ | greedy 同权重重跑 |
| K-906 | 906 | 同上 v6 / v6_r1 | `id` ∩ K 集 | **0** | **0.00%** | ✔ | greedy 重跑 |
| K-906 | 906 | v6 / r2（同 tc1095 两件） | `id` ∩ K 集 | 26 | 2.87% | ✔ | 不同训练 seed |
| K-906 | 906 | v5n2 / v5n3 | `id` ∩ K 集 | 20 | 2.21% | ✔ | 不同训练 seed（最小） |
| K-906 | 906 | v6 / v6n3 | `id` ∩ K 集 | 23 | 2.54% | ✔ | 不同训练 seed |
| K-906 | 906 | r2 / v6n3 | `id` ∩ K 集 | 31 | 3.42% | ✔ | 不同训练 seed（最大） |
| K-906 | 906 | `evals_s3_20261102/s20261019_s3_t070_v6_d0|d1|d2` 三对 | `id` ∩ K 集 | 42–47 | 4.64%–5.19% | ✔ | 采样 temp=0.7 |
| K-906 | 906 | `evals_s3_20261102/s20261019_s3_t100_v6_d0|d1|d2` 三对 | `id` ∩ K 集 | 83–96 | 9.16%–10.60% | ✔ | 采样 temp=1.0 |
| contract_288 | 288 | `logs/tmp/_mc4/deepseek_full288_cf7.json` / `logs/tmp/_mc4/deepseek_full288_cf7_r2.json` | `id` | **6** | **2.08%** | ✔ | 同题面同日重跑（相隔 3 分钟） |
| contract_288 | 288 | `deepseek_full288_cf7.json` / `deepseek_full288_cf7_s109.json` | `id` | 6 | 2.08% | ✔ | 同题面跨 19 天重跑 |
| contract_288 | 288 | `deepseek_full288_cf7_r2.json` / `deepseek_full288_cf7_s109.json` | `id` | 6 | 2.08% | ✔ | 同题面跨 19 天重跑 |
| contract_142（子集） | 142 | `deepseek_full288_cf4.json` / `deepseek_full288_cf7_s109.json`，**只取 `input` 逐字相同的 142 题** | `id` + 题面逐字比对 | **3** | **2.11%** | ✔ | 同题面（不同 prompt 版本里的公共题） |
| contract_142（子集） | 142 | `deepseek_full288_cf7.json` / `deepseek_full288_cf7_r2.json` | 同上 | 0 | 0.00% | ✔ | 同题面同日重跑 |
| exam_v4 | 384 | `logs/tmp/_mc4/_fixt_full_l1_20261020/_ruler_runs/teacher_vote0_mc4_exam_v4_teacher_vote0.json` / `teacher_vote1_...json` | `id` | 37 | 9.64% | ✔ | 老师 3 票中的第 1–2 票 |
| exam_v4 | 384 | 同上 vote0 / vote2 | `id` | 30 | 7.81% | ✔ | 老师 3 票中的第 1–3 票 |
| exam_v4 | 384 | 同上 vote1 / vote2 | `id` | 35 | 9.11% | ✔ | 老师 3 票中的第 2–3 票 |
| hard_ruler_v1 | 224 | `_fixt_full_l1_20261020/_ruler_runs/s20261015_ruler_distill_v2_magnet_arm_7b.json` / `s20261016_...json` | `id` | 18 | 8.04% | ✔ | 不同训练批（该族 10 对：4–19） |
| hard_ruler_v1 | 224 | `.../s20261015_ruler_distill_v2_scale71_arm_7b_s15_18.json` / `s20261016_...json` | `id` | 9 | 4.02% | ✔ | 不同训练批（该族 10 对：5–21） |
| hard_ruler_v1 | 224 | `.../s20261015_ruler1_arms_L0.json` / `s20261016_...json` | `id` | 3 | 1.34% | ✔ | 同 arm、不同训练批（该族 3 对：3–6） |
| hard_ruler_v2 | 304 | `.../s20261015_ruler2_distill_v2_magnet_v2_arm_7b.json` / `s20261016_...json` | `id` | 7 | 2.30% | ✔ | 不同训练批（该族 10 对：4–20） |
| hard_ruler_v2 | 304 | `.../s20261015_ruler2_distill_v2_scale71_arm_7b_s15_18.json` / `s20261016_...json` | `id` | 15 | 4.93% | ✔ | 不同训练批（该族 10 对：9–28） |
| hard_ruler_v3 | 240 | `.../s20261019_ratrule3_arms_L0_rat.json` / `.../s20261019_student_rule_v3_arm-R_nf4.json` | `id` | **0** | **0.00%** | ✔ | greedy 同 adapter（`arms_L0_rat/s20261019`），相隔 14h |
| exam_v3 | 390 | `.../s20261019_v3exam_arms_L0.json` / `.../s20261015_v3exam_arms_L0.json` | `id` | 17 | 4.36% | ✔ | 同 arm、不同训练批 |
| tool_contract_v1 | 203 | `logs/tmp/_mc4/arms/C0/s20261021/eval_ruler.json` / `C0/s20261024/eval_ruler.json` | `id` | 0 | 0.00% | ✔ | 不同训练批（C0 族 10 对：0–3） |
| tool_contract_v1 | 203 | `logs/tmp/_mc4/arms/A/s20261021/eval_ruler.json` / `A/s20261025/eval_ruler.json` | `id` | 5 | 2.46% | ✔ | 不同训练批（A 族 10 对：1–5） |
| tool_contract_v1 | 203 | `logs/tmp/_mc4/arms/B/s20261021/eval_ruler.json` / `B/s20261024/eval_ruler.json` | `id` | 7 | 3.45% | ✔ | 不同训练批（B 族 10 对：0–7） |

### 2.1 这张表怎么读

1. **同一个池，不同变异源，地板可以差一个数量级。** tc1095 上 greedy 重跑是 **0/1095**，换训练 seed 是 **2.4–3.9%**，temp=0.7 采样 **4.4–6.5%**，temp=1.0 采样 **10.5–11.9%**。
   引用「某池地板 ≈2%」时，必须同时说清**是哪种重复**；否则这句话在 greedy 上会把「零翻面」误判成「有噪声」，在 temp=1.0 上会把 11% 的噪声当成信号。
2. **K-906 继承了 tc1095 的同名配对，但地板略小**（seed 2.21–3.42% vs 2.37–3.93%，采样 4.6–5.2% vs 4.4–6.5%）。
   ⇒ K-906 上的地板**必须用它自己的**，不能直接搬 1095 的；差 0.2–0.5 个百分点在 906 分母上就是 2–5 道题。
3. **exam_v4 的地板是老师侧的**（三票之间 7.8–9.6%），比 tc1095 学生 seed 地板高一个档。
   这不是矛盾：deepseek 老师是 API 采样，题目分布也不同；⛔ 不能拿 9.6% 去当学生侧地板。
   ⚠ 这三票**不是三次独立 API 运行**：`meta` 写着 `repeat: 3`，三个 vote 件都是从
   `evals/frozen/mc4_exam_v4/deepseek-flash_teacher.json` 的 `ok_votes` 数组派生（`derived_vote: 0/1/2`），
   是**同一次老师评测里的 3 次采样**。用作「老师抽样地板」成立，用作「跨日重跑地板」不成立。
4. **contract_288 的 2.08% 三对完全一致**（3 分钟、19 天、跨版本公共题各一对），是本次最稳的一个数。
   注意 2.08% = 6/288，而两对翻的面**只有一半重合**：`cf7/cf7_r2` 翻 6 道、`cf7/cf7_s109` 翻 6 道，
   交集 3 道（`cf4_to_0033`、`cf4_to_0034`、`cf4_to_0073`）、并集 9 道 —— 地板量的是**翻面数**，不是净差。
5. **换题面的差异不是地板。** `cf4 vs cf7_s109` 在 288 上是 47 翻面（16.3%），在「逐字相同的 142 题」上只有 3（2.1%），在「不同的 146 题」上是 44（30.1%）。
   ⇒ 44/146 这一格是**题面改写的效应**，把它当地板会把效应吃掉。

---

## 3. 地板未测：拿不到重复运行对的池

> 这些池 ⛔ 不许填任何数。要用它们报净差，先补一次重复运行（同题面、同配置），再回来登记。

| 池 | 分母 | 仓里有什么 | 为什么未测 |
|---|---:|---|---|
| **exam_v5** | 504 | 仅 `logs/tmp/_mc4/evals_exam45_20261102/mc4_exam_v5.json` 一份学生件（R_nf4, 28/504）；`evals/frozen/mc4_exam_v5/` 里没有老师重复件 | 全程只跑过一次，没有第二个同题面运行 |
| **888（exam_v4+exam_v5 合并）** | 384+504 | 见上两行 | exam_v5 无重复对 ⇒ 合并池整体无重复对。⛔ 不许拿 exam_v4 的 9.6% 或 tc1095 的 2% 去填 |
| **exam_v6** | 144 | 学生侧 `s20261019_v6_arms_L0.json`(132/144) 与 `s20261019_v6_arms_L0_rat.json`(127/144) 是**不同 adapter 目录**；老师侧 `v6_teacher_deepseek-flash.v2/.v3.json` 都是 144/144（天花板） | 学生侧没有同 adapter 的第二跑；老师侧饱和，0 翻面是天花板效应、不是地板 |
| **exam_v7** | 144 | 仅 `logs/tmp/_mc4/evals_examv7_20261102/v6.json`（91/144, max_new=4096）；与 exam_v6 只有 88/144 题面逐字相同 | 只有一次运行；且与 v6 不同题面 |
| **abl_v2** | 231 | 1 份真实运行 `s20261019_abl_v2_arms_v6_20261030.json`(145/231) + 4 份 `_selftest_abl/S1–S4.json` | 那 4 份是**合成夹具**（`finished_at=None`、`adapter=None`、逐题翻转由脚本写入），不是运行 |
| **posp** | 130 | 1 份真实运行 `s20261019_posp_arms_v6_20261030.json`(111/130) + 4 份 `_selftest_posp/T1–T4.json` | 同上，4 份是合成夹具 |
| **ablate_84** | 84 | `logs/tmp/_mc4/evals_ablate_20261102/A0|A0q|A1p|A1n|A1d|A2p|A2d|A3.json`（8 个 arm，62/58/60/61/64/61/62/64） | 8 个是**不同消融条件**（提示/量化/剂量不同），不是同条件重复 ⇒ 它们之间是效应，不是地板 |
| **stock_industry_v1** | 190 | `_stock_runs/s20261023_batchfull_N1.json` 等，全部 ok=0；另有 6 份 `_selftest_fx/*.json` 也是 0 | 全池 0 分为**退化**（尺子在这池上无区分度）⇒ 「0/190 翻面」不构成噪声估计 |

**另有一条容易误用的对照：**
- `logs/tmp/_mc4/full_eval_20261009.json` vs `full_eval_rest_20261009.json`（同为 203 题）实测 14/203（6.9%）。
  ⚠ **这不是地板**：前者的 `arm_definition` 是 `{B_nf4, R_nf4}`，后者是 `{M_nf4, B_bf16, R_bf16, M_bf16}` —— 两组不同 arm，14 翻面是 **arm 差**。
  该 203 池的地板只能取 §2 里的训练批族（0–3.45%）。

---

## 4. 对「39」这条既有引用的处理

| 项 | 状态 |
|---|---|
| 「1095 池地板 = 39」 | **来源未找到**。全仓 grep `39` 与地板相关的文件，只在 `_s133_cf4-v7-decomposition_20261102.md` 的正文里出现，没有配对标、没有分母、没有生成脚本 |
| 39 与实测量程的关系 | 39/1095 = 3.56%，落在本文实测 seed 对 26–43（2.37–3.93%）的中段 ⇒ **数量级不冲突，但具体值未核** |
| 建议 | 下次引用改用本文的区间 + 变异源；⛔ 继续把 39 当常数 |

---

## 5. 复算方法（照这个跑就能得到表里的每一个数）

对每一对 `(A, B)`：

```python
# 1) 取逐题判分
def load(p):
    d = json.load(open(p, encoding='utf-8'))
    if isinstance(d, dict) and isinstance(d.get('detailed'), dict):
        rows = list(d['detailed'].values())[0]      # 单 arm 件
    elif isinstance(d, dict) and 'recs' in d:
        rows = d['recs']                            # exam_v4/v5 件
    else:
        rows = d                                   # deepseek_full288_*.json 是裸 list
    return {str(r['id']): bool(r['ok']) for r in rows}

# 2) 按 id 对齐，不按行序
c = sorted(set(A) & set(B))
flips = sum(1 for i in c if A[i] != B[i])
rate  = flips / len(c)
```

**已知陷阱（本次踩过 / 已规避）**

| 陷阱 | 后果 | 本次处置 |
|---|---|---|
| 按行序 `zip(oksA, oksB)` | 行序不同的池会造出假翻面 | 全部改成按 `id` join |
| 不去重副本 | `_fixture_h2sam` 一族把 1 次运行数成 5 次 | 整份文件 sha256 去重（1,166 → 576） |
| 把同一 `finished_at` 的人工改写当运行 | 翻面数变成「夹具改了几道」 | `finished_at` 相同且内容不同 ⇒ 判夹具，剔除 |
| 拿 `full_eval` 与 `full_eval_rest` 比 | 14/203 被读成地板 | 查 `arm_definition`，确认不同 arm ⇒ 剔除 |
| 把换题面的差异当地板 | 30.1% 被读成噪声 | 先按 `input` 逐字比对切公共子集 |
| 跨池缩放 | 39/1095=3.56% 直接乘 888 | ⛔ 本文不提供任何跨池率 |

---

## 6. 一句话交付

- **已测（9 个池）**：tc1095、K-906、contract_288（含 142 公共子集）、exam_v4、hard_ruler_v1、hard_ruler_v2、hard_ruler_v3、exam_v3、tool_contract_v1。
- **未测（8 个池）**：exam_v5、888、exam_v6、exam_v7、abl_v2、posp、ablate_84、stock_industry_v1。
- **最高优先级补测**：`exam_v5`（888 的缺口就在它身上）。
  ⚠ **⛔ 不是「同一个 checkpoint 再跑一遍」** —— tc1095 已实测同权重 greedy 重跑 = **0/1095 = 0.00%**，
  拿它当 888 的地板必然得到 0，而「两臂/超越老师」需要的变异源是**不同训练 seed**。
  ⇒ 正确做法：**同配方训第二个 seed，各评一次**，再按本表的口径算翻面率。

---

*本文只读产出：未改账本、未新增守卫、未写库、未 commit。*
