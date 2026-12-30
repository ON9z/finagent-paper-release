# -*- coding: utf-8 -*-
r"""判据：**产物自述的样本量/判据形状，与它自己的读数是否一致**（`评测/课程` 面）。

═══ 为什么要有这一件 ═══
2026-10-26 实测到三件事，全都不是"模型错"，是**产物把自己的读数写成了另一个量**：

  L1  `kind` / `scale_warning` 里的 `N=32` 是**写死的字面量** —— 352 件产物写着 N=32，
      而 `n == 32` 的产物 **0 件**（实际题数 1–1902，21 种）。
      ⇒ 一件 n=1902 的产物自称「N=32 … ⛔ 这不是泛化」，唯一的有效证据被自己的标签否掉。

  L2  日志 `S(臂) = n/32` 是**第三处**同一个字面量（`scripts/mc4_probe_eval.py` 的 print）。
      2026-10-26 16:27 的 30 题跑打了 `2/32`，产物里是 `n_ok=2, n=30`。

  L3  多字段任务用**题级全对**判据时，`p_题 = p_字段^k` 会把差距指数放大：
      同一份产物逐字段 237/300 = **79.0%**，题级全对只有 **2/30 = 6.7%**。
      ⇒ 只报题级数而不同时报 `k` 与逐字段率，读者**无法区分「模型退化」与「判据放大」**。

═══ ⚠ L3 的一次自我订正（2026-10-26，本文件第一版是错的）═══
第一版写的是：「`k` 从产物结构上**不可能**推出（判据只报第一个错的字段名）⇒ L3 恒为**判不了**」
⇒ 于是 81 件被倒进「不可判」桶。**这是错的**，错在我**只看了产物、没看语料**（准则 24）：
`evals/**/*.jsonl` 与 `logs/tmp/_mc4/**/*.jsonl` 里的 `criteria.fields` **就是** k（字段名→期望值）。
实测索引：**10452 个 id · k 取值冲突 0 个**；356 件产物里 **277 件可定 k**（k=1 的 14 件是**对照**，
必须判绿；k>1 的 263 件可判），**79 件真判不了**（id 不在任何语料里）。
⇒ ⭐ 判据的正确来源是**产生这个数的那个地方**，⛔ 不是我的推断。

═══ 三值 ⛔ 判不了 ≠ 通过 ═══
  GREEN(rc=0)     没有一条 L1/L3 违规
  RED(rc=1)       至少一条违规（逐条打出来，并打出**分母**）
  UNJUDGED(rc=2)  扫不到任何可判对象（例如目录为空）—— ⚠ 这**不是**绿

═══ 自证（准则 10）═══
`--selftest` 用内建夹具跑同一套判据，**每一腿只改一个变量**：
  A  已知坏：`kind` 写 `N=32`、实际 30 题、k=10              ⇒ **必须 RED**
  A' A 删掉那一句 `N=32`（k=10 且**有**逐字段率）            ⇒ **必须 GREEN**（证 L1 不是恒红）
  A''A 加逐字段率但**保留** `N=32`                            ⇒ **必须 RED**（证 L1 独立于 L3）
  B  k=**1** 的干净件（无字面量、无逐字段率）                ⇒ **必须 GREEN**（⚠ 对照：k=1 不许被误伤）
  C  边界：`detailed` 为空                                    ⇒ **必须 UNJUDGED**
  D  k=10 且**有**逐字段率                                    ⇒ **必须 GREEN**
  E  k=10 且**无**逐字段率                                    ⇒ **必须 RED**（L3）
  F  id 不在任何语料里                                        ⇒ **必须 UNJUDGED**（⛔ 不是 RED，⛔ 不是 GREEN）
  G  同一 id 在语料里 k 冲突（{1,2}）                          ⇒ **必须 UNJUDGED**

用法：
  python -X utf8 scripts/_lifecycle_judge_artifact_label_20261026.py            # 真扫
  python -X utf8 scripts/_lifecycle_judge_artifact_label_20261026.py --selftest  # 自证
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
try:
    from mc4_identity import is_scaffold_relpath as _is_scaffold
except Exception:                                    # 取不到就退化成"不过滤"，但要说出来
    def _is_scaffold(_rel: str) -> bool:             # noqa: D103
        return False
    _SCAFFOLD_OK = False
else:
    _SCAFFOLD_OK = True

H = ROOT / "logs" / "tmp" / "_mc4"
SIZE_LITERAL = re.compile(r"\b[Nn]\s*=\s*(\d+)\b")
K_ROOTS = (ROOT / "evals", H)                        # ⭐ k 的权威来源（⛔ 不是产物）

# L3 的「判不了」清单（id 在语料里查不到 k / k 冲突）—— ⛔ 不进违规，也 ⛔ 不算通过
_L3_UNJUDGED: list[tuple[str, str]] = []


# --------------------------------------------------------------------------- k 索引
def build_k_index(roots=K_ROOTS) -> tuple[dict[str, set[int]], int]:
    """`id -> {k}`，k = `criteria.fields` 的字段数（dict 或 list 都算）。

    ⚠ 记下这一步踩过的坑：`criteria.fields` 在 `mc4_abstain_v1` 里是 **dict**
      （`{"industry": "公用事业"}`，字段名→期望值），我第一版按 `list` 判 ⇒ 索引 0 条，
      而**空索引看起来就像「语料里没有 k」**（准则 7：否定结论必须换通路复核）。
    """
    idx: dict[str, set[int]] = {}
    nfiles = 0
    for base in roots:
        if not base.exists():
            continue
        for p in base.rglob("*.jsonl"):
            rel = str(p.relative_to(ROOT)).replace("\\", "/")
            if _is_scaffold(rel):
                continue
            nfiles += 1
            try:
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            except Exception:
                continue
            for ln in lines:
                if not ln.strip():
                    continue
                try:
                    j = json.loads(ln)
                except Exception:
                    continue
                if not isinstance(j, dict) or not j.get("id"):
                    continue
                c = j.get("criteria")
                f = c.get("fields") if isinstance(c, dict) else None
                if isinstance(f, (list, dict)) and f:
                    idx.setdefault(str(j["id"]), set()).add(len(f))
    return idx, nfiles


def resolve_k(rows: list, kmap: dict[str, set[int]]) -> tuple[int | None, str]:
    """这份产物的 k。返回 (k, 判不了的原因)；k=None ⇒ 判不了（⛔ 不是 1）。"""
    ids = {str(r.get("id")) for r in rows if isinstance(r, dict) and r.get("id")}
    if not ids:
        return None, "产物行里没有 id"
    hits = [kmap[i] for i in ids if i in kmap]
    if not hits:
        return None, "id 不在任何语料里（%d 个 id 全部查不到）" % len(ids)
    if any(len(h) > 1 for h in hits):
        return None, "同一 id 在语料里 k 冲突（%s）" % sorted(
            {k for h in hits if len(h) > 1 for k in h})
    ks = {next(iter(h)) for h in hits}
    if len(ks) != 1:
        return None, "这份产物内部 k 不一致（%s）" % sorted(ks)
    return ks.pop(), ""


# --------------------------------------------------------------------------- 判据
def n_items(doc: dict) -> int:
    """产物的真实题数 —— **取 detailed 各臂的最大值**（⛔ 不用 assets 里自述的数）。"""
    det = doc.get("detailed") or {}
    best = 0
    for rows in det.values():
        if isinstance(rows, list):
            best = max(best, len(rows))
    return best


def all_rows(doc: dict) -> list:
    out = []
    for rows in (doc.get("detailed") or {}).values():
        if isinstance(rows, list):
            out.extend(r for r in rows if isinstance(r, dict))
    return out


def has_field_rate(doc: dict) -> bool:
    return any(doc.get(k) for k in ("field_rate", "fields_ok", "per_field", "k_fields"))


def judge_doc(rel: str, doc: dict, kmap: dict[str, set[int]]) -> list[str]:
    """返回违规清单；空列表 = 通过（⚠ 但「L3 判不了」是第三条路，见 _L3_UNJUDGED）。"""
    v: list[str] = []
    n = n_items(doc)
    if n == 0:
        return v                                     # 交由调用方归为「不可判」

    # ---- L1：自述样本量字面量 vs 真实题数 ----
    for key in ("kind", "scale_warning"):
        txt = str(doc.get(key) or "")
        for m in SIZE_LITERAL.finditer(txt):
            lit = int(m.group(1))
            if lit != n:
                v.append("L1 %s 写 N=%d，而 detailed 实际 %d 题（%s:%s）"
                         % (key, lit, n, rel, key))
                break                                # 同一字段只报一次

    # ---- L3：k>1 的题级数必须配 k 与逐字段率 ----
    k, why = resolve_k(all_rows(doc), kmap)
    if k is None:
        _L3_UNJUDGED.append((rel, why))              # ⛔ 不进 v：判不了不是违规
    elif k > 1 and not has_field_rate(doc):
        v.append("L3 k=%d 字段/题，却只报题级数、无逐字段率（%s）"
                 " ⇒ 该数被 p_题=p_字段^k 指数放大，⛔ 不可与 k=1 的分数横比" % (k, rel))
    return v


def scan(root: pathlib.Path, kmap: dict[str, set[int]]):
    """返回 (可判件数, 不可判件数, 违规清单, 不可判路径)。"""
    judged = unjudged = 0
    viol: list[str] = []
    unj: list[str] = []
    for p in sorted(root.rglob("*.json")):
        rel = str(p.relative_to(root)).replace("\\", "/")
        if _is_scaffold(rel):
            continue
        try:
            if p.stat().st_size > 40 * 1024 * 1024:
                continue
            doc = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not (isinstance(doc, dict) and isinstance(doc.get("detailed"), dict)):
            continue
        if n_items(doc) == 0:
            unjudged += 1
            unj.append(rel)
            continue
        judged += 1
        viol.extend(judge_doc(rel, doc, kmap))
    return judged, unjudged, viol, unj


def _oklist(d, depth: int = 0):
    """在别的形状里找「逐题 ok 列表」（`details`/`items`/`rows`/`per_item`…）。"""
    if depth > 2:
        return None
    if isinstance(d, list):
        if d and all(isinstance(x, dict) for x in d) and any("ok" in x for x in d[:5]):
            return d
        return None
    if isinstance(d, dict):
        for v in d.values():
            r = _oklist(v, depth + 1)
            if r:
                return r
    return None


def _count_other_shapes(root: pathlib.Path) -> tuple[int, int]:
    """返回 (别的形状的评分产物件数, 其中顶层无 `kind` 的件数)。

    ⚠ 这是**分母**，⛔ 不是判据：这些产物本判据判不了，但**不能当成不存在**。
    """
    tot = nokind = 0
    for p in sorted(root.rglob("*.json")):
        rel = str(p.relative_to(root)).replace("\\", "/")
        if _is_scaffold(rel):
            continue
        try:
            if p.stat().st_size > 40 * 1024 * 1024:
                continue
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict) or isinstance(d.get("detailed"), dict):
            continue
        if _oklist(d) is None:
            continue
        tot += 1
        nokind += int("kind" not in d)
    return tot, nokind


# --------------------------------------------------------------------------- 自证
def _fixture_doc(n: int, kind: str, why: str = "字段全对", **extra) -> dict:
    rows = [{"id": "q%d" % i, "ok": i == 0, "why": why} for i in range(n)]
    d = {"kind": kind, "detailed": {"R_nf4": rows}}
    d.update(extra)
    return d


def selftest() -> int:
    K10 = {"q%d" % i: {10} for i in range(30)}       # 十字段
    K1 = {"q%d" % i: {1} for i in range(30)}         # 单字段（对照）
    KX = {"q%d" % i: {1, 2} for i in range(30)}      # 冲突
    EMPTY: dict = {}

    LIT = "训练集拟合门禁（⚠ 评测集 = 训练集，N=32；⛔ 这不是泛化）"
    F = "字段 '股1': 期望 '电力设备' 实得 '电力'"
    cases = []                                       # (label, doc, kmap, want)

    cases.append(("A  k=10 + kind 写 N=32（已知坏）", _fixture_doc(30, LIT, why=F), K10, "RED"))
    cases.append(("A' A 删掉 N=32、有逐字段率 ⇒ 必须转绿",
                  _fixture_doc(30, "留出集评测", why=F, field_rate={"R_nf4": 0.79}), K10, "GREEN"))
    cases.append(("A'' A 加逐字段率但保留 N=32 ⇒ 必须仍红",
                  _fixture_doc(30, LIT, why=F, field_rate={"R_nf4": 0.79}), K10, "RED"))
    cases.append(("B  ⚠对照 k=1、无逐字段率 ⇒ 不许被误伤",
                  _fixture_doc(30, "留出集评测", why="字段 'industry': 期望 'A' 实得 'B'"), K1, "GREEN"))
    cases.append(("C  detailed 为空",
                  {"kind": "x", "detailed": {}}, K10, "UNJUDGED"))
    cases.append(("D  k=10 且有逐字段率 ⇒ 必须绿",
                  _fixture_doc(30, "留出集评测", why=F, field_rate={"R_nf4": 0.79}), K10, "GREEN"))
    cases.append(("E  k=10 且无逐字段率 ⇒ 必须红（L3）",
                  _fixture_doc(30, "留出集评测", why=F), K10, "RED"))
    cases.append(("F  id 不在任何语料里 ⇒ 必须判不了",
                  _fixture_doc(30, "留出集评测", why=F), EMPTY, "UNJUDGED"))
    cases.append(("G  同一 id 的 k 冲突 ⇒ 必须判不了",
                  _fixture_doc(30, "留出集评测", why=F), KX, "UNJUDGED"))

    fail = 0
    for label, doc, kmap, want in cases:
        _L3_UNJUDGED.clear()
        if n_items(doc) == 0:
            got, detail = "UNJUDGED", "detailed 为空"
        else:
            v = judge_doc("<fixture>", doc, kmap)
            k, why = resolve_k(all_rows(doc), kmap)
            if v:
                got, detail = "RED", v[0]
            elif k is None:
                got, detail = "UNJUDGED", why
            else:
                got, detail = "GREEN", "k=%d 无违规" % k
        ok = (got == want)
        print("%s %-42s 期望=%-9s 实得=%-9s %s"
              % ("[OK]" if ok else "[XX]", label, want, got, detail[:78]))
        if not ok:
            fail += 1
    print("\n%s 自证 %d/%d" % ("[OK]" if fail == 0 else "[XX]", len(cases) - fail, len(cases)))
    return 0 if fail == 0 else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()

    if not H.exists():
        print("UNJUDGED：扫描根不存在 %s" % H)
        return 2
    kmap, nfiles = build_k_index()
    print("扫描根：%s" % H)
    print("脚手架谓词：%s" % ("mc4_identity.is_scaffold_relpath" if _SCAFFOLD_OK else "!! 退化（未过滤）"))
    print("k 索引（⭐ 来自语料 criteria.fields，⛔ 不是产物）：%d 个 id / %d 个 jsonl"
          % (len(kmap), nfiles))
    if not kmap:
        print("\nUNJUDGED —— k 索引为空 ⇒ L3 全程判不了。⚠ 这不等于通过。")
        return 2

    judged, unjudged, viol, unj = scan(H, kmap)
    l1 = [x for x in viol if x.startswith("L1")]
    l3 = [x for x in viol if x.startswith("L3")]
    print("可判 %d 件 · 不可判 %d 件（detailed 为空）" % (judged, unjudged))

    # ⭐ 分母必须打出来（否则「L3 违规 263 条」会被读成「263 件都坏了」而不知道总盘）
    print("  L1（自述样本量 vs 真实题数）**违规**：%d 条 / 分母 %d 件" % (len(l1), judged))
    print("  L3（k>1 却无逐字段率）      **违规**：%d 条 / 分母 %d 件" % (len(l3), judged))
    print("  L3 **⛔ 判不了**（id 查不到 k 或 k 冲突）：%d 件 / 分母 %d 件"
          % (len(_L3_UNJUDGED), judged))
    if _L3_UNJUDGED:
        reasons: dict[str, int] = {}
        for _rel, w in _L3_UNJUDGED:
            key = w.split("（")[0]
            reasons[key] = reasons.get(key, 0) + 1
        for key, cnt in sorted(reasons.items(), key=lambda kv: -kv[1])[:4]:
            print("      %-40s %d 件" % (key, cnt))

    for x in (l1 + l3)[:10]:
        print("    - " + x)
    if len(l1) + len(l3) > 10:
        print("    …（共 %d 条，此处只列前 10）" % (len(l1) + len(l3)))

    # ⭐ 分母的第二半：还有多少「评分产物」是**别的形状**、因此本判据对它们**不适用**
    #   ⚠ 不打出这一行 ⇒ 上面的 356 会被读成「盘上全部产物」（准则 23：判据该用在哪几处要枚举）
    other_shape, other_nokind = _count_other_shapes(H)
    print("  ⚠ 分母第二半：另有 **%d 件**评分产物是别的形状（`details`/`items`/`rows`/`per_item`），"
          "其中 **%d 件顶层没有 `kind`** ⇒ L1 对它们**不适用**（⛔ 不是通过）"
          % (other_shape, other_nokind))

    if judged == 0:
        print("\nUNJUDGED —— 没有可判对象。⛔ 这不算通过。")
        return 2
    if viol:
        print("\nRED —— 判据不成立（见上）")
        return 1
    print("\nGREEN —— 没有违规")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
