# -*- coding: utf-8 -*-
"""驗收：逐項檢查各頁資料日期 → 寫 data/status.json；沒更新且可重跑的，當天自動重跑一次。

用法：python pipeline/verify.py [--dry-run]     （--dry-run：不重跑、不寫檔，只印結果）
由 .github/workflows/verify.yml 在「更新資料」「融資槓桿自動更新」結束後、或本機推送本益比後呼叫。
雲端 agent 之後讀 data/status.json 回報；這支只做固定規則的檢查與重跑，不改任何資料。

檢查規則在 build_items()：need = 該項至少要到哪一天。美股類用「最近一個已收盤的美股交易日」，
台股融資用「今天以前最近一個台股交易日」，交易日由 Yahoo 指數日線取得（遇休市自動正確）。"""
import json, os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "status.json"
REPO = "Jackie84112/macro-dashboard"
MAX_RERUN = 1                      # 每個更新工作每天最多自動重跑幾次
MISSED_AFTER = (8, 45)             # 台灣時間過了這個點還沒有當天的執行紀錄，視為漏觸發，補跑
WF = {"update-data.yml": {}, "update-margin.yml": {"dry_run": "false"}}
UA = {"User-Agent": "Mozilla/5.0"}
TPE = timezone(timedelta(hours=8))
NOW = datetime.now(timezone.utc)
NOW_TPE = NOW.astimezone(TPE)
TODAY = NOW_TPE.strftime("%Y-%m-%d")
DRY = "--dry-run" in sys.argv


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def sessions(symbol):
    """回傳 (日線日期清單, 交易所當地現在時間)。"""
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1mo&interval=1d", headers=UA, timeout=30)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    off = timedelta(seconds=res["meta"]["gmtoffset"])
    days = sorted({(datetime.fromtimestamp(t, timezone.utc) + off).strftime("%Y-%m-%d") for t in res["timestamp"]})
    return days, NOW + off


def weekdays_before(day, n=8):
    out, d = [], datetime.strptime(day, "%Y-%m-%d")
    while len(out) < n:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            out.append(d.strftime("%Y-%m-%d"))
    return sorted(out)


def reference():
    """us = 已收盤的美股交易日（舊→新）；tw = 今天以前的台股交易日。Yahoo 失敗時退回平日推算（不含假日）。"""
    note = []
    try:
        days, local = sessions("^GSPC")
        today = local.strftime("%Y-%m-%d")
        closed = (local.hour, local.minute) >= (16, 30)
        us = [d for d in days if d < today or (d == today and closed)]
    except Exception as e:
        note.append(f"美股交易日改用平日推算（Yahoo 失敗：{type(e).__name__}）")
        us = weekdays_before((NOW - timedelta(hours=5 + 16.5)).strftime("%Y-%m-%d"), 8)
        us.append((NOW - timedelta(hours=5 + 16.5)).strftime("%Y-%m-%d")) if (NOW - timedelta(hours=21.5)).weekday() < 5 else None
    try:
        days, _ = sessions("^TWII")
        tw = [d for d in days if d < TODAY]
    except Exception as e:
        note.append(f"台股交易日改用平日推算（Yahoo 失敗：{type(e).__name__}）")
        tw = weekdays_before(TODAY, 8)
    return us, tw, note


def last_point(series):
    for p in reversed(series):
        if isinstance(p, (list, tuple)):
            if p[1] is not None:
                return str(p[0])[:10]
        else:
            return str(p)[:10]
    return None


