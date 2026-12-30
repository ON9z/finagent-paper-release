# -*- coding: utf-8 -*-
r"""账本 `120` 的【类级】判据：**面向运维的文档不许声称一个不存在的自动调度**。

⚠ 本 docstring 用了**原始字符串前缀**（字母 r）—— 因为下面逐字引了含
   **反斜杠+反引号**的旧文；⛔ 不加前缀时 Python 会报 `invalid escape sequence`
   （⚠ 本仓记过同族：**反斜杠+字母/数字会静默吃字**，且 1 个控制字节就能让
   grep 把整个文件判成二进制 ⇒ 静默改变工具行为）。


## 为什么有这个文件

账本 `120`（`backfill_task.bat 每日跑无交易日守卫 + 名实不符`）的审计残留逐字：
> 「本条真正剩下的不是『缺交易日守卫』, 而是**文档/文件头在声称一个不存在的调度**
>   （**会误导人去查它的日志**）」

⚠ 而审计只点了**那两处**（`backfill_money_standalone.py` 文件头 / `data-pipeline.md`）。
⭐ 2026-09-28 我按「这条判据该用在几处」枚举了一遍，**发现第三处**：
`.claude/skills/ready-check.md` 的「明日开盘前必做」第 1 条逐字
`1. 08:30 — \`FinAgent_Backfill\` 自动补拉北向/新闻` —— ⚠ 而该任务名**根本不存在**，
且真名 `FinAgent_BackfillIdle` 在 **19:30** 跑的是 `backfill_idle.py` 的另外四件事。
⇒ ⭐ 只改审计点的那两处 = **半个修复**（准则 17：把看得见的噪声换成看不见的污染）。

## 它怎么判

**权威名单** = `Get-ScheduledTask` 里真实存在的任务名（⛔ 不猜、不硬编码一份会腐烂的名单）。
**被检面** = 面向运维的文档里出现的 `FinAgent*` 名字。
判据 = 两者之差集必须为空。

## ⚠ 三道刻意的设计（都是【喂靶喂出来的】，⛔ 不是一次写对的）

1. **剥引用**：订正注记会**逐字引用**那个旧错名 ⇒ 若把「引用」也算「声称」，
   这条闸就**恒不为红**（每写一次订正，它红一次）。⇒ 先剥 `「…」`/`『…』` 再匹配。
   ⚠ 本仓同型先例：账本 `29` 逐字「一条用来纠正 grep 计数的注记，自己让那个计数变成了非零」。
2. **⛔ 剥引用【只能认 `「」`】，⛔ 不能认反引号** —— 我第一版把成对反引号也当引用记号，
   而本仓文档里**任务名本来就反引号包着** ⇒ **真声称被剥掉** ⇒ 闸恒绿（喂靶当场抓到）。
3. **邻近绑定**：第二版我用「整行含 `HH:MM` 或 任务/调度」—— 结果 `finagent.md` 的
   **类名**说明行因**行尾**有「16:00 误重启」被误报（**假阳性 50%**）。
   ⇒ 改成：时间/调度词必须**贴着**任务名（±30 字符）。

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库、⛔ 不改系统状态。
"""
from __future__ import annotations

import re
import subprocess
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

NEAR = 30
NAME_RE = re.compile(r"`?(FinAgent[A-Za-z_\-0-9]*)`?")
QUOTED_RE = re.compile(r"「[^」]*」|『[^』]*』")
SCHED_NEAR_RE = re.compile(r"\d{1,2}:\d{2}|任务|调度|schtasks|计划任务")

# ⚠ 不是任务名、但会被 NAME_RE 抓到的标识符（⭐ 逐条给出它【是什么】+ 出处）
NOT_A_TASK_NAME = {
    "FinAgent": "泛指本项目的裸词",
    "FinAgentData": "数据目录名 `<EXCLUDED_DATA_ROOT>`",
    "FinAgentAPI": "`src/web_server.py::class FinAgentAPI` —— 是一个真【类名】",
}

MIN_REAL = 12    # ⚠ 下界：真名单解析不出这么多 ⇒ 这份通过无意义
MIN_TARGETS = 8  # ⚠ 下界：被检文件少于这么多 ⇒ 全绿也是假的


def _real_task_names() -> set[str]:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-ScheduledTask | Select-Object -ExpandProperty TaskName"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    # ⚠ timeout 的理由见 tests/test_deploy_freshness_gate.py::_rc 的说明。
    #   ⚠ 本处尤其必要：powershell 是本仓记过的「会挂住」的工具之一（实测本机 0.73 s）。
    return {l.strip() for l in r.stdout.splitlines() if l.strip()}


def _targets() -> list[pathlib.Path]:
    t = sorted((ROOT / ".claude" / "skills").glob("*.md"))
    t += [ROOT / n for n in ("CLAUDE.md", "README.md", "ARCHITECTURE.md", "AGENTS.md")]
    return [p for p in t if p.exists()]


