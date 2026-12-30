# CODER-ANSWERS-3

BLINDING: clean
CODER: blind-coder-3
DATE: 2026-10-30

| # | file | family | reason (<=30字) | confidence | unsure |
|---:|---|---|---|---|---|
| 01 | work-style-anchor-round-line-time-token.md | F1 | round 行上内容时间被当回合时间读取 | 中 | N |
| 02 | work-style-attribution-needs-the-owner-file.md | F10 | 转述谁做了什么，未查该主体自己的产出文件 | 高 | N |
| 03 | work-style-baseline-with-retries-is-not-same-budget.md | F2 | 带重试+反馈的一臂被写成同预算基线 | 高 | N |
| 04 | work-style-caliber-vs-consumer-domain.md | F2 | 同一张表三层各用一套域：消费/写入/判据 | 高 | N |
| 05 | work-style-cant-tell-is-a-silent-failure.md | F3 | 探针读错键⇒判不了，而判不了折进绿灯 | 高 | N |
| 06 | work-style-commit-gate-ladder.md | M:F7+F5 | 暂存区检查是时点量当状态；闸扩展名窄于读集 | 中 | Y |
| 07 | work-style-consult-existing-tools-first.md | F1 | 自造尺替代仓里已有的权威生成器 | 高 | N |
| 08 | work-style-correction-must-land-in-next-message.md | F5 | 订正只落台账，未落下一句对外表述 | 高 | N |
| 09 | work-style-counting-guard-must-assert-its-floor.md | F3 | 计数闸只断言≥1，命中从16跌到1仍绿 | 高 | N |
| 10 | work-style-decided-but-still-flagged-pending.md | F7 | 账本写待裁，而阈值早已实现 | 高 | N |
| 11 | work-style-empty-group-is-not-a-tie.md | F8 | 空组被算成 d=0 平局，簇数和平数各+1 | 中 | N |
| 12 | work-style-explanation-field-is-not-the-verdict-field.md | F2 | ok=多数票、why=第三票，按 why 归因 | 高 | N |
| 13 | work-style-extrapolate-by-composition-not-mean.md | F8 | 用均值外推，抹平已知的 L 层构成 | 中 | N |
| 14 | work-style-facts-fed-to-outsider-need-selfcheck.md | F1 | 喂给外部的错误事实被当实测，一例就定类 | 中 | Y |
| 15 | work-style-feed-test-syntax-error-masquerades-as-red.md | F1 | 负控红是 SyntaxError，不是判据被否证 | 高 | N |
| 16 | work-style-fix-not-refreshed-the-artifact.md | F5 | 脚本改了三秒，产物没重跑，假红灯挂一小时 | 高 | N |
| 17 | work-style-flip-same-caliber.md | F2 | 两次读数分属两套成本/拆分口径，不是翻转 | 高 | N |
| 18 | work-style-freeze-the-file-shards-read.md | F11 | 分片在运行时各自 parse 共享文件当隔离 | 高 | N |
| 19 | work-style-grep-by-keyname-prints-the-value.md | F10 | 按键名 grep 打出整行，值随行落盘 | 高 | N |
| 20 | work-style-grep-tool-skips-gitignored-paths.md | F4 | 搜索工具默认跳过 .gitignore 目录⇒假阴性 | 高 | N |
| 21 | work-style-guard-deletion-needs-reachability.md | F9 | 删守卫前没量谁在靠它活 | 高 | N |
| 22 | work-style-guard-wrong-missing-value.md | F3 | 守卫只判 None，上游永远填 0.0⇒不触发 | 中 | N |
| 23 | work-style-intermediary-eats-signal.md | F6 | 管道取的是末条 rc；MSYS 改写 /F 参数 | 高 | N |
| 24 | work-style-json-valid-is-not-json-loads.md | F2 | 两种 JSON 校验器口径不同（NaN 相反） | 高 | N |
| 25 | work-style-liveness-by-cmdline-substring-counts-bystanders.md | F11 | 按命令行子串判活，数到13小时孤儿进程 | 高 | N |
| 26 | work-style-lookup-miss-masquerades-as-false.md | F4 | dict 键类型不匹配⇒全部 miss 被读成 False | 高 | N |
| 27 | work-style-noise-band-must-name-its-factor.md | F2 | seed 上标定的噪声带被套到行序因子 | 高 | N |
| 28 | work-style-one-sided-assertion-blind-to-loosening.md | F3 | 只断言假阳性=0，放宽阈值后仍全绿 | 高 | N |
| 29 | work-style-outside-git-index-needs-backup-before-every-write.md | M:F6+F3 | write_text 按 os.linesep 静默改写行尾 | 中 | Y |
| 30 | work-style-parallel-means-table.md | F13 | 先问这句话是推断还是测量，再派独立复核 | 中 | Y |
| 31 | work-style-passed-is-not-answered.md | F1 | 判据接受的形式≠它声称在量的能力 | 中 | Y |
| 32 | work-style-phrasing-variants-are-not-independent.md | F12 | 同槽位 N 种措辞被当 N 个独立样本 | 高 | N |
| 33 | work-style-read-artifact-own-rules.md | F10 | 把标题/前缀/作者当规矩，未读工件自己的头 | 中 | Y |
| 34 | work-style-review-output-must-be-a-field.md | F5 | 复核只产散文⇒下一轮必须重新调查 | 中 | N |
| 35 | work-style-select-star-positional-coupling.md | F2 | 列的身份由位置定，加列/少列静默置 NULL | 高 | N |
| 36 | work-style-subagent-citation-format.md | F10 | 转述分身结论未标验证状态，当自己的话 | 高 | N |
| 37 | work-style-tier-not-delete.md | F9 | 压长度时删掉6问，覆盖丢失落在盲侧 | 中 | N |
| 38 | work-style-unit-choice-decides-the-verdict.md | F2 | 只换聚合单位，p 从 0.023 翻到 0.81 | 高 | N |
| 39 | work-style-verbatim-user-turn-must-be-locatable.md | F10 | 把压缩摘要的自称当真实用户轮授权 | 高 | N |
| 40 | work-style-zero-four-kinds.md | F4 | 零对象/零触发与测了没翻共用同一个0 | 中 | N |

