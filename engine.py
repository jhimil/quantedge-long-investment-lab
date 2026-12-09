"""Deterministic educational screening and portfolio calculations. No network calls."""
from dataclasses import dataclass, field
import numpy as np
import pandas as pd

VALUE = {'enterprise_yield':'Enterprise yield','fcf_yield':'Free cash flow yield','earnings_yield':'Earnings yield','gross_profit_yield':'Gross profit yield','BM':'Book-to-market','normalized_enterprise_yield':'Normalized enterprise yield'}
DEFAULT_WEIGHTS = dict(zip(VALUE,[40,25,10,10,15,0]))
F_SIGNALS={'F_ROA':'Positive return on assets','F_CFO':'Positive operating cash flow','F_DROA':'Improving ROA','F_ACCRUAL':'Cash flow exceeds earnings','F_DLEV':'Lower leverage','F_DLIQ':'Improving liquidity','F_EQ':'No net equity issuance','F_DGM':'Improving gross margin','F_DAT':'Improving asset turnover'}
HIST_STRATEGIES={
 'High GPA':{'GPA':1}, 'Low STA':{'STA':-1}, 'High GPA + low STA':{'GPA':1,'STA':-1},
 'Earnings yield':{'earnings_yield':1}, 'Book-to-market':{'BM':1},
 'Equity value composite':{'earnings_yield':1,'BM':1},
 'Equity value + quality':{'earnings_yield':1,'BM':1,'GPA':1,'STA':-1},
 'Enterprise yield (limited coverage)':{'enterprise_yield_proxy':1},
 'Free cash flow yield (limited coverage)':{'fcf_yield':1},
 'F-score (limited coverage)':{'F_SCORE':1},
 'Gross profit yield (limited coverage)':{'gross_profit_yield':1},
 'Normalized enterprise yield (limited coverage)':{'normalized_enterprise_yield_proxy':1},
}
PCT_METRICS=set(VALUE)|{'GPA','STA','SNOA_proxy','share_count_change','short_interest_pct','margin_mean','margin_std','ROA_mean','enterprise_yield_proxy','normalized_enterprise_yield_proxy','stock_return','benchmark_return'}

def pct_rank(s, higher=True):
    return s.rank(method='average',pct=True,ascending=higher)*100

def add_franchise(current, annual):
    a=annual.sort_values('fiscal_period_end').groupby('ticker').tail(3)
    g=a.groupby('ticker').agg(margin_mean=('Gross_Margin','mean'),margin_std=('Gross_Margin','std'),ROA_mean=('ROA','mean'),margin_n=('Gross_Margin','count'),roa_n=('ROA','count'))
    g.loc[g.margin_n<3,['margin_mean','margin_std']]=np.nan
    g.loc[g.roa_n<3,'ROA_mean']=np.nan
    return current.merge(g,left_on='ticker',right_index=True,how='left')

@dataclass
class Settings:
    sectors: tuple=()
    cap_min: float=300e6
    max_age: int=550
    safety_remove: int=10
    value_keep: int=25
    f_min: int=6
    top_n: int=20
    min_confirmation: int=0
    include_franchise: bool=False
    weights: dict=field(default_factory=lambda:DEFAULT_WEIGHTS.copy())
    final_weights: tuple=(60,30,10)
    sector_relative: bool=False
    require_positive_ebit: bool=True
    exclude_proxies: bool=False


def cleaned_current(df):
    d=df.copy().replace([np.inf,-np.inf],np.nan)
    d.loc[d.BM<=0,'BM']=np.nan
    d.loc[d.TEV<=0,[c for c in VALUE if c not in ('BM','earnings_yield')]]=np.nan
    d.loc[d.market_cap<=0,['earnings_yield','BM']]=np.nan
    return d

def rank(d,col,higher=True,sector=False):
    if sector:
        r=d.groupby('sector',dropna=False)[col].transform(lambda s:pct_rank(s,higher) if s.count()>=5 else s*float('nan'))
        return r.fillna(pct_rank(d[col],higher))
    return pct_rank(d[col],higher)

def weighted_ranks(d,weights,sector=False):
    active={k:v for k,v in weights.items() if v>0}
    if not active: return pd.Series(np.nan,index=d.index,dtype=float)
    return sum(rank(d,k,True,sector)*v for k,v in active.items())/sum(active.values())

