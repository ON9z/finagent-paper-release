# -*- coding: utf-8 -*-
"""问 DeepSeek：**按【当前】「等你」组重聚片**（⚠ `W61`：旧的 6 片是假覆盖）。

⚠⚠ 2026-10-05 三处订正（用户「要按现状重切」授权后实测发现）：
  ① ⭐ **原来不筛首标记 ⇒ 片集里混进已收口项**。实测：重切出的 80 条里 **47 条 `_state_of=='done'`**、
     4 条 `not_todo`，只有 **29 条 `open`**。⚠ 而本脚本发给 DeepSeek 的提示词逐字写
     「每一条都**在等这个人点头**」⇒ ⛔ 已 `done` 的不在等 ⇒ **那是本脚本的 bug，不是口径差异**。
     ⇒ 修法：`rows` 现只取 `backlog_open_composition._state_of(status)=='open'`。
  ② ⭐ 输出**按日期命名**（原先写死 `…-20260929.md` ⇒ 重跑会**覆盖**旧咨询，且新文件**自称 09-29**）。
  ③ ⭐ `slices.json` 的 `source` 也带日期（⛔ 否则「按现状重切」的产物仍自称 09-29 的总体）。

## ⚠ 为什么重建（⛔ 不沿用旧的 `logs/tmp/_waiting_ids.json`）
⭐ 那个文件是**旧总体**（58 条）的产物；⭐ 而现在注入面报告「等你」= **76 条**
（⚠ 且本轮 `load_block` 才刚剔掉 5 条嵌在单元格里的子表伪行 ⇒ 口径变了）。
⭐ 本仓记忆逐字：**派片用「稳定标识的显式清单」，且总体的口径必须【先冻结】** ⇒
  ⚠ 故本笔**现算**一份，⛔ 不读旧产物。

## ⚠ 脱敏
标题里的**路径 / 文件名 / 表名 / 模块名 / 日期**先替换成占位符（⚠ 白名单式，只替这些形状）。
"""
from __future__ import annotations

import collections
import datetime
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, "scripts")
import backlog_open_composition as boc                      # noqa: E402
import check_pending as cp                                  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
# ⚠ 按【今天】命名 ⇒ 重跑**不覆盖**历史咨询，且文件名不撒谎（2026-10-05 订正，见模块 docstring）
_TODAY = datetime.date.today().strftime("%Y%m%d")
OUT = ROOT / "docs" / "audit-staleness-20260925" / f"deepseek-recluster-{_TODAY}.md"
JSON_OUT = ROOT / "docs" / "anchor" / "slices.json"
SOURCE = f"deepseek-recluster-{_TODAY}"

# ⚠ 必须与 `check_pending.py` 里那个 ASK **逐字一致**（⛔ 不重新发明）
ASK_SRC = r'请你裁|等你裁|待用户裁|归用户|等用户|用户点名|用户点头|须先点名|待裁|请你定|需用户'


def scrub(s: str) -> str:
    """⚠ 只替【有明确形状】的标识，⛔ 不猜、⛔ 不删内容。"""
    s = re.sub(r"\b[\w./\\-]+\.(py|json|md|db|ya?ml|bat|ps1|sh|txt|csv)\b", "<FILE>", s)
    s = re.sub(r"\b(src|docs|scripts|tests|logs|data|config|generated_factors)[/\\]\S*", "<PATH>", s)
    s = re.sub(r"\b[a-z_]{3,}(_[a-z_]{2,}){1,}\b", "<MOD>", s)
    s = re.sub(r"\b[A-Z][A-Za-z0-9]{3,}\b", "<SYM>", s)
    s = re.sub(r"\d{4}-\d{2}-\d{2}", "<DATE>", s)
    return s


