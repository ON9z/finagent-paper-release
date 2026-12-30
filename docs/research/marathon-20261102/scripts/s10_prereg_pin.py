# -*- coding: utf-8 -*-
r"""C1 预注册文件的**机器可查钉死**（sha256 / sha16）。

## 为什么需要它

team-lead 2026-11-02：`_s3_aggregate_20261102.py` 曾经**只打印**预注册的 sha16 却**从不比对** ——
「打印」看起来像「校验」，实际是一句无人消费的输出（准则：[9] 接线 ≠ 生效）。
所以本件把「比对」做成退出码：执行者必须在**任何 GPU 任务之前**跑

    python -X utf8 docs/research/marathon-20261102/scripts/s10_prereg_pin.py --verify --pin <pin.json>

rc=0 才许开跑；rc=3 ⇒ 预注册被改过 ⇒ ⛔ 停。

## 三个动作

* `--emit`   计算并落盘 pin（已存在则**拒绝**，除非 `--force` —— 重冻结必须留痕）
* `--verify` 复算并与 pin 比对（rc 0 一致 / 3 不一致 / 2 缺前置）
* `--selftest` 负控：证明「改一个字节」真的会红（⛔ 不是「我写了校验」）

⛔ 零 GPU · 零 API · 只读预注册文件，只写 pin。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
DOCDIR = HERE.parent
TARGET = DOCDIR / "PREREG-C1-corpus-block-20261102.md"
PIN = DOCDIR / "PREREG-C1-corpus-block-20261102.pin.json"


def sha256_of(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def emit(target: pathlib.Path, pin: pathlib.Path, force: bool) -> int:
    if not target.exists():
        print(f"[FATAL] 缺预注册文件 {target}")
        return 2
    if pin.exists() and not force:
        print(f"[FATAL] {pin.name} 已存在 ⇒ 拒绝覆盖。")
        print("       重冻结必须先归档旧 pin 再加 --force（冻结件不许静默换代）。")
        return 4
    h = sha256_of(target)
    rec = {
        "file": target.name,
        "bytes": target.stat().st_size,
        "sha256": h,
        "sha16": h[:16],
        "pinned_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pinned_at_local": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
        "pinned_by": "docs/research/marathon-20261102/scripts/s10_prereg_pin.py",
        "purpose": "C1 语料腿配对区组确认实验 —— 在任何 GPU 任务之前冻结",
    }
    pin.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"[PIN] {target.name}")
    print(f"      bytes={rec['bytes']} · sha256={rec['sha256']} · sha16={rec['sha16']}")
    print(f"      写入 {pin}")
    return 0


def verify(target: pathlib.Path, pin: pathlib.Path) -> int:
    if not target.exists():
        print(f"[FATAL] 缺预注册文件 {target}")
        return 2
    if not pin.exists():
        print(f"[FATAL] 缺 pin 文件 {pin}（先用 --emit 生成）")
        return 2
    rec = json.loads(pin.read_text(encoding="utf-8"))
    got = sha256_of(target)
    nb = target.stat().st_size
    print(f"  钉住：bytes={rec['bytes']} · sha256={rec['sha256']}")
    print(f"  现在：bytes={nb} · sha256={got}")
    if got != rec["sha256"] or nb != rec["bytes"]:
        print("  ⛔ 不一致 —— 预注册文件在冻结之后被改过 ⇒ 本次运行作废，⛔ 不许开跑。")
        return 3
    print(f"  ✓ 一致 · sha16={rec['sha16']} · 冻结于 {rec['pinned_at_local']}")
    return 0


def selftest() -> int:
    """负控：必须证明 (a) 原件绿、(b) 改一个字节红、(c) 错哈希红。"""
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        t = pathlib.Path(td)
        d = t / "PREREG.md"
        p = t / "PREREG.pin.json"
        d.write_text("冻结内容 ABC\n", encoding="utf-8")
        rc = emit(d, p, force=False)
        print(f"  selftest ① emit rc={rc}（期望 0）")
        bad += 0 if rc == 0 else 1

        rc = verify(d, p)
        print(f"  selftest ② 未改动 verify rc={rc}（期望 0）")
        bad += 0 if rc == 0 else 1

        rc = emit(d, p, force=False)
        print(f"  selftest ③ 重复 emit rc={rc}（期望 4 · 拒绝静默换代）")
        bad += 0 if rc == 4 else 1

        d.write_text("冻结内容 ABD\n", encoding="utf-8")   # 改 1 个字符
        rc = verify(d, p)
        print(f"  selftest ④ 改 1 个字符 verify rc={rc}（期望 3 —— 这就是「真的会红」）")
        bad += 0 if rc == 3 else 1

        shutil.copy(d, t / "gone.md")
        rc = verify(t / "gone.md", t / "missing.pin.json")
        print(f"  selftest ⑤ 缺 pin rc={rc}（期望 2 · 入口条件不成立也必须红）")
        bad += 0 if rc == 2 else 1
    print(f"  selftest 结果：{'✓ 全绿' if bad == 0 else f'⛔ {bad} 条不符'}")
    return 0 if bad == 0 else 4


def main() -> int:
    args = sys.argv[1:]
    target = TARGET
    pin = PIN
    if "--doc" in args:
        target = pathlib.Path(args[args.index("--doc") + 1])
    if "--pin" in args:
        pin = pathlib.Path(args[args.index("--pin") + 1])
    if "--selftest" in args:
        return selftest()
    if "--emit" in args:
        return emit(target, pin, force="--force" in args)
    if "--verify" in args:
        return verify(target, pin)
    print(__doc__)
    print(f"默认目标：{TARGET}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
