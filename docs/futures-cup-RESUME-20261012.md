> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# 期货线简报（⭐ 接手先读这一页 ⇒ 再读 `docs/futures-cup-STATE.md`）
> ⭐ 生成于 `2026-10-12 07:0x`（周一）｜ ⭐ 对应交接块 **`000719`** ｜ ⭐ 权威 = `docs/futures-cup-STATE.md` ＋ `docs/evidence-20260919-futures-cup.md`

## ⓿ 30 秒版本
- **账户 `3394`**（`futures_cup_2026`）｜ 权益 **5,001,127.31**（**离崖 +1,127.31**）｜ 名次 **166／1,079**（`n`=**1044** 计分）｜ `total` **71.8582**（前 **13.5%**）
- **持仓 3 腿**：`HC2701.SHF`／`M2701.DCE`／`RB2701.SHF`（各 1 手多 · `closable=1`）
- ⏰ **待执行**：**`2026-10-12 09:03~09:15` 平光 3 腿**（授权内 · 幂等号 `fcup-flat-20261012` · **只执行一次**）
- ⛔ **不建仓**（见下 §三）

## 一、⭐⭐ 赛制与评分（⭐ 全部一手验证）
- **入榜门槛**：月度榜 **≥10 有效交易日**；半年总榜 **≥60** ⇒ **⛔ 与持仓无关**（**无「不得空仓」条款**）
- **公式**：`S=(n+1−rank)/n×100`（**`n`=1044**）｜ `total = 0.25pr + 0.30nv + 0.20dd + 0.25np`
  - ⭐ **两次独立验证**：本账户四分量反解 `n`=1044（极差 0.00）＋ top10 的 **40/40** 分量全对
- ⭐ **`maxDrawdown` 只增不减、无归零机制**（⭐ **三时点一手证实**：`10-08` 4,998,937.60 ⇒ 0.00021248；`10-09` 5,000,487.30 ⇒ 未变；实时 5,001,127.31 ⇒ 仍未变）
- **正式期**：`2026-10-08 21:00` 夜盘 → `2027-04-07` ｜ ⛔ 不可出入金 ｜ 手续费 = 交易所标准 ×**1.5**
- **规则翻牌点**：⭐ 每轮查 `rulesVersion` ⇒ **转非空 ⇒ 立即重估**（现 `None` · `emptyReason=rules_pending`）

## 二、⏰ 执行（⭐ 唯一正确路径）
```bash
# ① 合规路径（⭐ 平台 skill 明文强制：prepare_plan → 确认 → execute_plan）
python -X utf8 logs/tmp/_fcup_233_plan_path.py        # 只 create + show ⇒ 得 planId
panda plan execute <planId> -y --client-request-id fcup-flat-20261012
# ② 回落（唯一 7 闸安全路径）
python -X utf8 logs/tmp/_fcup_238_retry_wrap.py --go --interval 20   # 自动轮询 ⇒ 就绪即调设施 50
# ③ 留痕 + 复核
python -X utf8 logs/tmp/_fcup_order_report.py --dry-run --action "执行：平光3腿" --detail "<原文>"
python -X utf8 logs/tmp/_fcup_monday_check.py
```
- ⛔ **平台明文禁止**：「确认后重新拼装参数或直接调用 `place_order`」（⭐ `target_position` 等**不应绕过冻结计划**）
- ⚠️ 设施 50 的时点闸**拒绝 `09:00:00~09:02:59`** ⇒ **最早 `09:03`**
- ⚠️ **不传价格 = 市价 IOC**（⭐ 平台明文「不要再询问报单类型」· ⛔ 别把 `latestPrice` 填进价格）
- ⚠️ 盘前预演必报 `position_data_not_ready` ⇒ **正常态**（⛔ 不是失败）

## 三、⛔ 为什么不建仓（⭐ 五条路径全封死）
| # | 路径 | 封死理由 |
|---|---|---|
| 1 | 持仓（各种 λ）| `B`/日σ = **0.0266** ⇒ `P(全程≥−B)` = **7.5%**（**日 σ 0.84652%** vs **`B` 0.02255%**）|
| 2 | 养厚缓冲 | 需 Sharpe **2.7~6.8** 而现实 **0.3~1.0** |
| 3 | 往返锁定 | 每趟需 **+0.0452%** 而日均仅 **+0.019%** |
| 4 | 趋势跟踪 alpha | 谱质量 1.161>1 但零漂移日收益仅 **+0.037%** · 自相关不显著 |
| 5 | 只跨第一层 | 破平衡 **−9.80 分** |
- ⭐ **两层缓冲**：**第一层 0.0225%**（跌破本金 ⇒ 伤 `pr`/`nv`/`np` 共 **80%** 权重）＋ **第二层再 0.0227%**（跌破前低 ⇒ 再伤回撤项 **20%**）
- ⭐ **唯一例外**：**用户明确另裁**（⭐ 授权原文「授权我开新仓，并 150 轮后…」⇒ 时间条件**已满足**，但**投研不支持**）