def _phantom_claims() -> dict[str, list[str]]:
    real = _real_task_names()
    bad: dict[str, list[str]] = {}
    for f in _targets():
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            live = QUOTED_RE.sub("「·」", line)   # ⭐ 设计 1：先剥引用
            for m in NAME_RE.finditer(live):
                name = m.group(1)
                if name in real or name in NOT_A_TASK_NAME:
                    continue
                lo, hi = max(0, m.start() - NEAR), m.end() + NEAR
                if SCHED_NEAR_RE.search(live[lo:hi]):   # ⭐ 设计 3：邻近绑定
                    bad.setdefault(name, []).append("%s:%d" % (f.relative_to(ROOT), i))
    return bad


def test_task_name_census_is_not_vacuous():
    """⭐ 下界双向：真名单与被检面都得解析出东西 —— ⛔ 「没跑」不等于「通过」。"""
    real = _real_task_names()
    assert len([t for t in real if t.startswith("FinAgent")]) >= MIN_REAL, (
        "⛔ 只解析出 " + str(len(real)) + " 个计划任务名（下界 " + str(MIN_REAL) + "）"
        "⇒ `Get-ScheduledTask` 没跑成 / 输出格式变了，本文件的通过无意义")
    tg = _targets()
    assert len(tg) >= MIN_TARGETS, (
        "⛔ 只找到 " + str(len(tg)) + " 个被检文件（下界 " + str(MIN_TARGETS) + "）"
        "⇒ glob 坏了，全绿是假的")


def test_no_ops_doc_names_a_phantom_task():
    bad = _phantom_claims()
    assert not bad, (
        "⛔ 有 " + str(len(bad)) + " 个【计划任务里不存在】的名字被当成调度声称：\n  "
        + "\n  ".join("%s ×%d  %s" % (k, len(v), v[:3]) for k, v in sorted(bad.items()))
        + "\n⇒ ⭐ 两种改法：① 名字写错了 ⇒ 改成真名；② 那个调度根本不存在 ⇒ "
          "改成「无调度／只能手动跑」＋把旧文作为订正注记【用「」包住】留在原地。"
          "\n⚠ 若这是【引用旧文】而闸仍报 ⇒ 检查旧文是否被「」包住（本闸只剥「」/『』）。")


def test_checker_is_not_vacuous_on_a_known_bad_line():
    """⭐⭐ 喂靶（准则 10）：拿**已知坏样本**喂一遍，证明这个检查【真的会红】。

    ⚠ 前三向都必须是真样本：
      ① 修复前的活声称（从 `git show HEAD:` **真读**，⛔ 不手抄）⇒ 期望**红**
      ② 盘上现在的同段（引用式订正）⇒ 期望**绿**
      ③ 盘上**真读**的类名行（`finagent.md` 的 `FinAgentAPI`）⇒ 期望**绿**
    ⭐ 为什么必须真读：本判据的第一版**因为我喂的是【手抄的截断版】而假绿过** ——
       真行尾部的「16:00」正是让它误报的东西。
    """
    def hits(text: str, real: set[str]) -> list[str]:
        out = []
        for line in text.splitlines():
            live = QUOTED_RE.sub("「·」", line)
            for m in NAME_RE.finditer(live):
                n = m.group(1)
                if n in real or n in NOT_A_TASK_NAME:
                    continue
                lo, hi = max(0, m.start() - NEAR), m.end() + NEAR
                if SCHED_NEAR_RE.search(live[lo:hi]):
                    out.append(n)
        return out

    real = _real_task_names()
    ready = (ROOT / ".claude" / "skills" / "ready-check.md").read_text(encoding="utf-8")

    # ① 那个【已知坏】样本 —— ⚠ 逐字取自修复前的那一行（提交 9562872 之前）。
    #   ⛔⛔ **不要改成从 `git show HEAD:` 取** —— 本测试的第一版就是那么写的，
    #   而**修复一提交，`HEAD` 就等于修好的版本 ⇒ 样本恒空 ⇒ 这条喂靶自杀**
    #   （⭐ 那次它真的红了，红在提交钩子上）。⭐ 判据：**喂靶用的「坏样本」必须是
    #   一个【不随你修好而改变】的常量**，⛔ 不能是「与工作区/HEAD 有差异」这种状态。
    BAD_OLD_LINE = "1. 08:30 — `FinAgent_Backfill` 自动补拉北向/新闻"

    cases = [
        ("① 修复前的活声称（常量样本）", BAD_OLD_LINE, 1),
        ("② 修复后的同段（盘上真读）",
         "\n".join(l for l in ready.splitlines()
                   if "08:30" in l or "FinAgent_Backfill" in l), 0),
        ("③ 类名行（盘上真读）", (ROOT / ".claude" / "skills" / "finagent.md")
         .read_text(encoding="utf-8").splitlines()[264], 0),
    ]
    report = []
    for label, text, want in cases:
        got = hits(text, real)
        report.append("%s 命中=%d 期望=%d" % (label, len(got), want))
        assert len(got) == want, (
            "⛔ 喂靶失败：%s ⇒ 拿到的：%r\n  全表：\n   %s"
            % (label, got, "\n   ".join(report)))

    # ⭐ 双向补一条：那个常量坏样本**必须已经不在工作区里**（= 修复真的落地了）。
    #   ⚠ 若有人把修复回退，②会先红（它读盘）⇒ 这里是第二道。
    assert not any("自动补拉北向" in l and "「" not in l for l in ready.splitlines()), (
        "⛔ 那个活声称又出现在工作区里了（⛔ 未被「」包住的形态）⇒ 修复被回退了")
