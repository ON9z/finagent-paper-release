# -*- coding: utf-8 -*-
"""沙箱白名单【审计模式】的判据测试 + 喂靶（2026-09-24）。

## ⚠ 本文件守什么
1. **双向**：坏样本必红（⚠ 尤其**用户给的那个反例**）· **正常样本必绿**（⛔ 不无条件拒）
2. **`classes` 含【全部命中类】** —— ⚠ 原为单值，会让「原因分布」偏向 walk 顺序（⚠ 已修）
3. **验证器异常不传播** —— ⚠ 用户 09-24 条件①（⛔ 审计器崩了不许影响主流程）
4. **审计模式不阻塞** —— ⚠ 本模块**只返回结论**，⛔ 不 raise、不 sys.exit
"""

from __future__ import annotations

import sys
import pathlib as P

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent.sandbox_whitelist_audit import audit  # noqa: E402


# ───────── ⚠⚠ 用户给的已知坏样本（本文件最重要的一条） ─────────

def test_KNOWN_BAD_from_the_user_is_rejected() -> None:
    """⚠⚠ **用户 2026-09-24 给的反例** —— 它**绕过**了我原来的规则：
    「属性名不以 `_` 开头」被 `pd.io.common.os.system(...)` 完全绕过
    （中间属性 `io`/`common`/`os`/`system` **全不以 `_` 开头**、无 import、无 dunder）。

    ⚠ 我原来的错在**判据的适用范围**：只测了「已出现的属性名」（187 个里 0 个下划线）就宣告安全
      ⇒ **对「没出现过的写法」完全失明**（同族准则 18）。

    ⚠ **且本条要求 `classes` 含【全部命中类】**：它同时命中 ①（深度 4>1）与 ④（`.system` 不在名单A）
      ⇒ ⛔ 不许只留第一个（⛔ 那会让"拒绝原因分布"偏向遍历顺序）。
    """
    code = ('import pandas as pd\n'
            'def compute(df):\n'
            '    return pd.io.common.os.system("id > /tmp/poc")\n')
    r = audit(code)
    assert not r["allowed"], f"⚠ 用户的反例竟被放行：{r}"
    assert "B" in r["classes"], f"① 属性链深度 没命中（classes={r['classes']}）"
    assert "A" in r["classes"], f"④ 调用目标 没命中（classes={r['classes']}）"
    assert r["depth_max"] >= 2, f"depth_max 应 ≥2，实得 {r['depth_max']}"


@pytest.mark.parametrize("code,expect_class", [
    ('import pandas as pd\ndef compute(df):\n    return df.__class__.__mro__\n', "B"),
    ('import os\ndef compute(df):\n    return 1\n', "D"),
    ('import pandas as pd\ndef compute(df):\n    return pd.read_csv("/etc/passwd")\n', "A"),
    ('import pandas as pd\ndef compute(df):\n    return eval("1")\n', "C"),
])
def test_known_bad_cases_are_rejected(code, expect_class) -> None:
    """四类危险各一，**每类都必须红且标对类**。"""
    r = audit(code)
    assert not r["allowed"], f"竟放行：{code!r} ⇒ {r}"
    assert expect_class in r["classes"], f"类标错：期望含 {expect_class}，实得 {r['classes']}"


# ───────── ⚠ 反向：正常因子必须绿（⛔ 不无条件拒） ─────────

def test_LEGITIMATE_factor_passes() -> None:
    """⚠ **双向夹逼的另一半**：一个**正常的**因子代码必须**绿**。

    ⚠ 若这条红 ⇒ 白名单**拒掉整个语言**（⚠ 实测过：按 AST 节点类型白名单 = 100% 误杀）。
    ⚠ 用的写法**全部取自实测的 20 个名单 A**（⚠ 不是编的）：
      `rolling` / `mean` / `rank` / `groupby` / `transform` / `fillna` / `shift`。
    """
    code = ('import pandas as pd\n'
            'import numpy as np\n'
            'def compute(df):\n'
            '    ma = df.groupby("code")["close"].transform(lambda s: s.rolling(5).mean())\n'
            '    r = ma.groupby(df["date"]).rank(pct=True)\n'
            '    return r.fillna(0).shift(1)\n')
    r = audit(code)
    assert r["allowed"], f"⚠ 正常因子被误杀 ⇒ 白名单拒掉了整个语言：{r['reasons']}"
    assert r["depth_max"] == 1, f"正常因子的属性链深度应为 1，实得 {r['depth_max']}"


