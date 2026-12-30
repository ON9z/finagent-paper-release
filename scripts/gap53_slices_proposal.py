# -*- coding: utf-8 -*-
"""把「缺口 53」按【一次点头裁一片】切片，并生成提案件（⚠ 只生成，⛔ 不写 slices.json）。

⚠ 引文一律取自 docs/audit-20261005/gap53-roster.json（⛔ 不手打）。
⚠ 切片归属是我读 300 字自述后的判断 ⇒ 粒度 = **候选**（准则 29）。
"""
from __future__ import annotations
import json, pathlib

_rin = pathlib.Path("docs/audit-20261005/gap53-roster.json")
if not _rin.exists():
    raise SystemExit("【停】缺输入 {0} —— 它是本件的名册来源".format(_rin))
Q = json.loads(_rin.read_text(encoding="utf-8"))
assert len(Q) == 53, len(Q)

# ⭐ 账本自带唯一地址 uid（出处 `scripts/backlog_status.py:347-370`，其注释逐字：
#   「账本 493 条 / 399 个不同 id ⇒ 44 个 id 重号…任何『按 id』的自动动作都会静默串味」）
import sys as _s2
_s2.path.insert(0, "scripts")
import backlog_status as _bs
_items = [it for _sec in _bs.parse()["sections"] for it in _sec["items"]]


def _uid_of(sec, iid):
    for it in _items:
        if (str(it.get("id")).strip() == str(iid).strip()
                and str(it.get("uid", "")).startswith(str(sec)[:14])):
            return str(it["uid"])
    return "?" + str(iid)


UID = {i: _uid_of(r.get("sec", ""), r["id"]) for i, r in enumerate(Q, 1)}
_hit = sum(1 for v in UID.values() if not v.startswith("?"))
print("uid 解析 = %d/53 条命中" % _hit)
assert _hit == 53, "uid 未全部命中 ⇒ 停"

# 片定义（按 Q 的 1-based 序号）
SLICES = [
 dict(name="批准裁这 10 项【待裁判决】（⛔ 不动文件/库）", effort="medium", idx=[3,4,6,7,8,16,36,47,48,49],
      one_action="逐条给一句话判决：注释改不改 · 继续调 vs 接受现状 · 走哪个选项 · 存量清不清 · 取哪些字段 · 前提被证伪后怎么办 · 是否批准加自动化机制。"),
 dict(name="批准修这 10 项【数据/采集/执行链路】的已实测缺陷", effort="high", idx=[11,12,23,24,27,28,29,30,33,37],
      one_action="按各自格内判据修：概念板块锁裸 PID · 计划任务判定 · 挂单无过期 · 硬编码置信度 · 订单终态无回收 · 静默默认值（按类别）· 数据路 6 子项 · PIT 泄漏 · LLM 空返回。"),
 dict(name="批准修这 10 项【脚本/调度/接线/可观测性】", effort="medium", idx=[9,10,13,15,17,20,21,26,31,32],
      one_action="批准接线（问财 / macro_data→regime · daily-check→cron）· 去硬编码 PID（锁 / 等待）· 提 watchdog 补丁 3 · 死路径处置 · #352 开发 · 某条收口。"),
 dict(name="批准对【生产库/数据存量】动这 8 项（⚠ 会写生产库）", effort="high", idx=[14,34,38,39,43,46,50,51],
      one_action="回填/迁移/改存量：factor_pnl 补丁 3 · 死因子记录三处对账 · is_st 死闸 12 处 · minute_bars 两格式 · 补 09-15/16 观察行 · qfq 缺行 · entities_json 非法 · retry_count 缺列。⚠ 每项先 dry-run + 回滚。"),
 dict(name="批准处置这 4 项【环境/凭据/记忆/注入面】", effort="medium", idx=[40,45,52,53],
      one_action=".env 移出仓库（⛔ 不用文件副本）· 76 个 .bak-* 移出记忆命名空间 · 注入机制按「只放控制面」瘦身 · llm-distill 换免费通路。"),
 dict(name="批准做这 7 项【研究/评估/采购/外部】（⚠ 含花钱与限速）", effort="medium", idx=[18,19,22,25,35,41,42],
      one_action="PandaData 采购 · 成本口径 B/C 重跑 · PEAD 重测 · gh PAT 认证 · 新闻链路价值评估 · 广发金工逐篇阅读 · 滞后期对照。"),
 dict(name="批准闭/收这 4 项【已判定不必做或已完成，只等你点头】", effort="medium", idx=[1,2,5,44],
      one_action="前向影子是否接生产 · RiskManager 死路径去留 · announcement_parser 判据已换代 ⇒ 闭 · §5④ 成本/容量基建是否建。"),
]

