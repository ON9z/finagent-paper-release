# -*- coding: utf-8 -*-
r"""凭据**在仓根、且两个名字是同一个文件**的守卫（2026-11-06 政策翻转后的目标态）。

## 现在守什么（本文件的**当前**判据，⛔ 不是下面那段历史）

| # | 断言 | 它挡住的是哪一种坏法 |
|---|---|---|
| ① | 仓根 `.env`/`.env.local` 与 `secrets_dir()` 同名文件是**同一个文件**（同 inode） | 有人把它们换成两份独立拷贝 ⇒ 内容静默分叉（改仓根不生效 / 改仓外不生效） |
| ② | `.env` / `.env.local` **必须**被 `.gitignore` 覆盖 | 忽略行被删 ⇒ 一条 `git add -A` 把真凭据提交进去 |
| ③ | `secrets_dir()` **不在仓库树内** | 有人用 `FINAGENT_SECRETS_DIR=.` 把「回退」变成「第二个仓内副本」 |
| ④ | `src/`（**运行时面**）直读仓根 `.env` 的文件 = **一个封闭集合** | 绕过 `env_boot` ⇒ 加载顺序与分叉告警对它不生效（口径不唯一） |
| ⑤ | `.env.example` 的键名 ⊇ 真凭据文件的键名 | 模板腐烂 ⇒ 下一个人照它重建会缺键 |

⚠ ①④ 都是**双向**断（准则 5）：多出来 ⇒ 红；少掉 ⇒ 也红（白名单/名单过期会掩盖未来新增项 —— 准则 13）。

## 2026-11-06 政策翻转（有授权，⛔ 不是我自己改的口径）

- 用户逐字：「把 .env 放回 C:/Users/<USER>\finagent\.env」+「允许改机制」。
- `W10`（2026-11-05）的目标态「凭据只在仓外」**作废**；新目标态 = **仓根为准，仓外是同 inode 的第二个名字**。
- ① 的判据从「仓根**没有** `.env`」翻成「两个名字**必须**是同一个文件」；
  ② 从「`.gitignore` **不许**盖住 `.env`」翻成「**必须**盖住」。
  ⭐ 两条**必须同时**成立：只满足 ② 而不满足 ① ⇒ 两份独立拷贝，静默分叉；
  只满足 ① 而不满足 ② ⇒ 一份真凭据等着被 `git add`。
- ⚠ `W10` 想防的那件事（`git clean -Xf` 一条命令删光凭据）**仍然被防着**：删掉仓根那个名字，
  内容仍在仓外那个名字下。⇒ 本文件**没有**丢掉那条保护，只是换了守它的判据。

## SUNSET（这条回退什么时候删）

`src/utils/env_boot.py` 的第 3 步（仓外**回退**）在 **2026-11-12** 复核：
① 仍成立（两个名字同一文件）⇒ 回退那一步可以删。⚠ 本文件**不设**时间炸弹
（到点自己变红的测试与代码质量无关，只会被当成噪声关掉）—— 到点由人/账本执行。

## 历史（保留，⛔ 不再是现状）

`P11`（2026-09-26）曾把 `.env` 做成 **tracked 空壳**、真值放 `.env.local`；**当天即回退**
（`994c8c8f`）—— 那是**半修复**（准则 17）：只换壳、⛔ 没迁读者 ⇒ 全仓读者拿空值静默失败。
⭐ 它留下的那条教训仍然有效：**换存储介质时必须同时迁移读者和守卫，否则只是把一种故障换成另一种**
（本文件 2026-11-06 就是那次迁移的镜像操作：换回来时，①② 必须**一起**翻）。

## 自证（准则 10：守卫必须拿已知坏样本喂一遍会红）

- `test_samefile_check_is_not_vacuous`：两份独立文件 ⇒ 必须判「不是同一文件」；硬链接 ⇒ 必须判「是」。
- `test_gitignore_check_is_not_vacuous`：临时 git 仓库里没有忽略行 ⇒ 不命中；写上去 ⇒ 命中。
- `test_loader_reads_repo_root_first` / `test_fallback_cannot_override` /
  `test_divergence_warning_names_keys_not_values`：从 **`load_env()` 入口**进去量，
  且**双向**（主路径生效 / 回退只在主路径空时生效 / 回退⛔ 不许覆盖 / 告警只出键名不出值）。
  ⚠ 这三条是 2026-11-06 补的：上一版的自证全都停在**辅助函数**上，`load_env()` 的顺序从未被端到端测过
  （同族实伤：`work-style-selftest-proves-it-can-fire-not-that-it-covers`）。
⛔ 合成样本里**不写真凭据**（用 `CHANGEME` 之类的假值）。
"""
from __future__ import annotations

