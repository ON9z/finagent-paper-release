# -*- coding: utf-8 -*-
"""广发金工研报【正文】抓取（账本 `K1`）—— 可复跑，⛔ 不绕任何反爬。

## 为什么是这个设计（全部由 2026-09-27 实测校准，⛔ 不是照抄）

⭐ **通路矩阵（★ = 本文采用的）**：
  ★ **`www.sohu.com/a/<id>_121118711`** —— 广发金工研报的**全文转载号**，**公开可抓、无需 JS**。
    实测：7,731 / 8,752 / 7,304 字符，且**含分析师署名**（「广发证券首席金工分析师 安宁宁」）
    ⇒ ⭐ **是原报告正文，⛔ 不是摘要** ✓
  · `stock.10jqka.com.cn` 转载页 ⇒ ⚠ **只给摘要**（1,910 字符）
  · ⛔ `weixin.sogou.com` 的 `/link?url=` 跳转 ⇒ 含 `antispider` ⇒ ⭐ **本脚本不碰它** ✓
  · ⛔ `hibor.com.cn/repinfodetail_*` ⇒ 101 字节（空）

⭐ **枚举（找文章 URL）的两种办法，各有其限**：
  ① `sogou.com/web?query=<标题关键词>` ⇒ ✅ 能拿到**标题 + sohu URL**，
     ⚠ **但会限频**（实测：同一查询**几分钟内**从「命中 10 条」掉到 **0 条**）
     ⇒ ⭐ **判据：0 条时先问「是限频还是真没有」** —— ⛔ 不许读成「不存在」；
  ② 已知 URL 直接抓 ⇒ ⭐ **最稳**（本脚本的 `--url`）。

## ⚠ 本脚本【不做】的事

  ⛔ 不绕反爬（遇到 `antispider`/验证页 ⇒ **记下来并停**，⛔ 不换招式硬打）
  ⛔ 不假装「抓到标题 = 抓到正文」——⭐ 两者是**不同的对象**，本脚本**分别报告**
  ⛔ 不把「搜索返回 0」写成「文章不存在」

## 用法

    python scripts/_gf_quant_pull.py --url https://www.sohu.com/a/XXXX_121118711
    python scripts/_gf_quant_pull.py --list          # 只列已登记的文章（不联网）
    python scripts/_gf_quant_pull.py --fetch-known   # 抓登记表里全部（⭐ 带限速）
"""
from __future__ import annotations

import argparse
import gzip
import pathlib
import re
import sys
import time
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gf_quant_triage as _T          # ⭐ 全文/非全文的权威判据（⚠ 只有那一处，⛔ 不在这里再长一个）

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "gf-quant-articles"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
SLEEP = 2.0          # ⚠ 站间/篇间限速（⛔ 别调小 —— 本仓有被封的先例）

# ⭐ 已实测【可抓】的文章（2026-09-27 一手）。
# ⚠⚠ 2026-09-30 —— **下面那个 `cls` 列是【遗留标签】，⛔ 别信它**：
#   ⭐ 它按 `K1` 的**旧**判据三分（`level2` / `alpha_monthly` / `other`），
#   ⛔ **而那个旧判据（三类）已经【被删除】**（第三类对象不成立，见账本 `K1` 格内 2026-09-29 的裁定）✓
#   ⛔ 且 `cls` 是**按标题形状手打**的（于是 `level2` 那条被标成 `partial`）——
#   ⭐ **那就是本仓已判错的「按形状判」**（`K5`，独立重跑两轮点名）✓
#   ⚠ **本条目的权威分类现在在 `scripts/gf_quant_triage.py`**（判「全文 / 自陈非全文 / 未核」）⇒
#   ⭐ **要判这篇文章算什么，跑那个脚本；⛔ 不要读这一列** ✓
#   ⚠ 而本 `KNOWN` 列表**只剩一个用途**：⭐ 「这几篇是可抓的」这份**实测清单**（用于喂靶）✓
KNOWN = [
    ("a/849190213_121118711", "股价预测之多模态多尺度", "other"),
    ("a/848442587_121118711", "牛市中的市价订单与相关因子", "level2(partial)"),
    ("a/809689077_121118711", "订单维度解耦的22个长短单因子", "level2(partial)"),
    ("a/845012989_121118711", "CTA产品及策略回顾与2025年一季度展望", "other"),
    ("a/893385048_121118711", "各因子持续有效：Alpha因子跟踪月报（2025年4月）", "alpha_monthly(short)"),
]


