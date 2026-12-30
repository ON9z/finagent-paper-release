# 分片报告：factor-layer-repair

> 队：session-36378bd5
> 描述：因子层缺陷连锁设计优化
> 分身文件：`agent-afactor-layer-repair-cba85b00c5785a1c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

产出：`C:/Users/<USER>\finagent\docs\_recon\factor-layer-repair-plan.md`（557 行，`git check-ignore` 确认 `docs/_recon/` 在 `.gitignore:47` ⇒ 不可提交）

**只读已验证**：`git status --short` = 0 行（未改任何被跟踪文件）· `factor_trial_count.json` 仍是 `407` / mtime `Sep 20 01:20`（我把 `_increment_trial_count` 打成 no-op 才跑回测的）

---

## 一句话结论
你的假设**方向对、归因位置错**。「避开的尾巴很差」这类只能判 FAIL 的原因**不在 `_verdict`**，在**两处上游**（测试协议 + **回测形状缺失**）。而且我把「翻方向」这条路**实测证否了**——**4/4 因子的反向做多腿都不显著**。本项目的「反向」唯一可兑现形态是**回避/排除**，不是反着做多。

## Q1 = 缺陷/设计如此/待办 **三者混合**
- `_verdict` **3/11 个闸门**只认正超额：gate1 `:961`、gate2 `:966-968`、gate7 `_deflated_sharpe` `:274-296`（`sr<0` ⇒ prob≈0 ⇒ 恒 FAIL）。不是你说的「gate1+gate2」，是 **3 个**。gate3/4/5 都对称（gate5 有 `abs` ⇒ **双侧**）。
- ⚠ **单侧 ≠ 只能判 FAIL**：符号在**输入端**可选（`direction` `:1191-1194`），44 个里 **8 个声明 `low`**，仓库有先例（`backtest_holder_change.py:40`）。
- **真正的单侧在测试协议**（量出来的）：`reverify_factors.json` 42 行 / 14 因子 ⇒ **双方向都测过的 = 0 个**。
- **本轮新测（同进程/同口径/同 `_load_qfq`，h=20）**：

| 因子 | `high` | `low`（反向） | 反向是正 alpha? |
|---|---|---|---|
| `sector_rel_ret` | **−1.215% t=−2.607** | +0.351% t=+1.340 | ❌ |
| `super_large_flow` | **−0.673% t=−2.312** | −0.264% t=−1.566 | ❌ |
| `main_net_flow` | −0.75% t=−3.56（旧口径） | +0.068% t=+0.356 | ❌ |
| `updown_vol_ratio` | t=−1.87 | +0.069% t=+0.259 | ❌ |

⇒ 「改闸门/翻方向」在实测面前无效：`sector_rel_ret` **两个方向都 FAIL，且原因不同**。
- **⭐ 真缺口 = 形状**：`excess = 选中十分位均值 − 全宇宙均值`（`:1199-1204`）是**唯一**形状，无法表达「持有宇宙/篮子、排除一个集合」；`grep -rniE "def .*overlay|exclusion|exclude_mask" src/ scripts/` ⇒ **零命中**。

## Q2 方案
- **精确算术（推导+数值验证，4 个 k 逐位吻合）**：单边 `excess_excl = −(k/(n−k))·excess_high`；双边 `= −(k/(n−2k))·(ex_high+ex_low)`。k=10% ⇒ 幅度**衰减 1/9**；**单边 overlay 的 NWt 与 decile 恒等**（逐日成比例）⇒ **t 是白送的**；双边 t 不可推。⇒ **唯一真判据 = 扣费后净额 + 实测 overlay 换手**。
- **推荐 = 新增 `backtest_exclusion()` 排除叠加层**（复用 `_backtest_series`，⛔ 不另写第二份逐日实现 —— `reverify_factors.py:52` 的 `backtest_column` 就是这么变漂移源被废弃的）。自证：单边+全宇宙参照时 `NWt_excl` 必须与同 k decile 的 `NWt` **数值相等**（天然双向夹逼）。
- **文献（现拉现核）**：arXiv:**1811.12166**（J Big Data 7,22 (2020)）逐字「financial institutions keep **investment exclusion lists** … to keep their portfolios profitable」⇒ **排除是独立计价对象**；arXiv:**2606.29194** caveat 逐字「**short-side concentrated signal**, intended for **long-short**」⇒ 与我实测同向。
- **⚠ 会撞「没有作用对象」**（本项目反向侧失败**全死在载体**）：`_scratch_sector_overlap.py` 实测 `sector_rel_ret` 对红利低波篮子 **0/8 冗余**。而 `main_net_flow`/`super_large_flow` **载体天然存在**。

## Q3 = **设计如此**
`wired` 定义 `factor_registry.py:14`；2 个 = `dividend_lowvol` + `panic_extreme`，由 `check_summary_consistency.py:113-124` **两条不变量强制**，**都有真消费者**。
**⭐ `wired` 是唯一反映「生产里真的在跑」的态（`live=0`），而 `panic_extreme` = 「恐慌极值**反向**时机」⇒ 仓库里已有反向侧因子的活样板**（`constraint_judge` 六关 + 叠加层 + `wired`，**不走 `_verdict`**）。§2 应是这条样板的一般化。

## Q4 连锁
真连锁只有 3 处：① `check_summary_consistency.py:110-112` 加总不变量 ② `:126-133` `dead==DEAD_EVIDENCE` ③ 🚨 `factor_pnl_tracker.py:186-190` `add_observation` **会把状态改写成 `observing`** ⇒ 新态被**静默覆盖**。**无任何交易/决策路径读 registry**。
**「下游静默变空」实测不成立**（flagged 仅 `rating_upgrade`/`roe`）。真风险是**被移出者掉出唯一周度监视**。
⚠ `record_verdict`（`:373`）**只有 tests 调用，零生产调用方**。

## 我认为你判断有错的地方
1. **归因位置**：按你的定位走会落到我判定应**否决**的「改 `_verdict` 成双向 `abs`」——实测无效，且会让负 alpha 被读成 PASS、污染 `dead==DEAD_EVIDENCE`。
2. **「44 个里几个价值在反向侧」在现有证据下不可直接答**（0/14 双测）；我给分层答案，⛔ 不许把「仅点估计为负」说成反向有价值。
3. **「`factor_registry.state` 无行为消费者」（你从 docstring 转述）不成立**：实测 **2 处**（`_spike_dead_symmetry.py:192` 的报表门槛 + `factor_pnl_tracker.py:188` 自校验读回）⇒ `factor_registry.py:27` 应订正。

## 未核清单（§4 表 10 条）最关键
- **`backtest_exclusion` 的净额与换手**：形状不存在 ⇒ **判不了**；§2.3.1 三行是**公式估算**（参照=全宇宙，非真实载体）。
- **口径差异未定位**：`super_large_flow high` 我测 t=**−2.312** vs 09-12 记 **−3.634**（同因子同方向差 1.32 个 t）⇒ ⛔ **引用 `reverify_factors.json` 会系统性高估**，而 `DEAD_EVIDENCE` 整条链建立其上。
- **`main_net_flow high` 无同口径配对** ⇒ 不可算双边幅度。
- **两个 `_scratch_*.py` 的原始输出不在仓库**（grep 零命中）⇒ 「反向≈0」「0/8 冗余」只有**摘要级**证据。
- 另 3 个「方向反」因子（`operating_margin`/`accrual_proxy`/`max_ret_20`）**未做反向实测**（同族 4/4 已测者全 ≈0，先验低）。

## 另抓出 4 处文字/口径缺陷（§4.2）
① `_spike_dead_symmetry.py:211-212` 说 4 个板块/大宗因子「未入登记簿」= **stale**（实测**都是 `dead`**）② `reverify_factors.json` 是 `T=165` 口径而现行 `DSR_N_TRIALS=44` ③ `factor_registry.py:27` 陈述不准确 ④ **最应优先订正**：`DEAD_EVIDENCE["main_net_flow"]`/`["super_large_flow"]` 写「**无 alpha**」，证据却是**显著负 alpha** ⇒ **把方向性发现格式化成空结论，回避价值被一起埋掉**（`negative-claim-gate` 要防的形态）。

## 建议下一步（P0，零代码改动）
对 `main_net_flow`/`super_large_flow` **量载体**：**双边排除 k=10% 后，现有持仓/候选池里真被剔掉几只？** 判据 = **只数 > 0**（否则停）。⚠ 「44 因子 × 2 方向全扫」**我判定不该做**（搜索面翻倍而 `DSR_N_TRIALS` 固定 44 ⇒ 造假发现面；实测 250s/例 + RSS 10GB）。
