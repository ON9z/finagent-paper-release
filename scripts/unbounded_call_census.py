# -*- coding: utf-8 -*-
"""无界同步网络调用的**全仓普查**（静态枚举，可重跑）。

## 为什么有它（2026-09-22 深夜）

三处修复各自在**某个调用点**打补丁，而**共同根因从未被系统查过**：

| 何时 | 提交 | 修的是 | 手法 |
|---|---|---|---|
| 08-25 | （事故注释） | `get_stock_quotes` 的 `urlopen(timeout=15)` 在 Windows SSL read 卡死时**不生效** | 记下，**未从根上修** |
| 09-21 | `378ba53` | 「采集线程卡住但活着 ⇒ 后续轮次永久静默跳过」（两处） | 加 `_stuck` 超时守卫 |
| 09-22 | `81dcb27`（N10） | `_grade_signals` 每信号一次同步 `get_control`/`get_flow` | 改只读缓存 + 后台预热 |

⚠ 本脚本是**回收**：这个普查原本派给了队员 `unbounded-call-census`，它因
`API Error: 402 Insufficient Balance` **死了且零产出**，而总账里只留下「已派」两个字
⇒ **一个必须做的普查，账本看着在进行、实际无人做**。
（教训：**把结论权交给一个可能死掉的外部实体，等于把结论权交给随机性** ——
派出去的任务必须写明「若它不回，谁在何时接手」。）

## 判据与边界（⚠ 明说，不报「全部」）

**枚举的是**：`src/` 下 AST 里能静态看出的、对**已知网络原语**的调用。
**枚举不了**：① 经项目自己的包装函数发出的网络（`get_stock_quotes` 等 —— 见 `--wrappers`）；
② 动态派发（`getattr`/`importlib`/回调）；③ 第三方库里内部的网络；
④ `pd.read_html("http://...")` 这类**只有运行期才知道参数是 URL** 的调用。
⇒ **所以本脚本的输出是「下界」，不是「总数」。**
⚠ 反向也要说清：**没有 `timeout=` 不等于无界** —— 调用方可能在外面套了
`concurrent.futures` 超时 / `_stuck` 守卫 / 独立线程。本脚本只做**第一遍筛**，
判「是不是真无界」必须逐条读上下文（那正是当年三次修复各自漏掉的部分）。

## 用法

    python scripts/unbounded_call_census.py              # 汇总 + 无 timeout 清单
    python scripts/unbounded_call_census.py --wrappers   # 另附项目包装函数的调用点计数
    python scripts/unbounded_call_census.py --json       # 机器可读
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent

# ⚠⚠ v1 是错的，两类错都有，记在这里免得后人重犯（也见 D:\deepseek-feedback）：
#   ① **假阳性**：把 `urllib.request.Request(...)` / `requests.Session()` / `socket.socket()`
#      当成了网络调用 —— 它们**只是构造对象**，一次网络都不发（真正发出去的是
#      `urlopen(...)` / `opener.open(...)` / `Session.get(...)`）。v1 因此虚报了几十处。
#   ② **假阴性**：原语表里**没有 `opener.open`** —— 而本项目 Sina 主路径走的正是
#      `_NO_PROXY_OPENER.open(...)`（`sina_client.py`），**最关键的那条被整条漏掉**。
#   ⇒ 教训：枚举一个「类」时，**先把「产生副作用的动作」和「构造」分开**，
#      再**从数据源侧枚举全集**（这里 = 先 grep 全仓 `open(`/`get(` 的**媒介**），
#      而不是从「我想得起来的 API 名」枚举。
NET_EGRESS = {                              # 真正发出网络的调用
    "urlopen", "urllib.request.urlopen",
    "requests.get", "requests.post", "requests.put", "requests.delete",
    "requests.patch", "requests.head", "requests.options", "requests.request",
    "socket.create_connection",
    "pd.read_html", "pandas.read_html",
}
NET_CONSTRUCTION = {                        # **只是构造对象，不算网络**（v1 的假阳性来源）
    "urllib.request.Request", "urllib.request.OpenerDirector",
    "requests.Session", "socket.socket",
    "http.client.HTTPConnection", "http.client.HTTPSConnection",
}
# 前缀匹配（第三方数据源 SDK：调用名是动态的，只能按前缀归类）
NET_PREFIXES = ("ak.", "akshare.", "ak_futures.", "tushare.", "ts.", "bs.", "baostock.")
# SDK **初始化**调用：名字落在 NET_PREFIXES 里，但**不发网络**（只是设 token / 造客户端对象）。
# ⚠ 这也是假阳性，与 construction 同类，只是它在 SDK 命名空间里。
#   `bs.login` **不在此列** —— 它真的连服务器。
SDK_INIT_NOT_NETWORK = {"ts.set_token", "ts.pro_api", "tushare.set_token", "tushare.pro_api"}


def _is_egress(name: str) -> bool:
    """`xxx.opener.open(...)` / `_NO_PROXY_OPENER.open(...)` 也算发网络。

    ⚠ 两处都是被喂靶抓出来的（v2 仍漏）：
      ① 用**后缀** `opener.open` 而不是裸 `.open` —— 否则 `f.open`/`zipfile.open` 全卷进来。
      ② **必须大小写不敏感** —— 真实名字是 `_NO_PROXY_OPENER.open`，`OPENER` 是大写，
         大小写敏感的后缀匹配**匹配不上** ⇒ 整条 Sina 主路径被漏掉。
    """
    if name in NET_EGRESS:
        return True
    parts = name.split(".")
    if len(parts) >= 2 and parts[-1] == "open":
        prev = parts[-2].lower()
        if prev.endswith("opener") or prev.endswith("opendirector"):
            return True
    return False


def _dotted(node: ast.AST) -> str:
    """把 `a.b.c` 形式的表达式还原成点分字符串；还原不了返回 ""。"""
    parts = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    elif isinstance(cur, ast.Call):          # 形如 requests.Session().get(...)
        inner = _dotted(cur.func)
        if not inner:
            return ""
        parts.append(inner)
    else:
        return ""
    return ".".join(reversed(parts))


def _has_timeout(call: ast.Call) -> bool:
    """传了 `timeout=` **或**（urlopen/open 的）**第 3 个位置参数**。

    ⚠ v1 只看 keyword ⇒ 把 `urlopen(req, None, 15)` 误判成"无 timeout"。
      `urllib.request.urlopen(url, data=None, timeout=...)` 的第 3 位就是 timeout。
    """
    if any(k.arg == "timeout" for k in call.keywords):
        return True
    if len(call.args) >= 3:
        return True
    return False


class _Walk(ast.NodeVisitor):
    def __init__(self, path: str):
        self.path = path
        self.stack: list[str] = []
        self.hits: list[dict] = []
        self.wrapper_calls: dict[str, int] = {}
        self.construction = 0
        self.open_candidates: list[dict] = []

    def _visit_func(self, node):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func

    def visit_Call(self, node: ast.Call):
        name = _dotted(node.func)
        if name:
            if name in SDK_INIT_NOT_NETWORK:
                self.construction += 1          # 同上：不发网络
            elif _is_egress(name) or name.startswith(NET_PREFIXES):
                self.hits.append({
                    "file": self.path,
                    "line": node.lineno,
                    "call": name,
                    "timeout": _has_timeout(node),
                    "enclosing": ".".join(self.stack[-3:]) or "<module>",
                })
            elif name in NET_CONSTRUCTION:
                self.construction += 1          # 单独计数：**不发网络**，v1 的假阳性来源
            elif name.split(".")[-1] == "open" and "." in name:
                # ⚠ **默认拒绝**：`xxx.open(...)` 而接收者名字里没有 opener ⇒ 我**判不了**
                #   ⇒ 报成「待判候选」交人分类，**绝不静默丢弃**。
                #   为什么必须这样：靠名字启发式必然漏（喂靶实测 `_OP.open` 就漏了），
                #   而漏掉的可能是**最要紧的那条**（`_NO_PROXY_OPENER.open` 就漏了一整轮）。
                # ⚠ 但**必须排除裸 `open(`** —— 那是 Python 内建文件 I/O，名称只有一段、
                #   无接收者。实测不排除的话候选会从个位数涨到 **103 条**且几乎全是文件读写，
                #   噪音一多，报告就没人看 ⇒ 等于没有。**排除内建 `open` 是有据的**（它是已知的
                #   非网络），不是白名单回避。
                self.open_candidates.append({
                    "file": self.path, "line": node.lineno, "call": name,
                    "timeout": _has_timeout(node),
                    "enclosing": ".".join(self.stack[-3:]) or "<module>",
                })
            else:
                leaf = name.rsplit(".", 1)[-1]
                if leaf in WRAPPER_LEAFS:
                    self.wrapper_calls[leaf] = self.wrapper_calls.get(leaf, 0) + 1
        self.generic_visit(node)


# 项目自己的网络包装函数（在「调用点」这一层看计数；真判据仍在包装内部）
WRAPPER_LEAFS = {
    "get_stock_quotes", "get_flow", "get_control", "get_kline",
    "get_trade_calendar", "fetch", "get", "post",
}


def _module_net_funcs(tree: ast.AST) -> set[str]:
    """本模块内**函数体里含网络出口**的函数名（一层，**不做跨模块调用图**）。

    ⚠ 边界：只认同模块的 `def`。跨模块 / 动态派发 / 类方法继承一律看不到 ⇒ **是下界**。
    ⚠⚠ **这条边界挡掉过一个真实实例**（实测）：`trading_daemon._apply_money_flow_filter`
      走 `from src.data.money_flow import get_money_flow_fetcher; mf.get_flow(symbol)`
      —— **跨模块 + 属性调用**，本函数解析不了 ⇒ 最要紧的那条 0 命中。
      **⇒ 正式判据改用下面的 `_build_net_closure()`（全仓 + 传递闭包）。**
      保留本函数仅供对照（它会少报多少，是已知的）。
    """
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    n = _dotted(sub.func)
                    if _is_egress(n) or n.startswith(NET_PREFIXES):
                        out.add(node.name)
                        break
    return out


# ⚠ 排除**语言内建的容器/日志方法名**：它们在闭包里会被同名的项目函数吸附
#   （`r.get` 撞上某个 `def get()`），实测不排除会让命中从 ~30 涨到 **2776**，
#   而 2776 条的报告**没人会看 = 等于没有**。
# ⚠⚠ 这是**白名单** ⇒ 必须**把排除量与被排除的名字印出来**，否则就是"沉默地漏"
#     （准则：白名单守卫对外永远沉默）。见 `--loops` 输出里的「已排除」。⚠ 故意**不排除 `open`**
#     —— 那会连 `_NO_PROXY_OPENER.open` 一族的候选一起丢掉（实测）。
BUILTIN_METHOD_LEAVES = {
    "get", "items", "keys", "values", "setdefault", "pop", "popitem", "update", "copy",
    "append", "extend", "insert", "remove", "discard", "add", "sort", "reverse",
    "split", "rsplit", "join", "strip", "lstrip", "rstrip", "replace", "format",
    "lower", "upper", "startswith", "endswith", "index", "count", "find", "zfill",
    "info", "warning", "error", "debug", "critical", "exception",
}


def _collect_defs(tree: ast.AST) -> dict[str, set[str]]:
    """`def 名 -> 它体内调用到的【叶子名】集合`（全仓用）。"""
    out: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            leaves: set[str] = set()
            direct = False
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    n = _dotted(sub.func)
                    if not n:
                        continue
                    if _is_egress(n) or n.startswith(NET_PREFIXES):
                        direct = True
                    leaf = n.rsplit(".", 1)[-1]
                    # ⚠⚠ **同一个排除集必须也用在这里** —— 否则 `dict.get()` 会把
                    #   「某个 `def get()` 体内有网络」传播给**每一个调过 `.get()` 的函数**
                    #   ⇒ 闭包从 792 个名虚胖，`verdict_str`/`_comp_label`/`_load_prereg`
                    #   这类纯本地函数全被吸进来（实测：输出 152 个"高特异性"候选里大半是假的）。
                    #   第一版只把排除集用在「命中」那一层 —— **半个修复，比没有还误导**。
                    if leaf not in BUILTIN_METHOD_LEAVES:
                        leaves.add(leaf)
            out[node.name] = leaves
            if direct:
                out.setdefault("__DIRECT__", set()).add(node.name)
    return out


def _build_net_closure(all_defs: list[dict[str, set[str]]], depth: int = 3) -> set[str]:
    """**全仓**「体内（传递地）会发出网络」的**裸函数名**集合。

    ⚠ 为什么必须跨模块 + 传递：真实实例长这样 ——
      `for s in signals: self._apply_money_flow_filter(...)`
        → `mf.get_flow(symbol)`            （跨模块、属性调用）
        → `urllib.request.urlopen(...)`     （真正的出口）
      只看同模块或只看一层 ⇒ **0 命中**（实测）。
    ⚠ **代价是粗糙**：按裸名归并 ⇒ 同名不同物会**多报**。这是**有意**的方向 ——
      多报看得见、少报看不见（默认拒绝）。深度 3 是**任选的界**，不是推导出来的。
    """
    direct: set[str] = set()
    callees: dict[str, set[str]] = {}
    for d in all_defs:
        direct |= d.get("__DIRECT__", set())
        for k, v in d.items():
            if k == "__DIRECT__":
                continue
            callees.setdefault(k, set()).update(v)
    net = set(direct)
    for _ in range(depth):
        grew = set()
        for fn, cs in callees.items():
            if fn not in net and (cs & net):
                grew.add(fn)
        if not grew:
            break
        net |= grew
    return net


class _LoopWalk(ast.NodeVisitor):
    """找**循环里**发网络的调用 —— 即 N10 那一族的形状。

    ## 为什么这才是判据（v1-v3 都漏了它）

    v1-v3 量的是「有没有传 `timeout=`」。而 N10 的缺陷**传了 timeout** ——
    它的「无界」是**聚合**无界：`for s in signals:`（~258 个）每轮一次同步 HTTPS，
    单次 15s × 258 ≈ 64 分钟 ⇒ tick 超 300s ⇒ 冻结。
    **⇒ 「有没有 timeout」和「会不会冻死」是两个问题。**
    真正的形状是「**网络调用落在循环里**」—— 循环把**单次的有界**变成了**总量的无界**。

    ⚠ 边界（明说）：① 只看同模块函数（`_module_net_funcs`）；② 不解析动态派发；
    ③ 循环里调用第三方库（akshare 等）里内部再循环，看不到。
    """

    def __init__(self, path: str, net_funcs: set[str]):
        self.path = path
        self.net_funcs = net_funcs
        self.loop_depth = 0
        self.stack: list[str] = []
        self.hits: list[dict] = []
        self.excluded_builtin = 0

    def _visit_func(self, node):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func

    def _loop(self, node):
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1

    # ⚠ 推导式要显式处理 `elt` 先于 `generators` 被访问的问题 ——
    #   在 `visit_comprehension` 里加深度**来不及**（`elt` 已经访问完了）。
    visit_For = _loop
    visit_AsyncFor = _loop
    visit_While = _loop
    visit_ListComp = _loop
    visit_SetComp = _loop
    visit_DictComp = _loop
    visit_GeneratorExp = _loop

    def visit_Call(self, node: ast.Call):
        if self.loop_depth > 0:
            name = _dotted(node.func)
            if name:
                if _is_egress(name) or name.startswith(NET_PREFIXES):
                    self.hits.append({
                        "file": self.path, "line": node.lineno, "call": name,
                        "why": "循环内直接发网络", "timeout": _has_timeout(node),
                        "enclosing": ".".join(self.stack[-3:]) or "<module>",
                    })
                else:
                    leaf = name.rsplit(".", 1)[-1]
                    if leaf in BUILTIN_METHOD_LEAVES:
                        self.excluded_builtin += 1
                    elif leaf in self.net_funcs and leaf != (self.stack[-1] if self.stack else ""):
                        self.hits.append({
                            "file": self.path, "line": node.lineno, "call": name,
                            "why": f"循环内调用 {leaf}()（其函数体含网络出口）",
                            "timeout": None,
                            "enclosing": ".".join(self.stack[-3:]) or "<module>",
                        })
        self.generic_visit(node)


_SELFTEST_PROBE = '''
import urllib.request, requests, socket, ak
def net_helper():
    urllib.request.urlopen("http://x", timeout=5)
def local_helper():
    return 1
def ctor_request():
    urllib.request.Request("http://x")
def ctor_session():
    requests.Session()
def ctor_socket():
    socket.socket()
def outside_loop():
    for i in range(3):
        pass
    urllib.request.urlopen("http://x", timeout=5)
def direct_in_loop(xs):
    for x in xs:
        urllib.request.urlopen("http://x", timeout=5)
def indirect_in_loop(xs):
    for x in xs:
        net_helper()
def harmless_in_loop(xs):
    for x in xs:
        local_helper()
def dict_get_in_loop(ds):
    for k in ds:
        ds.get(k)
def upper_opener():
    _NO_PROXY_OPENER.open("http://x")
def shortname_opener():
    _OP.open("http://x")
def ak_in_loop(xs):
    for x in xs:
        ak.stock_zh_a_spot_em()
def nonnetwork():
    some_local_thing()
_NO_PROXY_OPENER = urllib.request.build_opener()
_OP = urllib.request.build_opener()
'''


def _selftest() -> int:
    """喂**已知坏样本**证明这些判据真的会红 —— 合成样本 + **一个真实靶**。

    ⚠ 只做合成样本是不够的：合成样本证明"判据能红"，**真实靶证明"它红在对的地方"**。
      真实靶 = `trading_daemon._apply_money_flow_filter`（N10 留下的较大那个，仍未修）。
    """
    tree = ast.parse(_SELFTEST_PROBE)
    nf = _build_net_closure([_collect_defs(tree)])
    lw = _LoopWalk("<probe>", nf)
    lw.visit(tree)
    got: dict[str, list] = {}
    for h in lw.hits:
        got.setdefault(h["enclosing"], []).append(h["call"])

    w = _Walk("<probe>")
    w.visit(tree)
    eg = {h["enclosing"]: h for h in w.hits}

    exp_loop = {"outside_loop": 0, "direct_in_loop": 1, "indirect_in_loop": 1,
                "harmless_in_loop": 0, "dict_get_in_loop": 0, "ak_in_loop": 1,
                "nonnetwork": 0}
    exp_eg = {"ctor_request": False, "ctor_session": False, "ctor_socket": False,
              "upper_opener": True, "shortname_opener": False}   # 短名 opener 落在"候选"层
    ok = True
    print("── A) 循环判据 ──")
    for fn, want in exp_loop.items():
        n = len(got.get(fn, []))
        good = (n == want)
        ok &= good
        print(f"   {'✅' if good else '❌'} {fn:<20} 循环命中={n} 期望={want}")
    print(f"   被排除的内建方法（应=1） = {lw.excluded_builtin}")
    ok &= (lw.excluded_builtin == 1)

    print("── B) 出口判据（构造≠网络）──")
    for fn, want in exp_eg.items():
        has = fn in eg
        good = (has == want)
        ok &= good
        print(f"   {'✅' if good else '❌'} {fn:<20} 判为出口={has} 期望={want}")
    print(f"   构造函数计数（应=3） = {w.construction}")
    ok &= (w.construction == 3)
    print(f"   短名 opener 落候选（应=1）= {len(w.open_candidates)}")
    ok &= (len(w.open_candidates) == 1)

    print("── C) 真实靶（证明它红在对的地方）──")
    # ⚠ **必须用全仓闭包**：`_apply_money_flow_filter` 调的是 `mf.get_flow(...)`，
    #   而 `get_flow` 定义在**另一个模块**（`money_flow.py`）。
    #   只拿 `trading_daemon.py` 一个文件算闭包 ⇒ `get_flow` 永远不是种子 ⇒ **漏**。
    #   （第一版自证就栽在这里 —— **测试的 bug**，但它正好证明了跨模块闭包是必需的。）
    real = os.path.join(ROOT, "src", "agent", "trading_daemon.py")
    if not os.path.exists(real):
        print("   ⚠ 真实靶文件不在 ⇒ 只跑了合成样本（**不等于通过**）")
        return 1
    all_defs = []
    for f in sorted((ROOT / "src").rglob("*.py")):
        try:
            all_defs.append(_collect_defs(ast.parse(f.read_text(encoding="utf-8",
                                                                errors="replace"))))
        except SyntaxError:
            continue
    rnf = _build_net_closure(all_defs)
    print(f"   全仓闭包函数名 = {len(rnf)} 个；`get_flow` 在闭包里? "
          f"{'✅' if 'get_flow' in rnf else '❌'}（跨模块那条链的关键一环）")
    ok &= ("get_flow" in rnf)
    rt = ast.parse(open(real, encoding="utf-8", errors="replace").read())
    rw = _LoopWalk("src/agent/trading_daemon.py", rnf)
    rw.visit(rt)
    hit = [h for h in rw.hits if h["call"].endswith("_apply_money_flow_filter")]
    print("   N10 遗留站点 `for s in signals: self._apply_money_flow_filter(...)`：")
    for h in hit:
        print(f"      ✅ {h['file']}:{h['line']}  {h['why']}")
    ok &= bool(hit)
    if not hit:
        print("      ❌ **没抓到** —— 判据在最要紧的真实靶上失明")
    print(f"\n[自证] {'✅ PASS' if ok else '❌ FAIL'}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wrappers", action="store_true")
    ap.add_argument("--loops", action="store_true",
                    help="找【循环里】发网络的调用 —— N10 那一族的形状（推荐首个看这个）")
    ap.add_argument("--selftest", action="store_true",
                    help="喂已知坏样本自证（准则：没喂过坏样本的守卫与没有守卫不可区分）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return _selftest()

    files = sorted((ROOT / "src").rglob("*.py"))
    hits: list[dict] = []
    wrappers: dict[str, int] = {}
    construction = 0
    open_cands: list[dict] = []
    loop_hits: list[dict] = []
    excluded_builtin = 0
    skipped: list[str] = []
    parsed: list[tuple[str, ast.AST]] = []
    for f in files:
        rel = str(f.relative_to(ROOT)).replace("\\", "/")
        try:
            tree = ast.parse(f.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            skipped.append(rel)
            continue
        parsed.append((rel, tree))

    # ⚠ 全仓传递闭包**必须在两个 walk 之前**算出来 —— 否则 `_LoopWalk` 又退回"只看同模块"。
    net_funcs = _build_net_closure([_collect_defs(t) for _, t in parsed])

    for rel, tree in parsed:
        w = _Walk(rel)
        w.visit(tree)
        hits.extend(w.hits)
        construction += w.construction
        open_cands.extend(w.open_candidates)
        lw = _LoopWalk(rel, net_funcs)
        lw.visit(tree)
        loop_hits.extend(lw.hits)
        excluded_builtin += lw.excluded_builtin
        for k, v in w.wrapper_calls.items():
            wrappers[k] = wrappers.get(k, 0) + v

    no_to = [h for h in hits if not h["timeout"]]
    with_to = [h for h in hits if h["timeout"]]

    if args.json:
        print(json.dumps({"egress": len(hits), "no_timeout": no_to,
                          "with_timeout": len(with_to), "construction_not_network": construction,
                          "open_candidates": open_cands,
                          "wrappers": wrappers, "files_scanned": len(files),
                          "syntax_error_files": skipped},
                         ensure_ascii=False, indent=1))
        return 0

    print("=" * 74)
    print("🔎 无界同步网络调用普查（静态枚举 · **输出是下界不是总数**）")
    print("=" * 74)
    print(f"  扫描 src/**/*.py : {len(files)} 个文件"
          + (f"（语法错误跳过 {len(skipped)}: {', '.join(skipped)}）" if skipped else "（语法错误 0）"))
    print(f"  **真的发网络**的调用 : {len(hits)} 处")
    print(f"    其中**未传 timeout=** : {len(no_to)} 处")
    print(f"    传了 timeout=        : {len(with_to)} 处")
    print(f"  ⚠ 另 {construction} 处是**只构造对象不发网络**的（`Request()`/`Session()`/`socket()`）")
    print("     —— v1 把它们当成了网络调用，虚报了几十处。这里**单列不计数**。")
    if open_cands:
        print()
        print(f"  ❓ **待判候选 {len(open_cands)} 处**：`.open(...)` 而接收者名字里没有 opener ⇒")
        print("     靠名字判不了（**默认拒绝**，不静默丢弃）。逐条读一眼即可定性：")
        for c in open_cands:
            print(f"      {c['file']}:{c['line']}  {c['call']}  in {c['enclosing']}"
                  f"  timeout={c['timeout']}")
    print()
    by_file: dict[str, list[dict]] = {}
    for h in no_to:
        by_file.setdefault(h["file"], []).append(h)
    print(f"  ⚠ 未传 timeout= 的分布（{len(by_file)} 个文件）—— **逐条读上下文才能判是否真无界**")
    for f in sorted(by_file, key=lambda k: -len(by_file[k])):
        rows = by_file[f]
        print(f"    {len(rows):>3}  {f}")
        for r in rows[:6]:
            print(f"           :{r['line']:<5} {r['call']:<28} in {r['enclosing']}")
        if len(rows) > 6:
            print(f"           … 另 {len(rows) - 6} 处")
    if args.wrappers:
        print()
        print("  项目自己的网络包装函数调用点计数（**只看调用点，不看包装内部**）:")
        for k, v in sorted(wrappers.items(), key=lambda kv: -kv[1]):
            print(f"    {v:>4}  {k}()")
    if args.loops:
        print()
        print("=" * 74)
        print("🚨 **循环里的网络调用** —— 这才是 N10 那一族的形状（v1-v3 全漏了它）")
        print("=" * 74)
        print(f"  命中 {len(loop_hits)} 处")
        print(f"  （全仓「体内传递地会发网络」的裸函数名 = {len(net_funcs)} 个；"
              f"深度≤3，按裸名归并 ⇒ **会多报，这是有意的方向**）")
        print(f"  ⚠ 已排除 {excluded_builtin} 处**语言内建方法名**的误吸附"
              f"（dict.get / list.append / str.replace …）")
        print(f"     被排除的名字集合 = {sorted(BUILTIN_METHOD_LEAVES)}")
        print("     ⚠ **这是白名单** ⇒ 印出来是为了不「沉默地漏」；不放心就把 `open` 从集合里去掉")
        print("       会看到候选暴增（实测 30→2776），那正是误吸附的量级。")
        print("  ⚠ 「有没有传 timeout」和「会不会冻死」是**两个问题**：N10 那个缺陷")
        print("     **传了 timeout**，但 `for s in signals:`（~258 轮）每轮一次同步 HTTPS")
        print("     ⇒ 单次有界 × 258 = **总量无界** ⇒ tick 超 300s ⇒ 冻结。")
        print("     循环把「单次的有界」变成了「总量的无界」。")
        print()
        if loop_hits:
            # ⚠ 按**叶子名**归并计数：噪声会自然聚成一团（`get` 几千条），真信号浮出来。
            by_leaf: dict[str, list[dict]] = {}
            for h in loop_hits:
                by_leaf.setdefault(h["call"].rsplit(".", 1)[-1], []).append(h)
            print("  按被调函数名归并（**先看计数小的那些** —— 计数小=特异性高=更可能是真信号）:")
            for leaf in sorted(by_leaf, key=lambda k: len(by_leaf[k])):
                rows = by_leaf[leaf]
                print(f"    {len(rows):>5}  {leaf}()")
                for h in rows[:3]:
                    print(f"             {h['file']}:{h['line']}  {h['why']}  in {h['enclosing']}")
                if len(rows) > 3:
                    print(f"             … 另 {len(rows) - 3} 处")
        else:
            print("    （零命中 —— 但这本身要复核：是「真的没有」还是「我的判据不覆盖」？）")
    print()
    print("  ⇒ 下一步（**不是**「去加 timeout」）：先按「会不会阻塞心跳关键线程」分型，")
    print("     只对**在 tick/心跳路径上**的那些定案 —— 当年三次修复就是各自只看了一个调用点。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
