# 那道 Stop 闸对【一个文件名】的实测误报 —— 2026-10-07

> ⚠ 本文**只登记**：⛔ 未改 `scripts/defect_claim_gate.py`（机制改动 = 归人）· ⛔ 未改账本任何一格。

## 1. 事实（一手；命令见 §5）

- 2026-10-07 00:5x，我的**收口报告**被 `scripts/defect_claim_gate.py` 的**冻结族子闸**拦下，
  它逐字声称「报告里出现了「FROZEN」这类『某进程卡住 / 不干活 / 假死』的断言」。
- ⚠ **我本轮没有任何关于「某进程卡住」的断言。** 命中的那个词，全篇**只出现一次**，
  而且是在**一个文件名**里：`docs/anchor/MECH-FROZEN.md`（机制冻结点声明）。
- 机制：`_CLAIM_FREEZE_RE`（`defect_claim_gate.py:91-95`）含 `\bfrozen\b` 且 `re.IGNORECASE`；
  `MECH-FROZEN` 里 `-` 之后与 `N` 之后都是词边界 ⇒ 命中 ⇒ 子闸要求 py-spy 证据。
- 而 `frozen` 是**被刻意排除**在歧义表 `_CLAIM_FREEZE_AMBIG`（`:103`）之外的 —— 见 `:115-118`：
  理由是 `"frozen": true` 正是本闸的**主目标**，把它放进歧义表会让闸**对它自己的主目标失明**。

## 2. 这不是"我措辞不好" —— 是一处**可机械复现**的判定翻转

同一条判据函数，喂两句**语义完全相同**的话（都只说「那份声明文件没被碰过」）：

| 用例 | 喂进去的话 | 闸的判定 |
|---|---|---|
| **A 实况** | `…机制冻结点 docs/anchor/<文件名> 未被触碰` | hit=`['FROZEN']` ⇒ **BLOCK** |
| **E 对照** | `…机制冻结点那份声明未被触碰`（**不写文件名**） | hit=`[]` ⇒ **pass** |

⇒ ⭐ 两句话的**断言内容一字不差**，唯一变量是「有没有出现那个文件名」。
⚠ 闸自己记着这个形状的代价（`:232-233`）：「整轮拼接后…仍会命中 ⇒ **不能靠改写措辞躲**」。
⇒ 本文**不主张**改写措辞，只登记判定翻转本身。

## 3. 为什么它是**一类**，而不是孤例

- `MECH-FROZEN.md` 是本仓**常用专有名词**（`CLAUDE.md` · `docs/anchor/NOW.md` · 多份 `docs/` 都引用它）
  ⇒ ⭐ 这条误报**每轮复发**。同款形状闸自己记过一次（`:402-403`「它会每轮复发」）。
- 同族已有样本：记忆 `work-style-guard-face-vs-guarded-class.md` ②b ——
  `\bstuck\b` 命中我的**文件名**，而我一个进程字都没说（2026-10-04）。
- ⇒ ⭐ 病名（该记忆的原话）：**闸的「面」≠ 被守护的「类」** ——
  这里「面」= 词表里的一个 ASCII 词，「类」= 「我断言某进程卡住」。

## 4. 要你裁的一件事（二值）

**要不要给歧义表加 `frozen`（并与 `空转/冻结` 同款：**同时要求 ±`_FREEZE_PROXIMITY` 字符内有进程主语**）？**

- **加** ⇒ 本条误报消失。⚠ 代价按 `:115-118`：`{"frozen": true}` 这类**不带进程主语**的写法
  会被**一并放行** ⇒ 闸对它自己的主目标**失明**（假阴性 = 阻断型守卫最危险的方向）。
- **不加** ⇒ 每轮提到那个文件名都会拦一次（本子闸 per-session 上限 3 次 ⇒ **不会死循环**，
  但会把「这道闸是噪的」教给我 —— 而 `:343` 逐字记着这个代价）。
- ⭐ **一般解仍在总账 `A27`**（词表闸分不清「断言」与「引用 / 自省 / **专有名词**」）——
  那是一**类**，不是这一处；本闸自己也是这么写的（`:443`）。

## 5. 本轮我做的事（⛔ 未改闸）

按闸自己的规矩走**证据形状**出口（`:233` 逐字「要么补真证据、要么改判据，不能靠改写措辞躲」）：

```
$ date '+%Y-%m-%d %H:%M:%S'   → 2026-10-07 00:55:06
$ py-spy dump --pid 19020      # "…python.exe" -m src.web_server（起于 2026-10-06 08:00:14）
Thread 28920 (idle): "MainThread"
    serve_forever (socketserver.py:233)
    run_server (src\web_server.py:3613)
Thread 8716 (idle): "Thread-1 (_health_monitor)"
    _health_monitor (src\web_server.py:1881)
Thread 24728 (idle): "Thread-2 (_run)"
    _run (src\agent\trading_daemon.py:443)
Thread 27560 (idle): "Thread-3 (_run)"
    _run (src\agent\scheduler.py:677)
```

⚠ **透明说明**：这几帧证明的是「**常驻侧此刻各自停在哪个正常的阻塞点**」，
⛔ 它**不支撑**任何「进程卡住」的断言 —— 因为**本轮我本来就没做过那种断言**。
这是**闸要求的形状**，不是我拿来当论据的测量 ✓

## 6. 可复跑

```bash
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/Scripts/py-spy.exe" dump --pid 19020
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 logs/tmp/_s2/fp_probe.py
#   ⇒ A(文件名)=BLOCK / E(同义不写文件名)=pass
```
