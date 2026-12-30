# Citation closure — 2026-10-30 (P1)

> 对象：`CLAIMS-EVIDENCE.csv` 里 **40** 行「有行、正文无内联引用」的 claim（分母 111）。
> 产出方式：逐行二选一 —— **A 补引用**（在 `PAPER-DRAFT.md` 的具体句子插 `[C##]`）或
> **B 降级**（不写进正文，收进 `PAPER-DRAFT.md` **Appendix B**，⛔ 不删、⛔ 不改 CSV）。
> ⚠ **逐条表（§3）里的 id 不加方括号**（写 `C54`，不写 `[C54]`）：反向计数数的是方括号标签，
> 写方括号会把「未引用」自己数成「已引用」，量具被给它的那句话关掉。
> ⚠ **方括号只出现在 §1 的改动清单**（`[C46]` … `[C96]`）——那是**被插进正文的字面量**，
> 必须照抄才能复现这次改动；它们不改动计数，因为本文件已列入脚本的 `AUDIT_DOCS` 排除名单。
> ⇒ 这条规矩要写成「**哪些地方不加**」：初稿写的是「本文件一律不加」，而 §1 的改动清单里就有一整列方括号
> —— **一句「一律」逐行就能被推翻**，与 `PAPER-DRAFT.md` 前言里那条被撤掉的绝对断言同一个形状。

---

## 0. 边界

- 这是**论文支线**的产物。⛔ 不是主线判决，⛔ 不引用 v6 实验的任何结论，⛔ 不动主线台账。
- ⛔ 没有改 `src/**`，⛔ 没有 commit/push，⛔ 没有新增钩子/守卫。
- ⛔ **CSV 一个字节没动**（这是本条最容易被做假的地方：把账本改到计数变绿）。
  实测前后同值：

  ```
  sha256  c6a385318e745db2e88a8938f358ceb69051dab23eb066a628f631d2d05cb207
  bytes   72,969
  CRLF    112     裸 LF   0
  数据行  111（表头 1 行）
  ```

  ⇒ 缺口是用**正文侧**闭合的，不是用量具侧。

---

## 1. 改动清单（正文侧，8 处）

文件：`docs/llm-lifecycle-paper-20261029/PAPER-DRAFT.md`
改动前：72,413 bytes · sha256 `eb543012d3456e46…`（快照落在 `logs/tmp/paper-draft-pre-p1-20261030.md`，逐字节相同）
改动后：79,896 bytes · sha256 `a7bf042846e6d8de…` · CRLF 1,025 行 · 裸 LF 0

| # | 位置 | 改动 |
|---|---|---|
| 1 | 前言（`C92–C96` 那一句） | 改成 `C92` 单列（它仍在 Appendix B），并写明 `C93–C96` 在本轮补了引用 |
| 2 | §3.3 `:301` | 句末加 `[C46]` |
| 3 | §4.1 `:463` | 句末加 `[C93]` |
| 4 | §4.3 `:519` | `([C76], §6.5)` → `([C71], [C76], §6.5)` |
| 5 | §5.6 `:644` | `strict coverage figure (2 of 16)` 后加 `[C02]` |
| 6 | §5.6 `:648` | `([C85])` → `([C85], [C30])` |
| 7 | §8 `:871` | 句末加 `[C94]` |
| 8 | §8 `:883` | 句末加 `[C95]` |
| 9 | Appendix `:912` | `All returned rc = 0.` 后加 `[C96]` |
| 10 | §7 引用核对段 | 71/40/33/7 → **79/32/29/3**（全部实测，见 §3），并加指针指向 Appendix B |
| 11 | 文件末尾 | 新增 **Appendix B**（32 行表：id · § · 记了什么 · 为什么不是正文断言 · 最接近的正文段落） |

⚠ 行号会漂（本文件自己在 §7 写过这件事）。**引用请用 § 编号**，行号只作本轮定位。

---

## 2. A / B 的判据（写下来，好让第三个人复判）

- **A** ⟺ 正文里有**一句具体的话**，它断言的命题就是该行的核心命题（允许句子的数字是该行数字的子集）。
  条件：点开标签的读者落到的证据，支持的正是**那句话**。
