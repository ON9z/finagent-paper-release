# 分片报告：verify-temporal-gate

> 队：session-36378bd5
> 描述：Verify temporal-gate thresholds and new sources
> 分身文件：`agent-averify-temporal-gate-4362dd5fd0489d1c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

核验完成，全文落盘 `C:/Users/<USER>\finagent\docs\_digest\verify-temporal-gate.md`（277 行，每条标 实测/转述/拉不到）。仓库零改动，scratch 文件已清。

## ① 两个新来源：都真实，但都不"到位"

**Temporal Leakage in LLM Backtesting** = 全名 *Temporal Leakage in LLM Backtesting: **Measurement, Validation, and Adjusted Scores***，**arXiv `2608.02985v1`**（2026-08-04），Zeyu Zhang & Bradly C. Stadie（Northwestern 统计与数据科学系）。⚠ 按 team-lead 要求走 OpenAlex 核 venue：**就是 arXiv 预印本**（`type=preprint`、`is_published=False`、无 DOI）——不是期刊/会议。

**Forward-Registered…** = 全名 *…: **A Reliability Methodology, with a Capital-Markets Testbed***（用户引的短名截断了副标题）。**SSRN Electronic Journal**（ISSN-L 1556-5068），DOI `10.2139/ssrn.7017500`（`doi.org` 302 解析有效），单作者 **Yixing Zheng**（NYU），`cited_by_count=0`。⚠ **SSRN 直连超时（curl exit 28）⇒ 正文一个字未核**，当前状态是"标题可用、内容未知"。

## ② 「不足 12 个月」——**没有独立依据**

唯一出处就是 Alpha-R1 的**用例时长**（摘要逐字 *"Under a **12-month** out-of-sample evaluation…"*）。阈值是**抄时长**，不是抄判据。

而这个问题上文献**有正式提法、方向相反**：**MinTRL / MinBTL**（Bailey & López de Prado 2012 *J. Risk* 15(2)；2014 *JPM* 40(5)）。逐字两条直接可用：
- *"if a track record is **shorter than MinTRL**, we **do not have enough confidence**…"* ⇒ 文献语义是**「未定」不是「拒绝」**
- *"MinTRL is expressed in terms of **number of observations**, not annual or calendar terms"* ⇒ **用日历月写门禁量纲上就错**

我用论文自己的数值例复算了 MinTRL 公式（论文给 2.73 years，我算 687.9 obs ÷ 252 = **2.73 years**，逐位吻合）。

## ③ ⭐ 算得出：12 个月窗口下假阴性率 **83–95%**

`FNR = 1 − Φ(ICIR·√T − z_crit)`

月频 IC、12 个月：ICIR_ann=1.0 → **83%**；0.5 → **93%**；0.3 → **95%**。要 80% power 需要 **7.8 年**（ICIR 1.0）、**31 年**（ICIR 0.5）。换到本项目量纲（σ_daily=0.1004、NW 膨胀 9.2）：12 个月门禁 = 要求日频 IC ≥ 0.058，而实测真因子只有 0.042 —— **连已验证存在的因子都过不了**。

**最要紧的一条：本项目自己早就写对了，v4 把它反过来了。** `scripts/prereg_flow_chase_correction.py` 里写着 `"未来交易日 <466(main) 只记录不判定"`（判"未定"，不是拒绝）。我独立复算逐位吻合：ICIR 0.4163（脚本 0.416）· NW t 6.979（−6.98）· N_power 50.88（51）· 1.91 年（1.92）。

而且**用户自己引的 ① 就否定了「不显著⇒拒绝」**——全文 §6.2 逐字：*"**A null bounds; it does not certify.** Every null comes with a power floor… **No cleanliness certificate is issued below the power floor.**"*

已给可执行替换条款（三值判决：`T_eff < T_required(IC_min)` ⇒ 未定；任何 null 必须随附 MDE80；单位用观测数；多重检验上抬 z_crit 只会让 FNR 更差）。

## ④ 中金 FSA 两个数字：拉不到，且不像同一次实验

仓库既有核验里的中金原文引句（东财聚合，本就是转述）含 581轮/16,939/69/0.41%/夏普1.63/Top5 3.14/18.3%，**不含** minsup / 0.25% / 0.20% / 3,999 / 102,571 中任何一个；全仓 grep 零命中。原件：东财 404 · `pdf.dfcfw.com` 返回 `{"msg":"鉴权失败","code":403}` · 百度/Bing 对报告号零命中。**内证（推断）**：若真是只把 minsup 0.25%→0.20%，需幂指数 α≈14.5 才能解释 25.6 倍增长，重尾分布下不可信 ⇒ 更像不同轮次/换库。**不能当"参数敏感性"引用。**

## 另外纠一处仓库既有误读（准则 16）

`stress-5layer.md:251` 与 `design-llm-factor-5layer-20260923.md:107` 把 `2604.17327` 读成「样本从 19 个月拉到 35 个月就失去显著性」——但 **19 个月 = S&P500 队列、35 个月 = S&P100 队列，是跨宇宙比较，不是同一样本延长**（论文自述 "limited by the small average selection of ~10 stocks per month"）。据此推「窗口越长越不显著」是荒谬的；这条**不能**用来支持「12 个月太短」。我未动文件，建议 lead 决定是否改注。

## 没做到的

SSRN 正文未核 · 中金原件未取 · **月频 IC 自相关未实测**（若也正相关，③ 表的 FNR 只会更高，我的是乐观下界）· σ_IC 只用了一个因子的实测值（单点非分布）· `MinBTL` 公式是**转述**（AMS 原件 403），未复算。
