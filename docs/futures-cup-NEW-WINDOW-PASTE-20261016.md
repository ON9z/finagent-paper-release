> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

════════════════ 复制以下全部内容，粘进新对话窗口 ════════════════

【交接】期货线 H→W 窗口已归档，请你接手继续。仓库 C:/Users/<USER>\finagent（Windows，分支 develop）。
先读这份顺序，别跳：

一、接手第一步（必须跑，看到「✅ 全通（缺 0 项）」且 exit 0 才继续）
    python -X utf8 logs/tmp/_fcup_chain_check.py

二、然后按序读这 4 份（【接手面】· 都在 docs\）
    1. docs/futures-cup-HANDOFF-WWINDOW-CLOSE-20261016.md   ← 本次交接书（11 节 · 18,516 B）
       含：全新窗口接手 5 步 ／ 实测现状 ／ 轴→判决总表 ／ 全件清单 ／ 红线 18 条 ／ 到点清单 ／ 本窗三个坑
    2. docs/futures-cup-NEXT-WINDOW-ENTRY-20261016.md       ← 上一窗入口（11 节 · 32,414 B）
       ★ 必读它的 §三「开工前 7 条自检」与 §八「红线与口径」
    3. docs/futures-cup-STATE-OF-LINE-20261016.md           ← 一页现状（7,646 B）
    4. docs/futures-cup-AUDIT-ROLLJUMP-20261016.md          ← 本窗全部实测（39,327 B · 18 节）

三、接手时的实测状态（2026-10-16 07:11 核过）
    · 接手链：✅ 15 项全通（缺 0 项）
    · NOW.md 4,024 B ／ LATEST → handoff/001507.md 4,020 B
    · 账户：空仓 · 权益 5,002,446.42 · 可用同额 · 保证金 0.00 · L1–L6+L8 全过
    · 定时器：11 逻辑 ＋ 我脚本 2 ＝ 13 PID 全在位（用 logs/tmp/_fcup_timer_table.py 一条命令列全表）
      含：09:05 / 14:05 / 14:57 / 20:50 四条 arm 探针 ｜ 15:05 兜底平仓 ｜ 21:05·21:45 RV 采集
          14:05 t10day 会话 ｜ 22:10 t9night 会话 ｜ 次日 02:35 flatten ｜ 今日 09:08 后验探针(4756)
    · 结论：零确认边 —— 组合层无一口径达 |t| ≥ 3.2 ⇒ 不得部署任何方向性仓位

四、本窗最有价值的 4 条发现（细节见审计件）
    1. 换月跳价污染：logs/tmp/_fcup_hons_legs.csv 的 total 列标尺是「上一交易日收盘价」，换月当天含纯属换月的虚假跳价。
       干净尺子是 _fcup_carry_rollexact.py 的 prev_map（每合约自身前收）。所有判决不变，但头条数字变了。
    2. 一阶矩维度此前被整条线漏掉（此前全在二阶矩/日内分解）：
       mom120 IC t 2.97；mom250 IC t 4.02、净10 +8.12%、三段全正；8/8 形成期净额为正（宽平台）。
       mom120 是三者中唯一过置换闸的（p 0.0005）。
    3. slow（−z(20日实现偏度) + z(跳空z)，等权，尾宽30% + 缓冲带0.10）是本线第一个 IC 层过 3.2 的口径：
       IC t +3.65 ／ 组合层 t +2.41 ／ 换手 0.17%/日 ／ Sharpe 0.79 ／ 净10 +6.68% ／ 逐品种 64.7%。
       ⚠️ 但置换闸未过（0.0370，闸要求 <0.002）⇒ 措辞固定为「探索期最强、置换闸未过、须检验段确认」。
    4. 容量瓶颈不是摩擦，而是池里单个极端离群品种：RS 的 20 日中位成交额仅 11 万（比第二名低 20 倍），
       一个就把「最差参与度」从 4.6% 抬到 2210%。⇒ 规模按最差品种定；实时定仓用滚动 ADV，不用全期中位。

五、本窗新立的 4 份预注册（检验段一律 = 2026-10-16 之后，现在尚不存在 ⇒ 只能等，不得预演）
    docs/futures-cup-PREREG-HSLOWBAND.md ／ -HMOM120.md ／ -HMOM250.md ／ -HOI.md
    验收器：C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 logs/tmp/_fcup_prereg_run.py --which slowband|mom120|mom250|hoi
            ⇒ 检验段 <60 日时四支全部 rc=3、零统计量（结构上防止偷看，别绕过）

