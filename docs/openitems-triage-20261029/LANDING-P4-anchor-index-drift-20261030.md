# P4 收口：`docs/anchor/` INDEX 字节漂移 —— 已清、闸已绿、根因已在代码层

**2026-10-30 22:0x 实测**（⛔ 非转述 `NEXT-ROUND-PENDING` 的 21:2x 快照）

## 1. 现状：红已不在盘上

```
python -X utf8 独立复算 INDEX 2298 行 ⇒ 不符 = 0
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -m pytest tests/test_anchor_handoff_byte_caliber.py -q
  ⇒ rc=0 · 5 passed in 0.64s
```
⚠ rc 取自**完整跑完的**那一次（⛔ 不是管道后 `$?`）。

## 2. 时间不自洽已解开（这一步不做就会把「已修」写成「没修」）

备份 `logs/tmp/INDEX.jsonl.bak-20261030-p4` 的 mtime 是 **16:39**，
看着**早于** 21:2x 那次「13 条不符」的测量 ⇒ 一度像「没人修过，可漂移自己没了」。

实测三个时间戳：

```
logs/tmp/__anchor_reindex_20261030.py   21:51:50   （脚本最后一次被改）
docs/anchor/INDEX.jsonl                 21:51:57   （7 秒后：= --apply 落盘）
logs/tmp/INDEX.jsonl.bak-20261030-p4    16:39:53   （⚠ copy2 保留【源文件】mtime）
```

⇒ 修发生在 **21:51:57**，脚本断言「恰好 15 行变化」通过后才写盘。
备份 mtime 旧是 `shutil.copy2` 的语义，**⛔ 不是「没跑」**。

⚠ 三个数并存过：P4 笔记 **13** · 脚本断言 **15** · 现在 **0**。
⛔ 不许相减 —— 它们是三个时刻。13→15 是 21:25→21:51 之间继续增的，
0 是 21:51 修完的结果。

## 3. 根因：不是「再同步一次」那种补丁

| 层 | 判据 | 结论 |
|---|---|---|
| 写者是否同源 | `anchor_handoff.py:255` `dst.write_bytes(blob)` ⇒ `:262` `len(blob)`/`_sha8(blob)` | ✅ **同一个 blob**，准则 32 满足 ⇒ **不产生**漂移 |
| 写者有几个 | 全仓 `grep` 写路径（排除 read/glob/exists） | ✅ **只有 `anchor_handoff.py`**（`anchor_now_commit.py` 只在处方文本里提到它） |
| LF/CRLF 口径 | `:70-82` 已改成显式 LF、`⛔ 不再依赖 write_text 的 newline 翻译` | ✅ 已修 |

⇒ 那 13/15 条是**旧版写者**留下的残渣；21:51 清的是残渣，代码层修的是源头。
⭐ 所以这是**一次性回补 + 源头已改**，不是「拿一次同步把红按下去」。

## 4. 闸有没有牙（准则 06/10）

`tests/test_anchor_handoff_byte_caliber.py:135` `test_live_index_bytes_match_the_files_on_disk`：

- ⛔ **不会空集恒真**：`assert len(rows) >= 100`（解析出 0 行会直接红，不是静默通过）
- ✅ **有已知坏样本**：21:51 那个脚本用**同一个谓词**（`len(b)` + `ah._sha8(b)`）真的抓到 15 条坏行 ⇒ 谓词在真实数据上红过
- ⚠ **它自己的射程已写明**：只查「索引行 ⇒ 文件」一个方向；`handoff/` 里**存在但未登记**的块
  （如历史 `000008.md`）**不在射程内** —— 那是另一个缺陷，⛔ 别把本条绿读成「没有孤儿块」

## 5. ✅ 持久性已验（过了一个真实写者周期）

只证「现在绿」不够 —— 按 [[work-style-onetime-asset-vs-daily-writer]]，
要过**下一个写者周期**。2026-10-30 22:07:26 真做了一次 append（`handoff/002299.md`）之后：

```
pytest tests/test_anchor_handoff_byte_caliber.py -q  ⇒ rc=0 · 5 passed
INDEX 末行 bytes=1808  ==  盘上 read_bytes 长度 1808   ✅
```

⇒ 写者确实按「写下去的字节」登记，**没有复漂**。P4 可以真正闭。

## 6. ⚠ 附：我自己的预检尺子是错的（⛔ 别再用它）

这次预检块大小时我用 `read_text()`，得 **1802**；实写 **1808**。
差 **6**，正好是这个块的**行数**：

```
read_bytes 长度 1808 · CR=6 · LF=6      ← 盘上是 CRLF
read_text 长度 1802                     ← 归一成 LF，每行少 1 字节
```

⭐ **写者的尺子是对的**（`_check_block` 用 `_disk_bytes(text)` 模拟盘上字节，
`INDEX` 记的也是那个数）；**错的是我这个临时预检**。
⚠ 后果：若一个块接近 4096，预检会说「够」，而写者会**按盘上口径拒收**。
⇒ 判据：**预检必须用写者自己的尺子**（`ah._disk_bytes`），或干脆不预检、让 `append` 的 rc=2 来判。
