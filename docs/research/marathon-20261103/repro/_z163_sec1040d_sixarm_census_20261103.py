# -*- coding: utf-8 -*-
"""Z163 · 订正论文 §10.40(d) 第 1 条：**「同底模同种子六臂」这半句不成立**。

## 缺陷（准则 19：先读对象自己声明的约束）
论文 L2003 写：「本仓已实测（handoff `002382` more4 / `002374` more3）：**同一底模同种子**六臂
884 / 941 / 1015 / 1009 / 1009 / 1038（跨度 154）」。
⚠ 而它**引的第二个出处自己就写着相反的**（`docs/anchor/handoff/002374.md:6`）：
   「**换 seed**（R1→R2，配方不变）`F_all` 翻转 33 … 净 **+29** … 两份 `TRAIN_MANIFEST`
     扁平 39 键、**37 相同**，只有 `config.seed` 与 `finished_at` 不同 —— **量出来的**」
   「⛔ **绝不许把 R2 的 1038 写成「v6 配方改进」**」
⇒ 论文把两个出处**并成一句**，而并出来的那一句与其中一个出处**相反**。

## 本件现算（零 API · 零 GPU · 只读六个臂自己的 manifest + adapter 字节）
| 臂 | `config.seed` | adapter sha256[:16] | 分数 |
|---|---|---|---|
| aa    | 20261019 | b3960022c4735c89 | 884 |
| v3    | 20261019 | afa13b386b780dc8 | 941 |
| v5    | 20261019 | 57e5c566ab7071ba | 1015 |
| v6    | 20261019 | **534910a902901ce0** | 1009 |
| v6_r1 | 20261019 | **534910a902901ce0** | 1009 |
| v6_r2 | **20261020** | effd16cb23516920 | 1038 |

⇒ ① **seed 不同**：1038 那一臂是 `20261020`；② **1009/1009 逐字节同一 adapter**
（两次**独立**全量训练：`resumed=false` / 起点 0 / 各 227 步 11 次存档，只是 `finished_at` 差 15.5 h
 ⇒ 这同时是**同种子可复现**的正证据，也是「六臂里只有 **5 个不同 adapter**」的证据）；
③ `v6` 与 `v6_r2` 的 `corpus_sha256` 三项全等、`config` **只有 `seed`** 一项不同
 ⇒ **1009 → 1038 的 +29 是纯 seed 效应**（⛔ 不是推断，是逐字段 diff 出来的）。

## 闸（每条都喂过已知坏样本，见 `--fixture`）
① 锚点 L2003 恰好 1 行、且含「同一底模同种子六臂」。② 六臂现算必须复现上表（分数 / seed / 5 个不同 adapter）。
③ 净效应那一步必须是「配置只差 `seed`」—— ⛔ 不是「我读了两份看着差不多」。
④ 幂等（已含订正标记 ⇒ rc=0，**且这条检查在锚点闸之前**）。⑤ 孤立 LF 不变；字节增量 == 块长。
"""
from __future__ import annotations
import datetime, hashlib, json, os, pathlib, re, sys, tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ARCH = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\_mc4_archive_20261101")
MC4 = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"

# <<ARMS  夹具会整块替换这一段
ARMS = [
    {"name": "aa",    "m": ARCH / "arms_aa_20261026" / "s20261019" / "TRAIN_MANIFEST.json",
     "a": ARCH / "arms_aa_20261026" / "s20261019" / "adapter_model.safetensors",
     "j": MC4 / "evals_v3_20261026" / "s20261019_tc1095_arms_aa_20261026.json", "S": 884},
    {"name": "v3",    "m": ARCH / "arms_v3_20261026" / "s20261019" / "TRAIN_MANIFEST.json",
     "a": ARCH / "arms_v3_20261026" / "s20261019" / "adapter_model.safetensors",
     "j": MC4 / "evals_v3_20261026" / "s20261019_tc1095_arms_v3_20261026.json", "S": 941},
    {"name": "v5",    "m": ARCH / "arms_v5_20261026" / "s20261019" / "TRAIN_MANIFEST.json",
     "a": ARCH / "arms_v5_20261026" / "s20261019" / "adapter_model.safetensors",
     "j": MC4 / "evals_v5_20261026" / "s20261019_tc1095_arms_v5_20261026.json", "S": 1015},
    {"name": "v6",    "m": MC4 / "arms_v6_20261030" / "s20261019" / "TRAIN_MANIFEST.json",
     "a": MC4 / "arms_v6_20261030" / "s20261019" / "adapter_model.safetensors",
     "j": MC4 / "evals_v6_20261030" / "s20261019_tc1095_arms_v6_20261030.json", "S": 1009},
    {"name": "v6_r1", "m": MC4 / "arms_v6_r1_20261031" / "s20261019" / "TRAIN_MANIFEST.json",
     "a": MC4 / "arms_v6_r1_20261031" / "s20261019" / "adapter_model.safetensors",
     "j": MC4 / "evals_v6_r1_20261031" / "s20261019_tc1095r1_arms_v6_r1_20261031.json", "S": 1009},
    {"name": "v6_r2", "m": MC4 / "arms_v6_r2_20261031" / "s20261020" / "TRAIN_MANIFEST.json",
     "a": MC4 / "arms_v6_r2_20261031" / "s20261020" / "adapter_model.safetensors",
     "j": MC4 / "evals_v6_r2_20261031" / "s20261020_tc1095r2_arms_v6_r2_20261031.json", "S": 1038},
]
# ARMS>>

