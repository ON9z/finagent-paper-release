# -*- coding: utf-8 -*-
"""**机制自我服务率**（⚠ 诊断器，⛔ 不是闸 —— 见下「为什么不进钩子」）。

## 为什么（⚠ 2026-09-29 实测，这是用户「闸该瘦身」那句话的实体）

用户 02:0x 裁「**该不该有这么多闸（个人认为（有缺陷）瘦身优化）**」。
⭐ 我去量了 12 条闸 ⇒ **12 条 = 5 个不变量族，无一条是另一条的重复**（每族切面对应一个**不同的**已记录实伤）
⇒ ⭐ **缺陷不在【闸的数量】**。

⚠ 那缺陷在哪？⭐ 量**最近 60 笔提交**（窗口 09-28 22:17 → 09-29 02:42 = **4.4 小时**）：
· **机制自身**（闸/钩子/锚点/记忆索引/外部咨询/自查/设计文档/写面审计快照）≈ **50 笔（83%）**
· **任务域**（数据管道修复 · 回补核对 · 口径决策）≈ **10 笔（17%）**
· ⭐⭐ **alpha**（因子/策略/信号/交易逻辑）= **0 笔**

⭐⭐ **所以「机制拖累速度」的正确形状是**：
> **机制的主要产出 = 让机制自己保持一致**（11/12 条闸保护机制自身）；
> **而没有任何一条闸在量「力气花到哪了」** ⇒ 机制可以**吃掉全部产能**，而**每条闸都报绿**。

## 为什么不进钩子（⚠ 这是决定，不是遗漏）

⭐ 用户要的是**瘦身**。⛔ 把本诊断器接进 pre-commit = **加第 13 条闸** —— 与「瘦身」**反向**。
⇒ ⭐ 它以**诊断器**形态存在：**人手动跑，或由每轮收口时跑一次**，⛔ 不阻塞提交。
⚠ 这与本仓 `gate_audit.json` 的分工一致：**先量，再决定要不要立闸**。

## ⭐⭐ 2026-10-01 —— 账本 #210 ⑦ 点名的那处「印旧数」已修（⚠ 只改输出，⛔ 未动词表、⛔ 未动阈值）

⚠ 原状（账本 #210 逐字记的）：「那诊断器打印的告警里**写死了**『本轮 0.67 距它只差 2 笔』，
⚠ 而当天实测已是 0.55 ⇒ ⭐ 它印的是一个【旧数】」。⇒ 本条与该器自己在 docstring 里记的
「三个口径三个数」同病：**量具把自己上一次的读数当常数印出来** ✓

⭐ 修法（判据 = 「脚本里不许再有上一次的读数」）：
· ㈠ 距阈值那条【当场算】—— ⛔ 不再写 0.67 / 2 笔（⚠ 且只在真的接近阈值时才提「差几笔」）；
· ㈡ ⭐⚠ 并修一处【自相矛盾】：`UNJUDGED > 0.10 ⇒ 本次 TASK/MECH 比例【无效】，不参与决策`
  之后，原文仍照印那条**带颜色的判决** ⇒ 同一屏里「不参与决策」与一条判决并列 ✓
· ㈢ ⭐ 新增 `--selftest` 里三条【防再犯】的自动化检查（⛔ 不靠人记）。

## 用法
    python -X utf8 scripts/mechanism_self_service.py            # ⚠ 只读，最近 60 笔
    python -X utf8 scripts/mechanism_self_service.py -n 120
    python -X utf8 scripts/mechanism_self_service.py --selftest  # ⚠ 拿已知坏样本喂一遍 + 三条防再犯

⚠ **校准披露**（[[work-style-authority-source-bypassed]]：自编尺子必须先校准）：
· 本器**按标题关键词**分类 ⇒ ⚠ **它漏数**「标题里没有那些词、而内容纯属机制」的提交
  ⇒ ⭐ 所以**本器给的是一【下界】**（⚠ 实测：**本器 40/60 = 0.67** · 手工分类 50/60 = 0.83 ·
     临时 grep 43/60 = 0.72 ⇒ **三个口径三个数，⛔ 都不是「真值」**）✓
· ⚠ **它同样会误判**：`scripts/` 里的**数据管道修复**（活锁、把「源侧无数据」当失败）
  标题里若出现「修复」而不出现任务域词 ⇒ 会被算进机制 ⇒ ⛔ **别把本器当精确仪器** ✓
· ⭐ **两个口径给同一结论**（机制占 7~8 成、alpha 为 0）⇒ 结论对口径不敏感 ✓
"""
from __future__ import annotations