- **B** ⟺ 正文没有断言它：它是装置史、补充统计量，或对某份文档内容的陈述而该内容未在此复现。
  ⇒ 收进 Appendix B，**保留原句**，并注明「最接近的正文段落」（若有）。
- ⚠ A/B **不是质量排序**。B 不代表那行不重要；它代表「正文没有这句话」。
  本轮**没有裁决**「正文该不该吸收其中某几行」——那是下一轮的事，Appendix B 里明写了这一点。

---

## 3. 40 行逐条

| id | CSV § | 选择 | 落点 | 理由 |
|---|---|---|---|---|
| C02 | §2.2 | **A** | §5.6 `:644` | 句子断言了 strict 口径的数字 2/16；该行补的正是句子所预设的「strict」定义（差必须可从形式系统本身导出） |
| C30 | §3.3 | **A** | §5.6 `:648` | 「§2.2 的五面计数是测量，且**不得**与覆盖计数合并」——该行的两条命题都在这一句里 |
| C46 | §3.6 | **A** | §3.3 `:301` | 「four-arm judge 报 4 个必须绿 + 2 个必须 cannot-judge」逐字命中 ⚠ CSV 的 § 写的是 3.6，断言实际在 3.3 |
| C71 | §4.3 | **A** | §4.3 `:519` | 该句给了 design effect 8.54 / 有效 n≈28 / sign p=1.0000 / Wilcoxon 0.3069 / permutation 0.1647 —— 正是该行算出的量；该行另记的 171 vs 136 与 item-level p 不在这句里，但同属该行 |
| C93 | §4.1 | **A** | §4.1 `:463` | 「第二次运行仍在进行、未产出评测件」逐字命中 |
| C94 | §8 | **A** | §8 `:871` | Wadhwa 那句的三种「增益是表层形式」的证据正是该行 |
| C95 | §8 | **A** | §8 `:883` | 「could not be verified」+ 标识符指向另一篇 + OpenReview `FcuJY1dK7s`，全在该段 |
| C96 | Appendix | **A** | Appendix `:912` | 「十六条命令 rc=0、zero-GPU、3.14.6」逐字命中 |
| C08 | §2.2 | B | Appendix B | statistic：flag 扫描的结论；正文只做调用者普查，未提该扫描 |
| C09 | §2.2 | B | Appendix B | history：覆盖断言是活的（多加一行闭合即红）；正文谈的是「没有东西会自己变红」 |
| C15 | §3.3 | B | Appendix B | history：checker 第一版的 3 个误报（裸文件名按仓根解析） |
| C16 | §3.3 | B | Appendix B | history：下游快照曾被改成愿望、随后回滚 |
| C17 | §3.3 | B | Appendix B | history：两道闸各自被它要查的那句话满足 |
| C19 | §3.3 | B | Appendix B | history：checklist 故意不阻断 |
| C25 | §3.1 | B | Appendix B | history：9 条未独立核实的缺陷报告，已禁止当结论 |
| C31 | §3.3 | B | Appendix B | history：extra-faces 闸拒绝把「no producer」当声明 |
| C32 | §3.3 | B | Appendix B | history：新表复用 case id ⇒ 悄悄改道了另一道闸的喂靶 |
| C39 | §2.1 | B | Appendix B | doc：**项目自己的**类比表说了哪部分可迁移、哪部分会误导；本论文的 §2.1 是另一张表 |
| C40 | §2.1 | B | Appendix B | history：项目自认仍在 base period（某次 ETA 错了 15 小时） |
| C43 | §3.6 | B | Appendix B | history：launcher 闸双向拒绝（999h 过 / 0.01h 拒 / 借来的费率表拒） |
| C45 | §3.6 | B | Appendix B | history：lifecycle 闸在当前树上跑绿 |
| C47 | §3.6 | B | Appendix B | history：空表上恒真的 drift 测试改成显式 not-applicable |
| C51 | §5.6 | B | Appendix B | statistic：ban 列标签分布 2/2/4/7/1（和=16） |
| C54 | §4.4 | B | Appendix B | statistic：124 块样本上触发 4/16/1/31（适用分母 5/24/2/56） |
| C55 | §4.4 | B | Appendix B | doc：交给盲标者的 D1–D4 定义冻结在单一文件（中文原本），§3.2 是其译文 |
| C59 | §4.4 | B | Appendix B | statistic：D1 5/124、D3 2/124 及 Wilson 区间 |
| C60 | §4.4 | B | Appendix B | statistic：D1/D3 的对照池各只有 1 块 ⇒ 只报逐块清单 |
| C61 | §4.4 | B | Appendix B | doc：D4 的 clear 故意取严格形式 |
| C63 | §4.4 | B | Appendix B | statistic：两条优先级规则在 164 个值里只差 1 个（001102/D4） |
| C68 | §4.4 | B | Appendix B | statistic：D3 的 32 条 na→clear 全带可溯引文（30 逐字节 / 2 仅标记差异 / 0 缺失） |
| C69 | §4.4 | B | Appendix B | statistic：D1 的 24 条；D1+D3 共 56 条可查引文，0 条伪造 |
| C72 | §4.3 | B | Appendix B | statistic：base 是单次贪心、teacher 是三次多数票 ⇒ **不是同预算**；正文只说「两件声明同一个 base 与同一个 teacher」 |
| C73 | §4.3 | B | Appendix B | statistic：第三票口径下 base 49 次、teacher 112/113 |
| C77 | §4.3 | B | Appendix B | statistic：删去各自故障项 ⇒ 两个方向相反且都显著（145 题 p=2.43e-6 / 191 题 p=2.05e-11） |
| C78 | §4.4 | B | Appendix B | statistic：预注册的支持规则与合并条件都没点名统计量；0.15 阈值没点名对谁比 |
| C81 | §4.3 | B | Appendix B | statistic：按方向数 188/312、84/616、0/211 |
| C84 | §4.3 | B | Appendix B | statistic：K 集定义在 teacher 的原始调用上；744 vs 783 与行业槽切分（504/402） |
| C92 | §4.5 | B | Appendix B | statistic：30 条 S7_format 零数据 ⇒ 唯一通过路径是伪造一个类型正确的值 |
| C107 | §5 (Threats) | B | Appendix B | statistic：28 条 clean-frame 里 56 条理由有 38 条（67.9%）逐字点名本族触发词 |
| C108 | §5 (Threats) | B | Appendix B | statistic：零标签裁判在 10 条争议记录里找到 5 条第二事件；按事件计数作者 0/10→2/10 |