import ast
import os
import re
import subprocess
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_EXAMPLE = _ROOT / ".env.example"
_NAMES = (".env", ".env.local")


# ─────────────────── ① 两个名字必须指向同一个文件 ───────────────────

def _same_file(a: Path, b: Path) -> bool:
    """`os.path.samefile` 的薄包装。⭐ 单独成函数 = 可喂靶。"""
    return os.path.samefile(a, b)


def test_env_names_are_the_same_file():
    from src.utils.env_boot import secrets_dir

    sec = Path(secrets_dir())
    present = [n for n in _NAMES if (_ROOT / n).is_file() or (sec / n).is_file()]
    if not present:
        pytest.skip("仓根与 %s 都没有凭据文件（本机未部署）⇒ 本条不适用" % sec)

    problems: list[str] = []
    for n in present:
        a, b = _ROOT / n, sec / n
        if not a.is_file() or not b.is_file():
            problems.append(
                "⛔ %s 只在%s存在（仓根=%s · 仓外=%s）⇒ 缺少的是**第二个名字**，不是「暂时没部署」。"
                % (n, "仓根" if a.is_file() else "仓外", a.is_file(), b.is_file()))
        elif not _same_file(a, b):
            problems.append(
                "⛔ %s 两侧是**两份不同文件**（inode %d vs %d）⇒ 改哪一份都不会同步，"
                "而症状是「改了不生效」，没有任何报错。修法：删掉仓根那份，"
                "`os.link(<仓外>, <仓根>)` 建硬链接。"
                % (n, a.stat().st_ino, b.stat().st_ino))
    assert not problems, "\n".join(problems)


# ─────────────────── ② 必须被 .gitignore 覆盖（防误入库） ───────────────────

