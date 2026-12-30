# FINDING · `_trunc0` 工件对照表（2026-11-04）

> 本件只做**指路**：哪个是被截断的原始跑、哪个是清零件、判决该读哪一份。零 API、零 GPU。
> 为什么需要它：`logs/tmp/_mc4/probe_stock` 是**符号链接**（→ `<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/probe_stock/`），
> 而同一族里存在**同前缀的 n=1 件与 n=247 件** ⇒ 按文件名配对会配错。
> ⛔ 本件**没有**往归档目录写任何东西（那是取证现场）。

## 一句话

`*_trunc0.json` **不是**「8192 的全量重跑」。它是**原始 4096 件的一份重写副本**：

1. 只把撞 `finish=length` 的 **1–2 行**拿去 8192 重测；
2. 结果对号入座到一份**跑之前**写死的 `PREDECLARED.json` 分支；
3. **只换那几行**，把 `truncation` 清零，其余行逐行原样。

⇒ 所以 `_trunc0` 里的 `meta.max_new_tokens` 写的是**下界 4096**（不是 8192）——件内 `meta.budget_note` 逐字记了这一点。
⇒ 判据、分母、其它行一律不动（三份件的 `truncation_cleared_by.note` 逐字写着）。

## 1 · 三族对照（数均为 2026-11-04 逐件读出，非转述）

| 族 | 原始件（4096） | 重测件（8192，仅截断行） | **现行件（读数读这一份）** | 分支 | k 变化 | 判决件 |
|---|---|---|---|---|---|---|
| ev1847 | `ev1847_teacher_N_single_20261026_181156.json`<br>n=1847 · k=**1665** · trunc=**2** · 464.1 s | `two_trunc_ev1847_teacher_N_single_20261026_181758.json`<br>n=2 · k=**0** | `ev1847_teacher_N_single_20261026_181156_trunc0.json`<br>n=1847 · k=**1665** · trunc=**0** | `none_correct_finish_stop`（两条 8192 仍错） | **不动** | `verdict_ev1847_teacher_vs_student_trunc0.json`<br>b=37 · c=400 · p=1.0 ⇒ **NOT_SURPASS** |
| recency | `recency_teacher_N_single_20261026_181432.json`<br>n=309 · k=**264** · trunc=**2** · 153.0 s | `two_trunc_recency_teacher_N_single_20261026_182250.json`<br>n=2 · k=**2** | `recency_teacher_N_single_20261026_181432_trunc0.json`<br>n=309 · k=**266** · trunc=**0** · acc 0.8608 | `both_correct_finish_stop`（两条都翻正） | **+2** | 无判决件（只做面读数） |
| ex（247） | `ex_teacher_N_single_20261026_180409.json`<br>n=247 · k=**223** · trunc=**1**（`si1s_603007`）· 102.4 s | `ex_teacher_N_single_20261026_181159.json`<br>**n=1** · k=0 · 只有 `si1s_603007` | `ex_teacher_N_single_20261026_181159_trunc0.json`<br>n=247 · k=**223** · trunc=**0** · ⚠ 见下 | 单题 8192 仍 `ok=false` ⇒ 「截断掩盖的是一条真错」 | **不动** | `_s_cell_ex247_20261026.json`<br>b=18 · c=8 · p=0.0378 ⇒ **SURPASS**（v1 `c==0` 口径 = NOT_SURPASS） |

### ⚠ ex 这一族的名字是错的（内容对、配对错）

`ex_..._181159_trunc0.json` 的**文件名取自重测戳 181159**，但它的**内容是 `180409` 那份 247 行**：

- 它的 `finished_at` = `2026-10-26T18:04:09+08:00`（= **180409** 的时刻），不是 18:11:59；
- `elapsed_s` = 102.4（= **180409** 的），不是 181159 的 24.7；
- `truncation_cleared_by.orig_file` 逐字写着 `ex_teacher_N_single_20261026_180409.json`。

⇒ **按文件名把 `181159_trunc0` 配给 `181159`（n=1）是错的**。正确的配对是：
`180409`（原始 247 行）＋ `181159`（单题补充）→ `181159_trunc0`（247 行，已清零）。
⇒ ex 这一族也是三族里**唯一没有 `finished_at_derived`** 的：改写发生的时刻没有字段记录。

## 2 · 三条读法（⛔ 别按文件名配对）

1. **读判决** ⇒ 读判决件里的 `teacher_file` 字段，不读文件名。三份判决件的 `teacher_file` 都指向 `_trunc0`。
2. **读面准确率** ⇒ 用 `_trunc0` 件（`truncation=0`）；原始件保留作**当时读数**，⛔ 不删。
3. **⛔ 不要 `glob` `probe_stock/*teacher*.json`**：同前缀下同时存在 n=1（1489 B）与 n=247（57 974 B）两件。
   目前挡住 n=1 件被误读的**唯一机制是文件大小门槛**（`_s122_teacher_census_20261102.py:32` 的 `size<2000: continue`），
   ⛔ 不是任何指针。门槛一改，0/1 = 0.0% 就会作为「老师准确率」进入统计。

## 3 · 仍有一处按旧形状在读（实测，不是我推断）

`_s122_teacher_census_20261102.py:28` 用 `sorted(set(glob.glob('logs/**/*teacher*.json', recursive=True)))` 扫全仓，
⇒ **同时命中** `recency_..._181432.json`（264/309 = **0.8544**）与 `..._181432_trunc0.json`（266/309 = **0.8608**）。

落地文档 `logs/tmp/_mc4/_s122_newface-census_20261102.md:71`（2026-11-02，**晚于** 10-26 的截断处置）写的是：

```
| `probe_stock/recency_teacher_N_single_*.json` | 309 | **0.854** | 同上（recency 名字池） |
```

⇒ 这是**原始件**的数，而现行件是 **0.8608**。差 2 道题，方向是**低估老师**。
同一张表的 ev1847 `:69` = 0.901、ex `:74` = 0.903：这两族两件同值，**无冲突**。
⇒ 这一条的形状正是「口径已修订、读数仍按旧形状」；它不是失效，是**少 2 分**。

## 4 · 已经存在的机械配对（不必重建）

`logs/tmp/_e1_scan_20261102.out.json` 的 `pairs[242]` 已按 id 集合把
`recency_..._181432.json` ↔ `..._181432_trunc0.json` 配成一对：`n_inter=309 · a_ok=264 · b_ok=266 · flip=2 · net=2`。
⇒ 配对本身是机械已知的；**缺的只是「哪一份是权威」这句话**，不是配对算法。

## 5 · 边界（⛔ 未核的部分）

- 三族的 `_trunc0` **原写者**有没有别的消费者，本件只查了 `.py` / `.json` / `.md` 里的字面引用，**未做运行时追踪**。
- 本件**没有**改任何 `.json`，也没有往 `probe_stock`（D 盘归档）写任何东西。
- `_truncation_sweep_20261103.md` 已经把三族逐件列出（`:30`、`:180-181`、`:243-250`），
  且把 n=1 件单列为一行（`:244`）——本件不重复它的数，只补「哪一份权威」。
