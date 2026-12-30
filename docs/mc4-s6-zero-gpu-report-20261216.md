# S6 零 GPU 诊断报告（2026-12-16，第一轮）

> 只读分析；未使用 GPU、未打断在途训练。所有读数为本轮 E0（从文件/日志/行数直接读取），旧摘要标注 E2/旧记录。

## 1. 在途状态
- `v3_cot_pilot_train_rawv1`：13:01 启动；13:50 读 `opt_step 7/45`，loss 0.7984，lr 9.68e-05；GPU 100%。
- 计划/实际步数风险：schema pilot 日志实际跑到 `opt_step 34/33`（lr=0.00e+00，loss=0.0821），manifest `total_opt_steps=33`；在途 CoT 367/8=45.875，需观察是否也会 46 步（见缺陷 D16）。
- 未启动任何新 GPU 作业；未改在途队列。

## 2. 当前 v3 语料（只读统计）
| 项 | schema train | schema dev | CoT train | CoT dev |
|---|---:|---:|---:|---:|
| rows | 269 | 66 | 367 | 92 |
| 独立 question/record | 20 | 5 | 20 | 5 |
| stocks | 10 | 5 | 10 | 5 |
| dates | 3（2023-01-03/12/30） | 2（2023-01-12/30） | 3 | 2 |
| `reasoning_content` 行 | 0 | 0 | 0 | 0 |
| system | 均为「你是金融分析助手。按用户要求输出。」 | 同 | 同 | 同 |
| qid 跨 split 重叠 | 0（schema） | — | 0（cot） | — |
| stock/date 跨 split 重叠 | **5 stocks / 2 dates**（train vs dev） | — | **5 stocks / 2 dates** | — |
| step_num | — | — | 1..11 全（无缺）；每 q 15–22 步（中位 18） | 1..11 全；每 q 16–21 步（中位 19） |
| target 字符 | — | — | min 18 / median 502 / p95 724 / max 811 | — |
| prompt 字符 | — | — | min 2426 / median 3247 / max 4257 | — |
- **结论限定**：当前 dev 是 record 轮转的 pilot split，不是 stock/date 分组/时间外推；dev NLL 下降（schema base 1.264432 → pilot 0.747767，n=66/tokens 20133，teacher-forced）只能说明该 pilot 在这批题上的 schema 拟合，不能当跨股票/跨时间泛化或能力结论。
- 旧审计摘要（E2，2026-12-16 02:28 旧记录）：142 条 QUARANTINE30/WARN39/PASS73，legacy_qfq44；748 steps/40 q（旧全集，含 legacy/warn）；未复核。
- 覆盖缺口（E0）：当前 v3 schema/cot manifest 的 horizon 均为 20（`dist_by_horizon records_20: 25`）；覆盖矩阵的 1/5/10/30/60 等方向尚未进入当前 v3 语料；不能当全域覆盖。

## 3. 新发现（已写入 defect register）
- **D08**：`_adapter_v3_schema_rawv1_pilot/TRAIN_MANIFEST.json` 的 `system_prompt` 写的是 `RAW_SYSTEM`（旧代码提示），但 raw 语料每行 system=「你是金融分析助手。按用户要求输出。」；`load_corpus(raw=True)`（`mc4_qlora_train.py:131`）实际取 `ex.get("system") or RAW_SYSTEM` → 训练实际 system 应为语料值，manifest 字段元数据错。`_mc4_lifecycle_gate.py` 实测报 `manifest_system_mismatch`。待训练结束后修 manifest 生成逻辑；不打断在途。
- **D16**：manifest `total_opt_steps=33` vs 日志 `opt_step 34/33`（lr=0）；需查训练循环收尾/梯度累积/是否 lr=0 更新；在途 CoT 可能同样 46 步；修前对照须报实际步数。
- **D17**：train/dev 5 stocks/2 dates 重叠，pilot split 不能当泛化；正式 split 需 stock/date 组外推。
- **D01/D02/D03/D04 等**：文本/算术/阈值/PIT 见 defect register；未作为定论改旧冻结。

## 4. 下一步（仍需 GPU 时再排；零 GPU 优先）
1. 若要诊断中间 ckpt：当前 schema pilot 只保留 `_ckpt` 最后一个（opt_step 20）与最终 adapter；没有按步保留 snapshot；无法做中间曲线，除非改 trainer 保存 policy（先不碰在途）。
2. 零 GPU 可继续：解析 schema pilot 日志 loss/step 曲线（已得）；从旧产物复核 `_v3_cot_audit_v3` 规则抽检；设计严格 JSON 三臂实验（先预注册/预算，未跑）。
3. 在途结束后：先读 `v3_cot_dev_eval_base/pilot`；修 D08/D16；如需新训练先修 split D17；保持 GPU 不空卡（先排队再分析）。