## 四、⭐ 本线【6 条处方】（⭐ 27 个自曝错换来）
1. ⭐ **涉及「缓冲/阈值被击穿」必须用【日频或更细】** —— 月频会把击穿平均掉
2. ⭐ **关键参数要有【第二个独立估计】并报两者之比**
3. ⭐ **假设必须压力测试**，并报「**破坏到多严重时结论才翻**」
4. ⭐ **函数按名传参 ＋ 定义后立刻自检**（用锚点复原验算）
5. ⭐ **同一处连错两次就停手换实现或放弃该路线**
6. ⭐ **列表类计数必须显式给 `count` ＋ 检查 `meta.hasMore`**（⭐ 平台列表都有默认条数）

## 五、⭐ 关键文件
- **权威**：`docs/futures-cup-STATE.md` ｜ `docs/evidence-20260919-futures-cup.md`（⭐ 官方规则原文）
- **策略**：`docs/futures-cup-STRATEGY-v14-20261009.md` §五·43（**R429~R480**）
- **执行**：`logs/tmp/_fcup_exec_safe.py`（设施 50 · 7 闸）｜ `_fcup_238_retry_wrap.py`｜ `_fcup_233_plan_path.py`
- **监控**：`_fcup_210_rule_watch.py`｜ `_fcup_215_threshold_verify.py`｜ `_fcup_monday_check.py`
- **平台规范**：`C:/Users/<USER>\.claude\skills\panda-trading\SKILL.md`（**v0.6.7** · 187 行）

## 六、⭐⭐⭐ 交接纪律（⭐ 最重要 · ⭐ 用户 2026-10-12 亲自纠正过）
⭐ **用户逐字**：「**以后交接对话窗口自动化任务（deepseek harness 里的）记得交接**」
＋ ⭐ **2026-10-12 批评**：「**完全没有交接成功！自动化任务还是被之前对话窗口执行！**」

**根因（⭐ 两条机制，非显然）**：
1. ⭐ **`schedule_delete` 只对【本会话】有效** ⇒ 别的窗口的任务**删不掉**
2. ⭐ ⭐ **每次调 `schedule_create`／`schedule_delete`，宿主都用【内存副本】重写整个
   `C:/Users/<USER>\.dsh\storages\schedule.json`** ⇒ ⭐ **会把我刚删掉的别的窗口任务【写回来】**

**正确流程（⭐ 六步）**：
```bash
# ① 列【全部会话】的任务（⛔ 不能只看本会话）
python -X utf8 -c "import json,pathlib;d=json.loads(pathlib.Path(r'C:/Users/<USER>\.dsh\storages\schedule.json').read_text(encoding='utf-8'));t=(d.get('tables') or {}).get('tasks') or {};print(len(t));[print(v.get('sessionId'),(v.get('record') or {}).get('title')) for v in t.values()]"
# ②③ 删【别的会话】的期货任务（⭐ 改文件 · ⭐ 自动备份）
python -X utf8 logs/tmp/_fcup_guard_schedule.py --apply
# ④ 重建【本会话】的（⭐ 用 schedule_create · 并更新过时引用）
# ⑤ ⭐ 改完文件后【绝不再调 schedule API】（否则内存副本写回）
# ⑥ 纯文件校验 ＋ 留守卫
python -X utf8 logs/tmp/_fcup_guard_schedule.py     # 干跑（只报告）
```

**本窗口应持有（⭐ 5 个 `active`）**：`20:50` 结算核对（验 `tradingDays`）｜ `21:00` 夜盘记录
｜ `09:05` 就绪快检 ｜ `10:00` 平光后复核＋费率标定 ｜ `10-31 21:05` M1 结算日核对

⚠️ **别的窗口（`session-bea36221` · `session-db1ee591` · `session-b9e91cb9`）不应持有任何期货任务**
（⭐ `session-b9e91cb9` 保留 1 个 **A 股线**任务 · **⛔ 不要动**）
