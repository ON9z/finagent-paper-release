# -*- coding: utf-8 -*-
"""生成 PREMISE-RECHECK-20261102.md —— 77 条 open 项的「前提现盘复核」。

只读：读账本 parse() 与 _tmp/open77_raw.json，只写一个新的报告文件。
⛔ 不写账本、⛔ 不改首标记、⛔ 不 commit。
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as bs  # noqa: E402

RAW = ROOT / "docs/anchor/closure-20261102/_tmp/open77_raw.json"
OUT = ROOT / "docs/anchor/closure-20261102/PREMISE-RECHECK-20261102.md"

rows_raw = json.loads(RAW.read_text(encoding="utf-8"))
RAWBY = {r["id"]: r for r in rows_raw}

# ---------------------------------------------------------------- 前提抽取
# 66→69 条格内有「前提：」；其余 8 条按格内自述句手工锚定（两标记之间切片，保证逐字）
SLICE = {
    "A109": ("依据 = 对象是【缺失的机制】（", "）⇒ 盘上没有"),
    "A20": ("① 前提 = 盘上出现活实例 ≥1", "今天在盘上没有可数载体）"),
    "A38": ("⛔ 本条仍 ⏳ 待裁", "（口径由谁定）"),
    "A118": ("⏳ 等 D12 族级口径（34 条）", "结构上关不掉】"),
    "52": ("<EXCLUDED_DATA_ROOT>/database 下 5 个库里也没有该表", "（只读查询实跑）"),
    "A153": ("⭐ 08:46 A153 口径并存", "两个数都对，⛔ 不许相减"),
    "W59": ("本笔一手只读实测该证据类别在本系统【结构性不存在】：", "）；旁证"),
    "W29": ("(b) 直接判据", "+ (d) 完整性闸仍欠）"),
}
LIMIT = 220


def premise_of(i: str) -> tuple[str, str]:
    """返回 (前提原句, 出处)。"""
    s = RAWBY[i]["status"]
    if i in SLICE:
        a, b = SLICE[i]
        k = s.find(a)
        assert k >= 0, f"{i}: 起始标记未命中 {a!r}"
        if b is None:
            seg = s[k:k + LIMIT]
            return seg, "格内自述句"
        e = s.find(b, k)
        assert e > 0, f"{i}: 终点标记未命中 {b!r}"
        seg = s[k:e + len(b)]
        return seg, "格内自述句"
    k = s.rfind("前提：")
    assert k >= 0, f"{i}: 无「前提：」"
    seg = s[k + 3:]
    cuts = [p for p in (seg.find("；谁能解"), seg.find("；判据"), seg.find("\n")) if p > 0]
    cut = min(cuts) if cuts else LIMIT
    seg = seg[:min(cut, LIMIT)]
    return seg, "三段式块"


# ---------------------------------------------------------------- 逐条判定
# (现盘证据, 判定, 下一动作)
ROWS: dict[str, tuple[str, str, str]] = {
    # ===== 已不成立 =====
    "A135": (
        "通路①：ls -la <EXCLUDED_DATA_ROOT>/backups/20261030_160809/ ⇒ minute_bars.db 13,858,402,304 B · mtime 2026-10-30 16:16，"
        "manifest.src_bytes['分钟线训练数据(大)'] = 13858402304 同数；10 个每日目录里只有它有 minute_bars.db（其余 9 个 manifest 都声明该项却无文件）"
        "⇒ 每日备份跳过它、只有周五那次带。通路②（备份器自己的日志）：backup_log.txt 的 `=== 全量备份` 共 6 次 = 09-25 / 10-02 / 10-09 / "
        "10-16 / 10-23 / 10-30，逐个算星期全是周五、相邻间隔恒 7 天，最后一次该行 13216.4 MB（非 skipped）。今天 2026-11-02 周一，距 10-30 = 3 天 ≤ 6",
        "仍成立",
        "— ⚠ 自带到期日 2026-11-06（下一个周五）：若那次全量备份没跑，② 才转假",
    ),
    "1": (
        "sqlite3 ro: SELECT date,COUNT(*) FROM observation_factor_pnl WHERE date IN ('2026-10-09','2026-10-12',"
        "'2026-10-13','2026-10-14','2026-10-15','2026-10-16') GROUP BY 1 ⇒ 六天各 12 行（全表 31,483 行 · MAX(date) 2026-10-30）",
        "已不成立",
        "改口径为「两日是否与其它交易日同形」；若判据是「5.4GB 重活未跑」，须先指名它的产物",
    ),
    "52": (
        "sqlite3 ro: SELECT status,COUNT(*) FROM pending_orders GROUP BY 1 ⇒ cancelled 68 · filled 81（149 行，表在 market_data.db）",
        "已不成立",
        "无新增动作：格内 02:1x 已自行订正（15 列 · 判不了→不做），并写明激活前提 = FAST_TRACK_READ_ONLY 设回 False 那天重开",
    ),
    "A131": (
        "⚠ **两个数今天对不上，两边都记，⛔ 不选一个当真相**："
        "㈠ 01:53 team-lead 裁决件里逐字写着「2026-11-02 01:53 实测 = 59，全表 10,185 行」（`origin='production' AND task IS NULL`）；"
        "㈡ 本笔 04:2x 只读跑同一条（`file:///D:/…?mode=ro` + `uri=True` + `PRAGMA query_only=1`）⇒ **0**；"
        "`SELECT origin,COUNT(*),SUM(task IS NULL) FROM llm_calls GROUP BY 1` ⇒ production 887 / task NULL **0**，NULL 全在 `origin='unknown'`（9,298 行里 7,113）；"
        "㈢ team-lead 自己的 `logs/tmp/_verify_closure_drafts_20261102.py` 本轮也打 **0**（总行 10,185）并 `rc=4` 报不一致 ⇒ **两个独立读法都给 0，⇒ 不是我的量具坏了**。"
        "⚠ **状态变过**：`market_data.db` mtime = **2026-11-02 01:59:08**、`-wal` **0 B** ⇒ 59 的那次读数（01:50/01:53）与本轮读数（04:2x）之间，**库被写过一次**。"
        "⛔ 我不去猜是谁写的、也不改那 59 行（写生产库是红线）。"
        "**半② 之外仍成立的那一半（AST 现扫，⛔ 不是转述）**：`ast` 解析 `orchestrator.py` 3 个 `.chat(`（`:1052` / `:1066` / `:3057`）＋ `sentiment.py` 1 个（`:199`）"
        "⇒ 4/4 的 `keywords` 里**没有 `task`**（`['prompt','system','temperature','max_tokens']` ×3、`['temperature','max_tokens']` ×1）"
        "⇒ 「4 处调用点不传 task=」这条机制**今天仍然活着**。"
        "⚠ 另：格内写的表名 `llm_call_log` 也不对（36 行、无 origin/task 列）。",
        "前提为假（半②）· 半① 仍成立",
        "⚠ **⛔ 不写成「已不成立」**（那在读者眼里 = 可关格）："
        "**半①（4 处调用点不传 task=）仍成立**；**半②（「production 侧仍 59 行 task NULL」）今天读回来是 0 ⇒ 为假**。"
        "⇒ 两半分开记，⛔ 不合并成一句。下一动作 = ① 把前提句的「59」换成「读数随时间变：01:53 = 59 / 04:2x = 0（库 01:59:08 被写过）」并保留 4 处调用点这一条；"
        "② 若要判 59 到底去哪了 = 另一次决定，须先知道 01:59 那次写入是谁（⛔ 本线不猜、⛔ 不写库）；"
        "③ 可复制短句：「A131：`llm_calls` 里 `origin='production' AND task IS NULL` 01:53 读到 59、04:2x 读到 0，而 `market_data.db` 01:59:08 被写过一次 —— 那 59 行是补齐了还是换了库/口径？」",
    ),
    "A133": (
        "ls -la logs/tmp/_mc4/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json ⇒ 49,326 B · mtime 2026-10-21 23:43；"
        "json: S={'R_nf4':239} · arms.R_nf4.n=240 · cond2_pass=False",
        "已不成立",
        "把「尚未跑」改为「已跑（10-21 23:43）」；cond2_pass=False 仍是真结论",
    ),
    "W10": (
        "git rev-list --all --objects | grep -c \"[.]env$\" ⇒ 0；git ls-files | grep -c \"^[.]env$\" ⇒ 0",
        "已不成立",
        "把「仍在仓库里」改为「历史与索引里都无 .env」；K2 的处置权（是否重写历史）仍归用户",
    ),
    "W29": (
        "python -X utf8 scripts/_check_qfq_completeness.py --days 20 ⇒ 逐日 1.0000 · 阈值 0.995 · FAIL 0/20 · rc=0"
        "（2026-11-02 本轮现跑）",
        "已不成立",
        "把「(d) 仍欠」改为「已跑」；(b) 的判据要落成一条可复跑命令（现只在本笔记录里）",
    ),
    # ===== 判不了 =====
    "A38": (
        "同一格两处并存：2026-10-16T22:20 逐字「A38 — 裁：定 Step 3.5 合并口径的归属与内容」＋本笔给了归属与内容；"
        "team-lead 2026-11-01 08:46 写「方向已裁、口径未定 ⇒ 归用户」",
        "判不了",
        "缺：以哪一块为准的裁决（两份都在同一格里，⛔ 我不单方选边）",
    ),
    "A137": (
        "scripts/_probe2c_tiebreak_20261031.py 一、二层 rc=0 · 5/5 PASS；第 2 批 37 条 DEAD_EVIDENCE 未逐条复核；"
        "第 3/4 层无产物",
        "判不了",
        "缺：37 条逐条复核的落盘件 + 第 3 层真引擎读数 + 第 4 层任何收益侧的数",
    ),
    "A154": (
        "grep -rl 68.9 docs ⇒ 30 文件（多为本线当日工作件）—— 粗 grep 分不开「引用」与「讨论」",
        "判不了",
        "缺：判定「被引用」的判据（引用须可机读，例如出现在交付件的结论行）",
    ),
    "K3": (
        "scripts/k3_pbo_only.py:38 自述 n_dates=7 · coverage=0.84% · PBO 算不出来；logs/ 下无 n_dates=16 的 PBO/CPCV 产物",
        "判不了",
        "缺：n_dates=16 的一次可复跑 PBO/CPCV 产物（本笔未跑）",
    ),
    "W26": (
        "wmic process 的 CommandLine 全为空 ⇒ 读不到进程 env；logs/ 内 webhook 命中 0，而 .env 有 4 个 webhook 键名",
        "判不了",
        "缺：① 读进程 env 的授权或另一条能看命令行/环境的路；②「三个 webhook 为空」与 .env 两套口径谁对",
    ),
    "A95": (
        "GlobalMemoryStatusEx ⇒ AvailPhys 8,081.4 MB（格内写 4,202.5 MB，已过期）；「R1 训练与收尾链在跑」本笔量不到"
        "（wmic 的 CommandLine 全为空）",
        "判不了",
        "缺：一条能看到命令行或 GPU 占用的只读通路 + 该条自己的判定阈值（格内没写「多少 MB 才算够」）",
    ),
    # ===== 仍成立 =====
    "A109": (
        "pre-commit 726 行逐行读：-m pytest 10 处全部指向具名文件；正则 pytest\\s+tests/（后接行尾或分隔符）0 命中；"
        "tests/ 21 处全带文件名"
        "（⇒ 无「提交前必须全套绿」的强制）",
        "仍成立",
        "本笔已用正则改判（先前子串 'pytest tests/' 判成 True 是假阳）",
    ),
    "A20": (
        "scripts/defect_claim_gate.py 的 _CLAIM 元组现读仍 = 10 个词，无 缺失/没有/不存在/死亡 ⇒ ② 的活实例 0；"
        "③ 已由 2026-09-26 订正关闭（⚠ 用子串判会把「缺陷」里的「缺」算成命中 —— 本笔按**元组元素**判，不按子串）",
        "仍成立",
        "—",
    ),
    "A56": (
        "末块 2026-11-02 01:24 三段式 · 前提逐字未变；格内用户裁类标记 5 处，无 2026-11-02 新裁决",
        "仍成立",
        "—",
    ),
    "A41": (
        "ls scripts | grep -i nature ⇒ 只有 _scan_nature_claims.py；.githooks/pre-commit 与 scheduler.py 内 nature 0 命中"
        "（未接 Stop 钩子）",
        "仍成立",
        "—",
    ),
    "A134": (
        "grep -rli delist src scripts ⇒ 30 个代码件（全是退市风险判定/因子）；<EXCLUDED_DATA_ROOT> 顶层无 delist 数据集"
        "⇒ 外部退市收益源仍无落盘",
        "仍成立",
        "—",
    ),
    "A26": (
        "① 与 A38 同一句「口径未定」（见 A38 行）；② .env 20 个键名逐个列过，无 IWENCAI；③ 本笔未单独复核（⛔ 不据此判）",
        "仍成立",
        "—",
    ),
    "A27": (
        "scripts/defect_claim_gate.py 现读：_CLAIM 元组逐字仍 = 10 个词（缺陷/故障/停摆/失效/死代码/死分支/坏了/异常停/"
        "生产问题/正在发生的问题），与 2026-09-27 记录相同 ⇒ 判据形状未变",
        "仍成立",
        "—",
    ),
    "A62": (
        "⭐ **两半都要读，缺一半就会读反**（team-lead 2026-11-02 裁决 ⑥）："
        "**半①**：`sigma_eta` 在 `src/` **13 行 / 15 次出现**（⚠ 单位不同：行 vs 出现），**全部**在 `src/simulation/d5_execution_gate.py` 自身（该文件 443 行）；"
        "**半②**：`src/` 里**零处**给 `D5ExecutionGate` 传 `sigma_eta` —— `D5ExecutionGate(` 在 `src/` **0 次实例化**、关键字实参 `sigma_eta=` **0 处**"
        "（AST 扫 `src` + `tests` + `logs/tmp` 共 **16,378** 个 `.py`：形参/关键字实参名为 `sigma_eta` 的 **6 处** = `tests/test_d5_execution_gate.py` 4 + `logs/tmp/_a61_criteria_evidence.py` 2，`src/` **0**）。"
        "⇒ 只留半② 会让下一个读者以为「src 里根本没有 sigma_eta」；只留半① 会以为「已经接上了」",
        "仍成立",
        "—",
    ),
    "A80": ("今天 2026-11-02 < 触发点① 2027-03-31；末块 01:24 三段式 ②③ 标「结清」", "仍成立", "—"),
    "A87": ("到期点 ≈2028-08 未到；格内记日历上界 2026-12-31 ≪ 2028-08；末块 01:24 三段式逐字未变", "仍成立", "—"),
    "A71": (
        ".githooks/pre-commit 与 scheduler.py 内 industry / delist / report_date 0 命中 ⇒ 该优化未落",
        "仍成立",
        "—",
    ),
    "A70": ("8 类载体（§9.1）扫 `预注册` ⇒ **4 处**（`check_pending.py:1310` 2 处 = 到期哨兵接线注释；`defect_claim_gate.py:124` 2 处 = 「冻结预注册窗口」的歧义词讨论）；"
            "⚠ 首版「预注册 0 命中」**为假**。改问那个登记簿本身：`docs/v3-preregistry.jsonl` 现 **9 条**"
            "（append-only + 链式哈希，最近 2026-10-09），**没有**「权重格／做空／排除高组形态」任何一条 "
            "⇒ 两件设计项**仍未立预注册**（`pre-commit:182` 另有 `test_prereg_due_sentinel_is_wired` 锁接线）", "仍成立", "—"),
    "A68": ("格内仍只有『待办（2026-09-24 登记）』＋一条复核指针（末块 01:24 逐字）⇒ 完成定义仍缺", "仍成立", "—"),
    "A66": ("审计 D12 逐字「条目没有任何一句给出『这 25 项算什么状态才叫做完』」；格内未见补上的完成定义", "仍成立", "—"),
    "A114": ("02:14 裁「归 (b) 改口径」；末块 01:29 逐字未变；8 类载体（§9.1）扫 `一手核验` ⇒ **0 处**，"
             "`作用域` 3 处分在两个文件，均无关（`lessons_gate.py:40` 分类标题 / `defect_claim_gate.py:735` 注释）"
             " ⇒ 无载体把「作用域写进汇报」变成判据。⚠ 首版「该条 0 命中」**没写扫什么串** ⇒ 不可证伪，已替换", "仍成立", "—"),
    "A118": (
        "**读全，⛔ 不是窗口**：`docs/backlog-master-20260917.md:313` **整行 13,795 字符**（5 格；状态格 **13,119** 字符，内含格式标记 1,188 个 `*`（594 对 `**`）· 424 个反引号 · 2 对 `__` · 23 个 `<br>`）"
        "⇒ 去掉格式标记并归一化空白后 **11,423 字符逐字读完**（首 0 → 末 11,423，中间 ⛔ 无未读段；非空白字符与原始格**逐字一致**，差异只有那些标记与空白）。"
        "**末段 2026-11-02 01:53 逐字**：「拦它的仍是 D12 族级口径」「⭐ 本条落桶 (b) 已挂起，⛔ 不可收口」「本行格内逐字「⛔ 不是可闭条目」未动」；"
        "往前各段口径一致：10-31「⛔ 不翻首标记（仍 ⏳）」· 10-02「「不翻标记」这个结论【不变】…那是一个族级口径决定，⛔ 不是这一行能单方翻的」· "
        "09-30「阻塞原因从『无做完判据』精确到『FACT=D12 口径缺口』」· 首行「无做完判据 ⇒ 按本仓 D12 口径它结构上关不掉」"
        "⇒ **口径决定仍在、仍未定，前提成立**。"
        "另一腿：`git show HEAD:backfill_money_standalone.py` ⇒ 111 行，第 9 行逐字含「本脚本**没有每日 08:30 的调度**」（含星号）⇒ 01:53 换上的内容锚成立；旧两个 hash 锚 rc=128（历史被重写）。"
        "⚠ 量具订正：我先前按**不含星号**的字串 grep 得 0（假阴），已用含星号原字串改判",
        "仍成立",
        "—（账本末段自述**落桶 (b) 已挂起**；⛔ 收口权在 D12 族级口径，不在这一行）",
    ),
    "N5": (
        "⭐ **按新口径重判**（team-lead 2026-11-02 裁决：判读**只作用于 `前提：` 标签下的句子**）。"
        "本行 `前提：` 原句逐字：「① 生产者 A95 的内存条件未成立（4,202.5 MB < 约 5 GB 增长）② 零消费者 ③ 未接线 ⇒ 会再停更」。"
        "**半① ⇒ 已不成立**：今日现测 `Get-CimInstance Win32_OperatingSystem` ⇒ 可用物理内存 **9,512.5 MB / 16,064.5 MB**，"
        "且 10-31 记下的两个阻断进程 `Get-Process -Id 4996,17888` ⇒ **0 命中**；按格内自己写的数值判据（free < ~5 GB 才算「未成立」）⇒ 条件已成立。"
        "⚠ **诚实边界**：这只证「记下来的那条数值判据满足了」，⛔ **不证**「`factor_env_map.run()` 一定跑得完」——"
        "A95 的一手实测是「9 分钟涨到 ~5 GB **且仍在涨**」（未收敛）。本笔改的是**前提的真假**，⛔ 不是「现在可以跑了」。"
        "**半② 零消费者 ⇒ 仍成立**：`grep -rl factor_env_map --include=*.py src` ⇒ 3 文件全是注释/登记行 = 真消费者 0；"
        "按数据文件路径扫 src+scripts+tests 只有生产者自身 `open(JSON_PATH)`；`tests/` 下 3 个文件只 `import` 取常量（`CANDIDATE_FAMILY` 等）⛔ 不读 JSON。"
        "**半③ 未接线 ⇒ 会再停更 ⇒ 仍成立**：唯一自动化 `scripts/_run_envmap_detached.bat`（mtime **2026-09-11**）跑的是 `run` ⛔ 不是 `md`；"
        "`Get-ScheduledTask` 匹配 envmap = **0**（正控 ConceptBoard = **1** · 总 **221** ⇒ 查询非空）；"
        "产物 `.json` / `.md` **同 mtime 2026-10-17 14:33**（16 天没动）⇒ 失效形态一个字节没变。"
        "⚠ **下面这段 ⛔ 不参与前提判定**（A143 同族形状：它挂在**补救/机制描述**域，⛔ 不是 `前提：` 句）："
        "`src/agent/factor_env_map.py:660 def write_md()` · `:684 elif cmd == \"md\"` · `:18` docstring 逐字"
        "「`md` 只从 JSON 缓存重建 .md(⛔ 不重算因子)」⇒ 「**没有入口**能从 JSON 重建 `.md`」这句为真，"
        "但它是**处方/机制描述** —— 上一版我把它当成前提的一半、才生出「已不成立」那个候选。"
        "⚠ 条目自己的判据（`grep -rln factor-environment-map …` 命中 > 1）今天可被一句 **docstring** 满足 ⇒ 已失去分辨力",
        "前提为假（半①）· 半②③ 仍成立",
        "半① 已销（内存条件今天满足）⇒ 从前提里划掉；**仍不可收口**：半②（零消费者）与半③（未接线）都还在。"
        "下一动作 = 给 `md` 找一条**生产者/调度路径**（或退役），⛔ 收口权在主会话",
    ),
    "N6": ("计数单位已定（or 0 字面）。8 类载体（§9.1）扫 `or 0` ⇒ **12 处**：`check_pending.py` 7 处**代码字面**"
           "（`_r[1] or 0` 一类）· `backup_task.bat:41` 1 处 REM 逐字「the `or 0` fabrication class lives THERE」"
           "并**每日**跑 `data_integrity_sentinel.py --table stock_daily --days 3`（OBSERVE，无 `--strict`）· "
           "`_fcup_job_heartbeat.py` 1 + `_fcup_job_postcheck.py` 2（期货线脚本的 `or 0`）· `pre-commit:351` 1 处是「for 0」**子串** ⇒ **数据面**有日度量，**代码面**仍无「哪一类 or 0 算缺陷」的判据"
           "（首版「0 命中」为假）", "仍成立", "—"),
    "O4": (
        "自动通路域全列（6 Claude 钩子 · 39 计划任务 · .githooks · scheduler.py · watchdog_hidden.vbs · 启动目录）后："
        "仓内 LastTaskResult 仅 3 处且**全是注释/提案**（gap53_slices_proposal.py:67 是「改看产物」的提案 · "
        "optimize_db.py:552 与 _ask_deepseek_3decisions_20261001.py:35 是旁证）⇒ 无脚本读任务返回码；"
        "`Get-ScheduledTaskInfo -TaskName FinAgent_ConceptBoard` ⇒ LastTaskResult=0（该任务确实报成功）",
        "仍成立",
        "— ⚠ 首版证据（.githooks/scheduler.py 内 0 命中）域选错：LastTaskResult 是**计划任务字段**，在那两个文件里不可能出现",
    ),
    "T4": (
        "src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True · :28 FAST_TRACK_ACCOUNTS = "
        "{'main_paper','portfolio_2'} · :187 短路",
        "仍成立",
        "—",
    ),
    "4": (
        "**两条通道**（team-lead 2026-11-02 指出 AST 漏裸调）：① **AST 全仓**（2,400 个 .py，语法错 13）扫 "
        "Call(func 的 id/attr == 'seed') ⇒ 5 处：np.random.seed×2 · random.seed×2 · "
        "factor_registry.py:657 的 `print(seed())`（本模块 __main__）；"
        "② **from-import 通道**（`from … import seed; seed()` 这种裸调 AST 抓不到）："
        "全仓 `from src.agent.factor_registry import` ⇒ **5 处文本命中**，其中 2 处写在注释/文档串里 "
        "⇒ **真 import 3 处**（`scripts/check_summary_consistency.py:34` · `logs/tmp/_probe_dead2.py:10` · "
        "`logs/tmp/_a11_7_fix_wording_20261009.py:14`），**没有一处导入 `seed`**"
        "（`check_summary_consistency.py` 里 \"seed\" 只出现 1 次 = 第 6 行**注释**）"
        "⇒ **无外部调用者**。⚠ 两条通道口径都写在这里，下一个人照抄不会再漏裸调那一种"
        "（首版只在 src/ 内做文本 grep，会漏跨行/别名/裸调）",
        "仍成立",
        "—",
    ),
    "14": (
        "grep -rn futures_minute --include=*.py . ⇒ 1,004 文件（logs/ 964 · scripts/ 29 · tests/ 3 · docs/ 7 · src/ 1）；"
        "scripts/ 下 2026-10-09 起一批**研究消费方**直接 SELECT 该表：entry_scan.py:76,84 · entry_scan2.py:70 · "
        "entry_timing_test.py:75,84 · signal_timing.py:65 · slippage_check.py:63,69 · true_oos3.py:62,74 · "
        "night_vs_day.py:81 · real_cost.py:70 ⇒ 均**不在**条目自己列的「生产者 + data_source_registry + "
        "longrun_sentinel + 重复序列扫描」名单内",
        "已不成立",
        "对象句「无人消费」已假（三段式的「未立项」未见立项：factor_registry.py 无 futures 条目）⇒ 进【立项 or 退役】裁决（用户）；⛔ 本笔不改首标记",
    ),
    "16": (
        "⭐ **拆两半（前提是「且」连接的合取）**。**半①「cadence 未写进代码」⇒ 已不成立**："
        "`scripts/freshness_sentinel.py:179` `observation_sentiment` · `:181` `observation_daban_opportunity`"
        "（两条都在 `RULES`，`tol=0`）· `:381` `observation_plate_boom` 在 `EVENT_GATED`；"
        "回归锁 `tests/test_observation_cadence_16.py`（`wc -l` = **140** · **6,544 B**）自己的 docstring 逐字「这两件事今天**已经**在 "
        "`scripts/freshness_sentinel.py` 里成立了（`RULES` 三行 tol=0 · `EVENT_GATED` 一行）」+ 双向夹逼两个用例；"
        "**这条锁我跑了两臂**（解释器 `C:/…/Python311/python.exe`，pytest **9.1.1** —— ⚠ 默认那个 `python` 是 3.14 且没装 pytest，"
        "⛔ 不代表本机跑不了）：真脚本 **5 passed · rc=0**；再用 `logs/tmp/_oi_exec/_make_bad_sentinel.py` 造坏副本"
        "（`tol` 0→1 + `plate_boom` 塞进 `RULES`，两处各命中 1）⇒ **3 failed / 2 passed · rc=1**，"
        "红的正是「落后 1 个交易日却判 OK」那条**放松方向**。"
        "**半②「2026-10-08 未回填」⇒ 仍成立**：只读 `mode=ro` 实测 10-08 —— `observation_sentiment` **0** · "
        "`observation_daban_opportunity` **0** · `observation_plate_boom` **0**，而 `stock_daily` 10-08 = **7,092** 行"
        "（另 `observation_overseas_macro` 10-08 = 1 行，⚠ 它不在前提点名的 3 张里）"
        "⭐ **按新口径重判**（team-lead 2026-11-02 裁决：任何一半仍成立 ⇒ ⛔ 不许记 `已不成立`；"
        "有半假 + 活还在 ⇒ `前提为假（半X）· 半Y 仍成立`）：本条前提是 `且` 连接的**合取**，半① 假、半② 真 ⇒ 整条**活还在**，"
        "落 `前提为假`，⛔ 不落 `已不成立`（上一版把它塞进「已不成立」= 对一个读者等于「可关格」，而 10-08 仍未回填）",
        "前提为假（半①）· 半② 仍成立",
        "前提句里只剩半②（「2026-10-08 未回填」）仍成立；半①（「逐表 cadence 尚未落成配置」）已被今天的代码 + 双向夹逼回归锁证伪。"
        "下一动作 = 回填 10-08 三张表（⚠ 写库须用户点名，⛔ 本笔不写）；⛔ 本条不可收口",
    ),
    "17": (
        "通路② 去问「判据该住的那个文件」：scripts/freshness_sentinel.py 的 RULES 里 pre_gate_signals = "
        "('pre_gate_signals','date',0,…)（tol=0）· 全文无 09:30 / 盘前豁免 ⇒ 本行字面判据"
        "（最新交易日存在且 ≥40 行 **+ 盘前豁免**）仍缺；首版只在 .githooks/scheduler.py 里 grep，那两个文件本来就不放表级判据",
        "仍成立",
        "—",
    ),
    "24": (
        "scripts/_cost_rerun_results.json mtime 2026-10-05 22:28；downstream_gate_W59 = {state: false, "
        "false_due_to: [capacity_min_amount_falsified(C13)]}",
        "仍成立",
        "—",
    ),
    "27": (
        "ast 求值 src/agent/scheduler.py：SCHEDULE = 19 元素 · EVENT_BUDGET_MIN = 19 键（本笔现算，⛔ 用 ast 不用正则）",
        "仍成立",
        "—",
    ),
    "40": ("别名行，结论全在 O4（见 O4 行）；02:14 裁「以 O4 为准」仍在", "仍成立", "—"),
    "45": (
        "**2026-11-02 两通路换跑（team-lead 读穿后授权；⛔ 不改被跟踪脚本、⛔ 不覆盖生产产物）**："
        "① `Python311 -X utf8 scripts/pead_check_closure.py --selftest` ⇒ **5/5 [OK] · rc=0**，且 "
        "`closable` 与 `blocked` **两个方向都出现**（`双向都变 = True`）⇒ 判决函数⛔ 不是恒真。"
        "② 重跑改道：import 后**只把 `m.OUT`** 指到 `logs/tmp/_closure/check_closure_audit_rerun.json`（其余 33 个模块属性原样、⛔ 未改本体）"
        "⇒ rc=0；`cmp` 生产产物 ⇒ **rc=0（逐字节相同）**，sha256 双双 = `14a90bd9…52d409`。"
        "产物里 `D_q3d_conclusion` **逐字复现**本节前提那一句；`D_q3d_routes` 里 `sse_queryCompanyBulletinNew` n=0/status=`not_verified`、"
        "`D_q3d_rule_route` = `not_verified` ⇒ 前提说的「2 条未核」在读数里可见。"
        "⚠ 同一次里量到：运行前后生产产物 sha 与 mtime（`2026-11-02 02:06:14`）**均未变** ⇒ 改道确实只落在 scratch。"
        "⚠⚠ 另一条**我自己的**记录：那个 mtime 不是我上一轮写的 `01:07`，而是 **02:06:14** ⇒ **今天确有一次直跑覆盖过这个被跟踪产物**"
        "（来源本笔未核）；本次改道重跑与它**逐字节相同** ⇒ 净变化为 0，但**「写过」这件事是真的**。",
        "仍成立",
        "—",
    ),
    "53": (
        "logs/tmp/_mc4/_probe_w42_55_20261101.py rc=0：S1 = 324 − 191 = 133 ≠ 0；money 3380/5251 = 64.37% ⇒ S2 必红",
        "仍成立",
        "—",
    ),
    "55": (
        "同一 probe rc=0：money 覆盖率 64.37% ≥ 门槛 ⇒ 仍靠「任何数字」兜底；两套口径仍在格内并存",
        "仍成立",
        "⚠ 前提一侧「97 处经典边角点读」在本账本只有我们自己那一处出现（见 §5），无源可溯",
    ),
    "56": ("审计逐字「不许 close」；无对照组/无基准 ⇒ 判据不可算（本笔未找到任何对照件）", "仍成立", "—"),
    "57": ("09-28 裁的是粒度（决策时刻可见性），补 750 轮转分批未决定；.githooks 与 scheduler.py 内 750 0 命中", "仍成立", "—"),
    "60": (
        "gh auth status ⇒ rc=1「You are not logged into any GitHub hosts」；~/.config/gh/hosts.yml 与 "
        "AppData/Roaming/GitHub CLI/hosts.yml 均不存在",
        "仍成立",
        "—",
    ),
    "95": ("7 项合一行、拆行归人判：末块 01:25 三段式逐字未变，格内无拆行动作记录", "仍成立", "—"),
    "123": ("审计 D13 未判：docs 内无「哪些已被删」的判定件；末块 01:26 三段式逐字未变", "仍成立", "—"),
    "127": ("该行 10-07 的 append 已自证「2 处已修完」；用户 2026-10-31 裁决在格内", "仍成立", "—"),
    "106": (
        "⚠ **前提 ③ 的「那张表实测没有任何 920 行」为假**：只读 SQL（`mode=ro`+`query_only=1`）`daily_basic_monthly` "
        "`ts_code LIKE '920%'` = **12,670 行 / 341 个 ts_code**（2020:6 · 2021:166 · 2022:1,267 · 2023:2,461 · 2024:3,009 · 2025:3,255 · 2026:2,506；"
        "2020-07-31→2026-08-31；**12,670/12,670 全是 `.BJ`**）。⚠ 前提 ⑤ 那条触发查询 `WHERE code LIKE '92%'` **跑不了**"
        "（`OperationalError: no such column: code`）⇒ 它**永远不可能变成 >0**。⚠ 前提 ⑥「影子清单未出」**为假**：本行 2026-10-06 的 append 已给出"
        "影子清单（调用点/次数/参数/账户/修复前后行为），并落在 `logs/tmp/_row106_shadow_list.md`（4,685 B）。"
        "三处代码仍在（**行号已漂**）：`execution_pipeline.py:53`（前提写 :51）· `zzshare_client.py:61`（写 :54）· `backfill_money_flow_sina.py:45`（写 :43）。"
        "「今天零影响」这个**结论**仍成立，但理由不同：`exec_positions` 10 行、`symbol LIKE '92%'` = **0**（⚠ 前提/10-06 都写 9 行，今天 10 行）。"
        "⚠⚠ **诚实标注（team-lead 2026-11-02 ⑤ 指出的形状）**：上面这三条**本行 2026-10-06 的 append 已经逐字写过**"
        "（该段在 `status` 格字符 **50,936** 起：「SELECT … WHERE code LIKE '92%' ⇒ 实测 OperationalError」·「`ts_code LIKE '920%'` = 12,670，12,670/12,670 全是 `.BJ`」·"
        "「③ 影子清单」）⇒ 本笔的贡献是**复算复现**（只读 SQL 得到同一读数 + 读到影子清单文件在盘），⛔ **不是新发现**；"
        "「前提为假」这个判决也不是新判 —— 该 append 的标题就写着「订正本行 10-05 那笔的依据」",
        "前提为假（结论仍立 · 理由待换）",
        "⚠ **判决词按 team-lead 2026-11-02 的口径**：前提里有两句假话 + 一条永远不可能为真的触发条件，但**本条要得出的结论（暂不修）仍立** ⇒ "
        "⛔ 不写成「已不成立」（那个桶在读者眼里 = 这条不用再做 / 可关格），也⛔ 不计入「翻」的条数。"
        "下一动作 = 前提句按本行 2026-10-06 的 append 重写：「缺陷真 · 数据齐（12,670 行）· 键错（`.SH` vs `.BJ`）· 今天零影响（exec_positions 920 = 0）· 影子清单已出」；"
        "⛔ 不改本条自己的三分（仍「暂不修」）",
    ),
    "115": (
        "⚠ 旧证据量的**不是这个对象**（它量的是「回测侧 COOLDOWN 0 处」）。真载体 = `tests/test_threshold_drift_guard.py`"
        "（**216 行 / 11,247 B**）：`:154` `test_declared_coupling_money_flow_cooldown_equals_cache_ttl` · "
        "`:188` `test_remnant_cooldown_constants_are_single_definition`（`_SINGLE_DEFINITION` 元组 **5 名**，含 `RESTART_COOLDOWN` / "
        "`BAN_COOLDOWN_SECONDS` / `_CB_COOLDOWN`）· `:207` 自证 `test_selfproof_the_definition_scanner_catches_a_copy`；"
        "当场跑 `Python311 -m pytest tests/test_threshold_drift_guard.py -q` ⇒ **10 passed · rc=0**（rc 取自完整跑完那一次，⛔ 非管道）"
        "⇒ **半②「COOLDOWN 族仍未做」为假**：它 2026-09-27 12:3x 那个 append 已锁上，11-01 17:35 又把被取代的那句引了回来"
        "（与本行 cc1c784 记的是**同一个机制**：append-only 行从头读必撞最早那句）",
        "前提为假（半②）· 半① 仍成立",
        "⚠ **两半分开写，⛔ 不合并成「本条已解决」**："
        "**半① 仍成立** —— `_UTIL_TOL` 族确实已带回归锁（`test_util_tol_follows_param_tuner_source` · `test_gate2_exposes_tolerance_and_units` 均在且绿）；"
        "**半② 为假** —— `COOLDOWN` 族已于 **2026-09-27 12:3x** 锁上（同一个测试文件 `:154` / `:188`，当场 **10 passed · rc=0**）。"
        "下一动作：前提删掉半②，保留「① `_UTIL_TOL` 族已带锁 ② COOLDOWN 族已于 2026-09-27 锁上 ③ 剩下的只有『⬜ 该换成什么标记』这条取舍 + 审计 K5 由用户解除」；"
        "⚠ 这**不等于**本条可 close：审计 K5 否决仍由用户持有（逐字「⛔ 不 close」）",
    ),
    "A139": (
        "① `fix_meta()` 的 docstring 逐字在 `logs/tmp/_mc4/_eval_magnet_arm.py:183`：「⛔ 别去改引擎（字节冻结、多臂共用）；在产物里加可复算的字段并显式挂上警告」。"
        "② **104 已复算**（`json` 逐件读键）：`logs/tmp/_mc4/_ruler_runs` **136 个 json**，其中 `kind` 107 件；`corpus_n`/`sub_axis`/`expect_n`/"
        "`engine_label_warning` 各只出现在 **3 件**、`ids_file` **0 件** ⇒ **107 − 3 = 104 件**全部缺席那五个字段 ⇒ `fix_meta()` 从未作用在它们身上。"
        "③ 消费者：`docs/marathon/distill_face_reading.py:240` 与 `logs/tmp/_mc4/_triple_compare_ruler3_20261022.py:163` 读 `kind`，"
        "两处都**逐字写着它不作判据**（后者：「⚠ `kind` 只作**旁证打印**，⛔ 不作判据」）",
        "仍成立",
        "「254 个 .py 引用 `_ruler_runs`」本笔复算 = **274** 个（⚠ 数变了，⛔ 未查是哪 20 个新增的；不影响「消费者 0」—— 消费者的判据是**读 `kind` 的**，不是引用目录的）",
    ),
    "A140": (
        "**判决撤回（team-lead 2026-11-02 指出，我复核后同意）**：我上一轮把「0.0 字面量在产物里」当成新发现 ⇒ 错。"
        "本行**第 1 句**（字符 60）就写着「产物把两个 p 存成字面 `0.0`」，字符 253/295 逐字段点名，状态格（字符 630）写着「⏳ **未收口**（…`0.0` 字面量仍在产物里）」，"
        "11-01 已按新判据重判「**可做**」，依据 = **2 处活实例**。⇒ 这条**不是翻**。\n"
        "  **前提里仍成立的部分（本笔实测）**：① 守卫**仍在且仍失明** —— `_apply_s37_cell_20261027.py:218`（前提写 :217，而 :217 是 `ro[\"p\"] = p`）"
        "`if not isinstance(p,(int,float))` ⇒ `isinstance(0.0,(int,float))` = **True**；用对象自己的函数喂靶 `_cell_from_p({\"p\":0.0})` ⇒ **\"B\"**"
        "（对照 0.320281→**D** · 0.03→**C**）。② 「**今天**不触发」成立 —— v5 applier **拒绝重跑**（见下 ③ 的 append-only 守卫），今天盘上没有任何程序在消费它。"
        "⚠ 一条**按时间切**的实测，两边都对：`VERDICT_CELL_V5.json`（`_when` 2026-10-27 12:12:04）的 `readouts.p` = **0.0**，"
        "那是 `decide_v5 → V3._k_and_p` 从 `arm[\"K_measured\"][\"vs_teacher\"][\"p_student_gt_teacher\"]` **读出来**的 ⇒ 它**曾经**是消费者；"
        "而今天它不再是（OUT 存在 ⇒ `:227-229` 直接 rc=2）⇒ 「消费方 = 0」按**今天**读成立，按**历史**读不成立。\n"
        "  **我上一轮的两处过度陈述（已订正）**：① 我把「已经触发过一次」写成「今天触发」；② 我说前提里「:124 夹具」是把夹具当运行路径 —— "
        "⚠ 这一句**仍然对**（`:124` 的 `_arm()` 在 selftest 里，⛔ 不在 main 里），但它**不影响**「今天不触发」的成立。\n"
        "  **本轮新增的一层（team-lead 提供，我复核到原文）**：机制 = **`round(p, 6)`** —— `scripts/_arm_verdict_20261027.py:276-281` 逐字"
        "「原来 `round(p, 6)` 会把 6.589e-08 舍成 **0.0** … ⛔ 不四舍五入」；产物 `ARM_VERDICT_V5.json` 实测 mtime **2026-10-27 12:12:01**、"
        "两个字段仍是 **0.0**（`p_arm_gt_base` / `vs_teacher.p_student_gt_teacher`，b=114 c=47 n=906）⇒ **修好的代码没有重新生成过产物**；"
        "而 `_apply_s37_cell_v5_20261027.py:227-229` 是 `if out.exists(): ⛔ …已存在 ⇒ 不覆盖（append-only）` ⇒ "
        "**append-only 守卫把一个已知错误值冻结在盘上，产物再也修不好**。这才是本条该补的那一层",
        "仍成立",
        "① 本轮**不改判决**，只把「代码已修 ≠ 产物已修，而这里的守卫让产物永远修不好」写进本条；"
        "② ⛔ 不改 `ARM_VERDICT_V5.json`（历史判决件，改写破坏可复现性）；处置归用户（11-01 判「可做」的那件事）；"
        "③ ⭐ **更深的一层（team-lead 2026-11-02 ①，我复核到行号）**：`n_paired` / `b` / `c` / `p` 四个数在 `_apply_s37_cell_20261027.py` 里"
        "**全是 `vt.get(...)` 读产物字段**（`:204` / `:214` / `:215` / `:216`），**生产通路从不重算**；"
        "而**没有任何一处检查 `p` 与 `(b, c)` 是否自洽** —— `b=114 · c=47` 的符号检验精确值 = **6.589e-08**（本笔现算，双侧 1.318e-07），"
        "这个数**不可能等于 `0.0`**（精确二项分布在 b=114 处的尾部概率恒 > 0），"
        "可 `p = 0.0` 就这么一路绿灯落到了**格 B**。⇒ ⛔ 这比「守卫对 float 失明」更硬：**即使守卫修好，只要没人拿 (b, c) 复算 p，一个不可能的数照样能过**。"
        "⛔ 本笔不改那个 v3 判决件；这一句只 append 进本行的动作格",
    ),
    "A141": (
        "自动通路域全列（6 Claude 钩子：SessionStart×3 / Stop×2 / UserPromptSubmit×1 · 39 个计划任务（21 非期货） · "
        ".githooks/pre-commit · scheduler.py · watchdog · 启动目录 FinAgent_WebServer.lnk）后 grep「含口径罚分 / −12 必带」载体 ⇒ 0；"
        "⇒ 无自动通路在守（首版只查了 .githooks 与 scheduler.py 两个文件）",
        "仍成立",
        "—",
    ),
    "A142": (".githooks 与 scheduler.py 内「41/58」0 命中 ⇒ 两个口径仍在，未上通路", "仍成立", "—"),
    "A143": (".githooks 与 scheduler.py 内 margin / σ 0 命中（docs 57 个文件提到「判决行」= 正因为没有强制）", "仍成立", "—"),
    "A144": (
        "⚠ 半① **为假**（⛔ 不用那个会被读成「可关格」的词）：`docs/research/marathon-20261102/CENSUS-samecorpus-seed-pairs-20261102.md`（**14,375 B** · 2026-11-02 02:56:45 · "
        "产出件 `scripts/s14_arm_census.py` rc=0）已落盘同语料异 seed 的臂对普查：分组键 = 语料 sha + n_train + 配置指纹（⛔ 不含 seed），"
        "**4 组里 2 组含 ≥2 个不同 seed**；组 A 三条腿 92.694/92.785/92.237 % ⇒ 块间 sd **0.294 pt**（df=2）、单臂 σ ≈ **0.208 pt**；组 B 4 条腿 / 3 个 seed、5 对异 seed。"
        "⇒「训练侧噪声**零读数**」为假（读数已在盘）。半② 仍成立：组 B 的 `arms_v6_20261030/s20261019` 与 `arms_v6_r1_20261031/s20261019` 是同 seed 的 A/A 复本，"
        "acc 逐位相同（1,009/1,095 = 92.146 %，Δ = **0.000 pt**）⇒ 评测侧可复现性有读数。"
        "⚠ 旧证据是**按文件名扫** `logs/tmp/_mc4` ⇒ 正是「grep 只在你猜对了词时有效」那个形状（普查是按 `STATE.json` 的 `(seed, 语料 sha, n_train, 配置指纹)` 分组）",
        "前提为假（半①）· 半② 仍成立",
        "⚠ **保守读法（team-lead 2026-11-02 指定）**：只到「**读数已有**」，⛔ 不到「动作已做」。"
        "**原句逐字（`ledger` A144 的最后一个「前提：」段）**："
        "「前提：训练侧噪声零读数 —— 要另立同语料同超参不同 seed 的两臂；评测侧可复现性已有读数；谁能解：主会话（02:14 裁「待执行 · 归主会话」）；"
        "判据：两臂各出一次读数并落盘（⚠ 只标「仅评测侧可复现性」的引用在臂跑出来之前不算覆盖训练侧）。」"
        "⇒ 本笔只证到「**读数**已有」（普查用的是**既有**臂），⛔ 没证「**另立**的两臂已跑」。"
        "下一动作 = 把前提改成「训练侧噪声**已有读数**（既有臂普查：组 A σ≈0.208 pt；组 B 5 对）· 评测侧 A/A 复本 Δ=0」"
        "并**保留**「另立两臂」作为待办（保守读法下它没有被销掉）；02:14 那条「引用带定语」的裁决照旧",
    ),
    "A145": ("断言已作废。8 类载体（§9.1）扫 `seed` ⇒ **0 处**；`量级` 3 处全在 `scheduler.py:219` 同一行的负载注释（非判据）"
             " ⇒ 「单 seed·单量级」仍无自动通路。⚠ 首版「内 0 命中」**没写标记** ⇒ 不可证伪，已替换", "仍成立", "—"),
    "A146": (".githooks 与 scheduler.py 内 906 / 去重率 0 命中 ⇒ 三个数未固定上通路", "仍成立", "—"),
    "A147": (".githooks 与 scheduler.py 内 ICC / design effect 0 命中", "仍成立", "—"),
    "A148": (".githooks 内 enum 仅 1 处（:518 注释里的 enumerates）；scheduler.py 0 ⇒ 未给受约束参数配 enum", "仍成立", "—"),
    "A149": (".githooks 与 scheduler.py 内「条款分桶」「对照」0 命中", "仍成立", "—"),
    "A153": (
        "ast 求值 scripts/mc4_qlora_train.py:77-84 CONFIGS：probe/full 各 9 键，异 6（alpha/dropout/epochs/lr/r/seq）、"
        "同 3（grad_accum/seed/warmup_ratio）⇒ 8（去 seed）与 9 两个分母都对",
        "仍成立",
        "—",
    ),
    "A154b": ("—", "仍成立", "—"),
    "A157": ("8 类载体（§9.1）扫 `单变量` ⇒ **3 处**，全在 `check_pending.py:42` 的 `CRITIQUES`"
             "（每会话 SessionStart 打印的**自问清单**，无退出码、不阻断）；其余 7 类 0 处"
             " ⇒ 「只动极性的单变量题面臂」仍未设计（⚠ 首版「单变量 0 命中」**为假**）", "仍成立", "—"),
    "A158": (".githooks 与 scheduler.py 内「三句」0 命中", "仍成立", "—"),
    "A159": (".githooks 与 scheduler.py 内「探索」0 命中 ⇒ 标签无自动通路", "仍成立", "—"),
    "A160": ("8 类载体（§9.1）扫 `预注册` ⇒ **4 处**（`check_pending.py` 2 · `defect_claim_gate.py` 2，均为注释）；⚠ 首版「0 命中」**为假**。"
             "预注册面在盘（`src/agent/preregistry.py` + `docs/v3-preregistry.jsonl` **9 条** + "
             "`docs/mc4-exam-v3-prereg-20261019.md` 15,853 B），但**采纳** v3 所要的「重新预注册」**未见**对应条目 "
             "（⚠ 文档面 `docs/` 下 123 份 `*prereg*` 文件（.md 101）未逐读 ⇒ 只到「未见」，⛔ 不是「确认没有」）", "仍成立", "—"),
    "A161": (".githooks 与 scheduler.py 内「13/14」0 命中", "仍成立", "—"),
    "A177": (
        ".githooks 内「白名单」0 次、'whitelist' 2 次且 :169 那句是「whitelist 也有同样的缺陷」的注释 ⇒ 无白名单实现",
        "仍成立",
        "—",
    ),
    "A178": ("git log -1 -- src/agent/orchestrator.py ⇒ 480ac128 2026-10-08（此后无改动）", "仍成立", "—"),
    "#80": (
        "scheduler.py `get_status` 里逐字有注释「backlog #80 存活探针 + 「该跑没跑」」并暴露 loop_stuck / missing_today / "
        "heartbeat_stale_sec（:1180-1187）；`_stuck_events`（:1063）2026-10-01 用 `_started_at` **替换 24h 上界** ⇒ "
        "「单事件卡 >24h、而循环仍在推进」现在**照报**；回归 `pytest tests/test_stuck_events.py "
        "tests/test_stuck_events_crossmidnight.py` ⇒ **27 passed · rc=0**（Python 3.11.9）",
        "已不成立",
        "对象「缺失的存活探针」已存在 ⇒ 进【核销 or 指出仍缺的那一半】裁决；⛔ 本笔不改首标记",
    ),
    "W59": (
        "sqlite3 ro：SELECT COUNT(*),SUM(slippage_bps IS NOT NULL) FROM exec_fills ⇒ 0 / NULL；exec_orders 76 行（纸面账本）",
        "仍成立",
        "—",
    ),
    "W9": (
        "账本 #160 的 done = True；DROP 一列仍属写生产库。旁证：is_analyzed=1 全库 1,739 / 5,251，自 2026-09-11 起 0，"
        "而 news_sentiments 5,251 行情绪分全非空 ⇒ 该列确实已坏",
        "仍成立",
        "—",
    ),
    "W41": ("grep -rl point_in_time --include=*.py src scripts ⇒ 0 文件 ⇒ 旁路 0 命中仍成立；用户 2026-10-07「准」在格内", "仍成立", "—"),
    "W57": ("用户已裁 乙（北向 7 条留 B 档）在格内；41/61 条「都先别动」；无 2026-11-02 新裁决", "仍成立", "—"),
    "W62": (
        ".githooks 与 scheduler.py 内 generated_at 0 命中（自动通路面成立）；②③④ 三个脚本的字段本笔未逐个核（⚠ 标未核）",
        "仍成立",
        "—",
    ),
    "W72": ("curl -s -o /dev/null -w %{http_code} http://localhost:11434/api/tags ⇒ 000 ⇒ ollama 未运行", "仍成立", "—"),
}
ROWS.pop("A154b", None)

# ---------------------------------------------------------------- 断言
live = {it["id"] for s in bs.parse()["sections"] for it in s["items"] if bs.is_open_item(it)}
raw_ids = {r["id"] for r in rows_raw}
assert set(ROWS) == live, f"ROWS 与现盘 open 集不等：多 {set(ROWS)-live} 少 {live-set(ROWS)}"
assert raw_ids == live, f"快照与现盘不等：多 {raw_ids-live} 少 {live-raw_ids}"
assert len(live) == 77, f"open 不是 77 而是 {len(live)}"

NOT = [i for i, v in ROWS.items() if v[1] == "已不成立"]
# ⭐ 第四值（2026-11-02 team-lead 指定）：**前提为假，但结论仍立** —— 合取前提里有一半被证伪时用它，
#   ⛔ 不许塞进「已不成立」：那个桶在读者眼里 = 「这条不用再做 / 可以关格」，而这些条目的活还在。
PARTIAL = [i for i, v in ROWS.items() if v[1].startswith("前提为假")]
CANT = [i for i, v in ROWS.items() if v[1] == "判不了"]
HOLD = [i for i, v in ROWS.items() if v[1] == "仍成立"]
assert len(NOT) + len(PARTIAL) + len(CANT) + len(HOLD) == 77, (len(NOT), len(PARTIAL), len(CANT), len(HOLD))
# 族外口径（⚠ 分母 = 【仍成立集】里的族外，⛔ 不是族外总数 40 —— 翻出去的那几条已经不在这个分母里）
_FAM_IN = 23
_FAM_OUT_HOLD = len(HOLD) - _FAM_IN          # 仍成立里的族外条数
_FAM_OUT_REVIEWED = 26                        # 其中已复核过（≥1 条与前提不同的通路）
_FAM_OUT_UNTOUCHED = _FAM_OUT_HOLD - _FAM_OUT_REVIEWED
assert _FAM_OUT_HOLD == 35, _FAM_OUT_HOLD
assert _FAM_OUT_UNTOUCHED == 9, _FAM_OUT_UNTOUCHED
assert set(NOT) | set(PARTIAL) | set(CANT) | set(HOLD) == live
for i, v in ROWS.items():
    assert v[1] in ("仍成立", "已不成立", "判不了") or v[1].startswith("前提为假"), (i, v[1])
    assert v[0].strip(), i

ORDER = [r["id"] for r in rows_raw]


def cell(x: str) -> str:
    return x.replace("|", "｜").replace("\n", " ").strip()


L = []
L.append("# PREMISE-RECHECK-20261102 —— 77 条 open 项的「前提」现盘复核\n")
L.append(
    "> ## ⚠ 本件与账本状态格当前不一致（账本仍是旧桶）\n"
    ">\n"
    "> 本文件判出的四值**只活在这份文件里**：账本 `docs/backlog-master-20260917.md` 的 77 个状态格"
    "**一个字节都没动**（现盘 4,759,629 B / mtime 2026-11-02 04:33:45）。\n"
    "> ⇒ 拿账本去读，读到的仍是**旧桶**。逐条改状态格要走 `scripts/_ledger_edit.py`，且其中多条还挂着用户待裁 —— "
    "**⛔ 本笔不动**。机器可读的「哪些 id 要改 · **判定**从什么变成什么」另存："
    "`docs/anchor/closure-20261102/_tmp/ledger-cell-changes-20261102.json`（**只是清单，⛔ 不是已执行**）。\n"
    "> ⚠ 该清单只给**判定**这一层：它的 `proposed_status_mark` 全为 `null`，"
    "`status_mark_mapping` 写的是**「未定义」** —— 四值 → 账面**首标记**（⏳/🚧/开/⬜/…）的映射规则**从来不存在**，"
    "缺它 ⇒ **13 格不可落**（⛔ 本笔也不起草这份映射：那是判词口径）。\n"
)
L.append(
    "> 生成时刻：2026-11-02（本文件由 `docs/anchor/closure-20261102/_tmp/build_premise_recheck.py` 生成，"
    "生成时断言 77 条身份与分类计数）。\n"
    ">\n"
    "> **这份文件只回答一个问题**：每条 open 项格内写的那句「前提」，**今天在盘上还成立吗**。\n"
    "> ⛔ 不判收口、⛔ 不写账本、⛔ 不改首标记、⛔ 不 commit、⛔ 不动 `PROGRESS.md` 的桶表结论。\n"
)
L.append("## 0 · 口径（先读这六条，否则下面每个字都会被误读）\n")
L.append(
    "1. **对象集 = 77**：权威 = `python -X utf8 scripts/backlog_status.py` 的 `is_open_item`（"
    "total 622 / done 413 / open 77 / 第三态 132），⛔ 不是我算的数。本文件生成时断言了"
    "「表内 id 集 == 现盘 `is_open_item` 集」且 `len == 77`。\n"
    "2. **本表的「判不了」= 这句前提我量不出**，⛔ **不是**条目自己的三分（可做／不做／判不了）。"
    "两者可以并存：例如 `A109` 的前提（本仓没有「提交前必须全套绿」的强制）**实测成立**，"
    "而它自己的三分是「判不了」（对象是缺失的机制）—— 一格两句话都对，因为量的是两件事。\n"
    "3. **「已不成立」的每一行都带一条可复跑命令**（不是结论）；**「判不了」的每一行都写明缺什么**，"
    "⛔ 没有一条被兜成「仍成立」。\n"
    "4. ⭐ **「命中」⛔ 不等于「被守」**（全文口径，team-lead 2026-11-02 要求提到这里）："
    "本文件所有「N 处命中」量的都是「**这个词**出现在某个载体里」；"
    "而一条判据要成立，要求的是「**主语**是这件事」并且**真的会拦**。"
    "⇒ **判读列才是结论，命中列只是读数**；⛔ 任何「0 处 ⇒ 没有」都必须先过这一条。\n"
    "5. ⭐ **证据格里的数一律是【我自己复算的】**（team-lead 2026-11-02 裁决）："
    "主控口述 / 转述的数字 ⛔ **不进证据格**。凡与盘上读数不一致，本文件只写**我的复算值**"
    "并注明「**与主控口述不一致 ⇒ 以盘上为准**」（实例：§8.1 他口述「22 行」，我按盘上文字复算 = **14 行**）。\n"
    "6. ⭐⭐ **判读只作用于 `前提：` 标签下的句子**（team-lead 2026-11-02 立的通用规矩）："
    "挂在 `判据：` / `补救：` / `谁能解：` / `触发：` 下的句子，**一律不当作前提**，⛔ 不参与四值判定。\n"
    "   - **为什么**：`补救：` 是**处方**，处方不会被「有人没照做」证伪 —— 反例恰恰在证明处方**没有生效**。\n"
    "   - **标本 = `A143`**：格内 `**补救**：判决行固定写 margin / σ` 是处方；它真正的 `前提：` 句是"
    "「判决行固定写 margin / σ，**仍无强制**」。`002424.md:1`「域内 4/4 过门且严格单调」（无 margin、无 σ）"
    "**证实**了这句前提，⛔ 不是证伪。被证伪的是**判据**（词表口径只管「K-906 过」「F-fin 过」两种写法，换个措辞就漏检），"
    "而判据问题在 01:53 / 02:08 已另记。⇒ **`A143` 维持「仍成立」**。\n"
    "   - **同族第二次**：`N5` 上一版把「没有入口能从 JSON 重建 `.md`」（机制/补救描述）当成前提的一半 ⇒ 生出「已不成立」候选；"
    "按本规矩重判后落 `前提为假（半①）· 半②③ 仍成立`（半① 是**内存条件**那句，今天已满足）。\n"
)
L.append(
    "### 前提原句的出处（两种）\n\n"
    "- **三段式块**（69/77）：本线 2026-11-02 01:24–01:29 写进格内的 `前提：…；谁能解：…；判据：…`，取 `前提：` 到 `；谁能解`／`；判据` 之间。\n"
    "- **格内自述句**（8/77）：`A109 · A20 · A38 · A118 · 52 · A153 · W59 · W29` 没有三段式块，"
    "按格内原句用「两标记之间切片」取，起止标记都断言过必须命中。\n"
    "- ⚠ 订正一处：本线早先记的是「11 条无三段式」，实测是 **8 条**（`27 · 45 · 106` 的 `前提：` 写在格内更晚的位置，"
    "`rfind` 能取到）。\n"
)

L.append("## 1 · 77 条逐条（一条一行五格）\n")
L.append("| id | 前提原句（逐字摘，⛔ 不改写） | 现盘证据（命令 + 读数） | 判定 | 若已不成立 ⇒ 下一动作 |")
L.append("|---|---|---|---|---|")


def clip(s: str, n: int = LIMIT) -> str:
    return s if len(s) <= n else s[:n] + "…（后略）"


PREMISE_EXTRA = {
    "14": "〔⚠ 本条**对象句**（描述格，逐字）：`699 万根期货分钟线无人消费(未立项)` —— "
          "下面「判定」判的是**这一句**；三段式那句「未立项 + K1/K8」另见 §7.1〕",
}

_S1_ROWS = []          # ⭐ 落进 §1 表里的 (id, 判定格原文) —— 后面四个桶【从这张表重数】，⛔ 不从 ROWS 抄
for i in ORDER:
    p, _src = premise_of(i)
    if i in PREMISE_EXTRA:
        p = p + PREMISE_EXTRA[i]
    ev, verdict, act = ROWS[i]
    _S1_ROWS.append((i, "**%s**" % verdict))
    L.append(
        "| `%s` | %s | %s | **%s** | %s |"
        % (i, cell(clip(p)), cell(ev), verdict, cell(act) if act != "—" else "—")
    )
L.append("")

L.append("## 2 · 名单（自己断言过）\n")
_KEY = {"已不成立": NOT, "前提为假": PARTIAL, "判不了": CANT, "仍成立": HOLD}
_TOT = sum(len(v) for v in _KEY.values())
# ⚠ 四值必须两两互斥、并集 == 77。⛔ 不许再写成「三个桶相加 == 77 ✓」——
#    本文件上一版就是这么写的：它漏掉 `前提为假`，于是 9 + 6 + 59 = 74 也照样打印「== 77 ✓」。
assert _TOT == 77, _TOT


# ⭐⭐ 自证 1（准则 10 / 32）：四个桶**从 §1 表里的「判定」格重数**，⛔ 不从 ROWS 字典抄一遍。
#    ⚠ 理由：抄一遍只能证明「字典 == 字典」；重数才能证明「我印出去的那张表 == 我断言的这四个数」。
def _bucket_of(cell_text: str) -> str:
    v = cell_text.strip().strip("*").strip()
    if v in ("仍成立", "已不成立", "判不了"):
        return v
    assert v.startswith("前提为假"), ("未知判定", v)
    return "前提为假"


_RECOUNT: dict = {}
for _i, _c in _S1_ROWS:
    _RECOUNT[_bucket_of(_c)] = _RECOUNT.get(_bucket_of(_c), 0) + 1
_RECOUNT.setdefault("已不成立", 0)
_RECOUNT.setdefault("前提为假", 0)
_RECOUNT.setdefault("判不了", 0)
_RECOUNT.setdefault("仍成立", 0)
assert len(_S1_ROWS) == 77, len(_S1_ROWS)
assert _RECOUNT == {k: len(v) for k, v in _KEY.items()}, (_RECOUNT, {k: len(v) for k, v in _KEY.items()})


# ⭐⭐ 自证 2（准则 05 双向夹逼 / 准则 10）：把**上一版的 8 / 4 / 6 / 59** 喂回同一个函数 —— 它必须为假。
#    ⛔ 只做「新数通过」是单向的：一个恒真的检查在「旧数」那一边也照样绿。
def _four_ok(nums: dict) -> bool:
    return {k: nums.get(k, 0) for k in _KEY} == _RECOUNT


_OLD_FOUR = {"已不成立": 8, "前提为假": 4, "判不了": 6, "仍成立": 59}
_CTL_NEW = _four_ok(_RECOUNT)          # 必须是 True（正控：新数通过）
_CTL_OLD = _four_ok(_OLD_FOUR)         # 必须是 False（负控：旧数必红）
assert _CTL_NEW is True, "正控失败：新四值没通过自己的检查"
assert _CTL_OLD is False, "负控失败：上一版的 8/4/6/59 居然通过了 ⇒ 这四个数根本没被锁住"
# 再夹一次「放松方向」：把 仍成立 58 → 59（只动一个桶）也必须红
_CTL_RELAX = _four_ok({"已不成立": 7, "前提为假": 6, "判不了": 6, "仍成立": 59})
assert _CTL_RELAX is False, "放松方向没夹住：只把 仍成立 改回 59 也通过了"
_names = list(_KEY)
for _a in range(len(_names)):
    for _b in range(_a + 1, len(_names)):
        _x, _y = _KEY[_names[_a]], _KEY[_names[_b]]
        assert not (set(_x) & set(_y)), ("两桶相交", _names[_a], _names[_b], sorted(set(_x) & set(_y)))
assert set().union(*_KEY.values()) == set(ORDER), "四桶之并 ≠ 全部 77 条"
for _k, _v in _KEY.items():
    L.append(f"**{_k}（{len(_v)} 条）**：" + " · ".join(f"`{x}`" for x in ORDER if x in _v) + "\n")
L.append(
    f"**闭合断言（四值）**：{len(NOT)} + {len(PARTIAL)} + {len(CANT)} + {len(HOLD)} = {_TOT} == 77 ✓"
    f"（四个名单**两两互斥**、并集 == 现盘 `is_open_item` 集；上面这行是 `assert` 跑过的，⛔ 不是手写的 ✓）。"
    f"⚠ 上一版这一行只加了三个桶（漏 `前提为假`），于是 `9 + 6 + 59 = 74` 也照样印「== 77 ✓」—— 已订正。\n"
)
_LENS = {k: len(v) for k, v in _KEY.items()}
_OLD_FOUR_S = "已不成立 8 · 前提为假 4 · 判不了 6 · 仍成立 59"
L.append(
    "#### 2.1 这两条断言自己的自证（⛔ 只改数不算改）\n\n"
    f"- **自证 1 · 从表里重数**：把 §1 那张表的「判定」格重新数一遍 ⇒ `{_RECOUNT}`，"
    f"与名单的四个长度 `{_LENS}` **逐格相等**（`assert` 过）。\n"
    f"- **自证 2 · 负控（喂上一版的数 `{_OLD_FOUR_S}`）**：`_four_ok(旧四值)` = **{_CTL_OLD}** ⇒ `assert ... is False` 通过；"
    f"正控 `_four_ok(本次四值)` = **{_CTL_NEW}**。\n"
    f"- **自证 2b · 放松方向**：只把 `仍成立` 从 {len(HOLD)} 改回 59（其余不动）⇒ **{_CTL_RELAX}**（也必须红）\n"
    "  ⇒ 双向都夹住了：新数过、旧数红、放松也红。⛔ 若旧数在改完后**照样通过**，那就只是「换了个写法」，不是「改了」。\n"
    "- ⭐ **上一版那个恒真闸的完整形状**（team-lead 要求留在报告里，⛔ 不只留在对话里）："
    "旧代码印的是 `9 + 6 + 59 = 74`，后面紧跟一个**手写死的** `== 77 ✓` —— 三个桶相加得 74，"
    "而分母根本没有参与比较。这正是**准则 06**（判据会不会恒真）的标准形态：**它每一版都印 ✓，包括它错的那一版**。"
    "⇒ 修法不是「补一个桶」，而是**让分母进断言**：`sum(len(v) for v in _KEY.values()) == 77` + 两两互斥 + 并集 == 全集，"
    "并且按上面 2.1 用**已知会失败的样本**喂一遍。\n"
)
L.append(
    "#### 2.2 喂靶的**实际经过**（⛔ 别读成「一次就红对了」）\n\n"
    "把判词字面改回旧值（`N5`→`仍成立` · `16`→`已不成立`）并重定向 OUT 之后，**第一次跑红在的不是目标那条**：\n"
    "```\n"
    "NEGCTL_RC=1\n"
    "  line 542, in <module>\n"
    "    assert _FAM_OUT_HOLD == 35, _FAM_OUT_HOLD\n"
    "AssertionError: 36\n"
    "```\n"
    "原因：把两条判词改回旧值**同时**把 `HOLD` 的长度从 58 变成 59 ⇒ 族外常数 `35` 跟着不成立，断言在**更早的一行**就炸了。\n"
    "⇒ 我按「**先红的那条不一定是你要验的那条**」把族外常数（`_FAM_OUT_HOLD` 35→36 · `_FAM_OUT_REVIEWED` 26→27）\n"
    "也一并改回，才让红点落到目标断言上：\n"
    "```\n"
    "NEGCTL2_RC=1\n"
    "  line 667, in <module>\n"
    "    assert _CTL_OLD is False, \"负控失败：上一版的 8/4/6/59 居然通过了 ⇒ 这四个数根本没被锁住\"\n"
    "AssertionError: 负控失败：上一版的 8/4/6/59 居然通过了 ⇒ 这四个数根本没被锁住\n"
    "```\n"
    "⭐ 这一步记在这里，是因为**只留最后那段 rc=1 会被后人读成「一次就红对了」**；实际是**两次**，\n"
    "而第一次的红点是**另一条断言**在替我挡 —— 它证明不了我想证明的那件事。\n"
)
L.append(
    "#### 2.3 外部复核脚本 `_tmp/_verify_final.py` 的口径（⚠ 我改过它的一把尺子，必须写在这里）\n\n"
    "- ⚠ **它的两组期望名单是手写的，随本次裁决更新了**：`已不成立`（8 条 → 7 条）与 `前提为假`（4 条 → 6 条）。\n"
    "  ⇒ 那两项 `✅` 验的是「**§1 表里的名单 == 我手写的期望名单**」，⛔ **不是「名单是对的」** —— "
    "名单对不对只能由判决依据说话（§1 的判定格 + 各节的测量）。\n"
    "- ⭐ **真正独立的那一段是它的 C) 节：从 `§1` 表逐行的「判定」格重新数四桶，⛔ 不读名单行** —— "
    "这一段**不随裁决改动**，它只回答「印出去的表 == 断言的四个数」。\n"
    "- ⚠⚠ **「36 项」这个数不存在 —— 它从来不是读数**（⛔ 别把下面读成「36 → 35，少了一条」）。\n"
    "  旧版收尾行写死的是 `print(\"✅ 全部通过（%d 项检查）\" % 0)`：rc 由 `fail` 决定（这一半是对的），"
    "但**检查数是个常量 0**；所以那种输出里的 `36` 是**正文里手写的**，脚本从没数过它。"
    "2026-11-02 把计数改成在 `ck()` 里累加后，**第一次真实读数 = 35**。\n"
    "  ⇒ 差这 1 **纯属巧合**，⛔ 不许拿它去证明「合并了两条 / 去重了一条」—— 真相是**旧的那个数根本不存在**。\n"
    "  ⚠ 这正是上面那个假读数的**下游**：打印修了，外面流通的旧正文字还在。"
    "（⭐ 通则：凡「N 项通过」类收尾行，计数必须**从循环里数**，⛔ 不从常量取 —— "
    "`% 0` 的坏处不是印错一个数，是**它印出来的东西读起来像一次正常通过**：rc 对、颜色绿、字数正常。）\n"
    "- ⭐ 同轮补的**喂靶**（目的是证明它会红，⛔ 不是「没跑就算过」）：改的是**落盘报告**"
    "（`logs/tmp/_bad_copy.md` —— 把 §1 里 `N5` 的判定格改回「仍成立」），⛔ 不是改脚本；"
    "同一脚本对它跑出 **rc=1**，红在 4 条上：`前提为假 = ['16','106','115','A131','A144']`、"
    "两处「名单行内容 == 表里重数出来的那一桶」、以及「断言里的四个数与重数一致」。\n"
    "  ⚠⚠ **这次喂靶证明的是「报告与名单不一致会红」，⛔ 不证明「名单里每个判决都对」** —— "
    "判决对不对仍只能由 §1 的判定格与各节的测量说话（同上一条）。\n"
    "- ⚠ 交付件里凡是「复核脚本 36 项全 ✅」的旧说法，都必须按上面几行读：**36 项里混着手写名单与重数两类**，"
    "⛔ 不许整包当成「独立判出来 36 项」；且**那个 36 本身也不是数出来的**。\n"
)
L.append(
    "> ⚠ **`N5` 已改判（2026-11-02，按 team-lead 的通用规矩）** —— 上一版把它当「拆判」处理、整条计 `仍成立`，"
    "而拆的那两半**根本不是 `前提：` 句**：`前提：` 原句是「① 生产者 A95 的内存条件未成立 ② 零消费者 ③ 未接线 ⇒ 会再停更」，"
    "我拿「没有入口能从 JSON 重建 `.md`」（机制/补救描述）去拆它 ⇒ 拆错了对象。\n"
    "> - **半① 已不成立**：今日现测可用物理内存 **9,512.5 MB / 16,064.5 MB**，10-31 记的两个阻断进程 `Get-Process -Id 4996,17888` ⇒ **0 命中**。\n"
    "> - **半② 零消费者 · 半③ 未接线 ⇒ 会再停更** 都**仍成立**。\n"
    "> ⇒ 落 `前提为假（半①）· 半②③ 仍成立`（与 `106`/`115`/`A131`/`A144` 同形）。\n"
)
L.append(
    "> 给下一步用：**已不成立**的 7 条分五类 —— 「产物其实已经跑了」（`A133`、`W29`）· "
    "「格内的数/状态已经过期」（`1` 两日其实有产物）· "
    "「载体/身份早就不存在」（`52` 表在、`W10` .env 不在仓里）· "
    "「前提里的『无人消费』已经假了」（`14`：2026-10-09 起出现研究侧消费方）· "
    "「对象其实已经建好了」（`#80`：存活探针 2026-10-01 已落，回归 27 passed）。"
    "（⚠ `16` **不在这里了**：它落 `前提为假（半①）· 半② 仍成立` —— 见下。）"
    "其余 5 条（`A133` · `W29` · `1` · `52` · `W10`）不需要新裁决就能订正；"
    "`14` 需要【立项 or 退役】、`#80` 需要【核销 or 指出仍缺那一半】的裁决。⛔ 本笔不改任何格。\n"
    "> ⭐ **上一版「一处口径不一致」已消**（team-lead 2026-11-02 裁决）：`N5` 与 `16` 都有一条半仍成立，"
    "⇒ 按同一条机器推论（**任何一半仍成立 ⇒ ⛔ 不许记 `已不成立`**），两条**都**落 `前提为假`。"
    "`16` 从 `已不成立` 移出后，`已不成立` 桶从 8 条变 **7 条**。\n"
    "> ⚠ **`A131` 已从这一桶移出**（2026-11-02 04:2x 重判）：它的前提是**两半合取**，半②（production 侧仍 59 行 task NULL）"
    "今天读回来是 **0**（库 01:59:08 被写过）⇒ 落 `前提为假`，⛔ 不落 `已不成立` —— 因为半①（4 处调用点不传 `task=`）"
    "经 AST 现扫**仍成立**，机制还在。把「格内的数过期」和「机制消失」读成同一件事，就是本条上一版的错。\n"
    ">"
    "> ⚠ **本表订正过三次**：① `A135` 首版判「已不成立」是错的（我只列了单数 `backup/`，漏了复数的 `backups/`）—— 见 **§6**；"
    "② `14` 首版判「仍成立」是错的（我只扫了 `src/`，漏了 `scripts/` 里 2026-10-09 起的消费方）—— 见 **§7**；"
    "③ `#80` 首版判「仍成立」是错的（我只 grep 了 `.githooks`/`scheduler.py` 里「探针」二字，而探针就写在 `scheduler.py` 里、只是不叫这个名字）—— 见 **§8**。"
    "三次错法是**同一族**：**只枚举了一个域（或一个词）就下结论**。⛔ 原文都逐字保留。\n"
)

concl = """## 3 · 抽样负控（换一条不共享同一假设的通路）

