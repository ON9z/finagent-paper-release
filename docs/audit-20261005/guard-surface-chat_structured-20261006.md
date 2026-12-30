# A131 守卫的**作用面**必须跟着真实迁移走 —— `chat_structured(` 扩面（2026-10-06）

## 触发因（⛔ 不是预防性加词）

A129 第 1 步把 `src/agent/announcement_parser.py::parse_pending` 的
`llm.chat(..., json_mode=True)` 迁到了 `llm.chat_structured(..., schema=..., task=...)`。

而 `tests/test_llm_chat_call_sites_pass_task.py`（账本 `A131` 的源码级守卫）当时的普查面是：

```python
CHAT_METHODS = ("chat", "chat_with_tools")
```

⇒ ⚠ **迁移后那一处会从普查里静默消失** —— 守卫仍全绿，而它守护的那一类
（「每个 LLM 调用点必须带 `task=`」）已经**少覆盖了一个真实调用点**。
这正是它自己 docstring 里逐字警告的那条病：
「⛔ 只守 `.chat(` = 把看得见的缺口换成看不见的那个」。

## 改动（三处）

| # | 位置 | 改成 |
|---|---|---|
| ① | `CHAT_METHODS` | `("chat", "chat_with_tools", "chat_structured")` |
| ② | docstring「为什么连 `chat_with_tools(` 一起守」 | 扩成三个入口 + 写明**触发因**是真实迁移 |
| ③ | 新增 `test_guard_covers_the_third_entry_point_chat_structured` | 双向喂靶（缺 `task=` ⇒ 红；带了 ⇒ ⛔ 不许误判） |

`MIN_SITES` 保持 **20**（⛔ 不往上顶到 26 —— 它会在一次**合法**的调用点合并里误红）。

## 实测（三件，都是当场跑的）

### ① 扩面后：+1 个调用点、0 条新增违规

```
current sites     : 25
with structured   : 26
new violations    : 0
stale ALLOW keys  : []
   CS site: src/agent/announcement_parser.py::parse_pending 275 has_task= True
```

⚠ 成分（2026-10-06 当场数的）：`chat` 23 · `chat_with_tools` 2 · `chat_structured` 1；
按目录 = `src` 23 · `evals` 1 · 仓根 2 个探针。
⭐ **同一个 26、不同分母**：`MIN_SITES` 注释里那个 2026-10-01 的 26 **不含** `chat_structured`
  ⇒ 两个 26 **⛔ 不能互相佐证**（已写进注释）。`chat+chat_with_tools` 现在是 **25**。

### ② 喂靶（准则 10）：把面**退回**改动前那一版 ⇒ 必须红

```
[green] new surface (3 methods):
   PASS test_guard_covers_the_third_entry_point_chat_structured
   PASS test_the_fixed_call_sites_really_do_pass_task
   PASS test_no_call_site_omits_task_beyond_the_allowlist
[fed HEAD-surface (2 methods):]
   FAIL(as expected) test_guard_covers_the_third_entry_point_chat_structured -> ⛔ 第三个入口没被扫到 ⇒ 扩面是空的：[]
   FAIL(as expected) test_the_fixed_call_sites_really_do_pass_task -> ⚠ 调用点被改名/搬走了 ⇒ 本测试要跟着改：src/agent/announcement_parser.py::parse_pending
   PASS(!! should be red) test_no_call_site_omits_task_beyond_the_allowlist
```

### ③ ⭐⭐ 第三行才是本文件最该记住的一句

在**窄面**下，「白名单外没有调用点缺 `task=`」这条**本体判据仍然全绿** ——
因为那个缺 `task=` 的迁移点**已经不在普查结果里了**。
⇒ ⭐ **扩面不是让守卫「更严」，是让它的本体判据重新看得见那个对象。**
⚠ 若只做①②而不做这道喂靶，我会以为「加了个词」是装饰性的 —— 而它其实是**覆盖面的修复**。

## 未做（有意，写下来）

- ⛔ **不把本测试文件加进 `.githooks/pre-commit` 的守卫清单**（明令禁止新增条目）。
  ⇒ ⚠ 所以本守卫**不在任何自动通路上** —— 它只在被显式点名跑时才会红
  （[[work-style-a-rule-not-on-a-path-is-not-a-rule]] 的现状，⛔ 不是我的解法）。
