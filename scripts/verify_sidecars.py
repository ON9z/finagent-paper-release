# -*- coding: utf-8 -*-
r"""旁挂哈希总账：全仓 `*.sha256` 逐条核，并且**区分**「漂移后已重钉」与「漂移后没人管」。

═══ 为什么要有这一件 ═══
`scripts/mc4_decision_gate.py::load_policy` 的 docstring 逐字写着：
  「⚠ 冻结必须住在【自动通路】上，否则等于不存在。」
它**只为判决计划**实现了这条。而 2026-10-26 实测：`docs/mc4-ruler240-prereg-20261017.sha256`
钉的 6 件里 **3 件已经变了**，其中 **2 件全仓没有任何地方用新值重钉过**
（`logs/tmp/_mc4/_chain_four_arms.sh`、`logs/tmp/_mc4/hard_ruler_v3/META.json`）。
⇒ 同一条规矩只落在一个地方（准则 17 / 23：半个修复比没有更误导）。

═══ 两个格式（⛔ 不自己发明第三个）═══
1. **多行**：`<64-hex>  <path>` 每行一条（ruler240 / 各 prereg）
2. **单值**：文件里只有 `<64-hex>`，靠**命名**指对象：`<目标文件名>.sha256`
   （`mc4_decision_gate.py:251` 就是这么找的：`p.with_name(p.name + ".sha256")`）

═══ 判决三值（⚠ 三值必须分开，⛔ 不许合并成「红/绿」）═══
- ✅ ok                 —— 现在就相等
- ⚠ superseded         —— 变了，但**别处**有旁挂用【当前值】重钉过（换钉，不是丢钉）
- ⛔ drifted-unpinned  —— 变了，且全仓没有任何旁挂记着当前值 ⇒ **这件东西现在是自由漂的**
- ?  unjudgeable       —— 旁挂解析不出对象（例：单值旁挂但同目录无同名文件）⇒ ⛔ 不算通过

用法：python -X utf8 scripts/verify_sidecars.py [--json 输出路径]
rc: 0 = 无 ⛔ 且无 ? · 1 = 有 ⛔ drifted-unpinned · 2 = 有 ? unjudgeable（⚠ 也非零：判不了 ≠ 通过）
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
HEX64 = re.compile(r"^[0-9a-f]{64}$")
LINE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$")


def sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def norm(p: pathlib.Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def parse_sidecar(sp: pathlib.Path) -> tuple[list[tuple[str, pathlib.Path]], list[str], str]:
    """返回 ([(期望哈希, 目标路径)], [解析不了的原始行], 形态)。

    ⚠ 三条实测格式（⛔ 不发明第四个）：
      1. `<64hex>  <path>`      —— path **相对旁挂自己的目录**（实测 `evals/frozen/mc4_exam_v3/`）
      2. `<64hex>`              —— 单值，对象靠命名：去掉 `.sha256`（== `mc4_decision_gate.py:251`）
      3. `key=value` 附注行     —— ⛔ 不是条目（实测 `_readout_expa_p1p4_20261022.py.sha256`）
    """
    txt = sp.read_text(encoding="utf-8", errors="replace")
    rows, junk = [], []
    for ln in txt.splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        m = LINE.match(s)
        if m:
            rows.append((m.group(1).lower(), pathlib.Path(m.group(2).strip())))   # ⚠ 保留原样，不拼基
            continue
        if HEX64.match(s.lower()):
            # 单值：对象靠命名（== `mc4_decision_gate.py:251` 的规则）
            rows.append((s.lower(), pathlib.Path(sp.name[: -len(".sha256")])))
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", s):
            continue                      # 附注（frozen_at_utc=… / bytes=…）
        junk.append(s)                     # ⚠ 解析不了 ⇒ 单独计数，⛔ 不静默丢、也⛔ 不塞进「判不了」
    return rows, junk, ("multi" if len(rows) > 1 else "single")


_BYNAME: dict[str, list[pathlib.Path]] | None = None


def by_name(name: str) -> list[pathlib.Path]:
    """全仓按**文件名**索引（惰性建一次；⚠ 与「试到哈希匹配」无关）。"""
    global _BYNAME
    if _BYNAME is None:
        _BYNAME = {}
        for p in ROOT.rglob("*"):
            if p.is_file() and ".git" not in p.parts:
                _BYNAME.setdefault(p.name, []).append(p)
    return _BYNAME.get(name, [])


def locate(raw: pathlib.Path, sp: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    """⭐ 三条**声明**规则，⛔ 绝不「试到哈希匹配为止」（那会让判据恒真）。

    ① 绝对路径原样  ② 仓库根  ③ 旁挂目录  —— 实测两种基准都在用
    （`mc4-ruler240-prereg-*.sha256` 相对仓库根；`evals/frozen/mc4_exam_v3/` 相对旁挂目录）。
    ④ 都没有 ⇒ 按**唯一同名文件**推断（⚠ 旁挂没写目录的补救；判据见 main 里的不对称处理）
    ⚠ ②③ 同时存在 ⇒ 判「有歧义」并列出，⛔ 不静默挑一个。
    """
    if raw.is_absolute():
        return (raw, "abs") if raw.is_file() else (None, "绝对路径但文件不在")
    cands = [ROOT / raw, sp.parent / raw]
    uniq = []
    for c in cands:
        if c not in uniq:
            uniq.append(c)
    hit = [c for c in uniq if c.is_file()]
    if len(hit) == 1:
        return hit[0], ("仓库根" if hit[0] == uniq[0] else "旁挂目录")
    if len(hit) > 1:
        return None, "⚠ 有歧义：两处都存在 ⇒ " + " | ".join(str(h) for h in hit)
    same = by_name(raw.name)
    if len(same) == 1:
        return same[0], "唯一同名(推断)"
    if len(same) > 1:
        return None, "同名文件 %d 个 ⇒ 认不出是哪一个" % len(same)
    return None, "两处都没有（仓库根 / 旁挂目录），且全仓无同名文件"


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    sides = sorted(p for p in ROOT.rglob("*.sha256") if ".git" not in p.parts)
    # ⚠ 先把**所有**旁挂里的哈希收成全集：判断「是否已重钉」要用它（⛔ 不能用文本 grep 猜）
    pinned: dict[str, set[str]] = {}       # 目标相对路径 -> 被记过的哈希集合
    entries: list[tuple[pathlib.Path, str, pathlib.Path | None, str]] = []
    junk: list[tuple[pathlib.Path, str]] = []
    for sp in sides:
        rows, bad, _shape = parse_sidecar(sp)
        for s in bad:
            junk.append((sp, s))
        for want, tgt in rows:
            real, why = locate(tgt, sp)
            key = norm(real) if real else norm(tgt)
            entries.append((sp, want, real if real else tgt, why))
            pinned.setdefault(key, set()).add(want)

    ok, superseded, drifted, unjudge = [], [], [], []
    inferred_ok = []
    for sp, want, tgt, why in entries:
        if why not in ("仓库根", "旁挂目录", "abs", "唯一同名(推断)"):
            unjudge.append((sp, want, tgt, why))
            continue
        got = sha(tgt)
        if got == want:
            ok.append((sp, tgt))
            if why == "唯一同名(推断)":
                inferred_ok.append((sp, tgt))
            continue
        if why == "唯一同名(推断)":
            # ⭐ 不对称判据：靠推断定位时，哈希不符**分不清**「文件漂了」与「我认错对象」
            unjudge.append((sp, want, tgt, "⚠ 推断定位但哈希不符 ⇒ 判不了是漂移还是认错对象"))
            continue
        key = norm(tgt)
        others = sorted(h for h in pinned.get(key, set()) if h == got)
        rec = (sp, tgt, want, got)
        (superseded if others else drifted).append(rec)

    print("旁挂文件 %d 个 · 条目 %d 条 · 解析不了的行 %d 条" % (len(sides), len(entries), len(junk)))
    print("  ✅ ok                %d" % len(ok))
    print("  ⚠ superseded        %d（变了，但别处已用当前值重钉 ⇒ 换钉）" % len(superseded))
    print("  ⛔ drifted-unpinned %d（变了，且**没有任何**旁挂记着当前值）" % len(drifted))
    print("  ?  unjudgeable      %d（目标**按声明规则**定位不到 ⇒ ⛔ 不等于通过）" % len(unjudge))
    if inferred_ok:
        print("  ⚠ 其中 %d 条**靠唯一同名文件推断**才定位到（旁挂没写目录；⚠ 哈希相等才算 ✅）"
              % len(inferred_ok))

    if drifted:
        print("\n⛔ 自由漂移的件（这些文件现在的字节**不受任何旁挂约束**）：")
        seen = set()
        for sp, tgt, want, got in drifted:
            if norm(tgt) in seen:
                continue
            seen.add(norm(tgt))
            print("   · %-58s\n     旁挂 %-46s 记 %s… · 现在 %s…"
                  % (norm(tgt)[-58:], norm(sp)[-46:], want[:16], got[:16]))
    if superseded:
        print("\n⚠ 已重钉（换过钉，不是丢钉）：")
        seen = set()
        for sp, tgt, want, got in superseded:
            if norm(tgt) in seen:
                continue
            seen.add(norm(tgt))
            print("   · %-46s %s… → %s…（重钉在 %s）"
                  % (norm(tgt)[-46:], want[:12], got[:12], norm(sp)[-34:]))
    if unjudge:
        print("\n? 判不了（⚠ 「判不了」⛔ 不等于通过；⚠ 也⛔ 不是缺件：旁挂**没写目录**）:")
        for sp, want, tgt, why in unjudge:
            print("   · 旁挂 %-50s 写的是 %-28s ⇒ %s" % (norm(sp)[-50:], norm(tgt)[-28:], why))
    if junk:
        print("\n⛔ 旁挂里解析不了的行（⚠ 这是旁挂自身的缺陷，⛔ 不是「没条目」）：")
        for sp, s in junk:
            print("   · %-46s %s" % (norm(sp)[-46:], s[:60]))

    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({
            "sidecars": [norm(s) for s in sides],
            "ok": [[norm(x), norm(y)] for x, y in ok],
            "superseded": [[norm(x), norm(y), w, g] for x, y, w, g in superseded],
            "drifted_unpinned": [[norm(x), norm(y), w, g] for x, y, w, g in drifted],
            "unjudgeable": [[norm(x), norm(y), why] for x, y, _w, why in unjudge],
            "unparsed_lines": [[norm(x), s] for x, s in junk],
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("\n落盘 %s" % a.json)

    if drifted or junk:
        return 1
    if unjudge:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
