# -*- coding: utf-8 -*-
"""`K1` 清单（读序表 `S1`–`S6`）的【可复跑分类器】 —— 把逐条台账变成一条命令。

⭐⭐ 判据 v1（2026-09-29 定；⚠ **改这个文件里的任何一个常量 = 改量具 ⇒ 必须在提交信息里留痕**）：

    status = blocked      若命中任一【反面证据】（摘要/预览/节选 自陈）
    status = ok           若 HTTP==200 且 抽到标题 且 命中任一【正面证据】且 未命中【反面证据】
    status = unverified   其它  ⇒ ⛔ **默认【未核】，⛔ 不得默认通过**

⭐ **为什么不用长度阈值**：阈值会被优化掉（本仓准则 21）；而「多长算正文」在各家转载站之间不可比 ✓
⭐ **为什么不用「按站点白名单」**：那正是本仓已判错过的「**按形状判**」 ——
   `scripts/_gf_quant_pull.py` 曾用「标题形状」标 `partial`，被独立重跑判为 `K5`（半个修复）✓
   ⇒ ⭐ **本分类器只看【页面自己写的字】**，⛔ 不看它挂在哪个域名下 ✓

⛔⛔ **本条 v1 的自我声明是【假的】，已由独立重跑一手推翻（2026-09-29 深夜）**：
   v1 在这里写着「两个证据集都是【类别】不是【形状】」—— ⚠ 而**反面集里那两个串
   （`查看TA的文章` / `返回搜狐`）是搜狐站点的模板**，实测**每篇搜狐号文章都有** ✓
   ⇒ ⭐ **我以为自己在守「类别」，实际守的是「我在某一篇上看见的形状」** ——
     与 `scripts/_gf_quant_pull.py:49` 那条被本仓判错的「标题形状」规则**是同一个病** ✓
   ⇒ ⭐ v2 的处置：**删掉那两个模板串** + **改成「正面证据优先」**（见 `classify()`）✓
⚠ **修正后的两个证据集**：
   · 反面 = 「页面**自己声明**它不是全文」这一**类**（自陈摘要 / 自陈节选 / 需展开）·
     ⛔ **不含任何【站点模板】**（★ 判据：它出现在别的文章里吗？会 ⇒ 它是形状，不是自陈）
   · 正面 = ① 公众号**结尾声明** 或 ② 报告**章节完整到收尾节**（⚠ 两种形态都给）✓
⚠⚠ **仍未排除的**（⛔ 别当成已解决）：⭐ 负面集**仍可能有别的模板串**，而我只删了**被实测到的那两个** ——
   本仓准则 18 的经典陷阱 ⇒ ⭐ **要加/删任何一条，先拿【已知全文的样本】喂一遍** ✓

用法：
    python -X utf8 scripts/gf_quant_triage.py                 # 打表 + 打原始文本尾巴（⚠ 供人眼核）
    python -X utf8 scripts/gf_quant_triage.py --json-out logs/tmp/gfq.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import socket
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "knowledge-gf-quant-sources.md"

VERSION = "v3-20260930"

# ⚠ 反面证据集（**页面【自己声明】它不是全文**）—— 类别：摘要 / 节选 / 需展开
#
# ⛔⛔ 2026-09-29 深夜 —— 我**必须在注释里留下这一条**（它是本文件最贵的一次教训）：
#   本集合最初还含 `查看TA的文章` 与 `返回搜狐`，而 v1 的 docstring 声称
#   「两个证据集都是【类别】不是【形状】」—— ⛔ **那句话是假的，独立重跑一手推翻**：
#   实测把 `scripts/_gf_quant_pull.py:50-56` 里**已被认证为全文**的 5 篇搜狐号文章喂进来
#   ⇒ **5/5 被判 `blocked`**，其中 **3 篇同时命中本分类器【自己的正面证据 A】**
#   （⭐ 即：同一份证据，它拿去把 S2/S4/S5 判 `ok`，同时又把这几篇判 `blocked` —— **自相矛盾**）✓
#   ⭐ 根因：这两个串是**搜狐站点的模板**，**每篇搜狐号文章都有**（`返回搜狐，查看更多`
#     就在正文容器 `id="mp-editor"` 的最后一段里）⇒ ⭐ **那是「形状」，不是「页面自陈」** ✓
#   ⇒ ⭐ **教训**：我**以为**自己在守「类别」，而实际守的是「我在 S1 那一篇上看见的形状」
#     —— ⚠ 与 `_gf_quant_pull.py:49` 那条被本仓判错的「**标题形状**」规则**是同一个病** ✓
NEG_TRUNCATION = (
    "报告摘要如下", "摘要如下", "本文摘要",            # 自陈摘要
    "本文为节选", "为节选",                             # 自陈节选
    "点击阅读全文", "阅读全文", "展开全文", "未完待续",   # 折叠/付费墙
)
# ⚠ 正面证据集 A（公众号转载的【结尾声明】）
POS_FULLTEXT_END = ("版权归广发证券所有", "本微信号及其推送内容")
# ⚠ 正面证据集 B（报告【章节完整到收尾节】）
POS_TAIL_SECTIONS = ("风险提示", "免责声明", "结论", "总结", "投资建议", "风险因素")
# ⚠ 章节标题形状：`一、` / `（一）` / `1.` 后面跟 2–10 个字
SEC_RE = re.compile(r"(?:^|\s)(?:[一二三四五六七八九十]+|\d{1,2})[、.．,]\s*([^\s，。、；：]{2,10})")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")


def force_ipv4() -> None:
    """本仓已知修复：IPv6 优先会 15–20s 才回退 ⇒ 强制 IPv4（同 `fetch_page.py`）。"""
    _orig = socket.getaddrinfo

    def _gai(host, port, family=0, type=0, proto=0, flags=0):
        return _orig(host, port, socket.AF_INET, type, proto, flags)
    socket.getaddrinfo = _gai  # type: ignore[assignment]


def read_sources() -> list[tuple[str, str, str]]:
    """从读序表读 `S1`–`S6`（⚠ ⛔ 不在这里再抄一份 URL —— 抄一份就会漂）。"""
    txt = DOC.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"^\|\s*\*{0,2}(S[1-6])\*{0,2}\s*\|(.+?)\|\s*`([^`]+)`", txt, re.M):
        u = m.group(3).strip()
        # ⚠ 读序表里存的是【不带 scheme】的 host/path（实测）⇒ 补 `https://`，⛔ 不另抄 URL
        if not u.startswith(("http://", "https://")):
            u = "https://" + u
        out.append((m.group(1), m.group(2).strip(), u))
    return out


def strip_tags(html: str) -> str:
    t = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;?", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def classify(http: int, title: str, text: str) -> dict:
    neg = [w for w in NEG_TRUNCATION if w in text]
    pos_end = [w for w in POS_FULLTEXT_END if w in text]
    secs = [s.strip() for s in SEC_RE.findall(text)]
    tail = secs[-1] if secs else ""
    pos_tail = [tail] if (tail and any(tail.startswith(s) for s in POS_TAIL_SECTIONS)) else []
    # ⛔⛔ 2026-09-30 —— **这里曾经反过来过（「正面证据优先」），已被独立重跑 v3 一手推翻**：
    #   ⚠ 我当时的理由是「内容性的正面证据，胜过模板性的负面证据」——
    #   ⭐ **而那个理由【没有实测支撑】**：实测在 **11 篇真实页面上，这个反转改变 0 篇**
    #     （⭐ 因为**没有任何一页同时命中正反两面**）⇒ ⚠ **删掉模板串【本来就已经够了】** ✓
    #   ⛔ 而它**净增了一个失明方向**（一手复现）：「**真自陈摘要 + 编号收尾节**」⇒ 判 **`ok`**
    #     （🌰 `报告摘要如下 … 五、风险提示` / `本文为节选 … 五、结论` / `点击阅读全文 … 五、风险提示`
    #       ⇒ 三条全部 `ok`）✓
    #   ⭐⭐ **方向是最坏的那一半**：假 `blocked` 只是少给一分；**假 `ok` 会让判据【看起来达成】** ✓
    #   ⭐ 故**回退成负面优先** —— 前提是 `NEG_TRUNCATION` 里**已经只剩【页面自陈】**（模板串已删）
    #     ⇒ ⭐ **两条修法的顺序是有意义的：先删模板串，才使得「负面优先」重新安全** ✓
    if neg:
        status = "blocked"
    elif http == 200 and title and (pos_end or pos_tail):
        status = "ok"
    else:
        status = "unverified"
    return {"status": status, "neg": neg, "pos_end": pos_end,
            "pos_tail": pos_tail, "last_section": tail, "n_sections": len(secs)}


def fetch(url: str) -> tuple[int, str, str, bytes]:
    # ⚠⚠ 2026-09-29 深夜 —— **重试是修出来的**：v1 没有重试，而独立重跑实测
    #   同一条清单**第 1 遍 `ok=3 / unverified=1`、第 2 遍 `ok=4`** —— 差异来自一次**瞬时 `http=0`**
    #   ⇒ ⭐ **一个没有重试的量具，输出的是一枚硬币，不是一个测量** ✓
    #   ⚠ 而我把那枚硬币的**一次结果**当成了【状态量】写进台账 —— ⭐ 与同晚 `A43` 上被逮到的
    #     「时点量写成状态量」**同款复发**（只是换了一条条目）✓
    last: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                http = int(getattr(r, "status", 0) or 0)
            html = raw.decode("utf-8", errors="replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S)
            return http, (m.group(1).strip() if m else ""), html, raw
        except Exception as e:  # noqa: BLE001
            last = e
            if attempt < 2:
                time.sleep(1.5)
    raise last  # type: ignore[misc]


def selftest() -> int:
    """⭐ 拿【已知该红的样本】喂一遍 —— 证明这个分类器真的会红（本仓准则 10）。"""
    cases = [
        # (说明, http, title, text, 期望)
        # ⚠ 2026-09-29 深夜改：此例**原来**期望 `blocked`（靠搜狐模板串）—— ⛔ 那个期望是错的，
        #   它把【站点模板】当成了【页面自陈】⇒ 现在期望改成 `unverified`（⭐ 诚实：无自陈即未核）✓
        ("搜狐模板串**不是**自陈 ⇒ 未核（⛔ 不得判 blocked）", 200, "T",
         "…正文开头… 查看TA的文章> 返回搜狐，查看更多", "unverified"),
        ("自陈摘要（iNews 式）", 200, "T", "报告摘要如下：… 风险提示：…", "blocked"),
        ("付费墙折叠", 200, "T", "…前 200 字… 点击阅读全文", "blocked"),
        ("公众号结尾声明 ⇒ ok", 200, "T", "… 一、回顾 … 五、风险提示 … 本微信号及其推送内容的版权归广发证券所有", "ok"),
        ("章节完整到收尾节 ⇒ ok", 200, "T", "… 四、大宗商品回顾与展望 … 五、风险提示 … 模型仅在统计意义上有望获得良好投资业绩。", "ok"),
        ("⛔ 既无正面也无反面 ⇒ 必须 unverified，⛔ 不得默认 ok", 200, "T", "一段没有结论也没有自陈的正文。", "unverified"),
        ("⛔ 200 但没抽到标题 ⇒ 不得 ok", 200, "", "… 本微信号及其推送内容的版权归广发证券所有", "unverified"),
        ("⛔ 非 200 ⇒ 不得 ok", 403, "T", "… 本微信号及其推送内容的版权归广发证券所有", "unverified"),
        # ⭐⭐ 2026-09-29 深夜新增（**这一条锁住那个最贵的缺陷**）：
        #    搜狐号的【站点模板】串必须【不再】被判成「页面自陈」⇒ 全文页 + 模板 ⇒ **ok**
        ("⭐ 站点模板≠自陈：全文页带搜狐模板串 ⇒ ok", 200, "T",
         "… 二、股指期货回顾与展望 … 五、风险提示 … 本微信号及其推送内容的版权归广发证券所有"
         " … 返回搜狐，查看更多 查看TA的文章", "ok"),
        # ⛔⛔ 2026-09-30 新增（⭐ 锁住**我反转优先级的那个净损失** —— v3 重跑实测这一支【没有用例】）：
        #    ⭐ **真【自陈摘要/节选/需展开】 + 编号收尾节 ⇒ 必须 `blocked`，⛔ 不得 `ok`** ✓
        #    ⚠ 因为**假 `ok` 会让判据【看起来达成】** —— 那是更危险的方向 ✓
        ("⛔ 真自陈摘要 + 收尾节 ⇒ 必须 blocked", 200, "T",
         "报告摘要如下：… 一、回顾 … 五、风险提示 …", "blocked"),
        ("⛔ 真自陈节选 + 收尾节 ⇒ 必须 blocked", 200, "T",
         "本文为节选。… 一、回顾 … 五、结论 …", "blocked"),
        ("⛔ 自陈需展开 + 收尾节 ⇒ 必须 blocked", 200, "T",
         "…前 200 字… 点击阅读全文 … 一、回顾 … 五、风险提示 …", "blocked"),
    ]
    # ⭐⭐ 反向断言（本仓「修一类要全文复查」）：模板串**不得**再出现在反面集里
    tmpl = [w for w in NEG_TRUNCATION if ("返回搜狐" in w or "查看TA的文章" in w)]
    if tmpl:
        print("  ⛔ 反面集里混进了【站点模板】（不是页面自陈）：%s" % tmpl)
        bad_assert = 1
    else:
        print("  ✅ 反面集里无站点模板串（搜狐那两条已删）")
        bad_assert = 0
    bad = bad_assert
    for desc, http, title, text, want in cases:
        got = classify(http, title, text)["status"]
        flag = "✅" if got == want else "⛔"
        if got != want:
            bad += 1
        print("  %s %-46s want=%-10s got=%s" % (flag, desc, want, got))
    print("自证：%d/%d 通过" % (len(cases) - bad, len(cases)))
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="")
    ap.add_argument("--selftest", action="store_true",
                    help="⭐ 拿已知该红的样本喂一遍（证明会红）")
    ap.add_argument("--no-net", action="store_true",
                    help="⚠ 不联网，只把【分类规则】打出来（用于人读判据）")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    print("分类器 %s · 反面证据 %d 条 · 正面证据 A %d 条 / B 收尾节 %d 种"
          % (VERSION, len(NEG_TRUNCATION), len(POS_FULLTEXT_END), len(POS_TAIL_SECTIONS)))
    srcs = read_sources()
    if len(srcs) != 6:
        print("⛔ 读序表里抽到 %d 条（应为 6）⇒ 表结构变了，先核 `%s`" % (len(srcs), DOC.name))
        return 2
    if a.no_net:
        for sid, title, url in srcs:
            print("  %s %s" % (sid, title[:40]))
        return 0

    force_ipv4()
    rows = []
    for sid, title, url in srcs:
        rec = {"id": sid, "title": title, "url": url}
        try:
            http, page_title, html, raw = fetch(url)
            text = strip_tags(html)
            rec.update(http=http, bytes=len(raw),
                       sha256=hashlib.sha256(raw).hexdigest()[:16],
                       page_title=page_title, textlen=len(text))
            rec.update(classify(http, page_title, text))
            rec["tail_200"] = text[-200:]
        except Exception as e:  # noqa: BLE001
            rec.update(http=0, status="unverified", err="%s: %s" % (type(e).__name__, str(e)[:120]))
        rows.append(rec)
        print("  %-3s %-9s http=%-4s bytes=%-8s textlen=%-6s neg=%s pos=%s last_sec=%r"
              % (sid, rec["status"], rec.get("http"), rec.get("bytes"),
                 rec.get("textlen"), rec.get("neg"), rec.get("pos_end") or rec.get("pos_tail"),
                 rec.get("last_section")))

    n_ok = sum(1 for r in rows if r["status"] == "ok")
    n_bl = sum(1 for r in rows if r["status"] == "blocked")
    print("\n合计：ok=%d · blocked=%d · unverified=%d（共 %d）" % (n_ok, n_bl, len(rows) - n_ok - n_bl, len(rows)))
    if a.json_out:
        p = pathlib.Path(a.json_out)
        p.write_text(json.dumps({"version": VERSION, "rows": rows}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        print("✅ JSON ⇒ %s" % a.json_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