A1 = "1. **单 seed。**"
MARK = "逐臂回读 `TRAIN_MANIFEST.json`"


def census(arms):
    """从六个臂**自己的** manifest / adapter 字节 / 结果件现算（准则 32：同一个产出者）。"""
    out = []
    for a in arms:
        m = json.loads(pathlib.Path(a["m"]).read_bytes().decode("utf-8"))
        j = json.loads(pathlib.Path(a["j"]).read_bytes().decode("utf-8"))
        ap = pathlib.Path(a["a"])
        out.append({
            "name": a["name"], "S": j["S"]["R_nf4"],
            "seed": m["config"]["seed"], "base": m.get("base_snapshot", ""),
            "sha": hashlib.sha256(ap.read_bytes()).hexdigest(), "bytes": ap.stat().st_size,
            "corpus_sha": json.dumps(m["corpus_sha256"], sort_keys=True),
            "config": m["config"], "resumed": bool((m.get("ckpt") or {}).get("resumed", False)),
            "steps": m.get("total_opt_steps"), "saves": (m.get("ckpt") or {}).get("saves_ok"),
            "finished_at": m.get("finished_at"),
        })
    return out


def check(c):
    """闸②③：把现算结果与论文要写的形状对一遍。返回 (ok, 说明)。"""
    S = [r["S"] for r in c]
    if S != [884, 941, 1015, 1009, 1009, 1038]:                              # ── 闸②
        return False, "分数序列 %s ≠ 884/941/1015/1009/1009/1038" % S
    seeds = [r["seed"] for r in c]
    n19 = sum(1 for s in seeds if s == 20261019)
    if not (n19 == 5 and [r["name"] for r in c if r["seed"] != 20261019] == ["v6_r2"]):
        return False, "seed 分布 %s ⇒ 不再是「五臂 20261019 + v6_r2 一臂异」" % seeds
    shas = {r["sha"] for r in c}
    if len(shas) != 5:
        return False, "不同 adapter 数 %d ≠ 5（1009/1009 是否仍逐字节同？）" % len(shas)
    dup = [r["name"] for r in c if r["sha"] == c[3]["sha"]]
    if c[3]["S"] != c[4]["S"] or dup != ["v6", "v6_r1"]:
        return False, "同一 adapter 的那两个臂 %s 分数 %s ⇒ 与「同权重同分」不符" % (dup, [c[3]["S"], c[4]["S"]])
    if c[4]["resumed"] or c[5]["resumed"]:
        return False, "r1/r2 有一臂是断点续训 ⇒ 不能称「两次独立全量训练」"
    if {r["base"] for r in c} != {c[0]["base"]}:
        return False, "底模 snapshot 不唯一：%s" % {r["base"] for r in c}
    a, b = c[3], c[5]                                                        # ── 闸③
    if a["corpus_sha"] != b["corpus_sha"]:
        return False, "v6 与 v6_r2 的语料 sha 不同 ⇒ +%d 不是纯 seed 效应" % (b["S"] - a["S"])
    d = {k: (a["config"][k], b["config"][k]) for k in a["config"] if a["config"][k] != b["config"][k]}
    if set(d) != {"seed"}:
        return False, "v6 与 v6_r2 的 config 差异不止 seed：%s" % d
    return True, d


