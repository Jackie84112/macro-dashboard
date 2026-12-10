"""Fed 資產負債表 vs 聯邦基金利率 圖的資料：FRED → data/fedbs.json。

- walcl：Fed 總資產（WALCL，週三，百萬美元 → 兆美元），2017-01 起
- ffr_upper／ffr_lower：聯邦基金利率目標區間上下緣（DFEDTARU／DFEDTARL），階梯，只留變動日（含起點與最後一天）
- sox：費城半導體指數 ^SOX 週價（Yahoo 日收盤，每週取最後一個交易日），疊圖用；Yahoo 失敗時沿用上次檔案裡的 sox
獨立於 rates.py（那邊資料自 2018 起，這張圖要 2017），失敗時沿用上次檔案不擋其他排程。
"""
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from ffr_bridge import bridge

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "fedbs.json"
START = "2016-12-01"  # 往前多抓一點，讓 2017 起點的利率區間有值


def fred(series_id: str) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={START}"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True)
    return pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()


UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}


def yahoo(symbol: str) -> pd.Series:
    """Yahoo Finance 日收盤（交易所當地日期），2017-01 起。"""
    p1 = int(pd.Timestamp("2017-01-01").timestamp())
    p2 = int(time.time()) + 86400
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={p1}&period2={p2}&interval=1d"
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    tz = res["meta"]["exchangeTimezoneName"]
    idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()
    s = pd.Series(res["indicators"]["quote"][0]["close"], index=idx, dtype="float64").dropna()
    return s.groupby(level=0).last()


def weekly(s: pd.Series) -> pd.Series:
    """日資料 → 週價：每個週（週一到週五）取最後一個交易日（本週還沒收完就取最新一天）。"""
    wk = pd.Series(s.index.to_period("W-FRI"), index=s.index)
    return s[wk != wk.shift(-1)]


def changes_only(s: pd.Series) -> pd.Series:
    keep = s[s.diff() != 0]
    return pd.concat([keep, s.iloc[[-1]]]).groupby(level=0).last()


def pts(s: pd.Series, digits: int) -> list:
    return [[d.strftime("%Y-%m-%d"), round(float(v), digits)] for d, v in s.items()]


def main() -> None:
    try:
        walcl = fred("WALCL") / 1_000_000
        walcl = walcl[walcl.index >= "2017-01-01"]
        upper, lower = fred("DFEDTARU"), fred("DFEDTARL")
    except Exception as e:
        print("fedbs：FRED 抓取失敗，沿用上次資料：", e)
        return
    # FRED 落後時以已公布的 FOMC 決議補上；利率線畫到最新一天（可能比資產負債表最新一週更右，才看得到剛做的決議）
    upper, lower = bridge(upper, lower)
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
    try:
        sox = pts(weekly(yahoo("^SOX")), 1)
    except Exception as e:  # Yahoo 偶爾失敗：沿用上次的 SOX，不擋利率與資產負債表更新
        print("fedbs：Yahoo ^SOX 抓取失敗，沿用上次資料：", e)
        sox = (prev or {}).get("sox", [])
    data = {
        "walcl": pts(walcl, 3),
        "ffr_upper": pts(changes_only(upper), 2),
        "ffr_lower": pts(changes_only(lower), 2),
        "sox": sox,
    }
    if prev and {k: v for k, v in prev.items() if k != "updated"} == data:
        print("資料無變動")
        return
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), **data}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"寫入 {OUT}：WALCL 至 {data['walcl'][-1]}，利率上緣 {data['ffr_upper'][-1]}")


if __name__ == "__main__":
    main()
