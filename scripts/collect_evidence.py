# -*- coding: utf-8 -*-
"""证据收集器 —— 跑一批命令，把**命令 + 原文输出**写成一个可提交的 markdown 文件。

存在理由（用户 2026-09-18 反复追问「你说做了，但没给我看」）:
  我反复「跑过 → 报告说已做」，但**用户看不到工具输出**。
  而把全部证据**粘进聊天**塞不下（43 项 × 50-200 行 = 几千行）。
  ⇒ 正确架构：**证据落成文件（脚本自己跑，不靠我手抄）**，消息里给索引 + 关键项。

⚠ **为什么由脚本生成而不是我粘贴**：脚本跑什么就写什么 ——
   **我无法「漏粘」, 也无法「手抄时写错」**。这是本脚本存在的全部意义。

用法:
    python scripts/collect_evidence.py                 # 写 docs/evidence-<date>.md
    python scripts/collect_evidence.py --fast          # 跳过慢项(pytest)
"""
from __future__ import annotations

import datetime
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def _run(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=cwd or ROOT, timeout=timeout)
        out = (r.stdout or "") + (r.stderr or "")
        return out.rstrip() or "(空输出)"
    except subprocess.TimeoutExpired:
        return f"(TIMEOUT > {timeout}s)"
    except Exception as e:                       # noqa: BLE001
        return f"(执行失败: {type(e).__name__}: {e})"


def _py(code: str, timeout: int = 180) -> str:
    return _run([PY, "-X", "utf8", "-c", code], timeout=timeout)