def _git_ignored(root: Path, relpath: str) -> bool:
    """`git check-ignore` 是否命中。⚠ 三条出口必须分开：0=命中 / 1=不命中 / 其它=**判不了**。

    ⭐ 为什么「判不了」必须炸而不是返回 False（准则 10「没跑 ≠ 通过」）：
    `git check-ignore` 在**非仓库目录**里也返回非 0（实测 128）—— 若把非 0 一律读成
    「不命中」，那么「git 坏了 / cwd 错了」会被读成「本断言通过」。
    """
    r = subprocess.run(["git", "check-ignore", "-v", "--no-index", relpath],
                       cwd=str(root), capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0:
        return True
    if r.returncode == 1:
        return False
    raise AssertionError(
        "⛔ `git check-ignore` 判不了（rc=%d）⇒ **本次不等于通过**。stderr=%r"
        % (r.returncode, (r.stderr or "")[:300]))


def test_env_path_is_gitignored():
    """`.gitignore` 里**必须**有 `.env` 与 `.env.local` 两条。

    ⭐ 理由（2026-11-06 翻转）：仓根那两份现在是**真凭据**。它们只要不被忽略，
       `git add -A` / `git commit -a` 就会把 key 写进历史 —— 那是**不可逆**的（要改写历史 + 吊销密钥）。
    ⚠ 代价（如实记账）：被忽略 ⇒ `git clean -Xf` 会删掉仓根那个名字。
       内容仍在仓外那个名字下（硬链接，见 ①），⇒ 代价只是**重建一个链接**，⛔ 不是丢凭据。
    """
    for name in _NAMES:
        assert _git_ignored(_ROOT, name), (
            "⛔ `.gitignore` 没有盖住 %s ⇒ 它是真凭据，一条 `git add -A` 就会入库（不可逆）。\n"
            "  ⇒ 在 `.gitignore` 里补一行 %s。" % (name, name))


# ─────────────────────── ③ 回退目录必须在仓库之外 ───────────────────────

def test_secrets_dir_is_outside_repo():
    from src.utils.env_boot import secrets_dir

    d = Path(secrets_dir()).resolve()
    assert not d.is_relative_to(_ROOT.resolve()), (
        "⛔ `secrets_dir()` = %r **落在仓库树内** ⇒ 「仓外回退」变成了第二个仓内副本。\n"
        "  ⚠ 检查 `FINAGENT_SECRETS_DIR` 环境变量。" % (str(d),))


# ─────────────────── ④ `src/` 里绕过 env_boot 的直读者 = 封闭集合 ───────────────────

# ⭐ 扫描面 = `src/`（**运行时面**）。⛔ 不扫 `scripts/`、⛔ 不扫仓根 —— 那里有 **303** 个
#   2026-09~10 的一次性脚本 / 研究件各自手工读 `.env`（2026-11-05 实测数）。把它们做成封闭
#   集合 = 一张 300 行的免检名单（准则 13：准入 ≠ 清理）。⇒ 判据放在「运行时面」这一个粒度上，
#   才**既挡得住又要得起**（准则 29）。
# ⚠ 本条的含义在 2026-11-06 变了：仓根 `.env` 现在是**合法**的凭据位置，所以直读者不再「拿空值」；
#   它挡的变成**口径不唯一** —— 加载顺序、回退、分叉告警全在 `env_boot` 一处实现，直读者**绕过它们**。
_SCAN_DIR = "src"

# ⭐ 封闭集合：⛔ 多一条少一条都红（双向，准则 5）。每条都必须带「为什么还留着」。
_KNOWN = {
    "src/data/market/futures_daily.py":
        "期货支线（TQ_USER/TQ_PASSWORD）：用户红线「不碰所有期货相关内容」⇒ ⛔ 不动，记账本；"
        "⚠ 它读不到时**抛 RuntimeError**（响亮）",
    "src/data/market/futures_minute.py":
        "期货支线：同上",
}

_ENV_SUFFIX = re.compile(r"(^|[\\/])\.env$")


def _string_constants(text: str) -> list[str] | None:
    """**非 docstring** 的字符串常量值；返回 None = 解析不了。

    ⭐ 为什么从【正则】换成【AST】（2026-11-05 实测三次才对，⚠ 三次都记在这里）：
      ① 纯文本正则把**注释里的历史**也算成读者 —— 本仓刚迁完的 4 个文件注释里逐字写着
         「原来是裸 `load_dotenv(".env")`」⇒ 4 个**假红**；
      ② 那就把字符串一起去掉？—— 更糟：`.env` 这个 token **总是**住在字符串里
         （`".env"` / `ROOT/".env"`）⇒ 一个都扫不到（实测 0 个，而那 6 个真读者全在）；
      ③ 只去注释、留字符串 → 仍不准：`print("从 finagent/.env 读到")` 被判成读者，
         而真正的读点 `p = ROOT / ".env"` 因为不配 `load_dotenv(` 反而**漏掉**。
    ⇒ AST 直接回答「这个文件里有没有一个**代码里的**字符串常量指向 `.env`」：
      注释天然不在 AST 里；docstring 用「首语句豁免」显式排除（`ast.walk` 不会走到注释）。
    """
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    skip: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                skip.add(id(body[0].value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip]


def _is_bare_env_reader(text: str) -> bool | None:
    """【类】判据：这个文件**在代码里**指向仓根 `.env`（且不提 `.env.local`）。

    ⚠ 返回 None = 解析不了 ⇒ 调用方必须算成**判不了**，⛔ 不许当成「不是读者」（准则 10）。
    ⚠ 提到 `.env.local` 一律豁免（那是双读，不在本条射程）。
    """
    consts = _string_constants(text)
    if consts is None:
        return None
    norm = [c.replace("\\", "/") for c in consts]
    if any(c.endswith(".env.local") for c in norm):
        return False
    return any(_ENV_SUFFIX.search(c) for c in norm)


def _scan() -> tuple[set[str], list[str]]:
    """返回（`src/` 下读者的相对路径集合, 判不了的文件）。⚠ 判不了必须**报出来**。"""
    hits: set[str] = set()
    unknown: list[str] = []
    base = _ROOT / _SCAN_DIR
    if not base.is_dir():
        return hits, ["%s/ 目录不存在 ⇒ 扫描面为空（⚠ 这**不是**通过）" % _SCAN_DIR]
    for p in sorted(base.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        rel = p.relative_to(_ROOT).as_posix()
        try:
            t = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as e:
            unknown.append("%s（读不出：%s）" % (rel, e))
            continue
        r = _is_bare_env_reader(t)
        if r is None:
            unknown.append("%s（ast.parse 失败）" % rel)
        elif r:
            hits.add(rel)
    return hits, unknown


def test_no_new_repo_root_env_reader():
    hits, unknown = _scan()
    assert unknown == [], (
        "⛔ 有 %d 个文件**判不了** ⇒ 本次扫描不等于通过。\n  %r" % (len(unknown), unknown))
    new = sorted(hits - set(_KNOWN))
    assert new == [], (
        "⛔ `src/` 新增 %d 个**绕过 `env_boot`** 直读仓根 `.env` 的文件：%r\n"
        "  ⇒ 它们拿不到「仓根 → 仓外回退」的顺序，也拿不到分叉告警 ⇒ 同一个键又出现两种真相。\n"
        "  ⇒ 修法：改成 `from src.utils.env_boot import load_env_for` + `load_env_for(__file__)`。"
        % (len(new), new))
    gone = sorted(set(_KNOWN) - hits)
    assert gone == [], (
        "⛔ 白名单过期：这些文件**已经不读了** %r ⇒ 请删掉 `_KNOWN` 里对应那几行。\n"
        "  ⚠ 留着它的代价：将来同名文件被重新建出来时，新读者会**被它掩盖**（准则 13）。" % (gone,))


# ─────────────────────────── ⑤ 模板不腐烂 ───────────────────────────

def _key_names(text: str) -> set[str]:
    return {ln.split("=", 1)[0].strip() for ln in text.splitlines()
            if "=" in ln and not ln.strip().startswith("#")}


def _real_env_file() -> Path | None:
    """真凭据文件：**仓根优先**（2026-11-06 起的权威位置），其次仓外。"""
    from src.utils.env_boot import secrets_dir

    for d in (_ROOT, Path(secrets_dir())):
        for name in _NAMES:
            p = d / name
            if p.is_file():
                return p
    return None


def test_example_covers_all_keys():
    """`.env.example` 的键名必须**覆盖**真凭据文件的全部键名（⛔ 不允许 example 缺键）。

    ⚠ 只读**键名**：本断言从不打印、不比较任何**值**（常设规矩：`DEEPSEEK_API_KEY` 的值不许读，
       这里连读都用不上 —— `_key_names` 在 `=` 处截断）。
    """
    if not _EXAMPLE.is_file():
        pytest.skip("没有 .env.example ⇒ 本条不适用")
    env = _real_env_file()
    if env is None:
        pytest.skip("仓根与仓外都没有 .env/.env.local（本机未部署）")
    have = _key_names(env.read_text(encoding="utf-8", errors="replace"))
    ex = _key_names(_EXAMPLE.read_text(encoding="utf-8", errors="replace"))
    missing = sorted(have - ex)
    assert not missing, (
        "⛔ `.env.example` 缺这些键名 %r ⇒ 下一个人照它重建凭据会缺键。"
        "（⚠ 只用键名补，⛔ 值留空）" % (missing,))


# ─────────────── 入口级自证：`load_env()` 的顺序 / 回退 / 告警 ───────────────

def _mk(d: Path, name: str, text: str) -> None:
    (d / name).write_text(text, encoding="utf-8")


def test_loader_reads_repo_root_first(tmp_path, monkeypatch):
    """① 主路径：仓根有文件 ⇒ 必须加载**仓根**，⛔ 不加载仓外。"""
    from src.utils import env_boot

    root, sec = tmp_path / "root", tmp_path / "sec"
    root.mkdir(); sec.mkdir()
    _mk(root, ".env", "PROBE_S710=FROM_ROOT\n")
    _mk(sec, ".env", "PROBE_S710=FROM_SECRETS\n")
    monkeypatch.setenv("FINAGENT_SECRETS_DIR", str(sec))
    monkeypatch.delenv("PROBE_S710", raising=False)

    got = env_boot.load_env(str(root))
    assert got == [str(root / ".env")], "⛔ 加载的不是仓根那份：%r" % (got,)
    assert os.environ["PROBE_S710"] == "FROM_ROOT", "⛔ 取值不是仓根的 ⇒ 顺序没生效"


def test_loader_falls_back_only_when_root_is_empty(tmp_path, monkeypatch):
    """② 回退：仓根**空** ⇒ 必须加载仓外；⭐ 与上一条合起来是**双向**断。"""
    from src.utils import env_boot

    root, sec = tmp_path / "root", tmp_path / "sec"
    root.mkdir(); sec.mkdir()
    _mk(sec, ".env", "PROBE_S710=FROM_SECRETS\n")
    monkeypatch.setenv("FINAGENT_SECRETS_DIR", str(sec))
    monkeypatch.delenv("PROBE_S710", raising=False)

    got = env_boot.load_env(str(root))
    assert got == [str(sec / ".env")], "⛔ 仓根空却没回退到仓外：%r" % (got,)
    assert os.environ["PROBE_S710"] == "FROM_SECRETS"


def test_fallback_cannot_override(tmp_path, monkeypatch):
    """③ 回退件 ⛔ 不许覆盖已生效的值（尤其它的 `.env.local` 是 `override=True` 的）。

    ⚠ 这条挡的是**症状最像「改了不生效」**的那一种坏法：
    回退目录里的 `.env.local` 把仓根刚设好的值又盖回去。
    """
    from src.utils import env_boot

    root, sec = tmp_path / "root", tmp_path / "sec"
    root.mkdir(); sec.mkdir()          # 仓根空 ⇒ 走回退
    _mk(sec, ".env", "PROBE_S710=FROM_SECRETS\n")
    _mk(sec, ".env.local", "PROBE_S710=FROM_LOCAL\n")
    monkeypatch.setenv("FINAGENT_SECRETS_DIR", str(sec))
    monkeypatch.setenv("PROBE_S710", "FROM_ENV")   # 环境变量最高优先

    env_boot.load_env(str(root))
    assert os.environ["PROBE_S710"] == "FROM_ENV", (
        "⛔ 回退件盖掉了环境变量（当前值 %r）⇒ 回退路径把 override 打开了"
        % (os.environ["PROBE_S710"],))


def test_divergence_warning_names_keys_not_values(tmp_path, monkeypatch, capsys):
    """④ 分叉告警：必须报**键名**，⛔ 绝不能报值。"""
    from src.utils import env_boot

    root, sec = tmp_path / "root", tmp_path / "sec"
    root.mkdir(); sec.mkdir()
    _mk(root, ".env", "PROBE_S710=AAA_SECRET_MARKER\n")
    _mk(sec, ".env", "PROBE_S710=BBB_SECRET_MARKER\n")
    monkeypatch.setenv("FINAGENT_SECRETS_DIR", str(sec))
    monkeypatch.delenv("PROBE_S710", raising=False)

    got = env_boot.load_env(str(root))
    err = capsys.readouterr().err
    assert got == [str(root / ".env")], "⛔ 分叉时生效的必须是仓根那份"
    assert "PROBE_S710" in err, "⛔ 分叉了却没报键名（告警没跑，或报错了对象）：%r" % err
    assert "AAA_SECRET_MARKER" not in err and "BBB_SECRET_MARKER" not in err, (
        "⛔ 告警里出现了**取值**！本模块的红线是「⛔ 不打印任何凭据值」。stderr=%r" % err)


def test_divergence_warning_survives_clean_case(tmp_path, monkeypatch, capsys):
    """⑤ 反向：两处**相同**时 ⛔ 不许报分叉（否则告警会被当噪声关掉）。"""
    from src.utils import env_boot

    root, sec = tmp_path / "root", tmp_path / "sec"
    root.mkdir(); sec.mkdir()
    _mk(root, ".env", "PROBE_S710=SAME\n")
    _mk(sec, ".env", "PROBE_S710=SAME\n")
    monkeypatch.setenv("FINAGENT_SECRETS_DIR", str(sec))
    monkeypatch.delenv("PROBE_S710", raising=False)

    env_boot.load_env(str(root))
    err = capsys.readouterr().err
    assert "分叉" not in err, "⛔ 取值相同却报了分叉 ⇒ 告警恒响，等于没有：%r" % err


# ─────────────────────────── 喂靶：证明上面会红 ───────────────────────────

def test_samefile_check_is_not_vacuous(tmp_path):
    """① 的喂靶：两份独立文件 ⇒ 必须是 False；硬链接 ⇒ 必须是 True。"""
    a, b = tmp_path / "a.env", tmp_path / "b.env"
    a.write_text("A=\n", encoding="utf-8")
    b.write_text("A=\n", encoding="utf-8")
    assert not _same_file(a, b), "⛔ 两份独立文件却判成同一文件 ⇒ ① 恒绿"
    b.unlink()
    os.link(a, b)
    assert _same_file(a, b), "⛔ 硬链接却判成不同文件 ⇒ ① 恒红（会被当成噪声关掉）"


def test_gitignore_check_is_not_vacuous(tmp_path):
    """② 的喂靶：临时 git 仓库里写一条忽略 ⇒ 必须**命中**；删掉 ⇒ 必须**不命中**。"""
    def _git(*args):
        r = subprocess.run(["git", *args], cwd=str(tmp_path), capture_output=True,
                           text=True, encoding="utf-8")
        assert r.returncode == 0, "⛔ 临时仓库 setup 失败：%r" % (r.stderr[:300],)

    _git("init", "-q")
    assert not _git_ignored(tmp_path, ".env"), "⛔ 没有忽略行却命中 ⇒ ② 恒真"
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")
    assert _git_ignored(tmp_path, ".env"), "⛔ 写了忽略行却不命中 ⇒ ② 恒绿（这条守卫等于没有）"


def test_bare_env_reader_scanner_is_not_vacuous():
    """④ 的喂靶：坏形状**全红**，好形状**放行**（准则 5 双向）。

    ⚠ 2026-10-07 的那次修（历史）：旧版自证自己**又抄了一份**正则去喂，⛔ 不是调被测判据
    ⇒ 实测的是**副本**（准则 32）。本次仍调 `_is_bare_env_reader` 本身。
    """
    bad = {
        "字面形状": 'load_dotenv(".env")',
        "变量传参·Path 运算符": 'env_file = self.config_dir.parent / ".env"\nload_dotenv(env_file)',
        "变量传参·os.path.join": '_p = os.path.join(_root, ".env")\nload_dotenv(_p)',
        "手工读文件（期货脚本的形状）": 'ROOT = 1\np = ROOT / ".env"\nfor ln in open(p):\n    pass',
        "硬编码绝对路径·手工解析": 'paths = [r"C:\\x\\finagent\\.env", ".env"]',
        "相对路径手工读（cwd 依赖）": 'for line in open(".env", encoding="utf-8"):\n    pass',
    }
    for name, t in bad.items():
        r = _is_bare_env_reader(t)
        assert r is True, (
            "⛔ 扫描器对【已知坏形状】%s 失明（返回 %r）⇒ 本条恒绿（喂靶没打到它）。"
            "样本前 50 字：%r" % (name, r, t[:50]))

    good = {
        "双读（同时提 .env.local）": 'load_dotenv(".env")\nload_dotenv(".env.local", override=True)',
        "只提 .environment": 'x = ".environment"\n',
        "文档字符串里提到（⛔ 不执行）": '"""本模块说明里出现 .env 一词，但它不读它。"""\nx = 1\n',
        "注释里的历史（本仓刚迁完的形态）": '# ⚠ 原来是裸 load_dotenv(".env") —— 已改\nx = 1\n',
        "字符串里提到但不指向它": 'MSG = \'⛔ 不要用 load_dotenv(".env")\'\n',
        "env_boot 的形状（`_FILES` 元组 + .env.local）": '_FILES = ((".env", False), (".env.local", True))\n',
    }
    for name, t in good.items():
        r = _is_bare_env_reader(t)
        assert r is False, (
            "⛔ 好样本 %s 被误报（返回 %r）⇒ 判据过宽（会让迁移这条路永远走不通，那同样是坏法）。"
            "样本前 50 字：%r" % (name, r, t[:50]))

    # ⚠ 「判不了」必须是**独立的一态**（准则 10：没跑 ≠ 通过）—— ⛔ 不许与「不是读者」合并
    assert _is_bare_env_reader("\ufeffx = 1\n") is None, (
        "⛔ 解析不了的源文件被读成「不是读者」 ⇒ 它在扫描里会**静默通过**")


def test_key_names_parser_is_not_trivial():
    """前置守卫：键名解析器不能是恒空的（⛔ 否则 ⑤ 会**空满足**）。"""
    assert _key_names("A=1\nB=2\n") == {"A", "B"}
    assert _key_names("# only comment\n") == set()