def build_items(us, tw):
    U0, U1, T0 = us[-1], us[-2], tw[-1]
    items = []

    def add(key, page, name, latest, need, kind, wf=None, note=""):
        ok = None if need is None else (latest is not None and latest >= need)
        if key == os.environ.get("FORCE_STALE") and ok:   # 測試用：假裝這一項沒更新，驗證重跑流程
            ok, note = False, "測試：模擬未更新"
        items.append({"key": key, "page": page, "name": name, "latest": latest, "need": need, "ok": ok, "kind": kind, "wf": wf, "note": note})

    def safe(fn):
        try:
            return fn()
        except Exception as e:
            return None

    D = "update-data.yml"
    rates = safe(lambda: load("data/rates.json")) or {}
    add("rates", "貨幣成本", "10 年期殖利率", safe(lambda: last_point(rates["dgs10"])), U0, "github", D)
    ov = safe(lambda: load("data/overlay.json")) or {}
    add("overlay_idx", "股債信用疊圖", "三大指數", safe(lambda: last_point(ov["spx"])), U0, "github", D)
    add("overlay_oas", "股債信用疊圖", "信用利差（來源晚一個交易日）", safe(lambda: last_point(ov["oas_hy"])), U1, "github", D)
    fb = safe(lambda: load("data/fedbs.json")) or {}
    week_ago = (NOW_TPE - timedelta(days=10)).strftime("%Y-%m-%d")
    add("fedbs", "貨幣成本", "Fed 資產負債表（週資料）", safe(lambda: last_point(fb["walcl"])), week_ago, "github", D)
    pc = safe(lambda: load("data/putcall.json")) or {}
    add("putcall", "Put/Call 比率", "Put/Call", safe(lambda: max(pc["pc"])), U0, "github", D)
    mt = safe(lambda: load("data/margin-tw.json")) or {}
    add("margin_tw", "台股融資槓桿", "融資維持率",
        safe(lambda: next(d for d, r in zip(reversed(mt["dates"]), reversed(mt["ratio"])) if r is not None)), T0, "github", D)
    lb = safe(lambda: load("data/labor.json")) or {}
    two_weeks = (NOW_TPE - timedelta(days=14)).strftime("%Y-%m-%d")
    add("labor", "就業狀況", "初領失業金（週資料）", safe(lambda: last_point(lb["claims4w"])), two_weeks, "github", D)
    yr = safe(lambda: load("pipeline/margin/yahoo_raw.json")) or {}
    add("margin", "融資槓桿", "指數月線", yr.get("_fetched"), U0, "github", "update-margin.yml")

    def vpvr():   # 另一個 repo（vpvr-replay），由「更新資料」最後一段重建並上傳
        h = {"Accept": "application/vnd.github.raw", "User-Agent": "verify"}
        if os.environ.get("GITHUB_TOKEN"):
            h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
        r = requests.get("https://api.github.com/repos/Jackie84112/vpvr-replay/contents/data.json", headers=h, timeout=30)
        if r.status_code in (401, 403, 404):
            r = requests.get("https://raw.githubusercontent.com/Jackie84112/vpvr-replay/main/data.json", headers=UA, timeout=30)
        r.raise_for_status()
        return r.json()["series"][-1]["d"]
    add("vpvr", "VPVR 回放", "SOXX 日線", safe(vpvr), U0, "github", D)

    pe = safe(lambda: load("data/pe.json")) or {}
    add("pe", "股債信用疊圖", "本益比圖", safe(lambda: last_point(pe["series"]["mag7"])), U0, "local", note="在使用者電腦上跑，開機後才更新")
    ps = safe(lambda: load("data/pe_sector.json")) or {}
    add("pe_sector", "股債信用疊圖", "板塊 P/E", safe(lambda: ps["trailing"]["asof"]), U0, "local", note="在使用者電腦上跑，開機後才更新")

    # 大盤監控在另一個 repo：只檢查、不能從這裡重跑（它每小時 17 分會自己再跑）
    wd = NOW_TPE.weekday()
    if wd == 6 or (wd == 0 and NOW_TPE.hour < 1):
        add("market", "大盤監控", "全部網頁", None, None, "other", note="週日不更新")
    else:
        def mm():
            r = requests.get("https://raw.githubusercontent.com/Jackie84112/market-monitor/main/data/monitor.json", headers=UA, timeout=30)
            r.raise_for_status()
            return datetime.strptime(r.json()["updated"], "%Y/%m/%d %H:%M").replace(tzinfo=TPE)
        t = safe(mm)
        need = NOW_TPE - timedelta(minutes=130)
        items.append({"key": "market", "page": "大盤監控", "name": "全部網頁", "latest": t and t.strftime("%Y-%m-%d %H:%M"),
                      "need": need.strftime("%Y-%m-%d %H:%M"), "ok": bool(t and t >= need), "kind": "other", "wf": None,
                      "note": "每小時 17 分更新；這裡只檢查，不重跑"})

    # 手動項目：只列日期供參考，不算成功或失敗
    man = safe(lambda: load("data/rates-manual.json")) or {}
    add("fedwatch", "貨幣成本", "FedWatch", safe(lambda: man["fedwatch"]["weeks"][0]["label"]), None, "manual")
    cds = safe(lambda: load("data/cds.json")) or {}
    add("cds", "股債信用疊圖", "CDS", safe(lambda: cds["csp"]["dates"][-1]), None, "manual")
    add("pe_fwd", "股債信用疊圖", "板塊 Forward P/E", safe(lambda: ps["forward"]["asof"]), None, "manual")
    return items


