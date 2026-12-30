# A129（结构化输出下沉/信封化）—— **完成证据 + 决定 + 停止条件**（2026-10-06）

> 本文件按**顾问 2026-10-06 Q5 逐字给的完成定义**收口。⛔ 不是「本地通过金色集」。

顾问 Q5 逐字：

> A129 完成 = `chat_structured` 的信封/能力探测/降级/本地校验/重试机制落地，
> 并有一条可复跑证据证明：deepseek 对 `json_schema` 返回 400 时自动降级到 `json_object`、
> 本地校验失败时写生产库路径拒绝写；同时把"当前不切本地写库"这个决定、实测依据和复审触发条件落盘。

---

## 1. 落地的机制（**已接线到生产写库路径**，非旁路）

| 文件 | 内容 |
|---|---|
| `src/agent/llm_client.py` | `validate_structured()` / `normalize_structured()` / `schema_hash()` / `_SCHEMA_CAPABILITY_SEED` / `chat_structured()`（信封 + 能力探测 + 降级 + 本地校验 + 仅对 schema 类失败重试一次） |
| `src/agent/announcement_parser.py` | 写库调用点从 `llm.chat(...)` + `d.get(...)` 迁到 `chat_structured(...)` + `normalize_structured(...)`；校验不过 ⇒ **拒绝写** + 落死信 |
| `tests/test_structured_validator.py` | 校验器契约（accept 不许拒 / reject 不许放，双向 + 下界 + 喂靶） |
| `tests/test_announcement_parser_contract_gate.py` | 写库路径契约（坏信封 ⇒ **三个标注列全 NULL** + 行留在重跑集 + 死信落盘） |

---

## 2. 证据 A —— **400 ⇒ 自动降级**（可复跑）

命令（⭐ 两段**独立**测量：①是**提供方自己**的回答，②才是本仓的信封）：

```
python -X utf8 scripts/_a129_schema_degrade_evidence.py     # rc=0
```

原始输出：`logs/tmp/llm_shadow/_evidence_20261006/degrade.txt`（`logs/` 已被 gitignore ⇒ 不进提交）

```
provider=deepseek  model=deepseek-flash  capability_seed=unsupported

① 裸请求：response_format = json_schema（⛔ 不经本仓任何代码）
   HTTP status : 400
   body        : {"error":{"message":"This response_format type is unavailable now
                 (request_id: 9a42b6c6-...)" ,"type":"invalid_request_error",...}}
   含 response_format 且含 unavailable/unsupported/not support : True

② 生产路径：chat_structured（与 announcement_parser 同一个 schema/提示词）
   信封（⛔ 略去 raw）:
   { "parsed": {"summary": "股东拟15个交易日后3个月内集中竞价减持不超2%股份，不涉及控制权变更",
                "importance": 3, "sentiment": "利空"},
     "ok": true, "schema_valid": true, "errors": [],
     "degraded": true,
     "provider": "deepseek", "model": "deepseek-flash",
     "requested_mode": "json_schema", "actual_mode": "json_object",
     "capability": "unsupported", "attempts": 1,
     "schema_hash": "83c7af821ab5b039", "trace_id": "d5ca4a50b377" }
   六条断言全 PASS；结论：✅ 一致 —— 400 ⇒ 自动降级到 json_object，且内容合规
```

⭐ `requested_mode=json_schema` 而 `actual_mode=json_object` 且 `degraded=true`
= **信封如实报告了降级**，⛔ 不是「悄悄降级还说自己拿到了 schema」。

---

## 3. 证据 B —— **本地校验失败 ⇒ 写库路径拒绝写**（可复跑）

命令 + 结果：

```
python -X utf8 -m pytest tests/test_announcement_parser_contract_gate.py \
                         tests/test_structured_validator.py -q
                                            25 passed
```

钉住的关键三条（逐条对应顾问 Q2 的处方）：

| 断言 | 钉的是什么 |
|---|---|
| `test_bad_payload_writes_no_label_column`（9 个坏样本 × 3 列） | 坏信封 ⇒ `summary`/`importance`/`sentiment_ai` **三列全 NULL**，且**返回 0（⛔ 不计成功）** |
| `test_second_run_repicks_and_writes_the_row` | **自愈**：坏应答不写 ⇒ **下一轮同一行被重选**并写成功 ⇒ ⛔ 不新增任何状态 |
| `test_rejected_raw_lands_in_deadletter` | 拒绝写时 **raw + errors + trace_id 落盘**（⛔ 静默只是换了个地方） |

⭐ 另有**变异喂靶**（准则 10），把 HEAD 的已知坏版喂进同一套测试：
**12 failed / 5 passed**（原始输出 `docs/audit-20261005/feedgate-announcement-parser-20261006.md`）
⇒ 证明这批断言**真的**能抓到那个缺陷，⛔ 不是「跑过了」。

---

## 4. ⭐ 决定：**当前不把任何调用点切到本地**

**依据（一手实测，2026-10-05 探针 `logs/tmp/llm_shadow/_probe0/`；⚠ 下面的数是 2026-10-06
从 `result.json` 的**逐行** `expect` vs `importance` **当场重算的**，⛔ 不是读聚合分布转述）**：