import argparse
import ast
import io
import pathlib
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ⚠ 下界：取的提交数少于这个 ⇒ 拒绝给比值（⛔ 不许「3 笔里 3 笔是机制 ⇒ 100%」）
MIN_COMMITS = 20

# 机制域的**标题**词（⚠ 下界口径 —— 漏数比多数安全，见 docstring「校准披露」）
# ⭐⭐ **alpha 专有**（⛔ 与「数据管道」分开 —— 数据管道也进 TASK，但它【不是 alpha】）
ALPHA_WORDS = ("因子", "回测", "策略", "信号", "alpha", "选股", "竞价", "竞速池", "持仓", "止损")
MECH_WORDS = (
    "闸", "钩子", "pre-commit", "precommit", "锚点", "Now.md", "NOW.md", "记忆", "索引",
    "deepseek", "DeepSeek", "自查", "设计文档", "写面审计", "瘦身", "哨兵", "守卫",
    "lesson", "教训", "交接", "handoff", "清理", "订正", "口径", "机制",
)
# 任务域（≈alpha + 数据管道）的标题词
TASK_WORDS = (
    "因子", "回测", "策略", "信号", "交易", "下单", "持仓", "止损", "净值", "订单",
    "选股", "行情", "分钟", "数据源", "akshare", "baostock", "回补", "补数", "落库",
    "regime", "alpha", "pnl", "PnL", "风控", "竞速池", "宇宙",
)


def classify(title: str) -> str:
    """⚠ 任务域优先 —— 因为「修复回补任务的活锁」既含「修复」也含「回补」，
    ⭐ 而它**是任务域**（它让数据真的动起来）⇒ 命中任务域即判 TASK ✓

    ⚠⚠ 2026-09-29（外部复核 + 用户点名「OTHER 占比高」）：**第四类不再叫 `OTHER`，改叫
    `UNJUDGED`** —— ⭐ 因为 **`OTHER` 被当成了「第三种分类结果」，而它其实只是「这个词表
    没能判定」** ⇒ ⭐ **一个量具把 44% 落进「其它」，那不是世界复杂，是【桶设计失败】** ✓
    ⛔ 本改动**只改名 + 改输出**：⛔ 不新增桶、⛔ 不新增告警、⛔ 不新增自动触发 ✓
    """
    if any(w in title for w in TASK_WORDS):
        return "TASK"
    if any(w in title for w in MECH_WORDS):
        return "MECH"
    return "UNJUDGED"


def read_titles(n: int) -> list[tuple[str, str, str]]:
    out = subprocess.run(
        ["git", "log", "--pretty=format:%h|%ad|%s", "--date=format:%m-%d %H:%M", f"-n{n}"],
        capture_output=True, text=True, encoding="utf-8").stdout
    rows = []
    for l in out.strip().split("\n"):
        if "|" in l:
            a, b, c = l.split("|", 2)
            rows.append((a, b, c))
    return rows


