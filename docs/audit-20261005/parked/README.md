# parked/ —— 已做完但**未获授权**的改动（等用户点名）

> **产出者**：Agent（2026-10-05 21:2x）｜**性质**：**授权边界事故的处置**（⚠ 不是机制，⛔ 不动账本一格）

---

## 0. 一句话

⭐ 我把 `announcement_parser` 的**输出契约校验**写完、测绿、喂过靶 —— 然后在提交前读到
**我自己的一套授权记录**，四份**互相独立**地说同一件事：**这一项归用户，机制冻结面未解冻**
⇒ ⛔ **不提交**，改为**停留在此**（改动逐字存成 patch，源码已还原到 HEAD）。

⚠⚠ **这是准则 11（授权边界：这句话是人说的，还是某个 agent 说的？）的一次现场应用，
而它是在我【写完代码之后】才生效的 —— 准则 19 说「读它自己声明的规矩，要读在动手之前」，
本笔是**反例**：顺序错了，靠提交前的最后一道自查兜住。**

---

## 1. 四份记录（⚠ 每份都逐字引用，⛔ 不转述）

| # | 出处 | 逐字 |
|---|---|---|
| A | `docs/audit-20261005/consolidated-plan.md:81` | `\| U8 \| 7 \| `announcement_parser` 加判据 \| **归用户** \| 唯一出口 = 新增守卫 ⇒ B3；审计 action 已是 `keep` \|` |
| B | `docs/audit-20261005/exec53-authmap.md:84` | `\| U8 \| **无可用出口**（两出口都不可用、且非等裁） \| watch_blockers \|` |
| C | `docs/audit-20261005/authorization-ruling-20261005.md:34` | `\| 改权限 · 解冻机制冻结面 · 改 schema \| ⛔ 不覆盖 \| ⛔ **不变**（仍归人；MECH-FROZEN.md 仍在效） \|` |
| D | `docs/anchor/NOW.md`（边界行） | `⛔ 仍不解：解冻机制/权限/schema/批量关` |

⚠ **A 与 B 是同日、早于本笔的两份不同工件**（一份是 53 条判定总表，一份是授权映射的冻结快照）
⇒ 它们**不是同一段文字的两次抄写** —— A 判「归用户」，B 判「无可用出口」，落点不同、结论一致。

⭐ **判定**：`announcement_parser` 的**新增判据**落在 **B3 = 解冻机制冻结面** 里
⇒ 用户的 2026-10-05「我全部点头」**按其自己的订正只覆盖【关记录】那一维**
（`authorization-ruling-20261005.md` §3 逐字：「含关记录 = 可翻格」而「解冻机制冻结面 ⛔ 不变」）
⇒ ⛔ **本改动不在授权面内。**

⚠ **一处【我自己的】内部冲突，如实记下**：`docs/audit-20261005/LLM-AGENT-LANDING-VERDICT-20261005.md`
§5 曾以 `MECH-FROZEN.md` 解冻类 **①（人类明确指令）** 论证它已落地。⚠ 该论证**越过了 C/D 两处明确划的界**
⇒ ⭐ 已在该件内**逐字订正**（本笔不删旧文，只加订正块 —— 账本格「只增不改」的同一读法）。

---

## 2. 停的是什么（⚠ 可复跑，⛔ 不是叙述）

| 项 | 值 |
|---|---|
| 源码还原判据（**双向**） | `git hash-object src/agent/announcement_parser.py` == `git rev-parse HEAD:src/agent/announcement_parser.py` ⇒ 实测两边均 `b62bec7a676dc74262a0ec1d93f363110ec49e76` |
| 工作区 diff | `git diff --stat -- src/agent/announcement_parser.py` ⇒ **空** |
| 改动存档 | `docs/audit-20261005/parked/announcement-parser-contract-gate-20261005.patch`（304 行 / 2 个 `diff --git`） |
| 测试存档 | `docs/audit-20261005/parked/test_announcement_parser_contract_gate.py.parked`（⚠ 后缀去掉 `.py` ⇒ pytest 不收集它，套件保持干净） |
| 喂靶证据 | `docs/audit-20261005/feedgate-announcement-parser-20261005.md`（⚠ **已提交**，它是**证据**不是改动 ⇒ 留着） |

---

## 3. 恢复它需要什么（⚠ 一行命令，⛔ 不是「重新做一遍」）

```bash
git apply docs/audit-20261005/parked/announcement-parser-contract-gate-20261005.patch
mv docs/audit-20261005/parked/test_announcement_parser_contract_gate.py.parked \
   tests/test_announcement_parser_contract_gate.py
python -X utf8 -m pytest tests/test_announcement_parser_contract_gate.py -q   # 期望 13 passed
```

⚠ **前置**：用户**逐字**解除「解冻机制冻结面」这一条（⚠ `authorization-ruling-20261005.md` §3
逐字要求的是**逐字授权**，⛔ 不是「他之前说过都授权」的推论）。

---

## 4. 它的内容是什么（⚠ 一句话，供点名时判断值不值）

写者内部的两条**静默成功**出口：模型不给 `summary` 时写**空串**并计成功；`importance` 给 0
或不给时 `summary` 照写而 `importance = NULL`，**同样计成功** —— 两者都让该行**永久离开**
「标注列为 NULL ⇒ 下一轮重选」这个**既有自愈谓词**的覆盖范围。
⭐ 修法 = 校验失败即抛 ⇒ 落进**既有** `except` ⇒ 保持 NULL ⇒ **既有谓词**下一轮自动重选。
⛔ 不新增持久状态 · ⛔ 不改选行谓词 · ⛔ 不做部分写入。
⚠ **实测触发数 = 0 行**（当日只读普查）⇒ 它是**预防**，⛔ 不是修复已发生的损伤。
