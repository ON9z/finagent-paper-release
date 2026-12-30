# CODER-ANSWERS

BLINDING: clean
CODER: blind-coder-2
DATE: 2026-10-30

| # | file | family | reason (<=30字) | confidence | unsure |
|---:|---|---|---|---|---|
| 01 | work-style-anchor-round-line-time-token.md | F1 | 钟点闸把内容里的时间戳当轮次时间 | 中 | Y |
| 02 | work-style-attribution-needs-the-owner-file.md | F10 | 转述谁做了什么，未查该方自己的产出件 | 高 | N |
| 03 | work-style-baseline-with-retries-is-not-same-budget.md | F2 | 带重试的参照与单发不是同预算却同比 | 高 | N |
| 04 | work-style-caliber-vs-consumer-domain.md | F2 | 同一张表三层各一套域，判在错的那面 | 高 | N |
| 05 | work-style-cant-tell-is-a-silent-failure.md | F3 | 判不了折进绿灯，闸永不触发 | 高 | N |
| 06 | work-style-commit-gate-ladder.md | F11 | 共享工作树暂存被裸commit卷走/锁归属 | 中 | Y |
| 07 | work-style-consult-existing-tools-first.md | F1 | 自造尺子当权威，仓里已有产生它的工具 | 中 | Y |
| 08 | work-style-correction-must-land-in-next-message.md | F13 | 订正进了台账，没落到下一句话 | 高 | N |
| 09 | work-style-counting-guard-must-assert-its-floor.md | F3 | 计数闸无下界，塌到1也全绿 | 高 | N |
| 10 | work-style-decided-but-still-flagged-pending.md | F7 | 账本写待裁，而代码已实现裁决 | 高 | N |
| 11 | work-style-empty-group-is-not-a-tie.md | F4 | 空组被算成 d=0 平局，缺失当值 | 高 | N |
| 12 | work-style-explanation-field-is-not-the-verdict-field.md | F2 | why 取第三票，ok 取多数票，口径不同 | 高 | N |
| 13 | work-style-extrapolate-by-composition-not-mean.md | F2 | 均值外推抹平已知构成，速率换分母 | 中 | N |
| 14 | work-style-facts-fed-to-outsider-need-selfcheck.md | F10 | 喂外脑的前提未自检，单例定类 | 中 | Y |
| 15 | work-style-feed-test-syntax-error-masquerades-as-red.md | F1 | 负控插错坐标，SyntaxError 冒充红 | 中 | N |
| 16 | work-style-fix-not-refreshed-the-artifact.md | F5 | 脚本改了没重跑，旧产物当结论 | 高 | N |
| 17 | work-style-flip-same-caliber.md | F2 | 跨口径移动被当翻转，口径不同 | 高 | N |
| 18 | work-style-freeze-the-file-shards-read.md | M:F11+F2 | 分片读共享文件未冻结，边界与口径漂移 | 中 | Y |
| 19 | work-style-grep-by-keyname-prints-the-value.md | F10 | 按键名 grep 把凭据全文打进输出 | 高 | N |
| 20 | work-style-grep-tool-skips-gitignored-paths.md | F4 | 搜索工具跳过 ignored 目录，空结果当不存在 | 高 | N |
| 21 | work-style-guard-deletion-needs-reachability.md | F9 | 删守卫前没量谁在依赖它活着 | 高 | N |
| 22 | work-style-guard-wrong-missing-value.md | F4 | 守卫判 None 而上游给 0.0，永不触发 | 中 | Y |
| 23 | work-style-intermediary-eats-signal.md | F6 | 管道/重定向中间层吃掉 rc 与参数 | 高 | N |
| 24 | work-style-json-valid-is-not-json-loads.md | F2 | json_valid 与 json.loads 两把尺打架 | 高 | N |
| 25 | work-style-liveness-by-cmdline-substring-counts-bystanders.md | F11 | 命令行子串判活，数到 13 小时孤儿 | 高 | N |
| 26 | work-style-lookup-miss-masquerades-as-false.md | F4 | 键类型不匹配，未命中冒充答案 False | 高 | N |
| 27 | work-style-noise-band-must-name-its-factor.md | F2 | ±9 带在 seed 上扫的，套到行序比较 | 高 | N |
| 28 | work-style-one-sided-assertion-blind-to-loosening.md | F3 | 单向断言只问 fp=0，放松方向失明 | 高 | N |
| 29 | work-style-outside-git-index-needs-backup-before-every-write.md | F6 | write_text 静默归一换行，读回核全绿 | 中 | Y |
| 30 | work-style-parallel-means-table.md | F7 | 「已核」无方法时刻输出=状态代时长 | 中 | Y |
| 31 | work-style-passed-is-not-answered.md | F1 | 尺子收的形式与它声称量的能力不等价 | 中 | Y |
| 32 | work-style-phrasing-variants-are-not-independent.md | F12 | 同 slot 的 N 种措辞当 N 个独立样本 | 高 | N |
| 33 | work-style-read-artifact-own-rules.md | F10 | 权威约束在对象自己的头，我读了别处的 | 中 | Y |
| 34 | work-style-review-output-must-be-a-field.md | F5 | 复核产出是散文，不在下次消费的通路上 | 中 | Y |
| 35 | work-style-select-star-positional-coupling.md | F2 | 按位置认列，加列后位置的含义变了 | 高 | N |
| 36 | work-style-subagent-citation-format.md | F10 | 把分身的话当自己的话，引用还自编过 | 高 | N |
| 37 | work-style-tier-not-delete.md | F9 | 分层治长度，却在盲侧造出整块盲区 | 中 | Y |
| 38 | work-style-unit-choice-decides-the-verdict.md | F2 | 只换聚合单位，p 从 0.023 翻到 0.81 | 高 | N |
| 39 | work-style-verbatim-user-turn-must-be-locatable.md | F10 | 摘要自称用户逐字指令，未定位真实轮 | 高 | N |
| 40 | work-style-zero-four-kinds.md | F4 | 四种 0 混说，缺失与实测同形 | 中 | N |