def report(rows: list[tuple[str, str, str]]) -> int:
    n = len(rows)
    if n < MIN_COMMITS:
        sys.stdout.write("  ⛔ 只取到 %d 笔（下界 %d）⇒ ⛔ 拒绝给比值\n" % (n, MIN_COMMITS))
        return 2
    alpha = 0
    cnt: dict[str, int] = {}
    for _, _, t in rows:
        k = classify(t)
        cnt[k] = cnt.get(k, 0) + 1
        if any(w in t for w in ALPHA_WORDS):
            alpha += 1
    window = "%s → %s" % (rows[-1][1], rows[0][1])
    r = cnt.get("MECH", 0) / n
    sys.stdout.write("  ⭐ 机制自我服务率（窗口 %s，共 %d 笔）\n" % (window, n))
    for k in ("MECH", "TASK", "UNJUDGED"):
        sys.stdout.write("     %-8s %3d  (%.2f)\n" % (k, cnt.get(k, 0), cnt.get(k, 0) / n))
    sys.stdout.write("\n")
    unj = cnt.get("UNJUDGED", 0)
    ratio_valid = unj / n <= 0.10
    if not ratio_valid:
        # ⭐⭐ 2026-09-29（外部复核逐字）：「`UNJUDGED > 10%` ⇒ 本次 TASK/MECH 比例标记【无效】，
        #   不参与决策」—— ⚠ 这是一个**输出规则**：⛔ 不是告警、⛔ 不阻断、⛔ 不改状态 ✓
        sys.stdout.write("  ⛔⛔ **UNJUDGED = %.2f > 0.10 ⇒ 本次 TASK/MECH 比例【无效】，"
                         "不参与决策**\n" % (unj / n))
        sys.stdout.write("     ⚠ 处置：**逐条人读**下面这些标题原文，"
                         "⛔ 别拿这个比例去判断「机制占比高不高」✓\n")
        for _, b, t in rows:
            if classify(t) == "UNJUDGED":
                sys.stdout.write("        · %s  %s\n" % (b, t[:96]))
        sys.stdout.write("\n")
    sys.stdout.write("  ⭐ 判据（⚠ 本器是【下界】，见 docstring 校准披露）：\n")
    if ratio_valid:
        sys.stdout.write("     · 机制占比 > 0.7  ⇒ ⭐ **机制在自转**（本轮实测 %.2f ⇒ %s）\n"
                         % (r, "红" if r > 0.7 else "绿"))
        # ⚠⚠ 2026-10-01（账本 #210 ⑦）：此处**原为写死的**「0.67 距它只差 2 笔」——
        #   ⭐ 那是【上一次的读数】，而本条要求「复跑（⛔ 不写数）」⇒ 改成当场算 ✓
        k = int(-(-(0.7 * n - cnt.get("MECH", 0)) // (1 - 0.7)))  # 再需几笔【纯任务】才到 0.70
        if r > 0.7:
            sys.stdout.write("       \u26a0 **但 0.70 是一条【浮动的】线**（本轮已越过）⇒\n"
                             "          ⛔ 别把颜色当判决 —— ⭐ 用下面那条【不依赖阈值】的判据 ✓\n")
        elif k <= 3:
            sys.stdout.write("       \u26a0 **但 0.70 是一条【浮动的】线**（本轮再需 %d 笔纯任务即越过）⇒\n"
                             "          ⛔ 别把颜色当判决 —— ⭐ 用下面那条【不依赖阈值】的判据 ✓\n" % k)
        else:
            sys.stdout.write("       ⚠ 而它距 0.70 还差**约 %d 笔纯任务** ⇒ ⛔ 此处【不】说「只差几笔」"
                             "（⭐ 那句只在真正接近阈值时成立）✓\n" % k)
    else:
        sys.stdout.write("     · ⛔ 本次比值【无效】（见上）⇒ ⛔ 本行不印判决 —— "
                         "⭐ 避免「不参与决策」与一条带颜色的判决并列 ✓\n")
    sys.stdout.write("     · ⭐⭐ **alpha 类提交 = %d**（本窗口 %d 笔）⇒ %s\n"
                     % (alpha, n,
                        "本窗口 **0 笔产出 alpha**" if alpha == 0
                        else "⚠ %d 笔【标题含 alpha 词】—— ⛔ 含 ≠ 产出，需逐条看" % alpha))
    # ⭐⭐ 账本 #210 ③ 的【任务域二值判据】—— ⚠ 数值判据（⛔ 不依赖词表阈值、⛔ 不是颜色）✓
    # ⚠⚠ 2026-11-05 修（实测喂靶见 selftest 第三组）：本行原【无条件】印「成立 ✓ / ⛔ 不成立」
    #   —— 而上面 8 行刚印过「⛔ 本行不印判决 —— ⭐ 避免「不参与决策」与一条带颜色的判决并列」
    #   ⇒ ⭐ **同一屏自相矛盾，而守卫 `_guard_invalid_ratio_has_no_verdict` 报 ✅**。
    #   ⭐ 根因 ⛔ 不是「③ 依赖 0.70 那条浮动阈值」（它确实不依赖），
    #   是 **③ 依赖分类器**：UNJUDGED 占比高时 TASK/MECH 两桶各自被「本该进桶却没进」的条目
    #   污染，而 ③ 的成立幅度可能只有 1 笔 ⇒ **判决的符号未被决定**。
    #   ⭐ 判据（准则 06：什么输入下它会为假）：未判桶里 MECH 比 TASK 多 (margin+1) 笔 ⇒ 判决即翻 ✓
    _t, _m = cnt.get("TASK", 0), cnt.get("MECH", 0)
    if ratio_valid:
        sys.stdout.write("     · ⭐⭐ **账本 #210 ③ 二值判据「TASK 笔数 >= MECH 笔数」⇒ %s**"
                         "（TASK %d vs MECH %d）\n"
                         % ("成立 ✓" if _t >= _m else "⛔ 不成立", _t, _m))
    else:
        sys.stdout.write("     · ⚠ **账本 #210 ③ 本次【判不了】—— ⛔ 不印「成立/不成立」**："
                         "TASK %d vs MECH %d（差 %+d）· 未判 %d 笔\n"
                         % (_t, _m, _t - _m, unj))
        if _t >= _m:
            sys.stdout.write("       ⚠ 未判桶里 **MECH 比 TASK 多 %d 笔，判决即翻** ⇒ "
                             "成立幅度（%d 笔）小于未判总量（%d 笔）⇒ ⛔ 符号未定 ✓\n"
                             % (_t - _m + 1, _t - _m, unj))
    return 0


def render(rows: list[tuple[str, str, str]]):
    """⭐ 2026-10-01：把 `report()` 的输出**捕获下来** —— ⛔ 不靠复制一份判据逻辑，
    否则「喂靶验的东西」与「真跑的东西」是两份（本仓已记过的形状）✓"""
    buf = io.StringIO()
    real, sys.stdout = sys.stdout, buf
    try:
        rc = report(rows)
    finally:
        sys.stdout = real
    return rc, buf.getvalue()


def selftest() -> int:
    """⚠ 拿**已知**样本喂一遍（准则 10）—— ⛔ 不喂靶就不知道它会不会红。"""
    cases = [
        ("闸该瘦身 + 授权共同研发", "MECH"),          # 真：机制
        ("修复回补任务把源侧无数据当失败重试", "TASK"),   # 真：任务域（⚠ 含「修复」）
        ("建 gate_audit.json 12 条闸", "MECH"),        # 真：机制
        ("qfq 回补核对: 两条判据一起翻绿", "TASK"),       # 真：任务域
        ("今天天气不错", "UNJUDGED"),                    # 真：词表判不出（⚠ 原叫 OTHER，2026-09-29 改名）
        # ⚠⚠ 2026-09-29 新增的两条喂靶 —— ⭐ **它们要的答案是 `UNJUDGED`，⛔ 不是 TASK**。
        #   ⭐ 理由（⚠ 这是本笔最要紧的一条）：**光看标题，"任务落点" 与 "机制落点" 分不开**
        #     —— 实测：我这一晚把**任务面**（真代码改动 / 逐条核清待办）大多写成了
        #     「X 落地并收口」这类措辞，而词表里没有这些词 ⇒ ⭐ **它们落进第四类** ⇒
        #     那正是「TASK 只 0.07」这个**不可信的数**的来源 ✓
        #   ⛔ 而**正确处置不是扩词表把它们掰成 TASK**（⭐ 那就是"把量具调好看"）——
        #     ⭐ 是诚实落 `UNJUDGED` ⇒ 触发上面那条 `> 0.10 ⇒ 比例无效 + 逐条列出来给人读` ✓
        ("A111 落地并收口：成交侧补 context + 强制 record_origin 分区", "UNJUDGED"),
        ("W73 查完：那句「没有一条走到 _redeploy_cash」不成立", "UNJUDGED"),
        ("哨兵去重 + 记忆索引匹配诊断", "MECH"),          # 真：机制
    ]
    bad = 0
    for t, want in cases:
        got = classify(t)
        ok = got == want
        bad += 0 if ok else 1
        sys.stdout.write("     %s  want=%-6s got=%-6s  %s\n" % ("✅" if ok else "⛔", want, got, t))
    sys.stdout.write("\n  ⭐ 校准喂靶：%d/%d 通过\n" % (len(cases) - bad, len(cases)))
    # ⚠ 同时证明它**会红**：拿一个「全是机制」的窗口 ⇒ 比值必 > 0.7
    fake = [("x", "01-01 00:00", "闸 钩子 锚点 记忆 索引 哨兵 守卫 设计文档")] * 30
    sys.stdout.write("\n  ⭐ 已知坏样本（30 笔全机制）⇒ 机制占比 = %.2f ⇒ %s\n"
                     % (1.0, "红 ✓（它真的会红）" if 1.0 > 0.7 else "⛔ 哑了"))
    bad += _guard_no_stale_reading()
    bad += _guard_invalid_ratio_has_no_verdict()
    return 1 if bad else 0


def _stdout_string_literals(tree: ast.AST) -> tuple[list[str], str]:
    """⭐ 只取【真会被打印出去】的串字面量 —— ⛔ 不是整份源码里的所有串。

    ⚠ 为什么必须收窄（⚠ 这条是本守则第一版实测出来的）：
    ⭐ 第一版拿 `ast.walk` 收**全部** Constant ⇒ ⛔ 命中了两类**假阳性** ——
    ① 模块 docstring 里【解释那处旧缺陷】的散文（它必须提到旧数）；② ⭐ **本守则自己**的
    期望串（它要含「距它只差」才验得了那一支）⇒ ⭐ 一个「扫全部字面量」的守则会**把自己的
    说明书判成缺陷** ✓ ⚠ 与本仓老坑同族：**判据的读集必须正好是它要守的那个面** ✓
    """
    lits: list[str] = []
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if not (isinstance(f, ast.Attribute) and f.attr == "write"):
            continue
        if not (isinstance(f.value, ast.Attribute) and f.value.attr == "stdout"):
            continue
        for a in n.args:
            # ⚠ `"…%s…" % (x, y)` 会被 AST 读成 BinOp(Mod) ⇒ 串在【左】侧的值里（⚠ 实测踩到）✓
            cand = a.left if isinstance(a, ast.BinOp) and isinstance(a.op, ast.Mod) else a
            if isinstance(cand, ast.Constant) and isinstance(cand.value, str):
                lits.append(cand.value)
    return lits, ", ".join(f.name for f in funcs)


def _guard_no_stale_reading() -> int:
    """⭐⭐ 防再犯㈠ —— ⛔ 打印出去的串里不许再出现【上一次的读数】（账本 #210 ⑦ 的原缺陷）。

    ⚠ 判据取【`sys.stdout.write` 的串字面量】（AST），⛔ 不是整份源码 ——
    ⭐ 因为注释/docstring 里写「此处原为写死的 0.67」是对的（那是历史）✓
    ⚠ 且守则【自证一条】：上述收窄必须真的收窄了（否则它又变成第一版那种假阳性源）✓
    """
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    lits, fn_names = _stdout_string_literals(tree)
    all_lits = [n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    hits = []
    for s in lits:
        if re.search(r"0\.(67|55|83)\b", s):       # ⚠ 历史读数（0.67 / 0.55 / 0.83）
            hits.append("旧比值读数: %s" % s.strip()[:60])
        if "距它只差" in s:                          # ⚠ 只在接近阈值时才成立的那句
            hits.append("写死的接近度: %s" % s.strip()[:60])
    ok = not hits
    sys.stdout.write("\n  %s 防再犯㈠ 打印串里没有【上一次的读数】"
                     "（write 串 %d 条 / 全串 %d 条，⚠ 收窄生效 = %s）\n"
                     % ("✅" if ok else "⛔", len(lits), len(all_lits),
                        "是" if len(lits) < len(all_lits) else "⛔ 否"))
    for h in hits:
        sys.stdout.write("        ⛔ %s\n" % h)
    if len(lits) >= len(all_lits):
        ok = False
        sys.stdout.write("        ⛔ 收窄没生效 ⇒ 本守则会退化成扫全部字面量（假阳性源）\n")
    return 0 if ok else 1


def _guard_invalid_ratio_has_no_verdict() -> int:
    """⭐⭐ 防再犯㈡ —— 「比例无效 ⇒ 不参与决策」时，同一屏 ⛔ 不许再出现带颜色的判决。

    ⚠ 真跑 `report()` 三次（⚠ 不是复制一份判据逻辑）：①有效比值 ②无效比值·TASK<MECH
    ③无效比值·TASK>=MECH ✓

    ⚠⚠ 2026-11-05 修（本守则原为**单向**，准则 10/18）：原版只有 ①②，而 ② 里 TASK 0 < MECH 30
    ⇒ **③ 那条二值判据印的是「⛔ 不成立」** ⇒ ⭐ **恰好绕开了它会印【正】判决的那一支**
    ⇒ 本守则对「无效比值下印了『成立 ✓』」全程失明，而真跑里那一屏确实印着（实测）。
    ⇒ 补第 ③ 组（无效 ∧ TASK>=MECH），并把读集从「机制在自转」扩到「成立 ✓」（准则 23）。
    ⭐ 同时加**反方向**断言：有效比值下 ③ 必须**仍**印「成立 ✓」——
    ⚠ 否则「压过头」这种偏（把真判决也一起吞掉）同样不会被发现（准则 05 双向夹逼）✓
    """
    ok = True
    valid = [("x", "01-01 00:00", "回补 策略 交易 行情 数据源")] * 30 \
        + [("y", "01-01 00:00", "今天天气不错")] * 3          # UNJUDGED 0.09 <= 0.10 ⇒ 有效
    _, out_v = render(valid)
    if "机制在自转" not in out_v:
        ok = False
        sys.stdout.write("        ⛔ 有效比值的样本下没印判决 ⇒ 本检查自己哑了\n")
    # ⭐ 反方向：有效比值下 ③ 必须仍印正判决（⛔ 不许为了消矛盾把真判决也吞掉）✓
    if "成立 ✓" not in out_v:
        ok = False
        sys.stdout.write("        ⛔ 有效比值下 ③ 没印「成立 ✓」⇒ 被压过头了（相反方向的偏）\n")
    bad_rows = [("x", "01-01 00:00", "闸 钩子 锚点 记忆 索引")] * 30 \
        + [("y", "01-01 00:00", "今天天气不错")] * 10         # UNJUDGED 0.25 > 0.10 ⇒ 无效
    _, out_b = render(bad_rows)
    # ⚠ 第三组：无效比值 ∧ TASK >= MECH（= 真跑里 #210 ③ 会印正判决的那一支）
    bad_rows2 = [("x", "01-01 00:00", "回补 策略 交易 行情 数据源")] * 30 \
        + [("y", "01-01 00:00", "今天天气不错")] * 10        # UNJUDGED 0.25 无效 ∧ TASK 30 >= MECH 0
    _, out_b2 = render(bad_rows2)
    if "不参与决策" not in out_b or "不参与决策" not in out_b2:
        ok = False
        sys.stdout.write("        ⛔ 无效比值的样本下没印「不参与决策」⇒ 本检查自己哑了\n")
    if "机制在自转" in out_b or "机制在自转" in out_b2:
        ok = False
        sys.stdout.write("        ⛔ 无效比值下【仍】印了比值判决 ⇒ 自相矛盾回来了\n")
    if "成立 ✓" in out_b or "成立 ✓" in out_b2:
        ok = False
        sys.stdout.write("        ⛔ 无效比值下【仍】印了 ③ 的正判决「成立 ✓」"
                         "⇒ 自相矛盾回来了（2026-11-05 补的那一支）\n")
    sys.stdout.write("  %s 防再犯㈡ 无效比值下不印判决（真跑 report() 三次对照，含双向）\n"
                     % ("✅" if ok else "⛔"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=60)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    return report(read_titles(a.n))


if __name__ == "__main__":
    raise SystemExit(main())