要求：至少 2 条判「仍成立」的，用**第二条不共享同一假设**的通路复核，并先写「我和第一条通路共享哪个假设」。

### 3.1 `W59`（exec_fills 0 行 ⇒ 滑点未被测量）

- **我和第一条通路共享哪个假设**：第一条通路假设「成交会落进 `exec_fills` 这张表」—— 它只证明**表里没有**，不证明**不会有**。
- **第一条通路**：`sqlite3 ro: SELECT COUNT(*),SUM(slippage_bps IS NOT NULL) FROM exec_fills` ⇒ `0 / NULL`（0 行，滑点列全空）；旁证 `exec_orders` 76 行。
- **第二条通路**（不问表，问**产表的那条路**）：`src/simulation/paper_broker.py:27` `FAST_TRACK_READ_ONLY = True` · `:28` `FAST_TRACK_ACCOUNTS = {"main_paper","portfolio_2"}` · `:187` 的短路 ⇒ 两个下单账户**根本不产成交**。
- **两条读数**：0 行（表）· 闸为 True（代码）—— 结论一致，且第二条通路能排除「表只是没落库、成交其实发生过」这一支。
- **仍然共享的那部分**（照实写）：两条都假设「`paper_broker` 是唯一的成交写者」。这一条本笔**没有**复核。