def gh(method, path, **kw):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "verify"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return requests.request(method, f"https://api.github.com/repos/{REPO}{path}", headers=h, timeout=30, **kw)


def runs_today(wf):
    """今天（台灣日期）這個工作的執行紀錄，新→舊。"""
    since = NOW_TPE.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = gh("GET", f"/actions/workflows/{wf}/runs", params={"created": f">={since}", "per_page": 20})
    r.raise_for_status()
    return [{"id": x["id"], "status": x["status"], "conclusion": x["conclusion"], "event": x["event"],
             "at": datetime.strptime(x["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(TPE).strftime("%H:%M"),
             "url": x["html_url"]} for x in r.json()["workflow_runs"]]


def main():
    us, tw, note = reference()
    items = build_items(us, tw)
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    reruns = prev.get("reruns", {}) if prev.get("date") == TODAY else {}
    runs, actions = {}, []
    for wf in WF:
        try:
            runs[wf] = runs_today(wf)
        except Exception as e:
            runs[wf] = []
            note.append(f"讀不到 {wf} 的執行紀錄（{type(e).__name__}）")
    for wf, inputs in WF.items():
        stale = [i for i in items if i["wf"] == wf and i["ok"] is False]
        if not stale:
            continue
        busy = any(r["status"] != "completed" for r in runs[wf])
        done = any(r["status"] == "completed" for r in runs[wf])
        late = (NOW_TPE.hour, NOW_TPE.minute) >= MISSED_AFTER
        if busy:
            state = "running"          # 正在跑，跑完會再驗收一次
        elif reruns.get(wf, 0) >= MAX_RERUN:
            state = "failed"           # 已重跑過仍沒更新
        elif done or late:
            state = "rerun"
            if not DRY:
                r = gh("POST", f"/actions/workflows/{wf}/dispatches", json={"ref": "main", "inputs": inputs})
                if r.status_code == 204:
                    reruns[wf] = reruns.get(wf, 0) + 1
                else:
                    state = "failed"
                    note.append(f"重跑 {wf} 失敗：HTTP {r.status_code}")
        else:
            state = "waiting"          # 今天還沒到該跑的時間
        actions.append({"wf": wf, "state": state, "items": [i["key"] for i in stale]})
        for i in stale:
            i["state"] = state
    checked = [i for i in items if i["ok"] is not None]
    if all(i["ok"] for i in checked):
        overall = "ok"
    elif any(a["state"] in ("rerun", "running", "waiting") for a in actions):
        overall = "retrying"
    else:
        overall = "failed"
    status = {"date": TODAY, "checked": NOW_TPE.strftime("%Y-%m-%d %H:%M"), "state": overall,
              "ref": {"us": us[-1], "us_prev": us[-2], "tw": tw[-1]}, "items": items, "actions": actions,
              "reruns": reruns, "runs": runs, "notes": note}
    mark = {True: "OK  ", False: "舊  ", None: "－  "}
    print(f"驗收 {status['checked']}（台灣時間）整體：{overall}｜美股交易日 {us[-1]}｜台股交易日 {tw[-1]}")
    for i in items:
        print(f"  {mark[i['ok']]}{i['page']}／{i['name']}：最新 {i['latest']}｜應到 {i['need']}" + (f"｜{i['state']}" if i.get("state") else "") + (f"｜{i['note']}" if i["note"] else ""))
    for a in actions:
        print("  處理：", a)
    for n in note:
        print("  註：", n)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("rerun=" + ("true" if any(x["state"] in ("rerun", "running") for x in actions) else "false") + "\n")
    if not DRY:
        OUT.write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"### 驗收 {status['checked']}：{overall}\n\n| 頁面 | 項目 | 最新 | 應到 | 結果 |\n|---|---|---|---|---|\n")
            for i in items:
                f.write(f"| {i['page']} | {i['name']} | {i['latest']} | {i['need'] or '－'} | {mark[i['ok']].strip()} {i.get('state', '')} |\n")


if __name__ == "__main__":
    main()
