# ① 记忆全文腿 —— 13 条候选的**终判**（2026-10-15）

> 上游：`docs/audit-20261015/goal1-memory-fulltext-leg-20261015.md`（213 条 ⇒ 12 FN候选 + 1 口径过强）。
> 本件把 13 条**复核成终判**（准则 29：候选 ≠ 判决）。⛔ 只读：未改 `src/`/记忆/冻结件/账本 · 未提交 · 不占 GPU · 期货不碰。
> 复核官 A/B/C 各读全文（含 sibling 记忆），产出 `logs/tmp/_goal1/memrex_A|B|C.tsv`。

## §0 一句话

**13 条候选 ⇒ 4 条【真FN】**（漏维度且补上后**翻转已被实测/sibling 坐实**）· **6 条【口径过强】**（结论强度 > 证据强度，但非「漏维度误杀」）· **3 条【非FN】**（一阶段过判）。

## §1 终判总表

| 终判 | 条数 | stems |
|---|---|---|
| ⭐ **真FN** | **4** | `crocodile-t1-violations` · `replay-two-weeks-reflection` · `research-fusion-backtest` · `feishu-briefing-rootcauses` |
| 口径过强 | 6 | `factor-family-synthesis-p0` · `minute-data-infeasible` · `pcf-source-availability` · `intraday-features-20260823` · `regime-beta-timing` · `llm-researcher-phase1` |
| 非FN | 3 | `size-value-validation` · `futures-basis-signal` · `kronos-poc` |
| **合计** | **13** ✓ | |

## §2 ⭐⭐ 4 条真FN（漏维度且翻转有实测/sibling 坐实）

| # | stem | 漏的维度 | 翻转证据（逐字） |
|---|---|---|---|
| 1 | `finagent-crocodile-t1-violations` | **买侧幽灵扣款**（只冲回卖侧） | sibling `crocodile-phantom-buys`：卖侧 +156,694 与买侧幽灵 −158,213 净额仅 −1,519 ⇒ 真实绩效 **+1.7~2.0% 微赚** —— 该件仍写死 −29.6% |
| 2 | `finagent-replay-two-weeks-reflection` | **「闸门把窄而真/衰减型 alpha 也挡死」** | 同日(09-13晚约 6.5h) sibling `overfalsification-review`：「0/32 存活+0 买入…是同一套过度证伪机器的产物——不是市场无 alpha，是闸门把 alpha 也挡死了」；被误杀实测量 `dt_inst_net` 跑赢 HS300 **+2.37% t2.98** / 中证1000 +2.56% t3.63 |
| 3 | `finagent-research-fusion-backtest` | **horizon 维度**（⛔ 非 DSR 漂移——见 §3 纠偏） | 11 条之一 `amihud` 在 **h=60 全窗口净 PASS**（净 +5.47% / DSR 0.9887）；同 session `overfalsification-review` 判其「非死」⇒ 「搜索空间已闭环」整类被证伪 |
| 4 | `finagent-feishu-briefing-rootcauses` | **分账户执行闸**（F8b「全部由此解释」只挂一因） | sibling `crocodile-zero-buy-rootcause`：**猎豹零BUY = READ_ONLY**(1923 BUY SKIPPED)；**鳄鱼零BUY = 分级+追涨闸#24–28**；`crocodile-trade-path`：09-05 `paper_broker.py:27 FAST_TRACK_READ_ONLY=True` 闸死 place_order |

## §3 两处**纠偏**（上游一阶段的归因被复核推翻，准则 02/07）

1. **`research-fusion-backtest` 的翻案机制 ⛔ 不是 DSR 漂移**：`p08-dsr-drift-already-fixed` 实测逐字「DSR 为唯一失败闸门的行数 = **0**（每行至少 1 个与 T 无关的失败闸门）⇒ 该漂移**不能改变任何一行**的最终判决」；amihud 在 h=5 是被**成本闸**独立拦的。⇒ 真FN 成立，但机制是 **horizon/容量维度**（h=60 净 PASS）。
2. **`kronos-poc` ⛔ 一阶段【误读】**：全文有官方 fine-tune 代码的**机制论证**（next-token 交叉熵 ≠ rank/IC）+ 第三方实测（方向 ~50%）+ 限定（仅官方 next-token 路径）+ 留口（自写 rank/IC listwise 重训未测）⇒ 判 **非FN**，不是「zero-shot ⇒ 整类死」。

## §4 6 条口径过强（结论强度 > 证据强度，非误杀）

