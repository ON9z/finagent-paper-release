# 覆盖面「说大了」审计 —— 2026-10-30

**范围**：`PAPER-DRAFT.md`（875 行，**全文已读**）· `LIFECYCLE-FACES.md`（261 行，**全文已读**）。
**基准**（未重开，按 team-lead 指定）：census `docs/lifecycle-face-census-20261018.md` 当前版
**513673 B / 6038 行 / sha16 `ed164695640d2bfc`**；最新 (B) 判据件 = **`§复核63-undecies`（`:5985`，2026-10-30 ≤14:41）**，
它把 `版本管理` 的 (B) **✓ 作废**（`:6011`），并明确 `评测/课程`/`持续学习` **仍「不完整」、⛔ 不收窄为 2 件**（`:6012`）。
⇒ (B) 的当前分布 = **✓2 · ⚠3 · ✗3**（8 面有对象；另 2 未核、6 N/A）。

⛔ 本次**未改** `PAPER-DRAFT.md` / `LIFECYCLE-FACES.md` / `EVIDENCE.csv` / `CLAIMS-EVIDENCE.csv` 任何一行。

| 文件:行号 | 原文逐字（≤60 字） | 越界的类型 | 实际覆盖是什么（出处） | 建议改法（≤30 字） |
|---|---|---|---|---|
| `PAPER-DRAFT.md:418` | "three passing, two incomplete, three failing on the eight rows" | 强度更强（✓ 多 1 面） | `§63-bis:6009-6013`：版本管理 ✓→⚠；同文 `:341` 已写 "two pass, three are incomplete" | 改 "two passing, three incomplete, three failing" |
| `PAPER-DRAFT.md:814-816` | "It has an object on **eight**: three pass, two are incomplete, three fail" | 强度更强（同上） | 同上；与本文 `:341` 自相矛盾 | 同 `:418`，两处一起改 |
| `PAPER-DRAFT.md:764` | " seven still carry a `实测` verdict, one is half-measured" | 强度更强（7 实测 vs 实际 2） | `LIFECYCLE-FACES.md:65-80` 判决列：`judge_files=—` 的 12 面里 **实测 2**（设计·量化/压缩）· **半实测 6** · 收线 2 · 部分 1 · PENDING 1 | 改 "two -measured, six half-measured, …" |
| `PAPER-DRAFT.md:873-875` | "seven carry a recorded reading … one is half-measured" | 强度更强（同上，附录重述） | 同上；且与本文件 `:764` 同源同一组数 | 同 `:764`，改 2 / 6 |
| `PAPER-DRAFT.md:25` | "of fifteen lifecycle faces, **eight have no producer at all**" | 全称 + 所引组里没有这个数 | 所引 `[C01]`–`[C07]` 逐句读过：**无任何「no producer」计数**；census 最近机械计数是 `:329` `NONE=9`；且本文行 6/行 4 有读数（读数需生产者） | 换成可复算的数并点名出处行 |
| `PAPER-DRAFT.md:210` | ""eight faces have no producer" is a number a reviewer can check" | 同上（且自称可查） | 同上：审稿人按所引组查不到 8 | 同 `:25` |
| `LIFECYCLE-FACES.md:176` | "**✓ 3**：… · `版本管理`（6 门；…）" | 无判决件支撑（该 ✓ 已作废） | `§63-bis:6011` 逐字「⚠ **不成立**」（三门既无出处也未自述）；本文件 `:194` 自己已记此事 | 移出 ✓；分布改 2/3/3 |
| `LIFECYCLE-FACES.md:182` | "3 + 2 + 3 = **8**" | 强度更强（沿用上一条的 ✓3） | 同上 | 改 "2 + 3 + 3 = 8" |
| `LIFECYCLE-FACES.md:177` | "4 件判决器里只剩 `four_arm_verdict.py` 未对拍" | 把「没做过」写成「只剩一件」 | `§63-bis:6012` 逐字「仍「不完整」，⛔ 不收窄为 2 件」；同句自带 `n_used<6` 无出处，自相矛盾 | 改「仍不完整（≥2 件有未对拍门）」 |
| `LIFECYCLE-FACES.md:255` | "1 面（推理/解码）点名的两个判决件一个红一个绿" | 无判决件支撑（量具闸被算成判决件） | 本文件 `:156`/`:166` 已定 `mc4_decode_guard.py` 自述「只报不改判」⇒ 不是判决件 | 改「一个量具闸红 + 一个判决件绿」 |
| `LIFECYCLE-FACES.md:176`（反向，不计越界） | "`版本管理`（6 门；…）" | 计数口径（反向：**低估**） | `§63-bis:6038` 逐字「引用时以 **7 行**为准」（同节指出 `:5325` 写 6 是旧格） | 6 → 7 |