### 3.2 `60`（gh 未登录）

- **我和第一条通路共享哪个假设**：第一条通路假设「`gh` 自己报的状态 = 这台机上 `gh` 的真实状态」—— 若 `gh` 读的是别的配置目录或另一个用户，它会报「未登录」而实际有凭据。
- **第一条通路**：`gh auth status` ⇒ `rc=1`「You are not logged into any GitHub hosts」。
- **第二条通路**（不问 CLI，问**它该读的那份配置在不在**）：`ls ~/.config/gh/hosts.yml` ⇒ No such file；`ls "~/AppData/Roaming/GitHub CLI/hosts.yml"` ⇒ No such file。
- **两条读数**：CLI 说未登录 · 两处配置目录都没有 `hosts.yml` —— 一致。第二条通路不依赖 `gh` 的自我报告。

### 3.3 `A62`（src/ 里传 sigma_eta 的命中 = 0）—— 这条换的是**量具的假设**

- **我和第一条通路共享哪个假设**：文本 grep 假设「传参写成 `sigma_eta=` 这个**形状**」—— 带空格的 `sigma_eta = x`、跨行书写、`**kwargs` 都会漏。
- **第一条通路**：`grep -rn "sigma_eta *=" src` ⇒ 0 命中。
- **第二条通路**（换量具：**AST**，按关键字实参名匹配，不看空格与换行）：扫 18,255 个 `.py`，`keyword.arg == "sigma_eta"` 或同名形参 ⇒ **6 处，全在 `tests/` 与 `logs/tmp/`，`src/` = 0**。
- **两条读数**：0（grep）/ src 0 且全仓 6（AST）—— 一致，且第二条通路顺带说清了「那 6 处是什么」。

> 三条负控的共同点：**第二条通路问的是「另一件事」**（产表的路 / 配置文件 / 语法树），不是把第一条再跑一遍。
"""

L.append(concl)

find = """## 4 · 附带发现（⛔ 都不是本笔能替人裁的，只登记）

1. **我自己踩了一次子串陷阱（`A109`）**：判「钩子有没有整套 pytest」时我用 `'pytest tests/' in hook` ⇒ **True**，
   因为 `-m pytest tests/test_x.py` 也以 `pytest tests/` 开头。改用正则 `pytest\\s+tests/\\s*($|\\|…)` ⇒ 0 命中。
   **同一句断言，两个量具给出相反答案**；差在「具名文件」与「整个目录」。
2. **`A131` 格内的表名是错的**：写的是 `llm_call_log`（36 行、无 `origin`/`task` 列），真表是 `llm_calls`（10,185 行）。
   在错的表上量「task NULL 有几行」量不出来 —— 而「量不出来」很容易被读成「就是 0」。
3. **`A140` 的键是嵌套的**：顶层 `d["p_arm_gt_base"]` ⇒ `None`，但文件里 `p_arm_gt_base: 0.0` 确实存在（嵌在子对象里）。
   「顶层取不到」与「文件里没有」是两句话。
4. **`A118` 的锚差一对星号**：格内写的是含星号的逐字串「本脚本**没有每日 08:30 的调度**」；我按不含星号的原句 grep ⇒ 0 命中，
   差点判「内容锚也不成立」。加上星号 ⇒ 第 9 行命中。**判据里写「逐字」时，标记符也是字。**
5. **本线自己 2026-11-02 那批 append 有两处前提不贴对象**（`_tmp/apply_b5.py`）：
   - `53` 的 S1/S2 对象是**文本/交易语料**，而 `53` 自己的对象是 `sim_positions`/`sim_trades`（0 行 / 342 行）；
   - `55` 的前提里引了「97 处经典边角点读」，而**这个串在本账本里只出现在我们自己那一笔**，`docs/` 下无源可溯。
   ⇒ 这两条今天的「仍成立」是**按它们各自的对象**重新量的（`53` 用 probe 的 S1=133、`55` 用 money 64.37%），
   ⛔ 不是照抄那批 append 的结论。
6. **`W9` 的旁证改变了缺陷的形状**：`is_analyzed=1` 全库只有 1,739/5,251，自 2026-09-11 起 0；
   而 `news_sentiments` 5,251 行**情绪分全非空**。⇒ 「分析没跑」这个读法不成立，真形状是「**标记没写回**」。
   本笔只登记，不改该条的口径（它等的是 #160 与 DROP 列的裁决）。

## 5 · ⛔ 本笔没做的事

- ⛔ 没写账本、⛔ 没改任何格、⛔ 没动首标记、⛔ 没 commit / push / `git add`。
- ⛔ 没动 `PROGRESS.md` 的桶表结论（本文件是**另一个新文件**）。
- ⛔ 没跑会写库的迁移；所有 DB 读取都是 `file:/D:/…?mode=ro` + `uri=True` + `PRAGMA query_only=1`。
- ⛔ 没杀任何进程；进程面只做了一次 `wmic` 列表（且它的 `CommandLine` 全为空 —— 这本身就是 `W26`/`A95` 判不了的原因）。
- ⚠ 三处**未核**已在行内标出：`A26` 的 ③、`A139` 的「104」、`W62` 的三个脚本字段。

## 6 · ⚠ 订正（2026-11-02，`A135` 首版判错；⛔ 原文保留在此）

### 6.1 首版那一行**逐字**（已从表内撤下，原文不删）

（这一行**不写成表格**，免得被当成第 78 行现盘判决 —— 本文件的正式表只有 §1 那一张 77 行。）

- **id**：`A135`
- **前提原句**：① .env 加密与权限方案未定（用户逐字「先定加密与权限」）② minute_bars.db 在两个备份日之间最多 6 天只存在于活盘
- **现盘证据（首版，错）**：`ls -la <EXCLUDED_DATA_ROOT>/backup/minute_bars.*` ⇒ 唯一副本 `minute_bars.20261001_173501.pre_analyze.db`（11,113,553,920 B · mtime 2026-10-01 17:35）⇒ 距 2026-11-02 = 32 天
- **判定（首版，错）**：**已不成立**
- **下一动作（首版）**：把 ② 的「最多 6 天」改成实测值（≥32 天），或补一次 minute_bars 备份

### 6.2 错在哪（可复跑）

**我只列了单数的 `<EXCLUDED_DATA_ROOT>/backup/`，把「那个目录里没有」写成了「唯一副本」。复数的 `<EXCLUDED_DATA_ROOT>/backups/` 是另一个域，我没列。**

```
ls -d <EXCLUDED_DATA_ROOT>/backup <EXCLUDED_DATA_ROOT>/backups      # 两个都存在
```

**通路①（列目录 + 读 manifest）**：

```
<EXCLUDED_DATA_ROOT>/backups/20261030_160809/minute_bars.db  =  13,858,402,304 B · mtime 2026-10-30 16:16
manifest.json  src_bytes["分钟线训练数据(大)"]  =  13,858,402,304   （两数相同）
```

`backups/` 下 10 个每日目录（10-24 … 11-01）**都**在 manifest 里声明了 minute_bars，但**只有 `20261030_160809` 那个真带文件**（其余 9 个 0 字节/不存在）
⇒ 每日轮转**跳过** minute_bars，只有每周那次带。

**通路②（备份器自己的日志，⛔ 不靠列目录）**：

```
python: backup_log.txt 里 "=== 全量备份" 出现 6 次
2026-09-25 15:37:39 · 2026-10-02 15:33:32 · 2026-10-09 16:04:42
2026-10-16 16:02:15 · 2026-10-23 16:05:49 · 2026-10-30 16:08:09
```

逐个算星期：**六个全是周五**；相邻间隔**恒 = 7 天**；最后一次那块里「分钟线训练数据(大): 13216.4 MB」**不是 skipped**。

### 6.3 订正后的判定

- 今天 2026-11-02 = **周一**，距上次全量（10-30 周五）= **3 天 ≤ 6 天** ⇒ ② 的原句「两个备份日之间最多 6 天只存在于活盘」**成立**。
- ①（.env 加密与权限方案未定）格内 01:24 逐字未变、无 2026-11-02 新裁决 ⇒ 仍成立。
- ⇒ **`A135` 改判「仍成立」**（表内那一行已同步改；不这么改，表与本节会自相矛盾 —— 而**原文逐字保存在 6.1**）。
- **到期日 2026-11-06（下一个周五）**：若那次全量备份没跑，② 才转假。核对方式 = 上面通路② 那条命令（看 `=== 全量备份` 是否又多一次、且那一块含分钟线）。

### 6.4 同日第二处订正（计数句子）

§2 末尾首版写：「已不成立 7 条里，有 3 条是格内的数已经过期（`A135` …、`A131` …、`A95` 4,202.5→8,081.4 MB）」。
**两处错**：① `A135` 已改判，不在该名单；② **`A95` 本来就不在「已不成立」名单里**（本表给它的是「判不了」）—— 那句把两个集合混成了一个。已改。

### 6.5 这次的教训（写下来，不然会再犯）

- **`ls <一个目录>` ≠ 枚举了那个域**：`backup` 与 `backups` 是两个目录，我先看见的是错的那个，而它**返回了看似完整的答案**（一个 11 GB 的文件，很像「唯一副本」）。
- **否定结论（「唯一副本」）只走了一条通路**，而这条通路的选择本身就是猜测 —— 换成「问产生备份的那个东西」（`backup_log.txt`）才立得住。
- 与我 §4 记的 `A118` 星号那条是**同一族**：判据里写「唯一/全部/逐字」时，先问「我枚举的是不是完整的那一组名字」。
"""
L.append(find)

selfchk = """## 7 · 抽样自查（`A135` 之后加的；5 条「仍成立」各换一条不共享假设的通路）

**起因**：team-lead 逐条复核，抓到 `A135` 判错。同一个错法不可能只落在 1 条上，所以本笔从 65 条「仍成立」里挑 **5 条**再核一遍。

**挑法（不是随机样本）**：先取证据格里出现**否定词**（唯一／只有／全部／没有／不存在／零）的 **12 条**，再从里面取「第一条通路**只覆盖一个域**」的 5 条。
⇒ 这 5 条是**最像会错的那一撮**；⛔ 不能拿它们的结果去估计全体错率。

> ⚠ 挑选脚本第一版有个 bug，值得记：我按 `verdict == "仍成立"` 精确匹配，而表里写的是 `**仍成立**`（带粗体星号）
> ⇒ **命中 0 条**，看起来像「没有问题」。去掉星号后才是 12 条。**「检查返回 0」与「检查坏了」长得一模一样。**

### 7.1 `14`（699 万根期货分钟线无人消费）—— **改判：已不成立**

- **我和第一条通路共享哪个假设**：第一条是 `grep -rl futures_minute --include=*.py src` —— 它假设「消费者会在 `src/` 里，并且会以**模块名**出现」。而消费一张**表**不需要 import 那个模块，只要发一条 SQL。
- **第一条通路**：`src/` 内只有生产者自身 1 个文件 ⇒ 判「无研究侧消费者」。
- **第二条通路**（按**表名**、看 `scripts/` 这个另一个域）：`grep -rn futures_minute --include=*.py .` ⇒ **1,004 个文件**（`logs/` 964 · `scripts/` 29 · `tests/` 3 · `docs/` 7 · `src/` 1）。`scripts/` 下 2026-10-09 那一批直接查表：`entry_scan.py:76,84` · `entry_scan2.py:70` · `entry_timing_test.py:75,84` · `signal_timing.py:65` · `slippage_check.py:63,69` · `true_oos3.py:62,74` · `night_vs_day.py:81` · `real_cost.py:70`（前三个我读了文件头：都是「层3 进场时刻」的研究用途）。
- **为什么这算违规**：条目**自己列过非消费方名单**（生产者 + `data_source_registry` + `longrun_sentinel` + 重复序列扫描）。上述脚本**都不在名单里**，且是**研究**用途（进场时刻 / 滑点 / OOS）。
- **两条读数**：第一条 1 个文件；第二条 ≥8 个研究消费方 ⇒ **前提的「无人消费」半句已假**。
- ⚠ **两句话必须分开（这条是本笔自己差点犯的第二个错）**：本条的**三段式前提**写的是「未立项 + K1/K8」，而**变假的那一句在描述格**：`699 万根期货分钟线无人消费(未立项)`。
  - 「未立项」这一半**没变**：`grep -n futures src/agent/factor_registry.py` ⇒ 0 命中 ⇒ 至今没有任何期货因子进注册表。
  - 「无人消费」这一半**已假**（上面的 8 个研究消费方）。
  - ⇒ 表内 `14` 的判定针对的是**对象句**（前提格已用〔〕注明是哪一句），⛔ 不是拿「未立项」替「无人消费」，也⛔ 不是反过来。这正是 §6.4 那个「把两个集合混成一个」的错法，只是换了个位置。
