# -*- coding: utf-8 -*-
r"""评测产物的**身份三元组**：adapter 权重 / 语料 / 基座。

═══ 为什么要有这一件（实测，⛔ 不是担心）═══
`logs/tmp/_mc4` 下 367 个学生产物：`adapter` 字段 **365/367 是路径字符串**，记权重哈希的 **0** 个。
而 `TRAIN_MANIFEST.json` 也只落 `adapter_bytes`，**同样没有权重哈希**。
⇒ 「同一路径」在过去**不等于**「同一份权重」（adapter 目录可被原地重训覆盖），
   而 greedy 解码下同一对象的读数必须逐位相同 —— 没有身份就无法区分
   「对象不同」与「真不决定论」（准则 29：判据粒度粗于事实粒度 ⇒ 只能出候选）。

═══ 两把尺子，⛔ 不是重复（答两个不同的问题）═══
| 键 | 哈希什么 | 能答的问题 | 与谁可比 |
|---|---|---|---|
| `corpus_sha256`      | `read_text()` 后的**归一化文本** | 「这份语料是这个 adapter 训的那份吗」 | ✅ `TRAIN_MANIFEST.json`（同一函数语义） |
| `corpus_bytes_sha256`| **盘上的原始字节** | 「文件字节动过没有（CRLF/编码）」 | ⛔ 与 T-M 不可比 |
两者在「只有换行风格不同」的输入上**必然不同** —— 夹具 `_feed_identity_20261026.py` 就是这么证的。
⛔ 谁也别把其中一个当成另一个的别名。

⭐ `adapter_sha256` 的配方**必须**与 `logs/tmp/_mc4/_identity_sidecar_20261026.py::dir_digest`
逐字节相同（§H.4 的核对话就是拿它比），⛔ 不得各写一套。

═══ ⚠ 本件当前状态的诚实声明（准则 09：接线 ≠ 生效）═══
**本模块仍不在【写者】通路上**：没有任何评测/训练脚本 import 它，
所以新产物**依旧不带** `adapter_sha256`。真正的判据不变：新产物顶层带 `adapter_sha256`，
且其值 == 旁挂 JSON 里该路径的值（见 `docs/audit-20261023/READING-20261026-*` §H.4）。

⭐ 2026-10-26 15:5x 起它有了**四个消费者**，但都是审计工具（⛔ 不是写者）：
  `_stat_capability_trend_20261026.py` · `_identity_sidecar_20261026.py` ·
  `_diag_flips_20261026.py` · `_audit_artifact_integrity_20261026.py`
  ⇒ 它们共用本文件的 `is_scaffold_relpath`。⚠ 这只让「谁算真读数」有了一处定义，
    ⛔ **不**让身份进产物 —— 别把这两件事混成一件。
"""
from __future__ import annotations

import hashlib
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[1]

# ⚠ 与 `TRAIN_MANIFEST.json` 的 `corpus_sha256` **同一个名单**（少一个 ⇒ 两份值不可比）
CORPUS_FILES = ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")


def sha_text(t: str) -> str:
    """⭐ 语义必须 == `scripts/mc4_qlora_train.py::_sha`（⛔ 别在这里加盐/改编码）。

    ⚠ 它哈希的是 **`read_text()` 之后的字符串** ⇒ CRLF 与 LF 在这里**同值**。
    """
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def sha_file_bytes(p: pathlib.Path) -> str:
    """哈希**盘上的原始字节**（流式，⛔ 不整文件读进内存）。"""
    h = hashlib.sha256()
    with pathlib.Path(p).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_sha(d: pathlib.Path) -> tuple[str, int, int]:
    """目录内容总哈希 —— ⚠ 配方与 `_identity_sidecar_20261026.py::dir_digest` 逐字节相同。

    ⚠ 它**不是**「文件的哈希集合」：文件名、内容哈希、字节数三者都进总哈希
    ⇒ 改名 / 增删一个文件 / 内容变化 都会红。
    """
    d = pathlib.Path(d)
    h = hashlib.sha256()
    n_files = n_bytes = 0
    for f in sorted(x for x in d.rglob("*") if x.is_file()):
        rel = str(f.relative_to(d)).replace("\\", "/")
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(sha_file_bytes(f).encode("ascii"))
        h.update(b"\0")
        h.update(str(f.stat().st_size).encode("ascii"))
        h.update(b"\0")
        n_files += 1
        n_bytes += f.stat().st_size
    return h.hexdigest(), n_files, n_bytes


def resolve(p: str | pathlib.Path) -> pathlib.Path:
    p = pathlib.Path(str(p))
    return p if p.is_absolute() else (REPO / p)


def rel(p: pathlib.Path) -> str:
    try:
        return str(pathlib.Path(p).resolve().relative_to(REPO)).replace("\\", "/")
    except ValueError:
        return str(p)


