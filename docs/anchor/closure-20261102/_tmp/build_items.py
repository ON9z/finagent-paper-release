# -*- coding: utf-8 -*-
"""Build items.json for closure-20261102. Read-only over _tmp/bl.json + evidence/."""
import json, os, io, sys

BASE = r"C:/Users/<USER>\finagent\docs\anchor\closure-20261102"
EV = os.path.join(BASE, "evidence")

# id -> (sublabel, verbatim quote from the ledger status cell, one-line conclusion)
# C-H = 需用户裁/点名 ; C-W = 等一个可测条件 ; C-D = 有改法但落在本段红线外 ;
# C-U = 格内自判「判不了/未核」 ; C-N = 格内自判「不做」
M = {
 "A135": ("C-H", "⏳ 待裁（2026-10-31 由 A8 拆分而立；⚠ 三条各自可独立裁，⛔ 不必一次全批）", "三条残留各自待裁，需用户逐条点头"),
 "A109": ("C-H", "⏳ 待裁（L1，推荐=新鲜度判据+警告，⛔ 不阻断）", "是否落 L1 本地警告需用户裁"),
 "A56": ("C-H", "本格的 ⏳ 不是「忘了更新」，而是【用户 2026-09-26 裁决「修④保⑤」后故意保留的显示】 ⇒ 改它 = 绕过用户裁决。 ⛔ 本条不收口。", "⏳ 是用户裁决保留的显示态，不得改"),
 "A20": ("C-H", "⏳ 待裁 —— ⚠ ③ 的治根不是\"加配额恢复\"，而是换判据形状", "换判据形状需用户裁"),
 "A41": ("C-U", "⑤ 本条在三分为 判不了。⚠ 判不了 = 缺陷本身没有被否证，只是今天没有一个可数的载体", "D1 三分=判不了，缺陷未被否证"),
 "A134": ("C-W", "本条不闭，降级为观察池：等外部退市收益源到手再重立判据", "等外部退市收益数据源"),
 "A38": ("C-H", "口径属研究口径 ⇒ 归用户，⛔ 不替用户选", "LLM 前移口径待用户裁"),
 "A26": ("C-H", "⏳ 待裁 —— 该问的是「要不要开」，不是「为什么关了」", "ai_select 开关是否打开需用户裁（交易路径）"),
 "A27": ("C-U", "⑤ 本条在三分为 判不了。⚠ 判不了 = 缺陷本身没有被否证，只是今天没有一个可数的载体", "D1 三分=判不了"),
 "A62": ("C-H", "⏳ 等部署面裁决⑥（部署面是否作为复合面记账，尚未裁决 ⇒ 本条等的是那个裁决）", "等⑥部署面裁决（用户未裁）"),
 "A80": ("C-W", "⏳ 到期核查（2027-03-31 或先到条件）", "到期日 2027-03-31，今日未到期"),
 "A137": ("C-D", "本行未收口的原因 = 还剩两批，且都还没开工", "两批复核未开工，属研究大活"),
 "A95": ("C-W", "条件仍未成立（4.2 GB 小于该脚本实测增长量 5 GB）", "等内存条件（<5GB 增量）不成立"),
 "A87": ("C-W", "⏳ 到期核查（466 交易日，≈2028-08）", "到期日 ≈2028-08，今日未到期"),
 "A71": ("C-D", "留作显式立项", "需显式立项的大改"),
 "A70": ("C-D", "解冻 ≠ 已实现：两件都改判决机制 ⇒ ⭐ 各自动手前仍须立预注册", "需预注册的判决机制改动"),
 "A68": ("C-U", "⛔ 本条不收口。 … 格内【没有任何「已完成」的实质陈述】", "格首与正文两源冲突，须人读"),
 "A66": ("C-D", "要改的是那条写死的窗口天数，⛔ 不是判决", "需改脚本写死的窗口天数"),
 "A114": ("C-U", "⑤ 本条在三分为 判不了。⚠ 判不了 = 缺陷本身没有被否证", "D1 三分=判不了"),
 "A118": ("C-H", "无做完判据 ⇒ 按本仓 D12 口径它结构上关不掉；本行是自审日志，⛔ 不是可闭条目", "D12 族级口径未定 ⇒ 结构上关不掉"),
 "N5": ("C-W", "条件仍未成立。另外两条残留（「零消费者」「未接线 ⇒ 会再停更」）本轮未变", "等内存条件 + 零消费者未修"),
 "N6": ("C-D", "⏳ backlog（不盲改 597 处）", "597 处 .get(...,0) 需逐类改"),
 "O4": ("C-D", "未修", "ConceptBoard 探针缺陷未修"),
 "T4": ("C-H", "未修 … FAST_TRACK_READ_ONLY = True / sqlite 路径 AttributeError", "交易链路缺陷，需用户点名才动"),
 "1": ("C-W", "待评测结束用修复后代码 rebuild 回填（S2 已授权）", "等评测结束回填 10-12/10-13"),
 "4": ("C-H", "归用户（需解冻事件）", "加自动化机制需解冻"),
 "14": ("C-D", "标记维持 开（⛔ 不闭：K1 + K8）", "期货分钟线零消费者，需立项或判死"),
 "16": ("C-H", "⛔ 未改 cadence、⛔ 未回填 10-08、⛔ 未写库", "回填 10-08 需写生产库（红线）"),
 "17": ("C-H", "⛔ 未回补 ETF 那 947 行", "存量回补需用户逐字点名"),
 "24": ("C-W", "卡点 = W59 的另一前置 C13", "等 C13 重估"),
 "27": ("C-H", "归用户点名（…凡涉生产/交易的一律不动，只判该不该做）", "子项 B 实施签名需用户点名"),
 "40": ("C-U", "⑤ 本条在三分为 判不了", "与 O4 同族，D1 三分=判不了"),
 "45": ("C-W", "等条件", "PEAD 重测等条件"),
 "52": ("C-U", "⑤ 本条在三分为 判不了。⚠ 判不了 = 缺陷本身没有被否证", "D1 三分=判不了（实测确无过期机制）"),
 "53": ("C-H", "⛔ 不许 close，须保留一个能红的形态 … 等裁「这条判据还留不留 / 要不要改成断言 sim_positions 非空」", "判据去留待用户裁；今日实测仍无对象态"),
 "55": ("C-D", "分类 = (b) … S1 = 133 · 未闭", "词典缺口，S1 未闭"),
 "56": ("C-D", "本行 2026-09-28 审计那句「⛔ 不许 close」仍然有效", "回测已做但无对照组，不判有效/无效"),
 "57": ("C-H", "⛔ 未判该不该补轮转，那是架构决定", "轮转架构决定归用户"),
 "60": ("C-H", "gh CLI 未认证(无 PAT)", "需用户登录 GitHub（今日实测 rc=1）"),
 "95": ("C-D", "本行仍然开（其余子项一个字未动）", "七子项余六未动"),
 "127": ("C-H", "剩下的只是口径问题 … ⛔ 不是待修", "剩余项属口径讨论，需用户裁"),
 "106": ("C-W", "真触发条件 = exec_positions 出现 920xxx 持仓（今天 = 0 行）", "等北交所持仓出现"),
 "115": ("C-D", "余下的 COOLDOWN 族仍未做", "COOLDOWN 族回归样例待补"),
 "123": ("C-D", "三个数口径不同，⛔ 不能相互覆盖", "死脚本普查，口径未统一"),
 "A131": ("C-H", "⏳ 未做（⚠ 本笔只立项、⛔ 未改任何代码）", "task 补录需写生产库（今日实测 70.42% 为空）"),
 "A133": ("C-W", "N1+规则那一格尚未跑（已排队 _queue_n1rule_20261021.sh）", "等排队中的 N1+规则实验"),
 "A139": ("C-N", "残余处置 = 不处置，但理由必须换", "格内已裁不处置"),
 "A140": ("C-N", "结论：⛔ 不改产物 … 登记为待建闸候选（⛔ 本笔不建）", "格内已裁不改产物、不建闸"),
 "A141": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A142": ("C-H", "⏳ 待裁（口径二选一是用户裁决项，⛔ 不是我能选的）", "口径 A/B 二选一，待用户裁"),
 "A143": ("C-N", "活实例 = 0 ⇒ 不做（这是 D1 的三分判决）", "D1 三分=不做"),
 "A144": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A145": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A146": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A147": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A148": ("C-N", "enum 裁定不变（⛔ 不进生产 registry.py）", "格内已裁不加 enum"),
 "A149": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A153": ("C-D", "三分 = 可做（数源已实测）；probe 降级为连通性检查的代码改动归 team-lead（已认领）", "可做（活实例=6），代码修复归 team-lead（已认领）"),
 "A154": ("C-N", "活实例 = 0 ⇒ 不做（这是 D1 的三分判决）", "D1 三分=不做"),
 "A157": ("C-N", "活实例 = 0 ⇒ 不做（这是 D1 的三分判决）", "D1 三分=不做"),
 "A158": ("C-N", "活实例 = 0 ⇒ 不做（这是 D1 的三分判决）", "D1 三分=不做"),
 "A159": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A160": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A161": ("C-U", "⑤ 本条在三分为 判不了", "D1 三分=判不了"),
 "A177": ("C-D", "⏳ 待办（口径已定 · 实现未做） … 归 team-lead，排在 F_P 之后", "撞号闸实现未做，归 team-lead"),
 "A178": ("C-D", "⏳ 待办（未修） —— 生产面按规矩只判不做", "sentiment 仓储未接线，生产面只判不做"),
 "#80": ("C-U", "⬜ 待做（⚠ 2026-09-28 按 DeepSeek 判据改回：⬜ 才是本行的真状态）", "D1 三分=判不了（scheduler 存活探针）"),
 "K3": ("C-U", "⭐ 判据不满足 ⇒ 不收口", "PBO 算不出 ⇒ 判据部分不可判"),
 "W59": ("C-W", "齐 ≥ 200 且 slippage_bps 非空行 ≥ 200 ⇒ 那时 Q1 的判据才可能满足", "等样本量 ≥200"),
 "W9": ("C-H", "要么由本行自己闭（需要一次 schema 变更 = 写生产库，按红线归用户逐字点名）", "DROP 列需写生产库（今日实测判据仍成立）"),
 "W10": ("C-H", "处置归用户：建议移出仓库或存进密码管理器", ".env 处置归用户（今日实测 0 个 .env blob、remote 空）"),
 "W29": ("C-H", "⛔ 首标记不动、⛔ 本条不闭（(b) 直接判据 + (d) 完整性闸仍欠）", "947 行回补须用户逐字点名"),
 "W26": ("C-U", "仍未核 … 运行时到底哪条 _post 腿在 400", "未核"),
 "W41": ("C-W", "卡点 = PIT 前提 + 实施", "等 PIT 前提成立"),
 "W57": ("C-H", "用户逐字「都先别动」⇒ ⛔ 未动", "41 条改判需用户放行"),
 "W62": ("C-D", "结构部分只覆盖 ① ⇒ 本条不闭", "脚本面 generated_at 未做"),
 "W72": ("C-W", "三条卡在 ollama", "ollama 未运行（今日实测 http 000）"),
}

