#!/usr/bin/env python -X utf8
"""读反事实探针产物（`_cf_probe/s20261015_cfprobe_arms_L0.json`）⇒ 逐条 ok + 假设判读。

⚠ **只读**冻结评测器写的 `ok`（⛔ 不重算判分）。每格 n=1 ⇒ ⛔ 只作方向证据、⛔ 不进判决。
⚠ 与 `logs/tmp/_mc4/_wait_and_run_cfprobe.sh` 里那段内嵌汇总**不是同一个判读器**：
   那段只认 A–F（写在它自己里面、⛔ 不能改——它正在跑）；本件认 **A–H**，含 2026-10-17 22:1x 追加的 ENUM 对照 G/G2/H。

用法：
  python -X utf8 docs/marathon/_cfprobe_read.py --wait     # 等产物写完（最多 10 天）再读
  python -X utf8 docs/marathon/_cfprobe_read.py            # 读现在盘上的
  python -X utf8 docs/marathon/_cfprobe_read.py --selftest # 双向喂靶
"""
import argparse
import json
import pathlib
import sys
import time
from datetime import datetime

REPO = pathlib.Path(__file__).resolve().parents[2]
ART = REPO / "logs/tmp/_mc4/_cf_probe/s20261015_cfprobe_arms_L0.json"
LOG = REPO / "logs/tmp/_mc4/_cf_probe/read_enum.log"

# (名称, [ids], 期望 ok)；期望写死在数据之前（见 armL0-vs-teacher-20261017.md §5c）
H = [
    ("A 阳性对照：原样 0137（含 ENUM+问财）应【错】", ["cf_A_0137_wencai"], False),
    ("B 删『问财』（留 ENUM）应【对】", ["cf_B_0137_no_wencai"], True),
    ("B2 删『问财』（留 ENUM）应【对】", ["cf_B2_0138_no_wencai"], True),
    ("C 0081 换 0137 模板 +『问财』应【错】", ["cf_C_0081_tpl_wencai"], False),
    ("D 同模板不加『问财』应【对】", ["cf_D_0081_tpl_no_wencai"], True),
    ("E 删诱饵应【对】", ["cf_E_0173_drop_bait"], True),
    ("F 契约收紧应【对】", ["cf_F_cl0004_tight"], True),
    ("G 删 ENUM（留问财）应【对】", ["cf_G_0137_no_enum"], True),
    ("G2 删 ENUM（留问财）应【对】", ["cf_G2_0138_no_enum"], True),
    ("H 通过的 0081 + ENUM 应【错】", ["cf_H_0081_add_enum"], False),
]


def read(art):
    o = json.loads(pathlib.Path(art).read_text(encoding="utf-8"))
    rows = [d for v in (o.get("detailed") or {}).values() for d in v]
    ok = {d["id"]: (d["ok"] is True) for d in rows}
    why = {d["id"]: d.get("why") for d in rows}
    return ok, why


def verdicts(ok):
    out = []
    for name, ids, want in H:
        got = [ok.get(i) for i in ids]
        if any(g is None for g in got):
            v = "判不了（产物缺 id）"
        else:
            v = "符合" if all(g is want for g in got) else "不符"
        out.append((name, [want] * len(ids), got, v))
    return out


def enum_hypothesis(ok):
    """把 G/G2/H 三条**当一组**读 —— 这才是 ENUM 假说真正的判据。"""
    g = [ok.get("cf_G_0137_no_enum"), ok.get("cf_G2_0138_no_enum")]
    h = ok.get("cf_H_0081_add_enum")
    if any(x is None for x in g + [h]):
        return "判不了（缺 id）"
    if all(g) and h is False:
        return "ENUM 是这两条的主因（双向都成立）"
    if (not any(g)) and h is True:
        return "ENUM 不是主因（双向都不成立）⇒ 更信『问财』标记"
    return "方向不一致（单向或无关）⇒ 判不了（⚠ n=1/格 · ⛔ 别当结论）"