---

## 我检索过的词

- **全文通读**：`PAPER-DRAFT.md` 1–875、`LIFECYCLE-FACES.md` 1–261（不是抽读；两文件都短于 900 行）。
- **英文全称/覆盖类**（`grep -nEi`，逐文件）：
  `we audited` · `audited` · `audit(s|ed)? the` · `all sixteen` · `all 16` · `sixteen faces` · `sixteen rows` ·
  `every face` · `all eight` · `eight faces` · `per-face` · `per face` · `complete(ly)? ` · `full(ly)? ` ·
  `coverage` · `verified` · `checked` · `we ran` · `we measured`
- **全称量词**：`\ball (the |sixteen|eight|four|five)` · `every (face|row|judge|gate)` · `none of the` · `no face` · `for each`
- **通过/覆盖计数**：`three pass` · `two pass` · `pass, ` · `passing` · `✓ 3` · `✓ three`
- **中文全称/覆盖类**（`LIFECYCLE-FACES.md`）：`全部` · `所有` · `全 16` · `16 面` · `逐面` · `全面` · `覆盖` · `每一面` · `每一行` · `无一例外`
- **结构化复核**：用脚本解析 16 行表，抽出每行判决词与「判据件」列，得 **实测 5 · 半实测 7 · 收线 2 · 部分 1 · PENDING 1**；
  再按「点名判决件的 4 面」切出 `judge_files=—` 的 12 面分布（2/6/2/1/1）。
- ⚠ grep 的 `.gitignore` 问题：本次全部用 **bash `grep -n` 直接给文件路径**（不过 ripgrep 的 ignore 过滤），另加 `python` 逐行解析。

## 我没有复核的东西

1. **没有复算 `§63-bis` 的 (B) 判决本身** —— 只引它的表与逐字；没有重跑 `version_face_reading.py` / `four_arm_verdict.py` 的门。
2. **没有复算 census `:329` 的 `NONE=9`** —— 它只作为「最近的机械计数」被引用，不是本轮实测。
3. **没有逐条核对全文所有 `[C##]` 与 `CLAIMS-EVIDENCE.csv` 的对应** —— 只核了与覆盖/数量相关的 C01–C07、C85、C97–C106。
4. **没有读 census 的完整 `§63.2` / `§复核58` 表** —— 只读被引用的行；面档与面数一律以 `LIFECYCLE-FACES.md §1` 表为准。
5. **没有核附录「16 条命令全部 rc=0」** —— 需重跑，且会与正在跑的 D2 链争用时段。
6. **没有审计 `CLAIMS-EVIDENCE.csv` / `EVIDENCE.csv` 内部的越界** —— 不在本次授权面内（且被明令不改）。
7. ⚠ 表里第 5/6 行（"eight have no producer"）我判的是**无出处/不可复算**，**不是**「证明了它是假的」：我无法从两个文件反推出那个 8 的口径。

---

## 应用记录（主控逐条复核后**实际改了什么**；本节由主控写，2026-10-30 15:21:26）

> ⛔ 上面那张审计表**一字未改**（它是带日期的审计输出，不是待办单）。本节只登记处置。

