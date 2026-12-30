"""扫「关于环境/源的**性质断言**」有没有【复验日】（总账 A41）。

## 为什么（总账 A41 原文）

> 凡写「某源/某站 **不可达 / 慢 / 易封 / 已死**」⇒ 必须带【复验日 + 复验命令】。

两个已知实例，**同一形状的两端**：
  - **实例①**「`github.com` 本机不可达（8s 超时）」—— **测过就不再看**（09-23 实测 0.56s 可达）
  - **实例②**「`baostock` 慢易封」—— **没测就写**（实测 10 行 / 0.6s）

⚠ **为什么危险**：这类断言**会被当作前提引用**。`github.com` 那条写在**源清单模板**里
⇒ 派出去的 agent **主动绕开一个已经能用的源**，而**绕开是静默的**
（没人会报告「我今天没用 GitHub」）。

## ⚠ 本脚本**第一版只报不改**（准则 18 + 今天的三次教训）

⚠ 今天我已经**亲手证伪了三个「拍脑袋造的守卫」**（见记忆
`work-style-decided-verdict-as-discovery`）。所以这里**先量假阳性率**：
先跑 `--report` 人读命中项，**判明精度之后**才谈要不要把它变成闸。

用法:
    python -X utf8 scripts/_scan_nature_claims.py --report      # 只报（默认）
    python -X utf8 scripts/_scan_nature_claims.py --report --all # 含 docs/，不只记忆库
"""

from __future__ import annotations

import argparse
import pathlib as P
import re
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MEM = P.Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory"
ROOT = P.Path(__file__).resolve().parent.parent

# ① 性质词：描述「某源/某站的性质」的断言
_NATURE = re.compile(
    r"不可达|访问不了|打不开|连不上|超时|易封|会封|被封|封禁|限频|"
    r"已死|死了|停更|挂了|不稳|很慢|太慢|慢|不可用|失效|拒绝访问|403|404|429"
)
# ② 对象词：断言的主语是「源/站/接口」
_TARGET = re.compile(
    r"github|raw\.githubusercontent|baostock|tushare|akshare|sina|tencent|eastmoney|"
    r"东财|新浪|腾讯|同花顺|雪球|聚宽|知乎|慧博|妙想|mairui|itick|zzshare|apocdata|"
    r"天启|arxiv|wikipedia|google|ssrn|hibor|pypi|gitee|huggingface|hf-mirror|"
    r"modelscope|ollama|winget|\.com|\.cn|\.org|\.io|api\b"
)
# ③ 复验标记：写了复验日/复验命令的，就算已核
_VERIFIED = re.compile(
    r"复验|复核过|实测\s*\d{4}[-/]\d{1,2}|\d{4}-\d{2}-\d{2}\s*(实测|复验|复核)|"
    r"核对日|已过期|已翻转|已作废|订正|recheck|未实测|未验证|未核|【未验"
)


def scan(paths: list[P.Path], max_line: int = 130) -> list[tuple[P.Path, int, str]]:
    out: list[tuple[P.Path, int, str]] = []
    for p in paths:
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            if not (_NATURE.search(ln) and _TARGET.search(ln)):
                continue
            if _VERIFIED.search(ln):
                continue                      # 带复验标记 ⇒ 算已核
            out.append((p, i, ln.strip()[:max_line]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", default=True)
    ap.add_argument("--all", action="store_true", help="含 docs/ 与 README，不只记忆库")
    a = ap.parse_args()

    files = sorted(MEM.glob("*.md"))
    if a.all:
        files += sorted(ROOT.glob("docs/*.md")) + sorted(ROOT.glob("*.md"))
    hits = scan(files)

    print("=" * 78)
    print(f"扫描面：{len(files)} 个 .md 文件")
    print(f"命中「性质断言且无复验标记」：{len(hits)} 行")
    print("⚠ 这些都是**候选**，不是判决 —— 下面要人读，判「真缺复验日」还是「句子在讲别的事」")
    print("=" * 78)
    by_file = Counter(str(p) for p, _, _ in hits)
    print("\n【按文件】")
    for f, n in by_file.most_common(25):
        print(f"  {n:>3}  {P.Path(f).name}")

    print("\n【逐行（前 60）】⚠ 人读这里，数一数有多少是假阳性")
    for p, i, ln in hits[:60]:
        print(f"  {p.name}:{i}  {ln}")

    # ⚠ 反向：**必须有一个「已核」的对照** —— 否则「0 命中」可能是正则全坏
    n_verified = 0
    for p in files:
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for ln in t.splitlines():
            if _NATURE.search(ln) and _TARGET.search(ln) and _VERIFIED.search(ln):
                n_verified += 1
    print(f"\n【对照】同类句子里**带**复验标记的：{n_verified} 行")
    if n_verified == 0:
        print("  ⚠⚠ 对照为 0 ⇒ **两种读法**：①真的没人写复验日 ②我的 `_VERIFIED` 正则坏了。"
              "判据没被证明能区分 ⇒ 上面的命中数**不能当证据**。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
