# `A3` 步骤 2 —— `finance_pit*` 生产落地（2026-10-06）

> ⚠ 本文件只记**跑过的量**与**可复跑的判据**；⛔ 不替用户裁任何事。
> 目标库：`<EXCLUDED_DATA_ROOT>/database/market_data.db`。动作面：**只建新对象 + 灌数**。

---

## 0. 授权出处（本条此前挂了很久，卡的就是这个）

用户 2026-10-06 逐字：**「允许对 `<EXCLUDED_DATA_ROOT>/database/market_data.db` 新建
`finance_pit*` 三张表并灌 759,976 行。」**

⭐ 这**逐字命中**了账本本行格内自己写的解除条件
（`docs/audit-20261006/OPEN-111-TERMINAL-STATE-20261006.md` §4.1 引）：
「**只有用户自己的消息点名了这个生产库与这次具体改动**才会放行」
⇒ ✅ 生产库名 ✅ 具体改动（新建三张表）✅ 行数（759,976）三样齐。

⛔ 本条**未**做的事（格内逐字排除）：「**步骤 3（重跑基本面因子）不在本包内**」
—— 格内逐字「步骤 3 在 PIT 对齐成立之前⛔ 不开工」。**本笔⛔ 一个因子都没跑。**

---

## 1. 前置（写之前的只读测量）

**① 空跑（`--dry-run`，⛔ 不写）** —— 写下之前那一版：

```
暂存库：172 个 (表, as-of) · 759976 行 · coverage 172 行
生产库现有相关对象（应为空）：（无）
[dry-run] 将执行：CREATE 三个对象 + 按 172 块灌 759976 行。
rc=0
```

**② 生产库对象基线**（`logs/tmp/_s1/prod_object_inventory.py`，`mode=ro` 只读）：

```
对象总数 = 223    按类型 = {'index': 109, 'table': 111, 'view': 3}
finance_pit* = （无）
指纹 sha256 = c686214186e1a002
```

⭐ 基线**在第一次写之前**拍（准则 32：量到的那一份必须就是比对的那一份）。

---

## 2. 落地（`scripts/finance_pit_land_prod.py --apply`）

```
回滚脚本：logs/tmp/rollback_finance_pit_20261006-213602.sql
  finance_pit 列（两侧一致）：11 个
  finance_pit_coverage 列（两侧一致）：11 个
  ... 172/172 块  759976/759976 行
```

⭐ 形状（该脚本自己 docstring 声明的三条）：
① 只 `CREATE` 三个**不存在**的对象（⛔ 不碰既有表/列/行）⇒ 回滚 = 三条 `DROP`，完整无损；
② 按 `(table_name, as_of)` **逐块提交**（172 笔）—— 生产库是 WAL 且有活守护进程在写，
   一次巨型事务会把写锁持到分钟级（本仓：`commit()` 的位置 = 写锁持有时长）；
③ 显式列名 + **两侧列序断言**（⛔ 不用 `SELECT *` 配位置解包 —— 本仓记过的实伤形状）。

---

## 3. ⚠ 验收段曾报错 —— 已定位为**验收代码的错**（⛔ 不是数据的错）

第一次 `--apply`：**数据全部灌完（759,976 行）之后**，验收段抛出

```
sqlite3.OperationalError: row value misused     （scripts/finance_pit_land_prod.py:148）
```

**根因（机制，非现象）**：原写法把列清单拼成 **row-value** `(a,b,c,d,e)` 再当
**复合 SELECT（`EXCEPT`）的结果列** —— SQLite 的 row-value 只许出现在**比较**里。

⭐ **判「是数据错还是代码错」的判据**：该异常是**纯 SQL 语义错误**，与任何一行数据无关
⇒ 换一条**独立通路**复核（⛔ 不复用那段坏 SQL）：

| 检查 | 读数 |
|---|---|
| `finance_pit` 行数（生产 / 暂存） | 759,976 / 759,976 |
| 不同 `(表, as_of)` 组数 | 172 |
| 双向 `EXCEPT`（独立重写） | 仅暂存有 **0** · 仅生产有 **0** |
| 逐 `(表,as-of)` `count(*)` + `sum(length(payload_json))` | **全等** |
| `finance_pit_coverage` | 172 / 172 |

**修法**：列清单去掉括号（`table_name, as_of, code, ingest_seq, payload_hash`）。

**喂靶（准则 10 —— 证明修好后的验收真会红）**：构造**已知会失配**的输入喂给**真的那份脚本**
（⛔ 不是抄一份它的判断；`--stage`/`--prod` 指向临时库，⛔ 全程不碰生产库）：
临时 prod **预置**一行 stage 没有的行 ⇒ 验收应报 `仅生产有=1` 且 rc=1。实测：

```
双向 EXCEPT：仅暂存有=0  仅生产有=1   （两者都必须 0）
逐 (表,as-of) 计数+长度是否全等：⛔ 否
⛔ 对账不通过 —— 按回滚脚本撤销
rc = 1
```

**修好后重跑真库**（`--apply --allow-partial`，主键 `INSERT OR REPLACE` ⇒ 幂等）：

```
── 验收 ──
  双向 EXCEPT：仅暂存有=0  仅生产有=0
  逐 (表,as-of) 计数+长度是否全等：是
  coverage 行数：暂存=172 生产=172 ✓
✅ 落地完成且双向对账通过      rc=0
```

