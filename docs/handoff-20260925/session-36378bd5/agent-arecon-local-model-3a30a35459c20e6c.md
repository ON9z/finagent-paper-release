# 分片报告：recon-local-model

> 队：session-36378bd5
> 描述：本地模型训练规划
> 分身文件：`agent-arecon-local-model-3a30a35459c20e6c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

侦察完成，报告已写入 `C:/Users/<USER>\finagent\docs\_recon\recon-local-model-plan.md`（唯一写的文件），摘要已发给 team-lead。

## 核心结论

**① 判因**：这台机器训得动 3B 级 QLoRA；但五个候选里没有一个是「缺模型能力」——缺的是标签/真值、数据量、和一条**可测的 held-out**。

**② 现状（全部现测）**
- `src/ml/` 6 个模块齐全（trainer.py 81KB），但 `predictor.py` 里日线与分钟**双下线**；脚本只有 `train_all.py` / `train_minute_v2.py`
- 权重最新 mtime = `/d/FinAgentData/models/ml_model_minute.pt` **2026-09-19 13:52**；`data/models/ml_model_v4.pt` 08-10（test_acc 0.543）
- ollama `qwen2.5-3b-instruct` Q4_K_M **在**，服务在跑（pid 11528），GGUF 2.10GB 在盘
- 算力：RTX 4060 Laptop **8.59GB**（已占 1.6GB）、16GiB RAM、16C/32T、D: 431G 空闲、CUDA 可用、bf16 True
- ⛔ **peft / trl / bitsandbytes / datasets / accelerate 全缺**——想微调得先装

**③ 三条关键发现**
1. 本地 3B 是「装好了、量过了、**没接线**」：`route_model()` 永不返回 ollama。实测记录藏在 `logs/tmp/l2_local2.txt`（不在任何 .md 里）：**23/32 (72%)** vs flash/pro 各 **31/32 (97%)**
2. **因子生成线 0/11 死于格式**（`reject_stage`: backtest 8 / future_function 1 / output_contract 1 / sandbox_runtime 1）⇒ 训「更会写因子」的模型是对着不存在的瓶颈训练
3. 重启条件原文在 `docs/backlog-master-20260917.md:747`（P3）；⚠ 记忆里的 `:556-600` 是**改版前旧行号**，现文件 4,348 行

**④ 与你判断不同的 5 处**（详见报告 ⑤），最实质的两条：
- `src/agent/llm_router.py` **存在**（云↔云三档），L2 缺的只是**指向 ollama 的那一档** ⇒ 应扩展而非新建；且现有回退**不覆盖 ollama 失败** ⇒ 接线必须同时写显式回退
- 「训不训得动」不是 yes/no：**3B QLoRA ✅ / 3B 全参 ⛔ / 7B QLoRA ⚠边界**

**⑥ 规划分三档**：第0档先补可测性（不训练）→ 第1档 QLoRA 只对格式层（判据照抄 P3 的 ≥+6 题，且必须加长度/重复率判据）→ 第2档 embedding 需先出 ~50 条人工金标 → 第3档明确不训（蒸馏替代语义、公告语义模型、因子生成、工具调用微调），⛔ 方向预测/技术量价永不再训。

未核清单 13 条在报告 ④，其中最重要的：**所有训练时长都是推断，本任务禁止启训练**。
