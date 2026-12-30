# -*- coding: utf-8 -*-
"""账本 `123` 要的**派生命令（带口径）**：三类「死/重复脚本」的**点名**。

## ⚠ 本条要的不是「删几个」，是【点名 + 可复跑的判据】
`docs/audit-staleness-20260925/AUDIT-S8.json#123` 逐字：
> 本条的剩余**不是「删几个」**，而是把判据换成**派生命令（带口径）**，否则下一轮还会照 6/5/7 去核查。
> ⛔ D12：「6 个 readiness checker / 5 个 money-flow 写入方 / 7 个 backfill 变体」**【一个名字都没点】**
>   ⇒ 无法判定「删干净了没有」⇒ **永不可闭**。

## 口径（⚠ 沿用审计的 `probe`，⛔ 不是我自己编的）
1. 仓根 `*.py` 按三类正则取集合：
   `^(check|ready|readiness|preflight|verify)` · `money|flow` · `^backfill`
2. 每个名字在**四个消费面**做存在性检索：
   计划任务全量命令行 · 仓内 `*.bat`/`*.vbs`/`*.cmd` · `src/` ∪ `scripts/` 的 `*.py` · `docs/` ∪ `.claude/skills/` 的 `*.md`
3. 计「**四面皆无**」

## ⚠⚠ 两处与审计**不同**的口径，如实标（⚠ 跨口径 ⇒ 只能叫「口径变化」，⛔ 不是复现/翻转）
- **面1**：审计用 `schtasks /query /fo CSV /v`；⚠ 而本仓 `schtasks` 在 bash 里**整体失效**（账本 `W3` 记过）
  ⇒ ⭐ 本脚本换 **PowerShell `Get-ScheduledTask`** ✓
- **面3**：审计写 `src/**/scripts/**`；⚠ 本脚本用 **`src/` ∪ `scripts/`**（**更宽**）
  ⇒ ⭐ 匹配更多 ⇒ 「四面皆无」**更少** ⇒ ⚠ **实测：本脚本 28 vs 审计 57**（集合大小 46/10/42 **完全一致**）✓

## ⚠⚠ 「四面皆无」≠「可以删」
⭐ 本判据只证「**没有消费者**」；⚠ 一个脚本仍可能是**入口**（人要手动跑）或**文档示例**
⇒ ⛔ **删不删是用户的决定**（本仓明文先例：0 字节那 28 个曾被我越权删过）✓

## ⛔⛔ 2026-10-02 发现并修：面4【含账本】⇒ 本脚本会**自己把自己的结果抹平**
⭐ 账本 `docs/backlog-master-20260917.md` **就在面4 的 glob 里**（`docs/**/*.md`）；
  ⚠ 而 2026-09-29 那次「点名」把 28 个脚本名**写进了账本** ⇒ ⭐ **记录结果的这个动作本身**，
  让每个名字都在面4 命中 ⇒ 「四面皆无」从 **28 塌成 0**（⚠ 而 0 看起来像「一个死脚本都没有」）。
⭐ 一手 A/B（**同一个尺子**，只拿掉【一个文件】）：含账本 ⇒ **0** · 剔除账本 ⇒ **30**，
  ⚠ 且 **30/30** 的名字在面4 的**唯一**命中处就是**账本本身**（面1/2/3 全 False）。
⚠ 别跟 [[work-style-generator-must-not-match-its-own-glob]] 混：那条是**生成物涨自己**；
  这条是**记录结果的容器被算成消费者** ⇒ 方向相反（一个**涨**、一个**塌**），而**塌的那半更像成功**。
⇒ ⭐ 处置：**两个口径都摆出来**（⛔ 不宣布谁对，照 `125` 那条的先例），A=0 时**打印塌陷警告**。
  ⛔ 本脚本**不设**「四面皆无」的下界闸（⚠ 0 有时是真的）⇒ **只打印，⛔ 不改退出码**。

⚠ 只读；⛔ 不删任何脚本。
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ⚠⚠ 2026-09-29 修：原来写的是 `__file__.parent.parent.parent` —— ⚠ **那假设了脚本在 `logs/tmp/`**
#   ⇒ ⭐ 搬到 `scripts/` 后 `ROOT` 变成了**用户目录**，于是「仓根 *.py」= **0 个**
#   ⇒ ⚠⚠ **而它【静默报了 0、没有报错】** ⇒ ⭐ 正是本仓那条「一个『数出来的』闸必须断言【下界】」
#     （[[work-style-counting-guard-must-assert-its-floor]]）⇒ ⛔ 否则它塌到 0 也「正常」
#   ⇒ ✅ 改成【向上找仓库根】（认 `.git` 或 `src/`），⛔ 不靠固定层级。
def _find_root(start: pathlib.Path) -> pathlib.Path:
    for p in [start, *start.parents]:
        if (p / ".git").exists() or (p / "src").is_dir():
            return p
    raise SystemExit("⛔ 找不到仓库根（向上找 .git / src/ 都没命中）⇒ ⚠ 不是「没有脚本」，是【本脚本坏了】")


ROOT = _find_root(pathlib.Path(__file__).resolve().parent)

# ⚠ ⭐ 下界断言：仓根 .py 数少于这个 ⇒ **拒绝出结论**（⛔ 不许「0 个 ⇒ 全绿」）
MIN_ROOT_PY = 100

# ── 面 1：计划任务（⚠ PowerShell 通路）──
ps = ("Get-ScheduledTask | ForEach-Object { $_.Actions | ForEach-Object { $_.Execute + ' ' + $_.Arguments } }"
      " | Out-String")
r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
TASKS = (r.stdout or "")

BAT = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                for pat in ("*.bat", "*.vbs", "*.cmd") for p in ROOT.glob(pat))
PY = "\n".join(p.read_text(encoding="utf-8", errors="replace")
               for d in ("src", "scripts") for p in ROOT.joinpath(d).rglob("*.py"))
MD_FILES = [(p, p.read_text(encoding="utf-8", errors="replace"))
            for d in ("docs", ".claude/skills") for p in ROOT.joinpath(d).rglob("*.md")]
MD = "\n".join(t for _, t in MD_FILES)

# ⚠⚠ 面4 的三种口径（⭐ 见文件头「自己把自己的结果抹平」那一节）：
#   口径 A = 原样（含账本）；口径 B = 剔除账本；口径 C = 剔除账本**及其副本**。
#   ⭐ 三个都算、都打印，⛔ 不宣布谁对。
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"


def _is_record_copy(p: pathlib.Path, text: str) -> bool:
    """⭐ 这一份 .md 是**账本的副本**吗（快照 / 逐项抽取）？

    ⚠⚠ 为什么必须按**内容**判、⛔ 不按文件名判（2026-11-05 实测）：只剔除
    `docs/backlog-master-*.md` 这一条路径时，「剔除账本口径」仍然塌到 **0** ——
    因为账本被**复制**进了 `docs/anchor/closure-*/_tmp/`（4.68 MB 的快照 +
    每条一份的逐项抽取），而那两份副本**也在面4 的 glob 里**。
    ⇒ ⭐ 这是**第二代污染**：不是「账本自己算消费者」，是「账本的复印件算消费者」。
    ⛔ 按文件名（`backlog*`）判会漏掉 `items/44_123.md` 这一类；⇒ 用两条内容特征。
    """
    if p == LEDGER:
        return True
    head = (text[:400] or "")
    first = head.splitlines()[0] if head.splitlines() else ""
    if first.startswith("# FinAgent 总账"):          # 整本快照（⚠ 实测首行逐字 = `# FinAgent 总账 (2026-09-17)`）
        return True
    if re.match(r"^ID:\s*\d+\s*$", first):           # 逐项抽取（`ID: 123` / `SECTION:` / `DESC:`）
        return True
    return False


MD_NO_LEDGER = "\n".join(t for p, t in MD_FILES if p != LEDGER)
MD_NO_RECORD = "\n".join(t for p, t in MD_FILES if not _is_record_copy(p, t))

CATS = {
    "readiness": re.compile(r"^(check|ready|readiness|preflight|verify)"),
    "moneyflow": re.compile(r"money|flow", re.I),
    "backfill": re.compile(r"^backfill"),
}

# ⭐ `--json <路径>`：把**口径 C** 的点名结果落成机读清单（⚠ 由【本脚本】产出，
#   ⛔ 不让下游脚本自己再算一遍 —— 准则 32：量到的那一份必须就是写下的那一份）
JSON_OUT = None
if "--json" in sys.argv:
    JSON_OUT = sys.argv[sys.argv.index("--json") + 1]
root_py = sorted(p.name for p in ROOT.glob("*.py"))

print("  ROOT = %s" % ROOT)
print("  面1 计划任务 %d 字符 · 面2 bat/vbs/cmd %d 字符 · 面3 src∪scripts 的 .py %d 字符 · 面4 docs∪skills 的 .md %d 字符"
      % (len(TASKS), len(BAT), len(PY), len(MD)))
print("  仓根 *.py = %d 个" % len(root_py))

# ⭐⭐ 下界（⚠ 这一条是本脚本的【自证】：塌了要红，⛔ 不许当「全绿」）
if len(root_py) < MIN_ROOT_PY:
    print("\n  ⛔⛔ 仓根 *.py 只有 %d 个 < 下界 %d ⇒ **拒绝出结论**：\n"
          "       要么仓真的空了，要么（更可能）**本脚本的 ROOT 坏了** ⇒ ⛔ 两者都不算「通过」"
          % (len(root_py), MIN_ROOT_PY))
    raise SystemExit(2)
if not TASKS.strip():
    print("\n  ⛔ 面1（计划任务）**空输出** ⇒ ⚠ 那是通路故障、⛔ 不是「没有计划任务」"
          "（[[work-style-tool-layer-degradation-not-absence]]）⇒ **拒绝出结论**")
    raise SystemExit(2)

total = 0
total_b = 0
total_c = 0
_dead_c_all = []
for name, rx in CATS.items():
    members = [n for n in root_py if rx.search(n)]
    dead, dead_b, dead_c = [], [], []
    for n in members:
        stem = n[:-3]
        f1 = bool(re.search(re.escape(n), TASKS))
        f2 = bool(re.search(re.escape(n), BAT))
        f3 = bool(re.search(re.escape(stem), PY))
        f4 = bool(re.search(re.escape(stem), MD))
        f4b = bool(re.search(re.escape(stem), MD_NO_LEDGER))
        f4c = bool(re.search(re.escape(stem), MD_NO_RECORD))
        if not any((f1, f2, f3, f4)):
            dead.append(n)
        if not any((f1, f2, f3, f4b)):
            dead_b.append(n)
        if not any((f1, f2, f3, f4c)):
            dead_c.append(n)
    total += len(dead)
    total_b += len(dead_b)
    total_c += len(dead_c)
    _dead_c_all.extend(dead_c)
    print("\n  ── %-10s 集合 %2d 个 / 四面皆无 %2d 个（剔除账本 %2d · 剔除账本及其副本 %2d）──"
          % (name, len(members), len(dead), len(dead_b), len(dead_c)))
    for n in dead:
        print("       %s" % n)
    # ⭐ 口径 B 与 C 的差：把**提供命中**的那几份文件点出来（⛔ 不宣布谁对，让人自己看）
    for n in dead_b:
        if n not in dead:
            print("       %s   ⭐ 只在【剔除账本】口径下算死（⚠ 它在面4 的唯一命中处 = 账本）" % n)
    for n in dead_c:
        if n not in dead_b:
            stem = n[:-3]
            where = sorted(str(p.relative_to(ROOT)) for p, t in MD_FILES
                           if p != LEDGER and stem in t)[:3]
            print("       %s   ⭐⭐ **第二代塌陷**：只在【剔除账本及其副本】口径下算死 ——"
                  " 面4 的命中处全是账本副本 ⇒ %s" % (n, where or "（面4 无命中，见下）"))
print("\n  ⭐ 三类合计：无消费者 = %d（⚠ 审计记 38/7/12 = 57；⚠ 本脚本是**另一通路**）" % total)
print("  ⭐ 口径 B 剔除账本：无消费者 = %d  ⇒ 与 A 的差 = %d" % (total_b, total_b - total))
print("  ⭐ 口径 C 剔除账本及其副本：无消费者 = %d  ⇒ 与 B 的差 = %d" % (total_c, total_c - total_b))
if total == 0 and total_b > 0:
    print("  ⛔⛔ **塌陷警告**：「四面皆无 = 0」是【自我污染】的典型症状 ——")
    print("       账本就在面4 的 glob 里，而**把结果写进账本**会让每个名字都命中面4 ⇒ 0。")
    print("       ⚠ 0 看起来像「一个死脚本都没有」，⛔ 别据此判「删干净了」。见文件头那一节。")
# ⚠⚠ 2026-11-05 新增：**第二代**塌陷（上面那条闸对它是瞎的 —— 准则 06）
#   2026-11-05 02:4x 实测：total=0 且 total_b=0 ⇒ 上面那条 ⛔ 不响；而真相是
#   账本被复制进 `docs/anchor/closure-*/_tmp/` ⇒ 口径 B 也塌到 0。⇒ 判据换成
#   「任何一个口径塌到 0、而更严的口径不为 0」都要喊，⛔ 不只认 `total==0 and total_b>0`。
if total == 0 and total_c > 0:
    print("  ⛔⛔ **第二代塌陷警告**：口径 A/B 都是 0，而**剔除副本**后是 %d ——" % total_c)
    print("       即：面4 的命中处全是**账本的副本**（`docs/anchor/closure-*/_tmp/` 下的快照与逐项抽取）。")
    print("       ⚠ 只剔除 `docs/backlog-master-*.md` 这一条路径**挡不住**它。见文件头那一节。")
if total == 0 and total_b == 0 and total_c == 0:
    print("  ⚠ **三个口径全 0**：⚠ 这可能是真的（一个死脚本都没有），也可能是面4 又被新的副本污染了 ——")
    print("     ⇒ 判据：任取一个名字，`grep -rl <名字> docs .claude` 看命中处是不是「记录」而不是「消费者」。")
print("  ⚠ 「四面皆无」≠「可以删」（⚠ 可能是入口脚本/文档示例）· ⛔ 删不删是用户的决定")

if JSON_OUT:
    import json
    import hashlib
    rows = []
    for n in sorted(_dead_c_all):
        p = ROOT / n
        b = p.read_bytes()
        rows.append({"name": n, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()})
    pathlib.Path(JSON_OUT).write_text(json.dumps(
        {"caliber": "C = 剔除账本及其副本", "dead": rows,
         "total_a": total, "total_b": total_b, "total_c": total_c,
         "note": "⚠ 「四面皆无」≠「可以删」；删不删是用户的决定"},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("  ⭐ 已落盘机读清单：%s（%d 条）" % (JSON_OUT, len(rows)))