def _get(url: str) -> str:
    r = urllib.request.Request(url, headers=UA)
    raw = urllib.request.urlopen(r, timeout=25).read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", "replace")


def _body(html: str) -> str:
    b = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    b = re.sub(r"(?s)<[^>]+>", " ", b)
    return re.sub(r"\s+", " ", b).strip()


def fetch(url: str) -> dict:
    """抓一篇 ⇒ {title, body, chars, signed, blocked}。⛔ 不把「被挡」当「没有」。"""
    h = _get(url)
    m = re.search(r"<title>([^<]+)</title>", h)
    b = _body(h)
    blocked = any(k in h for k in ("antispider", "安全验证")) or len(b) < 200
    return {"url": url, "title": (m.group(1) if m else "?"), "body": b,
            "chars": len(b), "signed": "安宁宁" in b, "blocked": blocked}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--fetch-known", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()

    if a.list:
        print("=== 已登记（⚠⚠ **第一列**是【遗留标签】，按【已删除的旧三类判据】手打 ⇒ ⛔ 别读它）===")
        print("    ⭐ 要判这几篇算什么 ⇒ 跑 scripts/gf_quant_triage.py（它是全文/非全文的权威判据）")
        for slug, title, cls in KNOWN:
            print("  %-14s %-42s %s" % (cls, title[:42], slug))
        return 0

    todo = []
    if a.url:
        todo.append((a.url, "", "adhoc"))
    if a.fetch_known:
        todo += [("https://www.sohu.com/" + s, t, c) for s, t, c in KNOWN]
    if not todo:
        print("⚠ 没给 --url / --fetch-known；用 --list 看已登记", file=sys.stderr)
        return 2

    d = pathlib.Path(a.out)
    d.mkdir(parents=True, exist_ok=True)
    for url, title, cls in todo:
        try:
            r = fetch(url)
        except Exception as e:                      # noqa: BLE001
            print("  ⛔ %s ⇒ %s: %s" % (url[-24:], type(e).__name__, str(e)[:60]))
            time.sleep(SLEEP)
            continue
        # ⚠⚠ 2026-09-30 修（**`K5`** —— 独立重跑**两轮**都点名的同一条）：
        #   ⛔ 原判据是**长度阈值**（`chars > 3000` ⇒ 「⭐ 完整」）—— ⭐ **那正是本仓禁的「按形状判」** ✓
        #   ⭐ 而它的【另一半】是 `KNOWN` 里那几个**按标题形状手打**的 `cls` 标签（见文件上方）✓
        #   ⇒ ⭐ 本笔改成**委托给权威分类器** `gf_quant_triage.classify()`
        #     （⭐⭐ 常量即量具：全文/非全文的判据**只有那一处**，⛔ 不在这里再长一个）✓
        _c = _T.classify(0 if r["blocked"] else 200, r["title"], r["body"])
        flag = {"ok": "⭐ 全文", "blocked": "⛔ 自陈非全文",
                "unverified": "⚠ 未核"}.get(_c["status"], "⚠ 未核")
        print("  %-14s %-14s %5d 字符  署名=%s  %s"
              % (cls, flag, r["chars"], "有" if r["signed"] else "无", r["title"][:50]))
        if not r["blocked"]:
            # ⚠⚠ 2026-09-27 修：原来写 ，而本仓  有 
            #   ⇒ ⭐ **产出根本不进库**（「看着已交付实则不在库里」那个坑）。
            #   ⇒ 改用 （⛔ 不动 .gitignore —— 那条ignore对别的 .txt 是**对的**）。
            f = d / (url.rsplit("/", 1)[-1].replace("/", "_") + ".md")
            f.write_text(r["title"] + "\n\n" + r["body"], encoding="utf-8")
        time.sleep(SLEEP)                           # ⚠ 限速
    print("\n⚠ 落盘目录：%s · ⛔ 本脚本不绕反爬；遇到被挡 ⇒ 记下来并停" % d)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