---

## 4. 写完之后的独立核对

**① 对象清单**（换通路复核：⛔ 不用「按名字前缀」那种被自己索引骗过的口径）：

```
对象总数 = 229     新增相关对象 = 6
    index idx_finance_pit_code_asof               -> tbl_name = finance_pit
    index sqlite_autoindex_finance_pit_1          -> tbl_name = finance_pit
    index sqlite_autoindex_finance_pit_coverage_1 -> tbl_name = finance_pit_coverage
    table finance_pit                             -> tbl_name = finance_pit
    table finance_pit_coverage                    -> tbl_name = finance_pit_coverage
    view  v_finance_pit_asof_latest               -> tbl_name = v_finance_pit_asof_latest
既有对象数 = 223   既有指纹 = c686214186e1a002  （基线 c686214186e1a002）
```

⭐ **既有 223 个对象逐字节不变** ⇒ 「只增不改」被实测钉住，⛔ 不是推断。

⚠ **一处我自己的量具错**（如实记）：第一版清单脚本按**对象名**前缀判「是不是 pit 的」，
而 `INDEX_DDL` 建的索引名是 `idx_finance_pit_*` **不以 `finance_pit` 开头**
⇒ 被算进「非-pit」⇒ 打印出「既有对象集合变了」这条**假红**。
真判据是看 **`tbl_name`**（索引的 `tbl_name` 才是它所属的表）。改口径后 = 基线不变。
—— 这正是本仓那条「**判据的口径 与 服务对象的域，是同一套吗**」。

**② 上游只读报告**（该脚本 docstring 自己指定的验收件）：
`finance_pit_ingest.py --report --db <prod>`，rc=0：

```
表级：balance 195123 · cash_flow 187422 · income 190009 · indicator 187422
      ⇒ 合计 759,976 行 · 4 表 × 43 as_of = 172 组
覆盖：4 表各 as_of=43 · 非ok=0 · 显式缺失合计=0
⭐ PIT 不变式：pubDate > as_of 的行数 = 0   （应为 0 ⇒ 服务侧无未来回退）
```

---

## 5. 回滚（已落一份**进库的**权威副本）

`docs/audit-20261006/rollback-finance-pit-20261006.sql`（⚠ 移植脚本自己写在 `logs/tmp/` 的
那几份是 gitignored ⇒ ⛔ 不当唯一副本）。三条 `DROP`，只删本次新建的三个对象。

---

## 6. ⛔ 本笔**未做**（⛔ 不当已做）

- **步骤 3**（重跑 `ps_ttm`/`pcf_ncf` 等基本面因子）—— 格内逐字排除，且「接法本身就是待裁的形状」。
- ⛔ 未动既有 223 个对象中的任何一个；⛔ 未 `ALTER`/`UPDATE`/`DELETE` 任何既有行。
- ⛔ 未改 `slices.json`、未改权限、未改 schema。

---

## 7. 内容级验收（2026-10-06 夜补 · ⛔ 只读）

⚠ **动机**：§4 的核对**数的是行数 + 一条 PIT 不变式**。而本仓教训逐字写着
「**冒烟测必须验【值】不验行数**」—— 行数对而内容错的东西（例：某一列整体是 NULL，
而 SQLite 的 PRIMARY KEY **允许 NULL** ⇒ 插入不报错 ⇒ **对行数完全隐形**）只有取行看值才抓得到。
外部复核（`docs/audit-20261006/deepseek-s1-outcome-20261006.md` §5）也把
「生产库只校验行数」列为结构性假绿之一 ⇒ ⭐ 本笔补上**内容级**验收。

**判据件**：`scripts/verify_finance_pit_prod.py`（只读；⛔ 不写、⛔ 不建 WAL、⛔ 不开事务）⇒ **rc = 0**：

```
finance_pit 总行数 = 759976
    balance   195123 ／ cash_flow 187422 ／ income 190009 ／ indicator 187422   （各 43 个 as_of）
✓ 全表流式扫描 759976 行 == COUNT(*)                  （分母没有塌）
✓ payload_hash 与 sha256(payload_json) 对得上（不符 0 行）      ← 本笔新增
✓ payload_json 全部可 json.loads（失败 0 行）                    ← 本笔新增
✓ code 无空/空白（0 行）· payload_json 无空（0 行）
✓ PIT 不变式：pubDate > as_of 的行数 == 0
    ⚠ 只报数（⛔ 不预设「必须非空」）：pubDate 空 = 0 · statDate 空 = 0
finance_pit_coverage：172 行 / 4 表 / 43 as_of · status 全为 ok（非 ok = 0）
    Σexpected = Σpresent = 759976 · Σmissing = 0 · Σdup_codes = 0
```

⚠ **一处照实（⛔ 不当缺陷）**：`balance` 的 `COUNT(DISTINCT code) = 5522`，另三表 = **5521**，差 1。
⛔ 本笔**未查**这 1 个 code 是哪一只、以及它合不合理 ⇒ ⛔ 既不说「有缺陷」，也⛔ 不说「没问题」
（判「是不是」要另换一条通路，本笔没有）。

**复跑**：`python -X utf8 scripts/verify_finance_pit_prod.py`
