# -*- coding: utf-8 -*-
"""只读：把 AUDIT-S*.json 里 action=keep 的条目按 why 给出的理由分类。
quote 一律程序截取（anchor 必须逐字出现在 why 中，否则报错退出）。
"""
import json, os, sys, collections

# ⚠ 2026-09-28：原来是两条硬编码绝对路径 ⇒ 换成【按本文件位置算】
#   （⭐ 搬进 scripts/ 的原因：`keepclass.json` 在库里，而生成器在库外 ⇒ 分类不可复现）
_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
BASE = str(_ROOT / "docs" / "audit-staleness-20260925")
OUT = str(_ROOT / "logs" / "tmp")

# (shard, rec_idx) -> (reason_type, anchor_in_why, declares_no_action)
M = {
 # ---- NEEDS_USER ----
 ("S1",6):  ("NEEDS_USER", "用户的加/不加决定", False),
 ("S1",10): ("NEEDS_USER", "用户选方案 + diff + 测试", False),
 ("S1",13): ("NEEDS_USER", "D12 已给三选一的可验判据", False),
 ("S2",1):  ("NEEDS_USER", "四条待裁项全部仍然开", False),
 ("S2",5):  ("NEEDS_USER", "都需用户挑", False),
 ("S2",7):  ("NEEDS_USER", "仍等用户", False),
 ("S2",15): ("NEEDS_USER", "两个修法都需用户点名", False),
 ("S3",1):  ("NEEDS_USER", "自声明继续跟踪 ⇒ 不许 close", False),
 ("S3",7):  ("NEEDS_USER", "是否挂 #11 仍未点名", False),
 ("S3",18): ("NEEDS_USER", "剩余问题纯属用户裁决", False),
 ("S3",19): ("NEEDS_USER", "触发条件是用户点头", False),
 ("S4",5):  ("NEEDS_USER", "需用户点名", False),
 ("S5",0):  ("NEEDS_USER", "待用户点名（K2）", False),
 ("S5",10): ("NEEDS_USER", "账本自己写「归用户裁」", False),
 ("S5",18): ("NEEDS_USER", "「29 条字段取哪几条」待用户裁", False),
 ("S5",25): ("NEEDS_USER", "接线到交易路径须用户点名", False),
 ("S6",0):  ("NEEDS_USER", "K2（待用户裁）⇒ 不许闭", False),
 ("S6",1):  ("NEEDS_USER", "待用户裁，非脱节", False),
 ("S6",4):  ("NEEDS_USER", "K2 ⇒ 不许闭", False),
 ("S6",9):  ("NEEDS_USER", "K2/K4 ⇒ 不许闭", False),
 ("S7",10): ("NEEDS_USER", "口径须用户裁", False),
 ("S7",22): ("NEEDS_USER", "待用户点名，⛔ 我不自行处置", False),
 ("S7",26): ("NEEDS_USER", "写生产库需用户点名", False),
 # ---- BY_DESIGN_HOLD ----
 ("S2",14): ("BY_DESIGN_HOLD", "自查登记类，没有任何做完判据", True),
 ("S3",12): ("BY_DESIGN_HOLD", "到期日在未来 ⇒ 关掉=销毁提醒", True),
 ("S3",14): ("BY_DESIGN_HOLD", "本条是**自查登记册**", True),
 ("S4",13): ("BY_DESIGN_HOLD", "K4 ⇒ ⛔ 绝不 close（关掉=销毁这条到期提醒）", True),
 ("S5",19): ("BY_DESIGN_HOLD", "有意未自动化，等排期", False),
 ("S6",23): ("BY_DESIGN_HOLD", "条目把自身定为「**非缺陷**」", True),
 ("S7",17): ("BY_DESIGN_HOLD", "显式无动作", True),
 ("S7",18): ("BY_DESIGN_HOLD", "无判据、无动作、无 owner", True),
 ("S7",19): ("BY_DESIGN_HOLD", "自陈即无动作", True),
 # ---- OTHER ----
 ("S3",9):  ("OTHER", "六条判据本身我判不了", False),
 ("S5",9):  ("OTHER", "判不了整行", False),
 ("S5",22): ("OTHER", "无法从任何通路确定", False),
 ("S5",26): ("OTHER", "不得暴露给 LLM 段」**未核**", False),
 ("S7",28): ("OTHER", "格准确、真待核", False),
}

