"""只读探针 —— 账本 `#152`「死因子三处记录不一致」的【映射 schema + 参照完整性】。

⚠ 本脚本 **⛔ 不 import 任何项目模块**（⇒ 零碰库风险；`factor_registry` 的
  `dead_factors()` 首句就是 `_init_db()`，一旦 import 链走错就会对生产库做 DDL）。
  ✅ 改用 `ast.literal_eval` 读**字面量** —— ⚠ 它与运行期对「重复键」的语义**逐字相同**
  （都是后写覆盖）⇒ 它【不是】自编的尺子（对比：手搓正则会给错数，本项目已记过一次）。

⭐ 为什么需要它（DeepSeek 顾问 Q5 的裁决，逐字）：
  「① **推荐选项**：先不叫"对齐"。先定义**映射 schema**：谁是因子层、谁是源层、
   谁是登记层，主键、外键、基数、权威来源。」．．．
  「② 可证伪写法：先声明 R.factor_name ∈ F；R.sources ⊆ S；若声明 S 完备，
   ∪r.sources == S；若 R 与 F 一一对应，set(R.factor_name)==F 且无重复 key。
   ⛔ 不能说 F == S。」

⇒ 本探针的产出 = 那份 schema 的**实测落点**（⛔ 只报不改 / ⛔ 不建闸 / ⛔ 不写库）。

用法：`python -X utf8 scripts/probe_152_registry_layers.py`
"""
from __future__ import annotations

import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _literal_assign(relpath: str, name: str):
    """取 `name = <字面量>` 或 `name: T = <字面量>` 的 (运行期值, AST 元素个数)。

    ⚠ 两个数一起返回：`len(ast 元素)` vs `len(运行期)` 之差 = **重复键的个数**
    （运行期后写覆盖 ⇒ 塌掉；AST 保留全部 ⇒ 数得更多）。
    """
    path = os.path.join(ROOT, *relpath.split("/"))
    src = open(path, "r", encoding="utf-8").read()
    tree = ast.parse(src, filename=path)
    for node in tree.body:
        tgt = None
        if isinstance(node, ast.AnnAssign):
            tgt, val = getattr(node.target, "id", None), node.value
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            tgt, val = getattr(node.targets[0], "id", None), node.value
        if tgt != name:
            continue
        # frozenset({...}) / set({...}) 解一层
        if isinstance(val, ast.Call) and getattr(getattr(val, "func", None), "id", None) in ("frozenset", "set"):
            val = val.args[0]
        runtime = ast.literal_eval(val)
        n_ast = len(val.keys) if isinstance(val, ast.Dict) else len(runtime)
        return runtime, n_ast, path
    raise SystemExit(f"!! {relpath} 里找不到 {name}")