def corpus_identity(cdir: str | pathlib.Path) -> dict:
    """语料身份。⚠ 缺文件 ⇒ **抛异常**，⛔ 不返回空字典（同族实伤：缺件被读成「没问题」）。"""
    cdir = resolve(cdir)
    if not cdir.is_dir():
        raise FileNotFoundError("⛔ 语料目录不存在：%s" % cdir)
    text, raw = {}, {}
    for n in CORPUS_FILES:
        f = cdir / n
        if not f.is_file():
            raise FileNotFoundError("⛔ 语料缺件：%s（名单见 CORPUS_FILES）" % f)
        text[n] = sha_text(f.read_text(encoding="utf-8"))
        raw[n] = sha_file_bytes(f)
    return {
        "corpus": rel(cdir),
        "corpus_sha256": text,             # ✅ 与 TRAIN_MANIFEST 可比
        "corpus_bytes_sha256": raw,        # ⛔ 与 TRAIN_MANIFEST 不可比（另一把尺子）
    }


def adapter_identity(adir: str | pathlib.Path) -> dict:
    """adapter 权重身份。⚠ 目录不存在 ⇒ 抛异常，⛔ 不静默给 0。"""
    adir = resolve(adir)
    if not adir.is_dir():
        raise FileNotFoundError("⛔ adapter 目录不存在（读数从此不可复核）：%s" % adir)
    total, nf, nb = dir_sha(adir)
    w = adir / "adapter_model.safetensors"
    return {
        "adapter": rel(adir),
        "adapter_sha256": total,                                   # 目录内容总哈希（== 旁挂）
        "adapter_model_sha256": sha_file_bytes(w) if w.is_file() else None,
        "adapter_files_n": nf,
        "adapter_bytes": nb,
    }


def base_from_manifest(manifest: dict) -> dict:
    """从**已落盘的** `TRAIN_MANIFEST.json` 取基座身份（⛔ 不解析源码）。"""
    m = manifest or {}
    return {"base": m.get("base"), "base_snapshot": m.get("base_snapshot"),
            "quant": m.get("quant")}


def read_train_manifest(adir: str | pathlib.Path) -> dict | None:
    p = resolve(adir) / "TRAIN_MANIFEST.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def identity_of(adapter, corpus=None, manifest: dict | None = None) -> dict:
    """拼成可直接 `payload.update(...)` 的身份块。

    ⚠ 任何一段**取不到**都抛异常 ⇒ 调用方要么带上中止，要么显式写 `"identity_error"`，
    ⛔ 不许「缺了就少几个键」—— 那会让产物看起来正常却仍然不可复核。
    """
    out = {"identity_version": 1}
    out.update(adapter_identity(adapter))
    if corpus is not None:
        out.update(corpus_identity(corpus))
    man = manifest if manifest is not None else read_train_manifest(adapter)
    if man is None:
        out["train_manifest"] = None      # ⚠ 显式记「没有」，⛔ 不省略这个键
    else:
        out["train_manifest"] = {
            "n_train": man.get("n_train"),
            "config_name": man.get("config_name"),
            "total_opt_steps": man.get("total_opt_steps"),
            "finished_at": man.get("finished_at"),
            "corpus": man.get("corpus"),
            "corpus_sha256": man.get("corpus_sha256"),
        }
        out.update(base_from_manifest(man))
    return out


def corpus_matches_training(ident: dict) -> bool | None:
    """⭐ 本模块的**要害判据**：这个 adapter 是否就训在**这份**语料上。

    返回 True / False / **None（判不了）** —— ⚠ 三者必须分开，
    同族实伤：`NONE_UNUSED` 那种占位串被当成「目录」算出一个哈希，读起来一样正常。
    """
    man = ident.get("train_manifest") or {}
    a, b = man.get("corpus_sha256"), ident.get("corpus_sha256")
    if not isinstance(a, dict) or not isinstance(b, dict):
        return None
    keys = set(CORPUS_FILES)
    if not keys <= set(a) or not keys <= set(b):
        return None
    return all(a[k] == b[k] for k in keys)


# ═══════════════ 谁算「真·学生读数」（脚手架判定）═══════════════
# ⚠ 这条谓词原先在**四个**工具里各写一遍，而且都是一张 **4 前缀**的名单 ⇒ 漏了 `_negctl_*`。
#   实测代价（2026-10-26）：15 件负控副本被当成真读数 ⇒
#   读数 375→360 · ≥2 读数组 17→7 · 「组内读数不一致」11 组→6 组。
# ⭐ 所以它只定义在**这一处**，四个审计工具都 import（准则 23：一个谓词该用在几处，要枚举）。
SCAFFOLD_SEG_PREFIX = (
    "_fix", "_fixture", "_negctl", "_badfeed",
    "_noop", "_feed", "_selftest", "_rcguard",
)
SCAFFOLD_SEG_EXACT = {"_st24"}


def is_scaffold_relpath(rel: str) -> bool:
    """`rel` = 相对 `logs/tmp/_mc4/` 的路径（`/` 或 `\\` 分隔）。

    ⛔ 只看**首段**不够：`_ruler_runs/_FEED_echo_arms_L0.json` 的首段是 `_ruler_runs`，
       而它是一件**喂靶件**（`_feed_echo_arm.py` 写的，故意把 15 行 ok 改 True）。
    ⚠ `_arms_7b` **不在**此列 —— 它放的是真 adapter；`_raw` 也不在 —— 它放的是原始输出。
    """
    for s in rel.replace("\\", "/").split("/"):
        s = s.lower()          # ⚠ 必须转小写：喂靶件叫 `_FEED_echo_arms_L0.json`（大写）
        if s in SCAFFOLD_SEG_EXACT or any(s.startswith(p) for p in SCAFFOLD_SEG_PREFIX):
            return True
    return False
