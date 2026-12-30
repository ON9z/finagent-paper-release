# -*- coding: utf-8 -*-
"""自动通路域普查（8 类载体）—— 回答「**有没有任何自动通路会做 X**」这一类问题。

⚠ 为什么要有这个脚本
    账本里一族条目（23 条）的证据原来都写成「`.githooks/pre-commit` 与 `src/agent/scheduler.py`
    内 X 0 命中 ⇒ 无自动通路」。**那两样不是「自动通路」的全部** —— 另外还有 6 个 Claude 钩子命令、
    6 个钩子脚本、39 个计划任务（定义 + 目标文件）、watchdog、启动目录项。
    ⭐ 本脚本把**这个域的全部名字**列出来、逐类展开成文本，再对给定标记做命中扫描，
      并把**命中原文**打出来（⛔ 不替你判读：命中 ≠ 该条被守了）。

⭐ 用法（⛔ 本脚本**不接任何钩子 / 计划任务 / 自动调用**，只能人手跑）
    python -X utf8 scripts/_auto_path_census.py                 # 只打域表
    python -X utf8 scripts/_auto_path_census.py --marker 906 --marker ICC
    python -X utf8 scripts/_auto_path_census.py --selftest      # 域表 + 双向自证
    python -X utf8 scripts/_auto_path_census.py --root <目录>   # ⚠ 入口自证用：换仓根

⚠ `--root` 只影响**仓根**（`PC` / `SC` / `WD` / `T2` 的相对路径解析），⛔ 不影响
  `HOME`（钩子设置、计划任务、启动目录是**本机**的，不是仓的）。
  指到一个**不存在**或**空**的目录 ⇒ 那几类**读不出来** ⇒ rc=2 + 打印「判不了」。
  （2026-11-02 team-lead 条件 4：入口条件不成立时也必须红，⛔ 不是 rc=0 + 空结果。）

⭐ 返回码契约（照抄 `_ruler_leak_census.py`）
    0 = 8 类全部读到
    2 = **任一类读不出来** ⇒ 打印「判不了」+ 是哪一类 + 原因，⛔ 绝不折成 0 命中
    3 = `--selftest` 的控制失败（机制无效 ⇒ 本次读数不可用）

⚠ `--fail-class CODE` 只给自证用：人为让某一类读不出来，用来证明「入口条件不成立时
   它真的会 rc=2」。（准则 10：没跑 ≠ 通过。）

================================================================================
⚠⚠ 本域**没查**的四项（写在这里，⛔ 别把「本脚本 0 命中」读成「不存在」）
================================================================================
1. **计划任务的 Triggers 时刻表** —— 本脚本读 Name/Path/State/Exec/Args，⛔ 不读
   `(Get-ScheduledTask).Triggers`（何时触发、是否 Enabled、重复间隔）。所以
   「某任务存在」≠「它在跑」，见 `Get-ScheduledTaskInfo.LastTaskResult`。
2. **T2 只展开一层** —— 只读任务 Exec/Args 直接点名的 .py/.bat/.cmd/.vbs/.ps1。
   ⛔ 不跟 `.bat` 里再调的下一个脚本，⛔ 不跟被 import 的模块，⛔ 不跟 `cmd /c` 套娃。
3. **H2 只覆盖钩子命令直接点名的脚本** —— 同 2 的一层限制；⛔ 不展开 import 图。
4. **其它自动通路**：Windows 服务、注册表 Run 键、组策略登录脚本、WSL cron、
   浏览器扩展、以及**期货线 18 个任务（FinAgent_Futures*）的业务逻辑** ——
   ⛔ 本脚本只把它们当**文本载体**读（存在性 + 字面命中），⛔ 不判其业务语义。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HOME = pathlib.Path(os.environ.get("USERPROFILE") or r"C:/Users/<USER>")
ROOT = HOME / "finagent"
CLAUDE_DIR = HOME / ".claude"

# ⚠ 只给 `--root` 入口自证用。⛔ 不改 HOME（钩子/任务/启动目录是**本机**的，不是仓的）。
_ROOT_OVERRIDE: pathlib.Path | None = None


def current_root() -> pathlib.Path:
    return _ROOT_OVERRIDE if _ROOT_OVERRIDE is not None else ROOT

# 键名 ⛔ 不要改：报告 §9.1 的表格按这个顺序读。
ORDER = ["H1", "H2", "T1", "T2", "PC", "SC", "WD", "ST"]
CLASS_NAMES = {
    "H1": "Claude 钩子命令",
    "H2": "Claude 钩子脚本",
    "T1": "计划任务定义",
    "T2": "计划任务目标文件",
    "PC": ".githooks/pre-commit",
    "SC": "src/agent/scheduler.py",
    "WD": "watchdog（.bat/.vbs）",
    "ST": "启动目录项",
}

# 计划任务域的定义：TaskName 以 FinAgent 开头（2026-11-02 实测 = 39 / 全机 221）
TASK_PREFIX = "FinAgent"
# 内部正控：它必须在这个域里，否则说明这次读到的不是本机那台调度器
TASK_CONTROL = "FinAgent_ConceptBoard"

_FILE_RE = re.compile(
    r"[A-Za-z]:[\\/][^\s\"|>]+\.(?:py|bat|cmd|vbs|ps1)"
    r"|(?<![\w/\\])[\w./\\-]+\.(?:py|bat|cmd|vbs|ps1)"
)


class Unreadable(Exception):
    """某类载体读不出来 ⇒ 判不了（⛔ 不是 0 命中）。"""


# --------------------------------------------------------------------------- 读
def read_text(p: pathlib.Path) -> str:
    if not p.exists():
        raise Unreadable(f"文件不存在: {p}")
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError as e:  # pragma: no cover - 权限/占用
        raise Unreadable(f"读取失败 {p}: {e}") from e


def _ps_json(cmd: str) -> str:
    """跑 PowerShell 并把 stdout 当 UTF-8 解（先显式设 OutputEncoding）。"""
    full = "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; " + cmd
    try:
        cp = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", full],
            capture_output=True, timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as e:
        raise Unreadable(f"powershell 调不起来: {e}") from e
    raw = cp.stdout
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise Unreadable("powershell 输出无法解码（utf-8/gbk 都失败）")


# --------------------------------------------------------------------- H1 / H2
def hook_commands() -> list[str]:
    p = CLAUDE_DIR / "settings.json"
    if not p.exists():
        raise Unreadable(f"钩子设置不存在: {p}")
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError as e:
        raise Unreadable(f"钩子设置不是合法 JSON: {e}") from e
    cmds: list[str] = []
    for _event, groups in (d.get("hooks") or {}).items():
        for g in groups or []:
            for hk in (g.get("hooks") or []):
                c = (hk or {}).get("command") or ""
                if c.strip():
                    cmds.append(c)
    if not cmds:
        raise Unreadable("settings.json 里读到 0 条钩子命令")
    return cmds


_BARE_ABS_RE = re.compile(r"[A-Za-z]:[\\/][^\s\"|>]+|/[a-zA-Z]/[^\s\"'|>]+")


def _cmd_to_paths(cmd: str) -> list[pathlib.Path]:
    """从一条钩子命令里解出脚本路径（⛔ 不解参数，只取像文件的那些 token）。

    ⚠ 有两条通道：① 带脚本后缀的（.py/.bat/...）；② **没有后缀的**（如
      `timeline-stop-hook` 是一个无扩展名的 bash 脚本 —— 2026-11-02 实测漏过一次）。
    """
    out: list[pathlib.Path] = []
    for rx in (_FILE_RE, _BARE_ABS_RE):
        for m in rx.finditer(cmd):
            raw = m.group(0).strip('"')
            # MSYS 风格 /c/Users/... → C:/Users/...
            if re.match(r"^/[a-zA-Z]/", raw):
                raw = raw[1] + ":" + raw[2:]
            out.append(pathlib.Path(raw))
    return out


def hook_scripts(cmds: list[str]) -> list[pathlib.Path]:
    seen: dict[str, pathlib.Path] = {}
    for c in cmds:
        for p in _cmd_to_paths(c):
            if p.suffix.lower() in (".py", ".bat", ".cmd", ".ps1", ".sh") or p.name == "timeline-stop-hook":
                if p.exists() and p.is_file():
                    seen[str(p).lower()] = p
    if not seen:
        raise Unreadable("6 条钩子命令里解不出任何一个存在的脚本文件")
    return list(seen.values())


# --------------------------------------------------------------------- T1 / T2
def scheduled_tasks() -> tuple[int, list[dict]]:
    cmd = (
        "$all=@(Get-ScheduledTask); "
        "@{all_count=$all.Count; tasks=@($all | Where-Object { $_.TaskName -like "
        f"'{TASK_PREFIX}*' "
        "} | ForEach-Object { $acts=@($_.Actions); "
        "$ex=($acts | ForEach-Object { $_.Execute }) -join ' ;; '; "
        "$ar=($acts | ForEach-Object { $_.Arguments }) -join ' ;; '; "
        "[pscustomobject]@{Name=$_.TaskName; Path=$_.TaskPath; State=[string]$_.State; "
        "Exec=$ex; Args=$ar} })} | ConvertTo-Json -Depth 5 -Compress"
    )
    txt = _ps_json(cmd)
    try:
        d = json.loads(txt)
    except json.JSONDecodeError as e:
        raise Unreadable(f"计划任务输出不是合法 JSON（len={len(txt)}）: {e}") from e
    if not isinstance(d, dict):
        raise Unreadable(f"计划任务输出形状异常: {type(d).__name__}")
    all_count = int(d.get("all_count") or 0)
    tasks = d.get("tasks") or []
    if isinstance(tasks, dict):
        tasks = [tasks]
    # ⚠ 三层正控：全机任务数 > 0 · 本域任务数 > 0 · 已知任务在域内
    #   （`schtasks //query` 在 MSYS 下 rc=0 + GBK stderr、输出为空 —— 那种「空」看起来像「没有任务」）
    if all_count <= 0:
        raise Unreadable("Get-ScheduledTask 返回 0 个任务（正控失败）")
    if not tasks:
        raise Unreadable(f"{TASK_PREFIX}* 匹配到 0 个任务（正控失败）")
    if not any(t.get("Name") == TASK_CONTROL for t in tasks):
        raise Unreadable(f"正控任务 {TASK_CONTROL} 不在域内 ⇒ 这次读到的不是本机调度器")
    return all_count, tasks


def task_text(t: dict) -> str:
    return (f"{t.get('Name','')} | {t.get('Path','')} | State={t.get('State','')} | "
            f"Exec={t.get('Exec','')} | Args={t.get('Args','')}")


def task_targets(tasks: list[dict]) -> tuple[list[tuple[str, str]], list[str]]:
    """→ ([(路径, 文本)], [缺失/跳过的路径])。只展开一层。"""
    items: dict[str, str] = {}
    missing: list[str] = []
    for t in tasks:
        blob = f"{t.get('Exec','')} {t.get('Args','')}"
        for m in _FILE_RE.finditer(blob):
            raw = m.group(0).strip('"')
            p = pathlib.Path(raw)
            cands = [p] if p.is_absolute() else [current_root() / raw, current_root() / "scripts" / raw]
            hit = next((c for c in cands if c.exists() and c.is_file()), None)
            if hit is None:
                if raw not in missing:
                    missing.append(raw)
                continue
            items[str(hit)] = read_text(hit)
    if not items:
        raise Unreadable("39 个任务的目标文件一个都没读出来（正控失败）")
    return sorted(items.items()), missing


# ---------------------------------------------------------------------- 载体
def carriers() -> tuple[dict[str, list[tuple[str, str]]], list[str], dict[str, str]]:
    """→ (8 类载体, 判不了的类, 每类的来源说明)。读不出的类**不进字典**，进 `bad`。"""
    car: dict[str, list[tuple[str, str]]] = {}
    bad: list[str] = []
    src: dict[str, str] = {}

    try:
        cmds = hook_commands()
        car["H1"] = [(f"cmd#{i+1}", c) for i, c in enumerate(cmds)]
        src["H1"] = f"{CLAUDE_DIR / 'settings.json'} · {len(cmds)} 条"
    except Unreadable as e:
        bad.append(f"H1:{e}"); src["H1"] = "判不了"

    try:
        hs = hook_scripts(cmds) if "H1" in car else None
        if hs is None:
            raise Unreadable("H1 判不了 ⇒ H2 无法解出")
        car["H2"] = [(str(p), read_text(p)) for p in hs]
        src["H2"] = "由 H1 命令解析 · 只一层"
    except Unreadable as e:
        bad.append(f"H2:{e}"); src["H2"] = "判不了"

    tasks: list[dict] = []
    try:
        all_count, tasks = scheduled_tasks()
        car["T1"] = [(t.get("Name", "?"), task_text(t)) for t in tasks]
        src["T1"] = f"Get-ScheduledTask · 全机 {all_count} / {TASK_PREFIX}* {len(tasks)}"
    except Unreadable as e:
        bad.append(f"T1:{e}"); src["T1"] = "判不了"

    try:
        if not tasks:
            raise Unreadable("T1 判不了 ⇒ T2 无法解出")
        items, missing = task_targets(tasks)
        car["T2"] = items
        src["T2"] = (f"由 T1 的 Exec/Args 解析 · 只一层 · {len(items)} 项"
                     + (f" · {len(missing)} 个引用文件缺失" if missing else ""))
    except Unreadable as e:
        bad.append(f"T2:{e}"); src["T2"] = "判不了"

    for code, p in (("PC", current_root() / ".githooks/pre-commit"), ("SC", current_root() / "src/agent/scheduler.py")):
        try:
            car[code] = [(str(p), read_text(p))]
            src[code] = str(p)
        except Unreadable as e:
            bad.append(f"{code}:{e}"); src[code] = "判不了"

    try:
        wd = [p for p in (current_root() / "watchdog.bat", current_root() / "watchdog_hidden.vbs")]
        present = [p for p in wd if p.exists()]
        if not present:
            raise Unreadable("watchdog.bat 与 watchdog_hidden.vbs 都不存在")
        car["WD"] = [(p.name, read_text(p)) for p in present]
        src["WD"] = " · ".join(p.name for p in present)
    except Unreadable as e:
        bad.append(f"WD:{e}"); src["WD"] = "判不了"

    try:
        st = HOME / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup"
        if not st.exists():
            raise Unreadable(f"启动目录不存在: {st}")
        entries = sorted(st.iterdir())
        car["ST"] = [(p.name, p.name) for p in entries]
        src["ST"] = f"{st} · {len(entries)} 项"
    except Unreadable as e:
        bad.append(f"ST:{e}"); src["ST"] = "判不了"

    return car, bad, src


# ----------------------------------------------------------------------- 扫描
def scan(marker: str, car: dict[str, list[tuple[str, str]]]) -> list[dict]:
    """字面子串扫描（ASCII 大小写不敏感，中文原样）。返回每一处命中。"""
    ml = marker.lower()
    out = []
    for cls in ORDER:
        for name, text in car.get(cls, []):
            low = text.lower()
            idx = low.find(ml)
            if idx < 0:
                continue
            ln = text[:idx].count("\n") + 1
            lines = text.splitlines()
            line = lines[ln - 1].strip() if lines else ""
            out.append({"cls": cls, "name": name, "n": low.count(ml), "line": ln, "text": line[:120]})
    return out


def short(path: str) -> str:
    return str(path).replace("\\", "/").rsplit("/", 1)[-1]


def hits_by_class(marker: str, car: dict[str, list[tuple[str, str]]]) -> dict[str, list]:
    """→ {类: [(name, n, line_no, line_text), ...]}（按 ORDER 顺序）。"""
    out: dict[str, list] = {}
    for h in scan(marker, car):
        out.setdefault(h["cls"], []).append((h["name"], h["n"], h["line"], h["text"]))
    return {k: out[k] for k in ORDER if k in out}


def table_rows(family: dict, car: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str, str, str]]:
    """→ [(id, 标记, 命中摘要, 落点摘要)]，供报告直接写表（准则 32：⛔ 不经人手抄）。"""
    rows = []
    for iid, (marks, _note) in family.items():
        if not marks:
            rows.append((iid, "（无）", "—", "原证据未写标记 ⇒ 不可证伪"))
            continue
        tot, where, parts = 0, [], []
        for m in marks:
            h = hits_by_class(m, car)
            n = sum(x[1] for xs in h.values() for x in xs)
            tot += n
            if not h:
                parts.append(f"{m}=0")
                continue
            # ⚠ 每类里的**每一个文件**都要列出来并各带它自己的命中数 ——
            #   只写 xs[0]（第一个文件）+ 全类和 会把「2+2」显示成「first.py×4」。
            inner = " ".join(
                f"{c}:" + "+".join(f"{short(x[0])}×{x[1]}" for x in xs) for c, xs in h.items())
            parts.append(f"{m}={n}（{inner}）")
            where.extend(f"{c}·{'+'.join(short(x[0]) for x in xs)}" for c, xs in h.items())
        rows.append((iid, " / ".join(marks), f"{tot} 处：" + "；".join(parts),
                     "·".join(sorted(set(where))) or "8 类全 0"))
    return rows


# ----------------------------------------------------------------------- 输出
def print_domain(car, bad, src) -> None:
    print("=" * 88)
    print("域表（8 类载体 —— 这一张就是「自动通路」这个域的全部名字）")
    print("=" * 88)
    tot_items = tot_chars = 0
    for cls in ORDER:
        items = car.get(cls)
        if items is None:
            print(f"  {cls:3s} {CLASS_NAMES[cls]:22s} **判不了**  ← {src.get(cls, '')}")
            continue
        chars = sum(len(t) for _, t in items)
        tot_items += len(items)
        tot_chars += chars
        note = f"  ← {src.get(cls, '')}" if src.get(cls) else ""
        print(f"  {cls:3s} {CLASS_NAMES[cls]:22s} {len(items):3d} 项 · {chars:>9,d} 字符{note}")
    print(f"  {'':3s} {'合计':22s} {tot_items:3d} 项 · {tot_chars:>9,d} 字符")
    if bad:
        print("\n⚠ **判不了**（⛔ 这些类不能读成 0 命中）：")
        for b in bad:
            print(f"    - {b}")


# --------------------------------------------------------------------- 接线自证
_WIRING_FILES = ["Makefile", "makefile", "GNUmakefile", "package.json",
                 "pyproject.toml", "pytest.ini", "tox.ini"]


def wiring_refs(name: str) -> list[str]:
    """→ [「路径:行号: 原文」] · 扫**接线域**：`tests/` + 构建/测试配置。

    ⚠ 域 = `tests/` + 上表那一排配置文件；8 类载体在 main 里用 `hits_by_class` **另算**。
      ⛔ **不扫 `scripts/`** —— 本脚本与它的薄壳都住在那儿，扫它就是自匹配（准则 31）。
      ⚠ `tests/` 读不到 ⇒ 返回一条带「判不了」的记项（⛔ 不静默当成 0）。
    """
    out: list[str] = []
    root = current_root()
    tdir = root / "tests"
    if tdir.is_dir():
        exts = (".py", ".bat", ".cmd", ".ps1", ".sh", ".txt", ".json", ".cfg", ".ini")
        for p in sorted(tdir.rglob("*")):
            if not (p.is_file() and p.suffix.lower() in exts):
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                out.append(f"{p}: <读不了 ⇒ 判不了>")
                continue
            for i, line in enumerate(txt.splitlines(), 1):
                if name.lower() in line.lower():
                    out.append(f"{p}:{i}: {line.strip()[:100]}")
    else:
        out.append(f"{tdir}: <tests/ 不存在 ⇒ 这一路判不了>")
    for fn in _WIRING_FILES:
        p = root / fn
        if not p.exists():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            out.append(f"{p}: <读不了 ⇒ 判不了>")
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            if name.lower() in line.lower():
                out.append(f"{p}:{i}: {line.strip()[:100]}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="自动通路域普查（8 类载体）")
    ap.add_argument("--marker", action="append", default=[], help="要扫的字面标记（可重复）")
    ap.add_argument("--selftest", action="store_true", help="双向自证：已知在的必须中、已知不在的必须 0")
    ap.add_argument("--cap", type=int, default=6, help="每个标记每类最多打几行命中原文")
    ap.add_argument("--fail-class", action="append", default=[], choices=ORDER,
                    help="⚠ 只给自证用：人为让该类读不出来，验证 rc=2")
    ap.add_argument("--root", default=None,
                    help="⚠ 只给入口自证用：换仓根（不存在/空 ⇒ PC·SC·WD 判不了 ⇒ rc=2）")
    args = ap.parse_args(argv)

    if args.root is not None:
        global _ROOT_OVERRIDE
        _ROOT_OVERRIDE = pathlib.Path(args.root)
        # ⚠ 入口条件不成立 ⇒ **当场** rc=2 + 判不了，⛔ 不是「跑完得 0 命中」。
        if not _ROOT_OVERRIDE.exists():
            print(f"判不了：--root 不存在: {_ROOT_OVERRIDE}")
            return 2
        if not _ROOT_OVERRIDE.is_dir():
            print(f"判不了：--root 不是目录: {_ROOT_OVERRIDE}")
            return 2

    try:
        car, bad, src = carriers()
    except Exception as e:  # noqa: BLE001 - 任何意外都必须是判不了，⛔ 不许崩成 traceback 被读成 0
        print(f"判不了：载体展开整体失败 —— {type(e).__name__}: {e}")
        return 2

    for cls in args.fail_class:
        car.pop(cls, None)
        src[cls] = "判不了（--fail-class 注入自证）"
        bad.append(f"{cls}:--fail-class 注入")

    print_domain(car, bad, src)

    rc = 2 if bad else 0

    if args.selftest:
        print("\n" + "=" * 88)
        print("自证 ①（正控：这些**必须**命中，否则机制无效）")
        print("=" * 88)
        controls = [
            ("backlog #80", "SC", "已知在 src/agent/scheduler.py"),
            ("concept_board", "T2", "已知在 concept_board_daily.bat"),
            ("data_integrity_sentinel", "T2", "已知在 backup_task.bat ← **T2 守卫的正控**"),
            ("check_pending.py", "H1", "已知在钩子命令里"),
        ]
        ok = True
        for marker, want_cls, why in controls:
            h = hits_by_class(marker, car)
            n = sum(x[1] for xs in h.values() for x in xs)
            got = list(h)
            good = bool(h) and want_cls in h
            ok &= good
            print(f"  {marker!r:26s} ⇒ {n:3d} 处 / 类 {got or '—'} "
                  f"{'✅' if good else '❌ 机制无效'}   ({why})")
            for cls, xs in h.items():
                for name, n, ln, line in xs[:2]:
                    print(f"        {cls} | {short(name)} | n={n} | L{ln} | {line[:80]}")

        print("\n自证 ①b（**成员**正控：这些文件必须出现在该类的项里 —— 守「T2 的【两个】独立缺口」，"
              "⛔ 不是「少算了 N 项」）")
        print("=" * 88)
        print("  ⚠ 一个成员正控只守一个缺口 —— 两条都要喂：")
        print("     缺口① 扩展名白名单缺 .ps1 ⇒ 只有 .ps1 项能证；缺口② 只读 Actions[0] ⇒ 只有第 2+ 个 action 里的项能证")
        members = {
            "T2": ["backup_task.bat", "concept_board_daily.bat",
                   "_fcup_min_backfill_all.py",           # 缺口②：只在 FinAgent_FuturesMinute 的**第 2 个** action 里
                   "_fcup_win_verifyprep_20261029.ps1"],  # 缺口①：只有 .ps1 进了白名单才可能出现
            "H2": ["check_pending.py", "timeline-stop-hook"],
        }
        for cls, wants in members.items():
            have = {short(n) for n, _ in car.get(cls, [])}
            for w in wants:
                good = w in have
                ok &= good
                print(f"  {cls} 含 {w:28s} {'✅' if good else '❌ 缺（该类的项没展开到）'}")

        print("\n自证 ②（负控：**必须 0 命中**，否则扫描是恒真的）")
        print("=" * 88)
        for marker in ("zzz_never_exists_zzz",):
            h = hits_by_class(marker, car)
            good = not h
            ok &= good
            print(f"  {marker!r:26s} ⇒ {sum(len(v) for v in h.values()):3d} 处  "
                  f"{'✅' if good else '❌ 负控命中 ⇒ 扫描无效'}")

        print("\n自证 ③（本脚本与薄壳**没有**接线 —— 条件 1/2）")
        print("=" * 88)
        for nm in ("_auto_path_census", "family_carrier_check"):
            h = hits_by_class(nm, car)
            refs = wiring_refs(nm)
            # ⚠ 「判不了」记项也算不通过：读不到 ≠ 没有（准则 06/08）
            good = (not h) and (not refs)
            ok &= good
            print(f"  {nm:24s} ⇒ 8 类载体 {sum(len(v) for v in h.values())} 处 · "
                  f"tests/+构建配置 {len(refs)} 处  "
                  f"{'✅ 未接任何通路' if good else '❌ 被接线了 / 有域读不到'}")
            for r in refs[:10]:
                print(f"        {r}")
            for cls, xs in h.items():
                print(f"        {cls}: " + ", ".join(short(x[0]) for x in xs))
        print("  构建/测试配置存在性：" + " · ".join(
            f"{fn}={'有' if (current_root() / fn).exists() else '无'}" for fn in _WIRING_FILES))

        print("\n自证 ④（入口条件不成立时它也会红 —— 条件 4）")
        print("=" * 88)
        for cls in ORDER:
            try:
                cp = subprocess.run(
                    [sys.executable, "-X", "utf8", __file__, "--fail-class", cls, "--marker", "x"],
                    capture_output=True, timeout=300,
                )
                got_rc = cp.returncode
                said = "判不了" in cp.stdout.decode("utf-8", "replace")
            except (OSError, subprocess.SubprocessError) as e:  # pragma: no cover
                got_rc, said = -1, False
                print(f"        （子进程失败: {e}）")
            good = got_rc == 2 and said
            ok &= good
            print(f"  --fail-class {cls} ⇒ rc={got_rc} · 打印「判不了」={'是' if said else '否'} "
                  f"{'✅' if good else '❌ 判不了没被兑现'}")

        print("\n⚠ **正控覆盖 5/8 类**：H1 · H2 · T1 · T2 · SC 有【标记正控】；"
              "PC / WD / ST 只有【结构检查】（项数 > 0 且读到过内容）。")
        print("   ⇒ ⚠ ST 是 **2 项 / 33 字符** —— 那只证明【启动目录非空】，⛔ 不证明它里面的东西是自动通路。"
              "H2 的正控与 H1 共用 check_pending.py。")

        print("\n" + "=" * 88)
        if not ok:
            print("自证结论：❌ 失败 ⇒ 本次读数不可用（rc=3）")
            rc = 3
        elif rc == 2:
            print("自证结论：控制全绿，但**有类判不了** ⇒ rc=2（⛔ 不折成 0）")
        else:
            print("自证结论：✅ 双向通过（正控全中 / 负控为 0 / 未接线）⇒ rc=0")

    if args.marker:
        print("\n" + "=" * 88)
        print("标记命中（⛔ 命中 ≠ 该条被守：判读列才是结论，命中只是读数）")
        print("=" * 88)
        for m in args.marker:
            h = hits_by_class(m, car)
            n = sum(len(v) for v in h.values())
            print(f"\n--- {m!r}: {n} 处")
            if not n:
                print("    （8 类全 0" + ("，但**有类判不了** ⇒ 不可读成不存在" if bad else "）"))
            for cls, xs in h.items():
                print(f"    {cls}: " + ", ".join(f"{short(x[0])}×{x[1]}(L{x[2]})" for x in xs))
                for name, cnt, ln, line in xs[: args.cap]:
                    print(f"        ↳ {short(name)}: L{ln} | {line[:100]}")

    return rc


if __name__ == "__main__":
    sys.exit(main())
