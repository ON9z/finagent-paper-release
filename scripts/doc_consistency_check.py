# -*- coding: utf-8 -*-
"""文档数字 ↔ 事实源 一致性检查（09-18，用户要求「要」）。

存在理由：
  09-18 一天里，我**手写在文档里的数字错了至少 2 处**，且**全靠人肉验证才发现**：
    · `lessons-taxonomy.md` 写「19 条 work-style」→ 实际 **23**（我这轮新建了 4 个）
    · `lessons-taxonomy.md` 写「R1–R10 十条硬规则」→ 实际 **R1–R11 十一条**
  而 `lessons_gate.py` **自己一直是对的**（它用 `len(items)` 动态算）。
  ⇒ 根因：**「事实源」与「文档副本」分离且无对账** —— 这正是本会话
     83 条「数字/口径不一致」的**机制成因**。

设计原则（防误报，宁可漏报不可误报）：
  1. **只匹配显式声明模式**（如「N 条 work-style」），**不**做「文档里所有数字都对账」
     —— 后者会把 `0.0277` `2026.5` 之类全抓进来。
  2. **每项检查都给出「事实源」与「它是怎么算的」**，便于人工判断。
  3. **默认只报不拦**（`--strict` 时才非零退出），避免误报阻塞提交。

用法:
    python scripts/doc_consistency_check.py            # 只报
    python scripts/doc_consistency_check.py --strict   # 有不一致则退出码 1
    python scripts/doc_consistency_check.py --json
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
MEM = Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory"
TASK_BOARD = ROOT / "docs" / "task-board.md"
TAXONOMY = ROOT / "docs" / "lessons-taxonomy.md"


def _facts() -> dict:
    """从事实源取真值。每项都记录「它是怎么算的」。"""
    f: dict[str, dict] = {}

    # 1) work-style-* 记忆条数
    n_ws = len(list(MEM.glob("work-style-*.md"))) if MEM.exists() else 0
    f["work-style 条数"] = {"value": n_ws, "src": f"ls {MEM}/work-style-*.md | wc -l"}

    # 2) R 规则条数（task-board 里行首 R<数字>）
    if TASK_BOARD.exists():
        rules = set()
        for line in TASK_BOARD.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^(R\d+)\s", line)
            if m:
                rules.add(m.group(1))
        f["R 规则条数"] = {"value": len(rules),
                          "src": f"grep -cE '^R[0-9]+ ' {TASK_BOARD.name}（去重后）"}

    # 3) taxonomy 类型数（`# 类型 N ·`）
    if TAXONOMY.exists():
        types = re.findall(r"^# 类型 (\d+) ", TAXONOMY.read_text(encoding="utf-8", errors="replace"), re.M)
        f["错误类型数"] = {"value": len(set(types)),
                          "src": f"grep -E '^# 类型 [0-9]+ ' {TAXONOMY.name}"}

    # 4) 测试用例数（collect-only，约 1-2s）
    try:
        out = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "pytest", "-q",
             "--collect-only", "-p", "no:cacheprovider"],
            capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=90).stdout
        m = re.search(r"(\d+) tests? collected", out)
        if m:
            f["pytest 用例数"] = {"value": int(m.group(1)),
                                  "src": "pytest --collect-only -q（实测）"}
    except Exception:
        pass
    return f


# 每类「声明模式」：在文档里找到的「声称的数字」。
# ⚠ 模式必须**足够具体**才能当「声明」—— 否则会把正文里的巧合数字抓进来。
CLAIMS = [
    # ⚠ 全角 `（` 是字面量、半角 `(` 才是正则分组 —— 不要混。
    ("work-style 条数", TAXONOMY, r"（\*{0,2}(\d+)\*{0,2}\s*条 work-style"),
    ("work-style 条数", TAXONOMY, r"—— \*{0,2}(\d+)\*{0,2}\s*条\*{0,2}\s*`work-style-\*`"),
    ("work-style 条数", TAXONOMY, r"我违反上面 \*{0,2}(\d+)\*{0,2}\s*条\*{0,2}里的哪一条"),
    ("R 规则条数", TAXONOMY, r"含\*{0,2}([一二三四五六七八九十\d]+)\*{0,2}\s*条\*{0,2}硬规则"),
    # ⚠ pytest 的模式必须带「全量」语境限定，否则会把
    #   「某文件 N passed」（test_attribution 的 45）与「历史时点 N passed」（396/411）
    #   全抓成假阳性 —— 09-18 首跑实测：无限定 → 8 处全是误报。
    ("pytest 用例数", TASK_BOARD, r"全量\s*[`\s]*\*{0,2}(\d+)\s*passed"),
    ("pytest 用例数", TASK_BOARD, r"全量测试[^\n]{0,12}?\*{0,2}(\d+)\s*passed"),
]

_CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11}


def _scan(facts: dict):
    """扫全部声明点 → (mismatches, edits, checked)。

    edits = [(Path, start, end, actual)] —— **只覆盖正则 group(1) 的区间**，
    供 `--fix` 精确回填（不碰 group(1) 之外的任何字符）。
    """
    mismatches: list[dict] = []
    edits: list = []
    checked = 0
    for key, path, pat in CLAIMS:
        if key not in facts or not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(pat, text):
            # ★ 09-19 修（`mech-fixes` 抓到的 P2）：**历史记录不是活声明。**
            #   `task-board.md:72/97` 是「本轮完成」/「收口状态」的**时点记录**（当时 440），
            #   而本检查器把它当**当前事实**判 ⇒ 每加一个测试就红一次。
            #   ⚠ 我曾用 `--fix` 把它连着改了几轮（440→446→460→461）= **篡改历史**
            #   （同族：`finagent-memory-auditor-false-positive` —— 审计器说错 ≠ 记忆错）。
            #   ⇒ **含「（当时）」标记的行，本检查器一律跳过**（历史该被如实保存）。
            _ls = text.rfind("\n", 0, m.start()) + 1
            _le = text.find("\n", m.start())
            _line = text[_ls:_le if _le != -1 else len(text)]
            if "（当时）" in _line or "(当时)" in _line:
                continue
            raw = m.group(1)
            if raw in _CN:
                claimed = _CN[raw]
            else:
                try:
                    claimed = int(raw)
                except ValueError:
                    continue
            checked += 1
            actual = facts[key]["value"]
            if claimed != actual:
                line_no = text[:m.start()].count("\n") + 1
                mismatches.append({"key": key, "file": path.name, "line": line_no,
                                   "claimed": claimed, "actual": actual})
                edits.append((path, m.start(1), m.end(1), actual))
    return mismatches, edits, checked


def _apply(edits: list) -> int:
    """按区间回填，**同一文件从后往前替换**（否则前面的改动会让后面的 offset 漂）。

    ⚠ 只替换 `group(1)` 的区间 —— 装饰符（`**`、反引号、全角括号）一律不动。
    09-19 建：本条守卫的事实源会随「写记忆 / 加测试 / agent 干活」持续移动，
    手改数字一天发作 3 次 ⇒ 给一个**幂等的自动回填**，并**改完自证**。
    """
    by_file: dict = {}
    for p, s, e, val in edits:
        by_file.setdefault(p, []).append((s, e, val))
    total = 0
    for p, es in by_file.items():
        t = p.read_text(encoding="utf-8", errors="replace")
        for s, e, val in sorted(es, key=lambda x: -x[0]):
            t = t[:s] + str(val) + t[e:]
        p.write_text(t, encoding="utf-8")
        total += len(es)
        print(f"  [fix] {p.name}: 回填 {len(es)} 处")
    return total


def _memory_index_stale() -> dict | None:
    """MEMORY.md 的**索引统计行**是否过期；过期则返回差异，否则 None（2026-09-20 接线）。

    ⚠ **为什么放这里**：`scripts/gen_memory_index.py`（09-19 建）**此前零调用者** ——
    建好一天就过期（09-19 12:28 跑过一次，之后记忆从 325 涨到 335，无人知）。
    而本文件**已在 `.githooks/pre-commit` 里跑**，且 hook 自己的注释就写着
    「EXISTED BUT HAD ZERO CALLERS」—— **同一个病它自己犯过**（见 `.githooks/pre-commit:101`）。
    ⇒ 把新机制并进**已被调用的**那个，才叫接线；建一个新的只会再造一个零调用者。
    """
    mp = MEM / "MEMORY.md"
    if not mp.exists():
        return None
    txt = mp.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"另有 \*\*(\d+)\*\* 个记忆文件未列入本索引（共 (\d+) 个）", txt)
    if not m:
        return None
    files = [p for p in MEM.glob("*.md")
             if p.name not in ("MEMORY.md", "MEMORY-FULL-INDEX.md")
             # ⚠ 2026-09-29：与 `gen_memory_index.py` **同一定义**（本函数自己的注释逐字
             #   「两边必须同一定义，否则永远互相打架」）⇒ 同步排除 `.bak-*` ✓
             and ".bak-" not in p.name]
    # ⚠⚠ 2026-09-25 **口径修正：本函数与 `gen_memory_index.py` 必须同一定义，否则永远互相打架**
    #   —— 实测（我先跑了两边，才下手）：
    #     · 本文件旧口径：files 排除 **2** 个、named **只读 MEMORY.md** ⇒ 未点名 **319** / 共 **394**
    #     · `gen_memory_index.py`（2026-09-24 改）：files 排除 **3** 个（含 `MEMORY-INDEX-B.md`）、
    #       named = MEMORY.md **∪ MEMORY-INDEX-B.md** ⇒ 未点名 **182** / 共 **393**
    #   ⇒ ⭐ **两个都自洽，只是定义不同**：新会话把索引**分成两层**（`MEMORY.md` 行为规则 +
    #     `MEMORY-INDEX-B.md` 域知识），而**本守卫没跟上** ⇒ 它把 B 点名的 ~136 个算成「未点名」，
    #     于是**每次 pre-commit 都拦一次**，并把一个**正确的** `MEMORY.md` 判成过期
    #     （⚠ 差点让我去把一个对的数改成错的 —— 准则：权威源有多份时，先读**两边**的定义）。
    #   ⇒ 改为**与 indexer 同口径**：多排除 B，并把 B 的引用并进 `named`。
    #   ⚠ B 不存在时是 no-op（**不假设它一定在**）。
    _b = MEM / "MEMORY-INDEX-B.md"
    files = [p for p in files if p.name != "MEMORY-INDEX-B.md"]
    named = set(re.findall(r"\(([^()]+\.md)\)", txt))
    if _b.exists():
        named |= set(re.findall(r"\(([^()]+\.md)\)",
                                _b.read_text(encoding="utf-8", errors="replace")))
    actual_missing = len([p for p in files if p.name not in named])
    if int(m.group(1)) == actual_missing and int(m.group(2)) == len(files):
        return None
    return {"declared_missing": int(m.group(1)), "actual_missing": actual_missing,
            "declared_total": int(m.group(2)), "actual_total": len(files)}


def main() -> int:
    facts = _facts()
    mismatches, edits, checked = _scan(facts)

    # ★ 5) 记忆索引新鲜度（独立检查 —— 不并入 `_scan` 的「文档声明 vs 事实源」模型）
    stale = _memory_index_stale()
    if stale and "--fix" in sys.argv:
        print("🔧 记忆索引过期 ⇒ 跑 `gen_memory_index.py`（**别手改**：该脚本每次重算并回写）")
        subprocess.run([sys.executable, "-X", "utf8",
                        str(ROOT / "scripts" / "gen_memory_index.py")],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        stale = _memory_index_stale()          # 自证：跑完必须收敛
    if stale:
        print(f"\n⚠ 记忆索引**过期**: MEMORY.md 声明「另有 {stale['declared_missing']} 个 / "
              f"共 {stale['declared_total']} 个」，实际「未点名 {stale['actual_missing']} / "
              f"共 {stale['actual_total']}」")
        print("  ⇒ 修法：`python scripts/gen_memory_index.py`（该脚本重算并回写那一行）")
        if "--strict" in sys.argv:
            return 1

    if "--fix" in sys.argv and mismatches:
        print("=" * 74)
        print(f"🔧 --fix：按事实源回填 {len(mismatches)} 处声明")
        print("=" * 74)
        n = _apply(edits)
        # ★ 自证：改完**再扫一遍**，必须为 0（否则本功能自己就是坏的）
        re_m, re_e, _ = _scan(facts)
        print(f"  [自证] 回填 {n} 处后复扫 → 剩余不一致 **{len(re_m)}**"
              f"{' ✅' if not re_m else ' ❌ 未收敛'}")
        if re_m:
            for m in re_m:
                print(f"    · {m['file']}:{m['line']} 仍 {m['claimed']} != {m['actual']}")
            return 1
        print("  ⇒ 请把改动纳入本次提交（数字已与事实源对齐）。")
        return 0

    if "--json" in sys.argv:
        print(json.dumps({"facts": facts, "mismatches": mismatches},
                         ensure_ascii=False, indent=1))
        return 1 if (mismatches and "--strict" in sys.argv) else 0

    print("=" * 74)
    print("📐 文档数字 ↔ 事实源 一致性检查")
    print("=" * 74)
    print("【事实源】")
    for k, v in facts.items():
        print(f"  {k:<16} = {v['value']:<6}  ← {v['src']}")
    print()
    print(f"【声明点】共检查 {checked} 处显式声明")
    if mismatches:
        # ⚠ ASCII 标记行：供 .githooks/pre-commit（纯 ASCII shell 脚本）grep。
        #   钩子里不能写中文 —— 同 .bat 的教训（编码会破坏解析）。
        print("DOC_MISMATCH_FOUND")
        print(f"⚠ 发现 {len(mismatches)} 处不一致:")
        for m in mismatches:
            print(f"  · {m['file']}:{m['line']}  声称 {m['key']}={m['claimed']}"
                  f"  实际 = {m['actual']}")
        print("\n⇒ **可执行修法**：`python scripts/doc_consistency_check.py --fix`"
              "（按事实源回填，**只改数字、不动装饰符**，改完自证）。")
        print("   09-19 起：本守卫的事实源会随「写记忆 / 加测试 / agent 干活」持续移动 ——")
        print("   别手改，跑 `--fix`。")
    elif checked == 0:
        # ⚠ 准则 10「没跑 ≠ 通过」：声明点 = 0 ⇒ 本尺**一处也没量到**。
        #   2026-11-04 实测：`docs/lessons-taxonomy.md` 已把条数改成「现算，⛔ 不写死」
        #   ⇒ 上面四条 CLAIMS 正则在盘上 0 命中，而旧版照样打「✅ 全部一致」。
        #   ⛔ 只改**这一行的措辞**，⛔ 不动 rc：本脚本挂在 `.githooks/pre-commit:410`，
        #   返回非 0 会挡住所有人的提交（那是把「我的尺子没量到」记到别人账上）。
        print("⚠ 判不了：0 处显式声明 —— ⛔ 不是「全部一致」（本尺今天没有量到任何东西）")
        print("   ⇒ CLAIMS 的正则与盘上文档措辞已脱节（taxonomy 已改「条数现算」）；"
              "修法 = 更新正则或退役本尺，⛔ 别把这行读成绿。")
    else:
        print(f"✅ 全部一致（{checked} 处声明点逐条对账）")
    return 1 if (mismatches and "--strict" in sys.argv) else 0


if __name__ == "__main__":
    sys.exit(main())
