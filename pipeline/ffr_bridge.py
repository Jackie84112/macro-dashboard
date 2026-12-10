"""FRED 的聯邦基金利率目標區間（DFEDTARU／DFEDTARL）常比 FOMC 決議晚 1–2 天才更新。

data/rates-manual.json 的 ffrDecisions 記錄已公布的決議（effective＝生效日，通常是決議隔天）；
FRED 還沒涵蓋到生效日時，用決議值從生效日補到今天。FRED 追上之後自動以 FRED 為準，舊決議可留著不必刪。
"""
import json
from pathlib import Path

import pandas as pd

MANUAL = Path(__file__).resolve().parent.parent / "data" / "rates-manual.json"


def bridge(upper: pd.Series, lower: pd.Series) -> tuple[pd.Series, pd.Series]:
    try:
        decisions = json.loads(MANUAL.read_text(encoding="utf-8")).get("ffrDecisions", [])
    except Exception as e:
        print("ffrDecisions 讀取失敗，只用 FRED：", e)
        return upper, lower
    today = pd.Timestamp.today().normalize()
    for d in sorted(decisions, key=lambda x: x["effective"]):
        eff = pd.Timestamp(d["effective"])
        last = min(upper.index.max(), lower.index.max())
        if eff <= last or eff > today:
            continue
        idx = pd.date_range(eff, today, freq="D")
        upper = pd.concat([upper[upper.index < eff], pd.Series(float(d["upper"]), index=idx)])
        lower = pd.concat([lower[lower.index < eff], pd.Series(float(d["lower"]), index=idx)])
        print(f"FRED 利率只到 {last.date()}，以 FOMC 決議補 {eff.date()} 起 {d['lower']}–{d['upper']}%")
    return upper, lower