| 审计表那一行 | 处置 | 落点 / 理由 |
|---|---|---|
| `PAPER-DRAFT.md:418` | ✅ 已改 | `two passing, three incomplete, three failing on the eight rows` |
| `PAPER-DRAFT.md:814-816` | ✅ 已改 | `It has an object on **eight**: two pass, three are incomplete, three fail` |
| `PAPER-DRAFT.md:764` | ✅ 已改 | `two still carry a 实测 verdict, six are half-measured, one is partial, two are closed for want of an object, and one is held pending` |
| `PAPER-DRAFT.md:873-875` | ✅ 已改 | `two carry a 实测 verdict, six are half-measured, two are closed for want of an object, one is partial, and one is held pending` |
| `PAPER-DRAFT.md:25` / `:210`「eight have no producer」 | ⛔ **未改** | 我从 `[C01]`–`[C07]` 反推不出那个 8 的口径（本审计 `:49` 亦自陈反推不出）。⚠ 改成另一个数就是**编**；⇒ 只留登记，等能复算时再动 |
| `LIFECYCLE-FACES.md:176` | ✅ 已改 | `✓ 2`；`版本管理` 移入「⚠ 不完整 3」，依据逐字引 census `§复核63-undecies` 三 |
| `LIFECYCLE-FACES.md:182` | ✅ 已改 | `2 + 3 + 3 = **8**` |
| `LIFECYCLE-FACES.md:177` | ✅ 已改（措辞**与本审计建议不同**，见①） | 「4 件里 **3 件未对拍**，⛔ 不收窄为 2 件」+ 点名三件 |
| `LIFECYCLE-FACES.md:255` | ✅ 已改 | 「一件红、一件绿，问的是两个问题」+ 明写只有 `_lifecycle_judge_decode_20261022.py` 是判决件，`mc4_decode_guard.py:15` 自述「只报不改判」 |
| `LIFECYCLE-FACES.md:176`（反向 6→7） | ✅ 已改（**计数是我自己数的**，见②） | 改为 **7 门**，并写明「`:5325` 那格写 6 而同行括号列了 7 个名字」 |

### ① `:177` 为什么没用审计建议的「≥2 件有未对拍门」

审计建议 `:21` 写「改「仍不完整（≥2 件有未对拍门）」」。主控改成 **`3 件未对拍`** 并点名三件，理由：

- census `§63.3`（`:5373`）逐字先写了那个数：「若 `four_arm_verdict` 的 (B) 站得住，则本节「不完整」从 **3 件未对拍** 收窄为 **2 件**」；`§复核63-undecies` 三又说该收窄**条件不成立**（G10 两样都不是）⇒ **3 是原文里的数**，`≥2` 是下界。
- ⚠ **但三件的名单是我推的**：`§63.3` 只在「收窄后」那一侧点名 `_exam_band_judge_20261023.py` / `_lifecycle_judge_artifact_label_20261026.py`，**没有**一行同时列出 3 件 ⇒ 我把它 + `four_arm_verdict.py` 合并成 3 件名单。**该名单标「推定」，待逐件对拍核实**（准则 08：未核就写未核）。

### ② 6 → 7：我不是照抄 census 的「以 7 行为准」，是我自己数的

- 读了 census `㊻§一` 的表（`:3233-3240`），**逐行 = 7 行**：α / 公式 / 方向等号 / 地板 / 等价零假设 / 四值切分 / 分母。
- 另：`:5325` 那格写「6 门」，但**同行括号里列了 7 个名字**（α / 公式 / 方向等号 / 地板 / 等价零假设 / 四值切分 / 分母）⇒ 「6」是旧值。
- 与论文一致：`PAPER-DRAFT.md:349` 早已写 `7 (our enumeration, ㊻§一)` ⇒ 本次是让 `LIFECYCLE-FACES.md` 向论文对齐，⛔ 不是新裁一个数。

### ③ 顺手订正一处**误挂**（不在审计表里，是我复核时发现的）

`LIFECYCLE-FACES.md` 原在 `版本管理` 那一条后面挂着「⚠ **只在它 glob 到的 19 份上成立**」。实测：

- `grep -n "glob\|TRAIN_MANIFEST\|_arms_7b" docs/marathon/version_face_reading.py` ⇒ **零命中**（全文 163 行）。
- 它实际读的是 `full_eval_20261009.json` + `full_eval_rest_20261009.json` 的 **203 题**（`:9` / `:25` / `:37-38`）。

