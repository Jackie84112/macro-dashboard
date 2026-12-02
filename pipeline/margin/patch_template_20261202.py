# 2026-12-02：IBKR 11 月(12/1 公佈)$91.8B、MoM -14% → 取代指數回歸，換算 FINRA 11 月暫估
import io, json
mom_ib = 91.8/106.8-1
mom = 0.10 + 0.49*mom_ib*100            # %
oct_, ly = 1448360, 1214321
f = lambda m: (oct_*(1+m/100)/ly-1)*100
yoy, lo, hi = f(mom), f(mom-3.3), f(mom+3.3)
print(round(mom_ib*100,2), round(mom,2), round(yoy,1), round(lo,1), round(hi,1), round(f(0),1))
p='template.html'; s=io.open(p,encoding='utf-8').read()
def rep(old,new):
    global s
    assert s.count(old)==1, old[:50]; s=s.replace(old,new)
rep('<td>12/1 公佈</td><td class="neg">−4.3%（指數回歸）</td><td>12 月下旬公佈</td><td>14.2%</td>',
    f'<td class="neg">−14%</td><td>{mom:+.1f}%</td><td>12 月下旬公佈</td><td>{yoy:.1f}%</td>'.replace('+-','−').replace('-','−'))
i=s.index('<p class="note lead" style="margin-top:2px">[註4]'); j=s.index('</p>',i)+4
s=s[:i]+f'''<p class="note lead" style="margin-top:2px">[註4]：IBKR 11 月（12/1 公佈）融資餘額 $91.8B，較 10 月 $106.8B 減 14%（≥3% 強訊號，歷史上 FINRA 同月同向約 93%）。量級參考 FINRA MoM ≈ 0.10 + 0.49 × (−14.0%) ≈ {mom:.1f}%（誤差 ±3.3pp），YoY = 10 月總額 $1,448,360M × (1 {mom:+.1f}%) ÷ 去年 11 月 $1,214,321M − 1 ≈ {yoy:.1f}%（區間 {lo:.1f}%–{hi:.1f}%）。取代 11/20 的指數回歸暫估 14.2%（兩法相差不大、方向一致）。IBKR 11 月減少 14% 是 2026/7（−7%）以來最大單月降幅，SOX 11 月至今約 −12%，屬去槓桿延續；FINRA 11 月實際值 12 月下旬公佈後對帳。</p>'''+s[j:]
io.open(p,'w',encoding='utf-8').write(s)
n=json.load(io.open('nowcast.json',encoding='utf-8'))
n=[x for x in n if x['month']!='2026-11']
n.append({"month":"2026-11","yoy":round(yoy,1),"lo":round(lo,1),"hi":round(hi,1),"mom":round(mom,1),
 "label":f"IBKR 11月暫估 {yoy:.1f}%",
 "note":f"IBKR 12/1 公佈 11 月融資 $91.8B、MoM −14%（106.8→91.8）→ FINRA MoM 量級 ≈ 0.10+0.49×(−14.04) = {mom:.2f}% → 1,448,360×(1{mom:+.2f}%)÷1,214,321−1 ≈ {yoy:.1f}%（{lo:.1f}–{hi:.1f}%）；取代 11/20 指數回歸暫估 14.2%"})
io.open('nowcast.json','w',encoding='utf-8').write(json.dumps(n,ensure_ascii=False,indent=2))