**计数**：A = 8，B = 32，合计 40（= 闭合前的实测 `csv_not_cited`）。

---

## 4. 闭合后的实测（⛔ 不是推算）

命令（在任何目录下都可跑；脚本自己定位同目录的 CSV 与论文）：

```
python -X utf8 docs/llm-lifecycle-paper-20261029/check_citations_20261030.py
```

2026-10-30 实测输出（逐字粘贴）：

```
LEDGER  rows=111  ids=111  duplicates=0
PAPER   tags_distinct=79  dangling=0  cited=79  uncited=32 (denominator 111)
UNCITED C08 C09 C15 C16 C17 C19 C25 C31 C32 C39 C40 C43 C45 C47 C51 C54 C55 C59 C60 C61 C63 C68 C69 C72 C73 C77 C78 C81 C84 C92 C107 C108
SIBLING cited_in_siblings=29  nowhere=3 (denominator 32, excluding PAPER-DRAFT.md and CITATION-CLOSURE-20261030.md,FACES-COVERAGE-MATRIX-20261030.md)
  NOWHERE: C92 C107 C108
```

⇒ **`csv_not_cited` = 32 / 111**（闭合前 40 / 111）。**0 个指空**（79 个标签全部解析到账本行）。

量具自身的两个方向都喂过靶（`--selftest`，rc=0）：

```
PASS  empty body => uncited == all 111, dangling == 0
PASS  one real tag (2-digit C001 shape not used; C05 is) => uncited == 110
PASS  invented tag => dangling == ['C999']
PASS  new ledger row with no tag => uncited contains C999
SELFTEST PASS (4 cases)
```

