"""Re-run independent checks after unpacking: python validate.py."""
import pandas as pd, numpy as np
from dataclasses import replace
from pathlib import Path
import engine as e
D=Path(__file__).parent/'data'
raw=pd.read_csv(D/'universe_current.csv');annual=pd.read_csv(D/'fundamentals_annual.csv');h=pd.read_csv(D/'sec_historical_formation_panel.csv.gz')
p=pd.read_csv(D/'prices_daily.csv.gz',parse_dates=['date']).pivot(index='date',columns='ticker',values='adjusted_close');b=pd.read_csv(D/'benchmark_daily.csv',parse_dates=['date']).set_index('date').adjusted_close
assert len(raw)==1000 and raw.ticker.is_unique and not set(raw.ticker)&{'SFM','ONDS'}
assert not h.duplicated(['ticker','formation_year']).any()
assert (pd.to_datetime(h.available_date)<pd.to_datetime(h.formation_date)).all()
assert (pd.to_datetime(h.filed_date)<pd.to_datetime(h.formation_date)).all()
r=e.add_franchise(raw,annual);s=e.Settings();d,q,picks,stage=e.screen(r,s)
assert len(picks)==20 and (picks.F_SCORE>=6).all() and (picks.ebit>0).all()
assert all(set(stage[n]).issubset(stage[prev]) for prev,n in zip(list(stage),list(stage)[1:]))
assert set(d[d.first_exit=='Selected'].ticker)==set(picks.ticker)
assert (d[d.first_exit=='Final cutoff'].exit_reason=='Qualified, but below requested final rank cutoff').all()
print('Default funnel:',{k:len(v) for k,v in stage.items()})
for ss in [replace(s,weights={k:0 for k in e.VALUE}),replace(s,sectors=('not a real sector',)),replace(s,sector_relative=True,include_franchise=True),replace(s,final_weights=(0,0,0))]:
    dd,qq,pp,st=e.screen(r,ss);assert len(pp)<=ss.top_n
assert e.pct_rank(pd.Series([1,2,3]),False).tolist()==[100,200/3,100/3] or np.allclose(e.pct_rank(pd.Series([1,2,3]),False),[100,200/3,100/3])
# Ensure future return values and flags cannot alter historical rankings.
mut=h.copy();mut['stock_return']=np.nan;mut['price_anomaly_review']=~mut.price_anomaly_review
for name in e.HIST_STRATEGIES:
    a,_=e.historical_rank(h,2025,name);c,_=e.historical_rank(mut,2025,name);assert a.ticker.tolist()==c.ticker.tolist()
for name in list(e.HIST_STRATEGIES)[:7]:
    w,l,sel=e.backtest(h,p,b,name,range(2018,2026),cost_bps=25);assert l.status.eq('OK').all() and not w.empty
    assert np.isclose(w.Strategy.iloc[-1],np.prod(1+l['return']))
    assert np.isclose(w.Benchmark.iloc[-1],np.prod(1+l['benchmark']))
    assert np.allclose(l['return'].to_numpy(),(1+sel.groupby('formation_year').stock_return.mean().to_numpy())*.9975-1)
    assert len(e.rolling(w,60))>0 and e.rolling(w,120).empty
    print(name, '8 years, selected flag count:',l.flagged.sum())
w,l,sel=e.backtest(h,p,b,'F-score (limited coverage)',range(2018,2026));assert w.empty and not l.status.eq('OK').all()
# Missing selected endpoint invalidates period instead of changing selected holdings.
base,_=e.historical_rank(h,2025,'High GPA');broken=h.copy();broken.loc[(broken.formation_year==2025)&(broken.ticker==base.ticker.iloc[0]),'stock_return']=np.nan
w,l,sel=e.backtest(broken,p,b,'High GPA',[2025]);assert w.empty and 'missing return' in l.status.iloc[0] and base.ticker.tolist()==sel.ticker.tolist()
print('PASS: universe, dates, screen edges, outcome-independent selection, endpoints, annual cost, compounding, rolling windows, incomplete-period handling.')
