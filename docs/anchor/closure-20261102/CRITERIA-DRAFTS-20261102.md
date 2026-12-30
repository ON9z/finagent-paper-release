# 两条失效判据的替代句（草案 · 待 team-lead 审后落账本）

> 生成 2026-11-02 01:49。⛔ 本文件不改账本、⛔ 未 append 任何格、⛔ 未 commit。
> 两条的负控都**当场跑过**，输出贴在各自的「负控」小节里。
> ⚠ **2026-11-02 01:52 更新：A118 ② 的形状已由 team-lead 裁定（双向夹逼），本文件已按裁定改写 —— 旧的那句「留给你裁」已删除，⛔ 不留第二个真相源。**

---

## 判据 1 · A131（现句指向错的表）

### 现句（坏在哪）

```
SELECT COUNT(*) FROM llm_call_log WHERE origin='production' AND task IS NULL = 0
```

`llm_call_log` 只有 **9 列**（id / date / account / llm_tier / thinking_reasoning / reasoning / recommendations_json / executed_json / created_at），**没有 origin、也没有 task** ⇒ 按字面跑必然 `no such column`。这不是「跑过了、值不对」，是**判据失效**。

### 替代句（一句可复制）

```
A131：列名唯一来源 = PRAGMA table_info(llm_calls) 的 15 列（id/ts/provider/model/ok/error_type/error_msg/prompt_chars/response_chars/finish_reason/empty_content/usage_json/task/account/origin）；llm_call_log 无 origin 与 task；判据 = 对 file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro（uri=True + PRAGMA query_only=1）跑 SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND task IS NULL，须 = 0（2026-11-02 01:41 实测 59）；负控 = 把表名换回旧句的 llm_call_log 原样跑一次，必须报 no such column: origin，否则说明负控没生效。
```

### 这条判据在什么输入下会为假

**任一行 `origin='production'` 且 `task IS NULL` ⇒ 红。** 今天实测 **59 行** ⇒ **现在就是红的**（判据不是恒真：它今天红着）。

### 负控（必须红的那条，真跑了）

```
sqlite3: SELECT COUNT(*) FROM llm_call_log WHERE origin='production' AND task IS NULL
→ OperationalError: no such column: origin        ✓ 旧句坏在表名
第二通道: SELECT COUNT(*) FROM llm_call_log WHERE task IS NULL
→ OperationalError: no such column: task          ✓ 换掉 origin 也还是坏，不是只错一列
```

---

## 判据 2 · A118（现句依赖两个已被重写掉的 hash）

### 现句（坏在哪）

```
① git log -1 --format=%s -S"这个说法" -- src/analysis/chase_filters.py ⇒ 应打印 530ca03 …
② git log -1 --format=%s -- backfill_money_standalone.py ⇒ 应打印 651f7c8 …
③ 那 12 个 id 与 textonly-fixes.json 的 id 集合做包含判定 ⇒ 应 12/12 命中
```

`530ca03` 与 `651f7c8` 实测都是 **`fatal: Not a valid object name`**（对象不在本仓）—— 历史被重写过，**hash 不是身份**。①② 按字面跑必然红，且红的原因不是「事实不成立」。

### 替代句（一句可复制 · ⛔ 不含任何 hash）

```
A118：三条判据全部内容锚定、⛔ 不含任何 hash；① 跑 git -C <repo> log -1 --format=%s -S"这个说法" -- src/analysis/chase_filters.py，其 %s 须逐字等于「#37 收口：把一句「回测叙述」接上出处（只加注释，AST 证明行为未变）」；② 两腿双向夹逼，两腿都成立才算过：(a) 存在性 —— git -C <repo> log --format=%s -- backfill_money_standalone.py 的标题集合里须存在逐字等于「W3 订正 backfill_money_standalone.py 文件头那句错的调度声明 (零行为变更, AST 已证明)」的一条；(b) HEAD 内容锚 —— git -C <repo> show HEAD:backfill_money_standalone.py 须含「本脚本**没有每日 08:30 的调度**」这一串（逐字，含那对星号，命中数须 ≥1）；③ N5、18、19、27、29、40、60、113、160、K1、K2、W7 这 12 个 id 须 12/12 落在 docs/openitems-triage-20260926/textonly-fixes.json 的 id 集合里；负控 = 把 ① 或 ②(a) 任一期望标题改一个字再比对必须红，且 ②(b) 在 HEAD 之前的三个版本上必须 hit=0。
```

