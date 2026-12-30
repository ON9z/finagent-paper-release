# 未收口「脱节 / 落后 / 矛盾」审计 —— 产物清单（**本目录是 tracked 的**）

> 缘起：用户 2026-09-25 两条指令（**逐字**）：
> ① 「**未收口有些存在遗留过久，没有实时更新，存在缺陷，脱节等问题，一定要结合实际，利用一切手段
>    （包括网络搜索、文献、开源社区），审计考量，综合考虑，深度思考，抉择最优。**」
> ② 「**不止脱节，还有落后，矛盾冲突，逻辑矛盾，与设计矛盾冲突等等问题（请你深度思考，还有什么严谨）**」

## ⚠ 为什么单独建这个目录（这是一条实测教训）

产物原先落在 `logs/tmp_handoff/` 与 `docs/handoff-20260925/DIGEST/`，而那两处**都被 `.gitignore` 收走**
（`git check-ignore` 实测：`logs/tmp_handoff/AUDIT-S6.json` → IGNORED；`docs/handoff-20260925/DIGEST/APPLY-G5.json` → IGNORED）。
⇒ 按本项目自己的教训：「**产出放 logs/tmp 等被 ignore 目录 = 看着已交付实则不在库里**」。
⇒ 本目录**故意建成 tracked**，作为这批产物的耐久家。

（`docs/handoff-20260925/` 那 171 个文件**保持被 ignore** 不动 —— 那里有凭据事故，理由见 `.gitignore:49-58`；
但它已做**异盘镜像**：`<EXCLUDED_DATA_ROOT>\session-archive\handoff-20260925-full\`，171 对 171。）

## 读数基线

- 账本 commit：`9db6ebb`（`git rev-parse --short HEAD` 于建目录时）
- 未收口条数：**192**（`python -X utf8 scripts/backlog_status.py` 现跑，⛔ 不写死快照）
- 分片覆盖自查：39 节 / 192 条，一条不漏不重（`logs/tmp_handoff/make_audit_shards.py` 自带断言）

## 目录内容

| 文件 | 是什么 | 谁产的 |
|---|---|---|
| `README.md` | 审计作业单全文（含 D1–D13 判据、K1–K14 保留清单、输出规格、仪器陷阱、铁律） | 队长，2026-09-25 |
| `DIGEST-BRIEF.md` | 117 份交接报告的消化规格（保留 实测/转述/未核 标记） | 队长 |
| `TRIAGE-G1..G7.md` | 7 片对 233 条的分类判决（6 类：T-闭/T-幽/T-设/…） | 7 个分片，2026-09-25 上午 |
| `APPLY-G1..G7.json` | 可机械应用的变更文件（`close`/`keep` + 命中的 K 规则 + 出处） | 7 个 apply 分片 |
| `AUDIT-S1..S8.json` | **本轮审计**的机读产出（逐条：状态格原文 / probe / probe_out / class / verdict / action） | 8 个审计分片 |
| `AUDIT-S1..S8.md` | 同上的人读版（含「建议 close / update_cell / 反向样本 / 覆盖自查」） | 同上 |

⚠ `AUDIT-S*.json` 已含 D1–D13 十三类。**S6 先回**（27/27 · stale 10 · ok 17 · unverifiable 0）。

## ⛔ 读这批产物时必须记住的三条

1. **`unverifiable` 不等于 `ok`。** 作业单硬性规定：没有 `probe` 的判定只能写 `unverifiable`。
2. **分片自报的「未核」项不是结论。** 每片 md 末尾都有「本轮明确未核 N 项」，那几句是**待办**不是判词。
3. **本轮 all-shard 结论在队长合账之前都不是定论。** 单片的 `close` 建议**尚未**过第二道（队长的 K 规则复核 +
   「只增不改节」的落地约束）。

## 尚未完成（诚实标注）

- `AUDIT-S1/S2/S3` 未回（活动挂起项 57 条那三片，正文最重）。
- 全部 8 片回齐后：队长出「哪几类病 / 各多少条 / 哪些能闭」的总账，**并只对证据硬的那批动手**。