```
L-schema  n=24 exact_match=18 mismatch=6   # 全部落在 case 3(减持) 与 case 6(监管函)，各 3 次重复
L-object  n=24 exact_match=18 mismatch=6   # 同上，逐条一致
C-object  n=24 exact_match=23 mismatch=1   # 唯一那笔 = case 6(监管函) 期望 3 得 4（+1）
```

- 结构合格率：三种配置 **24/24**（⇒ 结构率**没有信息量**，⛔ 不能拿它当成功指标）；
- 语义**精确命中**：云端 **23/24**，本地 **18/24**（⚠ **云也不是满分** —— 唯一那笔是 `监管函`
  判成 4、期望 3，方向 +1）；
- 且本地那 6 笔miss是**稳定的系统性偏置**：`减持计划` 与 `监管函` 两类（期望 importance 3）
  在**全部 3 次重复**里都被压到 **1**（期望 3 ⇒ 得 1，方向 −2，两类同向）
  —— ⚠ 这是 **schema 修不了**的那一类（schema 只管形状、不管锚点）。
- ⭐ 对照才说明问题：**同一个 `监管函` 案**，云只偏 `+1`（3→4），本地偏 `−2`（3→1）
  ⇒ 本地不是「随机差一点」，是**有方向的塌缩**。

复跑上面那段统计（⚠ 读 `result.json` 的**逐行** `expect`/`raw`，⛔ 不读聚合 `imp_dist`）：

```bash
python -X utf8 -c "import json;d=json.load(open('logs/tmp/llm_shadow/_probe0/result.json',encoding='utf-8'));\
[print(c, sum(1 for r in d[c]['rows'] if json.loads(r['raw']).get('importance')==r['expect']), '/', len(d[c]['rows'])) \
 for c in ('L-schema','L-object','C-object')]"
```

**三条独立依据同向**（⛔ 不是单一来源）：

1. 上述实测（本地语义掉、且掉得有方向）；
2. 顾问 Q2 逐字：写库路径允许 `degraded` 写 = 「只是把『静默写坏』从 `.get()` 换成『打标写坏』。
   打标救不了坏数据」⇒ 选 (a) 拒绝写；
3. ⭐ **模块自己的规矩**：`src/agent/announcement_parser.py` 文件头逐字 ——
   「格式辅助 = 本地 `qwen2.5-3b-instruct` —— L2 实测『格式类胜任、语义类掉』⇒ **本模块不用它**」
   ⇒ 本模块**按设计**就不该下沉（[[work-style-read-artifact-own-rules]]）。

**复审触发条件**（答不出这个，这条决定就永远关不掉 —— 准则 30）：

- 触发器 ①：本地语义偏置被**有界实验**修好（顾问 Q3 的 V1/V3 提示词变体：
  holdout 上 `mean importance >= 2.7` 且 `>=80%` 样本 `>=3`，且控制案漂移 `<=0.5`）；
- 触发器 ②：出现一个**非写库**路径（shadow / 预标注 / 草稿）确实需要本地 ⇒ 那时做 Q4 的分歧清单；
- 触发器 ③：deepseek 侧对 `json_schema` **转为支持** ⇒ `capability` seed 转 `supported`
  （`test_capability_seed_matches_measured_reality` 会红，正是提醒去改 seed 的信号）。

---

## 5. ⛔ 停止条件（⛔ 不给 `done_when`）

本项是**机制建设**类，按本仓规矩只写 `stop_when`：

```
stop_when  any of:
  (a) §2 与 §3 两条证据可复跑且一致        ✅ 已满足（本文档）
  (b) §4 的决定 + 依据 + 复审触发器已落盘   ✅ 已满足（本文档）
  (c) 出现 §4 的三个触发器之一             ⇒ 重开，⛔ 不是"继续做"
```

---

## 6. ⛔ 明确**不做**的（写下来，⛔ 别让下一个人重开）

- **Q4 的 shadow double-run 脚本（`scripts/llm_shadow_diff.py`）**：⛔ **本轮不建**。
  依据顾问 Q3 逐字：「如果本地不下沉生产写库，只为 A129 机制落地：
  **不值得把修 prompt 作为完成条件**…… 没这个计划就 park」。
  shadow 的**唯一用途**是「判断本地能不能用于**非写库**路径」——
  而当前**没有任何非写库路径**在用本地 ⇒ ⛔ 建它就是**机制自我服务**（准则 26）。
  ⇒ ⚠ 触发器 ② 一旦成立，本文档 + `deepseek-a129-v2-shape-20261006.md` Q4
  已给出**完整的字段/聚合/判定规则** ⇒ 那时照着建即可，⛔ 不需要现在先建。
- **切任何调用点到本地**：见 §4。
- **把 `announcement_parser` 的闸门 schema 加 `additionalProperties: False`**：顾问 Q2 逐字禁止
  （云走 `json_object`，多吐键是正常的 ⇒ 判失败＝误拒真应答＝停机）。
