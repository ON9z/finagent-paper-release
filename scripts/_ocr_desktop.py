import sys, json
sys.stdout.reconfigure(encoding='utf-8')
from rapidocr_onnxruntime import RapidOCR

ocr = RapidOCR()
files = ["C:/Users/<USER>/Desktop/广发金融.jpg", "C:/Users/<USER>/Desktop/月度换仓.jpg"]
for f in files:
    res, _ = ocr(f)
    items = []
    for box, text, score in (res or []):
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        items.append((min(ys), min(xs), max(ys), max(xs), text, float(score)))
    # sort top-to-bottom then left-to-right
    items.sort(key=lambda t: (round(t[0]/25), t[1]))
    print("\n\n" + "="*60)
    print("FILE:", f, "  n_boxes=", len(items))
    print("="*60)
    for y0, x0, y1, x1, text, s in items:
        print(f"[{int(y0):4d},{int(x0):4d}] {text}")