def main() -> int:
    # ── 三层 ────────────────────────────────────────────────────────────────
    F_ev, F_ast_n, F_path = _literal_assign("src/agent/factor_registry.py", "DEAD_EVIDENCE")
    F = set(F_ev)                                  # 因子层(死因表)
    S_ev, S_ast_n, S_path = _literal_assign("src/agent/factor_graveyard.py", "DEAD_BUY_SOURCES")
    S = set(S_ev)                                  # 源层(信号源名单)

    jpath = os.path.join(ROOT, "docs", "factor-resurrection-registry.json")
    with open(jpath, "r", encoding="utf-8") as fh:
        J = json.load(fh)
    R = J.get("factors", {})                       # 登记层
    Rk = list(R.keys())
    Rset = set(Rk)

    print("=" * 78)
    print("★ 映射 schema（三层的身份 / 主键 / 基数 / 权威来源）")
    print("=" * 78)
    print(f"  F 因子层   = DEAD_EVIDENCE                     {F_path.replace(ROOT,'.')}")
    print(f"    主键=factor 名(自证伪文案) · 基数={len(F)} · 权威=代码字面量 · 不变量「dead == DEAD_EVIDENCE」")
    print(f"  R 登记层   = factor-resurrection-registry.json {'.' + jpath.replace(ROOT,'')}")
    print(f"    主键=factor 名 · 基数={len(Rset)} · 权威=JSON 文件(updated={J.get('updated')!r}) · 自述={J.get('_note','')[:22]}...")
    print(f"  S 源层     = DEAD_BUY_SOURCES                  {S_path.replace(ROOT,'.')}")
    print(f"    主键=信号 source 名(⛔ 非因子名) · 基数={len(S)} · 权威=代码字面量 · 消费者=is_dead_buy_source()")
    print()
    print("  ⛔ R→S 外键：**数据里不存在**（R 每条只有 name/death_category/death_detail/")
    print("     revive_condition/review_cadence/revived/last_review —— ⛔ 无 sources 字段）")
    print("     ⇒ 按 Q5 ①「定义不了，就是信息不足，不能做语义对齐」：R 与 S 之间【没有可断言的映射】")
    print("  ⛔ F vs S：**不同轴**（因子名 vs 信号源名）⇒ Q5 ② 逐字禁止断言 F == S")

    print()
    print("=" * 78)
    print("★ Q5 ② 那几条可证伪断言 —— 实测")
    print("=" * 78)

    # ① R ⊆ F  （登记簿是"死因子"簿 ⇒ 每条都该是 dead）
    extra = sorted(Rset - F)
    missing = sorted(F - Rset)
    print(f"  ① R ⊆ F ?  ⇒ {'✅ 成立' if not extra else '⛔ 不成立'}  "
          f"(|R|={len(Rset)}, |F|={len(F)}, |R∩F|={len(Rset & F)})")
    if extra:
        print(f"     ⚠ R − F = {extra}")
        print(f"       （共 {len(extra)} 条被登记进「死因子」簿，却【不在 DEAD_EVIDENCE】）")
        for k in extra:
            print(f"         · {k:<16} category={R[k].get('death_category')}")
    print(f"     ⚠ F − R = {missing}")
    print(f"       （共 {len(missing)} 条已证伪因子【未登记进登记簿】）")

    # ② name 字段 == 键
    name_mismatch = sorted(k for k, v in R.items() if v.get("name") != k)
    print(f"  ② R[key]['name'] == key ?  ⇒ {'✅ 成立' if not name_mismatch else '⛔ 不成立'}  {name_mismatch}")

    # ③ 重复键
    print(f"  ③ 无重复键 ?  ⇒ DEAD_EVIDENCE: AST 元素 {F_ast_n} vs 运行期 {len(F_ev)} "
          f"⇒ {'✅ 无重复' if F_ast_n == len(F_ev) else f'⛔ {F_ast_n - len(F_ev)} 个重复键'}")
    print(f"                DEAD_BUY_SOURCES: AST 元素 {S_ast_n} vs 运行期 {len(S_ev)} "
          f"⇒ {'✅ 无重复' if S_ast_n == len(S_ev) else f'⛔ {S_ast_n - len(S_ev)} 个重复'}")
    print(f"                R 键/条目数: {len(Rk)}/{len(R)} ⇒ "
          f"{'✅ 唯一' if len(Rk) == len(R) else '⛔ 有重复'}")

    # ④ 类别分布（供人读；⛔ 不下"该不该在簿里"的判断）
    by_cat: dict[str, list[str]] = {}
    for k, v in R.items():
        by_cat.setdefault(v.get("death_category"), []).append(k)
    print(f"  ④ R 的 death_category 分布（{len(by_cat)} 类）:")
    for c, ks in sorted(by_cat.items(), key=lambda kv: -len(kv[1])):
        print(f"       {c:<18} {len(ks):>2}  {' '.join(sorted(ks))}")

    print()
    print("=" * 78)
    print("★ 机器可读摘要")
    print("=" * 78)
    print(json.dumps({
        "F_dead_evidence": len(F), "F_ast_elems": F_ast_n,
        "R_registry": len(Rset), "S_dead_buy_sources": len(S), "S_ast_elems": S_ast_n,
        "R_minus_F": extra, "F_minus_R": missing,
        "R_subset_of_F": not extra,
        "name_field_mismatch": name_mismatch,
        "registry_updated": J.get("updated"),
        "R_to_S_fk_exists_in_data": any("sources" in v for v in R.values()),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