def build() -> tuple[str, list[dict]]:
    # ⚠ 自核：脚本里的 ASK 必须与本文件抄的那份逐字一致（⛔ 防漂）
    src = (ROOT / "scripts" / "check_pending.py").read_text(encoding="utf-8")
    if ASK_SRC not in src:
        raise SystemExit("⛔ 本文件抄的 ASK 与 check_pending.py 里的不一致 ⇒ 先对齐再发")
    ask = re.compile(ASK_SRC)
    # ⭐ 2026-10-05 订正（用户「要按现状重切」⇒ 实测发现老取数源是【注入面】而不是【全账本】）：
    #   ⛔ 原来取 `cp.load_block()`（= 🚧 节那一块）⇒ ① 混进 47 条已 `done` 的；
    #   ② 只覆盖 30 条，而未收口 117 里「等你」有 **67** 条
    #      （⭐ 另 37 条住在 🚧 节外那 32 个小节里，**从来没进过任何片集** —— 这正是用户嫌
    #      「怎么又冒出一个未做」的机械原因）。
    #   ⇒ ⭐ 改用**全账本口径**的权威量具 `backlog_open_composition`（`boc`）。它自带自校准：
    #     在 🚧 节域上与 `check_pending` **逐字复现**三个组数，且它的 ASK/COND **直接读
    #     `check_pending.py` 源码**（⛔ 不复制）⇒ 与本文件下面那份必须一致。
    _meta, pop, _all = boc.load()
    you = boc.composition(pop)["等你"]

    # ⚠ 撞号处置（2026-10-05 实测：全账本「等你」67 条里有 1 组裸 id 撞号 —— `4` 出现在两个小节，
    #   且是两条**真不同**的待办）。⛔ 不用 `uid`：它带出现序，插一行就漂（`backlog_status.py:347-370`
    #   逐字警告「不是引用标识符」），而本文件产出的是**跨轮持久工件**。
    #   ✅ 改用【节名 + id】形状（那正是该 docstring 指定的**引用**写法），**仅对撞号那一组**加限定；
    #      ⚠ `blocker_taxonomy.py` 已同步按 `@` 前段比对，否则那一条会**静默落选**。
    # ⚠ 2026-10-05：标签逻辑**已上移**到权威量具 `boc.label_one` / `boc.labels`
    #   （⛔ 此处不再留副本 —— 生成者与消费者各写一份 ⇒ 手打副本必然分叉，
    #     而分叉的症状是**静默落选 / 假破裂**，准则 32）。
    _cnt = collections.Counter(boc.id_key(x["id"]) for x in you)
    rows = [{"id": boc.label_one(x, _cnt), "desc": x["cell"]} for x in you]
    print("  全账本 未收口 %d ⇒ 「等你」%d 条（⚠ 全账本口径；候选集非义务计数，见 boc docstring）"
          % (len(pop), len(rows)))
    _amb = sorted(k for k, v in _cnt.items() if v > 1)
    if _amb:
        print("   ⚠ 裸 id 撞号 %d 组 %s ⇒ 那几条改用【节名@id】标签" % (len(_amb), _amb))

    # ⭐ 交叉自证（准则 05 双向夹逼）：本文件那把 `ask` 尺子喂给同一个 pop，必须给出**同一个集合**
    #   —— 两把独立写法的尺子同答案才算取数对；⛔ 单边相等不足以排除「两边一起偏」。
    #   ⚠ 两把尺子**喂同一份 `_cnt`**（⛔ 不各自重算 —— 否则撞号标签会不等，伪装成口径不一致）。
    via_ask = {boc.label_one(x, _cnt) for x in pop if ask.search(x["cell"] + x["status"])}
    mine = {r["id"] for r in rows}
    if via_ask != mine:
        raise SystemExit("⛔ 两把尺子不一致（boc=%d / ask=%d · 对称差 %s）⇒ 停，先对齐口径"
                         % (len(mine), len(via_ask), sorted(via_ask ^ mine)[:8]))
    if len(rows) < 3:
        raise SystemExit("⛔ 「等你」不足 3 条 ⇒ 先查口径，⛔ 别把空片集发出去")
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("⛔ 等你组里有重复 id ⇒ 先查再发")
    lines = ["- %s | %s" % (r["id"], scrub(r["desc"])[:150]) for r in rows]
    items = "\n".join(lines)
    n = len(rows)
    return """⭐ 直接给 **JSON**，⛔ 不要任何解释文字、⛔ 不要 markdown 代码块围栏之外的话。

【场景】单人-单机长期自动化系统；一个人类是唯一的裁决者；注意力是唯一稀缺资源。

【这些是什么】下面 **%d 条**，每一条都**在等这个人点头**（⛔ 没有别的出路 —— 不看就永远不会被裁）。
⚠ 它们现在被一次性丢给人看：**看 %d 条 ⇒ 不可能**；**只看计数 ⇒ 等于没有入口**（看不清身份）。
⭐ 所以要把它们**聚类成【片】**：**一次点头能裁掉一整片**。

⚠⚠ **上一版片集已被实测判为【假覆盖】**：它的 6 片只装了 58 个 id，而那一组当时是 77 条
（⭐ 另有 16 条已不在组内）⇒ ⭐ 本笔要的是**与下面这份清单【严丝合缝】**的片集。

【要求（⭐ 这几条是硬判据，⛔ 不符合就等于没做）】
1. ⭐ **片的粒度 = 「一次点头动作」** —— 同一片里各条，人**做同一个动作**就能一起处置
   （🌰 「批准关闭」「选 A 还是 B」「确认风险后放行」「给一个数值」）。
2. ⭐⭐ **片名必须是【判定式】** —— 读片名就知道**要点头的是什么**
   （✅「批准关闭这 12 条已完成项」· ⛔ 禁止「其他」「杂项」「各种」这类片名）。
3. ⭐⭐ **覆盖闭合**：**每一条都必须出现在【恰好一个】片里**（⚠ 不许漏、不许重复）。
   ⚠ **提不出动作的 ⇒ 放进 `"unclustered"`**（⛔ 别硬塞）。
4. ⭐ **片的条数分布**：**每片 3~15 条**（⚠ 少于 3 条不值得成片；多于 15 条说明粒度太粗）。
5. ⚠ **`effort` 字段**：给每片标 `low` / `medium` / `high` —— **人做这个动作要花多少注意力**。

【输出格式（⭐ 只输出这个 JSON）】
{
  "slices": [
    {"name": "<判定式的片名>", "ids": ["<id>", ...], "effort": "low|medium|high",
     "one_action": "<一句话：人要做的【那一个】动作>"}
  ],
  "unclustered": ["<id>", ...]
}

【待聚类的 %d 条（⚠ 标识符已脱敏成占位符）】
%s
""" % (n, n, n, items), rows


