# MC-4 污染与切分审计（v1.5，2026-12-16）

## 1. WorkBuddy 单窗口（用户裁定保持单窗口；不新开窗口）
- 会话：`2132847140041711616`「查询宁德时代当前股价」。
- 记录：`logs/tmp/_mc4/_wb_w2_items.jsonl`（W2：9 唯一 id，10 行含 1 行历史 no_json）、`_wb_recent_items.jsonl`（W2b：9 唯一 id）均已写 `context_dirty=1, session_id=2132847140041711616, turn_idx`；manifest `_wb_w2_items.json` / `_wb_recent_items.json` 记为单窗口探索。
- **污染依据**：同会话后续提问可看到前题答案、工具调用记录与网络搜索摘要；`data_date≤题日` 与 `pre-pub_leak=0` 只证明字段级检查，不证明上下文干净。
- **允许用途**：D2/D3 规则/工具能力矩阵（westock 可用；金融资讯搜索只返回最新/未来数据、不进 D1；智能选股/NeoData 缺鉴权；东方财富妙想禁用）；探索性分析。
- **禁止用途**：⛔ 不进 D1 训练、⛔ 不进正式盲测/主指标、⛔ 不作「WorkBuddy 老师已过 PIT 门」的 D1 结论。
- 如需把 WorkBuddy 变 D1：必须在 fresh session 重采并重新审计（用户本轮未批准新窗口）。

## 2. i问财 fast（未来泄漏）
- `_rich_teacher_out_v2.jsonl` 中 `teacher=iw, mode=fast` 47 条（成功加载 40 条）全部 `split=quarantine, split_reason=iw_fast_future_leak_banned`（split v2）；⛔ 不训不评。
- i问财 deep cot 10 条：按日期进 split 但需过 cot pipeline + 脱敏后才可能用；当前未入 D1。

## 3. Split v2（`logs/tmp/_mc4/_v2_split_manifest_v2.json`，sha `e9d6cb4644c0bf6d`）
- 规则：train `date<=2024-06-30`；dev `2024-07-01~2025-06-30`；blind `date>=2025-07-01`（含 2026）；未知日期→quarantine；显式 blind id（`blind_*`,`probe_*`,`ds_blind_*`）→blind；i问财 fast→quarantine；WorkBuddy→quarantine(context_dirty=1)。
- 结果（实测）：n=118；train 15 条/10 组；dev 3 条/2 组；blind 42 条/8 组（含 manifest 36 条 + DS 2025-07 后）；quarantine 58 条（iw_fast 40 + workbuddy 18 + …）；`bad_groups=[]`,`bad_prompt_sha=[]`；`assert_ok=true`。
- 自证：`python -X utf8 scripts/_mc4_split_manifest_v2.py --selftest` → PASS（含 unknown 日期 quarantine、iw_fast quarantine、WorkBuddy context_dirty quarantine、显式 blind、坏样本同 prompt 跨 split 必红）。
- D1 builder v2.2：未在 split manifest 的 id → `skipped_unassigned`（⛔ 不默认 train）；dry-run 实测：records_used=5（DS memo，独立 5 条）、samples=70（65 schema_dim_block + 5 weights_pair）、skipped_quarantine=40、skipped_kind=20（CoT 等未启用）、skipped_split=2、skipped_blind=4。

## 4. 盲测/探针冻结件
- `_v2_blind_prompts.jsonl` / `_v2_blind_prompts_ob.jsonl`（12 题）与 `_v2_blind_probes.jsonl`（16 题）分别在 split v2 中记为 explicit blind；与训练 id/prompt 零交集。
- 待扩样至功效要求（≥100 独立题，5 层各≥20；见 `docs/mc4-eval-preregistration-20261216.md`）。

## 5. 当前结论
- 正式训练/评测入口：⛔ 不接受 context_dirty / iw_fast / unknown-date；D1 当前只有 5 条 DS memo 的 schema 字段块 ⇒ 只能 smoke（train4），不能声称变强。
