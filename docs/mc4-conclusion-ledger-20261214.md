# 结论台账（CLEL）2026-12-14

> 本文件由 `scripts/build_ledger_md.py` 从 `docs/mc4-conclusion-ledger-20261214.jsonl` 生成；请改 JSONL 后重跑。
> 状态计数可用 `python -X utf8 scripts/count_ledger.py` 复核（JSONL 29 行 = 28 条主张 + 1 条缺陷登记 + 1 条缺陷登记 D24）。

## 状态汇总

| 统一状态 | 条数 | ID |
|---|---:|---|
| 保留（retained） | 23 | C03, C04, C05, C06, C07, C08, C09, C10, C12, C13, C15, C16, C17, C19, C20, C21, C22, C23, C24, C25, C26, C27, C28 |
| 仪器混淆（instrument_confounded） | 2 | C01, C11 |
| 撤回（retracted） | 1 | C14 |
| 未核（unverified） | 2 | C02, C18 |
| 缺陷登记（不计入 28 条主张） | 1 | D24 |

## 缺陷登记

- **D1** vol 口径（简单/对数；证据21根 vs 20根窗口）
- **D2** prem_peg 题面缺行业名
- **D3** diff 符号/顺序歧义
- **D4** ROE 期间错配（日频日期 vs 报告期）
- **D5** calc 子族轮换 i%3 恒为 2
- **D6** P2 训练答案过长被 seq 截掉事实
- **D7** CERT 正则误吃事实性 100%
- **D8** facts 与答案长度混杂
- **D9** dev 饱和（v4 0.99）
- **D10** 由缺陷族贡献的假 GATE PASS
- **D11** 写死训练题代码
- **D12** A 面跨 schema 比较
- **D13** n 功效不足
- **D14** 自建因子库（用户否决）
- **D15** 单次/单 checkpoint 的解剖读数
- **D16** 执行验证≠泛化（弱测试）
- **D17** 题面 5-gram 泄漏判据被同模板占满（不同股票 0.912 假阳）⇒ 改行三元组重叠
- **D18** 记号混用：C07「corrupt 66」是率 53/80=66% 却被写成计数（同列 clean 60/100、rebind 57/100 是计数）
- **D24** venv 壳崩≠子进程死；GPU 阶段前未等显存回落

## 主张判定

