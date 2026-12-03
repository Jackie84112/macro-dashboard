"""Fed 資產負債表 vs 聯邦基金利率 圖的資料：FRED → data/fedbs.json。

- walcl：Fed 總資產（WALCL，週三，百萬美元 → 兆美元），2017-01 起
- ffr_upper／ffr_lower：聯邦基金利率目標區間上下緣（DFEDTARU／DFEDTARL），階梯，只留變動日（含起點與最後一天）
獨立於 rates.py（那邊資料自 2018 起，這張圖要 2017），失敗時沿用上次檔案不擋其他排程。
"""
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "fedbs.json"
START = "2016-12-01"  # 往前多抓一點，讓 2017 起點的利率區間有值


def fred(series_id: str) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={START}"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True)
    return pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()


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
    # 階梯線延伸到資產負債表最新一週，讓兩條線右端對齊
    end = walcl.index.max()
    upper, lower = upper[upper.index <= end], lower[lower.index <= end]
    data = {
        "walcl": pts(walcl, 3),
        "ffr_upper": pts(changes_only(upper), 2),
        "ffr_lower": pts(changes_only(lower), 2),
    }
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
    if prev and {k: v for k, v in prev.items() if k != "updated"} == data:
        print("資料無變動")
        return
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), **data}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"寫入 {OUT}：WALCL 至 {data['walcl'][-1]}，利率上緣 {data['ffr_upper'][-1]}")


if __name__ == "__main__":
    main()
