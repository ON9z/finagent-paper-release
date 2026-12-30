# DeepSeek 咨询：P11 —— 让「.env 被清扫」不可能静默发生（2026-09-26）

## 我问的

> 单机 Windows 个人量化项目（一个 git 仓库，工作树被约 40 个并发 agent 会话共用）。仓库根有一个 `.env`（约 1.8KB，含多个 API key），它**被 .gitignore 忽略（untracked，git status 显示 !!）**。
> 
> 已经发生过的事（实测）：同一目录下一个同样被 ignore 的 `.txt` 预备件，**在 20 分钟内被某种 `git clean -X` 式清扫删掉了**（谁跑的没查到）。
> 
> 约束：
> - ⛔ **不能**把 `.env` 提交进 git（它是凭据）。
> - 代码里有**两个**读取方：一个用 `os.path.dirname(__file__)` 推绝对路径（cwd 无关），另一个用 `load_dotenv(".env")`（cwd 相关）。
> - 项目已有的判据是：「产物必须落在【不被 ignore】的路径上，否则『已落盘』只是看着像」——但这条对凭据文件**不适用**。
> 
> 问题：**在不移动 `.env`、也不把凭据写进 git 的前提下，怎样让「.env 被清扫掉」这件事【不可能静默发生】？** 请给具体做法（要能落到这份仓库里：可以有测试、可以有启动自检、可以有 .gitignore 之外的持仓方式），并说明每种做法的失效模式。务实、给规则，不要只给原则。

## 回答（逐字）

# 让 `.env` 被清扫这件事不可能静默发生

先说结论：**单靠 `.gitignore` 或"别跑 `git clean -X`"这种约定是防不住的**，因为清扫是别人（或别的 agent）跑的，你控制不了。能落地的思路只有三类：

1. **让 `.env` 不再是"可被 `git clean -X` 命中的对象"**（改变它的 git 状态，而不是改变它的位置）。
2. **让"文件消失"这件事在多个独立通道上同时报警**（冗余哨兵）。
3. **让"文件消失"这件事在代码路径上直接炸掉**（fail-fast，而不是 fallback 到空 key）。

下面给具体做法，按"推荐度 × 落地成本"排序。

---

## 做法 A：把 `.env` 从"untracked+ignored"变成"tracked 但内容为空壳"（推荐，最治本）

`git clean -X` 只删 **ignored 且 untracked** 的文件。**tracked 文件它永远不碰**，哪怕内容被 `.gitignore` 匹配。

具体操作：

1. 在仓库里提交一个 **`.env` 的占位版本**，内容全是空值或 `CHANGEME`：
   ```
   OPENAI_API_KEY=
   BINANCE_KEY=
   ...
   ```
2. 从 `.gitignore` 里**删掉 `.env` 这一行**（关键！否则 tracked 文件被 ignore 会让 `git status` 很脏，且容易被人"顺手"再 ignore 回去）。
3. 真实凭据放在 **`.env.local`**（或 `.env.secret`），这个文件继续被 ignore。
4. 两个读取方都改成：先读 `.env`（占位/默认），再读 `.env.local` 覆盖。

```python
# 读取方 1（cwd 无关）
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.local", override=True)

# 读取方 2（cwd 相关）也统一改成上面这种，别再用裸 ".env"
```

**为什么这能防住 `git clean -X`：**
- `.env` 现在是 tracked，`git clean -X` 不会删它。
- `.env.local` 仍会被 `git clean -X` 删——**但删掉后 `.env` 里的空值会让程序立刻报"缺 key"**，而不是静默用空字符串跑。

**失效模式：**
- 有人 `git clean -fdx`（带 `-f` 且不带 `-X` 的变体、或 `-x` 连 ignored 一起删）——**tracked 文件仍然安全**，`.env.local` 会没，但会触发下面的自检。
- 有人 `git checkout .` / `git reset --hard`——`.env` 会被还原成空壳，`.env.local` 不受影响。**这反而是好事**：空壳被还原 = 立刻报错。
- 有人把 `.env` 又加回 `.gitignore`——需要 CI/自检里加一条断言（见做法 D）。

---

## 做法 B：启动自检 + 硬失败（必做，和 A 叠加）

在**两个读取方共用的入口**（比如 `config.py` 或 `settings.py`）加一段：

```python
import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"
ENV_LOCAL = ROOT / ".env.local"

REQUIRED = ["OPENAI_API_KEY", "BINANCE_KEY", "BINANCE_SECRET"]  # 按实际填

def _load():
    from dotenv import load_dotenv
    if not ENV.exists():
        sys.exit(f"[FATAL] {ENV} 不存在。它应当是 tracked 的占位文件；"
                 f"若被删，请 git checkout -- .env")
    load_dotenv(ENV)
    if ENV_LOCAL.exists():
        load_dotenv(ENV_LOCAL, override=True)

def _assert_keys():
    missing = [k for k in REQUIRED if not os.environ.get(k)]
    if missing:
        sys.exit(f"[FATAL] 缺少凭据: {missing}。"
                 f"检查 {ENV_LOCAL} 是否被 git clean 清掉。")

_load()
_assert_keys()
```