⚠ 用例 1 与 4 管的是**反方向**：只证「真实文件 0 指空」的检查，对「一个标签都没有的文件」也会报 0 指空 —— 那是恒绿。

### 4.1 拿闭合前的快照重算（复现旧读数，⛔ 不是转述）

```
python -X utf8 docs/llm-lifecycle-paper-20261029/check_citations_20261030.py \
  --paper C:/Users/<USER>/finagent/logs/tmp/paper-draft-pre-p1-20261030.md
```

```
PAPER   tags_distinct=71  dangling=0  cited=71  uncited=40 (denominator 111)
SIBLING cited_in_siblings=33  nowhere=7 (denominator 40, ...)
  NOWHERE: C92 C93 C94 C95 C96 C107 C108
```

⇒ 闭合前的 71 / 40 / 33 / 7 与三项差分全部对上：

```
40 − 8 = 32      （补了 8 条引用）
33 − 4 = 29      （C93–C96 原本在「谁都没引」那 7 条里）
 7 − 4 = 3       （剩 C92 / C107 / C108，三条前言里都已声明）
```

⚠ 这个重算**第一次跑出 33 → 37 的假数**：`--paper` 指向目录外的快照时，
目录里那份**已改过的** `PAPER-DRAFT.md` 被当成「兄弟文档」扫了进去，把新加的 8 个标签数成了旁证。
已在脚本里按**文件名**排除论文本体，并在函数 docstring 记下这次实测（37 vs 33）。
⇒ 读到的数比旧数大、且差额恰好等于本次改动量时，先怀疑量具。

---

## 5. 交叉核对（三条独立通路）

| 通路 | 读数 |
|---|---|
| 附录表行数 vs 实测未引用集 | Appendix B **32 行 / 32 个不同 id**；与实测未引用集**逐元素相等**（缺 0、多 0） |
| 账本完整性 | CSV sha256 前后同值 `c6a38531…`、72,969 bytes、111 数据行、0 重复 id |
| 已有账本闸 | `python -X utf8 check_claim_ids.py` ⇒ `RESULT: PASS`，rc=0（`EVIDENCE=85 · CLAIMS=111 · 共有=85 · 逐字相同=85`） |

---

## 6. ⚠ 未核 / 本文件不主张的事

1. **「A 的句子确实断言了该行的命题」是我逐条读出来的判断，没有自动比对**。
   没有相似度分数、没有机器判据。第三个人要复判，必须读 `CLAIMS-EVIDENCE.csv` 的 `claim_text`
   与 `PAPER-DRAFT.md` 那一段两句对照。⇒ 这是**判断**，⛔ 不是测量。
2. **B 的 32 条不是「不重要」**，也不等于「正文不需要它们」。本轮只记录「正文没有这句话」，
   ⛔ 没有裁决该不该补写。Appendix B 里逐条写了「最接近的正文段落」，供下一轮判断。
3. **sibling 计数只数方括号标签**。某份文档讨论了某行但没打标签，就算进 `nowhere`。
   已知实例：C107 / C108 在 `DRAFT-SECTION-AGREEMENT.md` 里有大段讨论但**无方括号标签**
   ⇒ 它们被算作 `nowhere` 是**计数口径**的结果，不是「没人提过」。
4. **行号会漂**。上表的 `:644` 等都是 2026-10-30 本轮的读数；正文 §7 自己写着这条限制。
   引用请用 § 编号。
5. **没有做的事**：没有为任何 B 行新写正文句子（那会新增断言，需要另一次核对）；
   没有改 CSV；没有改 `EVIDENCE.csv`；没有改其他文档里对这些 id 的讨论。

---

## 7. 复跑全套

```
python -X utf8 docs/llm-lifecycle-paper-20261029/check_citations_20261030.py --selftest
python -X utf8 docs/llm-lifecycle-paper-20261029/check_citations_20261030.py
python -X utf8 docs/llm-lifecycle-paper-20261029/check_claim_ids.py
```

三者都应为 rc=0；第一条证明量具有牙（两个方向），第二条给 `csv_not_cited` 与分母，
第三条证明「账本与 CLAIMS 的同号行逐字一致」仍然成立。