# ---- FACT_STILL_OPEN（其余全部）----
FACT = {
 ("S2",6):  "机制还没做 ⇒ K1 ⇒ 不能关",
 ("S2",10): "工具与测试就绪而不被调用正是 K1（设计已定未部署）",
 ("S3",2):  "残留③（失败原因走 debug 级）实测仍在",
 ("S3",13): "并集动作无产物 ⇒ 不许 close",
 ("S3",16): "自标「未完成、⛔ 不得读成无增量」",
 ("S4",1):  "缺陷仍在，且『修了也没用』这件事本身该写进格",
 ("S4",3):  "缺陷本身实测仍在",
 ("S4",4):  "逐条实测=6/7 仍成立（d 已修）",
 ("S4",7):  "类未治：src/+scripts/ 内仍有 ≥14 处",
 ("S4",8):  "缺陷仍在、闸已上",
 ("S4",11): "缺陷本身**不减**",
 ("S4",14): "缺陷原样在（abs(v)>1 的分界仍然错 100×）",
 ("S4",17): "①已修（生产路径）/②仍在/⑤仍在",
 ("S4",18): "缺陷【原样实测仍在】",
 ("S4",21): "格=开，与事实一致 ⇒ ⛔ 不 close",
 ("S4",22): "缺陷实测仍在且数字与 09-19 逐位吻合",
 ("S5",1):  "⇒ 未脱节、仍开",
 ("S5",2):  "未脱节、仍开",
 ("S5",3):  "「只有一个校验点」实测成立 ⇒ 未脱节、仍开",
 ("S5",5):  "第①半实测仍在 ⇒ 无脱节、仍开",
 ("S5",7):  "两半都实测成立（读码，非推断）",
 ("S5",11): "三条实测成立 ⇒ 未脱节、仍开",
 ("S5",12): "与「未购买/未接线」完全一致",
 ("S5",16): "账本的日期与实测逐字吻合",
 ("S5",17): "三个判据（文件、日期、consec_fail=2）全对",
 ("S5",21): "K1：完成后会新建 INSERT 写路径",
 ("S5",23): "「selection=0.10 固定」+「市值权/逆波动率权未做」两半实测成立",
 ("S5",24): "「未沉淀」实测成立",
 ("S5",27): "K1（未部署）",
 ("S5",28): "K1：数据侧与 D5 挂载点均未做",
 ("S6",2):  "格自写「保留，不关闭」⇒ K8",
 ("S6",5):  "K1（已定未实现）⇒ 不许闭",
 ("S6",6):  "两个可选处方都没落地 ⇒ 仍开",
 ("S6",12): "D9 不中（判据可证伪：regime.py 出现 macro 消费即闭）",
 ("S6",13): "结论实测成立，只数 1767→1774",
 ("S6",14): "定义在、调用方零 —— 逐字命中",
 ("S6",16): "D11 不中（守卫行为与条目一致）",
 ("S6",17): "差集**逐条复现**且与总账 09-19 22:5x 补记的 12 条**完全一致**",
 ("S6",21): "逐字命中，未认证状态未变",
 ("S6",22): "连 PID 边界都没定（子串匹配）⇒ 未修成立",
 ("S6",24): "处方明确=加校验或改用它法",
 ("S6",25): "停更与零消费者两条都复现",
 ("S7",0):  "标注＝未做（无机器可读清单）",
 ("S7",2):  "Scheduler 半原样 ⇒ K5 半个修复",
 ("S7",3):  "属真缺陷、仍开",
 ("S7",4):  "格与代码逐点一致，缺陷仍真",
 ("S7",5):  "缺口**扩大 12 倍**且判据腐烂（K9）",
 ("S7",6):  "真缺陷、仍开。已逐条过 K1–K14，无一命中",
 ("S7",7):  "判据（weights 硬限 {-1,0,1} ⇒ 等权）**逐字复现**，未变",
 ("S7",8):  "缺陷**仍在且仍在同一行**",
 ("S7",9):  "判据逐字复现（硬编码常量 + 无条件拼接）",
 ("S7",12): "「写失败静默」这一层未修",
 ("S7",13): "守卫是**单向的/无人消费**的",
 ("S7",14): "实为「执行未开始」",
 ("S7",15): "判据（出对照表）未达成、无产物 ⇒ 格准确、真待办",
 ("S7",16): "候选未检验、无产物 ⇒ 格准确",
 ("S7",20): "K5 命中 —— 后半「判错条目也要能被推翻」的机制仍缺",
 ("S7",21): "判据（游离 ORM 对象 + 硬编码 False + 972 行日期边界）**三项全复现**",
 ("S7",23): "数目（7 张）与机制（潜伏、无巡检）**复现**，无漂移 ⇒ 真隐患、仍开",
 ("S7",24): "文档声明与实测不符**仍成立**",
 ("S7",25): "真缺陷、仍开、未派",
 ("S7",27): "「从未备份」仍成立",
 ("S7",29): "死锁仍在",
 ("S7",30): "开盘瞬间必扣 15",
 ("S7",31): "注释与代码不符，仍开",
 ("S7",32): "真缺陷、仍开。已逐条过 K1–K14，无一命中",
 ("S7",33): "机制仍真（schtasks 的 rc 语义与「任务是否跑完」不等价）",
 ("S7",34): "与 H1 判定相同：死锁仍在",
 ("S7",35): "与 H2 判定相同：缺口原样",
 ("S8",2):  "缺陷活, 格写未修准确",
 ("S8",3):  "缺陷活, 格写未修准确",
 ("S8",4):  "是一颗「无人触碰即不响」的雷",
 ("S8",5):  "缺陷活, 格写未修准确",
 ("S8",13): "三半句逐条实测成立且脚本仍在用",
 ("S8",18): "会让正在写的采集/daemon 撞锁",
}
for k, v in FACT.items():
    M[k] = ("FACT_STILL_OPEN", v, False)

