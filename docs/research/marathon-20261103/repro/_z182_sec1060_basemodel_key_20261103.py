# -*- coding: utf-8 -*-
"""Z182 · 写 §10.60：基座闸读错了键名 ⇒ **每一个**真 adapter 都会被它判死，而报告层把它记成模型失败。

## 事实（全部现算）
· PEFT 写进 `adapter_config.json` 的键是 `base_model_name_or_path`；闸读的是 `base_model`。
· ⇒ 真 adapter 上 `base_model` 恒为 `None` ⇒ `''` ⇒ **每跑必红**。2026-11-03 19:02 在 s193b 上实测一次。
· selftest 的夹具**自己写的就是** `{"base_model": ...}` ⇒ 夹具恒绿。⭐ 这就是它能活下来的原因：
  正控夹具建在**代码的坐标**上，而不是**产物的坐标**上。

## 闸
① 幂等 ② 文末锚点
③ 缺陷**曾经**真实发生过：s193b 日志里那一行逐字存在
④ 修复后：真 adapter 能读回 7B 路径（**当场 import 跑一次**，⛔ 不抄结论）
⑤ 同族第二处（calib 脚本）也必须已修 —— 准则 17
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
COMPOSED = REPO / "scripts" / "mc4_composed_student_20261103.py"
CALIB = REPO / "scripts" / "mc4_calib_student_20261103.py"
ARM = M / "arms_v7full_20261102" / "s20261019"
LOG = M / "_s193b_readout.log"
HEAD = ("## §10.60 基座闸读错了键名：**每一个**真 adapter 都会被它判死，而报告层把它记成「模型失败」")
LAST = ("**实测时刻**：2026-11-03 19:03。")
WITNESS = "  adapter base = "
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def fill(tpl: str, kw: dict) -> str:
    seen = set()

    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError("未提供占位符 %r" % k)
        seen.add(k)
        return str(kw[k])
    out = TOK.sub(sub, tpl)
    assert not TOK.findall(out), TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def _load(p: pathlib.Path):
    spec = importlib.util.spec_from_file_location(p.stem, str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def measure() -> dict:
    txt = LOG.read_text(encoding="utf-8", errors="replace")
    # ⚠ 这一行是子进程自己的 stdout（**没有** log() 的时间戳前缀）⇒ ⛔ 不能用 startswith("[") 过滤
    hit = [ln for ln in txt.splitlines() if WITNESS in ln and ln.rstrip().endswith("=")]
    stop = [ln for ln in txt.splitlines() if "基座不是 7B（''）" in ln]
    # ④ 修复后真 adapter 能读回（当场跑）
    cmod = _load(COMPOSED)
    real_base = cmod.assert_base(ARM, cmod.SNAP7B)
    # ⑤ 同族第二处
    kmod = _load(CALIB)
    calib_base = kmod.assert_base(ARM, kmod.SNAP7B)
    # PEFT 的键名：从真 adapter 配置里读，⛔ 不凭记忆写
    cfg = json.loads((ARM / "adapter_config.json").read_text(encoding="utf-8"))
    # 仓里用对键名的脚本数 / 用错的历史脚本数（修复后应全部用对）
    bad, fixed = [], []
    self_p = pathlib.Path(__file__).resolve()
    for p in sorted(list((REPO / "scripts").glob("*.py")) + list(M.glob("*.py"))):
        # ⚠ 准则 31：输出物不得写进它自己的扫描范围 —— 本件正文里就印着 `def _read_base(` 这串字
        if p.resolve() == self_p:
            continue
        try:
            s = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # ⚠ 判据 = 「读了 base_model **且**从不提 PEFT 的键」——修好之后的兜底分支也含
        #   `.get("base_model")`，只按它判会把**已修的**报成没修（本件自证时踩过一次）
        reads_old = bool(re.search(r'\.get\(\s*"base_model"\s*\)', s))
        knows_peft = "base_model_name_or_path" in s
        if reads_old and not knows_peft:
            bad.append(p.name)
        if re.search(r"^def _read_base\(", s, re.M):     # ⛔ 只看定义行，不看正文里的引用
            fixed.append(p.name)
    return {"witness": hit[-1] if hit else "", "n_witness": len(hit),
            "stop": stop[0] if stop else "", "n_stop": len(stop),
            "real_base": real_base, "calib_base": calib_base,
            "keys": sorted(k for k in cfg if "base_model" in k),
            "has_7b": "7B" in real_base,
            "bad": bad, "n_fixed": len(fixed),
            "n_case_c": len(re.findall(r'\("(?:peft|legacy|empty|other|same)\w*"', COMPOSED.read_text(encoding="utf-8"))),
            }


def block(m: dict, now: str) -> str:
    assert m["n_stop"] >= 1, "日志里没有那次失败 ⇒ 见证不成立，⛔ 不许写"
    assert m["has_7b"] and "7B" in m["calib_base"], "修复没生效 ⇒ 本节过时"
    assert m["real_base"] == m["calib_base"], "两处读出的基座不一致"
    assert not m["bad"], "还有脚本在读错键名：%s（准则 17：半个修复）" % m["bad"]
    assert "base_model_name_or_path" in m["keys"], "PEFT 的键名不是我以为的那个"

    tpl = (
        "\n" + HEAD + "\n\n"
        "**这一条闸对真 adapter 100% 判死。**PEFT 写进 `adapter_config.json` 的键是 "
        "`base_model_name_or_path`（本件从真 adapter 读出：键集 = «keys»），"
        "而 `assert_base()` 读的是 `base_model` ⇒ 在真 adapter 上恒为 `None` ⇒ `''`。\n\n"
        "现场（s193b 的日志，逐字）：\n\n"
        "```\n«witness»\n«stop»\n```\n\n"
        "⚠ 注意它打印的是**空值**，然后 `rc=1 0s` —— 而驱动的表把 `rc` **与「模型答错」放在同一列**。"
        "⇒ 一个**配置错误**在外观上与一次**模型失败**逐字相同（与 §10.59 同一形状，两处独立复发）。\n\n"
        "**它为什么能活到今天：selftest 的夹具建在代码的坐标上，⛔ 不是产物的坐标上。**\n"
        "旧 selftest 写入的夹具是 `{\"base_model\": …}` —— 正是那条闸**自己**要找的键，"
        "于是夹具恒绿、生产恒红。⇒ **一条只被自己的夹具喂过的闸，没有测过任何真实产物。**"
        "（这与「负控夹具必须建在闸读的那个坐标上」是同一句话的另一半："
        "**正控夹具也必须建在【产物】的坐标上**。）\n\n"
        "**受害者不止一处（准则 17）**：同一条读法在两个脚本里逐字重复"
        "（`mc4_composed_student_20261103.py` / `mc4_calib_student_20261103.py`），"
        "本次修复落在 **«nfixed» 处**（本件扫全仓 `def _read_base(` 计数）。"
        "本次实测：s193b 的 S1 已经**因此丢掉一次读数**，且那个 `if` 是**一次性**的"
        "（失败后不重试，直接往下走）⇒ 掉了就是掉了。另外两条待跑的线（z74 复合面、s209 校准）"
        "**如果没改，会在各自的 GPU 档位上同样死掉**。\n\n"
        "**修复（两处逐字同改）**：\n"
        "1. 两种键名都认（`base_model_name_or_path` 优先，`base_model` 兜底旧夹具）。\n"
        "2. ⭐ 补上**第二个方向**：基座必须与 `--snapshot` **同源**。"
        "原断言只查「含 7B」——**同为 7B 但换了快照**它看不见，而那正是 §10.59 里"
        "接错底模的那种事故（准则 5：单向断言对「放松」方向失明）。\n"
        "3. ⭐ selftest 的夹具改成**两种键名 × 同源/不同源**共 «ncase» 例，"
        "其中 `other7b`（真 7B、但快照不是 `--snapshot` 那一份）**必须红** —— "
        "这是旧夹具根本构造不出来的坏样本。\n\n"
        "**修复后当场验证**：真 adapter（`arms_v7full_20261102/s20261019`）读出 = `«real»`，"
        "两个脚本**各跑一次、读出同一个值**（本件断言过）。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {"keys": "`" + "`, `".join(m["keys"]) + "`",
                      "witness": m["witness"], "stop": m["stop"],
                      "nfixed": m["n_fixed"], "ncase": m["n_case_c"],
                      "real": m["real_base"], "NOW": now})


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.60") for ln in t.split("\r\n")):
        print("✅ 已有 §10.60 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.60")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑥ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.60：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        b = block(mm, "2026-11-03 19:15")
        print("块 %d B · 占位符 %d" % (len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