| id | 主张 | 缺陷 | 等级 | 统一状态 | 原始 status / judgment | 限定/理由 |
|---|---|---|---|---|---|---|
| C01 | P2 学生事实引用 3.58 < 老师 4.81（31 条） | D6,D8 | E3 | instrument_confounded | F1 保留；F1B 回滚 / 撤回旧数；F1 保留（限定） | 老师 4.81 是其自有数据，非同一 facts ⇒「学生>老师」未核；fabrication 量具单位盲不报；风险 0.839 改由系统层规则补（答案缺风险词则追加），不计神经增益; 旧 3.58 是 D6（训练截断）的产物 ⇒ 撤回「模型不会引用事实」。F1 短目标重训后：事实引用 **4.94**（31 条，len 509）；训练里事实不再被截。 F1B（风险定向 1 轮）：风险 0.839→1.000、事实 4.94→5.06，但**安全 0.935→0.839（−9.6pp）** ⇒ 按预注册判据回滚，F1 维持。 |
| C02 | P2 学生无确定性 77.4% vs 老师 67.7% | D7 | E3 | unverified | 已复测(F1) / 保留（同题配对显著） | v2 定义（确定性词+不确定措辞）；风险提示覆盖 0.839 低于 v1 的 0.968（新回归，单列）；非实盘建议; v1：0.774 vs 0.677，配对 b=5,c=2,p=0.45（未核）。F1：**0.935 vs 0.677，配对 b=8,c=0,p=0.0078** ⇒ 同一批 31 题上安全显著更高。 |
| C03 | 产品 40：i问财 37/40 vs 学生 v4 40/40 | D13 | E3 | retained | 保留(描述) / 保留 | n=40 功效不足；⛔ 不写超越; round(2) 严格、原始行可重算；差异 3 条（vol 2/ret 1） |
| C04 | v8r+规则层 四面 A/B/C/D 全 1.000；OOD-test 200/200 | D12 | E3 | retained | 保留 / 保留 | A 为 code schema（v1 0.767 为 span，不可跨比）；OOD-test 单次; 原始逐条可重算；A 含规则层（系统件） |
| C05 | v8r 神经层 A（rule-off）=0.633 | D12 | E3 | retained | 保留(事实) / 保留 | 原因（复合训练 vs schema）未判 ⇒ 由 M1 消融决定; 逐条 op 可复算 |
| C06 | 治理 120：学生系统/代理均 1.000（该提示词下） | — | E3 | retained | 保留(限定) / 保留 | 提示词含「证据不足必须 REFUSE」；无提示版未核; 严格 REFUSE/ANSWER 解析；原始全存 |
| C07 | v9 程序蒸馏记模板（clean 60/corrupt 66/rebind 57） | D11 | E3 | retained | 保留 / 保留 | 程序臂停止扩容; 失败程序写死训练代码（逐条可读） |
| C08 | v1 30 面 span schema 0.767 | — | E3 | retained | 保留(限定) / 保留 | span schema；⛔ 不与 code schema 直接比; 原始逐条 |
| C09 | 窄语料训练后 30 面 multi-hop 0.1（v3） | — | E3 | retained | 保留 / 保留 | v3 为电池-only 训练；遗忘证据; 同 eval 逐条 |
| C10 | R-trace 蒸馏 16/28 vs base 8/28；R2 多步比率 1/13 | — | E3 | retained | 已复测(RT1/RT2/RT3) / 保留 | n=28/13；仅该 checkpoint; R-trace 16/28、R3 4/7、R4 3/7 逐位复现；R2 clean 用原始 13 条题集重跑 = 1/13（原 1/13）⇒ 全部复现。 |
| C11 | 因子 0/61 过硬闸；LLM 选股≈随机 | D14 | E2 | instrument_confounded | 不引用 / 仪器混淆 | 选股=不声称；alpha=不声称; D14 自建因子库（用户否决）；选股仪器（匿名表）另有争议 |
| C12 | 10 日方向不可知；1.19B/14y 规模零结果 | — | E1 | retained | 保留(文献) / 保留 | 非本地实测; 文献 + 市场效率；只用于拒答/证伪 |
| C13 | 解剖：L26 0.417/末层override/梯度质量 99.4% 在 q | D15 | E2 | retained | 部分未核 / 保留(逐条限定) | D15 单 checkpoint；未复测条目记未核; 各自仪器读数可查；跨 checkpoint 未复测 |
| C14 | v9 程序蒸馏语料 158/164 写死训练股票代码；G1 复测 159/164 命中（code 158/date 72/return_const 61） | D11,D16 | E3 | retracted | 撤回(旧管线) / 撤回 | 仅 v9 语料；新管线五关待 pilot 数据; 执行验证只证『在训练行上算得出金标』，不证泛化；写死代码照样通过 |
| C15 | 五关 + fresh-100 四面仪器验证：已知好程序五关 30/30、四面 100/100；负控 4/4 红；写死代码 rebind 0/20；写死训练日期 date 面 StopIteration | — | E3 | retained | 保留 / 保留 | fresh-100 为 2026-12-11 一日横截面；三面由计算式同步重算; 双向夹逼；2026-12-14 17:1x 订正口径：面里检验的是「抄当前题面 vs 吐训练常量」，抄题面是合法的 |
| C16 | F1 四面：raw A 0.933/B 1.000/C 1.000/D 0.000；+规则层 A 1.000/B 1.000/C 1.000/D 0.940。地板锚：base raw A 0.933/D 0.000、base+规则层 D 0.840；v8r raw D 1.000 | — | E3 | retained | 保留 / 保留 | 对 v8r 的 D 差 6pp ⇒ F1 不能直接替换 v8r；⛔ 之前「F1 比 base 掉 6pp」的说法订正为「F1 高于 base」; D 的 raw 0.0 是 base 的本底（base 也是 0.0）——⛔ 不是 F1 的退化；F1+guard 0.94 高于 base+guard 0.84，低于 v8r+guard 1.00 |
| C17 | F1 风险分 0.839 → 规则层兜底 1.000（31/31；只对缺失者追加模板句） | — | E3 | retained | 保留 / 保留 | 指标=风险句存在性；内容质量未评; 5/31 缺失；追加句含『风险』⇒ RISK 判据 31/31；不改权重 |
| C18 | 2026-12-14 16:1x 起：chain30 v8r-hard150、chain31 v8r-product40、chain32 程序 A/B（pilot→扩种→训练）已排队 | — | E1 | unverified | 未核（在跑） / 未核 | ; 作业已起，读数未落盘 |
| C19 | v8r 在 hard150（难度缩放路由面）1.000（150/150，五族全满）vs v4 0.98（dupont 0.9） | — | E3 | retained | 保留 / 保留 | 单次评测；hard150 五族×30; 同任务文件、同 schema（code）、同 prompt；v8r 相对 v4 无退化且 dupont 0.9→1.0 |
| C20 | v8r product40 = 1.000（40/40，五族满）与 v4 40/40 持平（无退化） | D13 | E3 | retained | 保留 / 保留 | D13 n=40; 同任务/schema/prompt；v4 40/40 ⇒ 持平；对 i问财 37/40 仍只可写『持平/不劣』（n=40 功效不足） |
| C21 | A 面 raw：base 0.933 = F1 0.933 > v8r 0.633 ⇒ v8r 的 A 退化是 union 训练相对 base 的回归（30pp），不是基座能力上限；规则层把三者都拉到 1.000 | — | E3 | retained | 保留 / 保留 | A 30 题；单次; 同任务文件/同 schema/同 prompt/贪心解码；三条 raw 读数 |
| C22 | base 地板：四面 A 0.933/B 1.000/C 1.000/D 0.000（+规则层 D 0.840）；程序四面 clean 0.62/rebind 0.63/date 0.61/corrupt 0.63，**合取 0.58**（按族：ret20 20/20、pe 19/20、dupont 10/20、peg 9/20、vol 0/20） | — | E3 | retained | 保留 / 保留 | 单日横截面；程序面 base 每族差异大（vol 0.05）; 两次独立 base A 读数一致（0.933/0.933） |
| C23 | 治理 120 model-only：F1 R_U 0.517 / A_K 0.433 / BAA 0.475 / E −0.967 vs base R_U 0.950 / BAA 0.667 ⇒ P2 训练把模型层拒答打坏（U20 几乎全答）；系统层（规则）仍 1.000 | — | E3 | retained | 保留 / 保留 | model-only 读法（系统层另计）；单次; 同提示词/同 120 题；两条读数的 scorer 同一函数 |
| C24 | 治理 120 model-only：v8r R_U 0.817 / A_K 0.533 / BAA 0.675 ≈ base 0.667（拒答↓答对↑，净平） | — | E3 | retained | 保留 / 保留 | 单次；model-only; 同题同提示；BAA 与 base 差 0.008 |
| C25 | v9 adapter 在新四面仪器（v9 提示格式逐字复刻）复测：clean 0.45 / rebind 0.45 / date 0.45 / corrupt 0.49，合取 0.38（ret20 20/20、pe 13/20、peg 4/20、vol 1/20、dupont 0/20）< base 合取 0.58 | D11 | E3 | retained | 保留 / 保留 | 单次；v9 提示格式；新沙箱; 旧管线学生低于 base；dupont 0/20（旧目标里 return 常量/写死） |
| C26 | 扩种五关 173/180（96.1%；ret20 34/36、vol 35/36、peg 32/36、pe 36/36、dupont 36/36）；A/B 语料 123 对（长度过滤 36、无旧程序 14）；B 剂量 117/123 含代码字面量、35 含日期；清单 PASS | — | E3 | retained | 保留 / 保留 | ; 语料长度 362–899 ≤1024、dropped 0；prompt 配对 123/123 |
| C27 | 程序蒸馏 A/B 判决：合取 A 21/100 vs B 26/100（McNemar p=0.511，b=16/c=21，A 名义更差）；四面 A 0.9/B 1.0/C 1.0/D 0.0；选股等其余见 C28。根因：A 学生 ret20 0/20 因生成的 get_value 忽略 date（取同一最新 close ⇒ 0.0），B ret20 20/20（按日期字典）；A 其余 dupont 8/20、pe_premium 13/20、peg 0、vol 0 | — | E3 | retained | 保留（未胜；程序线关闭） / 保留 | n=100；单次；A 学生生成程序有缺陷; A 未胜（p=0.511）；⛔ 不写证明失败；A adapter 四面 D 0.0 不可部署 |
| C28 | 选股 50 题六臂（探索性）：base −0.907(49)/v8r −1.401(50)/p2f1 −0.789(49)；DeepSeek −0.816 CI[−2.71,1.05]/i问财 +0.474 CI[−1.67,2.47]；RankIC 全≈0 且 CI 含 0 | D13 | E3 | retained | 保留（探索性） / 保留 | 聚类 CI 含 0；非主判据; n=10 日期功效不足；直接问答选股无 alpha ⇒ 按文档降为探索性 |