def screen(raw,s):
    d=cleaned_current(raw).set_index('ticker',drop=False)
    for c in ['safety_score','value_score','quality_score','confirmation_score','long_score']:d[c]=np.nan
    stage={}; stage['Universe']=d.index.tolist()
    m=(d.market_cap>=s.cap_min)&(d.statement_age_days<=s.max_age)
    if s.sectors: m &= d.sector.isin(s.sectors)
    if s.exclude_proxies: m &= ~d.revenue_source.str.contains('operating revenue proxy',case=False,na=False)
    base=d.loc[m].copy(); stage['Eligible']=base.index.tolist()
    safe=base.dropna(subset=['STA','SNOA_proxy']).copy()
    safe['safety_score']=(rank(safe,'STA',False,s.sector_relative)+rank(safe,'SNOA_proxy',False,s.sector_relative))/2
    d.loc[safe.index,'safety_score']=safe.safety_score
    safe=safe[safe.safety_score>s.safety_remove]; stage['Safety']=safe.index.tolist()
    active=[k for k,v in s.weights.items() if v>0]
    v=safe.dropna(subset=active).copy() if active else safe.iloc[:0].copy()
    if s.require_positive_ebit: v=v[v.ebit>0]
    v['value_score']=weighted_ranks(v,s.weights,s.sector_relative)
    d.loc[v.index,'value_score']=v.value_score
    v=v.sort_values(['value_score','market_cap'],ascending=False,kind='stable').head(int(np.ceil(len(v)*s.value_keep/100)))
    stage['Value']=v.index.tolist()
    q=v.dropna(subset=['GPA','F_SCORE']).copy(); q=q[q.F_SCORE>=s.f_min]
    qweights={'GPA':50,'F_SCORE':50}
    if s.include_franchise:
        qweights={'GPA':35,'F_SCORE':35,'margin_mean':10,'ROA_mean':10,'margin_std':10}; q=q.dropna(subset=list(qweights))
        q['quality_score']=(sum(rank(q,k,k!='margin_std',s.sector_relative)*w for k,w in qweights.items())/sum(qweights.values()))
    else:q['quality_score']=weighted_ranks(q,qweights,s.sector_relative)
    d.loc[q.index,'quality_score']=q.quality_score; stage['Quality']=q.index.tolist()
    # Confirmation ranks reference all eligible companies, missing never treated as zero.
    cbase=base.dropna(subset=['share_count_change','short_interest_pct']).copy()
    conf=(rank(cbase,'share_count_change',False,s.sector_relative)+rank(cbase,'short_interest_pct',False,s.sector_relative))/2
    d.loc[conf.index,'confirmation_score']=conf
    q['confirmation_score']=conf.reindex(q.index)
    fw=np.asarray(s.final_weights,dtype=float); fw=fw/fw.sum() if fw.sum()>0 else np.array([.6,.3,.1])
    if fw[2]>0 or s.min_confirmation>0:q=q.dropna(subset=['confirmation_score'])
    if s.min_confirmation>0:q=q[q.confirmation_score>=s.min_confirmation]
    stage['Confirmation']=q.index.tolist()
    q['long_score']=q.quality_score*fw[0]+q.value_score*fw[1]+(q.confirmation_score.fillna(0)*fw[2])
    q=q.sort_values(['long_score','market_cap'],ascending=False,kind='stable');d.loc[q.index,'long_score']=q.long_score
    picks=q.head(s.top_n);stage['Selected']=picks.index.tolist()
    d['first_exit']='Selected'
    labels=['Universe','Eligible','Safety','Value','Quality','Confirmation','Selected']
    for prev,nxt in zip(labels,labels[1:]):d.loc[list(set(stage[prev])-set(stage[nxt])),'first_exit']='Final cutoff' if nxt=='Selected' else nxt
    d['exit_reason']='Passes all filters and final cutoff'
    for t in d.index:
        r=d.loc[t]; e=r.first_exit
        if e=='Eligible':
            reason=[]
            if not r.market_cap>=s.cap_min:reason.append('Market cap below minimum or unavailable')
            if not r.statement_age_days<=s.max_age:reason.append('Statement too old or unavailable')
            if s.sectors and r.sector not in s.sectors:reason.append('Sector not selected')
            if s.exclude_proxies and 'operating revenue proxy' in str(r.revenue_source).lower():reason.append('Operating revenue proxy excluded')
            d.at[t,'exit_reason']='; '.join(reason) or 'Eligibility rule not met'
        elif e=='Safety':d.at[t,'exit_reason']='Missing STA or SNOA proxy' if pd.isna(r.safety_score) else 'Accrual safety percentile below cutoff'
        elif e=='Value':
            missing=[k for k in active if pd.isna(r[k])]
            d.at[t,'exit_reason']='No active valuation weight' if not active else ('Missing/invalid: '+', '.join(missing) if missing else ('Nonpositive or unavailable EBIT' if s.require_positive_ebit and not r.ebit>0 else 'Outside chosen cheapest tranche'))
        elif e=='Quality':
            missing=[k for k in qweights if pd.isna(r[k])]
            d.at[t,'exit_reason']='Missing/invalid: '+', '.join(missing) if missing else 'F-score below minimum'
        elif e=='Confirmation':d.at[t,'exit_reason']='Missing share change or short interest' if pd.isna(r.confirmation_score) else 'Market confirmation score below cutoff'
        elif e=='Final cutoff':d.at[t,'exit_reason']='Qualified, but below requested final rank cutoff'
    return d.reset_index(drop=True),q.reset_index(drop=True),picks.reset_index(drop=True),stage


