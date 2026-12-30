# FinAgent 毕业设计交付包

## 论文

- `docs/thesis/FinAgent_thesis.docx`：封面、目录、页码、4 图、结果表，v3 稀疏 pilot。
- `docs/thesis/FinAgent_thesis.md`：Markdown 源文。

## 实验结果（v3）

- `docs/thesis/devv3/results.md/csv`：dev（2024-01–2025-06，每 30 个交易日）
- `docs/thesis/testv3/results.md/csv`：test（2025-07–2026-06）
- `docs/thesis/holdoutv3/results.md/csv`：holdout（2026-07–2026-11，只开一次）
- `docs/thesis/results.md/csv`：当前主表（dev v3）
- `docs/thesis/stats/bootstrap.md/json`：配对 bootstrap 95% CI
- `logs/thesis/sim/{shadow_audit,paper_sim}.json`：影子/纸面仿真
- 原始 JSON：`logs/thesis/{dev50v3,test50v3,holdoutv3}-*.json`

> 命名说明：`50v3` 是脚本前缀，不代表 50 个任务；v3 dev/test/holdout
> 的任务数分别为 120/90/40（每 30 个交易日 × 10 只）。

## 复现

```bash
py -3.11 -m scripts.run_thesis_experiments --arm multi_agent --date 2026-12-09 --limit 5
py -3.11 -m scripts.thesis.analyze --prefix dev50v3 --out-dir docs/thesis/devv3
py -3.11 -m scripts.thesis.analyze --prefix test50v3 --out-dir docs/thesis/testv3
py -3.11 -m scripts.thesis.analyze --prefix holdoutv3 --out-dir docs/thesis/holdoutv3
py -3.11 -m scripts.thesis.bootstrap_ci --prefix dev50v3
py -3.11 -m scripts.build_thesis_docx
py -3.11 -m pytest tests/thesis tests/test_beta_gateway.py -q
```

## 系统

- `src/thesis/`：数据视图、约束适配、FSM、分阶段编排、反馈修复。
- 公测：`/workflow`（工作流/约束审计）、`/agents`（泳道）、`/status`
  （调度表）、`/builder`（spec 图）。
- 对标：`docs/benchmark-20261209.md`。

## 注意

- v1 结果因前视偏差作废；v2 未按预注册窗口（5 天便利样本），只作探索性记录，
  不作论文结论；v3 按预注册窗口重跑，见 `prereg.md` / `freeze-v3.md`。
- v3 是**稀疏 pilot**（每 30 个交易日 1 天），不是 5 日步长全量确认性实验。
  dev/test/holdout 已完成（120/90/40 任务/臂）；v3 的核心结论是“闸门与
  反馈修复有效”，不是“多 Agent 一定更强”（test/holdout 上 single 与 multi
  同为 1.000）。
- 论文学校模板若有，只需替换样式；内容/数字以本目录为准。