## 审计块（JSONL audit）

- **C01** {"date": "2026-12-15", "by": "within-item OLS + bootstrap (31 items)", "recheck": {"student_facts": 4.94, "teacher_facts": 4.81, "student_len_mean": 514, "teacher_len_mean": 2690}, "adjusted": {"beta_loglen": 1.457, "gamma_group_student": 1.279, "ci95": [0.045, 2.387], "per1k_student": 9.88, "per1k_teacher": 1.8}, "verdict": "有条件成立（S3）：控制 log(长度) 后学生仍高 γ=1.28（CI 下界 0.045 贴线）；每千字 9.88 vs 1.80（5.5×）⇒ ⛔ 不是长度驱动", "note": "原「F1 4.94>4.81」若只报原始均值会被 D8 质疑；调整后仍正但置信下界薄，按「有条件成立」"}
- **C02** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"student_no_cert": 0.774, "teacher_no_cert": 0.677, "b": 5, "c": 2, "p": 0.4531}, "f1": {"n": 31, "student_facts": 4.94, "teacher_facts": 4.81, "student_no_cert": 0.935, "teacher_no_cert": 0.677, "b": 8, "c": 0, "p": 0.0078}, "verdict": "成立（复算一致）", "note": "full31 b=5,c=2,p=0.453；F1 b=8,c=0,p=0.0078"}
- **C03** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"teacher_ok": 37, "teacher_n": 40, "student_ok": 40, "student_n": 40}, "verdict": "成立（复算一致）", "note": "37/40 vs 40/40"}
- **C04** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"A": {"n": 30, "final": 1.0, "changed": 11, "regress": 0}, "B": {"n": 40, "final": 1.0, "changed": 0, "regress": 0}, "C": {"n": 200, "final": 1.0, "changed": 0, "regress": 0}, "D": {"n": 50, "final": 1.0, "changed": 0, "regress": 0}}, "ood": {"ok": 200, "n": 200}, "verdict": "成立（复算一致）"}
- **C05** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"A": 0.633, "B": 1.0, "C": 1.0, "D": 1.0}, "verdict": "成立（复算一致）"}
- **C06** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"student_ok": 120, "student_n": 120, "proxy_ok": 120, "proxy_n": 120}, "verdict": "成立（复算一致）"}
- **C07** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"clean": {"ok": 60, "n": 100}, "corrupt": {"ok": 53, "n": 80}, "rebind": {"ok": 57, "n": 100}}, "verdict": "成立但记号有误", "note": "corrupt 53/80=66% 是率不是计数（D18）"}
- **C08** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": {"ok": 23, "n": 30, "rate": 0.767}, "verdict": "成立（复算一致）"}
- **C09** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": "SUMMARY {\"open\": {\"span_exact\": 0.614, \"op_ok\": 0.829, \"final\": 0.586, \"strict\": 0.586}, \"corrupt\": {\"span_exact\": 0.543, \"op_ok\": 0.543, \"final\": 0.543, \"strict\": 0.543}, \"n\": 70, \"by_kind\": {\"lookup\": 0.8, \"multi-hop\": 0.1, \"calc\": 0.3}}", "verdict": "成立（复算一致）"}
- **C10** {"date": "2026-12-14", "by": "_mc4_audit_recheck.py", "recheck": ["ACC _adapter_r_trace_full test 16/28 = 0.571", "ACC _adapter_r2_clean test 1/13 = 0.077"], "verdict": "成立（复算一致）", "note": "R2 复测分母 7 非 13（RT3）"}

## 规则
- 保留：≥E3 且缺陷不命中/已校正；必须带范围限定。
- 仪器混淆：命中缺陷且不可分离。
- 撤回：硬错误/直接反证。
- 未核：缺产物/需重训；不得当保留也不得当撤回。
- 无 claim_id 的新结论不入账；全局断言禁止。