BOUND_AFTER = "。；·｜⇒"
BOUND_AT = "【⛔⚠"
def make_quote(why, anchor, maxlen=120):
    i = why.find(anchor)
    if i < 0:
        return None
    # 向前找最近的子句边界，让引文从边界处/边界后开始（最多回退 40 字）
    j = i
    for k in range(i - 1, max(i - 40, -1), -1):
        if why[k] in BOUND_AT:
            j = k
            break
        if why[k] in BOUND_AFTER:
            j = k + 1
            break
    q = why[j:j + maxlen]
    if len(q) > maxlen:
        # 优先在边界处截断
        cut = -1
        for k in range(len(q) - 1, 40, -1):
            if q[k] in BOUND:
                cut = k + 1
                break
        q = q[:cut] if cut > 0 else q[:maxlen]
    return q.strip()

shards = ["S%d" % i for i in range(1, 9)]
rows, problems, dup = [], [], collections.Counter()
for sh in shards:
    path = os.path.join(BASE, "AUDIT-%s.json" % sh)
    data = json.load(open(path, encoding="utf-8"))
    for ri, r in enumerate(data):
        if r.get("action") != "keep":
            continue
        key = (sh, ri)
        if key not in M:
            problems.append("NO-CLASS %s ri=%d id=%s" % (sh, ri, r.get("id")))
            continue
        rt, anchor, dna = M[key]
        why = r.get("why", "") or ""
        q = make_quote(why, anchor)
        if q is None:
            problems.append("ANCHOR-MISS %s ri=%d id=%s :: %r" % (sh, ri, r.get("id"), anchor))
            continue
        if q not in why:
            problems.append("QUOTE-NOT-VERBATIM %s ri=%d" % (sh, ri))
            continue
        if len(q) > 120:
            problems.append("QUOTE-TOO-LONG %s ri=%d len=%d" % (sh, ri, len(q)))
            continue
        dup[(sh, r.get("id"))] += 1
        rows.append({"id": r.get("id"), "shard": sh,
                     "rec_idx": ri,
                     "k_rules": r.get("k_rules") or [],
                     "reason_type": rt, "quote": q, "declares_no_action": dna})

# 同一个 shard 内 id 重复时，shard 字段带上 rec 号，便于唯一定位
for row in rows:
    if dup[(row["shard"], row["id"])] > 1:
        row["shard"] = "%s(rec%d)" % (row["shard"], row["rec_idx"])
if problems:
    print("PROBLEMS:", len(problems))
    for p in problems:
        print("  ", p)
    sys.exit(1)

json.dump(rows, open(os.path.join(OUT, "keepclass.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# 证据来源自查：NEEDS_USER / BY_DESIGN_HOLD 的标记词到底出现在哪里（why 的引文 / 格 / 只在 k_rules）
U_WORDS = ["用户", "点名", "你定", "待裁", "待用户", "未授权"]
B_WORDS = ["有意", "设计如此", "非缺陷", "无动作", "只登记", "不立项", "登记类", "登记册",
           "到期", "复审", "自查登记", "显式无动作", "记录"]
src = []
for r in rows:
    if r["reason_type"] not in ("NEEDS_USER", "BY_DESIGN_HOLD"):
        continue
    sh = r["shard"].split("(")[0]
    rec = json.load(open(os.path.join(BASE, "AUDIT-%s.json" % sh), encoding="utf-8"))[r["rec_idx"]]
    how = rec.get("why", "") or ""
    cell = rec.get("cell_claim", "") or ""
    words = U_WORDS if r["reason_type"] == "NEEDS_USER" else B_WORDS
    in_q = any(w in r["quote"] for w in words)
    in_why = any(w in how for w in words)
    in_cell = any(w in cell for w in words)
    tag = ("why逐字" if in_q else ("why其他处" if in_why else ("仅格" if in_cell else "仅k_rules")))
    src.append((r["shard"], r["id"], r["reason_type"], tag))
print("证据来源分布:", dict(collections.Counter(t for _, _, _, t in src)))
for s in src:
    if s[3] in ("仅格", "仅k_rules", "why其他处"):
        print("   WEAK-EVIDENCE", s)

cnt = collections.Counter(r["reason_type"] for r in rows)
print("rows:", len(rows), dict(cnt))
print("dna True:", sum(1 for r in rows if r["declares_no_action"]))
print("dup keys:", {str(k): v for k, v in dup.items() if v > 1})