def historical_rank(panel,year,strategy,top_n=20,cap_floor=300e6,common_cols=None):
    """Rank only pre-formation data. No return or anomaly field influences selection."""
    rules=HIST_STRATEGIES[strategy]; d=panel[panel.formation_year.eq(year)].copy()
    d=d[(pd.to_datetime(d.available_date)<pd.to_datetime(d.formation_date)) & (pd.to_datetime(d.filed_date)<pd.to_datetime(d.formation_date)) & (d.statement_age_days<=550)]
    if cap_floor>0:d=d[d.market_cap>=cap_floor]
    d.loc[d.BM<=0,'BM']=np.nan
    d.loc[d.TEV<=0,['enterprise_yield_proxy','fcf_yield','gross_profit_yield','normalized_enterprise_yield_proxy']]=np.nan
    cols=list(dict.fromkeys(list(rules)+list(common_cols or [])))
    d=d.dropna(subset=cols)
    d['score']=sum(pct_rank(d[c],w>0)*abs(w) for c,w in rules.items())/sum(abs(w) for w in rules.values())
    d=d.sort_values(['score','ticker'],ascending=[False,True],kind='stable')
    return d.head(top_n).copy(),len(d)


def buyhold_path(prices,benchmark,tickers,weights,start,end,strict=True):
    """Start/end are market dates. Exact endpoints required; interior gaps may be carried up to 3 sessions."""
    idx=benchmark.loc[pd.Timestamp(start):pd.Timestamp(end)].dropna().index
    if len(idx)<2: raise ValueError('Insufficient benchmark dates.')
    if strict and (idx[0]!=pd.Timestamp(start) or idx[-1]!=pd.Timestamp(end)):raise ValueError('Benchmark endpoint missing.')
    if any(t not in prices.columns for t in tickers):raise ValueError('A selected ticker has no price history.')
    p=prices.reindex(idx)[list(tickers)]
    if p.iloc[[0,-1]].isna().any().any():raise ValueError('A selected holding lacks an exact entry or exit price.')
    p=p.ffill(limit=3)
    if p.isna().any().any():raise ValueError('A selected holding has an interior price gap longer than three market sessions.')
    w=np.array(weights,dtype=float)
    if (w<0).any() or not np.isclose(w.sum(),1):raise ValueError('Weights must be nonnegative and sum to one.')
    rel=p/p.iloc[0]; b=benchmark.reindex(idx); return pd.DataFrame({'Strategy':rel@w,'Benchmark':b/b.iloc[0]}),rel