def show(ok, why):
    print("=== 逐条 ===")
    for i in sorted(ok):
        print("  %-26s ok=%-5s %s" % (i, ok[i], why[i]))
    print("=== 假设（⚠ n=1/格 · ⛔ 非判决）===")
    for name, want, got, v in verdicts(ok):
        print("  %-46s 期望=%-5s 实得=%-5s ⇒ %s" % (name, want, got, v))
    print("=== ENUM 组判读（G/G2 对 ∧ H 错 才成立）===")
    print("  ⇒", enum_hypothesis(ok))


def wait(art, max_h=24 * 10, poll=300):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    prev = None
    end = time.time() + max_h * 3600

    def log(m):
        line = f"[cfread {datetime.now():%m-%d %H:%M:%S}] {m}"
        print(line, flush=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    log(f"START —— 等 {art.name}（⚠ 需连续两次轮询 size+mtime 不变才算写完）")
    while time.time() < end:
        if art.exists() and art.stat().st_size > 0:
            sig = (art.stat().st_size, art.stat().st_mtime)
            if sig == prev:
                try:
                    ok, why = read(art)
                except Exception as e:
                    log(f"⚠ 读到但解析失败：{e!r} ⇒ 继续等")
                    prev = None
                else:
                    log(f"✅ 产物稳定（{sig[0]} B）⇒ 判读")
                    buf = []
                    import io
                    import contextlib
                    s = io.StringIO()
                    with contextlib.redirect_stdout(s):
                        show(ok, why)
                    for ln in s.getvalue().splitlines():
                        log("  | " + ln)
                    log("DONE（⚠ 本行只说明'读过'，⛔ 不说明任何结论成立）")
                    return 0
            else:
                prev = sig
        time.sleep(poll)
    log("⛔ 10 天上限 ⇒ exit 4")
    return 4


def selftest():
    import tempfile
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="cfread_"))
    ok = True

    def mk(name, pass_ids, skip=()):
        rows = [{"id": i, "ok": (i in pass_ids), "why": ""}
                for _, ids, _ in H for i in ids if i not in skip]
        p = tmp / name
        p.write_text(json.dumps({"detailed": {"R_nf4": rows}}), encoding="utf-8")
        return p

    allids = [i for _, ids, _ in H for i in ids]
    good = mk("good.json", set(allids))                    # 全对 ⇒ A/C/H 该「不符」
    bad = mk("bad.json", set())                            # 全错 ⇒ 该「不符」也有一批…
    # 精确喂靶：逐条按期望构造 ⇒ 应全「符合」
    want_pass = {i for _, ids, w in H if w for i in ids}
    exact = mk("exact.json", want_pass)
    k1, w1 = read(exact)
    v1 = verdicts(k1)
    print("exact ⇒", {v for *_, v in v1})
    ok &= all(v == "符合" for *_, v in v1)
    print("exact ENUM ⇒", enum_hypothesis(k1), "（want ENUM 是这两条的主因）")
    ok &= enum_hypothesis(k1).startswith("ENUM 是这两条的主因")
    k2, _ = read(good)
    print("全对 ⇒ ENUM 组:", enum_hypothesis(k2), "（want 方向不一致）")
    ok &= enum_hypothesis(k2).startswith("方向不一致")
    k3, _ = read(bad)
    print("全错 ⇒ ENUM 组:", enum_hypothesis(k3), "（want 方向不一致）")
    ok &= enum_hypothesis(k3).startswith("方向不一致")
    k4, _ = read(mk("miss.json", want_pass, skip=("cf_G_0137_no_enum",)))
    print("缺 G ⇒ ENUM 组:", enum_hypothesis(k4), "（want 判不了）")
    ok &= enum_hypothesis(k4).startswith("判不了")
    print("SELFTEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--artifact", default=str(ART))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.wait:
        return wait(pathlib.Path(a.artifact))
    if not pathlib.Path(a.artifact).exists():
        print("⛔ 无产物 ⇒ 判不了（⛔ 不当成通过）")
        return 3
    ok, why = read(a.artifact)
    show(ok, why)
    return 0


if __name__ == "__main__":
    sys.exit(main())