d = json.load(open(os.path.join(BASE, "_tmp", "bl.json"), encoding="utf-8"))
import glob
files = sorted(glob.glob(os.path.join(BASE, "_tmp", "items", "*.md")))
order = []
for p in files:
    name = os.path.basename(p)
    order.append(name.split("_", 1)[1][:-3].replace("_", "/"))
items = {}
sect = {}
for s in d["sections"]:
    for it in s["items"]:
        if not it["done"]:
            items[it["id"]] = it
            sect[it["id"]] = s["title"]

assert len(order) == 77, len(order)
missing = [i for i in order if i not in M]
extra = [i for i in M if i not in order]
assert not missing, missing
assert not extra, extra

out = []
for i in order:
    it = items[i]
    sub, quote, concl = M[i]
    ev = os.path.join(EV, i.replace("/", "_") + ".txt")
    has_ev = os.path.exists(ev)
    kind = "实测" if has_ev and i not in ("A80", "A87") else ("转述(账本自述)" if not has_ev else "转述(账本自述)")
    rec = {
        "id": i,
        "section": sect[i],
        "title": it["desc"],
        "status_lead": it["status"][:40],
        "class": "C",
        "sublabel": sub,
        "evidence_kind": kind,
        "evidence_command": ("python -X utf8 docs/anchor/closure-20261102/_tmp/checks.py -> evidence/%s.txt" % i.replace("/", "_")) if has_ev else "读账本格（backlog_status.py --json 的 status 字段）",
        "evidence_quote": quote,
        "evidence_file": ("evidence/%s.txt" % i.replace("/", "_")) if has_ev else None,
        "conclusion": concl,
    }
    out.append(rec)

with io.open(os.path.join(BASE, "items.json"), "w", encoding="utf-8") as f:
    json.dump({"generated_at": "2026-11-02", "total_open": 77, "items": out}, f, ensure_ascii=False, indent=1)

from collections import Counter
c = Counter(x["sublabel"] for x in out)
print("wrote items.json:", len(out), "items")
print("sublabels:", dict(c), "sum=", sum(c.values()))
print("measured evidence:", sum(1 for x in out if x["evidence_file"]))