- **下一动作**：进【立项 or 退役】裁决（用户）。⛔ 本笔不改首标记。

### 7.2 `N5`（零消费者）—— 这一半「维持」，但**整条已改判 `前提为假（半①）· 半②③ 仍成立`**；它自己的判据也失去了分辨力
> ⚠ 本节只量**半② 零消费者**。整条的判决见 §1 / §2（2026-11-02 改判：半① 内存条件今天已满足）。

- **共享假设**：第一条按**模块名** `factor_env_map` 在 `src/` 里找。
- **第一条通路**：`src/` 内 3 文件 —— 一条注释 + 两条登记行，真消费者 0。
- **第二条通路**（按**数据文件路径**、扩到 `scripts/`+`tests/`）：`grep -rn "factor-environment-map" src scripts tests` ⇒ 只有生产者自己 `open(JSON_PATH)`（`factor_env_map.py:43,236-247`）；`tests/` 下 3 个文件只 `import factor_env_map` 取**常量**（`CANDIDATE_FAMILY` 等），⛔ 不读 JSON ⇒ **外部零消费者成立**。
- ⚠ **但条目自己的判据**是 `grep -rln factor-environment-map src/ scripts/ tests/ 的命中数 > 1`。今天跑出来 **7 个文件**（含 `__pycache__`/日志），去掉噪声后 **2 个** —— 而第二个是 `tests/test_factor_env_map_md_rebuild.py` **第 1 行的 docstring**。⇒ 这条判据现在**能被一句注释满足**，它在「出现真消费者」这个方向上**已经不会红了**。
- **建议换判据**：「有文件 `open(JSON_PATH)` 且不在 `factor_env_map.py` 内」。

### 7.3 `A109`（没有「提交前必须全套绿」的强制）—— 维持

- **共享假设**：第一条只读了 `.githooks/pre-commit`，假设「强制点只会是这一个文件，且 pytest 的参数是字面 `tests/...`」。
- **第一条通路**：726 行逐行读，`-m pytest` 10 处全指向具名文件。
- **第二条通路**（问「**谁还可能强制**」）：`git config core.hooksPath` = `.githooks` · `.githooks/` 下**只有** `pre-commit` 一个钩子 · `.git/hooks/` 非 sample 为 0 · CI 配置（`.github/workflows` / `.gitlab-ci.yml` / `Jenkinsfile` / `azure-pipelines.yml` / `.circleci`）**全部不存在** · 全仓不带具名文件的 pytest 调用 **0 处**（4 个命中全是**打印出来的建议命令**或注释）。
- **两条读数一致**。⚠ 顺带核实「10 处」= 5 次真执行 + 5 条 `echo` 建议；真执行里 2 次传变量（`$_grtests` / `$_lgrtests`），两个变量解析出来仍是**具名测试清单**。钩子第 474 行自己写着「Scope INTENTIONALLY NOT the full suite: the full suite is 2092 tests / 336 s」—— **它自己声明了自己不是全套**。

### 7.4 `A41`（报告工具那一半有没有未落地）—— 维持

- **共享假设**：第一条 `ls scripts | grep -i nature` 假设「工具一定以 nature 命名」，且「接线一定在 `.githooks` 或 `scheduler.py`」。
- **第一条通路**：`scripts/` 下只有 `_scan_nature_claims.py`；那两个文件内 nature 0 命中。
- **第二条通路**（按**工具名**找谁点过它）：`grep -rn _scan_nature_claims` ⇒ 只有它**自己的用法说明** + 本线自己的 `PROGRESS.md`；**没有任何**钩子、调度器、测试引用它 ⇒「只做报告工具、⛔ 不接 Stop 钩子」仍成立，「报告那一半」仍无落地。

### 7.5 `A143`（判决行固定写 margin/σ，仍无强制）—— 维持

- **共享假设**：第一条只扫了 `.githooks` 与 `scheduler.py`，假设「强制只可能在这两处」。
- **第一条通路**：两处 margin/σ 0 命中。
- **第二条通路**（全仓找**载体**）：`grep -rn 判决行 src scripts tests .githooks` ⇒ **5 处**，全是**一次性分析脚本里的注释/打印**（`_alias_ladder_read_20261018` · `_lifecycle_face_census_20261018` · `_probe_util_tol_scale` · `_s35_bucket_verdict_20261027` · `_selftest_table_total_closure_20261031`），**没有一处是校验器**；`grep -rnE "margin.{0,20}(σ|sigma)|(σ|sigma).{0,20}margin"` 在 `src/ scripts/ tests/ .githooks` ⇒ **0 命中** ⇒ 全仓没有任何 margin/σ 的强制载体。

### 7.6 结论（诚实边界）

- 5 条里 **1 条判错**（`14`），错法与 `A135` **同族**：只枚举了一个域（`src/`），而答案在另一个域（`scripts/`）。
- ⇒ **65 条「仍成立」的错率不是 0**；本笔只抽了 5 条，⛔ **不能**把这个数推广成「还剩 N 条是错的」，也⛔ **不能**读成「其余都对了」。
- 抽样**不是随机**的：是按「证据格含否定词」挑的（12 取 5），所以它给的是**偏差方向**（否定结论是重灾区），不是**总体比例**。
- ⚠ 未做：`logs/` 那 964 个 `.py` 我只做了计数，**没有**逐个判定它们算不算「研究消费方」—— 7.1 的结论只依赖 `scripts/` 下我逐条看过的那 8 个，而**这就够了**（判据是「出现 ≥1 个」，不是「有多少个」）。
"""

L.append(selfchk)

# ================================================================ 落地件（team-lead 2026-11-02 裁决 G）
# 14 条「证据仍是窄写法」的行，逐条给一格 `落地件`。三值：
#   无 · 有但无通路：<路径> · 有且在通路上：<路径>
# ⚠ 判据（team-lead 原文）：「载体 0 命中」只支持第一值，⛔ 不支持第二值；第二值必须点名那个文件。
_LANDING: dict[str, tuple[str, str]] = {
    "A41": ("有但无通路：`scripts/_scan_nature_claims.py`",
            "工具本体在盘、`--report` 跑得通（154 行）；全仓零外部调用者（§7.4）"
            "⇒ 8 类载体 0 处是「**没接**」，⛔ 不是「没有件」"),
    "A71": ("无",
            "`src/` 全域 `astype(\"category\")` / `Categorical` = **0 处** ⇒ 该优化没有落地件（§10.1）"),
    "27": ("无",
          "**非缺口型**：它的义务是**报对数**，盘上不存在「守这个数」的件；"
          "`scheduler.py` 的 `SCHEDULE` 是**被数的对象**，⛔ 不是落地件"),
    "57": ("有但无通路：`src/replay/universe.py:334`",
           "`hunter_visible_pool` 在盘；但生产 driver `src/replay/driver.py:202` 调的是 "
           "`hunter_scan_pool(day)`（⛔ 不传 `decision_time`），全仓只有 "
           "`tests/test_replay_rotation_parity.py:137-147` 调它"),
    "A142": ("无",
             "只有**测量产物** `logs/tmp/_mc4/_alt_recheck_dualcaliber_20261102.json`；"
             "全仓搜 `dualcaliber` / `coverage_B` **未找到产出它的脚本** ⇒ 没有「让口径由参数决定」的件"),
    "A143": ("无",
             "`margin` 10 处全是两融采集 · `σ` 0 · `判决行` 5 处全是一次性脚本注释（§10.1）"),
    "A146": ("有但无通路：`scripts/d1_bingbao_report.py`",
             "`subj_a146`(L122) / `ok_a146`(L134) + 正负喂靶；文件头逐字「⛔ 不建闸 / "
             "⛔ 任何测试或钩子都不许 import 它」；全仓零调用者"),
    "A147": ("无",
             "全仓 `ICC` / `design effect` **141 处**全在 `docs/`（文献值）与 `logs/`（一次性脚本）；"
             "`recompute_c1_3_20261029.py` 算的是**论文聚类**的 design effect，"
             "⛔ 不是判决行并报义务 ⇒ 无一在守本条（§10.1）"),
    "A148": ("有但无通路：`scripts/d1_bingbao_report.py`（逐 id 读出，⛔ 不补 `args_any`/`exec_check`）",
             "`A148_IDS`(L233) + 逐 id 结构化读出（L230-255 ⇒ 计数不是候选集）；零调用者"),
    "A149": ("有但无通路：`scripts/d1_bingbao_report.py`（仅打「判不了」）",
             "文件头逐字「`A149` 没有可扫的桶表 ⇒ 照实打 `判不了`」"
             "⇒ 有认领件，但⛔ 不实现互斥校验（§10.1）"),
    "A158": ("有但无通路：`scripts/d1_bingbao_report.py`",
             "`subj_a158`(L138) / `ok_a158`(L143)；零调用者"),
    "A159": ("有但无通路：`scripts/d1_bingbao_report.py`",
             "`subj_a159`(L147) / `ok_a159`(L152)；零调用者"),
    "A161": ("有但无通路：`scripts/d1_bingbao_report.py`",
             "`subj_a161`(L156) / `ok_a161`(L165)；零调用者"),
    "W62": ("无",
            "`generated_at` 在 8 类载体上 0 处；⚠ ②③④ 三个脚本**未逐个核** ⇒ "
            "这个「无」只在「8 类载体 + 那 3 个脚本的搜索」范围内成立"),
}
assert len(_LANDING) == 14, f"落地件表不是 14 条而是 {len(_LANDING)}"
_land_yes = sum(1 for v, _ in _LANDING.values() if v.startswith("有且在通路上"))
_land_nopath = sum(1 for v, _ in _LANDING.values() if v.startswith("有但无通路"))
_land_none = sum(1 for v, _ in _LANDING.values() if v == "无")
assert _land_yes + _land_nopath + _land_none == 14

round2 = """## 8 · 第二轮抽样（team-lead 指出的系统性口子；5 条，翻 1 条）

**team-lead 的判断**：本表有 **23 条**「仍成立」的证据是同一句 ——「`.githooks` 与 `scheduler.py` 内 X 0 命中 ⇒ 无自动通路」。
而**「自动通路」这个域不止这两个文件**。本笔先把这个域的**名字列全**（准则 24：grep 只在我猜对了词时有效），再抽 5 条复核。