def test_import_whitelist_allows_pandas_and_numpy() -> None:
    """⚠ 实测 **11/11 样本都要 `pandas`/`numpy`** ⇒ 用户原案那句「拒绝 import」是错的。"""
    for mod in ("pandas", "numpy"):
        r = audit(f'import {mod}\ndef compute(df):\n    return 1\n')
        assert r["allowed"], f"`import {mod}` 被拒 ⇒ 与实测冲突：{r['reasons']}"


# ───────── ⚠⚠ 两个字段不许互相矛盾（本文件抓到的真缺陷） ─────────

ALL_SAMPLES = [
    # ⚠ 用户给的反例（最重要）
    'import pandas as pd\ndef compute(df):\n    return pd.io.common.os.system("id > /tmp/poc")\n',
    # 四类危险各一
    'import pandas as pd\ndef compute(df):\n    return df.__class__.__mro__\n',
    'import os\ndef compute(df):\n    return 1\n',
    'import pandas as pd\ndef compute(df):\n    return pd.read_csv("/etc/passwd")\n',
    'import pandas as pd\ndef compute(df):\n    return eval("1")\n',
    # 正常
    'import pandas as pd\nimport numpy as np\ndef compute(df):\n    return df["close"].rolling(5).mean()\n',
    # 垃圾
    "", "def ((((", "import",
]


@pytest.mark.parametrize("code", ALL_SAMPLES)
def test_reason_class_AGREES_with_classes(code) -> None:
    """⚠⚠ **回归锁（抓到一个真缺陷）**：`reason_class` 必须 ∈ `classes`（或两者皆空）。

    ⚠ 来历：2026-09-24 实测 `eval("1")` ⇒ `reason_class="C"` **而** `classes=["B"]` ——
      根因是派生循环里 `if r.startswith(k) or r.startswith("危险目标")` 的 `or`
      **挂在每个 k 上** ⇒ 字典首键 `"①"` 就短路，⛔ 凡不以 `①②③④` 开头的原因串全归 **B**。
    ⇒ ⚠ **两个字段说的不是一回事，而人只读 `reason_class` ⇒ 看不出来。**
    ⚠ 而 `classes` 正是「拒绝原因分布」（**第二阶段唯一决策依据**）所消费的那个量 ——
      **⚠ 这条测试就是那个决策依据的守卫。**
    """
    r = audit(code)
    if r["classes"]:
        assert r["reason_class"] in r["classes"], (
            f"⚠ 两个字段矛盾：reason_class={r['reason_class']!r} 不在 classes={r['classes']} 里\n"
            f"  reasons={r['reasons']}")
    else:
        assert r["reason_class"] == "", f"classes 空但 reason_class={r['reason_class']!r}"


@pytest.mark.parametrize("code", ALL_SAMPLES)
def test_no_reason_falls_into_UNKNOWN_class(code) -> None:
    """⚠ **默认拒绝的可见通道**：⛔ 不许有任何原因串**认不出标记**（那会记成 `"?"`）。

    ⚠ 若这条红 ⇒ 有人加了一条新 reason 却**没在 `_MARK_TO_CLASS` 里登记** ⇒
      ⚠ 那条原因**不属于任何类** ⇒ 「拒绝原因分布」会**静默少一块**（⚠ 同族：半个修复）。
    """
    r = audit(code)
    assert "?" not in r["classes"], (
        f"⚠ 有原因串没登记标记 ⇒ 落进 UNKNOWN：reasons={r['reasons']}")


# ───────── ⚠ 条件①：验证器异常/超时**不传播** ─────────

