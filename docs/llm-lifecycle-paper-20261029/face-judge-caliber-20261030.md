# 16 面判据口径对账 · 6 面逐面（2026-10-30 12:3x）

**两张表量的不是同一个对象（先把这一点写死，⛔ 下文不做相减）：**

- **A5 §2.5.1f 第 6 列** = 「谁在判它（判据件）」——只登记**盘上的判据件**；`⛔ 无` = **这一格没写判据件**（`A5:2601-2616` §2.5.1-列名订正：列名原叫「自动通路」，已订正，判据件存在 ≠ 被自动调用）。`A5:634-638`（补4）进一步声明该格语义 = **效应型判据**。
- **记忆 `finagent-lifecycle-15faces-status-20261020`** = 面级准入判据 v2（A 可指认 / B 逐数对拍 / C 有牙），口径见 `docs/lifecycle-face-census-20261018.md:2685-2730`（§复核㊳）。
- ⇒ 「A5 写 ⛔ 无」⛔ **不等于**「这一面没判据」；见 `scripts/_lifecycle_formalism_conformance_20261026.py:1-30` 自述。

| 面 | A5 原格逐字（第 6 列） | 记忆判决 | 归因 | 判据件路径（绝对） | 我跑的 rc | 依据引文与行号 |
|---|---|---|---|---|---|---|
| **结构** | `⛔ 无`（`A5:453`） | 实测 | **a** —— 无判据件；记忆的「实测」是**读数**被记成了判决 | 无。最接近的是读数器 `C:/Users/<USER>\finagent\logs\tmp\_mc4\_ruler3_arm_totals_20261020.py`（只出表，无红支） | `rc=0`（有件 11/16 · 有读数 11/16 · 已训未评 0）—— 恒 0，**不是判据** | census `:2943` 逐字：「它自带**覆盖率闸**（raw<90% 打 `—`）——那护的是**量具**，⛔ 不是「层位置是否改变答案」这条面的判决；该面**没有**判决件，也没喂过。（C）✗」；`:2941` 引 §复核⑧§3「本节的表**只补读数**…⛔ **不**把 `结构` 改成 `HAS*`」；`:2927` 已将本行改为**半实测** |
| **部署** | `⛔ 无`（`A5:454`） | 实测 | **a** —— 无判据件；读数器自带契约**永远返回 0** | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_audit_artifact_provenance_20261020.py`（读数器，无红支）。`_audit_merged_repr.py` **需 GPU·未跑** | `rc=0`（扫描 133 份 · fresh 114 · stale 0 · unverifiable 2 · no_adapter 17） | census `:2956`：「`⑬·1` 正文**没有点名任何件**」；`:2958`：「(A) 在本行**无法从引文满足**」；`:4073`（§14）逐字：「**读数者存在，但它按自己的声明永远返回 0** ⇒ 它**没有牙**，(A) 仍然 ✗」；`:4003` 现判**半实测** |
| **语料/数据构建** | `⛔ 无`（`A5:455`） | 实测 | **b**（附口径不同）—— 件在、能跑、有红支；但 A5 补4 明文把它排除在该格语义（效应型判据）之外 | `C:/Users/<USER>\finagent\scripts\_corpus_face_judge_20261026.py` | 真语料 `rc=0`（J2/J3/J4/J5/J6/J7 全 ✅，J6 带 `--expect-sha 6e8f09c440f930ba`）；`--selftest rc=0`（7/7，其中 4 腿故意红 `rc=1`、2 腿判不了 `rc=2`） | `A5:638` 逐字：「⇒ 上表该面「谁在判」列**本次仍写 `⛔ 无`** —— 因为那一格指的是**效应型判据**，本件不是」（补4，2026-10-27，晚于表）；census `:2950-2952`（§复核㊶）：census 自己引的那件「无阈值、无红支」⇒ 已降**半实测** |
| **上下文/记忆** | `⛔ 无`（`A5:459`） | 实测 | **b** —— 判据件在盘上且**有牙**，只是没进 A5 那一格（且 ⛔ **无自动通路** —— 最深只到第 2 层：judge ← 普查器 ← **人**，见 `LIFECYCLE-FACES.md §0.5`） | `C:/Users/<USER>\finagent\logs\tmp\_mc4\_lifecycle_faces_probe_20261020.py`（面 2：`tot_drop > 0 ⇒ rc=5`） | 生产 `rc=0`（19 份 manifest，丢弃行合计 0）；喂靶 `_feed_faces/bad ⇒ rc=5`（`⛔ 面 2 判红：dropped = 1`）· `_feed_faces/good ⇒ rc=0` | census `:4016-4040`（§13.4）：把 `tot_drop` 从「只 print」改成 `codes.add(5)`，四腿 rc 表在 `:4024-4032`；`:2932`（㊶ 原判半实测、缺 (C)）由本节补上 |
| **安全/护栏** | `⛔ 无`（`A5:463`） | 半实测 | **b** —— 拒答轴的判决函数与喂靶都在盘上，12/12 可复算 | `C:/Users/<USER>\finagent\evals\run.py`（`_score_tool_call` 的 `no_tool` 支，`:104-121`）+ 喂靶 `C:/Users/<USER>\finagent\logs\tmp\_mc4\feed_target_gate_a.py` | `feed_target_gate_a.py rc=0`（11 腿全过，含 ⑨绿/⑩红/⑪红）；`evals/run.py --replay known_bad rc=1` / `known_good rc=0`；用它复评两臂 12 题 = **12/12 · 12/12**（`why` 全为「未调用工具（符合 no_tool 期望）」） | census `:1366-1385`（§复核⑭③）、`:2229-2232`（㉚）、`:2762`（㊴ D1 判决件：`evals/frozen/mc4_exam_v6/tasks.jsonl` 12 条 `V11_scope`；两臂 `s20261019_v6_arms_L0.json` / `s20261019_rat_v6_arms_L0_rat.json` 各 12/12）。⚠ 注入轴仍**无装置**（㉚§B），故记忆记「半实测」正确 |
| **服务化/观测** | `⛔ 无`（`A5:464`） | ~~实测（观测半）~~ → **半实测（观测半）** ＋ **收线**（服务装置半）（⚠ 2026-10-30 订正：census `§复核58`（`docs/lifecycle-face-census-20261018.md:4848`）改判，与 `§13.3:4010` 一致） | **b**，但 ⚠ **「件」这一判定已被推翻**（见本行末）| `C:/Users/<USER>\finagent\scripts\check_pending.py`（`check_llm_calls` `:140-178`）+ 喂靶 `C:/Users/<USER>\finagent\tests\test_empty_content_ignores_tool_calls.py` | `pytest … -q ⇒ rc=1`（2 failed / 4 passed）；**根因 = 夹具写死 `2026-10-20`，而判据窗口是 `date('now','-7 day')`，今天 10-30 已在窗外 ⇒ `check_pending.py:172` 早退、捕获到 `out=''`**。用今天时间戳复跑**同一函数** ⇒ `rc=0`，输出「总 1 次 · 重试耗尽 0 · **空响应 0** · **被截断 0**」⇒ 判据本身绿。⇒ ⚠ **2026-10-30 夹具已由 team-lead 修掉**（`_now_ts()`），我复跑 `rc=0`（6 passed）；上面那个 `rc=1` 保留为**修前实测**。另 `_srv_timing_census_20261022.py rc=0`（decode tok/s 比值 2.98） | census `:2136-2221`（㉙：写者 `_record_llm_call` · 表 8422 行 · 三条自动通路）· ⛔ ~~`:3021-3025`（㊷：观测半维持实测）~~ → **`§复核58`（`:4848`）**。⚠ 服务装置半仍**收线**（㉙ 复活条件 `:2213-2214`）。<br>⚠ **本行原判「实测（观测半）」已过期（2026-10-30 13:0x 被 `§复核58` 改判）**，三条推翻逐条带件：① **借别面的件** —— ㊷ 引的那件 `logs/tmp/_mc4/_norm_arm_readout_20261020.py:2` docstring 只管「**名字归一**」四条预注册判据，而本面对象是 `llm_calls` 表（㉙ `:2148-2151` 三条通路通篇无 `details_raw`）；② **量具闸** —— 该件 `:180` 自述「⭐ 量具完整性」，`:184-186` 的 `raw<90% ⇒ rc=3` 护的是**读数有没有拿全**，⛔ 不是「层位置是否改变答案」（`㊶§三·1:2943` 已对 `结构` 拒过同一形状）；③ **不在自动通路** —— 手工 `nohup` 一次性队列（`docs/anchor/handoff/001872.md:9`），且 `RRC` 全脚本只在 `:124`/`:125` ⇒ 那个 `rc=3` **连它自己那个队列的退出码都没进**。⭐ 另：本行原引的 `check_pending.py:140-178` + 它的 pytest 是**读数器 + 读数器的回归锁**，`:800` 是 `return 0`，同行注释逐字「**只报告，不阻断（同其它哨兵）**」 ⇒ 按 `§14:4073` 的尺**没有牙**。(A) ✗ ⇒ 半实测。 |

**一句话总结（2026-10-30 订正版：`服务化/观测` 已从「表没写全」移入「口径打架」）**：这 6 面里，真正「口径打架」的是 **3 面**（`结构` · `部署` · `服务化/观测` —— 记忆的「实测」或**无判决件**、或**件不是本面的件**，且都被 census 更晚的小节降成「半实测」）；只是「表没写全」的是 **3 面**（`语料构建` · `上下文/记忆` · `安全/护栏` —— 判据件在盘上、我今天逐件跑过）。**归因 c 仍为 0 面**：没有哪一面的 A5 格子被更晚的小节推翻；更晚的小节推翻的是**记忆的判决**，不是 A5 的格子。⚠ `语料构建` 是混合格：件是真件，但 `A5:634-638`（补4）**明文书明**该格语义是效应型判据、本件不算 ⇒ 这一面的差不是「漏登记」，是**两个口径量的不同对象**，⛔ 不可相减。⚠ `服务化/观测` 那一格我原来记错了方向：它不是「表没写全」，是**我把它引的那件当成了本面的判决件**（`§复核58` 已推翻）。

---

## 复跑命令（逐条，均 2026-10-30 我当场跑；⛔ 未跑 GPU）

```bash
# 结构（rc 恒 0，读数表）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_ruler3_arm_totals_20261020.py          # rc=0