> `%h` **不作判据**：要记 hash 就现场取（`--format=%h %s`）并注明「仅记录、可被重写」；判据只断言 `%s` 部分。

### 这条判据在什么输入下会为假

三条各有明确的红输入：

1. 有人又改了 `src/analysis/chase_filters.py` 里那句「这个说法」⇒ pickaxe 命中**另一个** commit ⇒ 标题不等 ⇒ 红。
2. **②(a)**：那 4 条提交的标题集合里丢了这一条（例如历史再次重写）⇒ 红。**②(b)**：HEAD 版 `backfill_money_standalone.py` 里「本脚本**没有每日 08:30 的调度**」被改掉或删掉 ⇒ 命中 0 ⇒ 红。
3. `textonly-fixes.json` 的 id 集合里丢掉这 12 个中的任一个 ⇒ ③ 不满 12/12 ⇒ 红。

### 为什么 ② 必须是两腿（team-lead 2026-11-02 01:52 裁定）

| 单腿形状 | 假红方向 | 假绿方向 |
|---|---|---|
| 只写「最后一次提交」 | 文件被**正常改动**（事实仍成立）⇒ 判据红 ⇒ 红的原因不是事实为假，退化成噪声 | — |
| 只写「存在性（集合包含）」 | — | 有人把那段头注释**改回去** ⇒ 标题仍存在，事实已假 ⇒ 判据仍绿 |
| **两腿并用（本草案采用）** | (b) 不随无关提交变 ⇒ 挡住假红 | (a) 要求标题存在、(b) 要求 HEAD 内容仍在 ⇒ 挡住假绿 |

### ②(b) 的负控读数（4 个提交逐个跑，⚠ 我复算过，与 team-lead 逐位相同）

| 提交 | `git show <c>:backfill_money_standalone.py` 里内容锚命中数 |
|---|---:|
| `65ca0580`（HEAD，订正后） | **1** |
| `47f82bf9` | 0 |
| `3f1a328c` | 0 |
| `4686b760` | 0 |

⇒ 这个内容锚在订正前的三个版本上**确实红**，不是恒真。⚠ `%h` 只用于本表的记录，**不进判据句**。

### 负控（必须红的那条，真跑了）

```
① 现场取:%s = '#37 收口：把一句「回测叙述」接上出处（只加注释，AST 证明行为未变）'
   改一个字（收口→收囗）后:相等 = False            ✓ 判据会红
② 现场取:%s = 'W3 订正 backfill_money_standalone.py 文件头那句错的调度声明 (零行为变更, AST 已证明)'
③ 12 个 id 落在 textonly-fixes.json（29 条）里:12/12，缺 []   ✓
```

---

## 两条的共同性质

| 项 | A131 | A118 |
|---|---|---|
| 判据的锚 | **schema**（列名来自 `PRAGMA table_info`，不是记忆） | **内容**（commit 标题 + id 集合，不是 hash） |
| 红输入答得出吗 | 答得出（任一行 untagged） | 答得出（三条各自） |
| 恒真吗 | ⛔ 不是，今天红（59≠0） | ⛔ 不是，负控已证会红 |
| 负控跑过吗 | 跑了（两种表名/列名都报错） | 跑了（改一字 ⇒ False） |

## 我建议你落账本时注意的两点

1. **A131 的 59 不是「缺口没修」，是判据本来就没被满足**。落句时请把「实测 59」写成**读数**，⛔ 别写成「已修到 0」。
2. **A118 的 ② 已按你的裁定改成两腿**（存在性 + HEAD 内容锚），不再有「最后一次提交」那一版；旧句已从本文件删除，⛔ 不做保留 —— 保留两份形状相同的判据就是两个真相源。