> ⛔ **总声明（读 8.1 之前先读这一条；2026-11-02 按 team-lead 裁决补）**
> 1. 族 = **23 条**（§9.0 的定义：**首版**证据写成「`.githooks` 与 `scheduler.py` 内 X 0 命中」的行）。
> 2. 其中**证据已被判定无效并重写**的 = **9 条**（§8.2 的 `O4`/`17`/`A141` **域选错** + §9.4 的 `A70`/`A160`/`A157`/`N6`/**原句为假**、`A114`/`A145`/**不可证伪**）。
> 3. ⇒ **剩下 14 条**的证据**仍然只覆盖 2 个载体**（`.githooks/pre-commit` + `src/agent/scheduler.py`）。
>    **这 14 行的「仍成立」⛔ 不可当已核，只能当「在这两个载体上没找到」。**
> 4. ⭐ **本族的「仍成立」= 没有自动通路，⛔ ≠ 没有落地件**（2026-11-02 team-lead 裁决）：
>    「载体 0 命中」只证明**没有东西自动在做这件事**，⛔ 不证明「这件事没有件在盘」。
>    逐条见 **§12 的 `落地件` 列** —— **14 条里 {_land_nopath} 条有落地件（都无通路）、{_land_none} 条无、{_land_yes} 条既有件也在通路上**。
> ⚠ 数法写在这里，⛔ 别用别的数替代：`23 − 3 − 6 = 14`。另一条看似相近的读数是「行内同时出现 `.githooks` 与 `scheduler.py`」= **16 行** —— 它**多出** `O4`/`17`/`A141` 三个**已重写但仍提这两个词**的行，**两者不是同一个量，⛔ 不许相减**。
> ⚠ team-lead 口述「这 22 行」与「同族抽样 10 条中 4 条证据无效」；我按盘上文字复算得 **14 行未重写 / 9 条已重写**，口径不同（他数的是「族总数减一」与「§7+§8 两次抽样」），⛔ 本笔未采信这两个数，也未据此改任何格。

### 8.1 自动通路域普查（可复跑：`python -X utf8 scripts/_auto_path_census.py --selftest`）

⚠ `_tmp/paths_census.py` 是**上一版**（与唯一实现重复），已标 `SUPERSEDED`；⛔ 别再跑它取数。

| 载体类 | 实测 | 查了？ |
|---|---|---|
| Claude 钩子（`~/.claude/settings.json`） | **6 个**：SessionStart×3（`check_pending.py` / `backlog_status.py` / `lessons_gate.py`）· Stop×2（`defect_claim_gate.py` / gstack `timeline-stop-hook`）· UserPromptSubmit×1（`checklist_hook.py`） | ✅ 命令级 |
| 项目级钩子（`finagent/.claude/settings*.json`） | **文件不存在** | ✅ |
| Windows 计划任务（`Get-ScheduledTask`） | **221 个总数 · FinAgent 相关 39 个**（非期货线 21 · 期货线 18） | ✅ 名字 + 动作 |
| 文件 `.githooks/pre-commit` | 存在（726 行） | ✅ |
| 文件 `.git/hooks/pre-commit` | **不存在**（只有 sample） | ✅ |
| 文件 `src/agent/scheduler.py` | 存在 | ✅ |
| 文件 `watchdog_hidden.vbs` + `watchdog.bat` | 存在（`FinAgent_Watchdog`，5 分钟一次） | ✅ 三条检测路 |
| 启动目录 | `FinAgent_WebServer.lnk` | ✅ 文件名 |
| CI（GitHub/GitLab/Jenkins/Azure/Circle） | **全部不存在** | ✅ |

**⛔ 没查的（照实写）**：① 计划任务只读了**名字 + 动作 + 状态**，没读**触发器时刻表**；② 6 个钩子只读了**命令行**，没读它们各自脚本内部的判定逻辑；③ Windows 服务 / 注册表 Run 键 / 组策略脚本**没查**；④ 期货线那 18 个任务**没逐条读**（独立线，与本表 77 条无关）。

### 8.2 五条逐条

#### `#80`（scheduler 缺存活探针）—— **改判：已不成立**

- **共享假设**：首版在 `.githooks` 与 `scheduler.py` 里 grep **「探针」这个词**，假设「探针若存在，就该叫这个名字」。而它叫 `_stuck_events` / `is_loop_stuck` / `missing_events`。
- **第二条通路**（问**对象自己的入口**）：`scheduler.py:1180-1187` 的 `get_status` 里**逐字写着**「backlog #80 存活探针 + 「该跑没跑」」，并暴露 `loop_stuck` / `missing_today` / `heartbeat_stale_sec`；`_stuck_events`（`:1063`）在 **2026-10-01** 用 `_started_at` **替换掉 24h 上界**，注释里逐字点名本条的失明形状（「单事件卡 running >24h 而循环仍在推进 ⇒ 两边都不报」）。
- **生效证据**（不是接线就完）：`pytest tests/test_stuck_events.py tests/test_stuck_events_crossmidnight.py` ⇒ **27 passed · rc=0**（`Python 3.11.9`；⚠ 项目 3.14 那条 python 没装 pytest，`-m pytest` 会报 `No module named pytest`）。
- ⇒ 前提「对象是【缺失的存活探针】」**已假**。

#### `O4`（ConceptBoard 被打断却记 LastTaskResult=0）—— 维持

- **共享假设**：首版证据「`.githooks` 与 `scheduler.py` 内 `LastTaskResult` 0 命中」—— 而 `LastTaskResult` 是**计划任务字段**，在这两个文件里**不可能**出现；这句就算为真也证明不了任何事。
- **第二条通路**（问**持有这个字段的东西**）：`Get-ScheduledTaskInfo -TaskName FinAgent_ConceptBoard` ⇒ `LastTaskResult=0`（确实报成功）；全仓 `LastTaskResult` 只有 3 处，**全是注释/提案** ⇒ 没有任何脚本读任务返回码 ⇒ 「完成判据未改」成立。

#### `17`（pre_gate_signals 量骤降）—— 维持

- **共享假设**：首版在 `.githooks`/`scheduler.py` 里 grep —— 而**表级新鲜度判据住在 `freshness_sentinel.py`**。
- **第二条通路**：`grep -n pre_gate_signals scripts/freshness_sentinel.py` ⇒ `("pre_gate_signals","date",0,…)`（tol=0），全文无 `09:30` / 盘前豁免 ⇒ 本行的字面判据（≥40 行 **+ 盘前豁免**）仍缺。

#### `A141`（措辞禁令 `−12` 必带「含口径罚分」）—— 维持

- **共享假设**：首版只查了两个文件；「自动通路」可能是任何一个钩子或计划任务。
- **第二条通路**：按 **8.1 的全域**逐个查 → 6 钩子 / 39 任务 / pre-commit / scheduler / watchdog / 启动项，**无一**检查 docs 措辞（`含口径罚分` / `−12` 载体 0 处）⇒ 无自动通路在守。

#### `4`（factor_registry.seed() 有无外部调用者）—— 维持

- **共享假设**：首版 `grep -rl "seed(" src` 是**文本**匹配：跨行、别名、`from x import seed` 都可能漏。
- **第二条通路**：AST 扫全仓 **2,400 个 `.py`**（语法错 13），取 `Call` 的 `func.id/attr == 'seed'` ⇒ **5 处**：`np.random.seed`×2 · `random.seed`×2 · `factor_registry.py:657` 的 `print(seed())`（本模块 `__main__`）⇒ **仍无外部调用者**。

### 8.3 可数结果

- **5 条里翻 1 条**（`#80`：仍成立 → 已不成立）；其余 4 条维持，但其中 **3 条的首版证据是「域选错」**（`O4` / `17` / `A141`）—— 它们的**结论对**，理由**不成立**。
- ⇒ 这 23 条的**结论正确率未知，但证据有效率明显偏低**：本轮 5 条里 3 条证据不成立。**建议**：这一族（`.githooks` + `scheduler.py` 0 命中）的证据格**整批重写**，判据改成「在 8.1 那张表列出的**每一类**载体里都没有」。
  ⇒ ⭐ **已在 §9 执行**（2026-11-02）：23 条全量重扫，**判决 0 变、证据改 6 格**；⚠ 只改 6 格不是偷懒 —— 其余 17 条的原句**为真**（只是域窄），改的是**为假**或**不可证伪**的那 6 条。
- ⚠ **量具自伤（team-lead 预先警告，本笔没踩）**：`schtasks //query` 在本 MSYS 下报「无效参数」但 **rc=0**、错误串走 GBK stderr ⇒ 管道里看着像「没有计划任务」。本笔用 `powershell -NoProfile -Command "Get-ScheduledTask …"`。
- ⚠ 本笔**又踩了一次自己的老坑**：`python -m pytest … | tail` 的 rc 是 `tail` 的；且项目默认 python（3.14）**没装 pytest**，报的是 `No module named pytest` 而 rc 仍为 0。改用 `Python311` 并**直接读 rc** 才拿到 `27 passed · rc=0`。
"""

# round2 不是 f-string ⇒ 三个计数占位符在这里替换（⛔ 别让占位符落进报告）
round2 = (round2.replace("{_land_nopath}", str(_land_nopath))
                 .replace("{_land_none}", str(_land_none))
                 .replace("{_land_yes}", str(_land_yes)))
assert "{_land_" not in round2

L.append(round2)

# ================================================================ §9
# 23 条「无自动通路」族的全域复扫：数字由 family_carrier_check 直接产出（准则 32）
import family_carrier_check as _FCC  # noqa: E402  ← scripts/ 已在 sys.path（顶部插入）

_car = _FCC.carriers()
_erows = _FCC.table_rows(_car)
assert len(_erows) == 23, f"族行数不是 23 而是 {len(_erows)}"
assert {r[0] for r in _erows} <= set(ROWS), "族里有表外 id"

# 14 = 23 − 9（9 条证据已在 §8.2 / §9.4 重写）。⚠ 落地件表的 id 必须**恰好**等于这个补集。
_REWRITTEN = {"A70", "A114", "N6", "O4", "17", "A141", "A145", "A157", "A160"}
assert len(_REWRITTEN) == 9
assert _REWRITTEN <= {r[0] for r in _erows}, "重写集合里有族外 id"
assert set(_LANDING) == {r[0] for r in _erows} - _REWRITTEN, (
    "落地件表的 id ≠ 未重写的 14 条",
    set(_LANDING) ^ ({r[0] for r in _erows} - _REWRITTEN))

_pos1 = _FCC.hits_by_class("backlog #80", _car)
_pos2 = _FCC.hits_by_class("concept_board", _car)
_pos3 = _FCC.hits_by_class("data_integrity_sentinel", _car)
_neg = _FCC.hits_by_class("zzz_never_exists_zzz", _car)
assert _pos1 and _pos2 and _pos3, "正控没命中 ⇒ 量具无效"
assert "T2" in _pos3, "T2 正控没落在 T2 上 ⇒ T2 这一类可能根本没被扫"
assert not _neg, "反控命中了 ⇒ 串不是唯一的"

_READ = {
    "A41": "8 类全 0；`_scan_nature_claims.py` 也未被任何载体点名（§7.4）⇒ 报告工具仍是死的",
    "A71": "8 类全 0 ⇒ 该优化未落",
    "A70": "4 处全是**注释**（到期哨兵接线 + 冻结词歧义讨论）；登记簿 9 条无这两项 ⇒ **前提成立，证据重写**",
    "A114": "首版无标记 ⇒ 重扫 `一手核验` 0 处 ⇒ **结论不变，证据重写**",
    "N6": "12 处 = `check_pending.py` 代码字面 ×7 + `backup_task.bat` REM ×1 + 期货脚本 ×3 + 「for 0」子串 ×1；代码面仍无判据 ⇒ **结论不变，证据重写**",
    "57": "1 处 = `defect_claim_gate.py:144` 里 `--pid 27500` 的**子串** ⇒ 实为 0",
    "A142": "8 类全 0",
    "A143": "`margin` 10 处分在 4 个文件（`backup_task.bat` 7 · 期货心跳/收线 2 · 期货 rebalance 的 `verifyprep.ps1` 1），全是**两融数据采集**，不是判决行 · `σ` 0 ⇒ 无强制",
    "A145": "首版无标记 ⇒ `seed` 0 处 ⇒ **结论不变，证据重写**",
    "A146": "8 类全 0",
    "A147": "8 类全 0",
    "A149": "`条款分桶` 0；`对照` 7 处全是 lessons 文本 / 期货脚本注释 ⇒ 无门槛",
    "A157": "3 处 = 每会话打印的**自问清单**（无退出码、不阻断）⇒ 提醒非闸；**证据重写**",
    "A158": "8 类全 0",
    "A159": "8 类全 0",
    "A160": "同 `A70`；采纳所需的「重新预注册」**未见** ⇒ **证据重写**（⚠ 文档面未逐读）",
    "A161": "8 类全 0",
    "W62": "8 类全 0",
    "A148": "`enum` 4 处全是 `enumerate()` 内建 · `enumerates` 1 处是注释 ⇒ 未配 enum",
    "O4": "`LastTaskResult` 3 处分在 3 个文件，**全是注释/REM** ⇒ 无消费者（§8.2 已重写）",
    "17": "8 类全 0 ⇒ 判据住在 `freshness_sentinel.py`（§8.2 已重写）",
    "A141": "8 类全 0 ⇒ 无载体检查 docs 措辞（§8.2 已重写）",
    "27": "95/6 处都是 `SCHEDULE` 字面（多在调度器自身）；本行证据是 AST 计数，不属本族写法",
}
assert set(_READ) == {r[0] for r in _erows}, set(_READ) ^ {r[0] for r in _erows}

_nzero = sum(1 for r in _erows if r[3] == "8 类全 0")
_chars = sum(sum(len(t) for _, t in v) for v in _car.values())
_nitems = sum(len(v) for v in _car.values())

# ------------------------------------------------- 9.2.1 ~ 9.2.3 原始输出（条件 1/3/4）
import hashlib          # noqa: E402
import re               # noqa: E402
import subprocess       # noqa: E402
import tempfile         # noqa: E402

_CENSUS = ROOT / "scripts/_auto_path_census.py"
_SHELL = ROOT / "scripts/family_carrier_check.py"


def _status_lines():
    cp = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True)
    return cp.stdout.decode("utf-8", "replace").splitlines()


def _run_census(args):
    cp = subprocess.run([sys.executable, "-X", "utf8", str(_CENSUS)] + args, capture_output=True)
    txt = ((cp.stdout or b"") + (cp.stderr or b"")).decode("utf-8", "replace")
    return cp.returncode, txt


_before_lines = _status_lines()
_rc_green, _out_green = _run_census(["--selftest"])
_rc_red, _out_red = _run_census(["--fail-class", "SC"])
_rc_noroot, _out_noroot = _run_census(
    ["--root", str(ROOT / "_no_such_root_for_selftest_")])
_empty_dir = tempfile.mkdtemp(prefix="census_empty_")
_rc_empty, _out_empty = _run_census(["--root", _empty_dir])
_cp_shell = subprocess.run([sys.executable, "-X", "utf8", str(_SHELL)], capture_output=True)
_rc_shell = _cp_shell.returncode
_after_lines = _status_lines()

# 条件 3/4：**没跑 ≠ 通过**。红的那几次必须真的红，且必须说「判不了」。
assert _rc_green == 0, f"--selftest 不是 rc=0 而是 {_rc_green}"
assert _rc_red == 2 and "判不了" in _out_red, f"已知红的样本没红: rc={_rc_red}"
assert _rc_noroot == 2 and "判不了" in _out_noroot, f"不存在的 --root 没红: rc={_rc_noroot}"
assert _rc_empty == 2 and "判不了" in _out_empty, f"空 --root 没红: rc={_rc_empty}"
assert _rc_shell == 0, f"薄壳跑不通: rc={_rc_shell}"
# T2 项数从原始输出里**抽**（准则 32：句子里那个数必须来自量它的那段输出）
def _t2_items(txt):
    m = re.search(r"T2\s+计划任务目标文件\s+(\d+) 项", txt)
    return m.group(1) if m else "?"
_t2_green, _t2_empty = _t2_items(_out_green), _t2_items(_out_empty)
assert _t2_green != "?" and _t2_empty != "?" and _t2_green != _t2_empty, (_t2_green, _t2_empty)
# 条件 1：只读。⚠ 本仓是**共享工作树**（主会话同时在写），所以全树 status 可能被**别人**改动；
#   本件只断言**本脚本可能写的面**（`scripts/` + 本报告目录）**零变动**，并把全树 delta 原样打出来。
_added = sorted(set(_after_lines) - set(_before_lines))
_removed = sorted(set(_before_lines) - set(_after_lines))
_mine = [x for x in (_added + _removed)
         if "scripts/" in x or "docs/anchor/closure-20261102/" in x]
assert not _mine, f"本件的写面有变动: {_mine}"
# 静态证据：两支脚本里**没有任何写调用**（路径 ①②）
_srcs = {"_auto_path_census.py": _CENSUS.read_text(encoding="utf-8"),
         "family_carrier_check.py": _SHELL.read_text(encoding="utf-8")}
_wrcalls = {k: re.findall(r"write_text|\.write\(|open\([^)]*['\"][wa]", v) for k, v in _srcs.items()}
assert not any(_wrcalls.values()), f"脚本里有写调用: {_wrcalls}"
_h_before = (hashlib.sha256("\n".join(_before_lines).encode()).hexdigest()[:16], len(_before_lines))
_h_after = (hashlib.sha256("\n".join(_after_lines).encode()).hexdigest()[:16], len(_after_lines))

_delta_block = (
    ("- 全树 status：跑前 **%s 行** → 跑后 **%s 行** —— **本次 delta = 0**"
     "（这几次运行期间没有别的会话往这个共享树上写）。") % (_h_before[1], _h_after[1])
    if not (_added or _removed)
    else (
        ("- 全树 status：跑前 **%s 行** → 跑后 **%s 行**；本件写面 delta = **0**。" + NL
         + "- ⚠ **全树 delta 不为 0**（%d 增 / %d 删）—— 那是**别的会话**在这个共享树上写的，"
           "⛔ 不是本脚本；原样列出：" + NL
         + NL.join("  - " + x for x in (_added + _removed)[:6]))
        % (_h_before[1], _h_after[1], len(_added), len(_removed))
    )
)

_selfproof = f"""
#### 9.2.1 机制自证的**原始输出**（team-lead 2026-11-02 条件 3：⛔ 只贴绿的那次）

下面两段是生成本文件时**当场跑出来**的（`subprocess` 直取 stdout，⛔ 未经人手抄）。
返回码取自**子进程本身**（⛔ 不是管道里最后那个命令的 rc）。

**① 已知会红的样本**（`--fail-class SC`：人为让 `SC` 这一类读不出来）：

```
$ python -X utf8 scripts/_auto_path_census.py --fail-class SC   # rc={_rc_red}
{_out_red.rstrip()}
```

**② 正常样本**（`--selftest`：8 类全读 + 正控 / 负控 / 未接线 / 逐类注入）：

```
$ python -X utf8 scripts/_auto_path_census.py --selftest        # rc={_rc_green}
{_out_green.rstrip()}
```

#### 9.2.2 入口条件不成立时也会红（条件 4）

**③ 不存在的路径**：

```
$ python -X utf8 scripts/_auto_path_census.py --root C:/Users/<USER>/_no_such_root_for_selftest_   # rc={_rc_noroot}
{_out_noroot.rstrip()}
```

**④ 空目录**（`tempfile.mkdtemp`；仓根为空 ⇒ `PC` / `SC` / `WD` 读不出来）：

```
$ python -X utf8 scripts/_auto_path_census.py --root {_empty_dir}   # rc={_rc_empty}
{_out_empty.rstrip()}
```

⚠ ④ 里 `T2` 从 {_t2_green} 项掉到 **{_t2_empty} 项** —— 相对路径改从空仓根解析、4 个引用文件读不到。
**这正是它该有的行为**：入口变了，读数跟着变；读不出来的类进 **`判不了`**，⛔ 不折成 0。

#### 9.2.3 「只读」的现场（条件 1）

本仓是**共享工作树**（主会话同时在写），`git status --porcelain` 本来就有 **{_h_before[1]:,} 行**在册
⇒ 「clean git status」在这里**不是一个可用的判据**（别人一写，它就变）。
所以改按**两层**兑现：

| 层 | 读数 | 结论 |
|---|---|---|
| 静态：两支脚本里有没有写调用（`write_text` / `.write(` / `open(…,'w'/'a')`） | **0 处**（两支都 0） | 代码里**没有写路径** |
| 运行：`scripts/` + 本报告目录 的 status 变动 | **0 行**（delta 见下） | 本脚本的**写面**零变动 |

{_delta_block}

⚠ 这**不**证明脚本「永远不会写盘」（它会跑 PowerShell 查询），只证明**本次实测**在其写面上零变动 + 代码里无写调用。

#### 9.2.4 `family_carrier_check.py` 移到 `scripts/` 的四个条件

| 条件 | 证据 |
|---|---|
| ① 只读 | §9.2.3 的两次 hash 相同 |
| ② 零接线 | §9.2.1 的「自证 ③」逐条打出来：`_auto_path_census` 与 `family_carrier_check` 各 **8 类载体 0 处 · `tests/`+构建配置 0 处**；`Makefile` / `package.json` **不存在**（`pyproject.toml` 存在但 0 命中） |
| ③ `--selftest` 有牙 | §9.2.1 ①（已知红 rc={_rc_red}）与 ②（正常 rc={_rc_green}）**两条原样输出** |
| ④ 入口失败也红 | §9.2.2 ③ rc={_rc_noroot} · ④ rc={_rc_empty}，两次都打印「判不了」 |

"""

_s9 = f"""
## 9 · 23 条「无自动通路」族的**全域**复扫（2026-11-02；判决 0 变，证据改 6 格）

### 9.0 这一节治的是什么

§8.3 抽 5 条，**3 条证据「域选错」**。本节的对象 = 表内**首版**证据写成
「`.githooks` 与 `scheduler.py` 内 X 0 命中」的 **23 行**（按**首版**取证，⛔ 不是按现在的格内文字 ——
`A70` / `A160` / `A157` / `A114` / `A145` 五格的重写见 §9.4，它们现在已不提 `scheduler.py`）。
`#80` 已于 §8.2 翻为不成立，⛔ 不在内；`O4` / `17` / `A141` 在 §8.2 已先重写，本节用**同一把尺子**再量一遍。

⚠ 首版这 23 条的证据都是同一句：「`.githooks` 与 `scheduler.py` 内 X 0 命中 ⇒ 无自动通路」。
那句话的**结论**可能对，但它只证明「**这两个文件里**没有」—— 而「自动通路」这个域**不止这两个文件**。
本节把域**列全**（准则 24），再逐条重扫。

### 9.1 这个域的全部名字（⛔ 先有这张表，下面每个「0 处」才有意义）

| 码 | 类 | 项数 | 字符 | 怎么取 |
|---|---|---:|---:|---|
| H1 | Claude 钩子**命令** | 6 | 721 | `~/.claude/settings.json` 的 `hooks`（⚠ 用户级那一份；项目级两份**不存在**） |
| H2 | Claude 钩子**脚本** | 6 | 155,236 | 那 6 条命令指向的脚本正文 |
| T1 | 计划任务**定义** | 39 | 6,307 | `Get-ScheduledTask` 导出（Name / Path / State / Exec / Args） |
| T2 | 计划任务**目标文件** | 35 | 143,976 | 把 Exec/Args 里的 `.py/.bat/.cmd/.vbs`**及 `.ps1`** 解析成真路径并读正文（⚠ 2026-11-02 订正：上一版漏了 `.ps1` 且只读**第一个** action） |
| PC | `.githooks/pre-commit` | 1 | 43,988 | |
| SC | `src/agent/scheduler.py` | 1 | 55,786 | |
| WD | `watchdog.bat` + `watchdog_hidden.vbs` | 2 | 10,825 | |
| ST | 启动目录项 | 2 | 33 | `…\\Start Menu\\Programs\\Startup` 的文件名 |
| **合计** | **8 类** | **{_nitems}** | **{_chars:,}** | |

**`T2` 的两个缺口 = 【两个独立的失效模式】，⛔ 不许合并成「少算了 N 项」**（team-lead 2026-11-02 裁决 ①）

| # | 失效模式 | 今天会漏什么（按今天这 35 项**反事实重算**） | 只修【另一个】会怎样 |
|---|---|---|---|
| ① | **扩展名白名单缺 `.ps1`** | **5 项**，全是 `.ps1`（`_fcup_win_prep_20261029.ps1` · `_fcup_win_verifyprep_20261029.ps1` · `_fcup_win_preflight_20261030.ps1` · `_fcup_win_execute_20261030.ps1` · `_fcup_win_verifyexec_20261030.ps1`）⇒ 35 → **30** | 补了 `.ps1`、仍只读 `Actions[0]` ⇒ **34 项，仍漏 1** |
| ② | **只读 `Actions[0]`** | **1 项**：`FinAgent_FuturesMinute` 的**第 2 个** action 里的 `_fcup_min_backfill_all.py` ⇒ 35 → **34** | 读了全部 action、仍没有 `.ps1` ⇒ **30 项，仍漏 5** |

- ⭐ 两个漏集**交集 = 0**（实测）⇒ 它们⛔ 不是同一件事的两种说法：
  ① 是**候选集根本没收进来**（`.ps1` 从不进正则）；② 是**收进来了但被下标截断**（第 2+ 个 action 的路径从不进 blob）。
- ⛔ 本节**不给合并数**：合并会把**两条修法**读成**一条**，而只修一条时那个合并数**还会变**。
- ⭐ 成员正控必须**两条各喂一个**：① `_fcup_win_verifyprep_20261029.ps1`（只可能由 `.ps1` 白名单带进来）· ② `_fcup_min_backfill_all.py`（只在第 2 个 action 里）。
- 可复跑：`python -X utf8 docs/anchor/closure-20261102/_tmp/t2_gap_probe.py`（复用同一支 `scheduled_tasks()` / `task_targets()`，⛔ 不是第二份实现）。

**类名之外的「没查」（⛔ 别把本节读成全称）**：

1. **计划任务的触发器时刻表**：只读了 Name/Path/State/Exec/Args，⛔ 没读 `Triggers`
   ⇒「某个任务在某个时刻跑」这件事，本节**不覆盖**。
2. **`T2` 只展开一层**：任务 → 目标文件。⛔ 没展开 `.bat/.cmd` 内部再调用的脚本，
   ⛔ 也没展开 `H2` 脚本 `import` 的模块。
3. **服务 / 注册表 `Run` 键 / 组策略 / WSL cron**：⛔ 没查。
4. **期货线 18 个计划任务**：它们的**定义**在 `T1` 里、**目标文件**在 `T2` 里（都已被扫），
   但没有**逐条读它们的业务逻辑**（⚠ 这是**边界**，不是遗漏；也不做任何改动）。
5. **CI**：五类（`.github/workflows` · `.gitlab-ci.yml` · `Jenkinsfile` · `azure-pipelines.yml`
   · `.circleci`）**逐类查过，全部不存在**。⚠ 这是**两条通路**（team-lead 2026-11-02 要求的第二通道）：
   ① **索引**：`git ls-files | grep -Ec '\\.github/|gitlab-ci|Jenkinsfile|azure-pipelines|\\.circleci|\\.travis|appveyor'`
      ⇒ **0** 行（`git ls-files` 共 **3,826** 行，rc=0）；
      **反向对照** `git ls-files | grep -Ec '\\.ya?ml$'` ⇒ **8** 行 ⇒ 索引里**有** yml，只是**没有** CI 那一类
      （⇒ 这个 0 ⛔ 不是「索引读不到」造成的）；
   ② **工作区**：`ls -d .github .gitlab-ci.yml Jenkinsfile azure-pipelines.yml .circleci .travis.yml appveyor.yml`
      ⇒ 七个全部 `No such file or directory`。
   ⇒ 「没有 CI」有两票，且**有一条反向对照证明这两条通路不是恒 0**。

**正控覆盖 5/8 类**（team-lead 2026-11-02 裁决 ②）：

- **有标记正控的 5 类**：`H1`（`check_pending.py` 在钩子命令里）· `H2`（`check_pending.py` + 无扩展名的 `timeline-stop-hook` 在脚本集里）· `T1`（`FinAgent_ConceptBoard` 在任务定义里）· `T2`（`concept_board` + `data_integrity_sentinel` + 上面两个**成员**正控）· `SC`（backlog `#80` 在 `scheduler.py`）。
- **只有结构检查的 3 类**：`PC` / `WD` / `ST` —— 判据只有「项数 > 0 且读到过内容」。
  ⇒ ⚠ 这 3 类上的「0 命中」**弱于**上面 5 类：它证明「我读到了这个文件」，⛔ 不证明「我读对了这个文件」。
- ⚠ **`ST` 是 2 项 / 33 字符** —— 那只证明【启动目录非空】，⛔ 不证明它里面的东西是自动通路。

可复跑（8 类载体的**唯一实现**）：`python -X utf8 scripts/_auto_path_census.py --selftest`；
本族的 23 条读数：`python -X utf8 scripts/family_carrier_check.py`（薄壳，转调上面那支；2026-11-02 由 `_tmp/` 移入 `scripts/`）。

### 9.2 机制自证（准则 10：拿**已知存在**的样本喂一遍）

| 喂什么 | 应然 | 实测 |
|---|---|---|
| backlog #80（已知在 `scheduler.py:398`） | 必须命中 | **{sum(x[1] for xs in _pos1.values() for x in xs)} 处**（`SC`·`scheduler.py` L{_pos1['SC'][0][2]}）✅ |
| concept_board（已知是计划任务名） | 必须命中 | **{sum(x[1] for xs in _pos2.values() for x in xs)} 处**（`T1` 任务名 + `T2` 的 `.bat`）✅ |
| **data_integrity_sentinel**（已知在 `backup_task.bat`，T2 目标） | 必须命中 **T2** | **{sum(x[1] for xs in _pos3.values() for x in xs)} 处**（`T2`·`backup_task.bat`）✅ ⇒ T2 这一类**真的会被扫到**（team-lead 2026-11-02 要求的 T2 正控） |
| zzz_never_exists_zzz | **必须 0** | **0 处** ✅ ⇒ 它不是恒红 |
{_selfproof}
### 9.3 23 条逐条读数（数字由 9.1 的扫描**直接产出**，⛔ 不经人手抄）

| 条 | 标记（原证据里那个串） | 8 类载体上的命中 | 判读（人读每一处命中后写的） |
|---|---|---|---|
"""

for _r in _erows:
    _s9 += f"| {_r[0]} | {cell(_r[1])} | {cell(_r[2])} | {cell(_READ[_r[0]])} |\n"

_s9 += f"""
- **{_nzero} 条**在 8 类载体上**全 0**；其余 **{len(_erows) - _nzero}** 条有命中，**逐处读过**（判读列）。
- ⚠ 「命中」⛔ **不等于**「该条被守了」：本表的口径是「**这个词**出现在某个载体里」，
  而一条判据要求的是「**主语**是这件事」。所以判读列才是结论，命中列只是读数。

### 9.4 六条证据必须重写（其余 17 条的证据句**为真**，只是域窄 —— 见 9.5）

| 条 | 首版那句 | 为什么必须换 | 换成什么（已落进 §1 的表体） |
|---|---|---|---|
| A70 | 「`.githooks` 与 `scheduler.py` 内**预注册** 0 命中」 | **假**：`check_pending.py` 里有 4 处，且**登记簿本身**在盘（`docs/v3-preregistry.jsonl` **9 条**，append-only + 链式哈希，最近一条 2026-10-09；`pre-commit:182` 还有 `test_prereg_due_sentinel_is_wired` 锁着接线） | 改问**登记簿里有哪几条**：9 条**没有**「权重格 / 做空 / 排除高组形态」任何一条 ⇒ 两件设计项仍未立 |
| A160 | 同上 | 同上；且 `docs/mc4-exam-v3-prereg-20261019.md`（15,853 B）就在盘 | 预注册面存在；要的是「**采纳** v3 的重新预注册」，**未见**对应条目（⚠ 文档面 `docs/` 下 123 份 `*prereg*` 文件（.md 101）未逐读 ⇒ 只到「未见」） |
| A157 | 「**单变量** 0 命中」 | **假**：`check_pending.py:42` 的 `CRITIQUES` 逐字有「① 单变量证伪谬误」，每会话打印 | 3 处全是**自问清单**（无退出码、不阻断）⇒ 提醒不是闸；臂仍未设计 |
| N6 | 「**or 0** 0 命中」 | **假**：12 处（代码字面 7 · `backup_task.bat` REM 1 · 期货脚本 3 · `pre-commit` 的「for 0」子串 1） | **数据面**有**每日**哨兵（`data_integrity_sentinel.py --table stock_daily --days 3`，OBSERVE 无 `--strict`）；**代码面**仍无「哪一类 or 0 算缺陷」的判据 |
| A114 | 「**该条** 0 命中」 | **不可证伪**：全句没写扫的是什么串（准则 06） | 换成扫 `一手核验` ⇒ 0 处；`作用域` 2 处均无关 |
| A145 | 「内 0 命中」 | **不可证伪**：同上，没写标记 | 换成扫 `seed` ⇒ 0 处；`量级` 1 处是 `scheduler.py:219` 的负载注释 |

⚠ **这六条的判决一条都没变**（都仍是「仍成立」）。变的是**理由**——而理由才是下一轮复核时要再跑的东西。

### 9.5 另外三条：读数有噪声，但逐处读过、结论不变

- `57`：`750` 唯一一处是 `defect_claim_gate.py:144` 里 `--pid 27500` 的**子串**。
- `A143`：`margin` 9 处全在 `backup_task.bat` —— 那是**两融数据采集**（`market_china_market_margin_sh/_sz`），
  ⛔ 不是「判决行写 margin/σ」；`σ` 全类 0。
- `A148`：`enum` 4 处 + `enumerates` 1 处，全是 `enumerate()` 内建或一行注释 ⇒ 结论（未配 enum）不变。

### 9.6 可数结果

- **23 条里翻 0 条**（判决仍全是「仍成立」）。
- **6 条证据重写**（4 条原句为**假**：`A70` · `A160` · `A157` · `N6`；2 条原句**不可证伪**：`A114` · `A145`）。
- **{_nzero} 条**在 8 类载体上全 0（不需要重写，只是原句只点名了两类）。
- ⇒ 对 §8.3 那个建议的答复：**结论层面这一族是干净的**（0/23 翻），
  **证据层面不是**（6/23 必须换）。⚠ 这两件事**必须分开读**，⛔ 别用前者给后者背书。
"""

L.append(_s9)

_s10 = """
## 10 · team-lead 指定的「8 条逐条复核」（2026-11-02）

### 10.0 抽样规则（**原文**，⛔ 不许事后改）

- **抽样框** = §9.0 那 23 条族里，**证据至今仍是窄写法**（未被 §8.2 / §9.4 重写）的 **14 条**。
- **规则** = 按它们在 **§1 表内的数据行行号升序**，取**前 8 条**（行号从 §1 第 1 条数据行起算）。
- **结果** = `A41`(行 5) · `A71`(行 15) · `27`(行 31) · `57`(行 38) · `A142`(行 50) · `A143`(行 51) · `A146`(行 54) · `A147`(行 55)。
- ⚠ **为什么框不是「整族 23 条」**：按整族取前 8 会得到 `A41 A71 A70 A114 N6 O4 17 27`，其中 **5 条已在 §8.2/§9.4 被逐条量过**，只剩 3 条是新测。框改成「未重写的 14 条」是**按一条可核属性（有没有被重写过）**划的，⛔ 不是按「好不好查」挑的；被排除的 9 条逐条列在 §10.3。
- **每条三个字段**：`载体类（查了哪些）` / `载体类（⛔ 没查）` / `判决`。**判不出的写「判不了」**。

### 10.1 八条逐条

#### `A41` — 剩余 = 报告工具那一半有没有未落地的部分

- **载体类（查了哪些）**：8/8 —— H1 6 条钩子命令 · H2 6 个钩子脚本 · T1 39 个计划任务定义 · T2 35 个目标文件 · `PC` `.githooks/pre-commit` · `SC` `scheduler.py` · `WD` `watchdog.bat`+`watchdog_hidden.vbs` · `ST` 启动目录 2 项。
- **载体类（⛔ 没查）**：CI（五形态实测全无）· Windows 服务 / 注册表 `Run` / 组策略 / WSL cron · 计划任务的**触发器时刻表** · `.bat` 内部二次调用 · `H2` 脚本 `import` 的模块。
- **判决**：**仍成立**（按「报告工具那一半 = **产出**」读法）。`nature` 在 8 类载体上 **0 处**；工具本体**跑得通**（`--report` ⇒ 697 个 `.md` / **154 行**候选 / rc=0），且条目**自己写的双向夹逼判据 PASS**（坏样本 2/2 命中 · 带复验日的 0 命中）。
  ⚠ **但这个判决依赖一个歧义，必须写出来**：若「报告工具那一半」指**量具**，则它**已落地** ⇒ 那半**已不成立**；若指**产出**，则零外部调用者（§7.4）⇒ 仍成立。⛔ 本笔不改读法，只把这个歧义摆出来给主会话。
  ⚠ 顺带：格内「精度实测 **116 行／374 文件**」今天已过期 —— 现盘是 **154 行 / 697 文件**（同一命令）。

#### `A71` — industry/delist/report_date 转 category 的优化会不会静默换成本分档

- **载体类（查了哪些）**：8/8；**外加一条载体外的通路**：`src/` **全域**（`\bdelist|report_date` ⇒ **150 处**，全是把这两列当**字符串列**用）+ **类型转换面**（`astype("category")` / `Categorical` 在 `src/` ⇒ **0**）。
- **载体类（⛔ 没查）**：`logs/`、`tests/`、`docs/` 里的转换（3 处都在分析脚本里，不是生产路）· pandas 之外的 dtype（如 pyarrow dictionary）· `.bat` 内部二次调用。
- **判决**：**仍成立**。**该优化未落**（0 处转换）⇒「会静默换成本分档」仍是**预期风险**、不是**已发生**；「须显式立项」的前提未变。
  ⚠ 这条是本次 8 条里**唯一**用「载体外通路」推翻「8 类 0 命中」读法的：`industry/delist/report_date` 的宿主是 `src/` 的数据层，**本来就不可能**出现在钩子/计划任务里 —— 原证据的域**结构上选错了**（与 §8.2 的 `O4` 同族）。

#### `27` — 「你们只有 14 个」这个数

- **载体类（查了哪些）**：8/8；**外加 AST 直接求值** `src/agent/scheduler.py`（⛔ 不用正则）。
- **载体类（⛔ 没查）**：其它调度器/驱动（`driver.py` 等）的作业表 · 计划任务的触发器时刻表。
- **判决**：**仍成立**。`SCHEDULE` = **19** 元素 · `EVENT_BUDGET_MIN` = **19** 键（AST 现算，`time(9,25)` 这类调用在，`literal_eval` 会抛错 ⇒ 改按 `elts`/`keys` 计数）⇒ 对方「**你们只有 14 个**」仍不成立。

#### `57` — 是否补 750 轮转分批

- **载体类（查了哪些）**：8/8（`750` **1 处**，是 `defect_claim_gate.py:144` 里 `--pid 27500` 的**子串** ⇒ 实为 0）；**外加 `src/replay/universe.py` 的模块头 + 实现 + 测试**。
- **载体类（⛔ 没查）**：`replay` 驱动**是否真的**传了 `decision_time`（本轮只查到函数在盘、测试在调，⛔ 没查生产 driver）· 计划任务触发器时刻表。
- **判决**：**⭐ 拆判（两半判决不同）**
  - 「**未决定补 750 轮转**」⇒ **已不成立**：`src/replay/universe.py:16` 逐字「**2026-10-06 —— 补轮转【已实现】**」，`:334 def hunter_visible_pool(day, decision_time)`，`:18` 给出语义，`tests/test_replay_rotation_parity.py:137-147` 直接调用它。
  - 「**默认纳入轮转 / 用含轮转的宇宙重跑 replay 回测**」⇒ **仍成立**：`:23-25` 逐字「`hunter_scan_pool(day)`（不传 `decision_time`）仍只给核心池 = 旧行为」「⛔ 默认不纳入轮转 = **有意**：纳入会改变 replay 回测结果」。
- ⚠ **附带发现（账本与代码不同步）**：**账本 `57` 行**（**只这一行**）里 `2026-10-06` / `已实现` / `hunter_visible_pool` **三个串全 0 命中** ⇒ **该行**与代码不同步：代码 10-06 就实现了，`57` 行到今天还写着「未决定补」。
  ⛔ **作用域**：这是「**账本 `57` 行**不同步」，⛔ **不是「账本没记」** —— 别的行记没记，本笔**没查**（本笔只读了 `57` 这一格）。⛔ 本笔不改格（这是 F.1 的范围）。

#### `A142` — 口径 A（41/58）与 B（0/58，limit=5）的差别有一半来自参数

- **载体类（查了哪些）**：8/8（`41/58` **0 处**）；**外加盘上的测量件** `logs/tmp/_mc4/_alt_recheck_dualcaliber_20261102.json`（`n_candidates=58` · `coverage_B_max=0.0633` · `coverage_B_median=0.0133`）。
- **载体类（⛔ 没查）**：口径 A 的 `41/17` **本轮没重跑**（只读了盘上 JSON 的 B 口径字段）· ② 组的 `56.7% / 90–96%`（格内原文即标「全部转述未核」）。
- **判决**：**仍成立**，且实测比原句**更极端** —— B 的覆盖率**天花板 6.3%**，不是「一半来自参数」而是**几乎全部**。⚠ `56.7% / 90–96%` 仍未核 ⇒ ⛔ 不许引用（格内自己也这么写）。

#### `A143` — 判决行固定写 margin / σ，仍无强制

- **载体类（查了哪些）**：8/8（`margin` 9 处分 3 文件 = **两融数据采集**，⛔ 不是判决行 · `σ` **0**）；**外加全仓 `判决行` 载体扫描**（5 处全是一次性分析脚本里的注释/打印）；**外加新发现的一道闸** `docs/marathon/a1_prior_audit.py`（`VERDICT_ROW_IDS = ["M1".."M5"]`，判「§2.6 每行判决行的 `复活条件` 单元格必须非空」）。
- **载体类（⛔ 没查）**：那道闸**是否也被别的文档复用**（本轮只读了它自己的常量与 docstring）。
- **判决**：**仍成立**。新找到的闸**不守本条** —— 它的域是 `docs/marathon` 的 §2.6 五行，⛔ 不是「判决行必须写 margin/σ」。⚠ 这正是「**有牙的闸也可能是别人家的牙**」（记忆 `work-style-gauge-gate-is-not-a-verdict-gate`）。

#### `A146` — 报告须固定并报 906 / 837 / 86

- **载体类（查了哪些）**：8/8（`906` **0** · `去重率` **0**）；**外加** `scripts/ src/ tests/ .githooks` 的 `\\b906\\b`（**44 处 / 9 个文件**，全是 **K-906 题集**口径）+ 全仓 `.py/.bat/.ps1/.vbs`（**432 处**，`logs/` 383 · `scripts/` 44 · `docs/` 5）。
- **载体类（⛔ 没查）**：报告模板/配置文件里**间接**要求三个数的写法（若存在，字面扫描看不见）。
- **判决**：**仍成立**（`906` 没有任何一处是按「并报义务」判的、也不在任何自动通路上）。
- ⚠⚠ **但我必须写出一条 8 类扫描看不见的事实**：`scripts/d1_bingbao_report.py` **已经把这条义务写成了谓词** —— `subj_a146`（L123-130）+ `ok_a146`（L142），还有 `A146` 的正/负喂靶（L408「n = 906，据此算功效」· L415 同时给 837/86）。
  它**不是**自动通路：文件头逐字「**只读**…⛔ 不建闸…⛔ 任何测试或钩子都不许 import 它」（用户 2026-11-01 逐字裁决解冻的唯一一件），**全仓零调用者**。
  ⇒ 前提（**未上任何自动通路**）成立，但「**没有落地件**」这个读法是**错的** —— 落地件在，只是**没人跑**。⚠ 这是 §9 那张「8 类全 0」表的**结构性盲区**（见 §10.3）。

#### `A147` — 判决行仍不并报 ICC / design effect / 有效 n

- **载体类（查了哪些）**：8/8（`ICC` **0** · `design effect` **0**）；**外加** `scripts/ src/ tests/ .githooks` 全扫（`\\bICC\\b|design effect` ⇒ **0**）+ 全仓 `.py/.bat/.ps1/.vbs`（**141 处**，全在 `logs/` 108 · `docs/` 33，⛔ 无一在 8 类载体里）。
- **载体类（⛔ 没查）**：同 `A146`（模板/配置里的间接要求）。
- **判决**：**仍成立**。⚠ 这条**不能**说「全仓 0」—— 全仓有 **141 处**，只是**没有一处**是「判决行必须并报这三个量」的校验器；`scripts/ src/ tests/ .githooks` 才是 0。

### 10.2 八条的可数结果

- **维持 7 条** · **拆判 1 条**（`57`：一半已不成立）· **判不了 0 条** · **翻 0 条**（§1 的判决列这 8 行一个字没改 —— F.1 的约束）。
- **3 条的「8 类 0 命中」被证明是域选错或读法不完整**：`A71`（宿主在 `src/`）· `A146`（落地件在 `scripts/`，只是没接）· `A41`（量具 vs 产出的歧义）。
- **1 条的前提被证伪一半**：`57`（代码 10-06 已实现，**账本 `57` 行**未记 —— ⛔ 不是「全账本没记」）。

### 10.3 抽样框的补集（被排除的 9 条）+ 一个必须交代的盲区

- 被排除的 9 条：`A70` `A114` `N6` `O4` `17` `A141` `A145` `A157` `A160` —— 它们已在 **§8.2 / §9.4** 逐条量过。⚠ 这不是「它们没问题」，是「它们已经被单独量过」。
- ⛔ **盲区（本轮新发现，⛔ 不藏）**：`scripts/d1_bingbao_report.py` 覆盖的是 **A140 · A141 · A146 · A148 · A149 · A158 · A159 · A161** 这 8 行的「并报义务」谓词。
  ⚠ **精确说**：其中 `A141`/`A146`/`A158`/`A159`/`A161` 是 `subj_*`/`ok_*` 谓词；`A148` 是**逐 id 结构化读出**（计数）；`A149` **没有谓词** —— 脚本自己逐字打「没有可扫的桶表 ⇒ 判不了」（见 §12.2）。
  ⇒ §9 里对这 8 行（**族内**的是 `A141`/`A146`/`A148`/`A149`/`A158`/`A159`/`A161`）的「**8 类全 0**」读数，**只能读成「没有任何自动通路在做」**，⛔ **不能**读成「没有落地件」。
  ⇒ 特别是 `A141`：§8.2 那句「**无一**检查 docs 措辞（`含口径罚分` 载体 0 处）」**字面为真、读法为假** —— `ok_a141` 就在查 `含口径罚分`，只是不在自动通路上。⚠ 本条**判决不变**（仍成立），但证据句下次必须带上这个落地件。

### 10.4 回答 team-lead 的第 ③ 问：那 63 条里，族外抽查过几条

- ⚠ **先纠一个口径**：你的问法把「23 行」与「63 条」当互斥，**实测不是** —— 63 = **族内 23 + 族外 40**（族内 23 条本轮 0 翻）。
- **族外 40 条里，换过第二条通路复核过的 = 7 条**（17.5%）：
  `W59` · `60` · `A62`（§3 三条负控）· `A109`（§7.3）· `A135`（§6，首版判错后订正）· `N5`（今日本笔拆判）· `4`（§8.2 + 今日 from-import 通道）。
- **剩下 33 条族外「仍成立」⛔ 一条都没抽查** —— ⛔ 不许把这 33 条读成已核。
  ⚠ **2026-11-02 订正（就地补，原文不删）**：这一句写于 §11 之前；§11 又抽了 **8 条**（全是**新条**）⇒ **两个数都已过期**：
  「剩下 33」→ 未碰 **25**；「一条都没抽查」→ 已抽 **8**（族外已复核合计 **15**）。精确口径见 §11.2；⛔ 那 **25 条仍未核**。
- ⇒ 全表口径的一句话：**77 = 8 已不成立 + 6 判不了 + 63 仍成立**；其中 **63 = 族内 23（已全量扫 8 类载体）+ 族外 40（抽查 7 / 未查 33）**。⛔ 「全表已核」不存在。
  ⚠ **本段写于 §11 之前**：§11 又抽了 **8 条**（全是**新条**）⇒ 更新后的口径是 **族外 40 = 已复核 15 · 未碰 25**（见 §11.2）。
"""

L.append(_s10)
L.append(
    f"- ⚠⚠ **2026-11-02 第四次更新（§15 判决词改口径之后，以这一句为准）**：§15 抽了 **8 条**，但**没有一条进「已不成立」** —— "
    f"**3 条部分翻**（`106` · `115` · `A144`：合取前提里有一半被证伪，结论仍立或动作未销）· **5 条维持**"
    f"（`56` · `127` · `A139` · `A153`，以及 `A140` —— 那条我上一轮判「已不成立」，**已按 team-lead 的指正撤回**）⇒ "
    f"**77 = {len(NOT)} 已不成立 + {len(PARTIAL)} 前提为假 + {len(CANT)} 判不了 + {len(HOLD)} 仍成立**；"
    f"其中 **{len(HOLD)} = 族内 23 + 族外 {_FAM_OUT_HOLD}（已复核 {_FAM_OUT_REVIEWED} / 未碰 {_FAM_OUT_UNTOUCHED}）**。\n"
    "  ⚠ **第四值（`前提为假`）里只有 3 条来自 §15**（`106` · `115` · `A144`）；另外 3 条是后来的："
    "`A131`（§16 回读 01:53 段之后改判，`已不成立` → `前提为假（半②）`）· "
    "`N5`（改判，拆错了对象 → 按 `前提：` 原句重判 `前提为假（半①）· 半②③ 仍成立`）· "
    "`16`（改判，`已不成立` → `前提为假（半①）· 半② 仍成立`，2026-11-02 team-lead 裁决）。⛔ 别把这两批混成一批。\n"
    "  ⚠ **第四值是 team-lead 2026-11-02 定的**：「前提为假」⛔ 不许塞进「已不成立」—— 后者在读者眼里 = 这条不用再做 / 可关格，"
    "而这六条的活还在（`106` 的结论仍立 · `115` 半① 仍成立且 K5 未解 · `A144` 的「另立两臂」按保守读法没被销掉 · "
    "`A131` 的 4 处调用点仍不传 `task=` · `N5` 半②③ 仍成立 · `16` 的 10-08 仍未回填）。"
    "⛔ 上面 63 / 40 / 9-6-62 那几句是**当时**的口径，保留不删。\n"
)

# ================================================================ §11
# team-lead 2026-11-02 裁决 F：剩下的族外「仍成立」按**固定规则**抽 8 条
_S11_ROWS = [
    ("A26",
     "① A38 的「LLM 出候选进同一套 10 闸门」口径未定 ② `.env` 无 `IWENCAI_API_KEY` ③ 双账户审计只补了鳄鱼侧",
     "账本 `A38` 格（仍逐字「口径仍属 A38 本体待定」）· `.env` **键名** 20 个（⛔ 未读任何值；`IWENCAI` 0 个）· "
     "`market_data.db` 只读（`file:/D:/…?mode=ro` + `query_only=1`）：`llm_call_log` **36 行**，`account` 只有 `portfolio_2`，"
     "`executed_json` **36/36 NULL**（猎豹 0 行）",
     "A38 的**将来**口径（无对象可查）· LLM 供应商侧配置 · `orchestrator.py` 的运行时分支",
     "维持（3 个子项全成立）。⚠ 读数变化：`executed_json` 由格内 21/21 长到 36/36（行数增长，比例不变）⇒ 结论不变"),
    ("A27",
     "词表闸分不清「断言」与「引用」；一般解仍未解（`_freeze_mention` 仍是名单）",
     "`H2` 载体 `scripts/defect_claim_gate.py` **全文**：`_CLAIM` 元组逐字仍是 **10 个词**（缺陷/故障/停摆/失效/死代码/死分支/坏了/异常停/生产问题/正在发生的问题）；`_freeze_mention` 出现 **2 次**",
     "`H1`/`T1`/`T2`/`PC`/`SC`/`WD`/`ST`（本条不是「有无自动通路」类，域不适用）· 运行期误拦率（本轮没喂靶）",
     "维持（判据形状未变）"),
    ("A80",
     "触发点① 是日历日 **2027-03-31**（未到）；② 本轮结清；③ 轮 94 结清",
     "当场日期 **2026-11-02** < 2027-03-31 ✓（纯日期算术）· 账本格尾的 ②③ 结清记录",
     "⛔ **没有重跑** `scripts/_probe_coverage_distribution.py`（它自声明只读，但自述要 ~90min 的「36 次重活」）⇒ "
     "**③「3–5% 区间有没有第二个显著因子」这一半是转述，⛔ 未核**",
     "维持（①未到已足以维持）；⚠ 但 ③ 那一半不是本笔量的"),
    ("A87",
     "到期点 466 交易日 ≈2028-08 未到；且本仓日历上界实测 2026-12-31",
     "`src/utils/calendar.py:216` 逐字「**1990-12-19 … 2026-12-31（8,797 个交易日）**」· `:232` 逐字「`_trading_dates` 实测已排序（首 1990-12-19 / 末 2026-12-31）」· 当场日期 2026-11-02",
     "`466 交易日` 这个数**怎么算的**（格内自记「仍未核」，本笔也未核）· `≈2028-08` 的换算",
     "维持（上界 ≪ 到期点）"),
    ("A68",
     "本条从未定义「什么叫做完」（格内只有『待办（2026-09-24 登记）』＋一条复核指针）",
     "账本 L300 **全文 1,661 字符逐行读完**：仍只有「待办（2026-09-24 登记）」+ 复核指针 + 本线三段式（三段式自己写「前提：本条从未定义…」）",
     "用户裁决（无对象）",
     "维持"),
    ("A66",
     "审计 D12 逐字「条目没有任何一句给出『这 25 项算什么状态才叫做完』」⇒ 缺的是【完成定义】",
     "账本 L302 **全文 2,503 字符逐行读完**：仍无完成定义；格尾三段式仍是「谁能解：用户…」",
     "审计 D12 **原件**（`docs/audit-staleness-20260925/…`）本笔未开 ⇒ D12 那句是**转述**（引自账本）· 25 项的当前处置状态未逐条数",
     "维持"),
    ("A118",
     "⏳ 等 D12 族级口径（34 条）—— 拦它的仍是那条族级口径；口径未定 ⇒ 结构上关不掉",
     "账本 L313 **整行 13,795 字符读全**（状态格 13,119 → 归一化 **11,423 字符逐字读完**，首 0 → 末，⛔ 无窗口）；"
     "7 段陈述（09-27 · 09-28 · 09-30 · 10-02 · 10-03 · 10-31 · **11-02 01:53**）**互不矛盾**，末段逐字"
     "「拦它的仍是 D12 族级口径」「本条落桶 (b) 已挂起，⛔ 不可收口」",
     "⭐ **`34` 已复核，但它的载体不是 `keepclass.json`**：逐字定义在 `docs/keep-reason-taxonomy-20260926/README.md:52`"
     "「本批 keep 里 `class` 含 `D12` 的有 **34** 条（…拆成 20/6/4/4）」。"
     "⛔ **不跑** `keepclass_build.py`（team-lead 裁决：`:204` 模块级 `json.dump(...open(...,\"w\"))` 一跑就覆盖 `logs/tmp/keepclass.json`，无 `--dry`）；"
     "改从**它的上游**只读复算：`docs/audit-staleness-20260925/AUDIT-S1..S8.json` 里 `action=keep` **111** 行，`class` 含 `D12` ⇒ **34** ✓。"
     "⚠ 但那句的 **20/6/4/4 分桶我复现不出来**：按 `(shard,rec_idx)` 接到两份 `keepclass.json` 只命中 **31/34**（`S5` rec 18/25/26 三行两边都没有），分布 = **20/6/2/3** ⇒ **分桶标未核**。"
     "（两份 `keepclass.json` 的 `reason_type` 也都**不等于 34**：111 份 75/22/9/5 · 112 份 75/23/9/5。）",
     "维持（**全文读完**，不是窗口）"),
    ("T4",
     "`FAST_TRACK_READ_ONLY=True` 使该路今天不可达（阻断甲：`portfolio.py` 的 `return` 早于 `_session` 赋值）",
     "`src/simulation/paper_broker.py`：`:27 FAST_TRACK_READ_ONLY = True` · `:28` 两个账户都在集合里 · `:187` 短路判据 · "
     "`src/simulation/portfolio.py:88 if use_sqlite3:` → `:131 return` → `:133 self._session: Session = get_session()`（**顺序未变**，`_session` 仍在 `return` 之后、块外）· "
     "`src/agent/trading_daemon.py:2211 pf._session.commit()`（**无守卫**，异常仍被上一条 `except Exception: continue` 吞）",
     "`_redeploy_cash` 的**运行期**可达性（只做了静态读）· 交易路径的任何执行（⛔ 按边界不碰）",
     "维持。⚠ **符号未变，行号漂移 215 行**：`pf._session.commit()` 由格内记的 `:1996` → `:2211`（`2211 − 1996 = 215`）"),
]
_s11 = f"""
## 11 · 族外「仍成立」的 8 条抽样（team-lead 2026-11-02 裁决 F）

### 11.0 抽样规则（⛔ 事后不改：先定规则，再抽，再量）

⚠ **抽样方式的强度上限（team-lead 2026-11-02 要求写进正文）**：本节 8 条是**按账本行号升序的系统抽样**，⛔ 不是随机抽样 ⇒ 这 8 条的「维持率」**只能描述这 8 条**，⛔ 不许外推成「那 25 条里有多少会维持」（行号与条目年龄/主题相关）。同一条限制适用于 §13。

- **框**：§10.4 的**族外 40 条「仍成立」**（= 63 仍成立 − 族内 23）。
- **排除**：已在别处复核过的 **7 条**（`W59` `60` `A62` `A109` `A135` `N5` `4` —— 见 §10.4 名单）。
  ⚠ 排除依据是一条**可核属性**（「本文件里有没有一条对它的第二条通路复核」），⛔ 不是「好不好查」。
- **排序**：按**账本行号升序**（`docs/backlog-master-20260917.md` 里该 id 所在行号）。
- **取前 8 条** ⇒ 顺序为 `A26`(ledger L232) · `A27`(ledger L233) · `A80`(ledger L260) · `A87`(ledger L286) · `A68`(ledger L300) · `A66`(ledger L302) · `A118`(ledger L313) · `T4`(ledger L2256)。
  （⚠ `A62`(L247) 落在**排除名单**里，所以它**不进这 8 条**；它的读数仍当场重算了，记在 §11.3 当**顺带发现**。）
- **口径**：三字段 —— **载体类（查了哪些）** / **载体类（⛔ 没查）** / **判决**。判不出 ⇒ 写「判不了」。

### 11.1 八条逐条

| 条 | 前提原句（摘） | 载体类（查了哪些） | 载体类（⛔ 没查） | 判决 |
|---|---|---|---|---|
"""
assert len(_S11_ROWS) == 8, f"§11 抽样表不是 8 条而是 {len(_S11_ROWS)}"
for _i, _p, _yes, _no, _v in _S11_ROWS:
    # ⚠ 首格**不用**反引号：§1 的落盘守卫按 `| \`` 前缀数表行，
    #   本表若也用那个前缀会被并进 77（同族：输出物不许落进它自己的扫描范围）。
    _s11 += f"| **{_i}** | {cell(_p)} | {cell(_yes)} | {cell(_no)} | **{_v}** |\n"

_s11 += """
### 11.2 可数结果与它改了什么

- **维持 8 条 · 拆判 0 · 判不了 0 · 翻 0** ⇒ §1 的判决列**一个字没动**。
- ⚠ **1 条有一半是转述**：`A80` 的触发点 ③（未重跑那支 ~90min 探针）。
- ⚠ **`34` 与「`34` → 20/6/4/4」是两件事，⛔ 不许合成一句**：`34` 已核（口径 = `AUDIT-S1..S8.json` 里 `action=keep` **111** 行 · `class` 含 `D12`），
  **分片分布我复算过**：`S1 0 · S2 2 · S3 2 · S4 4 · S5 8 · S6 1 · S7 17 · S8 0 = 34`（样例 `A44` / `A69` / `A51` 都能在对应分片里定位）；
  而 **`20/6/4/4`** 那套分桶**只复现出 20/6/2/3、命中 31/34** ⇒ **⛔ 不引**（见 §11.1 的 `A118` 格）。
- ✅ **1 条已从「窗」补成「全文」**：`A118` —— 首版只读首 1,000 + 尾 400（1,400 / 13,795 ≈ 10%），
  而它**要下的是一句否定全称**（「格内仍然没有 X」）—— 按准则 25，窗口结构上判不了那句话；本笔**改了做法**：整行 **13,795** 字符（状态格 13,119 → 归一化 **11,423**）**逐字读全**，判决仍为维持，但**依据换成了全文**。
- ⚠ **1 条行号已漂**：`T4` 的 `pf._session.commit()` 由格内记的 `:1996` → `:2211` —— **符号未变，行号漂移 215 行**（`2211 − 1996 = 215`），结论不变。
- ⛔ **不许把本节读成「40 条都查过了」**：本节 8 条**全是新的** ⇒ 族外 40 里已复核的 = **7 + 8 = 15**，**完全没碰 25**。
  ⇒ 精确口径：**族外 40 = 已复核 15 · 未碰 25**（⛔ 不是 40）。
  ⚠ **2026-11-02 更新**：§13 又抽 8 条（其中 `16` 翻）⇒ **本节这两个数已过期**，现口径 = **族外 39 · 已复核 23 · 未碰 16**（见 §13.2）。

### 11.3 §11 顺带查出来的一个措辞缺陷（`A62`）—— **已在 §1 的 `A62` 格改正**

- 首版 `A62` 证据只有一句「`grep -rn "sigma_eta *=" src` ⇒ 0 命中」——**这句是真的**，但它容易被读成「`src/` 里根本没有 `sigma_eta`」，那**是假的**。
- 实测（team-lead 2026-11-02 裁决 ⑥）：`src/` 里 `sigma_eta` **13 行 / 15 次出现**（⚠ 两个单位——他说「15 处」按**出现次数**，我按**行**复算得 13，同一事实），**全部**在 `src/simulation/d5_execution_gate.py` 自身（dataclass 字段 `sigma_eta: UpperBound` · `isinstance(self.sigma_eta, UpperBound)` · 公式 `x.sigma_eta.value` 等）。
- 真正成立的那句是：**`src/` 里没有任何一处给 `D5ExecutionGate` 传 `sigma_eta`**（`D5ExecutionGate(` 在 `src/` **0 次实例化**；AST 关键字实参 `sigma_eta=` 在 `src/` **0 处**）。
- ⇒ 判决不变（仍成立）。**§1 的 `A62` 格现在两半并列**（半①「有 13 行/15 次」+ 半②「零处传参」）—— ⛔ 只留半② 会让下一个读者以为 `src/` 里根本没有 `sigma_eta`。
"""
L.append(_s11)

# ================================================================ §12 落地件
_LAND_ORDER = ["A41", "A71", "27", "57", "A142", "A143", "A146", "A147",
               "A148", "A149", "A158", "A159", "A161", "W62"]
assert set(_LAND_ORDER) == set(_LANDING)
for _i in _LAND_ORDER:
    _lv = _LANDING[_i][0]
    assert _lv == "无" or _lv.startswith("有但无通路：") or _lv.startswith("有且在通路上："), (_i, _lv)
    # 「仍成立」的判决旁边才加这一格 ⇒ 这 14 条的 §1 判决必须仍是「仍成立」
    assert ROWS[_i][1] == "仍成立", f"§12 的 {_i} 在 §1 不是「仍成立」而是 {ROWS[_i][1]}"

_s12 = f"""
## 12 · 14 条未重写行的 `落地件` 字段（team-lead 2026-11-02 裁决 G）

### 12.0 为什么加这一格

§9 的读数回答的是「**有没有东西自动在做这件事**」；它**答不了**「**这件事有没有件在盘**」。
2026-11-02 实测的 `A146` 就是反例：8 类载体 0 处，而 `scripts/d1_bingbao_report.py:134` 的
`ok_a146` 就在判这条义务 —— 只是**没人跑**。
⇒ 从本轮起，这 14 条（= 23 族 − 9 条已重写）每条「仍成立」旁边必须有一格 `落地件`。

### 12.1 三值与判据

| 值 | 含义 | 需要什么证据 |
|---|---|---|
| **`无`** | 盘上没有实现这条义务的件 | 「载体 0 命中」**只支持这一值**；⚠ 还要说明搜索面 |
| **`有但无通路：<路径>`** | 件在，但没有任何自动通路会跑到它 | **必须点名文件**，并给出「谁调用它 = 零」的读数 |
| **`有且在通路上：<路径>`** | 件在，且在自动通路的调用链上 | 必须点名文件 + 那条通路 |

⚠ **`有且在通路上` = {_land_yes}**：本族 14 条**一条都没有**。
「仍成立」与它不矛盾 —— 「有件但没人跑」正好就是「没有自动通路」。

### 12.2 14 条逐条（`落地件` 单列在此：§1 的 5 列是 F.1 的契约，⛔ 不加第 6 列）

| 条 | 8 类载体读数 | 落地件 | 依据（为什么是这个值） |
|---|---|---|---|
"""

for _i in _LAND_ORDER:
    _lv, _basis = _LANDING[_i]
    _s12 += f"| **{_i}** | {cell(_READ[_i])} | {_lv} | {_basis} |\n"

_s12 += f"""
### 12.3 计数与它改了什么

- `有且在通路上` = **{_land_yes}** · `有但无通路` = **{_land_nopath}** · `无` = **{_land_none}** · 合计 **{_land_yes + _land_nopath + _land_none}**。
- ⇒ 本族的「仍成立」= **没有自动通路**，⛔ **≠ 没有落地件**：**{_land_nopath}/14** 有件（全部无通路）。
- ⚠ `无` 的 6 条里，`W62` 的「无」**只覆盖已搜范围**（8 类载体 + ②③④ 三个脚本的字面搜索），⛔ 不是全仓证明。
- ⚠ 本节**不改任何判决**：这 14 条在 §1 的判决仍是「仍成立」，一字未动。
"""
L.append(_s12)

# ================================================================ §13
# team-lead 2026-11-02 绿的第二轮 8 条：**规则先写、后抽、再量**
_S13_RULE_SENT = [
    "A56(ledger L202)", "A20(ledger L215)", "A134(ledger L229)", "16(ledger L2396)",
    "24(ledger L2409)", "40(ledger L2440)", "45(ledger L2450)", "53(ledger L2463)",
]
_S13_ROWS = [
    ("A56", "L202",
     "用户 2026-09-26「修④保⑤」逐字保留 ⏳ 显示 ⇒ 与实质工作无关；…实质工作（方向件 §10 落盘）已于 11-01 完成、11-02 复核在盘（44,942 B）",
     "账本 `:202` **整行 4,158 字符**（⛔ 窗口，逐字读全）：`修④保⑤` **5 次** · `用户 20xx-xx-xx` **4 次** · `⏳` **5 个** · "
     "`2026-11-02` **2 次**（两次都是本线自己的复核/三段式，⛔ 无新用户裁决）；"
     "方向件 `docs/decision-ai-agent-direction-20261004.md` = **44,942 B** ✓（mtime 2026-11-01 13:23:02；`DSR_N_TRIALS` 3 处 · `PBO` 6 处）",
     "用户私下的新裁决（无通路可查）",
     "维持"),
    ("A20", "L215",
     "前提 = 盘上出现活实例 ≥1（三个盲区里 ②③ 今天在盘上没有可数载体）",
     "AST 读 `scripts/defect_claim_gate.py`（⛔ 不用子串判，会踩「缺陷」里的「缺」）：`_CLAIM` **1 处赋值 · 10 个元素**，逐字 "
     "`['缺陷','故障','停摆','失效','死代码','死分支','坏了','异常停','生产问题','正在发生的问题']`；"
     "`缺失` / `没有` / `不存在` / `死亡` 对 10 个元素逐个 `in` ⇒ **4 × False**",
     "运行期误拦率 · 钩子在真实 Stop 事件上的行为（本轮没喂靶）",
     "维持"),
    ("A134", "L229",
     "外部退市收益源未到手（用户 2026-10-31 已裁：⛔ 不合成出场价、⛔ 不改判据）",
     "① `market_data.db` **只读**（`file:///…?mode=ro` + `query_only=1`）：**115 张表**，表名含 `delist`/`退市` = **0**；"
     "全库列名含 delist 的**只有** `stocks.delist_date`（`delist_date<>''` = **439** 行）。"
     "② `<EXCLUDED_DATA_ROOT>` 顶层 **52 项**，递归文件名含 delist 的 **11 个命中全是假命中**（npm-cache 里的 `NodeList*.js`，"
     "`deList` 子串）⇒ **无退市收益数据集**。"
     "③ `src/` `scripts/` `tests/` 全文 `delisting return|退市收益` = **1 处**，且是 `tests/test_no_wrongly_closed_items.py:225` "
     "引用账本原话 ⇒ ⛔ 无实现",
     "采购/授权侧（谁能拿到源 = 用户）· 期货/分钟线库",
     "维持"),
    ("16", "ledger L2396",
     "逐表 cadence 尚未落成配置（3 张同沿 + plate_boom 事件驱动已裁，但未写进代码），且 10-08 未回填",
     "⭐ **合取句 ⇒ 拆两半**。**半① 已不成立**：`scripts/freshness_sentinel.py:179` `observation_sentiment` · "
     "`:181` `observation_daban_opportunity`（`RULES`，`tol=0`）· `:381` `observation_plate_boom` 在 `EVENT_GATED`；"
     "回归锁 `tests/test_observation_cadence_16.py`（`wc -l` = **140** · **6,544 B**）docstring 逐字「这两件事今天**已经**在 "
     "`scripts/freshness_sentinel.py` 里成立了（`RULES` 三行 tol=0 · `EVENT_GATED` 一行）」。**锁跑了两臂**（`…/Python311/python.exe`，pytest 9.1.1）："
     "真脚本 **5 passed · rc=0**；坏副本（`_make_bad_sentinel.py`：`tol` 0→1 + `plate_boom` 塞回 `RULES`，两处各命中 1）⇒ "
     "**3 failed / 2 passed · rc=1**，红的正是「落后 1td 判 OK」那条放松方向。"
     "**半② 仍成立**：只读实测 2026-10-08 —— `observation_sentiment` **0** · `observation_daban_opportunity` **0** · "
     "`observation_plate_boom` **0**，而 `stock_daily` 10-08 = **7,092** 行（另 `observation_overseas_macro` 10-08 = 1 行，"
     "⚠ 不在前提点名的 3 张里）",
     "⚠ **回归锁已跑（不再算未查）**。仍未查 = 哨兵在**真实调度里**有没有每天被跑到 —— 这把锁钉的是**规则形状**，⛔ 不等于它在自动通路上",
     "⭐ **已不成立**（半① 已不成立 / 半② 仍成立）；下一动作 = 前提只留半②"),
    ("24", "ledger L2409",
     "W59 的前置 C13（`capacity_min_amount_falsified`）重估 —— `scripts/_cost_rerun_results.json`（mtime 2026-10-05 22:28）逐字 "
     "`downstream_gate_W59` = state false · false_due_to [capacity_min_amount_falsified(C13)] · not_due_to [cost_caliber_rerun_script_missing]",
     "`scripts/_cost_rerun_results.json` 在盘：mtime **2026-10-05 22:28:37**（**28 天前**）；"
     "递归找 `downstream_gate_W59` 得 **1 个对象**，逐字 `{\"state\": false, \"false_due_to\": [\"capacity_min_amount_falsified(C13)\"], "
     "\"not_due_to\": [\"cost_caliber_rerun_script_missing\"]}` ⇒ **与前提逐字相同**",
     "C13 的**重估本身**（不在本行；重跑 `reverify_cost.py` = 新研究，超出本线）",
     "维持"),
    ("40", "ledger L2440",
     "别名行，结论全在 `O4`（见 O4 行）；02:14 裁「以 O4 为准」仍在",
     "账本 `:2440` **整行 4,294 字符**：仍写「读本条请以 `O4` 为准」且自身无独立结论；"
     "`O4` 行（`:2165`，**5,443 字符**）三分仍是「**判不了**」，02:14/02:17 两次裁决都在；"
     "`O4` 的前提（全 8 类载体扫完，仓内**无脚本读 `LastTaskResult`**）在 §1 的 `O4` 行判**仍成立**",
     "⚠ 本条**没有独立对象**可查（这就是它的形状，⛔ 不是遗漏）⇒ 它的判决是**继承** `O4` 的，不是第二次独立复核",
     "维持（**继承**；⚠ 见「没查」格）"),
    ("45", "ledger L2450",
     "`python -X utf8 scripts/pead_check_closure.py` ⇒ rc=0 · `closure_verdict = blocked` · 阻塞 = `Q3d not_computable`（2026-11-02 01:07 本笔实跑）",
     "⛔ **未重跑**（`scripts/pead_check_closure.py:248` 是**无条件** `OUT.write_text(...)`，无 `--dry`、无只读入口）⇒ 改核**产物**："
     "`docs/pead-residual-20261004/check_closure_audit.json` = **2,337 B** · sha256_16 **`14a90bd98cbaa727`**（格内记 `14a90bd9…` ✓）· "
     "`closure_verdict = blocked` · `C_review_status.Q3d = not_computable` · mtime 2026-11-02 02:06:14",
     "⚠ `rc` 本身（未重跑）· `Q3d` 的独立复算",
     "维持（⚠ 口径 = **产物未变**，⛔ 不是重跑）"),
    ("53", "ledger L2463",
     "S1 =「正文含六位数字命中」−「正文含括号码命中」今天 = 133 ≠ 0；S2 今天必红（money 覆盖 64.37% ≥ 门槛 ⇒ 仍靠「任何数字」兜底）",
     "先核探针**无写调用**（`logs/tmp/_mc4/_probe_w42_55_20261101.py` **178 行**，全文只有 `sqlite3.connect('file:…?mode=ro', uri=True)`；"
     "`write(`/`INSERT`/`UPDATE`/`unlink` **0 处**）⇒ 再跑，**rc=0**：`bare_hit` **324** · `paren_hit` **191** ⇒ 差 **133**（逐位复现）；"
     "money **3,380 / 5,251 = 64.37%**（逐位复现）",
     "⚠ **「门槛」的数值不在本行里**（行内只写「≥ 门槛」）⇒ 「必红」这半**按行内自带的数判**；门槛本身未核",
     "维持"),
]
assert len(_S13_ROWS) == 8, f"§13 抽样表不是 8 条而是 {len(_S13_ROWS)}"

_s13 = f"""
## 13 · 族外第二轮抽样（team-lead 2026-11-02 绿的第 2 个 8 条）

### 13.0 抽样规则（**写在抽之前** —— ⛔ 事后不改）

- **框**：§10.4 / §11.2 的**族外 40 条**里**尚未复核的 25 条**（= 40 − 已复核 15；已复核的 15 条 ⛔ 不进框）。
- **排序**：按**账本行号升序**（`docs/backlog-master-20260917.md` 里该 id 所在行号）。
- **取前 8 条** ⇒ 顺序为 {' · '.join(f'`{x.split("(")[0]}`({x.split("(")[1]}' for x in _S13_RULE_SENT)}。
- ⚠ 这串顺序在**开抽前**已发给 team-lead，⛔ 不是量完再挑的。
- ⚠⚠ **抽样方式的强度上限（team-lead 2026-11-02 要求写进正文，⛔ 不是只写在代码里）**：本节 8 条是**按账本行号升序的系统抽样**，⛔ **不是随机的** ⇒ 这 8 条的「维持率」**只能描述这 8 条**，
  ⛔ **不许外推成「那 25 条里有多少会维持」** —— 行号与条目年龄/主题相关（准则：**判据要求的强度不能超过抽样方式给得起的强度**）。
  ⚠ 具体到本节：`16` 那一条翻了，**它翻的原因**（合取句里有一半被代码证伪）**能不能在别的条上复现，本节给不出**。
- **口径**：与 §11 同三字段 —— **载体（查了哪些）** / **载体（⛔ 没查）** / **判决**；判不出 ⇒ 写「判不了」。

### 13.1 八条逐条

| 条 | 账本行（`ledger` = `docs/backlog-master-20260917.md`） | 前提原句（摘） | 现盘证据（命令 + 读数） | ⛔ 没查 | 判决 |
|---|---|---|---|---|---|
"""
for _i, _ln, _p, _yes, _no, _v in _S13_ROWS:
    # ⚠ 首格同样**不用**反引号：§1 的落盘守卫按 `| \\`` 前缀数表行（同族：输出物不许落进它自己的扫描范围）
    _s13 += f"| **{_i}** | {_ln} | {cell(_p)} | {cell(_yes)} | {cell(_no)} | **{_v}** |\n"

_s13 += f"""
### 13.2 可数结果

- **维持 7 条 · 翻 1 条（`16`）· 判不了 0 条** ⇒ §1 的判决列**改动 1 行**。
- **`16` 为什么整条翻**：它的前提是「cadence 未落 **且** 10-08 未回填」的**合取句**；半① 被代码与回归锁证伪 ⇒ 合取为假。
  ⚠⚠ **落桶已订正（2026-11-02 team-lead 裁决）**：本节写「→ 已不成立」是**错的落桶** —— 半② 仍成立 ⇒ 活还在 ⇒
  按四值定义应落 **`前提为假（半①）· 半② 仍成立`**（`已不成立` 在读者眼里 = 可关格）。§13 的**测量**一个字没改，只有这一格换了桶。
- **2 条的判决是「借来的」，⛔ 不算第二次独立复核**：`40`（别名行，结论在 `O4`）· `45`（未重跑，只核产物字节）。
  ⚠⚠ **`45` 这一半已在 §15 之后解除**（team-lead 2026-11-02 读穿脚本后指定两条只读通路）：`--selftest` **5/5 [OK] · rc=0（双向都变）**
  + 改道重跑 `cmp` **rc=0** ⇒ `45` 现在是**真·第二次复核**，⛔ 不再算借；`40` 仍是借的（别名行，结论在 `O4`）。
- **1 条有一半没核**：`53` 的「门槛」数值不在行内。
- ✅ **1 条原来标「没跑」的，已当场补跑**：`16` 的回归锁 —— 真脚本 **5 passed · rc=0**、坏副本 **3 failed / 2 passed · rc=1**（双向都量到）；⚠ 那句「只做了静态读」是本笔**用错解释器**造成的**可避免的未核**（默认 `python` 3.14 无 pytest，而本机 `Python311` 装着 **9.1.1**）。
- **族外口径更新（⚠ 两个分母别相减）**：累计**复核过 23 条**（= 15 + 8），其中 `16` 已翻出「仍成立」集 ⇒ 剩下的 **族外 39 = 已复核 22 · 未碰 17**（未碰 = 25 − 8）。
  ⚠ 若写成「已复核 23 / 未碰 16」，那 23 里含着已经不在这个集合里的 `16` —— 两处口径不同。
  ⚠⚠ **这两句是 §13 时点的数，已被 §15 取代**：当前口径 = **族外 35 仍成立 = 已复核 26 · 未碰 9**（见 §15.2）。

### 13.3 顺带查出来的两件事（⛔ 都不改判决）

- ⚠ **`A56` 行首的报告指针是旧路径**：格内写「报告 `docs/_digest/verify-honest-eval.md`」，而 `docs/_digest/` **已不在仓内**（全树 `rglob("verify-honest-eval*")` = **0**）；按 basename 全盘枚举只在
  `<EXCLUDED_DATA_ROOT>/docs-archive-20261030/docs/_digest/verify-honest-eval.md` 找到（**23,113 B** · mtime 2026-09-23 22:01）。
  ⇒ 那是 2026-10-30 归档搬走的**旧指针**，⛔ 与本条前提无关（本条量的是**方向件** `docs/decision-ai-agent-direction-20261004.md`，44,942 B ✓）。
  ⚠ 但下一个人按格内路径去读会 **miss** ⇒ 记在这里。
- ⚠ **`45` 那个产物 mtime 是 2026-11-02 02:06:14**，晚于格内记的 01:07 那次运行 ⇒ 说明它**在 01:07 之后又被写过一次**（字节相同：2,337 B / `14a90bd98cbaa727`）。⛔ 本笔没查是谁写的（可能是另一条线）。
- ⚠ **2026-10-08 为 0 的表**不止前提点名的那 3 张（team-lead 2026-11-02 提示，本笔**自己复量**）：本库 `observation_*` 共 **14 张**（`sqlite_master` 列名），逐张查 `date='2026-10-08'` ——
  **0 行**：`observation_sentiment` · `observation_daban_opportunity` · `observation_plate_boom` · **`observation_seal_quality`** · **`observation_policy_events`**（后者 `MAX(date)` 只到 **2026-10-19**）；
  **非 0**：`auction` **5,400** · `ths_hot` **100** · `uplimit_reason` **43** · `plate_rank` **15** · `factor_pnl` **12** · `overseas_macro` **1**；
  ⚠ 另 **3 张没有 `date` 列**（`observation_ai_report` / `observation_deadzone_env_state` / `observation_deadzone_state`）⇒ 这个问法对它们**问不出来**（⛔ 别读成 0）。
  ⇒ 本笔的判决**只用了前提点名的那 3 张，⛔ 没有改**；这条是给下一个人重算「10-08 缺了哪些表」时用的。
"""
L.append(_s13)

# §13 的判决必须先落在 §1 的判决列上（双向夹逼：翻的那条在 PARTIAL、维持的 7 条在 HOLD）
# ⚠ 2026-11-02 订正：`16` 原判 `已不成立`，按 team-lead 的通用规矩改判 `前提为假（半①）· 半② 仍成立`
#   （半① 假、半② 真 ⇒ 活还在 ⇒ ⛔ 不许记「可关格」）。§13 的**测量**不变，只有落桶变了。
assert "16" in PARTIAL, "§13 的核心判决没落地：`16` 不在「前提为假」里"
assert "16" not in NOT, "`16` 有一条半仍成立，⛔ 不许落「已不成立」"
for _i in ("A56", "A20", "A134", "24", "40", "45", "53"):
    assert _i in HOLD, f"§13 的 `{_i}` 不在「仍成立」里"

# ── §14 · 合取句普查（只分类，不下判决） ─────────────────────────────────
_S14 = [
    ("55", "ledger L2465", "两套口径并存未裁 —— 06 段那句「97 处经典边角点读、真缺陷已修且各有回归锁」vs 审计判据；按本仓规矩「缺口」在答「谁的口径」之前不可判 ⇒ 降级为口径未裁",
     "**1 半**（未命中）",
     "句内 **1 个**可验对象：「有没有裁决」。⚠ 那个「且」只存在于**被引用的 06 段原文**里（`真缺陷已修且各有回归锁`），⛔ 不是本句的连接词；「并存」是词内「并」。⇒ **不计候选**：拆开没有第二个可独立成立的前提。"),
    ("56", "ledger L2466", "审计逐字「不许 close」＋无对照组/无基准（⛔ 不判 56.1% 赢率好不好）",
     "**2 半**（命中：第①款「＋」= 并列）",
     "**半① 可以**：在审计件里按字串找「不许 close」，再把上下文读全，验**主语是不是本条**。**半② 可以**：按 `56.1` / honest-eval / control / baseline 枚举候选件，看有没有**对照臂的产物**（⚠ 不是看有没有写「无对照」这三个字）。"),
    ("95", "ledger L2532", "7 项合一，结构上需先拆行，而拆行该由人判",
     "**1 半**（未命中）",
     "**半①**（行内确实列了 7 项）可数、可验；**半②「该由人判」是规则，不是可验事项** —— ⛔ 没有任何命令能量「这件事该由谁判」。⇒ **不计候选**。"),
    ("127", "ledger L2535", "B 表「2 处待修」已按用户 2026-10-31 裁决改为已修完（该行 10-07 的 append 已自证）；剩余项属口径讨论，⛔ 不是待修",
     "**2 半**（命中：第②款 两个名词对象）",
     "**半① 可以**：读 B 表那两处 + 找它们的代码/回归锁。**半② 验得到一半**：「剩余项清单」可枚举，而「算不算口径讨论」要人判。⚠ 与 `16` **同形**：半① 在前提里**已自述为「已修完」** ⇒ 若它成立，本句实际只剩半②。"),
    ("106", "ledger L2553", "我原先照记忆判「920 段还没轮到、修了没收益」⇒ ⭐ 实测把它否证了：stock_daily_qfq 里 920 段 = 336,187 行 / 341 个不同 code（stocks 350 个 · dragon_tiger 6,380 行 · block_trades 3,134 行 · fundamental_indicators 9,658 行）……（全段 **4,078 字符**，此处按 700 字上限截断）",
     "**≥6 半**（命中：第②款；句内自带 ①…⑦ 编号）",
     "**①②③⑤⑥ 可以**（只读 SQL + `grep` + 读行）；**④ 不是可验事项而是「待办」**（它自己写着两条【未核】）；**⑥** 要查 `docs/PENDING_TRADING.md:17-20` + 找影子清单产物。⚠ 本行只读了**前 700 字**（准则 25：截断视图 ⛔ 不能当全文）⇒ 分类只对这 700 字成立。"),
    ("115", "ledger L2567", "本条是「半个修复」：_UTIL_TOL 族已带回归锁，COOLDOWN 族仍未做",
     "**2 半**（命中：第②款）",
     "**半① 可以**：找那个回归锁并**跑它**（⛔ 不是只找文件名）。**半② 可以**：在 `src/`+`tests/` 按 `COOLDOWN` 枚举；⚠ 0 命中必须换**第二条通路**复核（准则 07：管道会把不完整包装成完整）。⚠ 与 `16` 同形：半① **已完成**。"),
    ("123", "ledger L2584", "「删不删」＝用户决定，审计 D13（哪些已被删）未判",
     "**2 半**（未命中：只有 1 半可验）",
     "**半① ⛔ 不可验**：没有命令能证明「用户没表过态」，只能得到「查不到」，而**查不到 ≠ 不是**（准则：查不到被伪装成「不是」）。**半② 可以**：读审计 D13 那一格。⇒ 按第②款「两个以上**可独立验证**」**不计候选**。"),
    ("A139", "ledger L2969", "02:2x 已推翻「fix_meta() 覆写 kind」这一补救（违反其 docstring 逐字「⛔ 别去改引擎」；且只作用于 0/104 件）；残余 = 潜在危害（未来读者照字面读），104 件存量不处置（消费者 0 · 两条既有文字规则已覆盖 · 改写归档破坏可复现性）",
     "**3 半**（命中：第①款「；且」）",
     "**半① 可以**：读补救件 docstring + 量 104 件里被它作用的是不是 **0**。**半② ⛔ 不可验**：「未来读者会不会照字面读」没有命令能量。**半③ 可以**：消费者普查 = 0 · 两条文字规则在盘 · 归档可复现性。"),
    ("A140", "ledger L2970", "产物禁用 0.0 作未知值（改 null + p_repr）；且 _apply_s37_cell_20261027.py:217 的「非数 ⇒ 判不了」守卫对 float 占位失明（0.0 是 float ⇒ 过闸 ⇒ 静默产出最强档判决；今天不触发：程序化消费方 = 0）",
     "**3 半**（命中：第①款「；且」）",
     "**半① 可以**：扫产物里 `0.0` 的出现，并区分「出现 0.0」与「把 0.0 当未知」。**半② 可以，但要喂靶**：读 `:217` **并且**塞一个 `0.0` 进去看它过不过闸（⚠ 静态读 ⛔ 不够，准则 10：拿已知坏样本喂一遍）。**半③ 可以**：消费者普查 = 0。"),
    ("A144", "ledger L2974", "训练侧噪声零读数 —— 要另立同语料同超参不同 seed 的两臂；评测侧可复现性已有读数",
     "**2 半**（命中：第②款）",
     "**半① 可以**：找「seed 对照臂」的产物/manifest；⚠ 0 命中要换通路复核。**半② 可以**：「已有读数」= 读数件在不在盘上、里面是不是可复现性读数（⛔ 不是看它自称「已有」）。"),
    ("A153", "ledger L2983", "08:46 A153 口径并存（team-lead 2026-11-01 裁定：⛔ 不把「8 个字段」改成 9）—— 9 个扁平键（其中 6 个不同）；若按『去掉 seed 的超参口径』则是 8 键 —— 两个数都对，⛔ 不许相减",
     "**2 半**（**机械命中**第②款；⚠ 性质不是合取）",
     "两半**都可以验**：`ast` 解析 `CONFIGS` 数 9 个扁平键、去掉 `seed` 再数 8 个。⚠ 但这是**同一份 `CONFIGS` 的两种切分**，⛔ 不是两件事 —— 拆开后**不能分别判「成立/不成立」**，只能分别**复算两个数**（本仓已有 `work-style-two-denominators-both-correct`）。⚠ 本行**没有 `前提：` 标记**（全格 3,846 字符里 0 处）⇒ 片段取自最后一块 append 的开头。"),
    ("A177", "ledger L3007", "要让闸判「是不是追加行」需要一份可机读白名单（例如描述首词白名单），而白名单本身没人定过",
     "**1 半**（未命中）",
     "两个分句说的是**同一个对象**（白名单缺位）：前半是需求，后半是它的现状。而「没人定过」只能得到「查不到」⇒ ⛔ 不计候选。"),
    ("A178", "ledger L3008", "修它要改生产文件（orchestrator.py 的 :128/:143/:155 仓储传参、price_volume_score 供数、:87 一致性集合收窄）⇒ 生产面改动须用户点名",
     "**1 半**（未命中）",
     "三处代码点**各自可验**，但它们是**同一个动作**（改生产文件）的清单 ⇒ 拆开没有「另一个独立前提」。⇒ 不计候选。"),
    ("W9", "ledger L4736", "#160 已收口 ⇒「归属仍 #160」是一条断掉的线，残项无主；且 DROP 一列 = schema 变更（写生产库）",
     "**2 半**（命中：第①款「；且」）",
     "**半① 可以**：读 #160 首标记 + 找残项的现归属。**半② 可以**：读 schema 与迁移件，验「DROP 一列」是不是 schema 变更、会不会写生产库。"),
    ("W41", "ledger L4788", "PIT 时间戳前提未成立 + 实施未做（用户 2026-10-07「准」已到；旁路 grep 现 0 命中）",
     "**2 半**（命中：并列「+」）",
     "**半① 可以**：量该字段的时间戳质量/可得性（⛔ 不是读一句「未成立」）。**半② 可以**：跑那条 `grep`；⚠ 0 命中必须换第二条通路复核。"),
    ("W57", "ledger L4804", "用户已裁 乙（北向 7 条留 B 档「有条件活」），41 条与 61 条「都先别动」",
     "**2 半**（命中：第②款）",
     "两半都**只验得到「账本里有没有这句 + 有没有更晚的推翻裁决」**；⚠ ⛔ 验不到「用户以后不会再改」。"),
    ("W72", "ledger L4817", "P2／P4 未被执行 —— ollama 未运行（2026-11-02 01:07 现测 curl localhost:11434/api/tags = HTTP 000）；且 evals/run.py --replay 只测打分器、⛔ 答不了关于模型的那三条",
     "**3 半**（命中：第①款「；且」）",
     "**半① 可以**：当场 `curl` 再量一次。**半② 可以**：读 `evals/run.py` 的 `--replay` 分支。**半③ 可以**：看 `--replay` 的输出字段覆盖不覆盖那三条（⚠ 要用同一个入口，⛔ 不手搓）。"),
]
assert len(_S14) == 17, f"§14 普查不是 17 条而是 {len(_S14)}"
_S14_IDS = [r[0] for r in _S14]
assert set(_S14_IDS) == {"55", "56", "95", "127", "106", "115", "123", "A139", "A140",
                         "A144", "A153", "A177", "A178", "W9", "W41", "W57", "W72"}, _S14_IDS
_S14_CAND = [r[0] for r in _S14 if "未命中" not in r[3]]
_S14_NON = [r[0] for r in _S14 if "未命中" in r[3]]
assert len(_S14_CAND) == 12 and len(_S14_NON) == 5, (len(_S14_CAND), len(_S14_NON))
# 本轮走第 1 支：候选 ≥ 8 ⇒ 全从候选里按行号升序取 8
_S15_DRAW = [r[0] for r in sorted([r for r in _S14 if r[0] in _S14_CAND],
                                  key=lambda r: int(r[1].rsplit("L", 1)[1]))][:8]
assert _S15_DRAW == ["56", "127", "106", "115", "A139", "A140", "A144", "A153"], _S15_DRAW

_s14 = f"""
## 14 · 合取句普查（对剩下 17 条族外项；**只分类，⛔ 不下判决**）

### 14.0 判据（**先写后跑** —— team-lead 2026-11-02 下发的原句，本笔逐字照用）

> 判据写死（先写后跑）：前提格里出现「且 / 并且 / 同时 / 并 / ；且」这类**并列连接**，
> 或出现两个以上**可独立验证的名词对象** ⇒ 标为**合取候选**。

- **执行口径（我加的、并且先写在表前）**：第②款里的「**可独立验证**」= 本笔能在本会话里用一条命令（`grep` / 只读 SQL / `curl` / `ast` / 跑测试）**分别**量到它。
  只验得到「查不到」的 ⇒ ⛔ **不算可验**（查不到 ≠ 不存在）。
- ⚠ **本节零判决**：下面 17 行**没有一格写成立/不成立**；判断只回答「拆得开吗 / 拆开后每半能不能各自量」。
- ⚠ **普查的框** = 族外 40 条里**尚未复核的 17 条**（= 39 − 已复核 22；§13.2 的口径）。已复核的 22 条 ⛔ 不进本节。
- ⚠ **17 条的状态格 === `open77_raw.json` 快照**（逐 id 比对，`snap_same` 全 True）⇒ 下面引的前提**就是现盘的那一句**，不是快照。

### 14.1 十七条逐条（四列，⛔ 无判决）

| 条目号 | 前提原文片段（逐字） | 拆成几半 | 每半能独立验吗 |
|---|---|---|---|
"""
for _i, _ln, _frag, _hl, _ok in _S14:
    _s14 += f"| **{_i}** | {cell(_frag)} | {cell(_hl)} | {cell(_ok)} |\n"

_s14 += f"""
### 14.2 可数结果

- **合取候选 12 条**：{' · '.join(f'`{x}`' for x in _S14_CAND)}
- **非候选 5 条**：{' · '.join(f'`{x}`' for x in _S14_NON)} —— 理由已逐条写在第 4 列（三种：① 那个连接词在**被引用的原文**里 / ② 只有 1 半可验 / ③ 两个分句是**同一个对象**）。
- **命中来源**：第①款（连接词）**6 条**（`56` 的「＋」· `A139`/`A140`/`W9`/`W72` 的「；且」· `W41` 的「+」）· 第②款（两个可独立验的名词对象）**6 条**（`127` · `106` · `115` · `A144` · `A153` · `W57`）。
  ⚠ 两款有重叠，上列是按**主要命中原因**分的一次归类，⛔ 不是互斥计数。
- ⭐ **`A153` = 本轮的反面对照（team-lead 2026-11-02 指定，⛔ 不换成第 9 个候选）**，三句要分开读：
  ① **它进样是判据的字面结果**（第②款：有两个可独立验的名词对象 —— 9 键 / 8 键）；
  ② **我判它不是合取句**（两半是**同一份 `CONFIGS` 的两种切分**，不是两个可分别成立的前提）；
  ③ **它的作用是反面对照** —— 若框架在一条**明知不是合取**的条目上也拆出「半①/半②」，就证明这个框架**过度适用**。
  ⚠ 顺序很重要：**先把框架跑上去、看它自己怎么分，再判**（见 §15.1）。若先判「不适用」再跳过它，那就是**事后挑口径**。
  ⛔ 而且它**不是在验一个真合取句** —— 所以它给出的「维持」⛔ 不许计入「合取句样本的维持率」。

### 14.3 本轮抽签（按 team-lead 的新规则，**先写后抽**）

- 规则原句：① 若合取候选 **≥ 8** ⇒ 本轮 8 条**全从合取候选里按行号升序取**；② 若 **< 8** ⇒ 合取候选全取，余下按行号升序补；③ 报告里必须写明本轮走的是哪一支。
- **实际：候选 12 ≥ 8 ⇒ 走第 ① 支。**
- **本轮 8 条（按账本行号升序）**：{' · '.join(f'`{x}`' for x in _S15_DRAW)}
  对应行号：{' · '.join(r[1] for r in sorted([r for r in _S14 if r[0] in _S15_DRAW], key=lambda r: int(r[1].rsplit("L", 1)[1])))}
- **落选（候选里行号更大的 4 条）**：`W9`(ledger L4736) · `W41`(ledger L4788) · `W57`(ledger L4804) · `W72`(ledger L4817) —— 不是被判「不重要」，只是**规则只取 8 条**。
- ⚠ **这 8 条的测量不在本节**（本节是量具、不是读数）；它们的判决落 §15。
"""
L.append(_s14)
for _i in _S14_IDS:
    assert f"| **{_i}** |" in _s14, f"§14 少了 `{_i}` 这一行"

# ── §15 · 族外第三轮（§14 抽出的 8 条，逐条测量） ─────────────────────────
_S15_ROWS = [
    ("56", "ledger L2466",
     "审计逐字「不许 close」＋无对照组/无基准（⛔ 不判 56.1% 赢率好不好）",
     "**半① 在盘**：`docs/audit-staleness-20260925/AUDIT-S8.json` 第 10 个元素（`id: \"56\"`）`why` 结尾逐字「…且无账户标签本身是 #71 未闭项 ⇒ **不许 close**。」"
     "（`verdict: unverifiable` · `k_rules: [K3,K6]`）。**半②**：唯一产出该指标的两处 —— `logs/tmp/_cc44_20261030/t2_remeasure_20261030.py`"
     "（**34 行 / 1,650 B**，只打印 mean/median/win_rate）与 `…/repro_all.py` §56；`_cc44_20261030/` 目录 **30 项**里没有第二份 56 的对照产物 ⇒ 仍无基准",
     "「无基准」是**枚举后的 0**（强度低于实测）；谁该给基准 = 用户",
     "维持"),
    ("127", "ledger L2535",
     "B 表「2 处待修」已按用户 2026-10-31 裁决改为已修完（该行 10-07 的 append 已自证）；剩余项属口径讨论，⛔ 不是待修",
     "**半① 带锁**：`tests/test_pull_itick_pid_lock_three_state.py` 当场跑 ⇒ **7 passed · rc=0**；`scripts/pull_itick_all.py::_pid_alive` docstring 逐字"
     "「## ⚠ 三态，⛔ 不是二值（2026-10-06，账本 `127`）… 返回 True / False / None」。**半② 口径仍分叉**：先核本条自己的量具无写调用"
     "（AST 扫 `write_text/write_bytes/dump/dump_all/execute/executemany/commit/unlink/rename/replace/mkdir` ⇒ **0 处**，有 `__main__` 守卫）⇒ 跑 "
     "`python -X utf8 scripts/failopen_census.py` 得 **rc=0 · 327 条候选**（224 有调用方 / 98 无）——⛔ 不是 14（审计形状法）、也⛔ 不是 5（本行类别法）"
     "⇒ 两套口径给出三个数 ⇒「口径未裁」仍成立",
     "审计那台「形状法」的复现脚本 `logs/tmp/_close/audit127_probe.py` 本笔**没重跑**（14 这个数只转述）",
     "维持"),
    ("106", "ledger L2553",
     "…_close_map 读的是 daily_basic_monthly，⚠ 而那张表实测没有任何 920 行 ⇒ …现在修它买不到任何可观测的变化 …⑥ 影子清单未出",
     "**半③ 为假**：只读 SQL `daily_basic_monthly` `ts_code LIKE '920%'` = **12,670 行 / 341 个 ts_code**（2020:6 · 2021:166 · 2022:1,267 · "
     "2023:2,461 · 2024:3,009 · 2025:3,255 · 2026:2,506；2020-07-31→2026-08-31；**全是 `.BJ`**）。**半⑤ 跑不了**：`WHERE code LIKE '92%'` ⇒ "
     "`OperationalError: no such column: code` ⇒ 那条触发条件**永远不可能为真**。**半⑥ 为假**：本行 2026-10-06 的 append 已给出影子清单"
     "（调用点/次数/参数/账户/修复前后行为/可观测后果），并在 `logs/tmp/_row106_shadow_list.md`（**4,685 B**）在盘。三处代码仍在（**行号已漂**）："
     "`execution_pipeline.py:53` · `zzshare_client.py:61` · `backfill_money_flow_sina.py:45`。**「今天零影响」这个结论仍成立**（理由不同）："
     "`exec_positions` 10 行、`symbol LIKE '92%'` = **0**",
     "⚠ 「旧写法 `code LIKE` 当时是不是真的返回过 0」已不可考（它今天**报错**）；本笔只断言**今天**为假",
     "前提为假（结论仍立 · 理由待换）"),
    ("115", "ledger L2567",
     "本条是「半个修复」：_UTIL_TOL 族已带回归锁，COOLDOWN 族仍未做",
     "**半① 在盘**：`test_util_tol_follows_param_tuner_source`（`:48`）+ `test_gate2_exposes_tolerance_and_units`（`:96`）。**半② 为假**："
     "`tests/test_threshold_drift_guard.py`（**216 行 / 11,247 B**）`:154` 锁「`BAN_COOLDOWN_SECONDS` 与 `CACHE_TTL` 的**声明耦合**」、"
     "`:188` 锁「五个 `*_COOLDOWN` 在 `src/` 里**各只有一处定义**」（`_SINGLE_DEFINITION` 元组 **5 名**）、`:207` 是它的自证；"
     "当场跑 `Python311 -m pytest tests/test_threshold_drift_guard.py -q` ⇒ **10 passed · rc=0**（rc 取自完整跑完那一次，⛔ 非管道）",
     "「已锁上」= 回归样例在且绿；⛔ 不等于「审计 K5 已解除」（K5 否决仍由用户持有）",
     "前提为假（半②）· 半① 仍成立"),
    ("A139", "ledger L2969",
     "02:2x 已推翻「fix_meta() 覆写 kind」这一补救（…；且只作用于 0/104 件）；残余 = 潜在危害…，104 件存量不处置（消费者 0 · …）",
     "① docstring 逐字在 `logs/tmp/_mc4/_eval_magnet_arm.py:183`「⛔ 别去改引擎（字节冻结、多臂共用）；在产物里加可复算的字段并显式挂上警告」。"
     "② **104 本笔复算**：`_ruler_runs` **136 json**、其中 `kind` **107 件**；`corpus_n`/`sub_axis`/`expect_n`/`engine_label_warning` 各只在 **3 件**、"
     "`ids_file` **0 件** ⇒ **107 − 3 = 104** 件全缺那五字段。③ 两个消费者（`distill_face_reading.py:240` · `_triple_compare_ruler3_20261022.py:163`）"
     "都**逐字写着 `kind` 不作判据**",
     "「254 个 .py 引用 `_ruler_runs`」本笔复算 = **274**（⚠ 未查多出的 20 个是什么；不影响「消费者 0」—— 那个判据是**读 `kind` 的**）",
     "维持"),
    ("A140", "ledger L2970",
     "…_apply_s37_cell_20261027.py:217 的「非数 ⇒ 判不了」守卫对 float 占位失明（…；今天不触发：程序化消费方 = 0）",
     "**守卫仍失明（复测）**：`_apply_s37_cell_20261027.py:218`（前提写 :217，而 :217 是 `ro[\"p\"] = p`）`if not isinstance(p,(int,float))`；"
     "`isinstance(0.0,(int,float))` = **True**；对象自己的函数喂靶 `_cell_from_p({\"p\":0.0})` ⇒ **\"B\"**（对照 0.320281→**D**、0.03→**C**）。"
     "⚠ 我上一轮据此判「已不成立」，**撤回** —— 本行第 1 句（字符 60）与状态格（字符 630）早就写着同一件事。"
     "按时间切才两种读法都对：`VERDICT_CELL_V5.json`（12:12:04）`readouts.p` = 0.0 是**当时**从 `arm[...]` 读出来的 ⇒ **曾经**消费过；"
     "而今天 `:227-229` 的 append-only 守卫让它 **rc=2 拒绝重跑** ⇒ 「今天不触发」成立。"
     "**真正新的一层**：`_arm_verdict_20261027.py:276-281` 逐字「原来 `round(p, 6)` 会把 6.589e-08 舍成 **0.0** …⛔ 不四舍五入」；"
     "产物 mtime **2026-10-27 12:12:01** 且两字段仍是 **0.0** ⇒ 代码修了、产物从未重生成、而守卫使它**永远**修不好",
     "⚠ 本条唯一还不能判的：**除 v5 applier 外**还有没有别的程序读过那个字段（本笔只查了这一个消费者）",
     "维持"),
    ("A144", "ledger L2974",
     "训练侧噪声零读数 —— 要另立同语料同超参不同 seed 的两臂；评测侧可复现性已有读数",
     "**半① 为假**：`docs/research/marathon-20261102/CENSUS-samecorpus-seed-pairs-20261102.md`（**14,375 B** · 2026-11-02 02:56:45 · 产出件 "
     "`scripts/s14_arm_census.py` rc=0）已落盘同语料异 seed 臂对：**4 组里 2 组含 ≥2 seed**；组 A 三腿 92.694/92.785/92.237 % ⇒ 块间 sd **0.294 pt**、"
     "单臂 σ ≈ **0.208 pt**；组 B 4 腿/3 seed、5 对。**半② 在盘**：`arms_v6_20261030/s20261019` 与 `arms_v6_r1_20261031/s20261019` 是同 seed 的 A/A 复本，"
     "acc 逐位相同（1,009/1,095 = 92.146 %，Δ = **0.000 pt**）",
     "⚠ 我把「另立两臂」读成「**有读数即可**」（普查用的是**既有**臂）—— 若裁决要求**新训**两臂，则半① 只到「读数已有」不到「动作已做」",
     "前提为假（半①）· 半② 仍成立"),
    ("A153", "ledger L2983",
     "9 个扁平键（其中 6 个不同）；若按『去掉 seed 的超参口径』则是 8 键 —— 两个数都对，⛔ 不许相减",
     "`ast` 解析 `scripts/mc4_qlora_train.py::CONFIGS`（**AnnAssign @ :77**，值是两个 `dict(...)` 关键字调用 —— ⚠ `literal_eval` 对它报 "
     "`malformed node`，必须按 `keyword.arg` 取）：probe/full **各 9 键**；异 **6**（alpha/dropout/epochs/lr/r/seq）· 同 **3**（grad_accum/seed/warmup_ratio）；"
     "去掉 `seed` ⇒ **各 8 键**、异仍 **6** ⇒ 两个分母都对，**逐项复现**。"
     "⭐ **反面对照的读法（team-lead 2026-11-02 指定）**：本条进样是**判据的字面结果**（两个可独立验的名词对象 = 9 键 / 8 键）；"
     "**我判它不是合取句**（两半是同一份 `CONFIGS` 的两种切分，⛔ 不是两个可分别成立的前提）。框架**先照原样跑**，"
     "它自己把这条拆成「9 键」与「8 键」两半，且**两半都验成真** ⇒ 这正是反面对照该有的结果："
     "**一条明知不是合取句的条目也被拆出了两半** ⇒ 这个框架会**过度适用**。",
     "⚠ 框架对本条**过度适用**是本轮唯一量到的**框架**缺陷；⚠ 它⛔ 不反过来削弱 106/115/A140/A144 —— 那四条的翻是**实测读数**给的，不靠框架",
     "维持"),
]
assert len(_S15_ROWS) == 8, f"§15 不是 8 条而是 {len(_S15_ROWS)}"
assert [r[0] for r in _S15_ROWS] == _S15_DRAW, ([r[0] for r in _S15_ROWS], _S15_DRAW)

_s15 = f"""
## 15 · 族外第三轮（§14 抽出的 8 条 —— 逐条测量）

### 15.0 规则（**先写在量之前**）

- **抽签 = 第 ① 支**（§14.3）：候选 12 ≥ 8 ⇒ 8 条全从合取候选里按账本行号升序取。
- **每条至少一条【不同通路】的证据**（team-lead 2026-11-02 要求）：本轮按条分配的通路 = 读审计 JSON · 跑测试 · 跑普查脚本 · AST 解析 ·
  **import 对象自己的函数喂靶** · 只读 SQL · 读盘上普查报告。⚠ **借来的判决 ⛔ 不算独立复核** —— 本轮**没有**一条是借的。`40` 仍是别名行（结论在 O4）；`45` 本轮**改了通路**（`--selftest` + 改道重跑，见 §1 的 `45` 格），但**没有借**任何别人的判决。
- ⚠ **抽样强度上限**：这 8 条是**候选集里按行号升序**取的，⛔ 不是随机 ⇒ 4/8 的翻案率**只能描述这 8 条**，⛔ 不许外推成「剩下 9 条也会翻一半」。
- ⭐ **「可独立验证」的执行口径（逐字，写在读结果之前）**：
  > 「可独立验证 = 本会话能用一条命令**分别**量到；只验得到『查不到』的不算可验。」
  ⚠ 这条是**读任何结果之前**定下的（§14 普查时写的），⛔ 不是事后按结果补的。它的作用是挡住本仓最老的错误形态之一：
  **把「查不到」读成「不成立」**（`123` 就是据此被判非候选的，理由正确）。
- ⭐ **位置引用的身份由它所属的文件定**（team-lead 2026-11-02 指出）：本报告的 `ledger L####` **⛔ 不是本报告的行号**，
  而是 **`docs/backlog-master-20260917.md`**（总账，2026-11-02 实测 **5,116 行**）的行号。本节表格里已逐格写明 `ledger` 前缀。

### 15.1 八条逐条

| 条 | 账本行（`ledger` = `docs/backlog-master-20260917.md`） | 前提原句（摘） | 现盘证据（命令 + 读数） | ⛔ 没查 | 判决 |
|---|---|---|---|---|---|
"""
for _i, _ln, _p, _yes, _no, _v in _S15_ROWS:
    _s15 += f"| **{_i}** | {_ln} | {cell(_p)} | {cell(_yes)} | {cell(_no)} | **{_v}** |\n"

_s15 += f"""
### 15.2 可数结果

- **维持 5 条**（`56` · `127` · `A139` · `A153` · **`A140`（撤回上一轮的翻）**）·
  **前提为假 3 条**（`106` · `115` · `A144`）· **已不成立 0 条** · **判不了 0 条**。
- §1 的判决列**改动 3 行**（都是「仍成立」→「前提为假…」，⛔ 没有一行进「已不成立」）⇒
  §15 那一轮写完时全表是 **9 已不成立 + 3 前提为假 + 6 判不了 + 59 仍成立**（= 77）；
  ⚠ **此后 `A131` 又从「已不成立」改判为「前提为假（半②）· 半① 仍成立」**（2026-11-02 04:2x，见 §2 与 §16 的回读栏）
  ⇒ **本报告最终的四值是 {len(NOT)} + {len(PARTIAL)} + {len(CANT)} + {len(HOLD)} = 77**。⛔ 别把本节这行当最终值。
- ⚠ **六条「前提为假」的形状各不相同**，⛔ 不要合成一句话：
  - `106`：前提里**两句是假的**（表里有 12,670 行 / 影子清单已出）+ **一条触发条件永远不可能为真**（查询报错）。
    ⚠ **结论（暂不修）仍立** —— 所以是「前提为假 · 结论仍立（理由待换）」，⛔ 不是「已不成立」。
  - `115`：**半① 仍成立**（`_UTIL_TOL` 族带锁）· **半② 为假**（COOLDOWN 族 09-27 已锁）。⛔ 两半不许合成「本条已解决」；审计 K5 仍未解。
  - `A144`：**半① 为假**（既有臂已给 σ）· 半② 仍成立。⚠ 「另立两臂」按**保守**读 ⇒ 只到「读数已有」，⛔ 不到「动作已做」。
  - `A131`（§15 之后才改判）：**半① 仍成立**（`ast` 现扫 4/4 `.chat(` 调用都不传 `task=`）· **半② 为假**
    （「production 侧仍 59 行 task NULL」今天读回来 **0**；`market_data.db` mtime **01:59:08**、WAL 0 B ⇒ 59 那次读数之后库被写过）。
    ⚠ 两个独立读法（我的只读 SQL · team-lead 自己的 `_verify_closure_drafts_20261102.py`）**都打 0** ⇒ ⛔ 不是我的量具坏了。
  - `N5`（2026-11-02 再改判，两次判决不同）：**半① 为假**（今日可用物理内存 **9,512.5 MB / 16,064.5 MB**，10-31 的两个阻断进程已不在）·
    **半② 零消费者 · 半③ 未接线 仍成立**。⚠ 上一版拆错了对象（拿「没有入口能从 JSON 重建 `.md`」——一句**机制/补救描述**——当前提的一半），
    现按 `前提：` 原句重判 ⇒ `前提为假（半①）· 半②③ 仍成立`。
  - `16`（2026-11-02 改判）：**半① 为假**（cadence 已写进 `freshness_sentinel.py` 的 `RULES`/`EVENT_GATED` + 双向夹逼回归锁 5 passed / 坏副本 3 failed）·
    **半② 仍成立**（10-08 三张表仍 0 行）。⇒ 上一版把它塞进「已不成立」= 对一个读者等于「可关格」，而 10-08 仍未回填。
- ⭐ **`A140` 撤回的完整经过**（team-lead 2026-11-02 指出）：我上一轮把它判成「已不成立 / 已发生」，
  而本行**第 1 句（字符 60）**就写着「产物把两个 p 存成字面 `0.0`」、状态格写着「⏳ 未收口（`0.0` 字面量仍在产物里）」、11-01 已判「可做」。
  ⇒ **我把一个已裁决的结论当成了刚发现**，与本行 cc1c784 记的「append-only 行从头读必撞最早那句」是**同一个病，我复发了**。
  ⚠ 唯一**按时间切**才两种读法都对的实测：v5 applier **曾经**消费过这个 0.0（`VERDICT_CELL_V5.json` 12:12:04 的 `readouts.p` = 0.0），
  但**今天**它拒绝重跑（`:227-229` append-only）⇒ 「今天不触发」成立。
  本轮真正新增的一层 = **`round(p,6)` 把 6.589e-08 舍成 0.0，代码 10-27 已修，产物 12:12:01 之后从未重生成，而 append-only 守卫让它永远修不好**。
- **族外口径更新（⚠ 两个分母别相减）**：本轮这 8 条全部来自 §14 的「**未碰**」堆 ⇒
  族外 {_FAM_OUT_HOLD} 仍成立 = **已复核 {_FAM_OUT_REVIEWED} · 未碰 {_FAM_OUT_UNTOUCHED}**；
  另有 **5 条族外已离开「仍成立」集**（`16` · `N5` · `106` · `115` · `A144`，全部落「前提为假」）⇒ 累计复核过族外 **31 条**（= 23 + 8），
  ⚠ 但「仍在仍成立集里的族外已复核」现在是 **{_FAM_OUT_REVIEWED}** 条（`N5` 走了，分母跟着减 1）。
  ⚠ 别把 31 与 27 相减：前者含已离开的，后者只数**仍在仍成立集里的**。

### 15.3 四条横贯发现（⛔ 都不改判决，但下一个人会用得上）

- ⚠ **前提里的行号已不指对象**（三处 + 一处）：`106` 的三处代码行实际在 `:53` / `:61` / `:45`（前提写 `:51` / `:54` / `:43`）；
  `A140` 的守卫在 **`:218`**（前提写 `:217`，而那行是 `ro["p"] = p`）。⇒ ⭐ 引用一律给**符号名**，行号只作附注。
- ⚠⚠ **我自己的 11-02 三段式重复了被本行自己取代掉的句子**（两处：`106` · `115`）。
  `106` 的三段式（01:25 写）抄的是 10-05 的 ③⑤⑥，而同一行 **10-06 的 append 已经把这三条逐条订正过**（并给出了影子清单）；
  `115` 抄的是 11-01 17:35 那句。⇒ 机制 = **append-only 的状态格从头读必撞最早那句**（本行 cc1c784 已经记过一次，我又踩了一次）。
- ⚠ **§1 自己的 `106` 格上一轮就已经写着「12,670 行」，判决却仍是「仍成立」** ⇒ **证据与判决自相矛盾**（这是我的上一轮，⛔ 不是前提的问题）。
  ⇒ 判据：**证据格里出现与前提相反的数时，判决必须当场重判**，⛔ 不能「证据照写、判决照旧」。
- ⚠ **`A140` 那条「消费方 = 0」的辩护引的是 selftest 夹具**（`_apply_s37_cell_v5_20261027.py:124` 的 `_arm()`），而生产路径在 `:223→:233→:101→:216`。
  ⇒ 同族：[[work-style-probe-must-use-the-objects-own-builder]] —— **夹具跑得通 ⛔ 不等于运行路径也跑得通**。
"""
L.append(_s15)
for _i, *_ in _S15_ROWS:
    assert f"| **{_i}** |" in _s15, f"§15 少了 `{_i}`"

import _s16  # noqa: E402  （同目录；§16 的生成器单独放，避免本文件里的转义被中间层改写）
# ⚠ 13 条「该块之后还有日期戳」的**回读结论**：本笔把 34,090 B 的 later 段全文读完（⛔ 不是窗口），
# 逐条一句。键 `__verdict__` 是同一张表的判读列（生成器按 id 分两次取）。
_S16_READ_BACK = {
    "52": "✅ 已回读（01:01 D5 段）：该段自己写「本格前段『5 个库里也没有该表』这个前提不成立」⇒ 与我的判决同向",
    "A131": "✅ 已回读（01:53 段）：该段只证「判据句的表名写错」，⛔ 不证 59 行今天还在 ⇒ 见本行 59→0",
    "W29": "✅ 已回读（01:0x 段）：(d) 完整性闸已跑 FAIL 0/20、(b) 直接判据已跑成 ⇒「(b)+(d) 仍欠」为假",
    "A38": "✅ 已回读（10-16 用户裁 + 11-01 08:46）：方向已裁、口径未定 ⇒「仍待裁」只对「口径」那一半",
    "A154": "✅ 已回读（01:38 段）：它把「audit／账本之外 0 处」判为**复现不出来**（实测 16 件在外）⇒ 缺的是「引用」的判据，⛔ 不是证据不足",
    "A109": "✅ 已回读（02:14／02:17 段）：归 (a) 真·建闸类、三分为「判不了」⇒「对象是缺失的机制」仍成立",
    "A20": "✅ 已回读（落桶段）：落桶 (b) ＋ 可复制短句 ⇒「盘上活实例今天 = 0」仍成立",
    "A118": "✅ 已回读（01:53 段）：两条判据的期望 hash 在本仓不存在（`cat-file` rc=128）⇒ 判据失效，但「拦它的是 D12 族级口径」仍成立",
    "27": "✅ 已回读（11-01 段）：ast 双源实测 **19 个** job（SCHEDULE 与 EVENT_BUDGET_MIN 键集相等）⇒ 前提里引的「你们只有 14 个」是外审原话、且**已过期**；以 19 为准",
    "45": "✅ 已回读（11-02 01:07 段）：D2 现跑 rc=0、`closure_verdict = blocked`、产物逐字节未变 ⇒ 前提仍成立",
    "106": "✅ 已回读（10-06 段）：该段逐字写着与我复算相同的三个读数（报错查询 · 12,670 全 .BJ · 影子清单已出）⇒ 前提为假、结论仍立",
    "A143": "✅ 已回读（01:53 段）：⚠ **两句分开写** ——①「仍无强制」仍成立；②「判决行**固定**写 margin/σ」的**字面读法**被它给的反例 `002424.md:1`（逐字「域内 4/4 过门且严格单调」，无 margin、无 σ）证伪。⛔ 不合并成一句判词",
    "W59": "✅ 已回读（11-02 01:07 段）：`exec_fills` 0 行 / `slippage_bps` 非空 0 ⇒ 重开条件（各 ≥200）不满足 ⇒ 前提仍成立",
}
assert set(_S16_READ_BACK) == {"52", "A131", "W29", "A38", "A154", "A109", "A20", "A118",
                               "27", "45", "106", "A143", "W59"}, sorted(_S16_READ_BACK)
L.append(_s16.render(_s16.collect(ORDER, RAWBY, SLICE, LIMIT, _S16_READ_BACK)))

# §17 —— 族外剩 9 条【全量普查】（team-lead 2026-11-02 ④：9 条全做、不抽样）
import _s17  # noqa: E402
_S17_CENSUS = ["55", "95", "123", "A177", "A178", "W9", "W41", "W57", "W72"]
_S17_DETAIL = {
    "55": (
        "账本行 `docs/backlog-master-20260917.md:2465` 内**两套口径仍并存**（Python 计数，⛔ 非 grep）："
        "「97 处经典边角点读」×2 · 「归你裁」×1；另一通路 = "
        "`docs/audit-20261007/shuobuq10-classification-20261007.md` 把 55 列为「等一个产品口径：覆盖率订到多少算够」"
        "（逐字引格内「『覆盖率订到多少算够』是一个决定，⛔ 不是我能自判的」）",
        "仍成立",
        "用户裁：「55：审计说『97 处经典边角点读』、我说『真缺陷已修且各有回归锁』—— 以哪套口径为准？」",
    ),
    "95": (
        "账本里首格为 `95` 的行**只有 1 条**（`:2532`），无 `95-*` 子行 ⇒ 7 项仍合一、未拆；"
        "代码通路（另一条尺子）：两套手数实现仍在且**口径不同** —— "
        "`src/simulation/execution_ledger.py:59` `_lot_size`（688⇒200 / 其余⇒100，无递增概念） vs "
        "`src/simulation/constraints.py:281` `get_board_lot_rule`（688⇒(200,1) · 8/4/9⇒(100,1) · 其余⇒(100,100)）"
        "⇒ 北交所一条两边说法不同，第 5 项仍活",
        "仍成立",
        "拆行（7 条）由人判；拆完每行一条可判断言（例：「追高闸在取不到数据时**放行还是拒绝**」）",
    ),
    "123": (
        "① 「删不删」：`scripts/_dead_scripts_census.py` **末行自己逐字**「⛔ 删不删是用户的决定」；"
        "② 「D13 未判」：`docs/audit-staleness-20260925/AUDIT-S8.json` 第 123 条的 `class` = `[\"D3\",\"D12\"]` "
        "—— **D13 根本不在它的类别里**，其 `why` 逐字「D13(哪些已被删) 无法判」；"
        "③ 本轮实跑该脚本（rc=0）：集合 46/10/42 与审计一致，而「四面皆无」= **0/0**（含账本 0 · 剔除账本 0）"
        "—— 与脚本头记的 10-02 A/B（0 vs 30）不同，见 §17.2②",
        "仍成立",
        "用户裁「删不删」；D13 若要判，须先有一份「曾经有哪些名字」的冻结清单（今天没有）",
    ),
    "A177": (
        "闸自己的已知边界（读对象自己声明的规矩）：`tests/test_new_ledger_rows_have_id_shape.py:111` 逐字"
        "「若一条**真新增**行**重用**了一个已在 HEAD 里的后缀 id，它会被跳过」⇒ Gate G 的判法是"
        "**首格在 HEAD 未见**，⛔ 不是「是不是追加行」；可机读白名单：按文件名 8 个命中**全是** sandbox/industry 白名单，"
        "按内容 5 个关键词（首词白名单 / 追加行白名单 / append_whitelist …）**0 命中**",
        "仍成立",
        "用户定白名单口径（例：描述首词 ∈ {追加, 复核, 回执}）；team-lead 实现 Gate G",
    ),
    "A178": (
        "前提引的四处**已经漂了**（逐行读 `src/agent/orchestrator.py`）：`:87` 是注释 · `:128` = `self.payload = payload` · "
        "`:143` = `})` · `:155` 是一行 docstring；`price_volume_score` 在该文件 **0 次**；"
        "真落点 `:880-881`：`compute_sentiment_from_db(target_date=target_date)` —— **不传 repo** ⇒ 三个默认 None",
        "仍成立",
        "用户点名后改 `:880-881` 传 repo（前提引的行号须同步订正，⛔ 别按 :128/:143/:155 去找）",
    ),
    "W9": (
        "生产库**只读**（`file:///D:/…?mode=ro` + `uri=True` + `PRAGMA query_only=1`）：`is_analyzed` 列**仍在**"
        "（`news_articles` 11 列）⇒ DROP 未做；判据 SQL 读数 = **0**；分布 `{0: 3512, 1: 1739}`，"
        "而账本 09-25 自记 `{0: 972, 1: 1739}` ⇒ 1 侧 **1739 未变**；"
        "「#160 已收口」我**直接读该行末格**核过（首字 `✅ 已判决`），⛔ 未引 W9 自己的转述",
        "仍成立",
        "用户点名「DROP 还是另立一行」；DROP = schema 变更（写生产库）",
    ),
    "W41": (
        "实施半：`grep -rn \"list_score_available_before\" src/ scripts/` ⇒ **rc=1（0 命中）**；"
        "⚠ 全仓 Python 扫到 **9 个 .py**，逐个看命中行 **9/9 都是「引用这条判据」的字符串**（我的工具/报告），"
        "⛔ 无一在 `src/`/`scripts/` ⇒ 判据自我命中（§17.2①）；"
        "PIT 半：旁路件不存在 ⇒ 时间戳属性**没有可测对象** ⇒ 判不了",
        "仍成立（实施半实测 · PIT 半判不了）",
        "PIT 时间戳机制单独建行；旁路实施须守 `docs/PENDING_TRADING.md:9-15` 的界判据",
    ),
    "W57": (
        "**直接复算** `docs/audit-staleness-20260925/P3-CENSUS.json`（223 条）：未核 93 · 非信号族证伪不适用 61 · "
        "已证伪 48 · 待核倾向已证伪 6 · 已知设计已登记 4 · None 7 · 长文本 4 = **223**；class B1 212 / B2 7 / B3 4 = 223；"
        "账本全文「记录·不再跟踪」仅 **1** 处（就是本条自己那句「48 条该改判为…」）⇒ 48 条**未改判**；无更晚的用户裁决",
        "仍成立",
        "用户再裁 ①②③（41 条改判 / 61 条三分法 / 93 条族定位）",
    ),
    "W72": (
        "`curl -s -o /dev/null -w %{http_code} --max-time 5 http://localhost:11434/api/tags` ⇒ **000**"
        "（2026-11-02 04:26:04 当场跑）；`evals/run.py:571` `ok, why = fn(replay[tid], t[\"criteria\"])`，"
        "且 `--replay` 的 help 逐字「用录制的回答打分（离线；喂靶用这个）」⇒ 只测打分器、⛔ 答不了模型那三条",
        "仍成立",
        "启动 ollama 后跑 P2/P4；在此之前这三条对模型**不可答**",
    ),
}
assert set(_S17_DETAIL) == set(_S17_CENSUS), (set(_S17_DETAIL) ^ set(_S17_CENSUS))
import re as _re17  # noqa: E402
_DATE17 = _re17.compile(r"20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]")
_S17_RB = "—（其后 0 处，⛔ 无可回读）；⚠ 本笔读到的是**前提段 + 证据段**，⛔ 未通读整格"
_S17_ROWS7 = []
for _i in _S17_CENSUS:
    _st = RAWBY[_i]["status"]
    _nd = len(_DATE17.findall(_st[_s16.block_end(_st, _i, SLICE, LIMIT):]))
    _S17_ROWS7.append((_i, premise_of(_i)[0], *_S17_DETAIL[_i], _nd, _S17_RB))
assert [r[5] for r in _S17_ROWS7] == [0] * 9, [r[5] for r in _S17_ROWS7]
L.append(_s17.render(_S17_ROWS7))

# ⚠ 先把内容里的 `\r\n` 归一成 `\n` 再交给文本模式写：否则 `write_text` 会把那个 `\n` 再翻成 `\r\n`
# ⇒ 盘上出现 `\r\r\n`（上一版实测 **94 处**，`raw.count(b'\r\r')`=94）。归一后盘上是干净 CRLF。
OUT.write_text("\n".join(L).replace("\r\n", "\n").replace("\r", "\n"), encoding="utf-8")

# 量到的那一份 == 写下的那一份：回读写盘后的文件再数一遍
_back = OUT.read_text(encoding="utf-8")
_trows = [x for x in _back.splitlines() if x.startswith("| `")]
assert len(_trows) == 77, f"落盘后表行数不是 77 而是 {len(_trows)}（§6.1 的原文引用必须不写成表格）"
for _r in _trows:
    assert len(_r.split("|")) - 2 == 5, ("非 5 格", _r[:80])
# §12 的 14 行必须真的落进盘上那一份（准则 32：量到的那一份 == 写下的那一份）
_i12 = _back.split("## 12 · ", 1)[-1].split("## 13 · ", 1)[0]
_l12_rows = [x for x in _i12.splitlines() if any(x.startswith(f"| **{_i}** |") for _i in _LAND_ORDER)]
assert len(_l12_rows) == 14, f"§12 表行数不是 14 而是 {len(_l12_rows)}"
assert "{_" not in _back, "落盘文件里有未替换的占位符（如 {_land_nopath}）"
# §13 的 8 行必须真的落进盘上那一份（准则 32：量到的那一份 == 写下的那一份）
_i13 = _back.split("## 13 · ", 1)[-1].split("## 14 · ", 1)[0]
_l13_rows = [x for x in _i13.splitlines()
             if any(x.startswith(f"| **{_i}** |") for _i, *_ in _S13_ROWS)]
assert len(_l13_rows) == 8, f"§13 表行数不是 8 而是 {len(_l13_rows)}"
# §14 的 17 行必须真的落进盘上那一份（准则 32）
# ⚠ §15 用的是与 §14 同一批 id ⇒ §14 的切分必须**止于** §15，否则会把 §15 的 8 行数进去
_i14 = _back.split("## 14 · ", 1)[-1].split("## 15 · ", 1)[0]
assert len(_i14) < len(_back), "§14 切出来等于全文 ⇒ 锚点没命中"
_l14_rows = [x for x in _i14.splitlines()
             if any(x.startswith(f"| **{_i}** |") for _i in _S14_IDS)]
assert len(_l14_rows) == 17, f"§14 表行数不是 17 而是 {len(_l14_rows)}"
# §15 的 8 行必须真的落进盘上那一份（准则 32 · 且 §15 与 §14 用同一批 id ⇒ 必须按节切，⛔ 不能全文数）
_i15 = _back.split("## 15 · ", 1)[-1].split("## 16 · ", 1)[0]
_l15_rows = [x for x in _i15.splitlines()
             if any(x.startswith(f"| **{_i}** |") for _i, *_ in _S15_ROWS)]
assert len(_l15_rows) == 8, f"§15 表行数不是 8 而是 {len(_l15_rows)}"
assert len(_i15) < len(_back) - 10, "§15 切出来等于全文 ⇒ 锚点没命中（下面的行数会恒真）"
# §16 的 77 行必须真的落进盘上那一份（准则 32）
# ⚠ §17 的表行同样以 `| **` 开头 ⇒ §16 的切分必须**止于** §17
_i16 = _back.split("## 16 · ", 1)[-1].split("## 17 · ", 1)[0]
_l16_rows = [x for x in _i16.splitlines() if x.startswith("| **")]
assert len(_l16_rows) == 77, f"§16 表行数不是 77 而是 {len(_l16_rows)}"
assert len(_i16) < len(_back), "§16 切出来等于全文 ⇒ 锚点没命中"
# §17 的 9 行必须真的落进盘上那一份（准则 32）
_i17 = _back.split("## 17 · ", 1)[-1]
assert len(_i17) < len(_back), "§17 切出来等于全文 ⇒ 锚点没命中"
_l17_rows = [x for x in _i17.splitlines() if x.startswith("| **") and x.count("|") >= 6]
assert len(_l17_rows) == 9, f"§17 表行数不是 9 而是 {len(_l17_rows)}"
for _i in _S17_CENSUS:
    assert f"| **{_i}** |" in _i17, f"§17 少了 `{_i}`"
assert "本轮为全量普查" in _i17 or "**全量**" in _i17, "§17 没写「全量普查，非抽样」"
print("written:", OUT)
print("bytes:", OUT.stat().st_size)
print("verdicts:", {"已不成立": len(NOT), "前提为假": len(PARTIAL), "判不了": len(CANT), "仍成立": len(HOLD)})
print("PARTIAL:", [x for x in ORDER if x in PARTIAL])
print("NOT:", [x for x in ORDER if x in NOT])
print("CANT:", [x for x in ORDER if x in CANT])

# ================================================================ 机器可读清单
# ⚠ 只产**清单**，⛔ 不动账本（账本状态格 / 首标记一律不碰）。
#    `status_mark_mapping` 一栏故意留空：**四值 → 账面标记的映射不属本笔**（standing rule：不翻首标记）。
import json as _json

_KIND = {
    "已不成立": "close_candidate",     # 前提为假且结论也不需要了 ⇒ 可由人裁定关格/改范围
    "前提为假": "premise_rewrite",     # 活还在 ⇒ 只应重写格内的前提/结论段，标记不动
    "判不了": "none",                   # 仍开，无可写
    "仍成立": "none",                   # 仍开，无可写
}
_LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
_items = []
for _i in ORDER:
    _r = RAWBY[_i]
    _st = _r.get("status") or ""
    _bucket = _bucket_of("**%s**" % ROWS[_i][1])
    _items.append({
        "id": _i,
        "ledger_line_no": int(_r["line_no"]),
        "section": _r.get("section", ""),
        "current_status_mark": bs._lead_mark(_st),
        "current_state": bs._state_of(_st),
        "current_status_head": " ".join(_st.split())[:80],
        "report_verdict": ROWS[_i][1],
        "bucket": _bucket,
        "change_kind": _KIND[_bucket],
        "needs_ledger_edit": _KIND[_bucket] != "none",
        "proposed_status_mark": None,
        "proposed_append_text": (
            "判读 = %s（依据见 docs/anchor/closure-20261102/PREMISE-RECHECK-20261102.md §1 本行）" % ROWS[_i][1]
            if _KIND[_bucket] != "none" else None
        ),
    })
_manifest = {
    "schema": "ledger-cell-change-manifest/v1",
    "generated": "2026-11-02",
    "generated_by": "docs/anchor/closure-20261102/_tmp/build_premise_recheck.py",
    "source_of_truth": "PREMISE-RECHECK-20261102.md §1「判定」格（本清单与它同源，⛔ 不另算一遍）",
    "target_ledger": str(_LEDGER),
    "ledger_bytes_at_manifest": _LEDGER.stat().st_size,
    "ledger_mtime_at_manifest": __import__("datetime").datetime.fromtimestamp(
        _LEDGER.stat().st_mtime).isoformat(timespec="seconds"),
    "ledger_written_by_this_manifest": False,
    "DO_NOT_EXECUTE_WITHOUT_RULING": True,
    "why_not_executed": "改状态格要走 scripts/_ledger_edit.py，且多条挂用户待裁（standing rule：⛔ 不翻任何首标记）",
    "status_mark_mapping": (
        "未定义 —— 缺此规则 ⇒ 13 格不可落。"
        "仓里 `_state_of` 是四值权威，而账面**首标记**是另一套（⏳/🚧/开/⬜/我/…），两者之间从来没有过映射表；"
        "没有它就改这 13 格，等于用新的判读去覆盖旧的首标记 —— 那会造出第二个 `_state_of`。"
        "⛔ 本笔**不起草**这份映射（它属判词口径，起草了就会变成既成事实）；"
        "⇒ 本清单只给「判定」这一层，⛔ 不给「改成哪个首标记」。"
    ),
    "counts": {k: sum(1 for x in _items if x["bucket"] == k) for k in _KIND},
    "items": _items,
}
_MAN = ROOT / "docs/anchor/closure-20261102/_tmp/ledger-cell-changes-20261102.json"
assert _manifest["counts"] == {k: len(v) for k, v in _KEY.items()}, _manifest["counts"]
assert len(_items) == 77, len(_items)
assert all(x["needs_ledger_edit"] == (x["change_kind"] != "none") for x in _items)
_MAN.write_text(_json.dumps(_manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print("manifest:", _MAN)
print("manifest items:", len(_items), "| needs_ledger_edit:", sum(1 for x in _items if x["needs_ledger_edit"]))