def main() -> int:
    Q, rows = build()
    leaks = re.findall(r"\.py\b|\bsrc/|\bdocs/|\bscripts/", Q)
    if leaks:
        print("⛔ 脱敏后仍见标识：%s ⇒ 拒发" % sorted(set(leaks))[:6]); return 3
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    _hdr = (f"# DeepSeek 咨询（{_TODAY}）：**按【当前】仍在办(open)的「等你」组重聚片**（`W61`）\n\n")
    OUT.write_text(
        _hdr +
        "> ⚠ 提问已**脱敏**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⭐ 本笔**现算**总体（%d 条 = 首标记仍 `open` 的「等你」；⚠ 2026-10-05 起过滤，见模块 docstring）。\n\n"
        "## 我的提问（全文）\n\n" % len(rows) + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    # ⭐ 机械自核：把 JSON 解出来，**当场验证覆盖闭合**（⛔ 不靠人看）
    mm = re.search(r"\{.*\}", c, re.S)
    if not mm:
        print("⛔ 响应里找不到 JSON ⇒ ⛔ 不写 slices.json"); return 4
    dd = json.loads(mm.group(0))
    sl = dd.get("slices") or []; unc = dd.get("unclustered") or []
    # ⚠ 2026-10-05 修两处（都是**这一版才显形**的老病，撞号标签一引进就炸出来）：
    #   ① ⭐ DeepSeek 会把 id 里的空白/破折号**归一化**（实测 `4@真待办 · P1〔… — 原 P0 下移〕`
    #      回成 `4@真待办·P1〔…—原P0下移〕`）⇒ 落盘前必须**映回我方原串**，
    #      ⛔ 否则「量到的」与「写下的」不是同一份（准则 32），下游按原串比对会**静默对不上**。
    #   ② ⭐ 原覆盖核是**非对称**的（只 `boc.id_key(got)`、不 `boc.id_key(want)`）⇒ 任何含空白的 id 都必然误报
    #      「漏 N / 多 N」。⚠ 老 id 全是 `A3` 这种无空白串 ⇒ 这个 bug 一直**看不见**。
    _norm = {boc.id_key(r["id"]): r["id"] for r in rows}
    sl = [{**s, "ids": [_norm.get(boc.id_key(i), i) for i in (s.get("ids") or [])]} for s in sl]
    unc = [_norm.get(boc.id_key(i), i) for i in unc]
    got = [boc.id_key(x) for s in sl for x in (s.get("ids") or [])] + [boc.id_key(x) for x in unc]
    want = [boc.id_key(r["id"]) for r in rows]
    dup = len(got) - len(set(got))
    miss = sorted(set(want) - set(got)); extra = sorted(set(got) - set(want))
    print("   片 %d 个 · 装 %d 条 · unclustered %d · 重复 %d" % (len(sl), len(got) - len(unc), len(unc), dup))
    print("   ⭐ 覆盖：漏 %d · 多 %d（⚠ 必须都是 0）" % (len(miss), len(extra)))
    if miss or extra or dup:
        print("   ⛔ 覆盖不闭合 ⇒ ⛔ **不落盘**（⚠ 别把破裂的片集写进注入面）")
        print("      漏：%s" % miss[:14]); print("      多：%s" % extra[:14])
        return 5
    JSON_OUT.write_text(json.dumps({"source": SOURCE,
                                    "population": len(rows), "slices": sl,
                                    "unclustered": unc}, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print("   ✅ 覆盖闭合 ⇒ 已写 %s（%d 字节）" % (JSON_OUT.name, len(JSON_OUT.read_bytes())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
