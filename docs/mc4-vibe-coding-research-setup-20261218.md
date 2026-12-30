# 新研究方向启动：许愿式编程（Vibe Coding）评测骨架（2026-12-18）

## 资料摘要（外部检索，未读全文）
- Vibe coding：用户用自然语言描述应用意图，AI 生成代码；研究显示它是**迭代的生成-评估-修正循环**而非 one-shot，工作重心转向规格/监督/验证，治理与安全重要（CACM 2026、ACM TechBrief、arXiv 2607.21652 多声文献综述）。
- 基准：
  - ViBench（ACM 2026）：15 个应用、zero-to-one + feature extension，用户级浏览器自动化评测；Opus 4.6 46%、GPT-5.2 42% Pass@1，开源权重模型 <12%。
  - ViBench 2.0（arXiv 2611.05620）：17 产品/241 feature requests/544 browser test plans；最好模型全过率 49–65%。
  - Vibe Code Bench（arXiv 2603.04601/ACM 2026）：100 web app specs，964 browser workflows/10,131 substeps；最好 61.8%。
- 结论：评测必须可执行（真实浏览器/用户工作流），不能只看生成代码或关键词；先测 base 与强基线，再决定是否训练。

## 已落地
- `research/vibe_coding/specs.jsonl`：12 个原创小型 web app 许愿任务（用户可见需求 + 隐藏检查）。
- `research/vibe_coding/eval_vibe.py`：本地静态服务 + Playwright 无头浏览器；支持 fill/click/reload/expect_text/selector/css_count；捕获 console error/pageerror；全部 check 通过且无页面错误 = Pass@1。
- 自测：`fixtures/good.html` 必过、`fixtures/bad.html` 必红：
  `VIBE_EVAL_SELFTEST PASS {"good_pass": true, "bad_pass": false, ...}`（2026-12-18 实测）。
- 说明：`research/vibe_coding/README.md`。

## 下一步基线（尚未跑）
- 同题同预算：base Qwen2.5-7B 单次生成、base Qwen + 固定 agent 修复循环、DeepSeek API agent。
- 先跑 12 题小样，记录整题全过率、部分通过、console/page error、轮次/耗时/token；小样本只作探索性。
- Go/No-Go：base 与 teacher 差距大且错误可学 → 才收集 teacher 成功轨迹做一次小规模 QLoRA（单变量、零重叠、seq 预算先量）；否则保留评测报告不训练。

## 2026-12-18 首轮基线 pilot（DeepSeek，2 题，非正式）
- 脚本：`research/vibe_coding/run_api_baseline.py --limit 2 --tag deepseek_pilot_20261218`；输出 `research/vibe_coding/runs/deepseek_pilot_20261218/`。
- 发现并修复评测器自身问题：多个 check 共用同一浏览器页面导致 `localStorage` 状态跨 check 残留（todo_basic 的删除检查误点第一条）；已在 `eval_vibe.py` 对每条 check 前清 localStorage+重载，`--selftest` 仍 PASS。
- 修复后重评：todo_basic pass、counter_basic pass（2/2）；console/page errors 0。usage：todo_basic 3046 tokens、counter_basic 1437 tokens。
- **边界**：仅 2 题 DeepSeek pilot，不是全 12 题、不是本地 Qwen、不是 SOTA 结论；下一步跑全 12 题 DeepSeek + base Qwen2.5-7B（单次/agent 修复循环）对照。
