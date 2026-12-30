# -*- coding: utf-8 -*-
"""P2 语料：真实散户咨询（问法 + 同一份 DB 事实 + 老师答案）。

- 问法来自 24 条真实咨询（000678 等；文件 `_iwencai_q/c/h_<code>.txt`）；
- 老师答案 = 页面里「已快速推理/模型答案生成完成」到「大势研判」之间的分析；
- 事实 = DB 里该股的最新（价/估值/ret20/5日主力/公告数/行业）；
- 按股票 hash 切 train/test；输出 logs/tmp/_mc4/mc4_p2_20261212/{train,test}
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sqlite3
import sys

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\evals")
from run import build_prompt  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = pathlib.Path("logs/tmp/_mc4/mc4_p2_20261212")
RAW = pathlib.Path("logs/tmp/_mc4/_p2_raw.jsonl")
QS = {
    "q": [("000833", "粤桂股份 现在还能拿吗？"), ("300027", "华谊兄弟 被套了怎么办？"),
          ("002384", "东山精密 现在能不能买？"), ("600989", "宝丰能源 怎么样？"),
          ("000895", "双汇发展 还能拿吗？")],
    "c": [("600519", "贵州茅台 现在还能拿吗？"), ("300750", "宁德时代 怎么样？"),
          ("000858", "五粮液 能不能买？"), ("002594", "比亚迪 还能拿吗？"),
          ("601318", "中国平安 怎么样？"), ("600036", "招商银行 被套了怎么办？"),
          ("000333", "美的集团 能不能买？"), ("002415", "海康威视 还能拿吗？"),
          ("600276", "恒瑞医药 怎么样？"), ("601899", "紫金矿业 现在能不能买？")],
    "h": [("600519", "贵州茅台 被套了怎么办？"), ("000858", "五粮液 明天会涨吗？"),
          ("002594", "比亚迪 为什么不涨？"), ("601318", "中国平安 还能追吗？"),
          ("600036", "招商银行 要不要割？"), ("000333", "美的集团 补仓还是躺平？"),
          ("002415", "海康威视 回本还能等到吗？"), ("600276", "恒瑞医药 现在进去晚不晚？"),
          ("601899", "紫金矿业 这波还能持续吗？"), ("300750", "宁德时代 涨停了还能追吗？")],
    "x": [("000833", "粤桂股份 还会跌吗？"), ("000678", "襄阳轴承 能不能买？"),
          ("300027", "华谊兄弟 要不要割？"), ("002384", "东山精密 明天会涨吗？"),
          ("600989", "宝丰能源 为什么不涨？"), ("000895", "双汇发展 怎么样？"),
          ("002027", "分众传媒 还能拿吗？"), ("600160", "巨化股份 怎么样？"),
          ("002032", "苏泊尔 能不能买？"), ("600176", "中国巨石 还能拿吗？"),
          ("603379", "三美股份 怎么样？"), ("601225", "陕西煤业 被套了怎么办？"),
          ("600066", "宇通客车 能不能买？"), ("605499", "东鹏饮料 还能拿吗？"),
          ("688110", "东芯股份 怎么样？"), ("600185", "格力地产 要不要割？"),
          ("000858", "五粮液 补仓还是躺平？"), ("601318", "中国平安 回本还能等到吗？"),
          ("600036", "招商银行 进去晚不晚？"), ("601899", "紫金矿业 涨停了还能追吗？"),
          ("600519", "贵州茅台 明天会涨吗？"), ("300750", "宁德时代 被套了怎么办？"),
          ("002594", "比亚迪 要不要割？"), ("000333", "美的集团 回本还能等到吗？"),
          ("002415", "海康威视 能不能买？"), ("600276", "恒瑞医药 还能拿吗？"),
          ("603268", "松发股份 怎么样？"), ("603667", "五洲新春 能不能买？"),
          ("002128", "电投能源 还能拿吗？"), ("002602", "世纪华通 怎么样？")],
    "y": [("600030", "中信证券 还能拿吗？"), ("000001", "平安银行 能不能买？"),
          ("601888", "中国中免 被套了怎么办？"), ("002475", "立讯精密 明天会涨吗？"),
          ("600887", "伊利股份 怎么样？"), ("000651", "格力电器 要不要割？"),
          ("601012", "隆基绿能 补仓还是躺平？"), ("002714", "牧原股份 回本还能等到吗？"),
          ("600900", "长江电力 现在进去晚不晚？"), ("601088", "中国神华 这波还能持续吗？"),
          ("600028", "中国石化 涨停了还能追吗？"), ("000725", "京东方A 还会跌吗？"),
          ("002304", "洋河股份 怎么样？"), ("600585", "海螺水泥 能不能买？"),
          ("601668", "中国建筑 还能拿吗？"), ("000538", "云南白药 被套了怎么办？"),
          ("600309", "万华化学 明天会涨吗？"), ("002142", "宁波银行 要不要割？"),
          ("600690", "海尔智家 补仓还是躺平？"), ("601601", "中国太保 回本还能等到吗？"),
          ("600019", "宝钢股份 进去晚不晚？"), ("000063", "中兴通讯 这波还能持续吗？"),
          ("600104", "上汽集团 涨停了还能追吗？"), ("601988", "中国银行 还会跌吗？"),
          ("000002", "万科A 怎么样？"), ("600438", "通威股份 能不能买？"),
          ("002230", "科大讯飞 还能拿吗？"), ("600031", "三一重工 被套了怎么办？"),
          ("601166", "兴业银行 明天会涨吗？"), ("000100", "TCL科技 要不要割？")],
}


def extract_answer(text: str) -> str:
    # 从「模型答案生成完成」或「已快速推理」之后，到「大势研判」/「内容由AI生成」之前
    m = re.search(r"(?:模型答案生成完成|已快速推理|已深度推理)(.{200,8000}?)(?:大势研判|内容由AI生成|将文件拖动)", text, re.S)
    if not m:
        m = re.search(r"(?:结论|总结)(.{100,4000}?)(?:大势研判|内容由AI生成)", text, re.S)
    s = (m.group(0) if m else "").strip()
    # ⛔ 去掉老师的工具调用（学生没有 web 工具；目标=最终分析）
    s = s.split("开始联网搜索")[0].split("已联网搜索网页")[0]
    s = s.split("大势研判")[0].split("内容由AI生成")[0].strip()
    # 去掉来源角标/多余空白
    s = re.sub(r"[ \t]+", " ", s)
    return s[:6000]


def facts(code: str) -> str:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    row = cur.execute(
        "SELECT date,close,pe_ttm,pb,total_mv FROM stock_daily_qfq WHERE code=? ORDER BY date DESC LIMIT 1",
        (code,)).fetchone()
    ind = cur.execute("SELECT industry_sw_l1 FROM stocks WHERE code=?", (code,)).fetchone()
    flow = cur.execute("SELECT SUM(main_net) FROM money_flow_daily WHERE symbol=? AND date=(SELECT MAX(date) FROM money_flow_daily WHERE symbol=?)", (code, code)).fetchone()
    ann = cur.execute("SELECT COUNT(*) FROM apocdata_announcements WHERE symbol=? AND ann_date>=(SELECT date(MAX(ann_date),'-30 day') FROM apocdata_announcements WHERE symbol=?)", (code, code)).fetchone()
    con.close()
    d = row[0] if row else "NA"
    return (f"代码：{code}；行业：{ind[0] if ind else 'NA'}；最新日期：{d}；"
            f"收盘：{row[1] if row else 'NA'}；PE_TTM：{row[2] if row else 'NA'}；PB：{row[3] if row else 'NA'}；"
            f"总市值(万元)：{row[4] if row else 'NA'}；最近日主力净额(源单位)：{flow[0] if flow else 'NA'}；"
            f"近30日公告数：{ann[0] if ann else 0}。")


def main() -> int:
    rows = []
    for fam, items in QS.items():
        for code, question in items:
            f = pathlib.Path(f"logs/tmp/_mc4/_iwencai_{fam}_{code}.txt")
            if not f.exists():
                continue
            ans = extract_answer(f.read_text(encoding="utf-8", errors="replace"))
            if len(ans) < 100:
                print("SKIP", fam, code, "ans", len(ans))
                continue
            rows.append({"id": f"p2_{fam}_{code}", "code": code, "qfam": fam,
                         "question": question, "answer": ans, "facts": facts(code)})
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                   encoding="utf-8")
    print("p2 rows", len(rows))
    for part in ("train", "test"):
        sub = [r for r in rows
               if (int(hashlib.sha256(r["code"].encode()).hexdigest()[:8], 16) % 100 < 25)
               == (part == "test")]
        out = OUT / part
        out.mkdir(parents=True, exist_ok=True)
        tasks, prompts, ys = [], [], []
        for r in sub:
            inp = f"事实：{r['facts']}\n\n用户的问法：{r['question']}\n只依据上面的DB事实回答；无法确认的写「无法确认」，不给确定性涨跌预测。"
            t = {"id": r["id"], "type": "freeform", "input": inp, "criteria": {},
                 "skeleton_id": "sk_p2", "slots": {"fam": r["qfam"]}}
            tasks.append(t)
            prompts.append({"id": r["id"], "prompt": build_prompt(t)})
            ys.append({"id": r["id"], "y_hard": r["answer"]})
        for name, data in (("tasks.jsonl", tasks), ("train_prompts.jsonl", prompts),
                           ("y_hard.jsonl", ys)):
            (out / name).write_text(
                "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in data),
                encoding="utf-8")
        if part == "test":
            ev = []
            for r, t, pr in zip(sub, tasks, prompts):
                ev.append({"id": r["id"], "fam": r["qfam"], "question": r["question"],
                           "facts": r["facts"], "teacher_answer": r["answer"],
                           "prompt": pr["prompt"]})
            (out / "eval_tasks.jsonl").write_text(
                "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ev),
                encoding="utf-8")
        print(part, len(tasks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