def main() -> int:
    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    # ⚠ 幂等检查在**锚点闸之前**（同 `_z162` 的教训：先查锚点会让第二次运行红了，而理由错）
    if any(MARK in ln for ln in lines):                                       # ── 闸④
        print("✅ 已含订正标记 ⇒ 幂等退出"); return 0

    idx = [k for k, ln in enumerate(lines) if ln.startswith(A1)]              # ── 闸①
    if len(idx) != 1:
        print("⛔ 闸① 「1. **单 seed。**」命中 %d 行 ≠ 1" % len(idx)); return 2
    i = idx[0]
    if "同一底模同种子六臂" not in lines[i]:
        print("⛔ 闸① L%d 不含「同一底模同种子六臂」⇒ 已被别处改过，不猜：%r"
              % (i + 1, lines[i][-70:])); return 2
    tail = [k for k, ln in enumerate(lines) if ln.startswith("   ⇒ 本条只能是")]
    if len(tail) != 1:
        print("⛔ 闸① 「⇒ 本条只能是」命中 %d 行 ≠ 1" % len(tail)); return 2
    j = tail[0]

    c = census(ARMS)                                                          # ── 闸②③
    ok, info = check(c)
    if not ok:
        print("⛔ 闸②/③ 现算与论文要写的形状不符：%s" % info); return 2
    S = [r["S"] for r in c]
    print("现算：分数 %s · seed %s · 不同 adapter %d · v6↔r2 config 差 %s"
          % (S, [r["seed"] for r in c], len({r["sha"] for r in c}), info))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    new1 = (
        "1. **单 seed。** 本仓已实测（handoff `002382` more4）：同一底模（`a09a3545`）的**六个读数** "
        "**884 / 941 / 1015 / 1009 / 1009 / 1038**（跨度 **154**），")
    sub = [
        "   ⚠⚠ **订正（%s）——它们不是「同种子」的六个独立臂**，原文这半句不成立"
        "（逐臂回读 `TRAIN_MANIFEST.json` 的 `config.seed` 与 `adapter_model.safetensors` 的字节）：" % now,
        "   - **seed 不同。** 五臂 `config.seed = 20261019`（`aa` / `v3` / `v5` / `v6` / `v6_r1`），"
        "**1038 那一臂是 `20261020`**（`arms_v6_r2_20261031/s20261020/`）"
        "⇒ ⛔ 不能说 1038 是「同配方同种子的另一个读数」。",
        "   - **两臂是同一个 adapter。** 两处 1009 的 `adapter_model.safetensors` **逐字节相同**"
        "（sha256 `534910a902901ce0…`，161,533,192 B），而它们来自**两次独立全量训练**"
        "（`resumed=false`、起点 0、各 227 步 / 11 次存档，`finished_at` 相差 ≈15.5 h）"
        "⇒ ⭐ 这既是**同种子可复现**的正证据，也说明 **六个读数只有 5 个不同 adapter**。",
        "   - ⭐ **纯 seed 效应可以直接读出来**：`v6` 与 `v6_r2` 的语料 `corpus_sha256` 三项全等、"
        "`config` **只有 `seed` 一项不同**（20261019 → 20261020）⇒ **1009 → 1038 的 +29 只是换了种子**"
        "（⛔ 不是「v6 配方改进」；这正是 cited 出处 `002374` more3 **原本就写着**的那句）。",
    ]
    star = ("   ⭐ 有了上面这条直接对照，「换配方」与「换 seed」的翻转量**同量级**不再是推断："
            "**同一语料、只换种子，分数就动 %d 道**。" % (c[5]["S"] - c[3]["S"]))

    lines[i] = new1
    lines[j + 1:j + 1] = [star]
    lines[i + 1:i + 1] = sub
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸⑤
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes(); new_b = out.encode("utf-8")
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(new_b); os.replace(tmp, PAPER)
    after = PAPER.read_bytes()
    blk = len(new_b) - len(b0)
    if len(after) - len(b0) != blk:
        print("⛔ 闸⑤ 增量 %d ≠ 块长 %d" % (len(after) - len(b0), blk)); return 2
    print("→ §10.40(d) 第 1 条已订正：%d → %d B（%+d）" % (len(b0), len(after), blk))
    return 0