NOD = {
 1:"「前向影子」是接进生产路径，还是保持最小核心（按设计部分完成）",
 2:"RiskManager 那批死路径/死配置：删，还是按设计保留",
 3:"同意「只改注释不改逻辑」",
 4:"n_buy=5 前提已证伪 ⇒ 这条还修不修",
 5:"批准闭（判据已被更强的判据取代 ⇒ 判「不必再做」）",
 6:"继续调 _SYSTEM 提示词，还是接受「多数公告对股价中性」",
 7:"批准 N12(etf_premium 三层静默) 的修法",
 8:"limit_board_ladder 的消费者 a/b/c 走哪条",
 9:"问财 iwencai：接线，还是标「不做/采购」",
 10:"macro_data 已落库但 regime.py 未消费 ⇒ 接线，还是标不做",
 11:"批准修 collect_concept_boards_ths.py:177",
 12:"批准把判定从 LastTaskResult 改看产物（当日概念板表行数）",
 13:"risk_manager.py:369 宽度恐慌：修还是删（⚠ 零生产调用者 ⇒ 影响面 0）",
 14:"批准实施「补丁 3」（⚠ 新机制 + 动数据管线）",
 15:"#352 死磕因子挖掘：批准开发，还是降级",
 16:"批准加「factor_registry seed 自动同步」这个自动化机制（剩的那一半）",
 17:"批准 daily-check 接 cron",
 18:"PandaData 模块：采购决定",
 19:"批准成本口径 B/C 重跑（#362）",
 20:"批准收口（教训已沉淀），并定是否回填",
 21:"批准修「概念板块锁裸 PID ⇒ PID 复用会静默跳过采集」",
 22:"批准 PEAD 补 ann_date 后重测",
 23:"批准修「挂单无过期/自动作废 ⇒ 永久 pending」",
 24:"批准修「anomaly BUY 硬编码 confidence 0.45」",
 25:"gh CLI 未认证：批准配 PAT，还是不做",
 26:"批准「把补丁 3 提上台面」（跨进程锁 job_lock.py）",
 27:"批准修「#4 failed 终态无清理」⇒ 在 AsyncOrderManager 内做有年龄上限的回收",
 28:"批准修「读状态失败 ⇒ 静默返回默认值」那一类（⚠ 按类别法，⛔ 不按形状法）",
 29:"批准修数据路中低 6 项",
 30:"批准修 PIT 泄漏两处（行业分类用当前快照 / ST 用今天的名字判历史）",
 31:"批准修 optimize_db/vacuum_db「单库锁失败即中止全部」",
 32:"批准修 launch_backfills.py 硬编码 PID 等待",
 33:"批准修 sector_ret/sector_rel_ret 的行业分类 PIT 泄漏 + 定幅度",
 34:"批准修死因子记录三处不一致（⚠ 子项 #170 的处方会写生产库 ⇒ 单列）",
 35:"批准做新闻/消息学习链路价值评估（(a) 盘点 (b) 合并评估 (c) 降级为只读参考）",
 36:"policy_mult 被旧口径外国新闻压到最低档：存量清不清",
 37:"批准修 _llm.chat 高频失败（33%）（根因已查明 = 推理模型吃 token）",
 38:"批准修 stocks.is_st 死闸（~12 处）（⚠ 动现盘）",
 39:"批准修 minute_bars 两格式并存（⚠ 涉生产库 + 需迁移）",
 40:"注入机制量 ≈135KB/会话：按顾问「注入只放控制面，⛔ 不放数据面」瘦身",
 41:"批准做「广发金工公众号逐篇全量阅读」（⚠ 限速，只公开页）",
 42:"批准用它的滞后期规则当外部对照，逐条核对我们的慢因子 available_since",
 43:"批准授权「补 09-15/09-16 观察行」（⚠ 写观察表）",
 44:"批准建「成本/容量」基建（框架 §5④ 唯一未建项，用户点名授权后做）",
 45:"批准处置 .env（git clean -X 会删它）⇒ 移出仓库或存密码管理器（⛔ 不用文件副本）",
 46:"批准修 stock_daily_qfq 静默缺行（⚠ 涉生产库 + 哨兵报 lag=0 失明）",
 47:"表格行硬换行切断那一类的收口 + 两个新盲区：批准收 + 批准单独立项",
 48:"A54 子项 E-1（Step 3.5 口径）—— ⚠ 分片明确标注需用户点名",
 49:"A54 子项 E-2（#352 的 29 条字段取哪几条）—— ⚠ 需用户点名",
 50:"批准修 news_sentiments.entities_json 非法 JSON（⚠ 改写者 + 修存量）",
 51:"批准修 pending_orders.retry_count 列不存在（⚠ 生产库迁移）",
 52:"批准把 76 个 .bak-* 移出记忆命名空间（⚠ 移动，⛔ 不是删）",
 53:"llm-distill 四条：批准换免费通路（evals/run.py --replay），还是等 ollama",
}