**要点：**
- 用 `sys.exit` / `raise`，**不要** `warn` 后继续。量化项目里"用空 key 跑"比"崩"危险得多。
- 报错信息里**明确写出"可能是被 git clean 清了"**，这样下次有人看到日志就知道原因。
- 两个读取方都必须走这个入口，不允许任何地方再裸调 `load_dotenv(".env")`。

**失效模式：**
- 有人新写一个脚本，绕过 `config.py` 直接 `os.getenv`——所以需要做法 D 的静态检查。
- 只读 `.env` 不读 `.env.local` 的旧代码路径——同上。

---

## 做法 C：冗余哨兵文件（防"整目录被清"）

`git clean -X` 只删 ignored 文件，但**如果哪天有人 `rm -rf` 或 `git clean -fdx` 把整个工作树清了**，A 也救不了 `.env.local`。这时需要"凭据在别处还有一份"。

具体：
- 把真实凭据**同时**放在仓库外的一个固定路径，比如 `~/.quant-secrets/<repo-name>.env`（Windows 上 `%USERPROFILE%\.quant-secrets\`）。
- `.env.local` 只是一个 **symlink 或复制**，或者干脆让 `config.py` 按顺序找：
  1. `$QUANT_SECRETS_DIR/<repo>.env`
  2. `<repo>/.env.local`
  3. `<repo>/.env`（占位）
- 启动自检里打印**实际加载了哪个路径**（不打印值），这样日志里能看出"今天是从仓库外加载的，说明 `.env.local` 没了"。

**失效模式：**
- 仓库外那份也可能被清（但概率低得多，且不在 40 个 agent 的工作树里）。
- symlink 在 Windows 上需要开发者模式或管理员权限——**建议用复制 + 一个 `sync-secrets.ps1` 脚本**，别用 symlink。

---

## 做法 D：把"防清扫"变成可测试的断言（防回归）

在 `tests/test_env_integrity.py` 里加：

```python
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def test_env_is_tracked():
    # .env 必须是 tracked 的
    r = subprocess.run(["git", "ls-files", "--error-unmatch", ".env"],
                       cwd=ROOT, capture_output=True)
    assert r.returncode == 0, ".env 必须是 tracked 文件（占位版），否则会被 git clean -X 删"

def test_env_not_ignored():
    r = subprocess.run(["git", "check-ignore", ".env"],
                       cwd=ROOT, capture_output=True)
    assert r.returncode != 0, ".env 不应被 .gitignore 匹配"

def test_env_local_is_ignored():
    r = subprocess.run(["git", "check-ignore", ".env.local"],
                       cwd=ROOT, capture_output=True)
    assert r.returncode == 0, ".env.local 必须被 ignore，防止凭据误提交"

def test_no_bare_load_dotenv():
    # 禁止裸 load_dotenv(".env")，必须走 config 入口
    import re
    bad = []
    for p in ROOT.rglob("*.py"):
        if ".venv" in p.parts or "tests" in p.parts:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r'load_dotenv\(\s*["\']\.env["\']', txt):
            bad.append(str(p))
    assert not bad, f"这些文件绕过了 config 入口: {bad}"
```

**失效模式：**
- 测试本身没人跑——所以要么挂 pre-commit，要么挂一个"每次 agent 会话开始"的脚本。
- `git ls-files` 在浅克隆/无 git 环境下失败——加 skip 条件。

---

## 做法 E：pre-commit / 会话启动钩子（防"有人又把它 ignore 回去"）

`.pre-commit-config.yaml` 或一个 `scripts/check_env.sh`：

```bash
#!/usr/bin/env bash
set -e
git ls-files --error-unmatch .env >/dev/null || { echo ".env 丢了 tracked 状态"; exit 1; }
git check-ignore -q .env && { echo ".env 被 ignore 了，危险"; exit 1; }
git check-ignore -q .env.local || { echo ".env.local 没被 ignore，凭据会泄漏"; exit 1; }
```

挂到 pre-commit，或者让每个 agent 会话的启动脚本先跑一遍。

**失效模式：**
- agent 不跑 pre-commit——所以做法 D 的测试要能独立跑。
- 有人 `--no-verify`——防不住，但至少日志里有痕迹。

---

## 组合建议（务实版）

按这个顺序落地，**A + B 是必须的，C/D/E 是加固**：

| 步骤 | 做什么 | 防住什么 |
|---|---|---|
| 1 | 提交 `.env` 占位版，从 `.gitignore` 移除 `.env` | `git clean -X` 删 `.env` |
| 2 | 真实凭据移到 `.env.local`（继续 ignore） | 凭据不进 git |
| 3 | `config.py` 统一加载 + 缺 key 硬失败 | 静默用空 key 跑 |
| 4 | 仓库外备份 + 加载路径打日志 | 整目录被清 |
| 5 | `test_env_integrity.py` + pre-commit | 回归 |
| 6 | 禁止裸 `load_dotenv(".env")` 的静态检查 | 新代码绕过入口 |

**核心规则一句话：**
> 凭据文件本身可以是 ignored 的，但**"凭据文件的存在性"必须是 tracked 的**——用一个 tracked 的空壳 `.env` 当哨兵，真实值放 `.env.local`，任何一方消失都在启动时硬失败。

这样，"`.env` 被清扫掉"这件事要么**不可能发生**（tracked 文件 clean 不碰），要么**立刻炸**（`.env.local` 没了 → 缺 key → `sys.exit`），不存在"看着像落盘了其实没有"的中间态。