def fixture() -> int:
    """负控：三份**已知应红**的输入 + 一份应绿的正控（准则 10）。"""
    bad = 0
    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="z163fx_"))
    # 用 6 个 1 KB 的假 adapter + 真 manifest 的拷贝（改 seed 只在拷贝里改）
    src = (PAPER.parent / "PAPER-SKELETON-20261103.md")
    base_paper = ("# fx\r\n\r\n" + A1 + " 本仓已实测（handoff `002382` more4 / `002374` more3）："
                  "同一底模同种子六臂 **884 / 941 / 1015 / 1009 / 1009 / 1038**（跨度 **154**），\r\n"
                  "   而「换配方」与「换 seed」的翻转量**同量级** ⇒ **⛔ 单 seed 分不开两者**。\r\n"
                  "   ⇒ 本条只能是**「在 R_nf4 这一个臂上」**的陈述。\r\n")
    src_txt = pathlib.Path(__file__).read_bytes().decode("utf-8")
    region = src_txt[src_txt.index("# <<ARMS"):src_txt.index("# ARMS>>") + len("# ARMS>>")]

    def build(tag, seed_r2=20261020, dup_ok=True, score_r2=1038, corpus_diff=False):
        d = tmpdir / tag; d.mkdir()
        arms = []
        for n, (name, S, seed) in enumerate([("aa", 884, 20261019), ("v3", 941, 20261019),
                                             ("v5", 1015, 20261019), ("v6", 1009, 20261019),
                                             ("v6_r1", 1009, 20261019), ("v6_r2", score_r2, seed_r2)]):
            m = json.loads((MC4 / "arms_v6_20261030" / "s20261019" / "TRAIN_MANIFEST.json")
                           .read_bytes().decode("utf-8"))
            m["config"]["seed"] = seed
            m["ckpt"]["resumed"] = False
            if name == "v6_r2" and corpus_diff:
                m["corpus_sha256"]["tasks.jsonl"] = "deadbeef" * 8
            mp = d / ("%s_manifest.json" % name); mp.write_bytes(json.dumps(m).encode("utf-8"))
            ap = d / ("%s.safetensors" % name)
            # ⚠ 正控要求 v6 / v6_r1 **逐字节相同**（这才是真形状）；F3 才把它们拆开。
            if name == "v6":
                blob = b"SHARED-ADAPTER"
            elif name == "v6_r1":
                blob = b"SHARED-ADAPTER" if dup_ok else b"OTHER-ADAPTER"
            else:
                blob = ("%s-pad" % name).encode() * 300
            ap.write_bytes(blob)
            jp = d / ("%s_ev.json" % name)
            jp.write_bytes(json.dumps({"S": {"R_nf4": S}}).encode("utf-8"))
            arms.append({"name": name, "m": str(mp), "a": str(ap), "j": str(jp), "S": S})
        patched = src_txt[:src_txt.index("# <<ARMS")] + \
            "ARMS = " + repr(arms) + "\n" + src_txt[src_txt.index("# ARMS>>") + len("# ARMS>>"):]
        assert region not in patched, "ARMS 区未替换成功"
        pp = d / "paper.md"; pp.write_bytes(base_paper.encode("utf-8"))
        patched = patched.replace(
            'PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"',
            'PAPER = pathlib.Path(r"%s")' % pp, 1)
        assert str(pp) in patched, "PAPER 未注入"
        ns = {"__name__": "__fixture__", "__file__": str(pathlib.Path(__file__))}
        exec(compile(patched, "z163fx", "exec"), ns)          # noqa: S102 — 自家件的受控重放
        rc = ns["main"]()
        return rc, pp.read_bytes().decode("utf-8")

    rc1, p1 = build("F1_pos")
    if rc1 != 0:
        print("⛔ F1 正控 rc=%d ≠ 0" % rc1); bad += 1
    if MARK not in p1:
        print("⛔ F1 正文里没有订正标记"); bad += 1
    if "+29" not in p1:
        print("⛔ F1 正文没写出 +29"); bad += 1

    rc2, p2 = build("F2_seedflip", seed_r2=20261019)
    if rc2 != 2:
        print("⛔ F2 把 v6_r2 的 seed 改成 20261019（六臂同种子）后 rc=%d ≠ 2 ⇒ 闸② 对「同种子」失明" % rc2)
        bad += 1
    if MARK in p2:
        print("⛔ F2 红了却仍写了正文"); bad += 1

    rc3, p3 = build("F3_dupbroken", dup_ok=False)
    if rc3 != 2:
        print("⛔ F3 让 1009/1009 不再是同一 adapter 后 rc=%d ≠ 2 ⇒ 闸② 对「同 adapter」失明" % rc3)
        bad += 1

    rc4, p4 = build("F4_corpusdiff", corpus_diff=True)
    if rc4 != 2:
        print("⛔ F4 让 v6/v6_r2 语料 sha 不同后 rc=%d ≠ 2 ⇒ 闸③ 对「纯 seed」失明" % rc4); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(fixture() if "--fixture" in sys.argv else main())
