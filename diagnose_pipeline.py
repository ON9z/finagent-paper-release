import sys, time
sys.path.insert(0, ".")

def step(name):
    print(f"[{time.strftime('%H:%M:%S')}] {name}", flush=True)

step("开始 import DailyPipeline")
from src.data.pipeline import DailyPipeline
step("import 完成")

step("开始 DailyPipeline() 实例化")
t = time.time()
p = DailyPipeline()
step(f"实例化完成 {time.time()-t:.1f}s")

step("开始 fetch_and_analyze_news")
t = time.time()
r = p.fetch_and_analyze_news()
step(f"fetch_and_analyze_news 完成 {time.time()-t:.1f}s")

print("RESULT:", {k: v for k, v in r.items() if not isinstance(v, (list, dict))})
p.close()
step("全部完成")
