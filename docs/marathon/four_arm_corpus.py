# -*- coding: utf-8 -*-
"""四臂（M1′ 顺序臂）语料生成器 —— **CPU · 确定性 · 只读冻结件 · 只写新目录**。

═══ 它自己声明的规矩（准则 19：改它/断言它之前先读这段）═══
· **输入**：`logs/tmp/_mc4/magnet_corpus_v2/tasks.jsonl`（**1212 行** · 369100 B · sha256 `d5831955f36a…`）——⛔ 只读。
· **公式**：`A5-llm-instantiation.md §4.1` 逐字，**不另写**：
      `F(L) = head[:871 − 16L] + block + head[871 − 16L:]`，`L ∈ {0, 16, 31, 48}`
  `head` = 前 871 行 · `block` = 末 341 行（`build_perm` **直接 import** 自
  `a5_llm_instantiation.py:397`，⛔ 本件不复写公式 ⇒ 口径不可能漂）。
· **输出**：`logs/tmp/_mc4/arms_L{0,16,31,48}/tasks.jsonl` + `arms_manifest.json`（⭐ 新目录，⛔ 不动任何既有语料）。
· ⛔ **不占 GPU · ⛔ 不改任何冻结件 · ⛔ 不训练**。

═══ 锚点（⭐ 可证伪 —— 拿【盘上字节】比，⛔ 不拿构造比构造）═══
1. `serialize(parse(冻结件))` **逐字节 == 冻结件字节** —— 序列化口径（含换行符）**从文件自身读**，⛔ 不假设。
   （⚠ 先把这一条跑通才允许写任何东西：它同时证明了「往返无损」。）
2. `arms_L0/tasks.jsonl` 的字节 **逐字节 == 冻结件字节**（同 B、同 sha256）——
   这正是 `A5 §0.2 F1` 要求的「P3 生成四臂语料后重跑本锚点」。
3. 四臂 **行级多集逐字相同**（含 payload）：`rows_sha` 四臂全等（`A5 §4.1` 的 `5a225b812f58` 口径）。
4. `L>0` 的行序 **必须** 与 `L=0` 不同（⭐ 否则「顺序臂」没被造出来 ⇒ 先验不利的检验会退化）。

═══ 自证（准则 10：拿已知坏样本喂 ⇒ 必须红；且已知该绿的必须绿）═══
`--selftest` 逐条喂：`payload_drift`（改一行措辞）· `row_added`（多一行）·
`newline`（换行符换掉）· `no_perm`（L>0 仍与 L0 同序）· `block_not_target`（块里塞非目标族）。
每一条都**必须**让对应检查变红；同时**干净输入必须全绿**（⛔ 只喂坏的一半 = 自检全绿却杀光真样本）。

rc：0 = 四臂已落盘且四锚点全过 · 1 = 自检失败（⛔ 不写盘）· 2 = 输入/口径不成立（⛔ 不写盘）
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FROZEN = ROOT / "logs" / "tmp" / "_mc4" / "magnet_corpus_v2" / "tasks.jsonl"
OUTBASE = ROOT / "logs" / "tmp" / "_mc4"
ARMS = [0, 16, 31, 48]
G = 16                     # = grad_accum（A5 §4.1 逐字）
HEAD_N = 871               # head 行数（A5 §4.1 逐字）
BLOCK_N = 341
FROZEN_BYTES = 369100
FROZEN_SHA16 = "d5831955f36a"
TARGET_FAMILY = {"get_industry_stocks", "query_iwencai_stocks"}


# ── 生产者原样 import（⛔ 不复写公式；判据公式只能从产出它的那个函数读）──────
def _a5():
    spec = importlib.util.spec_from_file_location("_a5_for_four_arm", HERE / "a5_llm_instantiation.py")
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_a5_for_four_arm"] = m
    spec.loader.exec_module(m)      # 有 `if __name__ == "__main__"` 卫兵 ⇒ 无副作用
    return m


# ⚠ 工具名读法**不在这里**：一律用 `a5_llm_instantiation.tool_of`
#   （= `(r.get("criteria") or {}).get("tool")`，生产者原样）。
#   ⭐ 我第一版自写了一个「读 messages/tool 字段」的版本 —— 本语料是 `criteria.tool` 形状
#   ⇒ 块族检查把 **341/341 行全判成非目标族**（clean 喂靶当场变红）。量具坏了看着像对象坏了。


def load_frozen(path=FROZEN):
    raw = path.read_bytes()
    nl = b"\r\n" if b"\r\n" in raw[:400] else b"\n"
    text = raw.decode("utf-8")
    lines = text.split(nl.decode("utf-8"))
    if lines and lines[-1] == "":
        lines = lines[:-1]
    rows = [json.loads(x) for x in lines if x.strip()]
    return raw, nl, rows


def serialize(rows, nl):
    return nl.join(json.dumps(r, ensure_ascii=False).encode("utf-8") for r in rows) + nl


# ⚠ 多集/行级哈希**也不在这里**：一律用生产者的 `a5.rows_sha` / `a5.multiset_sha`。
#   ⭐ 我第一版自写了一个（默认 `separators`、不 `sort_keys`）⇒ 得 `51ec7cba459e`，
#   而生产者得 **`5a225b812f58`**（= `A5 §4.1` 逐字记录的那个值）。
#   ⇒ 同一件语料、两个「多集哈希」、两个都是合法 JSON —— 只有**对拍**才看得出来。
#   （记忆：对象自带生成器/权威源时，我自编一个度量并把它当权威 —— 这里当场抓住了。）


# ── 四锚点：每一条都能单独变红 ─────────────────────────────────────────────
def check_roundtrip(raw, nl, rows, problems):
    """⭐ 只做往返（serialize(parse(x)) == x），⛔ 不掺常量检查 —— 否则恒红/恒绿分不清。"""
    if serialize(rows, nl) != raw:
        a, b = serialize(rows, nl), raw
        problems.append("锚点1 往返序列化 != 冻结件字节（%d vs %d B）" % (len(a), len(b)))
        return False
    return True


def check_constants(raw, problems):
    """输入身份：字节数 + sha256 **前 12**（⭐ 记录值只有 12 位 —— 比 16 位恒假）。"""
    ok = True
    if len(raw) != FROZEN_BYTES:
        problems.append("输入 冻结件字节数 %d != 记录值 %d" % (len(raw), FROZEN_BYTES))
        ok = False
    got = hashlib.sha256(raw).hexdigest()[:len(FROZEN_SHA16)]
    if got != FROZEN_SHA16:
        problems.append("输入 冻结件 sha256 前%d != %s（实得 %s）"
                        % (len(FROZEN_SHA16), FROZEN_SHA16, got))
        ok = False
    return ok


def check_arms(built, nl, problems, a5):
    """built: {L: rows}。`a5` = 生产者模块（`rows_sha`/`multiset_sha`/`tool_of` 全部从它取）。"""
    ok = True
    # 锚点2：L=0 逐字节
    b0 = serialize(built[0], nl)
    if b0 != FROZEN.read_bytes():
        problems.append("锚点2 arms_L0 字节 != 冻结件字节")
        ok = False
    # 锚点3：四臂行级多集全等
    shas = {L: a5.rows_sha(rs) for L, rs in built.items()}
    if len(set(shas.values())) != 1:
        problems.append("锚点3 四臂 rows_sha 不一致：%s" % shas)
        ok = False
    # 多集（id 集口径）也必须全等
    idms = {L: a5.multiset_sha(rs) for L, rs in built.items()}
    if any(idms[L] != idms[0] for L in ARMS[1:]):
        problems.append("锚点3 四臂 id 多重集不一致")
        ok = False
    # 锚点4：L>0 与 L=0 行序必须不同
    for L in ARMS[1:]:
        if built[L] == built[0]:
            problems.append("锚点4 L=%d 的行序与 L=0 相同 ⇒ 顺序臂没被造出来" % L)
            ok = False
    # 块族检查（A5 §4.1：block 内 341 行全部是目标族）—— 拆成独立函数，便于**单独**喂靶
    ok = check_block_family(built, problems, a5.tool_of) and ok
    return ok, {"rows_sha": shas, "sizes": {L: len(serialize(rs, nl)) for L, rs in built.items()}}


def check_block_family(built, problems, tofu):
    """⭐ 单独可调（喂靶要能只红这一条，⛔ 不被锚点2/3 先拦下）。"""
    block = built[0][HEAD_N:]
    bad = [i for i, r in enumerate(block) if tofu(r) not in TARGET_FAMILY]
    if len(block) != BLOCK_N or bad:
        problems.append("块族 block=%d 行（应 %d），非目标族 %d 行（前 3: %s）"
                        % (len(block), BLOCK_N, len(bad), bad[:3]))
        return False
    return True


def build_all(a5, rows, problems):
    if len(rows) != HEAD_N + BLOCK_N:
        problems.append("总行数 %d != %d" % (len(rows), HEAD_N + BLOCK_N))
        return None
    head, block = rows[:HEAD_N], rows[HEAD_N:]
    out = {}
    for L in ARMS:
        r = a5.build_perm(head, block, L, G)
        if r is None:
            problems.append("build_perm(L=%d) 返回 None（cut<0）" % L)
            return None
        if len(r) != HEAD_N + BLOCK_N:
            problems.append("build_perm(L=%d) 行数 %d != %d" % (L, len(r), HEAD_N + BLOCK_N))
            return None
        out[L] = r
    return out


# ══════════════════════════════════════════════════════════════════════
def selftest() -> int:
    a5 = _a5()
    raw, nl, rows = load_frozen()
    fails = []

    def report(name, want_red, red, why, must=None):
        """⭐ 不只核「红了」，还要核「红的是不是我要证的那一条」（准则：喂靶先红的那条不一定是它）。"""
        ok = (red == want_red) and (must is None or any(must in w for w in why))
        print("  %s %-18s 期望=%s 实得=%s%s" % ("✅" if ok else "❌", name,
              "红" if want_red else "绿", "红" if red else "绿",
              "" if not why else "  ← " + " | ".join(why[:2])))
        if not ok:
            fails.append(name)

    def full(mutate=None):
        """跑完整链条，返回 (red, 原因列表)。"""
        p = []
        rs = [dict(r) for r in rows]
        if mutate:
            mutate(rs)
        ok_rt = check_roundtrip(raw, nl, rs, p)
        ok_const = check_constants(raw, p)
        built = build_all(a5, rs, p)
        ok_arms = False
        if built is not None:
            ok_arms, _ = check_arms(built, nl, p, a5)
        return (not (ok_rt and ok_const and ok_arms)), p

    print("[SELFTEST] ① 先喂【干净】—— 必须全绿（⛔ 只喂坏的一半会让自检杀光真样本）")
    red, why = full()
    report("clean", False, red, why)

    print("[SELFTEST] ② 再喂【已知坏】—— 每一条都必须红，且红在【指定那一条】上")
    # (a) 往返：改一行 payload（长度也变了，但要走锚点1）
    red, why = full(lambda rs: rs[8].__setitem__("_x", "改了措辞"))
    report("payload_drift", True, red, why, must="锚点1")
    # (b) 行数
    red, why = full(lambda rs: rs.insert(5, dict(rs[5])))
    report("row_added", True, red, why, must="总行数")
    red, why = full(lambda rs: rs.pop())
    report("row_missing", True, red, why, must="总行数")
    # (c) ⭐ 块族：**直接调 check_arms**（⛔ 走 full 会被字节数先拦下 ⇒ 红的原因不是块族）
    p = []
    built = build_all(a5, [dict(r) for r in rows], p)
    built2 = {L: [dict(r) for r in v] for L, v in built.items()}
    for L in ARMS:                       # 四臂一致地改 ⇒ 锚点3 仍绿，只有块族该红
        r = dict(built2[L][HEAD_N + 3])
        c = dict(r.get("criteria") or {})
        c["tool"] = "search_news"
        r["criteria"] = c
        built2[L][HEAD_N + 3] = r
    ok = check_block_family(built2, p, a5.tool_of)
    report("block_not_target", True, not ok, p, must="块族")
    # (d) 换行符：冻结件换成 LF 后按 LF 解析 ⇒ 往返必须红
    nl2 = b"\n" if nl == b"\r\n" else b"\r\n"
    raw2 = raw.replace(nl, nl2)
    rows2 = [json.loads(x) for x in raw2.decode("utf-8").split(nl2.decode("utf-8")) if x.strip()]
    p = []
    ok = check_roundtrip(raw, nl2, rows2, p)
    report("newline", True, not ok, p, must="锚点1")
    # (e) no_perm：L>0 直接给 L0 的序 ⇒ 锚点4 必须红
    p = []
    same = {L: list(built[0]) for L in ARMS}
    ok, _ = check_arms(same, nl, p, a5)
    report("no_perm", True, not ok, p, must="锚点4")
    # (f) 输入身份常量：把记录的 sha 位长当成 16 用（我曾犯的错）必须红
    p = []
    ok = check_constants(raw, p)
    report("constants_clean", False, not ok, p)

    print()
    if fails:
        print("SELFTEST FAIL：%s" % fails)
        return 1
    print("SELFTEST PASS —— 6 条已知坏全红（各自红在指定断言上）+ 2 条该绿的全绿")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="只校验，不写盘")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    a5 = _a5()
    raw, nl, rows = load_frozen()
    problems: list[str] = []

    print("[IN] 冻结件 %s  rows=%d  bytes=%d  nl=%r  sha16=%s"
          % (FROZEN, len(rows), len(raw), nl, hashlib.sha256(raw).hexdigest()[:16]))
    if not check_roundtrip(raw, nl, rows, problems):
        print("[ANCHOR-1] ❌"); [print("   ·", x) for x in problems]; return 2
    print("[ANCHOR-1] ✅ 往返序列化逐字节 == 冻结件")

    built = build_all(a5, rows, problems)
    if built is None:
        print("[BUILD] ❌"); [print("   ·", x) for x in problems]; return 2
    ok, info = check_arms(built, nl, problems, a5)
    if not ok:
        print("[ANCHOR-2/3/4] ❌"); [print("   ·", x) for x in problems]; return 2
    print("[ANCHOR-2] ✅ arms_L0 逐字节 == 冻结件（%d B）" % info["sizes"][0])
    print("[ANCHOR-3] ✅ 四臂 rows_sha 全等 = %s…" % list(info["rows_sha"].values())[0][:12])
    print("[ANCHOR-4] ✅ L∈{16,31,48} 行序均与 L=0 不同")
    print("[CUTS] %s" % {L: HEAD_N - G * L for L in ARMS})

    if a.dry_run:
        print("[DRY-RUN] 不写盘。")
        return 0

    manifest = {"frozen": str(FROZEN), "frozen_bytes": len(raw),
                "frozen_sha256": hashlib.sha256(raw).hexdigest(),
                "formula": "F(L)=head[:871-16L]+block+head[871-16L:]", "G": G,
                "arms": {}}
    for L in ARMS:
        d = OUTBASE / ("arms_L%d" % L)
        d.mkdir(parents=True, exist_ok=True)
        p = d / "tasks.jsonl"
        b = serialize(built[L], nl)
        p.write_bytes(b)                       # ⭐ 写字节，⛔ 不用 write_text（Windows 会再翻倍换行）
        back = p.read_bytes()
        if back != b:                          # 写后独立重读（准则：量到的那份 == 写下的那份）
            print("⛔ 写后重读不一致：%s" % p); return 2
        h = hashlib.sha256(back).hexdigest()
        manifest["arms"][str(L)] = {"path": str(p.relative_to(ROOT)), "rows": len(built[L]),
                                    "bytes": len(back), "sha256": h}
        print("[OUT] L=%-2d rows=%d bytes=%d sha16=%s  %s"
              % (L, len(built[L]), len(back), h[:16], p.relative_to(ROOT)))
    mp = OUTBASE / "arms_manifest.json"
    mp.write_bytes((json.dumps(manifest, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print("[MANIFEST] %s" % mp.relative_to(ROOT))
    print("RESULT: FOUR_ARMS BUILT (rc=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
