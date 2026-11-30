# -*- coding: utf-8 -*-
"""補抓 0050 上市以來（資料檔起點 2004-02-27）逐日「融資金額餘額（億）」→ data/margin-tw-fin-daily.csv。
只用證交所 MI_MARGN（不需各股收盤價），給斜率差圖用；可續跑（已抓過的日期略過，含休市日也記錄）。
用法：python pipeline/fetch_fin_daily.py [起YYYYMMDD] [迄YYYYMMDD]"""
import csv, sys, time, datetime as dt, requests, urllib3
from pathlib import Path
urllib3.disable_warnings()
OUT = Path(__file__).resolve().parent.parent / "data" / "margin-tw-fin-daily.csv"
UA = {"User-Agent": "Mozilla/5.0"}
start = dt.date.fromisoformat((sys.argv[1] if len(sys.argv) > 1 else "20040227")[:4] + "-" + (sys.argv[1] if len(sys.argv) > 1 else "20040227")[4:6] + "-" + (sys.argv[1] if len(sys.argv) > 1 else "20040227")[6:])
end = dt.date.today() if len(sys.argv) < 3 else dt.date(int(sys.argv[2][:4]), int(sys.argv[2][4:6]), int(sys.argv[2][6:]))
done = {}
if OUT.exists():
    with OUT.open(encoding="utf-8", newline="") as f:
        done = {r["date"]: r["fin"] for r in csv.DictReader(f)}
new = not OUT.exists()
f = OUT.open("a", encoding="utf-8", newline=""); w = csv.writer(f)
if new: w.writerow(["date", "fin"])
d = start; n = 0
while d <= end:
    if d.weekday() < 5 and d.isoformat() not in done:
        val = None
        for attempt in range(4):
            try:
                r = requests.get("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
                                 params={"date": d.strftime("%Y%m%d"), "response": "json", "selectType": "ALL"},
                                 headers=UA, timeout=40, verify=False)
                j = r.json(); tabs = j.get("tables") or []
                if j.get("stat") == "OK" and tabs and tabs[0].get("data"):
                    row = next((x for x in tabs[0]["data"] if "融資金額" in x[0]), None)
                    val = round(float(row[5].replace(",", "")) * 1000 / 1e8, 1) if row else ""
                else:
                    val = ""          # 休市日／無資料
                break
            except Exception as e:
                time.sleep(6)
        if val is not None:
            w.writerow([d.isoformat(), val]); f.flush(); n += 1
            if n % 100 == 0: print(d, flush=True)
        time.sleep(1.4)
    d += dt.timedelta(days=1)
print("完成", n, flush=True)