def sections(fast: bool) -> list[tuple[str, str]]:
    S: list[tuple[str, str]] = []

    # ⚠ 第三处口径错（实跑后读输出才发现）：原来数的是 `输出.count("\n")`，
    #   而 `_run` 返回值已 `.rstrip()` 去掉尾换行 ⇒ **单行输出数出 0**。
    #   实测：工作区有 1 个未跟踪文件时它印「0 项未提交」。
    #   ⇒ 改为数**非空行**。
    _st = _run(["git", "status", "--porcelain"])
    _n_st = 0 if _st.startswith("(") else len([l for l in _st.splitlines() if l.strip()])
    S.append(("A. 环境锚点（HEAD / 时刻）",
              f"$ git rev-parse HEAD\n{_run(['git', 'rev-parse', 'HEAD'])}\n"
              f"$ git log --oneline -1\n{_run(['git', 'log', '--oneline', '-1'])}\n"
              f"$ date\n{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n"
              f"$ git status --porcelain | wc -l\n{_n_st} 项未提交"))

    if not fast:
        S.append(("B. 全量测试（完整输出尾部 + 跑数）",
                  "$ pytest -q --tb=short -rsxX -p no:cacheprovider\n"
                  + _run([PY, "-X", "utf8", "-m", "pytest", "-q", "--tb=short",
                          "-rsxX", "-p", "no:cacheprovider"], timeout=300)))

    # ⚠ 标题原来硬编码「36 个 docs」—— 而它随 docs 数量漂移（现已 37）。
    #   这正是 item 计数硬编码的老毛病（同 1083 / 217）。去掉数字。
    S.append(("C. 围栏检查（fence_check.py 全扫 docs）",
              "$ python scripts/fence_check.py\n" + _run([PY, "-X", "utf8", "scripts/fence_check.py"])))

    S.append(("D. R 规则注入（lessons_gate 实际输出）",
              "$ python scripts/lessons_gate.py | grep -E '^  R[0-9]+ '\n" + _py(
                  "import subprocess,sys;"
                  "o=subprocess.run([sys.executable,'-X','utf8','scripts/lessons_gate.py'],"
                  "capture_output=True,text=True,encoding='utf-8').stdout;"
                  "print(chr(10).join(l for l in o.splitlines() if l.startswith('  R')))")))

    S.append(("E. 守卫端到端（worktree 隔离，真删 300 文件）",
              _py('''
import os, shutil, subprocess, tempfile
from pathlib import Path

def git(*a, cwd=None):
    return subprocess.run(["git", *a], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=cwd)

# ⚠ 用 Windows 临时目录 + 正斜杠路径 —— 不要用 "/tmp/xxx"：
#   在 MSYS bash 里 /tmp 是 MSYS 的 tmp，而 Windows Python 看到的 /tmp 是
#   当前盘符下的 \\tmp ⇒ **两个进程看到的是不同目录**（本脚本第一版就踩了）。
T = Path(tempfile.mkdtemp(prefix="fa_ev_wt_"))
shutil.rmtree(T)                      # git worktree add 要求目标不存在
Tp = T.as_posix()
head_before = git("rev-parse", "HEAD").stdout.strip()[:7]
try:
    print(f"$ git worktree add -q --detach {Tp} HEAD")
    print(git("worktree", "add", "-q", "--detach", Tp, "HEAD").stderr.strip() or "  (ok)")
    hook = T / ".githooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(".githooks/pre-commit", hook)
    os.chmod(hook, 0o755)

    files = git("ls-files").stdout.splitlines()[:300]
    # ⚠ 分母必须在 `git rm` **之前**取 —— 本脚本第一版在 rm 之后取，
    #   于是 tot = 1085-300 = 785 ⇒ 印出「300/785 = 38%」而真值是 300/1085 = 27.6%。
    #   两次都 >20% 所以守卫结论没变，但**报出去的数字是错的**。
    #   这正是我反复犯的那类错：**分母取了错的口径**。
    tot = len(git("ls-files", cwd=Tp).stdout.splitlines())
    print(f"$ (在 worktree 内删除 {len(files)} 个已跟踪文件, 然后 commit)")
    r = git("rm", "--cached", "-q", *files, cwd=Tp)   # 传参不拼 shell ⇒ 名字带空格也不怕
    if r.returncode:
        print("  git rm 失败:", r.stderr.strip()[:200])
    n_del = len([l for l in git("diff", "--cached", "--name-only",
                                "--diff-filter=D", cwd=Tp).stdout.splitlines()])
    print(f"  已暂存删除 {n_del} 个 / 共跟踪 {tot} 个（删除前计）  = {n_del*100//max(tot,1)}%")

    print("$ git commit -m t   ⇒")
    c = git("commit", "-m", "t", cwd=Tp)
    print((c.stdout + c.stderr).strip())
    head_after = git("rev-parse", "HEAD", cwd=Tp).stdout.strip()[:7]
    print(f"$ HEAD: {head_before} → {head_after}")
    print("  ⇒ " + ("**提交被拦（HEAD 未变）= 守卫生效**" if head_before == head_after
                    else "❌ **HEAD 变了 —— 守卫没拦住**"))
finally:
    git("worktree", "remove", "--force", Tp)
    git("worktree", "prune")
    shutil.rmtree(T, ignore_errors=True)
''', timeout=180)))

    S.append(("F. gitignore 文件验证（实跑）",
              "$ python -c \"sqlite3 SELECT COUNT(*) FROM sqlite_master ...\"\n" + _py('''
import sqlite3
from pathlib import Path          # ⚠ 首版漏了这行 ⇒ 末段 NameError ⇒ 「.env」那一行没印出来
for db in ["<EXCLUDED_DATA_ROOT>/database/market_data.db", "agent_memory.db"]:
    try:
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        n = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        print(f"  {db:<44} SQLite OK, {n} 表"); c.close()
    except Exception as e:
        print(f"  {db:<44} ❌ {e}")
try:
    import numpy as np
    d = np.load("scripts/_rawseries_analyst_upside_h20.npz")
    print(f"  {'scripts/_rawseries_*.npz':<44} NPZ OK, {len(d.files)} 数组")
except Exception as e:
    print("  npz ❌", e)
env = Path(".env")
if env.exists():
    t = env.read_text(encoding="utf-8", errors="replace")
    # ⚠ 首版用 `t.count("=")` ⇒ 印出「143 个键」—— **错的**：
    #   base64 token 的 `=` 填充也被数进去了。正确口径 = 「形如 标识符= 的行数」。
    #   （这正是我反复犯的「数字口径错」；只印长度不印值的约束不变。）
    keys = [l.split("=", 1)[0].strip() for l in t.splitlines()
            if "=" in l and not l.lstrip().startswith("#")
            and l.split("=", 1)[0].strip().isidentifier()]
    print(f"  .env: {len(t.splitlines())} 行, {len(keys)} 个键"
          f"（按 `标识符=` 计 —— 等号总数 {t.count(chr(61))} 个，差值是 token 里的 = 填充）")
''')))

    S.append(("G. message 完整性（9 提交 × 预期短语 × grep 计数）",
              _py('''
import subprocess
SPEC = [("d2909f7", ["gitmsg.sh", "估时"]), ("4d17423", ["GIT_INDEX_FILE", "1083"]),
        ("21fe66d", ["reflog", "worktree"]), ("97c80b7", ["删除", "200"]),
        ("4a784a6", ["100755", "穷举"]), ("b3cc11f", ["双条件", "边界"]),
        ("c7a3852", ["R3", "R11"]), ("cf0f41a", ["R1-R12", "注入"]),
        ("04a72b0", ["贪婪", "enumerate"])]
for h, keys in SPEC:
    body = subprocess.run(["git", "log", "-1", "--format=%B", h],
                          capture_output=True, text=True, encoding="utf-8").stdout
    cnt = {k: body.count(k) for k in keys}
    ok = all(v > 0 for v in cnt.values())
    print(f"  {h}  {keys}  {cnt}  {'OK' if ok else 'MISS'}")
''')))

    S.append(("H. hook/gate 口径对比（3 输入 × 2 脚本）",
              _py('''
import importlib.util, json, subprocess, sys
from pathlib import Path
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); sys.modules[n] = m; s.loader.exec_module(m)
    return m
gate = load("cg", "scripts/checklist_gate.py")
hook = load("ch", "scripts/checklist_hook.py")
for t in ["1. 甲甲甲甲甲甲甲甲 2. 乙乙乙乙乙乙乙乙 3. 丙丙丙丙丙丙丙丙",
          "一、甲甲甲甲甲甲甲甲 二、乙乙乙乙乙乙乙乙 三、丙丙丙丙丙丙丙丙",
          "版本 2026.5 发布了包含若干改进内容"]:
    g = len(gate.extract(t)); h = len(hook.count_items(t))
    print(f"  hook={h}  gate={g}  {'CONSISTENT' if g == h else 'MISMATCH'}   {t[:22]!r}")
''')))

    S.append(("I. CI 配置（15 种常见）",
              "$ for f in <15 paths>; do [ -e $f ] && echo found $f; done\n" + _py('''
from pathlib import Path
CAND = [".github/workflows", ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml",
        ".circleci/config.yml", ".travis.yml", "appveyor.yml", "buildkite.yml",
        ".drone.yml", ".teamcity", "bitbucket-pipelines.yml", ".woodpecker.yml",
        ".buildkite/pipeline.yml", ".semaphore/semaphore.yml", ".github/actions"]
found = [f for f in CAND if Path(f).exists()]
print("  找到:", found or "(15 种全无 ⇒ 本项目未接 CI)")
''')))

    S.append(("J. 抽取器 15 用例（逐一列出 input/expected/result）",
              _py('''
import importlib.util, sys
s = importlib.util.spec_from_file_location("cg", "scripts/checklist_gate.py")
m = importlib.util.module_from_spec(s); sys.modules["cg"] = m; s.loader.exec_module(m)
CASES = [
 ("单行多项", "1. **甲项**内容足够长。 2. **乙项**内容也够长。 3. **丙项**同样够长。", 3),
 ("换行三项", "1. 甲项内容足够长\\n2. 乙项内容也够长\\n3. 丙项同样够长", 3),
 ("混合编号", "1. 甲项内容足够长 ① 乙项内容也够长 2. 丙项同样够长", 3),
 ("纯圈号",   "①甲项内容足够长 ②乙项内容也够长 ③丙项同样够长", 3),
 ("缩进",     "   1. 甲项内容足够长\\n      2. 乙项内容也够长", 2),
 ("中文编号", "一、甲项内容足够长 二、乙项内容也够长 三、丙项同样够长", 3),
]
NEG = [("函数调用 a(1)", "函数 a(1) 和 b(2) 和 c(3) 都返回值"),
       ("小数 2026.5", "版本 2026.5 发布了包含若干改进"),
       ("版本号 v1.5", "升级 v1.5 和 v2.0 之后性能提升明显"),
       ("项目符号(有意不支持)", "- 甲项内容足够长\\n- 乙项内容也够长")]
print("  [正例] name / expected / got")
for n, t, e in CASES:
    got = len(m.extract(t)); print(f"    {n:<10} expected={e} got={got} {'OK' if got == e else 'FAIL'}")
print("  [负例] name / expected=0 / got")
for n, t in NEG:
    got = len(m.extract(t)); print(f"    {n:<20} expected=0 got={got} {'OK' if got == 0 else 'FAIL'}")
got = [x[0] for x in m.extract("1. 甲项内容足够长 ① 乙项内容也够长 2. 丙项同样够长")]
print(f"  [语义] 混合编号保留①: {got}  {'OK' if '①' in got else 'FAIL'}")
''')))

    S.append(("K. #87 —— 恐慌 20 日收益：**重跑回测取真值**（这是唯一可信来源）",
              "$ python -m src.agent.sentiment_extreme_backtester\n"
              + _run([PY, "-X", "utf8", "-m", "src.agent.sentiment_extreme_backtester"],
                     timeout=600)))

    # ⚠ 09-18 实测教训：这三节首版用 `bash -lc "<shell 管道>"` 跑，
    #   结果**三节全部返回「(空输出)」** —— 而同样的命令我在交互 shell 里手跑是有输出的。
    #   根因没继续深挖（`-l` 登录 shell 在本机初始化有副作用），
    #   但**结论是清楚的：证据脚本不该依赖外部 shell** —— 依赖它就是一个静默失败面。
    #   ⇒ 全部改成 Python 原生（subprocess git + pathlib 遍历），**无 shell、无管道**。
    # ⚠ 09-18 第 5 处错（**读自己的输出才发现**）：本节**把证据文件自己也扫了进去**。
    #   第一版报 14 行；重生成一次后报 **69 行** —— 因为新证据文件里**包含了上一轮的扫描结果**，
    #   而下一轮又把它扫进来…**每跑一次翻一倍**。这是自指污染（类型 9）。
    #   ⇒ 排除 `docs/evidence-*.md`（生成物，其内容就是扫描结果的镜子）。
    S.append(("L. 文档里的 1.33% / 0.33% 分布（谁引用了旧值）",
              "$ (Python 遍历 *.md/*.py，找含 '1.33%' 或 '0.33%' 的行；"
              "**排除 docs/evidence-*.md 自身**以免自指翻倍)\n" + _py('''
from pathlib import Path
hits = []
for p in Path(".").rglob("*"):
    s = p.as_posix()
    if p.suffix not in (".md", ".py") or ".git" in p.parts or "_ev_wt_" in s:
        continue
    if s.startswith("docs/evidence-"):        # ← 排除生成物自身，否则自指翻倍
        continue
    try:
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "1.33%" in line or "0.33%" in line:
                hits.append(f"  {s}:{i}  {line.strip()[:110]}")
    except Exception:
        pass
print("\\n".join(hits) if hits else "  (无 —— 全部已改)")
print(f"  ⇒ 共 {len(hits)} 行（不含本证据文件自身）")
''')))

    S.append(("M. 那一行的 git 历史（改前 / 改后）",
              "$ git log --format=%h -6 -- docs/revenue-source-map.md; git show <c>:<path> | sed -n 28p\n"
              + _py('''
import subprocess
def sh(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout
commits = sh("log", "--format=%h", "-6", "--", "docs/revenue-source-map.md").split()
for c in commits:
    line = sh("show", f"{c}:docs/revenue-source-map.md").splitlines()
    txt = line[27].strip() if len(line) > 27 else "(该版本无第 28 行)"
    print(f"  [{c}] {txt[:130]}")
''')))

    S.append(("N. 仓库规模锚点（守卫注释里的 1083 是否已漂移）",
              "$ git ls-files | wc -l   /   grep -n '1083' .githooks/pre-commit\n" + _py('''
import subprocess
from pathlib import Path
n = len(subprocess.run(["git", "ls-files"], capture_output=True, text=True,
                       encoding="utf-8").stdout.splitlines())
print(f"  git ls-files 实测 = {n} 个（守卫注释里写的是 1083）")
h = Path(".githooks/pre-commit").read_text(encoding="utf-8", errors="replace")
for i, l in enumerate(h.splitlines(), 1):
    if "1083" in l:
        print(f"  pre-commit:{i}  {l.strip()[:110]}")
''')))

    S.append(("O. skill 同步（项目级 canonical → 用户级）",
              "$ diff .claude/skills/finagent.md ~/.claude/skills/finagent.md\n" + _py('''
import hashlib
from pathlib import Path
a = Path(".claude/skills/finagent.md")
b = Path.home() / ".claude" / "skills" / "finagent.md"
if not b.exists():
    print(f"  ❌ 用户级不存在: {b}")
else:
    ta = a.read_text(encoding="utf-8", errors="replace")
    tb = b.read_text(encoding="utf-8", errors="replace")
    ha = hashlib.sha256(ta.encode()).hexdigest()[:16]
    hb = hashlib.sha256(tb.encode()).hexdigest()[:16]
    print(f"  项目级 {a}  {len(ta)} 字符  sha256[0:16]={ha}")
    print(f"  用户级 {b}  {len(tb)} 字符  sha256[0:16]={hb}")
    print("  ⇒ " + ("**一致**" if ha == hb else "❌ **不一致 —— 需 cp 同步**"))
''')))

    S.append(("P. 批评抽样统计（复现 N=20/N=100 两个数 + 配对检验）",
              "$ python scripts/critique_sampling.py\n"
              + _run([PY, "-X", "utf8", "scripts/critique_sampling.py"], timeout=900)))

    S.append(("Q. 外部状态探针（哪些测试**真**碰了生产库/网络/子进程）",
              "$ PYTHONPATH=scripts EXTSTATE_JSON=docs/_extstate.json "
              "python -m pytest -q -p no:cacheprovider -p _extstate_probe\n" + _py('''
import json, os, subprocess, sys
from pathlib import Path
env = dict(os.environ, PYTHONPATH="scripts", EXTSTATE_JSON="docs/_extstate.json")
r = subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "-q",
                    "-p", "no:cacheprovider", "-p", "_extstate_probe"],
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace", env=env)
for l in (r.stdout or "").splitlines():
    if "passed" in l or "failed" in l:
        print("  " + l.strip())
j = json.loads(Path("docs/_extstate.json").read_text(encoding="utf-8"))
kinds, ev = j["kinds"], j["evidence"]
print(f"\\n  运行时触碰外部状态的测试: {len(kinds)} 个")
tmp = [x for x in kinds if "sqlite_write_tmp" in kinds[x]]
print(f"  只写临时库(隔离安全): {len(tmp)} 个")
real = [x for x in kinds if "sqlite_write_REALDB" in kinds[x]]
print(f"  **写生产库**: {len(real)} 个")
for x in sorted(real):
    print(f"    · {x}")
    for e in sorted(ev.get(x, ())):
        if "FinAgentData" in e and not e.startswith("sqlite3.connect"):
            print(f"         {e[:115]}")
''', timeout=900)))

    return S


def main() -> int:
    fast = "--fast" in sys.argv
    date = datetime.datetime.now().strftime("%Y%m%d")
    out = ROOT / "docs" / f"evidence-{date}.md"
    lines = [f"# 证据文件 {date}", "",
             f"> 由 `scripts/collect_evidence.py` **自动生成**（{'fast 模式' if fast else '全量'}）",
             f"> 生成时刻: {datetime.datetime.now():%Y-%m-%d %H:%M:%S}",
             "> ⚠ **本文由脚本写，不由我手抄** —— 目的是让我**无法漏粘、无法手抄出错**。", ""]
    for title, body in sections(fast):
        lines += [f"## {title}", "", "```", body, "```", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    n = len([l for l in lines if l.startswith("## ")])
    print(f"✅ 已写 {out}（{n} 节, {len(lines)} 行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