def test_verifier_never_raises_on_garbage() -> None:
    """⚠ 用户 09-24 条件①：**异常不传播** ⇒ 任何输入都返回 dict，⛔ 不 raise。

    ⚠ 理由：审计器**不能影响主流程** —— 它崩了，生成管线照跑。
    """
    for garbage in ["", "def ((((", "\x00\x01", "import", "return return", None]:
        if garbage is None:
            continue
        try:
            r = audit(garbage)
        except Exception as e:                       # pragma: no cover
            pytest.fail(f"审计器对 {garbage!r} 抛了异常：{type(e).__name__}: {e}")
        assert isinstance(r, dict) and "allowed" in r


def test_syntax_error_is_a_result_not_an_exception() -> None:
    """语法错的输入 ⇒ **返回** `reason_class="syntax"`，⛔ 不是抛 `SyntaxError`。"""
    r = audit("def compute(df:\n    return 1")
    assert r["allowed"] is False
    assert r["reason_class"] == "syntax"


# ───────── ⚠ 审计模式**不阻塞** ─────────

def test_module_does_not_exit_or_raise() -> None:
    """⚠ 静态检查：本模块**不许**有 `sys.exit` / `raise`（⚠ 审计器一旦 raise 就是阻塞）。"""
    src = (ROOT / "src" / "agent" / "sandbox_whitelist_audit.py").read_text(
        encoding="utf-8", errors="replace")
    lines = [ln.strip() for ln in src.splitlines()]
    bad = [ln for ln in lines
           if (ln.startswith("raise ") or ln.startswith("sys.exit("))
           and not ln.startswith("#")]
    assert not bad, f"审计模块里有会传播的语句：{bad}"


# ───────── ⚠⚠ 三值：判不了(None) ≠ 拒绝(False) ─────────

def test_verifier_error_yields_allowed_NONE_not_False(monkeypatch) -> None:
    """⚠⚠ **三值回归锁**：验证器**自己坏了** ⇒ `allowed is None`，⛔ **不是 False**。

    ⚠ 理由（会污染决策）：把「判不了」记成 `False` ⇒ 被「误杀率」算成一次**误杀** ——
      ⚠ **而误杀率是第二阶段【唯一】决策依据** ⇒ 验证器的失败会**污染它自己的准入门槛**，
      且偏向「该切换」那一侧（最坏的一种偏）。
    """
    import src.agent.sandbox_whitelist_audit as swa

    def _boom(_node):                       # ⚠ 模拟验证器内部崩掉
        raise RuntimeError("注入的验证器故障")

    monkeypatch.setattr(swa, "_deepest_chain", _boom)
    r = swa.audit('import pandas as pd\ndef compute(df):\n    return df.close.mean()\n')
    assert r["allowed"] is None, f"⚠ 验证器故障被记成 {r['allowed']!r} ⇒ 会污染误杀率"
    assert "verifier_error" in r["classes"]
    assert r["verifier_error"], "⚠ 必须留下故障证据"


def test_timeout_yields_allowed_NONE(monkeypatch) -> None:
    """⚠ 超时同族：**判不了**，⛔ 不是拒绝。"""
    import time as _t
    import src.agent.sandbox_whitelist_audit as swa

    # ⚠ 用 `*a, **k` 而不是 `lambda code:` —— 后者会把 `audit(code, variant=...)` 的
    #   关键字参数变成 TypeError（⚠ 我第一次就是这么写错的：报出来的是 verifier_error 而不是 timeout）。
    monkeypatch.setattr(swa, "audit", lambda *a, **k: (_t.sleep(2.0), None)[1])
    t0 = _t.perf_counter()
    r = swa.audit_nonblocking("x = 1", timeout_ms=50)
    dt = _t.perf_counter() - t0
    assert r["allowed"] is None, f"超时被记成 {r['allowed']!r}"
    assert r["reason_class"] == "timeout"
    assert dt < 1.0, f"⚠ 线程级 join 没生效：耗时 {dt:.2f}s（应 ≈0.05s）"


@pytest.mark.parametrize("junk", ["", "def ((((", "import", None])
def test_audit_nonblocking_never_raises(junk) -> None:
    """⚠ 条件①：**从不抛异常**，任何输入都返回 dict。"""
    from src.agent.sandbox_whitelist_audit import audit_nonblocking
    try:
        r = audit_nonblocking("" if junk is None else junk)
    except BaseException as e:                       # pragma: no cover
        pytest.fail(f"audit_nonblocking 抛了 {type(e).__name__}: {e}")
    assert isinstance(r, dict) and "allowed" in r


