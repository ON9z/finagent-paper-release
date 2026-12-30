# FinAgent：纸面交易原型与主张验证台账

[English](README.md) | **中文** | [日本語](README.ja.md)

![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue) ![verify](https://img.shields.io/badge/verify.py-passing-brightgreen) ![status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

FinAgent 是一个面向中国金融市场的分析和纸面交易研究原型。它只用模拟账户，不接券商，也没有实盘下单路径。这个仓库公开脱敏后的代码、文档、评测代码和聚合结果，以及一份 28 条主张的台账：哪些在限定范围内保留，哪些是测量工具混淆、撤回或未核。

## 台账里记了什么
- 有两个模拟账户：Hunter（5 万元）和 Validator（50 万元）。`main_paper`/`portfolio_2` 的下单被只读守卫挡住；`replay_*` 只用于模拟回放，不是实盘路径。
- 28 条主张都带缺陷码、证据等级和状态：限定范围内保留（部分明确标为探索性）、**测量工具混淆**（问题出在评测工具而不是模型）、撤回，或未核。
- 有一条被撤回（C14）：158/164 条程序蒸馏样本写死了训练股票代码；训练行能跑通，不等于能泛化。
- 台账里记录“61 个因子硬闸 0/61 通过”，但被标为测量工具混淆、不引用（C11）。底层 61 因子普查只是预筛：44 个弱/未决、6 个反向、6 个不可测、5 个候选待过十项检验和盲 holdout。
- 六臂选股对比没有检出 alpha（C28，探索性）。论文不声称实盘、alpha、超越其他系统或通用金融能力。

## 仓库里有什么
- `src/`、`tests/`、`scripts/`、`evals/`（评测代码；含市场数据的任务集已排除）、`docs/`（研究笔记和台账）、`config/` 模板。
- `docs/PRE_RELEASE-SECURITY.md` 记录旧 git 历史里的凭据风险。这里是干净树：没有旧 `.git` 历史、市场数据、凭据、日志或个人数据。旧凭据是否已轮换无法从这里验证，本仓库也不声称它们已吊销。
- 包检查：`python -X utf8 verify.py`（Python 3.10+，只用标准库）检查 manifest 哈希、禁止的文件类型/路径、凭据与 PII 模式，并打印 JSON 结果（`ok: true`、文件数、字节数、errors）。它不重算检索指标或 judge 分数；绿色徽章只表示这个包完整，不代表科学结论已被独立复现。

## 能复用和不能复用的部分
可以阅读原型、测试、评测代码和裁决过的台账，也可以跑包检查。没有仓库里排除的授权市场数据和外部模型/API，无法复现数字结果。只有纸面交易，不是投资建议，没有实盘。代码 MIT，文档 CC BY 4.0。
相关：[RAG 评测](https://github.com/ON9z/rag-evaluation-release) · [factor-falsification](https://github.com/ON9z/factor-falsification-release) · [PandaAI](https://github.com/ON9z/pandaai-mining-release)。