def backtest(panel,prices,benchmark,strategy,years,top_n=20,cap_floor=300e6,cost_bps=0,common_cols=None,min_sample=30):
    """Annual equal-weight buy-and-hold; no replacement of missing-return selections.
    Rebalance at first July close. No return on June-to-July close gap, for both legs.
    Cost is charged on full strategy allocation annually (conservative, not actual turnover).
    """
    paths=[]; picks=[]; logs=[]; sv=bv=1.; contiguous=True
    for y in years:
        sel,n=historical_rank(panel,y,strategy,top_n,cap_floor,common_cols)
        sel['eligible_count']=n; picks.append(sel)
        log={'year':y,'eligible':n,'selected':len(sel),'flagged':int(sel.price_anomaly_review.sum()),'return':np.nan,'benchmark':np.nan,'status':'OK'}
        if n<max(min_sample,top_n):log['status']='Insufficient pre-formation sample'
        elif sel.stock_return.isna().any():log['status']='Selected holding missing return; no substitution'
        elif sel.entry_date.nunique()!=1 or sel.exit_date.nunique()!=1:log['status']='Inconsistent holding dates'
        else:
            try:
                path,_=buyhold_path(prices,benchmark,sel.ticker.tolist(),np.repeat(1/len(sel),len(sel)),sel.entry_date.iloc[0],sel.exit_date.iloc[0])
                if not np.isclose(path.Strategy.iloc[-1]-1,sel.stock_return.mean(),atol=1e-7):raise ValueError('Endpoint audit mismatch')
                if not np.isclose(path.Benchmark.iloc[-1]-1,sel.benchmark_return.iloc[0],atol=1e-7):raise ValueError('Benchmark endpoint audit mismatch')
                path.Strategy*=1-cost_bps/10000
                log.update({'return':path.Strategy.iloc[-1]-1,'benchmark':path.Benchmark.iloc[-1]-1})
                if contiguous:
                    path.Strategy*=sv;path.Benchmark*=bv
                    if not paths:
                        # pre-cost baseline on formation session's preceding day, no return assumed
                        paths.append(pd.DataFrame({'Strategy':[1.],'Benchmark':[1.]},index=[path.index[0]-pd.Timedelta(days=1)]))
                    paths.append(path);sv=path.Strategy.iloc[-1];bv=path.Benchmark.iloc[-1]
            except ValueError as e:log['status']=str(e)
        if log['status']!='OK':contiguous=False
        logs.append(log)
    logs=pd.DataFrame(logs);holdings=pd.concat(picks,ignore_index=True) if picks else pd.DataFrame()
    # Full-period compounded result is deliberately unavailable if any requested year fails.
    wealth=pd.concat(paths) if paths and contiguous else pd.DataFrame(columns=['Strategy','Benchmark'])
    return wealth,logs,holdings


def monthly_returns(wealth):
    if wealth.empty:return wealth.copy()
    # First observed value is initial capital; monthly endpoints capture first partial month too.
    m=wealth.resample('ME').last().dropna(); r=m.pct_change().dropna()
    if len(m) and wealth.index[0].to_period('M')==m.index[0].to_period('M') and not np.allclose(m.iloc[0],wealth.iloc[0]):
        first=(m.iloc[0]/wealth.iloc[0]-1).to_frame().T;first.index=[m.index[0]];r=pd.concat([first,r])
    return r


def stats(wealth,rf=.03,mar=.05):
    if wealth.empty or len(wealth)<2:return pd.DataFrame()
    r=monthly_returns(wealth); years=(wealth.index[-1]-wealth.index[0]).days/365.25
    rows={}; rm=(1+rf)**(1/12)-1; target=(1+mar)**(1/12)-1
    for c in wealth.columns:
        s=wealth[c];m=r[c].dropna(); vol=m.std(ddof=1)*np.sqrt(12) if len(m)>=12 else np.nan
        downside=np.sqrt(np.mean(np.minimum(m-target,0)**2))*np.sqrt(12) if len(m)>=12 else np.nan
        sharpe=(m.mean()-rm)*12/vol if vol>0 else np.nan
        sortino=(m.mean()-target)*12/downside if downside>0 else np.nan
        alpha=beta=r2=np.nan
        if len(m)>=24 and 'Benchmark' in r:
            x=r.Benchmark-rm;y=m-rm
            if x.var()>0:
                beta=x.cov(y)/x.var();alpha=(y.mean()-beta*x.mean())*12;r2=x.corr(y)**2
        rows[c]={'Total return':s.iloc[-1]/s.iloc[0]-1,'CAGR':(s.iloc[-1]/s.iloc[0])**(1/years)-1 if years>0 else np.nan,'Volatility':vol,'Downside deviation':downside,'Sharpe':sharpe,'Sortino':sortino,'Max drawdown':(s/s.cummax()-1).min(),'Best month':m.max(),'Worst month':m.min(),'Profitable months':(m>0).mean() if len(m) else np.nan,'CAPM alpha':alpha,'Beta':beta,'R²':r2,'Months':len(m)}
    return pd.DataFrame(rows).T


def rolling(wealth,months):
    m=wealth.resample('ME').last().dropna()
    return ((m/m.shift(months))**(12/months)-1).dropna()


def sensitivity(raw,s,base_picks):
    from dataclasses import replace
    rows=[]; b=set(base_picks.ticker)
    for keep in sorted(set([max(5,s.value_keep-10),s.value_keep,min(100,s.value_keep+10)])):
        for f in sorted(set([max(0,s.f_min-1),s.f_min,min(9,s.f_min+1)])):
            _,_,p,_=screen(raw,replace(s,value_keep=keep,f_min=f)); pset=set(p.ticker)
            rows.append({'Value cutoff (%)':keep,'Minimum F-score':f,'Overlap (%)':100*len(b&pset)/len(b|pset) if b|pset else np.nan,'Selected':len(p)})
    return pd.DataFrame(rows)
