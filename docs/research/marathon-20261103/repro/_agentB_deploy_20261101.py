# -*- coding: utf-8 -*-
r"""面 4 · 部署（比赛日装备：这套装备今天到底能不能上身）—— 判据件（一次性，⛔ 不接自动通路）

═══ 它自己声明的规矩（准则 19） ═══

1. **事实的最小单位** = 一条 **FROM / ADAPTER 引用**（Modelfile 里的一行）。
2. **判据匹配的单位** = 同一条引用的**解析结果**（OK / MISSING / UNDECIDED）。
   ⇒ 同粒度 ⇒ 引用级、Modelfile 级的计数是**计数**。
   ⚠ 但「这条 Modelfile 会建出哪个 ollama tag」**不在文件里**（tag 来自 `ollama create -f ... <tag>` 的
     命令行，⛔ 不在 Modelfile 中）⇒ 「哪个 tag 的配方死了」只能是**候选集**，⛔ 不是计数（准则 29）。
3. **两条腿**（「能跑」与「能重建」是两件事，⛔ 不相减）：
   - `L-RUN`  ：已注册 tag 的 **blob 字节都在盘上**（今天 `ollama run` 会不会失败）
   - `L-BUILD`：Modelfile 的 **FROM/ADAPTER 引用都能解析**（明天还建得出来吗）
   ⭐ 一条引用解析不了而同一个 tag 的 blob 还在 ⇒ 状态 = **RUNNABLE_BUT_UNREBUILDABLE**
4. **rc**：`0` 两腿都过 · `1` 有腿不过（这是读数） · `2` 判不了（扫到 0 条引用 / 存储根缺失） · `3` 自检失败

⛔ 只读盘：不跑 ollama、不加载模型、不起服务、不写库。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

def _repo_root(start: pathlib.Path) -> pathlib.Path:
    """向上找仓库根 —— ⛔ 不数层级（2026-11-04 修）。

    原写 `pathlib.Path(__file__).resolve().parents[3]`，而本件放在
    `docs/research/<日期>/repro/` ⇒ `parents[3]` = **`finagent/docs`**（不是仓根）。
    实伤：仓根下那 **11 个 `Modelfile.*`**（都在 `logs/tmp/`）**一个都没被扫到**，
    「扫描根」这条腿恒为空、`n_ref=1` ⇒ 默认参数下**永远** rc=2「判不了」，
    只有记得手打 `--roots C:/Users/<USER>/finagent` 才出得来读数。
    同族：`work-style-self-derived-root-breaks-when-file-moves`。
    """
    for p in (start, *start.parents):
        if (p / "evals").is_dir() and (p / "scripts").is_dir():
            return p
    raise SystemExit("⛔ 找不到仓库根：向上没有同时含 evals/ 与 scripts/ 的目录")


REPO = _repo_root(pathlib.Path(__file__).resolve().parent)
HOME = pathlib.Path.home()

# ⭐ 扫描根自证：解析错了就在这里死（⛔ 不许拿一个空根继续跑出「判不了」）
assert (REPO / "evals").is_dir() and (REPO / "scripts").is_dir(), REPO

# 声明的扫描根（⚠ 「只在这三个根里」是本件的口径边界，⛔ 不是「全盘只有这些」）
ROOTS = [REPO, pathlib.Path("D:/ollama_dist/models")]
MODEL_STORES = [HOME / ".ollama" / "models", pathlib.Path("D:/ollama_dist/models")]
REGISTRY_TAIL = pathlib.Path("manifests/registry.ollama.ai/library")

MIN_REFS = 5           # 下界：引用总数塌到多少以下就判「判不了」
MIN_TAGS = 3           # 下界：注册 tag 塌到多少以下就判「判不了」

PATH_RE = re.compile(r"^([A-Za-z]:[\\/]|/)")


def die(msg: str, code: int = 3) -> int:
    print()
    print("=" * 72)
    print("⛔ 判据件 FAIL  " + msg)
    print("=" * 72)
    return code


def find_modelfiles(roots) -> list[pathlib.Path]:
    out = []
    for r in roots:
        if not r.exists():
            continue
        out.extend(sorted(p for p in r.rglob("Modelfile*") if p.is_file()))
    return out


def parse_refs(p: pathlib.Path) -> list[tuple[str, str]]:
    """[(指令, 值)] —— 只认 FROM / ADAPTER。⛔ 不解析 TEMPLATE（多行块）。"""
    refs = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        head = s.split(None, 1)
        if len(head) != 2:
            continue
        k, v = head[0].upper(), head[1].strip()
        if k in ("FROM", "ADAPTER"):
            refs.append((k, v.strip('"')))
    return refs


def split_tag(t: str) -> tuple[str, str]:
    t = t.split("@")[0]
    if ":" in t:
        name, tag = t.rsplit(":", 1)
    else:
        name, tag = t, "latest"
    if "/" in name:                      # 去掉命名空间里非 library 的部分
        name = name.split("/")[-1]
    return name, tag


def resolve_tag(tag: str, stores) -> tuple[bool | None, str]:
    name, ver = split_tag(tag)
    for st in stores:
        mf = st / REGISTRY_TAIL / name / ver
        if mf.is_file():
            try:
                d = json.loads(mf.read_text(encoding="utf-8"))
            except Exception as e:                                # noqa: BLE001
                return None, f"manifest 解析失败 {type(e).__name__}"
            miss = []
            for l in d.get("layers", []):
                dg = l.get("digest", "")
                if dg and not (st / "blobs" / dg.replace(":", "-")).exists():
                    miss.append(dg[:19])
            if miss:
                return False, f"已注册但缺 blob {miss}"
            return True, f"已注册 · {len(d.get('layers', []))} 层 blob 齐全（{st}）"
    return None, "未在已声明的模型库里找到该 tag ⇒ 判不了（⛔ 不当成通过）"


def resolve_ref(kind: str, val: str, stores) -> tuple[bool | None, str]:
    if PATH_RE.match(val):
        q = pathlib.Path(val)
        if not q.exists():
            return False, "路径不存在"
        if q.is_file():
            n = q.stat().st_size
            return (True, f"文件 {n} B") if n > 0 else (False, "零字节文件")
        try:
            empty = next(q.iterdir(), None) is None
        except Exception:                                          # noqa: BLE001
            return False, "目录不可读"
        return (False, "空目录") if empty else (True, "目录非空")
    return resolve_tag(val, stores)


def scan(modelfiles, stores):
    rows = []
    for p in modelfiles:
        refs = parse_refs(p)
        statuses = []
        for kind, val in refs:
            res, why = resolve_ref(kind, val, stores)
            statuses.append((kind, val, res, why))
        bad = [s for s in statuses if s[2] is False]
        und = [s for s in statuses if s[2] is None]
        verdict = "DANGLING" if bad else ("COMPLETE" if not und else "UNJUDGED")
        rows.append({"path": str(p), "refs": statuses, "verdict": verdict,
                     "n_ref": len(refs)})
    return rows


# ── 自检 ──
def selftest() -> int:
    print("== 自检：喂已知样本（四个方向都要动） ==")
    ok = True
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="agentB_deploy_"))
    store = tmp / "store"
    (store / REGISTRY_TAIL / "goodtag").mkdir(parents=True)
    (store / "blobs").mkdir()
    blob = "sha256:" + "ab" * 32
    (store / "blobs" / blob.replace(":", "-")).write_bytes(b"x")
    (store / REGISTRY_TAIL / "goodtag" / "latest").write_text(
        json.dumps({"layers": [{"digest": blob}]}), encoding="utf-8")
    # 一个「已注册但缺 blob」的 tag
    (store / REGISTRY_TAIL / "badblob").mkdir()
    (store / REGISTRY_TAIL / "badblob" / "latest").write_text(
        json.dumps({"layers": [{"digest": "sha256:" + "cd" * 32}]}), encoding="utf-8")

    real = tmp / "real.gguf"
    real.write_bytes(b"1234")
    cases = {
        "OK_PATH":   f"FROM {real}\n",
        "OK_TAG":    "FROM goodtag\n",
        "MISS_PATH": f"FROM {tmp / 'nope.gguf'}\n",
        "MISS_ADAP": f"FROM goodtag\nADAPTER {tmp / 'nope.safetensors'}\n",
        "BAD_BLOB":  "FROM badblob\n",
        "UNKNOWN":   "FROM some-tag-that-is-not-registered\n",
        "EMPTY":     "PARAMETER num_ctx 4096\n",
    }
    want = {"OK_PATH": "COMPLETE", "OK_TAG": "COMPLETE", "MISS_PATH": "DANGLING",
            "MISS_ADAP": "DANGLING", "BAD_BLOB": "DANGLING", "UNKNOWN": "UNJUDGED",
            "EMPTY": "COMPLETE"}
    mfs = []
    for name, body in cases.items():
        p = tmp / f"Modelfile.{name}"
        p.write_text(body, encoding="utf-8")
        mfs.append(p)
    got = {pathlib.Path(r["path"]).name.replace("Modelfile.", ""): r["verdict"]
           for r in scan(mfs, [store])}
    for k, w in want.items():
        g = got.get(k)
        good = g == w
        ok &= good
        print(f"  [正控] {k:10s} want={w:9s} got={str(g):9s} {'PASS' if good else 'FAIL'}")
    print(f"  [正控] 七条腿里 UNJUDGED 出现 {sum(1 for v in got.values() if v=='UNJUDGED')} 次"
          f"（want≥1：判不了⛔不能算通过）")
    ok &= any(v == "UNJUDGED" for v in got.values())
    print("SELFTEST " + ("PASS（8/8）" if ok else "**FAIL**"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--roots", nargs="*", default=None)
    a = ap.parse_args()
    if a.selftest:
        return 0 if selftest() == 0 else die("自检未通过", 3)

    roots = [pathlib.Path(x) for x in a.roots] if a.roots else ROOTS
    stores = MODEL_STORES

    print("== 面 4 · 部署（能不能上身 / 能不能重建）==")
    print("仓库根：" + str(REPO))
    print("扫描根：" + " | ".join(str(r) for r in roots))
    print("模型库：" + " | ".join(str(s) for s in stores))

    mfs = find_modelfiles(roots)
    rows = scan(mfs, stores)
    n_ref = sum(r["n_ref"] for r in rows)

    # 已注册 tag 普查（L-RUN）
    tags = []
    for st in stores:
        reg = st / REGISTRY_TAIL
        if not reg.is_dir():
            continue
        for mf in sorted(reg.rglob("*")):
            if not mf.is_file():
                continue
            name = mf.parent.name
            ver = mf.name
            res, why = resolve_tag(f"{name}:{ver}", [st])
            tags.append((f"{name}:{ver}", res, why, str(st)))

    if n_ref < MIN_REFS:
        return die(f"只扫到 {n_ref} 条 FROM/ADAPTER 引用（下界 {MIN_REFS}）⇒ 判不了", 2)
    if len(tags) < MIN_TAGS:
        return die(f"只找到 {len(tags)} 个已注册 tag（下界 {MIN_TAGS}）⇒ 判不了", 2)

    print()
    print("── L-RUN · 已注册 tag 的 blob 完整性 ──")
    for t, res, why, _ in tags:
        mark = "✅" if res else ("⛔" if res is False else "❔")
        print(f"  {mark} {t:34s} {why}")
    n_tag_ok = sum(1 for _, r, _, _ in tags if r is True)
    n_tag_bad = sum(1 for _, r, _, _ in tags if r is False)
    print(f"  ⇒ 可跑 {n_tag_ok}/{len(tags)} · 缺 blob {n_tag_bad}")

    print()
    print("── L-BUILD · Modelfile 的 FROM/ADAPTER 解析 ──")
    for r in rows:
        mark = {"COMPLETE": "✅", "DANGLING": "⛔", "UNJUDGED": "❔"}[r["verdict"]]
        print(f"  {mark} {r['verdict']:9s} {r['path']}")
        for kind, val, res, why in r["refs"]:
            m = "✅" if res else ("⛔" if res is False else "❔")
            print(f"        {m} {kind:7s} {val}  —— {why}")
    n_build_ok = sum(1 for r in rows if r["verdict"] == "COMPLETE")
    n_build_bad = sum(1 for r in rows if r["verdict"] == "DANGLING")
    n_build_und = sum(1 for r in rows if r["verdict"] == "UNJUDGED")
    print(f"  ⇒ Modelfile {len(rows)} 份：COMPLETE {n_build_ok} · DANGLING {n_build_bad}"
          f" · UNJUDGED {n_build_und}")

    print()
    print("── L-COVER · tag ↔ Modelfile 覆盖（⚠ 候选集，⛔ 不是计数）──")
    # ⚠ 为什么只给候选集：「这条 Modelfile 会建出哪个 tag」**不在文件里**（tag 来自 `ollama create` 的命令行）。
    #   下面按文件名后缀做**名字级**配对，只能当线索（准则 18/29：名字级普查 ≠ 对象级）。
    tag_names = {t.split(":")[0] for t, _, _, _ in tags}
    mf_names = {p.name.replace("Modelfile.", "") for p in mfs}
    print(f"  已注册 tag 名 {len(tag_names)} 个：{sorted(tag_names)}")
    print(f"  Modelfile 名   {len(mf_names)} 个：{sorted(mf_names)}")
    only_tag = sorted(tag_names - mf_names)
    only_mf = sorted(mf_names - tag_names)
    print(f"  候选·有 tag 无同名 Modelfile（{len(only_tag)}）：{only_tag}")
    print(f"  候选·有 Modelfile 无同名 tag（{len(only_mf)}）：{only_mf}")
    print("  ⚠ 上面两行**不是**「缺件」计数 —— 名字不等于对象（有 Modelfile 的源件可能是共用的）。")

    print()
    print("── 面判决 ──")
    print(f"  L-RUN   可跑 {n_tag_ok}/{len(tags)}")
    print(f"  L-BUILD 可重建 {n_build_ok}/{len(rows)}")
    if n_build_bad:
        print("  ⚠ 以下 Modelfile 的源件已不在盘上（候选：它们对应的 tag 可能仍可跑）：")
        for r in rows:
            if r["verdict"] == "DANGLING":
                print("     - " + pathlib.Path(r["path"]).name)
    if n_build_und:
        print("  ⚠ 有 UNJUDGED 的 Modelfile ⇒ 那几条⛔ 不能被读成「通过」")

    if n_tag_ok == len(tags) and n_build_ok == len(rows):
        print("  判决：DEPLOY_OK —— 全部可跑且全部可重建")
        return 0
    print("  判决：DEPLOY_BROKEN —— 不是全部可跑且全部可重建（见上两腿，⛔ 不相减）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
