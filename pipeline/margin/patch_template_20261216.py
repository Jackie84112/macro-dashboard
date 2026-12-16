# 2026-12-16：FINRA 11 月實際值對帳、12 月指數回歸暫估、12/9 FOMC 升息
import io, json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
d=json.load(io.open('data.json',encoding='utf-8')); ix={m:i for i,m in enumerate(d['months'])}
g=lambda k,m:d[k][ix[m]]
nov,oct_,ly11,ly12=g('mar','2026-11'),g('mar','2026-10'),g('mar','2025-11'),g('mar','2025-12')
mom11=(nov/oct_-1)*100; yoy11=(nov/ly11-1)*100
chg=lambda k:(g(k,'2026-12')/g(k,'2026-11')-1)*100
spx,sox=chg('spx'),chg('sox')
mom=0.032+0.426*spx+0.170*sox
f=lambda m:(nov*(1+m/100)/ly12-1)*100
yoy,lo,hi,flat=f(mom),f(mom-3.0),f(mom+3.0),f(0)
back=((1+yoy11/100)*ly12/nov-1)*100
day=json.load(open('yahoo_raw.json'))['_fetched']; md=f"{int(day[5:7])}/{int(day[8:])}"
s1=lambda v:f"{v:+.1f}%".replace('-','−')
print(mom11,yoy11,spx,sox,mom,yoy,lo,hi,flat,back,md)
p='template.html'; s=io.open(p,encoding='utf-8',newline='').read()
def rep(old,new):
    global s
    assert s.count(old)==1,(s.count(old),old[:60]); s=s.replace(old,new)
rep('<tr class="act"><td><b>11 月</b></td><td class="neg">−14%</td><td>−6.8%</td><td>12 月下旬公佈</td><td>11.2%</td><td>—</td><td>—</td></tr>',
 f'<tr><td>11 月</td><td class="neg">−14%</td><td>−6.8%</td><td class="neg">{s1(mom11)}</td><td>11.2%</td><td>{yoy11:.1f}%</td><td>−0.9pp</td></tr>\n'
 f'      <tr class="act"><td><b>12 月</b></td><td>1 月初公佈</td><td class="neg">{s1(mom)}（指數回歸）</td><td>1 月下旬公佈</td><td>{yoy:.1f}%</td><td>—</td><td>—</td></tr>')
def note(n,txt):
    global s
    i=s.index(f'[註{n}]：',s.index('id="t-dir"')); j=s.index('</p>',i); s=s[:i]+f'[註{n}]：'+txt+s[j:]
note(2,f'12 月 YoY = {flat:.1f}% + {nov/ly12:.3f} × FINRA 12 月 MoM；去年 12 月總額為 ${ly12:,}M，MoM 持平時 YoY 為 {flat:.1f}%，要維持 11 月的 {yoy11:.1f}% 需 MoM {s1(back)}。')
note(4,f'11 月 IBKR −14%（≥3% 強訊號），實際 FINRA 11 月總額 ${nov:,}M、MoM {s1(mom11)}，方向一致，與暫估 −6.8% 差 {abs(mom11+6.78):.1f}pp；YoY 實際 {yoy11:.1f}%，落在暫估區間內（7.2–15.1%）。</p>\n'
 f'    <p class="note lead" style="margin-top:2px">[註5]：IBKR 12 月數據 1 月初才公佈，先以指數回歸暫估：FINRA MoM ≈ 0.03 + 0.43 × S&amp;P 500 + 0.17 × SOX（誤差 ±3.0pp），代入 12 月至 {md} 的 S&amp;P 500 {s1(spx)}、SOX {s1(sox)}，得 MoM {s1(mom)}、YoY {yoy:.1f}%（區間 {lo:.1f}%–{hi:.1f}%）；月中值會隨指數變動。')
rep('10/28 維持（10–2，2 票主張再升息）','10/28 維持（10–2，2 票主張再升息），12/9 再升息 1 碼至 4.00–4.25%（12–0）')
rep('取最新 2026/9。','取最新 2026/11。')
rep('紅色虛線段 = 暫估路徑（IBKR 換算）','紅色虛線段 = 暫估路徑（IBKR 換算，12 月為指數回歸）')
io.open(p,'w',encoding='utf-8',newline='').write(s)
n=[x for x in json.load(io.open('nowcast.json',encoding='utf-8')) if x['month']!='2026-12']
n.append({"month":"2026-12","yoy":round(yoy,1),"lo":round(lo,1),"hi":round(hi,1),"mom":round(mom,1),"src":"指數回歸暫估",
 "label":f"指數回歸 12月暫估 {yoy:.1f}%",
 "note":f"IBKR 12 月 1 月初才公佈；FINRA MoM ≈ 0.032+0.426×SPX+0.170×SOX（樣本外 ±3.0pp），代入至 {md} SPX {spx:.1f}%、SOX {sox:.1f}% → MoM {mom:.1f}% → {nov:,}×(1{mom:+.1f}%)÷{ly12:,}−1 ≈ {yoy:.1f}%（{lo:.1f}–{hi:.1f}%）"})
io.open('nowcast.json','w',encoding='utf-8').write(json.dumps(n,ensure_ascii=False,indent=2))
io.open('fed.json','w',encoding='utf-8').write(json.dumps({"date":"2026-12-09","action":"升息","text":"升息 1 碼至 4.00–4.25%（12–0）"},ensure_ascii=False))
