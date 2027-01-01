> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ 期货线 · 【急停卡】（⭐ 2026-10-14 09:1x 立 ✗）

> ⭐ 用途 ✗：⭐ 真单时若 ⭐ **引擎挂住 ／ ⭐ 看门狗疑似误动 ／ ⭐ 仓位卡住** ✗ ⇒ ⭐ 照本卡**按顺序**做 ✓
> ⚠️ ⭐ 原则 ✗：⭐ **先停自动的、再手动拉平、最后确认** ✗ ｜ ⭐ ⛔ **绝不反手、⛔ 绝不加仓** ✓

## ⭐ 一条命令（⭐ 首选 ✗）

```
⭐ `python -u -X utf8 logs/tmp/_fcup_flatten.py --symbol ag2612 --go` ✗
   ⭐ 它按序做 ✗：⭐ ① 杀所有 `_fcup_watchdog` 进程 ✗ ② ⭐ `close-all --symbol` ✗
                  ⭐ ③ ⭐ 轮询 `account.margin` 直到 0 ✗ ④ ⭐ 复核活动委托 = 0 ✗ ⑤ ⭐ 打总判决 ✓
   ⭐ 先干跑看计划 ✗（⭐ 去掉 `--go` ✗）
```

## ⭐ 手工分步（⭐ 若上面那条不可用 ✗）

```
⭐ ⓪ ⭐ **先停【还没到点】的定时器** ✗（⭐ 2026-10-14 补 ✗ —— ⭐ 否则它到点会**自己开仓** ✗）✗：
      ⭐ `python -X utf8 logs/tmp/_fcup_kill_main_by_tag.py --tag t8day` ✗（⭐ 日盘 ✗）或 ⭐ `--tag t7`（⭐ 夜间 ✗）
      ⚠️ ⭐ 必须**显式给 tag** ✗ ⇒ ⭐ 该工具默认**只列不杀** ✗、⭐ 且**命中多于一组就拒绝** ✗
         ⇒⭐⭐ ⭐ 即 ⭐ **⛔ 不可能误杀另一只** ✓ ｜ ⭐ 先**不带 tag** 跑一次 ⇒ ⭐ 看清单 ✓
⭐ ① ⭐ **杀看门狗** ✗（⭐ 必须先做 ✗ —— 否则它会与平仓"抢" ✗）✗：
      ⭐ `Get-CimInstance Win32_Process | Where-Object { $_.Name -like '*python*' -and $_.CommandLine -like '*_fcup_watchdog*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }` ✗
      ⚠️ ⭐ 数进程/杀进程**必须带 `Name` 过滤** ✗ ⇒ ⭐ 否则**自匹配**（⭐ 本会话踩过 4 次 ✗）✓
⭐ ② ⭐ **平仓** ✗：⭐ `panda.cmd close-all --symbol ag2612 --json --yes` ✗
⭐ ③ ⭐ **判平地只信保证金** ✗：⭐ `panda.cmd account --json` ✗ ⇒ ⭐ 看 ⭐ `margin` ⭐ 是否为 0 ✗
      ⚠️ ⭐ ⛔ **不看 `positions`**（⭐ 滞后 ~15 秒 ✗）｜ ⭐ ⛔ **不看 `trades`**（⭐ 更慢 ＋ ⭐ `symbol` 为 None ✗）✓
⭐ ④ ⭐ **复核无在途单** ✗：⭐ `panda.cmd orders --status open` ✗ ⇒ ⭐ 应为空 ✗
⭐ ⑤ ⭐ **记录** ✗：⭐ 把当时 ⭐ `orders --json` ⭐ 全量存一份 ✗（⭐ 事后复盘用 ✗）✓
```

## ⭐ 三条铁律（⭐ 本会话用事故换的 ✗）

```
⭐ ① ⭐ **判单只信 `orders --json`** ✗（⭐ 0.4 秒可见 ✗ · ⭐ 实测 ✗）⇒ ⭐ ⛔ 不用 `trades`／`positions` 下结论 ✓
⭐ ② ⭐ **发撤单后至少等 ~2 秒** ✗（⭐ 清空 1.0~1.1 秒 ✗）⇒ ⭐ 否则会**重复报单** ✓
⭐ ③ ⭐ **未确认终态 ⛔ 绝不重挂** ✗ —— ⭐ 凌晨那次双份成交就是这么来的 ✗ ✓
```

## ⭐ 若平台无响应（⭐ 照实 ✗）

```
⭐ ① ⭐ 先**停手** ✗、⭐ 等 10~30 秒重试一次 ✗（⭐ 不并行连发 ✗）
⭐ ② ⭐ 仍无响应 ⇒ ⭐ **以 `orders --json` 为唯一事实源** ✗ ⇒ ⭐ 若其中有 `filled` ＋ ⭐ 保证金 > 0 ✗
      ⇒ ⭐ 说明**有仓** ✗ ⇒ ⭐ 恢复后**第一件事是平** ✗ ✓
⭐ ③ ⭐ 全程记日志 ✗（⭐ `_fcup_trade_journal.jsonl` ✗）⇒ ⭐ 事后必须写进 STATE ＋ ⭐ 块 ✓
```