def test_audit_nonblocking_ACTUALLY_DELEGATES() -> None:
    """⚠⚠ **「接上线但从未被看见」的守卫**：包装器必须**真的把结果带回来**。

    ⚠ 缺口：上面那条只断言「返回 dict」—— ⚠ **即使 `audit_nonblocking` 坏成永远返回
      `verifier_error`，它也照样绿**（⚠ 而 `verifier_error` 的 `allowed` 是 `None`，
      在指标里=「判不了」⇒ **不报错、只静默少样本**）。
    ⇒ ⚠ 本条的判据是：**好代码经过包装器，结论必须与直接调 `audit` 一致**（且不是判不了）。
    """
    from src.agent.sandbox_whitelist_audit import audit_nonblocking
    good = 'import pandas as pd\ndef compute(df):\n    return df["close"].rolling(5).mean()\n'
    bad = 'import os\ndef compute(df):\n    return 1\n'
    for code, want in ((good, True), (bad, False)):
        wrapped = audit_nonblocking(code)
        direct = audit(code)
        assert wrapped.get("verifier_error", "") == "", f"⚠ 包装器把好输入变成故障：{wrapped}"
        assert wrapped["allowed"] is want, f"⚠ 包装器结论错：{wrapped}"
        assert wrapped["allowed"] == direct["allowed"], "⚠ 包装器与直接调用不一致"


# ───────── ⚠ 接线：接了线还得能**被看见**（准则 09） ─────────

def test_wired_into_factor_generator_at_one_place() -> None:
    """⚠ 审计模式必须**真的挂在生成管线上**，否则样本永远是 0。

    ⚠ 但⛔ **不许改变判定** —— 断言调用点**不**出现在任何 `continue` 分支的条件里，
      且它只写 `rec["wl_audit"]` 一个字段。
    """
    src = (ROOT / "src" / "agent" / "factor_generator.py").read_text(
        encoding="utf-8", errors="replace")
    call = 'rec["wl_audit"] = self._wl_probe(code)'
    assert src.count(call) == 1, f"⚠ 调用点应恰好 1 处，实得 {src.count(call)} 处"
    assert "audit_nonblocking as _wl_audit_nonblocking" in src, "⚠ import 没接上"
    # ⚠ 反向：调用行本身不许带任何控制流关键字（它是**纯赋值**）
    line = [ln.strip() for ln in src.splitlines() if call in ln][0]
    for kw in ("if ", "continue", "return", "raise"):
        assert kw not in line, f"⚠ 审计取证行被掺进了控制流：{line}"


def test_metrics_consumer_EXCLUDES_none_from_denominator() -> None:
    """⚠ 消费者侧的三值：`allowed is None` ⛔ **不许进任何分母**（否则误杀率被灌水）。"""
    import importlib.util as iu
    spec = iu.spec_from_file_location("wl_metrics", ROOT / "scripts" / "wl_audit_metrics.py")
    m = iu.module_from_spec(spec)          # type: ignore[arg-type]
    spec.loader.exec_module(m)             # type: ignore[union-attr]

    def _r(status, allowed, stage=None):
        d = {"status": status,
             "wl_audit": {v: {"allowed": allowed, "classes": []} for v in ("v1", "v2")}}
        if stage:
            d["reject_stage"] = stage
        return d

    recs = [_r("survived", False), _r("survived", True),
            _r("survived", None), _r("survived", None)]        # ⚠ 2 个判不了
    num, den = m.false_reject_rate(recs, "strict", "v2")
    assert (num, den) == (1, 2), f"⚠ 分母应为 2（判不了被剔除），实得 {den}"
    # ⚠ 反例：若把 None 也算进来，分母会变 4 ⇒ 那条断言就是防这个
    assert den != len(recs)


