# 全窗外生复核（轮 249）—— 新增只读产物

**窗口** 2025-07-01 起 · **连接成功** 15454 / 15540 事件（99.45%；占全事件集 86,984 的 17.77%）

## ⭐ 一、主量（实测，**非**恒真）：gap 分布

`gap = 东财 notice_date − 东财 display_time 的日期`（事件集 `pub_date` 与 `notice_date` 同值）

| gap（自然日） | n | 占比 |
|---|---|---|
| **1** | **15353** | **99.346%** |
| 0 | 57 | 0.369% |
| −2 | 6 | 0.039% |
| 其它 | 38 | — |

⇒ **99.35% 的事件满足 `display_date = pub_date − 1 自然日`** ⇒ 信息在 `pub_date` **前一晚已公开**。
这与 memo §2.4 的订正措辞一致，但支撑从「小样本」升级为「覆盖窗全窗实测（n=15454）」。

## ⚠ 二、恒真发现：hit/late 表**不是**独立证据

原件里的
`entry_date == first_td_after(display_date)` 命中/晚表，在 `gap==1` 子集上取值**完全由
「pub_date 是否交易日」决定**（实测两格零例外）：

{"(False, 0)": 3383, "(True, 1)": 11970}

**为什么被逼定**：`gap==1 ⇒ display_date = pub_date−1`；相邻自然日之间无交易日 ⇒
`first_td_after(pub_date−1) = pub_date`；而 `entry = last_td_le(pub_date)+1td = pub_date+1td`
⇒ `delta ≡ +1`（交易日）/ `≡ 0`（非交易日）。

**它仍然有用**（喂靶实测）：把 entry 规则换成 `+0` ⇒ 命中 0→11970；换成 `+2` ⇒ 其它 0→11970。
⇒ 它能抓 **entry 规则漂移**，⛔ 抓不住 **锚是否落在正确时点**。

⇒ **memo §2.3 若引 hit/late 表作证据 ⇒ 无效；应改引第一节的 gap 分布。结论方向不变。**

## 三、抓取形状发现

`_r245_land_q3d.py` 用 `page_index=1` 取每票公告 ⇒ 只看最近 100 条。
实测同一 45 票：全翻页 132 键 vs page1-only 89 键 ⇒ **page1 漏 32.6%**。
（⚠ 与原件 `matched_n=103` 的差**未核** —— 两次抓取时点不同。）

## 四、未核项（⛔ 不许当结论）

- 只在覆盖窗可测（17.87%）；窗外未核。
- 依赖「display_time 的日期 ≈ 真实公开日」；display_time 是**东财门户时刻**，与官方披露时刻是否同一**未核**。
- 86 条无匹配（0.55%），原因未核；42 条 display 晚于 pub_date（重复挂网痕迹）。

---
生成：`logs/tmp/_r249_{sweep,sweep_apr,final,tautology,artifact}.py` · 数据源：东财 `np-anotice-stock` 分类节点 `f_node=1,s_node=1`