⇒ 19 份那条只限制 `_lifecycle_faces_probe_20261020.py`（即本文件下一条「分母缺陷」），⛔ **不限制 `版本管理` 的 (B) 对拍**。已在 `LIFECYCLE-FACES.md` 就地改正并写明量法。

### ④ 两处**过期引用**（本审计文件自身，⛔ 未回改）

- `§63-bis` **已改号为 `§复核63-undecies`**（2026-10-30：原误编 63-bis，与 census `:5472` 重号）。本审计 `:5`/`:19`/`:21`/`:23` 引的 `:6011` / `:6012` / `:6038` 三行**行号仍对得上**（该节正文一字未动），但**号**要读成 `undecies`。
- 基准快照 `513673 B / 6038 行 / ed164695640d2bfc` 已过期 ⇒ 现为 **517410 B / 6082 行 / sha16 `df23e26737434639`**（2026-10-30 **15:19:49**，`date` 与 `wc -c -l` / `sha256sum` 同一条命令读出）。

### ⑤ 本节**不**主张

- ⛔ 不主张「本审计其余各行（含 `:277` 的 selftest 4/4、`:167` 的五面、`:145` 的安全面）都已核」—— 我只逐条处置了上表 10 行。
- ⛔ 不主张 `PAPER-DRAFT.md:25/:210` 的「eight」是**错的**；只主张**按所引组复算不出**。
- ⛔ 未重跑任何判决件；本次**零 GPU**、零外部 API。

### ⑥ 订正上表一行：`PAPER-DRAFT.md:25` / `:210` 后来**改了**（主控，2026-10-30 15:24:58）

上面那张处置表把这两行记成「⛔ 未改」，理由 =「反推不出那个 8 的口径」。**该理由现在不成立了**，改的过程写在这（⛔ 不改上表原文）：

**第一步：先读论文自己声明的规矩（准则 19）**。`:86` / `:127` 逐字：`A sixteen-row reachability census — the fifteen lifecycle faces plus the meta-face` ⇒ **「fifteen」不是笔误** —— 论文的宇宙 = 15 个 lifecycle 面，第 16 行是元面 `设计`。
⚠ 我先按「16 面」推了一次 `16 − 7 = 9`，那是**错的**（准则 02：我把两个宇宙混了）。真正要对的是 **15**。

**第二步：跑产出那个数的那支脚本**（⛔ 不另写尺子）：`python -X utf8 scripts/_lifecycle_face_census_20261018.py`，**15:24:10 · rc=0**，全文 `logs/tmp/_mc4/_census_rerun_1528.txt`：

| 脚本逐字（`[计数]` 行） | 读数 |
|---|---|
| `BASE=1 · HAS=2 · HAS*=5 · NONE=7 · PARTIAL=2 ⇒ 合计 17` | 17 = 15 面 + 元面 `设计` + `训练`(BASE) |
| `NONE` 的 7 面 | 部署 · 语料构建 · 对齐/RLHF · 上下文/记忆 · 多模态 · 安全/护栏 · 服务化/观测 |
| `PARTIAL` 的 2 | `设计`（元面，**不在 15 面里**）· 硬件/拓扑 |
| 结构通过 7（脚本 `:15` 逐字） | 持续学习/抗遗忘 · 推理/解码 · 版本管理 · 结构 · 蒸馏 · 评测/课程 · 量化/压缩 |

⇒ **15 面 = 7 NONE + 1 PARTIAL + 7 结构通过** ✓（三项都取自同一份脚本输出，⛔ 不是相加推的）。

**第三步：改**（两处，均向下修正）：

- `:25` → `of fifteen lifecycle faces, **seven have no producer or reading at all, and one is partial**; of the seven that do, three …`，并在括注里写明 `NONE=7 · PARTIAL=1 over the eight faces that fail the structural standard` + **核对命令**。
- `:210` → `"seven of the fifteen faces have no producer or reading, and one is partial" is a number a reviewer can re-derive by running the census script named in §1`。

