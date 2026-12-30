# MC-4 审计状态快照（S0，2026-12-16 13:37）

> 本文件只记录观察面，不修改在途作业/冻结件；后续 S1–S7 均以此快照为起点。
> 采集时刻：2026-12-16 13:37:26（本地）；GPU 100% / 7667 MiB；队列 heartbeat gpu_mb=503（旧读，训练日志显存 5545 MiB）。

## 在途作业
- `v3_cot_pilot_train_rawv1`：`scripts/mc4_qlora_train.py`，corpus `logs/tmp/_mc4/v3_d1_cot_raw_train`（367 rows，raw），config full，seq 3072，epochs 1，grad_accum 8，loss_hidden_chunk 256，sdpa_no_gqa，raw_corpus，target_raw，bf16_frozen，ckpt_every 20，lr 1e-4，seed 20261008。
- 训练日志：`logs/tmp/_mc4/_train_v3_cot_pilot.log`；2026-12-16 13:01:33 启动；13:37 读到 `opt_step 6/45`（loss 1.3309），耗时见日志。
- adapter 目录：`logs/tmp/_mc4/_adapter_v3_cot_rawv1_pilot`（13:37 尚空，训练完成后写 `TRAIN_MANIFEST.json`）。
- 队列中后续：`v3_cot_dev_eval_base`、`v3_cot_dev_eval_pilot`（均读 `v3_d1_cot_raw_dev/raw.jsonl`，输出 `_v3_cot_dev_eval_base.json` / `_v3_cot_dev_eval_pilot.json`）。
- **本轮不停止、不修改该训练或队列项目**；训练结束/排队耗尽后先排下一项，保持 GPU 不空卡。

## 关键文件快照（sha256）
| 文件 | sha256 |
|---|---|
| `docs/mc4-distill-training-framework-20261215.md` | `b46f1a1ce3c068a4d11d09baefe41bc6fb87de2035861cb7ed834631f27a0a85` |
| `docs/mc4-eval-preregistration-20261216.md` | `93244f00f59bd5bae7d6fec73326ab5e3d610e4aa72e3f8d9e1d6df68e14c8a9` |
| `docs/mc4-deepseek-cot-distill-v2-20261216.md` | `5571d055c2879054167a6d961e65f03d369cd6f11303bbcb3cb581beea8a025d` |
| `logs/tmp/_mc4/_gpu_queue_state.json` | `15f838eeaa994b4664f711ce275d57f28b11247e9ed74f2a84df2846f81edb23` |

## 本轮已知范围的提醒
- 框架 v1.6 / 预注册 / CoT v2 文档只作为待核对象，不先当权威。
- 在途训练只作 pilot；结果未落盘前不作任何能力/提升结论。
- 下一步 S1 只做旧主张清点与证据图谱，不改运行中作业。