## 备注（可选）

- **U = 0**：没有一条完全落在 13 族之外；但下面几条是「有主族、但主族只覆盖一半」的。
- **`M:` 两行**：06 的主族是 F7（暂存区/工作树检查是时点量被当状态，同一晚 7 次），次族 F5（闸的扩展名集窄于扫描器读集 ⇒ 那类提交上「守卫不存在」；`--no-save` 的 diff 基线是 `HEAD:<snapshot>` ⇒ 刷新永不改变判决）。29 的主族是 F6（`write_text`/`read_text` 在 Windows 上静默改行尾、字节级差异被隐藏），次族 F3（读回核的探针是恒真的「`---`」、断言只查我猜的那条性质 ⇒ 什么都没写也报成功）。
- **最模糊的两条边界**（都是 `unsure=Y` 的来源）：
  - 31：一个读数是「代理量」（`n_ok` ≠ 用户拿到东西）⇒ F1；同一个判据又「在没有任何真实工作时也通过」（套话臂 240/240）⇒ F3。我按「它给出了一个值，只是量错了对象」取 F1。
  - 33：这条讲的是**读的顺序与载体**（标题/前缀/另一作者的提示/只读一格的头部），不是一次测量；F10「从错误的载体读出」是最近的一族，但 F10 的四个主语（谁做/谁说/哪轮/有无授权）并不覆盖它 ⇒ 置信度只给中。
- 30 归 F13 的理由：它的主体是一张「什么活该用哪种并行/复核手段」的**分配表**，失配症状是注意力与复核带宽的分配，而不是某一个量被量错；但同一文件末尾的「『已核』必须附方法+时刻+原始输出，否则降级为『据称』」是 F7 形状（旧的瞬时核验被当永久状态），这是 `unsure=Y` 的原因。
- 本轮的族覆盖：F13 只有 1 条（30）、F6 1 条（23）、F12 1 条（32）——按包 §1「允许某些族一条都没有」，我没有为了填满而移动条目。
