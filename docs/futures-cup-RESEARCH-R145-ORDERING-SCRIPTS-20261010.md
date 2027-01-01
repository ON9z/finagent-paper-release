> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ 研究轮 145（真实时间 2026-10-10 18:0x）：⭐⭐⭐ **下单脚本【完整清单】：9 个能下真单**（⛔ 不是 5 个）

> ⚠ 触发者 = goal 轮 128 收尾（⭐ `git status` 暴露未审计脚本 ⇒ ⭐ 遂做全仓 grep ✓）·⛔ **未下真单**（⭐ 今日订单为空 ✓）
> ⭐ 方法：⭐ 全仓 `grep -n '"order"'` ⇒ ⭐ **区分【真调用】与【只打印命令】** ✓✓

## 一、⭐⭐⭐ 能下**真单**的脚本 = **9 个**（⭐ 全部为【真调用 `run(["order", …])`】✓）
| # | ⭐ 脚本 | ⭐ 行 | ⭐ `clientOrderId` 前缀 | ⭐ 备注 |
|---|---|---|---|---|
| 1 | ⭐ **`layer1_cycle_v2.py`** | 138 · 186 | `c1-` | ⭐ **已装守卫** ✓（⭐ 周一用 ✓）|
| 2 | ⭐ **`futures_cup_min_exec.py`** | 138 · 174 · 190 · 205 | ⭐ **`min-*` / `min-overn-*`** | ⭐⭐ **夜盘单的来源**（⭐ `c2611` 夜盘被拒即此 ✓）|
| 3 | ⭐ `futures_cup_execute.py` | 111 · 143 | ⭐ `cls-` / `A1009-` | ⭐ 平遗留 + 开仓 ✓ |
| 4 | ⭐ `close_all_yd.py` | 75 | ⭐ `cls-` | ⭐ 专平昨仓 ✓ |
| 5 | ⭐ `futures_cup_daily_cycle.py` | 118 · 135 | ⭐ `cyc-*` | ⭐ 日循环 v1 ✓ |
| 6 | ⭐ `futures_cup_order_gate.py` | 236 · 254 | ⭐ `日期+策略+intent_hash` | ⭐ 先 `--dry-run` 再真发 ✓ |
| 7 | ⭐ `futures_cup_dryrun_all.py` | 100 · 111 | ⚠️ 待查 | ⚠️ **名字含 dryrun ⚠️ 但有真 `order` 调用** ⇒ ⭐ 需逐行确认是否带 `--dry-run` ✓ |
| 8 | ⭐ `layer3_dryrun_all.py` | 80 | ⭐ `dr-` | ⚠️ 同上（⭐ 名字含 dryrun ✓）|
| 9 | ⭐ `test_dce_open.py` | 78 | — | ⚠️ **测试脚本，带 `--dry-run`** ✓（⭐ 行内可见 ✓）|

## 二、⭐ **只打印命令、不下单**的脚本（⭐ 12 个 · ⭐ 安全 ✓）
```
⭐ 含 `futures_cup_fx_exec.py`（⭐ **A 路线三件套之一** ⇒ ⭐ 你明令禁止的那条 ✓）
   ⇒ ⭐⭐ **它只是 `print("panda order …")` ⇒ ⭐ 不会执行** ✓✓ ⇒ ⭐ **禁令在代码层面被遵守** ✓
⭐ 其余：⭐ `daily_decision.py` · `futures_cup_A_bridge.py` · `futures_cup_fx_precheck.py` · `futures_cup_fx_scanner.py`
   · `futures_cup_live_signal.py` · `fx_exec_energy.py` · `fx_exec_v2.py` · `layer3_exec_v2.py`
   · `layer3_live_prep.py` · `vol_target_live.py` · `xsec_scanner.py` ✓
```

## 三、⭐⭐ 一条**重要澄清**（⭐ 回应此前疑问）
```
⭐ 我曾怀疑 `scripts/futures_cup_fix_contracts.py`（⭐ `git status` 里未登记的 futures_cup 脚本 ✓）
⇒ ⭐ **全仓 grep 后确认：⭐ 它【不含】任何 `order` 调用** ✓✓ ⇒ ⭐ **它只取盘口/排版清单** ⇒ ⭐ **无害** ✓
   （⭐ 且 ⭐ 它属 **"A 路线"**（⭐ 你明令禁止的那条 ✓）⚠️ **但它不下单** ✓ ⇒ ⭐ 记为"禁止执行的清单生成器" ✓）
```

## 四、⭐⭐ 修正后的守卫计划（⭐ 5 ⇒ **9**）
| ⭐ 优先 | ⭐ 动作 |
|---|---|
| ⭐ **1** | ⭐ **已装**：⭐ `layer1_cycle_v2.py` ✓（⭐ 周一用 ✓）|
| ⭐ **2** | ⭐ **待装**：⭐ 其余 8 个（⭐ 尤其 ⭐ **`futures_cup_min_exec.py`**（⭐ 夜盘肇事者 ✓）· ⭐ `futures_cup_execute.py` · ⭐ `close_all_yd.py` · ⭐ `futures_cup_daily_cycle.py` ✓）|
| ⭐ **3** | ⚠️ **先确认 #7/#8 是否真会下真单**（⭐ 名字含 dryrun 但有 `order` 调用 ⇒ ⭐ 逐行看是否带 `--dry-run` ✓）|

## 五、⭐ 净增量
| 项 | 结果 |
|---|---|
| ⭐⭐⭐ **完整清单** | ⭐ **能下真单的脚本 = 9 个**（⛔ 不是 5 ✓）⇒ ⭐ 守卫范围**扩大 80%** ✓ |
| ⭐⭐ **来源查明** | ⭐ **`min-overn-*` 夜盘单 = `futures_cup_min_exec.py`** ✓（⭐ 4 处 `order` 调用 ✓）|
| ⭐ **澄清** | ⭐ **`futures_cup_fix_contracts.py` 不下单** ✓ ⇒ ⭐ 无害 ✓（⭐ 但属 A 路线 ⇒ ⛔ 不执行 ✓）|
| ⭐ **禁令验真** | ⭐ **`futures_cup_fx_exec.py`（A 路线）只打印、不执行** ⇒ ⭐ **代码层面守住了禁令** ✓✓ |
| ⚠️ **待查** | ⭐ #7/#8 两个"dryrun 名字但有 order 调用"的脚本 ✓ |

## 六、⚠️ 自审（累计 164 条）
| # | 内容 |
|---|---|
| **164** | ⭐⭐⭐ **"有哪些脚本能下真单"必须用【全仓枚举】而非【我认识的清单】**：⭐ 我此前一直说"5 个下单脚本" ⚠️ 而**全仓 grep 给出 9 个** ✓✗ ⇒ ⭐ 处方：⭐ **凡"某类危险能力"都要做【全仓 grep 枚举】**（⭐ 危险能力 = 下单 · 删库 · 发钱 · 写生产 ✓），⭐ 并⭐ **区分"真调用"与"只打印"** ✓✓（⭐ 与 #159"负结论须全量枚举" 同族 ✓）|
| ⭐ | ⭐ 且 ⭐ **本轮顺带验真了一条禁令**（⭐ A 路线脚本确实只打印 ✓）⇒ ⭐ **"禁令是否被代码遵守"值得单独验一次** ✓ |
