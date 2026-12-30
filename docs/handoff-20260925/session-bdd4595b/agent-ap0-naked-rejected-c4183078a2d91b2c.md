# 分片报告：p0-naked-rejected

> 队：session-bdd4595b
> 描述：P0-7 naked rejected status writer
> 分身文件：`agent-ap0-naked-rejected-c4183078a2d91b2c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

P0-7 调查完成，已回报 team-lead。

## 核心结论

**P0-7 描述的现象当前不成立，但代码缺口是真的。**

`set_status` 的裸值闸门在 09-17 就修好了（`factor_researcher.py:811-821` 加了 `_resolve_rejected_status` 重定向）。实库直查 `factor_hypotheses`（`market_data.db`,只读 WAL 连接）@00:50:14：

```
裸 rejected = 0    @res:A1 = 6    @res:A4 = 0    @legacy = 0    @gen:* = 11    总 17
```

真正未修的是**绕过闸门的两条 INSERT**——`factor_researcher.py:550`（`_record_failed`）和 `:598`（`_screening` 拦截）在 SQL 里硬编码字面量 `'rejected'`。`_resolve_rejected_status` 对它们完全不生效。

## 三条非显而易见的发现

1. **测试掩盖缺陷**：`tests/test_rejected_status_enum.py` 测的是纯函数 `_resolve_rejected_status`，`grep -rn "_record_failed\|_screening" tests/` **输出为空**。修了被测的那条路径，漏了没被测的两条。

2. **历史来源反证**：那 6 条历史裸值迁移后**全部落 A1**（`legacy=0`、`A4=0`、`【schema非法】/【作弊】前缀计数均=0`）⇒ 出自 CLI `--reject`（已修），而 Path B/C **至今零产出**。即这是"未爆的雷"而非"持续发作"。

3. **消费侧同源失效**：`factor_researcher.py:374` 的 `st == "rejected"` 精确匹配在枚举化后永不命中，LLM 回喂的「被否决: <原因>」标签已消失。

## 交付

- 证据文件：`C:/Users/<USER>\finagent\docs\evidence-20260919-p07.md`（含 12 行调用点表、逐行明细、未应用的 diff 草案、4 问自检、逐项置信度）
- 4 条判据全部完成；迁移判定 = **不需要**（0 条，三分 UPDATE 幂等）

## 待 team-lead 拍板（我未动手）

写入侧 P0 diff 是否批准 · L374 消费侧改法（有信息量下降风险）· 防复发守卫选只读巡检而非表级 CHECK（生产 PID 18988 正在写 11.6GB 库，ALTER 重建表风险高）。

## 两处诚实标注

- `schtasks` 在 Git Bash 下被路径改写（`无效参数 - 'D:/Git/query'`），**系统层计划任务清单未取得**，「`--propose` 未注册为计划任务」仅有仓库内证据，置信度标为低。
- 未跑 `--report` —— 其首行 `_init_db()` 会执行 `CREATE TABLE`/`ALTER`，踩红线 1，改用等价只读 SELECT。

自检：源文件 mtime 全为 09-16/09-17，主库 mtime 仍 00:40:40（早于我会话开始），未改任何生产文件。