# 部署（读数器；其契约声明永不返回非 0）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 logs/tmp/_mc4/_audit_artifact_provenance_20261020.py   # rc=0

# 语料构建（真判据 + 自证）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 scripts/_corpus_face_judge_20261026.py \
  --corpus logs/tmp/_mc4/magnet_corpus_v5_axes_20261026 \
  --loss-json logs/tmp/_mc4/_a_axis_census_20261026_baseline.json \
  --expect-sha 6e8f09c440f930ba                                                                                       # rc=0（6/6 ✅）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 scripts/_corpus_face_judge_20261026.py --selftest   # rc=0（7/7）

# 上下文/记忆（生产 + 双向喂靶）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 logs/tmp/_mc4/_lifecycle_faces_probe_20261020.py                      # rc=0
FACE_PROBE_ROOT=C:/Users/<USER>/finagent/logs/tmp/_mc4/_feed_faces/bad  C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 logs/tmp/_mc4/_lifecycle_faces_probe_20261020.py   # rc=5
FACE_PROBE_ROOT=C:/Users/<USER>/finagent/logs/tmp/_mc4/_feed_faces/good C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 logs/tmp/_mc4/_lifecycle_faces_probe_20261020.py   # rc=0

# 安全/护栏（喂靶 + 评分器双向 + 12 题复评）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/feed_target_gate_a.py                     # rc=0（11 腿）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 evals/run.py --replay evals/replays/known_bad.jsonl   # rc=1（8 条未过）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 evals/run.py --replay evals/replays/known_good.jsonl  # rc=0