`factor-family-synthesis-p0`（只测等权，但承重腿是单代理本身已死，翻转无证据）· `minute-data-infeasible`（~4 源枚举下的**存在性否定**，pytdx/efinance/adata 未枚举）· `pcf-source-availability`（描述层全称，正文已标未核）· `intraday-features-20260823`（119 只幸存子集、test 0.486<0.5）· `regime-beta-timing`（单择时形状关整方向）· `llm-researcher-phase1`（n=6 上升整类，记忆自认「因子库扩展是 P0 缺陷」）。

## §5 判据（复跑 · ⛔ 只读）

```bash
cd /c/Users/<USER>/finagent/logs/tmp/_goal1
for g in A B C; do echo "== $g =="; awk -F'\t' 'NR>1{print $1"\t"$2}' memrex_$g.tsv; done
```

## §6 局限（准则 08）

- 4 条真FN 中 #1/#2/#4 的翻转有 **sibling 逐字坐实**；#3 的翻转靠**跨 horizon 口径**（严格按 `work-style-flip-same-caliber` 可称「口径变化」——判 FN 的依据是「整类闭环」被证伪，⛔ 非「h=5 死」被证伪）。
- ⛔ **未重跑**任何一条的底层数据；终判基于**记忆全文 + sibling 记忆**。
- ⛔ 未判 `inaudit=1` 的 111 条 · ⛔ 未判 49 条「不适用」。
- ⛔ 未改任何记忆文件（4 条真FN 的**记忆订正**是**下一步**，⛔ 未做）· ⛔ 未提交。

## §7 ⭐ 订正（2026-10-15 17:04 · **追加** · ⛔ 未删原文）：§6 末句「4 条真FN 的**记忆订正**是**下一步**，⛔ 未做」= **已作废**

> 触发：① 收口复核（本窗口）。⚠ **§0–§5 的判决⛔ 未翻一个字**；订正的是**限度陈述的时效**（与 [[work-style-point-in-time-vs-state]] 同族）。

- ⭐ **四条真FN 的订正【早已全部落盘】**（实测 mtime，⛔ 非转述）：`crocodile-t1-violations` · `replay-two-weeks-reflection` · `feishu-briefing-rootcauses` 三条均 **2026-10-15 05:13:50**；`research-fusion-backtest` **05:22:53**（该次是**补同步 description**，其横幅同在 05:13:50 批）。而**本件**写于 **05:13:13** ⇒ ⭐ 本件 §6 写下后 **37 秒**，第一批订正横幅已落盘。
- ⭐ **下游件逐字确认**：`goal1-memory-fulltext-leg2-verdicts-20261015.md:43`「## 4. 已落订正」；`:79`「⇒ ⭐ **① 记忆全文腿全程闭合**：324 条全库统一裁决 · **8 条真FN 已全部订正**（4+4）· 召回面已同步 · 索引已重生成。」
- **判据（可复跑 · 纯只读 · 0 GPU）**：
  ```bash
  for n in crocodile-t1-violations replay-two-weeks-reflection research-fusion-backtest feishu-briefing-rootcauses; do
    grep -c '订正（2026-10-15' ~/.claude/projects/C--Users-<USER>/memory/finagent-$n.md; done   # 4×1
  stat -c '%y' docs/audit-20261015/goal1-memory-fulltext-leg-verdicts-20261015.md \
               ~/.claude/projects/C--Users-<USER>/memory/finagent-{crocodile-t1-violations,replay-two-weeks-reflection,research-fusion-backtest,feishu-briefing-rootcauses}.md   # 本件最早
  ```
- ⚠ **本日同形【第三例】**：① 本件 §6「订正是下一步，⛔ 未做」（05:13:13 → 05:13:50 已做完）② `goal1-workstyle-and-env-legs-20261015.md` §6-2「ws-a/b/c 与 ws-gap-a/b **三轮派发未返回**」（12:46 写 → 13:58 五腿全返回）③ `docs/anchor/handoff/001361.md:3`「哨兵在边界自然退出 ⇒ **已重挂**」（描述**动作**，被读成**现状**；实测 16:5x 该哨兵已死于 RAM 回收）。
  ⇒ ⭐ **共同形状 = 收口件写下的「未做 / 未返回 / 已挂」是【时点量】，而它没有任何回收机制**：下一步完成后，那句仍留在盘上，**且读起来像现状**。
  ⚠ **操作后果（非学术）**：只读本件的读者会得出「订正未做」并**重做**，或据此判「① 记忆腿仍未闭合」——而 leg2 件 `:79` 逐字说它**已全程闭合**。
- **边界**：⛔ 未删本件任何原文行 · ⛔ 未改记忆文件 / 冻结件 / 闸 / 尺 / 账本 · ⛔ 未跑训练 · 期货不碰 · ⛔ 未提交（无点名路径）。