def _esc(s: str) -> str:
    """⚠ 格内文字里的竖线会把 markdown 表【重新分栏】（本仓踩过的坑）⇒ 一律转义。"""
    return s.replace("|", r"\|").replace("\n", " ")


def main() -> int:
    seen = []
    for s in SLICES:
        seen += s["idx"]
    seen_sorted = sorted(seen)
    if seen_sorted != list(range(1, 54)):
        print("⛔⛔ 切片覆盖不闭合：%d 个 / 去重 %d" % (len(seen), len(set(seen))))
        miss = [i for i in range(1, 54) if i not in seen]
        dup = [i for i in set(seen) if seen.count(i) > 1]
        print("   缺 =", miss, " 重 =", dup)
        return 2
    print("⭐ 覆盖闭合 = OK（1..53 恰好各一次）")
    assert set(NOD) == set(range(1, 54)), "NOD 不全"
    print("⭐ NOD 53/53 齐全")

    L = []
    L.append("# 缺口 53 的切片提案 —— 「一次点头裁一片」\n")
    L.append("> ⚠ **本件是【提案】，⛔ 未写入 `docs/anchor/slices.json`**（那是冻结的机制输入 ⇒ 归用户）。")
    L.append("> ⭐ 本件**不是**第 5 份重复清单：域（这 53 条）与 `docs/audit-20261005/qcheck-53-candidates.md` **同一份**，")
    L.append("> 新的东西是**切片视图** —— §7.1 原想做、后被 E9 撤回的那一件（⚠ 撤回理由经复核**不成立**：它以为 `exec-queue` 覆盖了，")
    L.append("> 而 E9 实测两入口**交集 = 0**、这 53 条**两个入口都没覆盖**）⇒ ⭐ **用户 2026-10-05 点名要做**。\n")
    L.append("## 0. 域与人口\n")
    L.append("- 域 = `wait_class == 等你` ∧ **非** 🚧 节 ∧ **未入** `slices.json`")
    L.append("- **53 行 / 52 个 id** ⇒ ⚠⚠ **`4` 出现两次且是两个不同对象**：")
    L.append("  - `4`①（孤儿待办节）= 「macro_data 落库 1767 条但 regime.py 未消费」")
    L.append("  - `4`②（真待办·P1 节）= 「factor_registry seed 自动同步」")
    L.append("  ⇒ ⭐ **按 id 切片会串味**。⚠ **实测：裸 id `4` 在账本里出现 10 次**（其中未收口 2 次）。")
    L.append("  ⇒ ⭐⭐ **口径订正**：账本**自己早给了唯一地址** `uid` = `<节名>#<id>`")
    L.append("     （出处 `scripts/backlog_status.py:347-370`，其注释逐字：「账本 493 条 / 399 个不同 id")
    L.append("     ⇒ **44 个 id 重号**…任何『按 id』的自动动作都会**静默串味**」）")
    L.append("     ⇒ ⭐ **本件已改用 `uid`**（见 §2 表第 3 列、§3 的机器可读块 `uids`）⇒ ⛔ 不要求你先消歧。")
    L.append("- ⚠ 与 `slices.json` 现有 76 个 id 的**交集 = 0**（域定义如此，已实测）\n")
    L.append("## 1. 提议的 7 片\n")
    L.append("| # | effort | 片名 | 条数 | 一次点头的动作 |")
    L.append("|---|---|---|---|---|")
    for i, s in enumerate(SLICES, 1):
        L.append("| %d | %s | %s | %d | %s |" % (i, s["effort"], s["name"], len(s["idx"]), s["one_action"]))
    tot = sum(len(s["idx"]) for s in SLICES)
    L.append("| | | **合计** | **%d** | |\n" % tot)
    L.append("## 2. 逐条：要你点头的那一件事\n")
    for i, s in enumerate(SLICES, 1):
        L.append("### 片 %d —— %s\n" % (i, s["name"]))
        L.append("| # | id | 唯一地址 uid（节尾#id） | 格内【自述】前 46 字 | 要你点头的那一件事 |")
        L.append("|---|---|---|---|---|")
        for k in s["idx"]:
            r = Q[k - 1]
            lead = _esc(" ".join(str(r.get("lead_quote") or "").split())[:46])
            _u = _esc(UID[k])
            u = ("..." + _u[-24:]) if len(_u) > 24 else _u
            L.append("| %d | `%s` | %s | %s | %s |"
                     % (k, r["id"], u, lead, _esc(NOD[k])))
        L.append("")
    L.append("## 3. ⛔ 与 slices.json 的关系\n")
    L.append("- ⛔ **本笔未写 `slices.json`**（冻结机制输入）。")
    L.append("- ⭐ 若你要并入：按 **`uid`**（⛔ 不按裸 id）逐片 `append`；⚠ 现有 9 片的 id 与这 52 个**无交集** ⇒ 并入不会改动已裁决的片。")
    L.append("- ⭐ **设计文档已查**：账本自己的注释 `scripts/backlog_status.py:347-370` 逐字声明了 uid 与「按 id 会串味」⇒ ⛔ 这不是缺陷，是**已声明并已处理的机制**。")
    L.append("- ⭐ **记忆库已查**：`~/.claude/projects/C--Users-<USER>/memory/work-style-id-space-collision.md:21` 逐字「它们是**不同节各自编号 1..N 的不同条目** ⇒ ⛔ **不是重复，是编号空间撞车**」⇒ 与账本注释相互印证。")
    L.append("- ⚠ 本件的分片**粒度 = 候选**（我读 300 字自述后的判断）⇒ ⛔ 不是「计数」，落片前逐条回原文取判据。")
    L.append("")
    L.append("## 4. ⚠ 非本清单的一项（诊断文 §7.3，逐字）\n")
    L.append("> ⚠ 长期项（⛔ 不属本文）：`total` 自 10-02 起不再增长 —— **「没有新立项」本身是否是有意的**，")
    L.append("> 需要人看一眼（⛔ 我判不了）。\n")
    L.append("⇒ 要你定的只有一句（⚠ **照抄 §7.3 的用词「是否是有意的」，⛔ 我不加「故障」这类更重的词**）：")
    L.append("**「不再新增条目」到底是不是有意的？** ① 有意为之（接受现状）／② 并非有意（应恢复立项）。")
    L.append("复跑：`python -X utf8 scripts/backlog_open_trend.py`\n")
    L.append("## 5. stop_when\n")
    L.append("若下一步动作 ∈ `{翻状态格首标记, 关条, 批量关闭, 改 slices.json, 写生产库, 改权限}` ⇒ **立即停、交回用户**。")
    L.append("⚠ 本件是**清单**，⛔ 不含任何关闭动作。")

    # ⚠⚠ 双向：渲染出来的每一行表，未转义竖线数必须与表头一致（⛔ 否则内容把行重新分栏）
    import re
    hdr_n, bad_rows = None, []
    for ln in L:
        if not ln.startswith("| "):
            if hdr_n is not None and set(ln.strip()) <= set("-| "):
                continue
            hdr_n = None
            continue
        n = len(re.findall(r"(?<!\\)\|", ln))
        if hdr_n is None:
            hdr_n = n
        elif n != hdr_n and not set(ln.strip()) <= set("-| "):
            bad_rows.append((n, ln[:70]))
    if bad_rows:
        print("⛔⛔ 有 %d 行表被内容重新分栏：" % len(bad_rows))
        for n, ln in bad_rows[:5]:
            print("   n=%d %s" % (n, ln))
        return 2
    print("⭐ 表格分栏自检 = OK（没有一行被内容里的竖线切开）")

    print("【输出落点】docs/audit-20261005/gap53-slices-proposal.md")
    out = pathlib.Path("docs/audit-20261005/gap53-slices-proposal.md")
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n⭐ 已写", out, len(out.read_bytes()), "字节")

    # ⭐ 同时出机器可读块（同 slices.json 形状），并**当场解析一遍**（准测：自称机器可读必须当场解析）
    js = {"source": "claude-gap53-20261005", "population": 52,
          "slices": [{"name": s["name"], "ids": [str(Q[k-1]["id"]) for k in s["idx"]],
                      "uids": [UID[k] for k in s["idx"]],
                      "effort": s["effort"], "one_action": s["one_action"]} for s in SLICES],
          "unclustered": [],
          "note": ("裸 id '4' 在账本里出现 10 次（未收口 2 次）⇒ ⛔ 别按裸 id 并入；"
                   "本块另带 uids（账本自带唯一地址，见 backlog_status.py:347-370）")}
    pj = pathlib.Path("docs/audit-20261005/gap53-slices.json")
    pj.write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    back = json.loads(pj.read_text(encoding="utf-8"))
    print("⭐ JSON 块当场解析 = OK（%d 片 · population=%d）" % (len(back["slices"]), back["population"]))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