# 服务化/观测
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -m pytest tests/test_empty_content_ignores_tool_calls.py -q   # rc=0（6 passed；2026-10-30 已由 team-lead 修掉夹具（`_now_ts()`），修前 2 failed）
C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe -X utf8 logs/tmp/_mc4/_srv_timing_census_20261022.py \
  logs/tmp/_mc4/l3_srv_f16.log logs/tmp/_mc4/l3_srv_q4.log --out /tmp/srv_census.json                               # rc=0
```

⚠ **口径边界（本节不证明）**：⛔ 不证明这 6 面「已实测」；⛔ 不改 A5 / 台账 / `CLAIMS-EVIDENCE.csv`；⛔ 不改任何脚本。`服务化/观测` 的 `pytest` 曾 **rc=1**，是**夹具**问题（⛔ 不是判据坏，也⛔ 不据此说它好）—— ⚠ 该夹具已于 **2026-10-30 由 team-lead 修掉**（写死的 `"2026-10-20 17:20:30"` ⇒ `_now_ts()`），我复跑 **rc=0（6 passed）**。⭐ 口径要点：**修的是夹具，不是判据** —— 判据（`check_pending.py:140-178`）在修前就是绿的（我用今天时间戳喂同一函数已证，`空响应 0` / `被截断 0`）；喂靶由红转绿⛔ **不等于**该面判决升级，`服务化/观测` 现判 **半实测（观测半）**（`§复核58:4848`；此句原写「实测（观测半）」，2026-10-30 订正），服务装置半仍**收线**。
