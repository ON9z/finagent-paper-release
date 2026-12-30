# -*- coding: utf-8 -*-
"""教训闸门 —— 把 `work-style-*.md` 记忆压缩成一页**检查清单**，供 SessionStart 注入。

存在理由（2026-09-18，用户要求「建成机制，且不影响运行效率」）:
  本会话（09-17→09-18）我在 itick 上连犯 **9 个错**，加上其他任务的错共 **13+ 个**，
  每一条都已写成记忆 —— 但记忆总库有 **312 条**，`MEMORY.md` 索引 312 行，
  **我不可能每次会话读完，也就不会在犯错前想起它们。**

  ⇒ 本脚本只挑 `work-style-*.md`（**行为准则类**，非项目事实），
     抽 `description`（一行）按**触发场景**分组打印。
  ⇒ 设计目标: **< 0.3 秒、纯读、零网络、零副作用** —— 挂 SessionStart 不影响任何效率。

用法:
    python scripts/lessons_gate.py            # 打印检查清单
    python scripts/lessons_gate.py --json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MEM_DIR = Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory"

# 按「我通常在什么场景下会犯」分组 —— 组名是**触发场景**，不是主题。
# 匹配用**关键词**（不动 18 个记忆文件的 frontmatter，改一处即可）。
GROUPS = [
    ("📣 说出口之前 —— 结论强度", (
        "计数", "实测", "验证", "来源", "断言", "声明", "报\"0\"", "报0",
        "翻转", "口径", "样本量", "库COUNT", "设计值")),
    ("🔍 看数据之前 —— 证据来源", (
        "日志", "库", "判活", "引用", "任务", "分身", "grep", "不存在",
        "看数据", "结果量")),
    ("🔧 改代码之前 —— 作用域/静默/测试", (
        "测试", "缺陷", "作用域", "静默", "覆盖率", "掩盖", "改绿")),
    ("📋 动手之前 —— 流程/广度", (
        "全局开关", "挂起", "穷举", "判死", "设计", "广度", "TaskList",
        "基线", "对账", "自愈", "三次位置")),
]


def _parse(p: Path) -> dict | None:
    """取 name / description / 一个显式 `[标签]`（写在 description 开头）。"""
    try:
        txt = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"^name:\s*(.+)$", txt, re.M)
    d = re.search(r"^description:\s*(.+)$", txt, re.M)
    if not d:
        return None
    desc = d.group(1).strip().strip('"').strip("'")
    tag = ""
    tm = re.match(r"^\[(.+?)\]\s*(.*)$", desc)
    if tm:
        tag, desc = f"[{tm.group(1)}]", tm.group(2)
    return {"name": (m.group(1).strip() if m else p.stem),
            "desc": desc, "tag": tag, "file": p.name}


def _r_rules(lines: list[str]) -> tuple[list[tuple[str, str]], bool]:
    """从 task-board 的**行列表**抽 R 规则 → (规则表, 是否退回了全文件扫描)。

    事实源 = `## 使用规则` 章节（R1-R13 的定义处）。判别式是**章节**不是围栏 ——
    详见 `main()` 里的长注释（两个相关代码块**都在围栏内**，围栏不是判别式）。

    ⚠ 抽成独立函数（09-19）**就是为了能被测试直接喂已知坏样本** ——
    原实现写死在 main() 里，只能靠肉眼数输出，等于无法自证
    （见记忆 `work-style-guard-must-fail-on-known-bad`）。
    """
    def _scan(lo: int, hi: int) -> list[tuple[str, str]]:
        """扫 [lo,hi) 抽 R 规则; **同号只留首次**（规则表是集合, 后出现的同号行是引用）。"""
        out, seen = [], set()
        for line in lines[lo:hi]:
            # ⚠ 09-18 第 2 修（**机制自伤**，实测抓到）：
            #   原写 `(.{0,60})` —— 为「省长度」把每条规则**截断到 60 字**。
            #   实测 R10 被砍成 `...（禁 \`git stash\` / \`GIT`（原文还有
            #   `_INDEX_FILE\` 伪隔离）`）⇒ **注入给我的是半句话**。
            #   这是典型的**类型 9 机制自伤**：我建这个钩子的**全部目的**就是
            #   「让 R 规则日常可见」，而我为了输出短又把它切掉了 —— **目标被手段吃掉**。
            #   判据：规则全文 ≤ 80 字，13 条共 ≈ 900 字 ⇒ **没有截断的必要**。
            #   ⇒ 改为取整行（末条已去掉 `**` 装饰符）。
            m = re.match(r"^(R\d+)\s+(\S.*)$", line)
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            out.append((m.group(1), m.group(2).replace("**", "").strip()))
        return out

    h = next((i for i, l in enumerate(lines) if l.strip().startswith("## 使用规则")), None)
    if h is not None:
        e = next((i for i in range(h + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        got = _scan(h + 1, e)
        if got:
            return got, False
    return _scan(0, len(lines)), True


def main() -> int:
    if not MEM_DIR.exists():
        print(f"⚠ 记忆目录不存在: {MEM_DIR}")
        return 0
    items = [x for x in (_parse(p) for p in sorted(MEM_DIR.glob("work-style-*.md"))) if x]

    if "--json" in sys.argv:
        print(json.dumps(items, ensure_ascii=False, indent=1))
        return 0

    print("=" * 78)
    print(f"🧭 教训闸门 —— {len(items)} 条行为准则（`work-style-*.md`；**动手前扫一眼**）")
    print("=" * 78)

    used = set()
    for title, tags in GROUPS:
        # 关键词匹配 description（不动 18 个记忆文件的 frontmatter）
        hit = [x for x in items
               if any(t in x["desc"] for t in tags) and x["name"] not in used]
        if not hit:
            continue
        used.update(x["name"] for x in hit)
        print(f"\n{title}")
        for x in hit:
            print(f"  • {x['desc']}")
    rest = [x for x in items if x["name"] not in used]
    if rest:
        print("\n📎 其他")
        for x in rest:
            print(f"  • {x['desc']}")

    # ── 项目事实记忆（finagent-*）：**只列分类计数**，不列内容 ──
    # 用户 09-18 指出：294 条 `finagent-*` 项目事实之前**不被任何钩子加载**
    # ⇒ 我知道「有记忆」但不会去查。这里给出**可检索的地图**（名字 + 计数），
    #    内容按需用 `mcp__agentmemory__memory_recall` 或直接 Read 查。
    proj = [x for x in (_parse(p) for p in sorted(MEM_DIR.glob("finagent-*.md"))) if x]
    if proj:
        import collections
        cats = collections.Counter()
        for x in proj:
            n = x["name"]
            if "factor" in n or "alpha" in n:
                cats["因子/alpha"] += 1
            elif "data" in n or "source" in n or "qfq" in n or "tushare" in n or "itick" in n:
                cats["数据源/存储"] += 1
            elif "cost" in n or "execution" in n or "trade" in n or "ipo" in n:
                cats["执行/成本"] += 1
            elif "replay" in n or "attribution" in n or "reflection" in n:
                cats["复盘/归因"] += 1
            elif "regime" in n or "constraint" in n or "allocation" in n:
                cats["regime/配置"] += 1
            else:
                cats["其他"] += 1
        print(f"\n📚 项目事实记忆（`finagent-*`）: **{len(proj)} 条**"
              f" —— 钩子**不加载内容**，按需用 `memory_recall` 查")
        print("   " + " · ".join(f"{k} {v}" for k, v in cats.most_common()))
        print("   ⚠ 不是「不重要」，是**太长**；本会话多次因没查而误判（如 total_mv 停更）")

    # ── R 规则（task-board）—— ⚠ 09-18 补 ──
    # 用户指出：`lessons_gate` 原来**只读 work-style-*.md, 不读 task-board**
    # ⇒ **R1-R12 全部未被注入**（日常不可见，除非主动 Read）
    # ⇒ 而 R11（git 写操作隔离）与 R12（记时刻）**就是因为看不到而各出过一次事故/遗漏**。
    # 修法：直接从 task-board 抽 `^R\d+ ` 行 —— 一劳永逸，无需把 12 条转成记忆。
    tb = Path(__file__).resolve().parent.parent / "docs" / "task-board.md"
    if tb.exists():
        # ⚠ 09-19 修（**注入侧比事实源多**，与 work-style-silent-drop-confident-total 同族、方向相反）：
        #   原实现**逐行**扫 `^R\d+ `、**不看章节** ⇒ 把 `docs/task-board.md:1231-1237`
        #   那个「写作 vs 实际」**对照表**里的 4 行也当成 R 规则注入了进来。
        #   实测（09-19 12:4x，`scripts/_selfproof_mech_fixes.py` 可复跑）：
        #   注入 **17 条**，而事实源（`## 使用规则（硬）` 章节的 R1-R13）**只有 13 条**；
        #   多出的是 1233/1234/1235/1236，其中 1234 字面写着「**这条已被删除**」
        #   ⇒ 我注入给自己一份**比权威源更长、且含已废止条目**的「行为准则」。
        #   这正是本脚本**存在理由**的反面：目的本是「让 R 规则日常可见」，却又混进了 4 条不是规则的东西。
        #
        # ★ 判别式是**章节**，不是围栏 —— 这一点我第一版修错了，记录下来：
        #   第一版改「跳过围栏内所有行」，实测 **13 条全丢**（注入 0 条）。
        #   原因：**R1-R13 本身就在围栏里**（L16 开围栏，`## 使用规则（硬）` 整段是代码块）；
        #   而 1231-1237 的对照表**也在围栏里**。两个块都带围栏 ⇒ **围栏根本不是判别式**。
        #   真正的判别式是「**在哪个章节**」：使用规则章节 = 事实源，其余 = 引用/示例。
        #   （教训：用一个**恰好采样到的**特征当判别式，是本院最高发的错。
        #     第一版若没自证就交付，会把「注入 17 条」换成「注入 0 条」——同样是错的。）
        #
        # 修法（遵守 work-style-tier-not-delete「削减默认手段是分层不是移除」）：
        #   **不删 task-board 正文**（对照表有历史价值），只让**解析器**按章节取事实源。
        lines = tb.read_text(encoding="utf-8", errors="replace").splitlines()

        rules, _fell_back = _r_rules(lines)
        if _fell_back:
            # fail-loud（同 check_pending 铁律）：章节改名 ⇒ 主口径抽不到东西。
            # 退回全文件扫描**并响亮报警**，绝不静默给 0 条
            #（「少给规则」比「多给引用」更危险: 前者会让我以为规则已注入)。
            print("\n⚠⚠ docs/task-board.md 找不到 `## 使用规则` 章节（或其中无 R 规则）"
                  "—— 标题可能被改名。已退回**全文件**扫描（可能混入引用行），请修标题。")
        if rules:
            print("\n" + "=" * 78)
            print(f"📏 任务看板 R 规则 —— **{len(rules)} 条**（docs/task-board.md；**原来完全未注入**）")
            print("=" * 78)
            for rid, txt in rules:
                print(f"  {rid:<4} {txt}")

    # ── 错误类型索引 + 自检卡（与 `docs/lessons-taxonomy.md` **逐条对齐**）——
    # 演化：7 问 → 9 问（用户指出缺类型 6/9）→ **11 问（用户再追问，补类型 0 任务管理与 10 判断力倒置）**。
    # 「机制自伤」正是刚发生过的（`backlog_status.py` 首版漏 45 项）。
    print("\n" + "=" * 78)
    print("🧪 动手前自检卡 —— **13 问全部保留，分两层**（对应 `docs/lessons-taxonomy.md`）")
    print("=" * 78)
    # ★ 09-19 修：原为硬编码「19 条」，实际已 28 条（**类型 5/11 的活标本**——
    #   写在代码里的数随记忆增长而失真，而没人会回来改）。改为与
    #   `doc_consistency_check.py` **同源**：数 memory 目录里的 `work-style-*.md`。
    try:
        from pathlib import Path as _P
        _n_ws = len(list((_P.home() / ".claude" / "projects").glob("*/memory/work-style-*.md")))
    except Exception:
        _n_ws = 0
    print("【核心 · 每次必读】—— 覆盖收割器频次 top5 + 代码/阅读")
    for line in (
        "□ 0 任务管理  : 剩余项列了吗？判据(命令+期望输出)写了吗？按 影响×阻塞 排了吗？",
        "□ 2 会话遗漏  : 他有几问？我答了几问？不等 ⇒ 先跑 scripts/checklist_gate.py",
        "□ 3 阅读遗漏  : 报「缺陷」前查过 **注释 / 配置 / 设计文档 / 记忆库** **四**处吗？",
        "              ⚠ 09-19 从三处扩为四处：我宣布「ETF 只有 baostock 一条路」，而记忆里明载四条（代价一整天）",
        "□ 5 乱下论断  : 这个数是 SQL/实测来的，还是**乘出来的**？（无来源的数不许说出口）",
        "□ 6 缺陷没发现: 新链路只验「没报错」？**验产出了吗**（库对账 新增+到源头+失败）？",
        "□ 7 代码错误  : 改过代码/测试吗？⇒ 全量测试 + 先问「**测试错还是生产错**」",
        "□ 10 判断力倒置: 「果断」用在**行动**(可逆+<5min⇒直接做)、「保守」用在**结论**(没验证不说)——**倒置了吗**？",
    ):
        print("  " + line)
    print("\n【按需 · 命中场景才读】（**仍可打钩**，只是不占每次阅读预算）")
    for line in (
        f"□ 1 批评教训  : 我违反上面 {_n_ws} 条里的哪一条？",
        "□ 4 多任务遗漏: 新发现先 grep 总账了吗（命中=合并非新增）？挂起项扫了吗？",
        "□ 8 未用并行  : 能拆 ≥2 片吗？⇒ 派子智能体；要说「已验证」⇒ 派**独立复核**",
        "□ 9 机制自伤  : 我建的机制**本身被测试过吗**？输出与权威源对账过吗？",
        "□ 11 记忆混乱 : 这个数附**时刻 + 对象**了吗？不同时点/不同对象的值不能当同一个",
        "□ 12 投入不足 : 我**查**过外部吗？**绕**过第二条路吗？≥2 **维**吗？找过**反**例吗？",
    ):
        print("  " + line)
    print("  ＋ 提前终止 : 消息含「等/等等/还有/另外」⇒ **读到底**，不是停止信号（类型 0 深化）")
    print("\n📖 全表: `docs/lessons-taxonomy.md`（**13 类** · 每类含实例/可检测特征/动作）")
    print("   ⚖️ 权衡: 卡片长度 L 与「被读概率」P 反相关, 目标是 **max(L×P)** 不是覆盖全。")
    print("      ⚠ 我曾把「治长度」做成「删内容」（类型 1 一度掉队）—— 正确解法是**分层, 不是删除**。")
    print("     按时间线: `docs/session-lessons-20260918.md`")
    print(f"\n⛔ 上面 {_n_ws} 条不是「建议」—— 本会话违反它们 **13+ 次**，每次都由用户发现。")
    print("   最贵的三条：① 结论强度 = 证据强度  ② 结果量问库不问日志  ③ 「已验证」= 有测试")
    return 0


if __name__ == "__main__":
    sys.exit(main())