六、下一窗最优先（我的建议）
    ★ HOI（OI 持仓量类）—— 零采集成本的新维度：oi 就在 logs/tmp/_fut_contracts.db 的 contract_daily 里
      （1,574,259 行），px 面板 oi > 0 覆盖率 99.5%，覆盖 20150105~20261009，而本线 44 轮从未用过（只用了 close + vol）。
      预注册与验收器分支都已就绪。另：settle（结算价）、multiplier、list_date/delist_date 也未用过。
    ⚠️ 优先级提醒：上一窗入口件 §六 把「H-SKEW 机制诊断」当候选，本窗已跑掉
      （结论：效应集中在最不流动档，Q1 −0.0231 ≈ 7 倍于 Q5 −0.0033，但非单调）⇒ 当前最优先是 HOI，不是 H-SKEW。

七、到点清单（判据写死，不得提前）
    · 今日 09:08：读 logs/tmp/_fcup_arm0905_postcheck.log ⇒ 判据 = PID 23776(0905) 应消失、23240(1405)/24272(1457) 应仍在
      ⛔ 不看日志有无条目
    · 今日 14:05–14:57 ／ 22:10–23:00：停研究，只盯盘（夜间盘走降级 σ）
    · 今日 20:50 ／ 21:05 ／ 22:10：增量刷新 ／ RV 采集 ／ 夜盘挂单 ⇒ 须后验
    · 次日 02:35：后验 flatten ⇒ 判据 = PID 消失 + 账户风控闸（⛔ 别用日志、别用 SESSION_* 配对）
    · 四份预注册：检验段 ≥60 交易日后才跑
    ⚠️ 主判据一律是「PID 消失 ／ 账户风控闸」—— 实证：w2dx 日志连「到点」行都没有，空仓 no-op 看起来像没运行。

八、红线（违反即静默毁锚点，逐条照办）
    ⛔ 不改策略／参数／定时器／下单逻辑（研究结论 ≠ 授权）
    ⛔ 不写生产库（<EXCLUDED_DATA_ROOT>\*.db 一律只读）｜ ⛔ 不碰 MC-4 ｜ ⛔ 不碰 A 股轨 ｜ ⛔ 不提交
    ⛔ 不打印任何凭据 ｜ ⛔ 不用 git add -A ｜ ⛔ 账本只走 scripts/_ledger_edit.py append ｜ ⛔ 提交信息不许含反引号
    ⛔ 进 shell 的文本必须经 .py 文件（heredoc 会吃引号）
    ⛔ 块 ≤ 4040 B；NOW.md ≤ 4096 B 且必须净减；块+NOW 改动必须是同一次动作；写完块必须重跑链检
    ⛔ 不得引用 +15.11%／t 2.25 或 docs/AUTOBRIEF-20260926.md
    ⚠️ 仓内 .md 判行尾用 splitlines()（混杂行尾会让按 \r\n 切行的检查误报）；写 .md 用 .py + write_bytes + CRLF
    ⚠️ 用带 pandas 的脚本必须显式调 C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe
       （python ⇒ WindowsApps 桩无 pandas；pythoncore-3.14 也无 pandas）
    ⚠️ 分钟表一律加 WHERE volume > 0；m120 截断在 10k 根 ⇒ 长历史用 m60

九、【常备活件】（不属接手面，按需查）
    · Python 3.11 完整路径（含 pandas 3.0.5 / numpy 2.4.6）：C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe
    · 教训总表 docs/futures-cup-LESSONS.md（166 条；本窗加 #136–#166 共 31 条）
    · 补挂指南 docs/futures-cup-DAILY-REARM.md（含 logs/tmp/_fcup_arm_daysession.py 挂 14:05 + 15:05）
    · 记忆层实况：<EXCLUDED_DATA_ROOT>\database\agent_memory.db（1,921,024 B · 790 条，其中仅 2 条含「期货」）
      ⇒ 期货线的记忆实际存在 LESSONS + NOW + 块 三处，⛔ 不要以为有专门的期货记忆库

十、在用户手里（⛔ 未经点名不许动）
    ① 六项裁决 (a)~(f) —— 枚举已固化在交接书 §七，别再去挖旧块：
       (a) σ 口径 ｜ (b) 5 表接下游（m5/m15/m30/m60/m120，10.8 年）｜ (c) 金融期货子线
       (d) 修每日任务 —— 属 A 股轨，本轨不碰 ｜ (e) 回填 m120 ｜ (f) 是否预注册 RV 波动目标（旧据：若为冲门槛 ⇒ 不建议）
       用户 10-15 答复逐字：「(a)~(f) 先都搁置」⇒ 本轨一项未动
    ② RV 根因（⛔ 不属于六项）：ⓐ --minutes ≤30 ／ ⓑ 独立进程；源于 timeout=1800 砍在 --minutes 75 上的结构 bug
    ③ H-SKEW 两条合法路径：独立复核 ／ 成本与可交易性检验
    ④ 四份本窗预注册：到点后是否按各自 §四 判据执行

════════════ 复制到此结束 ════════════
