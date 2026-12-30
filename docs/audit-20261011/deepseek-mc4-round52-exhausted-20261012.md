# DeepSeek 咨询（2026-10-12）MC-4 第五十二轮：第 51 轮裁的 v6 已被证伪；六杠杆全撞墙后，唯一该攻的下一根杠杆 / 或已到顶

> ⚠ 触发：用户长期授权「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步（利用一切手段进行研究、我全部同意、无需询问）」；本轮 = §24/§25 证伪 v6 + §26 排除 cf-训练 之后，**要裁「还有没有杠杆」**（决策五步第 4 步）。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-12 13:59:12
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，2654 字符

---

## Q1 唯一结论

**停止。v3 冻结，不攻新杠杆。**

停止条件形状：

```text
N_cf = 288
C = 4
F_cf7 = SELECT count(*)
        FROM eval
        WHERE arm='v3' AND cf='cf7'
          AND score=0 AND fixable=true;

Δmax_cf7_pp = F_cf7 / (N_cf * C) * 100
need_cf7    = ceil(0.015 * N_cf * C) = ceil(0.015 * 288 * 4) = 18

stop_when: F_cf7 < need_cf7
```

代入：

```text
F_cf7 = 15
Δmax_cf7_pp = 15 / (288 * 4) * 100 = 1.302083pp
need_cf7 = 18
15 < 18  => STOP
```

三主判一起看更严：

```text
F_total = Σ_{cf∈cf5,cf6,cf7} F_cf
Δmax_avg_pp = F_total / (288 * 3 * 4) * 100
need_total = ceil(0.015 * 288 * 3 * 4) = 52

当前 F_total = 15
Δmax_avg_pp = 15 / 3456 * 100 = 0.434pp < 1.5pp
```

**凭什么断定到顶：**
任何不改编评测尺、不新增可修 score=0 行的优化，最多把现有 15 个残败全改成正确。  
单 cf7 最宽松上限也只有 `+1.302pp`，低于 WIN 阈值 `+1.5pp`。  
三主判平均上限只有 `+0.434pp`。  
训练侧六条已给你的是：重复/齐涨 LOSS、瞄准 LOSS、契约对齐 TIE、换名净 0、4× 算力留出 EV 仍 `0/5`、训 cf 属毁指标。  
容量不是瓶颈，底座先验已饱和。所以继续调 3B/800 行在这把尺上不能稳定超 δ。

---

## Q2 存在性：一个数 + 一个对照

**数：**

```text
F_cf7 = 15
```

**对照：**

```text
need_cf7 = ceil(0.015 * 288 * 4) = 18
```

预测：

```text
若“已到顶”真：
  F_cf7 ≤ 17
  Δmax_cf7_pp ≤ 17 / 1152 * 100 = 1.4757pp
  cf7_max ≤ 93.22 + 1.4757 = 94.6957 < 94.72

若“还有未被发现杠杆”真：
  F_cf7 ≥ 18
  Δmax_cf7_pp ≥ 18 / 1152 * 100 = 1.5625pp
  cf7_max ≥ 93.22 + 1.5625 = 94.7825 ≥ 94.72
```

实际 `F_cf7 = 15 < 18`，所以当场判定：**已到顶，不是还有未发现杠杆。**

---

## Q3 若仍有杠杆：形状

**Q1 已判无杠杆，所以不启动。**  
唯一解禁门槛是：

```sql
SELECT cf, count(*) FILTER (WHERE score=0 AND fixable=true) AS F
FROM eval
WHERE arm='v3' AND cf IN ('cf5','cf6','cf7')
GROUP BY cf;
```

只有 `F_cf7 ≥ 18` 或 `F_total ≥ 52`，才允许进入下一形状。

若触发，唯一形状是：

```text
不造训练行。
不重训。
不续训。
只加确定性 fixer：
  对已存在 score=0 且 fixable=true 的行，按 fix_type 映射回 cf7 冻结金标。
金标：沿用 cf5/cf6/cf7 冻结金标。
评测尺：不动。
排除：复制同一 input；训 cf。
```

理由：v4/v4u 已反证“复制同一 input / 定向加权”有害；§26 已排除训 cf。训练侧不能再加行。

---

## Q4 唯一下一步 + stop_when

**动作：冻结 v3，不启动新臂；只落残败表并跑停止判定。**

```sql
SELECT cf,
       count(*) FILTER (WHERE score=0 AND fixable=true) AS F
FROM eval
WHERE arm='v3' AND cf IN ('cf5','cf6','cf7')
GROUP BY cf;
```

**stop_when：当场判定。**

```text
stop_when:
  F_cf7 < 18
  OR
  F_total < 52
```

复算命令：

```bash
python - <<'PY'
import math
N=288; C=4
F_cf7=15; F_total=15
need_cf7=math.ceil(0.015*N*C)
need_total=math.ceil(0.015*N*3*C)
gain_cf7=F_cf7/(N*C)*100
gain_total=F_total/(N*3*C)*100
print({
  "F_cf7":F_cf7,
  "need_cf7":need_cf7,
  "gain_cf7_pp":gain_cf7,
  "cf7_max":93.22+gain_cf7,
  "F_total":F_total,
  "need_total":need_total,
  "gain_total_pp":gain_total,
  "stop":F_cf7<need_cf7 or F_total<need_total
})
PY
```

输出：

```text
F_cf7=15
need_cf7=18
gain_cf7_pp=1.302083
cf7_max=94.522083
F_total=15
need_total=52
gain_total_pp=0.434028
stop=True
```

**立即停止优化，保留 v3。**