⚠ **为什么必须带命令一起写**：这个计数**会漂** —— census `:329` 记 2026-10-19 的机械值是 `NONE=9 · HAS*=3`，今天脚本打到 `NONE=7 · HAS*=5`（`HAS*` 因 `推理/解码` 等升档从 3 升到 5）。⇒ 论文里 ⛔ 不把它写成永久常数，而是给「哪个脚本打出来的」。

⚠ **仍未核、⛔ 未改**：同句「three produce a reading for only a sub-part of the face」—— 我**找不到 `three` 的产出者**（脚本的 `HAS=2` / `HAS*=5` 都对不上 3）⇒ 这一格**只登记**，⛔ 不猜。

### ⑦ 本审计 `:47`「没有核附录『16 条命令全部 rc=0』」—— **已补核**（主控，2026-10-30 15:28:08）

跑的是论文自己点名的那个一步跑完的入口（⛔ 不是我手抄 16 条）：

```
python -X utf8 docs/llm-lifecycle-paper-20261029/run_all_claims.py
```

- **rc = 0**（`date` 与运行同一条命令：**15:27:55**，全文 `logs/tmp/_mc4/_run_all_claims_1530.txt`）
- 末行逐字：`SUMMARY executed 16 of 16 | skipped 0 | non-zero 0`
- ⇒ 论文 `:831` 的「**All returned rc = 0**」**今天成立**，且是 **16/16 都真跑了**（⛔ 不是 skipped 被算成通过 —— 该件的 `SUMMARY` 把 executed / skipped / non-zero 分开打，本机实测 `skipped 0`）。

⚠ **本节只证 rc**：`rc=0` ≠ 那 16 条各自的**数值**仍与论文一致（能红的另说）。⛔ 本节不主张「数字也全对」。

### ⑧ `LIFECYCLE-FACES` 那个入口的 `SUMMARY` **逐字复现**（主控，2026-10-30 15:28:17）

`python -X utf8 docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py` ⇒ **rc=0**（15:28:13），末行与论文 `:871-872` 引的**逐字相同**：

`SUMMARY faces 16 | rows 16 | with-artifact 4 | artifact runs 5 | OK 2 | RED 1 | UNDECIDABLE 2 | SKIPPED 0 | key-miss 0`

⚠ 只证这一行输出对得上；⛔ 不证每一面的读数正确（那是 §3.7 的事）。

### ⑨ `PAPER-DRAFT.md:354` 的**归属错**：`n_used < 6` 不在 `_norm_arm_readout`（主控，2026-10-30 15:29:54）

论文原写「`n_used < 6` (in `_norm_arm_readout`)」。交叉复核（`LIFECYCLE-FACES.md` 把它记在 `_exam_band_judge_20261023.py:336`，两者**必有一错**）：

```
grep -n "n_used" logs/tmp/_mc4/_norm_arm_readout_20261020.py      ⇒ 零命中
sed -n "330,337p" scripts/_exam_band_judge_20261023.py
  330:        n_used = sum(k for _, _, _, k in usedL)
  336:    if RL is not None and n_used < 6:
  337:        problems.append("行序臂只有 %d 个（<6）⇒ R 的稳定性没有下界" % n_used)
```

> ⚠ **本块第一次写入被我自己的 `printf` 吃掉了两个格式符**（`%d` → `0`、`% n_used` → `_used`），已按 `sed` 原样重写。⭐ 这就是「中间层会给字符赋予含义」那条（准则 28）：`printf` 里 `%` 是它的语法，⛔ 不是我的文本。

⇒ **`LIFECYCLE-FACES.md` 对、论文错**（缺失的副作用是把这一门**记到了另一个判决件头上**，而那一件的 4 门本来已逐门对拍过 ⇒ 会让读者以为它比实际更干净）。已在 `:354` 就地改为 `at _exam_band_judge_20261023.py:336`，并写明「not in `_norm_arm_readout`」。

⚠ 只改归属，⛔ 不改「无出处」这个判定（`_exam_band_judge_20261023.py:336` 的 `6` 全仓无第二处出处，且不在它自己 11 个自测用例里 —— 本仓已有喂靶脚本 `logs/tmp/_mc4/r2_d2_20261029/_feed_examband_nused6_20261030.py` 记着这件事）。