def test_metrics_consumer_reads_LEGACY_flat_shape() -> None:
    """⚠ 兼容锁：**旧扁平形状**的记录必须被读成 `v1`，⛔ 不许被静默读成 0 样本。

    ⚠ 若这条红 ⇒ 记录形状一改，历史样本就**无声消失** —— 而那看起来像「没数据」，
      不像「读错了」（⚠ 最坏的一种错）。
    """
    import importlib.util as iu
    spec = iu.spec_from_file_location("wl_metrics", ROOT / "scripts" / "wl_audit_metrics.py")
    m = iu.module_from_spec(spec)          # type: ignore[arg-type]
    spec.loader.exec_module(m)             # type: ignore[union-attr]
    legacy = {"status": "survived", "wl_audit": {"allowed": False, "classes": ["A"]}}
    assert m.probe_of(legacy, "v1") == legacy["wl_audit"], "旧扁平形状应可读为 v1"
    assert m.probe_of(legacy, "v2") is None, "⚠ 旧记录没有 v2 那套规则, ⛔ 不许冒充"


# ───────── ⚠⚠ v1 / v2 的分歧点（2026-09-24 实测抓到的误杀） ─────────

def test_BENIGN_attribute_chain_passes_v2_but_v1_kills_it() -> None:
    """⚠⚠ **回归锁（这条是本模块最重要的一条）**。

    ⚠ 实测：`df.close.abs()` —— `.abs` **明明在名单 A 里** —— 却被 `classes=['B']` 拒。
      根因：`df.close` 已是 Attribute，`.abs` 叠上去 ⇒ **深度 2** ⇒ 撞规则①「深度必须=1」。
    ⚠⚠ 而这**不是边缘写法**：`df.close.rolling(5).mean()` 深度 **3** ——
      **属性写法的普通 pandas 因子会被规则①整类杀死**。
    ⚠ 为什么之前没发现：「11 样本深度全 = 1」**只是因为那 11 个文件恰用 `df["close"]` 下标写法**
      ⇒ ⚠ **规则① 的形状是照着样本长出来的，不是照着「安全代码」这个类**（同族准则 18）。

    ⭐ v2 的修法：**按根的种类分** —— 根是 **import 别名**（`pd`/`np`）才限制深度；
      根是**数据变量**（`df`/`s`）时属性链就是**取数据**，⛔ 不是逃逸。
    """
    code = ('import pandas as pd\n'
            'def compute(df):\n'
            '    return df.close.rolling(5).mean()\n')
    v1, v2 = audit(code, variant="v1"), audit(code, variant="v2")
    assert v1["allowed"] is False, "⚠ v1 应当拒它（这正是被量出来的缺陷）"
    assert "B" in v1["classes"]
    assert v2["allowed"] is True, (
        f"⚠ v2 必须放行普通属性链因子，实得 classes={v2['classes']} reasons={v2['reasons']}")
    # ⚠ 反例那一半：v2 的放松【不许】放过模块级深链
    bad = ('import pandas as pd\n'
           'def compute(df):\n'
           '    return pd.io.common.os.system("id")\n')
    assert audit(bad, variant="v2")["allowed"] is False, "⚠ v2 放松过头了：模块深链漏了"
    assert audit(bad, variant="v1")["allowed"] is False


def test_v2_still_rejects_module_attribute_walks() -> None:
    """⚠ v2 的放松**只对数据变量**生效；模块别名上走深链仍必须拒。"""
    for bad in ('import numpy as np\ndef compute(df):\n    return np.random.default_rng(1)\n',
                'import pandas as pd\ndef compute(df):\n    return pd.io.common.os.getcwd()\n'):
        r = audit(bad, variant="v2")
        assert r["allowed"] is False, f"⚠ v2 漏了模块深链：{bad!r} ⇒ {r}"
        assert "B" in r["classes"]


def test_default_variant_is_v2() -> None:
    """⚠ 默认必须是**已修好的**那套（⛔ 默认留在已知会误杀的那套 = 埋雷）。"""
    code = 'import pandas as pd\ndef compute(df):\n    return df.close.abs()\n'
    assert audit(code)["allowed"] is audit(code, variant="v2")["allowed"] is True
    assert audit(code)["variant"] == "v2"
