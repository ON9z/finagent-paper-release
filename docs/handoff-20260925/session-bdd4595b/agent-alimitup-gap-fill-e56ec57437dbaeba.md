# 分片报告：limitup-gap-fill

> 队：session-bdd4595b
> 描述：涨停池缺口探查与补数方案
> 分身文件：`agent-alimitup-gap-fill-e56ec57437dbaeba.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Both tasks done. Report:

## ① 删死代码 `_fetch_page` — commit `2613cb7`

**零调用证据**(全仓只读,不是推理):
- `grep -rn "_fetch_page" .`(全部文件类型,排除 `__pycache__`/`.pyc`)⇒ 命中 **1 处**,即它自己的定义行。零调用点、零字符串引用、零文档引用。
- 模块内**无动态引用面**:本文件 grep `getattr`/`globals()`/`vars(`/`eval(`/`importlib` ⇒ **零命中** ⇒ 不存在「按名字动态取用」的可能。

**验证(已跑)**:`ast.parse` 通过;`import` 通过;`hasattr(m,"_fetch_page") == False`;模块剩余取数函数 `['_fetch_day','_is_permanent_hole']`;删后零残留引用;**覆盖本模块的测试 30 passed**(`test_limitup_ths_pagination_guard` + `test_daban_st_filter_guard` + `test_observation_date_guard`)。纯删除 7 行、无新增。

## ② 告警链核查 —— **接上了**,但发现另一条链**断了**

**完整链路**(逐环读过):

| 环 | 位置 | 行为 |
|---|---|---|
| 1 | `limitup_pool_ths.py:271/275` | 抛 `IncompleteFetchError` |
| 2 | `src/data/pipeline.py:605-610` | **吞掉** —— `except Exception` → `logger.warning("...非致命")`,**不记 failed**、不 re-raise |
| 3 | `freshness_sentinel.py:109` | `limitup_pool_ths` 在 RULES,tol=0 ⇒ lag=1 > 0 ⇒ severity **FAIL**,进 `res["fails"]` |
| 4 | `check_pending.py:150-183` | in-process 调 `_fs.evaluate()` 并**打印**每行 + `❌ 落后超容差（有生产者）: …` |
| 5 | **用户级** `C:/Users/<USER>\.claude\settings.json` | `SessionStart` hook = `python -X utf8 scripts/check_pending.py`,**timeout=20s** |

⇒ **会到人**:会话开头的体检闸会打出 `❌ limitup_pool_ths …`。

⚠ **关键:** 仓库里 grep `check_pending` **一个调用点都没有**(`.claude/` 下只有 `skills/`,无 `settings.json`)。**只看仓库会误判「fail-loud 没接上」** —— 接线在**用户级** settings 里。这正是 `work-style-grep-three-positions` 那条:只 grep 一个位置会漏。

**⚠ 但你的原始问题是「被吞掉还是记 failed」—— 答案是:pipeline 那环确实吞掉了,真正报警的是下游哨兵(独立测「表没跟上」)。这反而更稳:它不依赖那条例外被正确上报,而是从结果侧兜。**

**活证据**:当前就有 2 张表在 FAIL 并被实际打印 —— `valuation_baostock_daily, observation_overseas_macro`。这正是我的新异常会给 `limitup_pool_ths` 造成的**同形状**输出。

**⚠ 但复刻 hook 时发现另一个缺陷(不是我的模块,报你):**

我用 hook **原命令 + 20s 超时**复刻,捕获 9648 字节/105 行,含哨兵段与 FAIL 行 ✅ —— 但分段时间戳显示:

```
哨兵报表开始      0.7s  ✅
limitup_pool_ths  5.4s  ✅
FAIL 汇总行       6.6s  ✅
长跑哨兵开始     26.8s  ❌ 超时后
输出结束         27.1s
```

⇒ **`longrun_sentinel` 段被 20s 超时整个截掉**(复刻运行里 grep 长跑段 = **0 命中**;无超时时该段在)。而它 docstring 自称接在 `check_pending.py` 里「才真的会被看见」—— **实际上它从未输出过**。它管的正是「抢拉/回补 job 产物是否还在推进」,与今天在修的 tqsdk/itick 那类「死了无人知」直接相关。**`limitup_pool_ths` 的告警不受影响**(6.6s 就打印完了)。该文件不在我域(近期有 `842ef59 fix(longrun_sentinel)`),**归其所有者**;修法在**用户级 settings 的 timeout**(属配置,我不碰)。

## ③ 未核清单(更新)

- 原 **#6 已核**(上表 3-5 环,含活证据)。
- **仍存疑**:哨兵只在**会话开始**跑 ⇒ 若长时间不开会话,告警不到人(机制固有,非缺陷)。若 `limitup_pool_ths` 从 RULES 被移除,这条告警即消失(无测试钉住它的存在)。
- 原 #1-#5 不变:半采在生产未观测到(预防性加固)、THS 失败形状未量化、判据①误杀风险薄样本、未做真实联网 `collect`/`backfill`。

## ④ ⚠ 关于全量 pytest:那 1 条 FAIL **不是我的**

跑全量时先遇到 `test_no_producer_guard` 失败、再遇到 `test_observation_universe_guard::test_ratio_just_below_threshold_is_rejected` 失败,**两次都是别的 agent 在编辑中途的瞬态**:

- `test_no_producer_guard` 那条 —— 我跑完时**该测试名已不存在**(文件 17:00:50 被重写);后一条来了 `75ebbf2 feat(freshness_sentinel): UNVERIFIED 9 张逐张验完`。
- `test_observation_universe_guard` —— 它的 import **只有** `src.analysis.short_term_sentiment` + `src.utils.errors`,**与本模块无 import 关系**;单独隔离跑 = **8 passed / 1 failed**,失败稳定复现;而 `short_term_sentiment.py` mtime = **17:02:33**,**晚于**我的改动(17:00:02)。
⇒ 归其所有者。我没有改它(`short_term_sentiment.py` 不是我域),**也未用 `--no-verify` 绕过**。

**提交**:`2613cb7`(删死代码,1 file,+0/-7)、上一个 `72ac059`(完整性断言 + 10 条测试)。`git status` 我的写域**干净**。
