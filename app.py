from pathlib import Path
from dataclasses import replace
import json
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import engine as en

st.set_page_config(page_title='QuantEdge | Long Investment Lab',page_icon='📈',layout='wide',initial_sidebar_state='expanded')
ROOT=Path(__file__).resolve().parent/'data'
GREEN='#087F68'; BLUE='#5279B9'; ORANGE='#BD752C'; INK='#16384A'; RED='#B84949'; PALETTE=[GREEN,BLUE,'#8B71BA',ORANGE,'#638DA0','#5CA59B','#B75B77']
st.markdown('''<style>
.block-container{max-width:1450px;padding-top:2rem;padding-bottom:3rem} 
[data-testid="stSidebar"]{border-right:1px solid #dce5e5} 
[data-testid="stMetric"]{border:1px solid rgba(125,155,155,.24);border-radius:12px;padding:14px 16px;background:rgba(115,150,150,.055)}
[data-testid="stMetricLabel"]{font-size:.85rem} .qe-hero{border-radius:16px;padding:26px 30px;background:linear-gradient(120deg,#102b3c,#145e55);color:#fff;margin-bottom:18px} .qe-hero h1{color:#fff;font-size:2rem;margin:0 0 6px}.qe-hero p{color:#d6ede8;margin:4px 0;font-size:1rem}.qe-tag{font-size:.74rem;letter-spacing:2px;color:#9fddd0;font-weight:700} .qe-note{border-left:3px solid #087f68;padding:9px 15px;background:rgba(10,127,104,.07);border-radius:0 8px 8px 0;margin:8px 0} 
</style>''',unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def load_current():
    d=pd.read_csv(ROOT/'universe_current.csv');a=pd.read_csv(ROOT/'fundamentals_annual.csv')
    return en.add_franchise(d,a),a,pd.read_csv(ROOT/'metric_coverage.csv')
@st.cache_data(show_spinner='Loading historical financial data…')
def load_history():return pd.read_csv(ROOT/'sec_historical_formation_panel.csv.gz'),pd.read_csv(ROOT/'sec_historical_coverage.csv')
@st.cache_data(show_spinner='Loading historical adjusted prices…')
def load_prices():
    p=pd.read_csv(ROOT/'prices_daily.csv.gz',parse_dates=['date']);p=p.pivot(index='date',columns='ticker',values='adjusted_close').sort_index()
    b=pd.read_csv(ROOT/'benchmark_daily.csv',parse_dates=['date']).set_index('date').adjusted_close.sort_index()
    return p,b
@st.cache_data(show_spinner=False)
def calc_screen(d,s):return en.screen(d,s)
@st.cache_data(show_spinner='Testing historical portfolios…')
def calc_backtest(name,years,n,cap,cost,common=()):
    h,_=load_history();p,b=load_prices();return en.backtest(h,p,b,name,years,n,cap,cost,common)
@st.cache_data(show_spinner=False)
def calc_sensitivity(d,s,picks):return en.sensitivity(d,s,picks)

def hero(kicker,title,desc):
    st.markdown(f'<div class="qe-hero"><div class="qe-tag">QUANTEDGE / {kicker}</div><h1>{title}</h1><p>{desc}</p></div>',unsafe_allow_html=True)
def plot(fig,key=None,height=390):
    fig.update_layout(height=height,margin=dict(l=20,r=20,t=35,b=30),font=dict(family='Arial, sans-serif',size=13),legend=dict(orientation='h',yanchor='bottom',y=1.02,x=0),hoverlabel=dict(namelength=-1))
    st.plotly_chart(fig,use_container_width=True,key=key,config={'displaylogo':False,'responsive':True})
def fmt(x,pct=False,digits=2):return '—' if pd.isna(x) else (f'{x:.{digits}%}' if pct else f'{x:,.{digits}f}')
def money(x):
    if pd.isna(x):return '—'
    if abs(x)>=1e12:return f'${x/1e12:.2f}T'
    if abs(x)>=1e9:return f'${x/1e9:.2f}B'
    return f'${x/1e6:.1f}M'
def name(c):return {'GPA':'Gross profitability','STA':'Scaled accruals','SNOA_proxy':'Net operating assets proxy','F_SCORE':'Piotroski F-score','BM':'Book-to-market','share_count_change':'Share-count change','short_interest_pct':'Short % of shares outstanding','Altman_Z_original':'Altman Z (diagnostic)','enterprise_yield_proxy':'Operating income / TEV (proxy)','normalized_enterprise_yield_proxy':'3-year operating income / TEV (proxy)',**en.VALUE}.get(c,c)
def readable(df,cols):
    d=df[[c for c in cols if c in df]].copy()
    for c in d:
        if c in en.PCT_METRICS:d[c]=d[c].map(lambda x:fmt(x,True,1))
        elif c=='market_cap':d[c]=d[c].map(money)
        elif c in ['long_score','quality_score','value_score','safety_score','confirmation_score','score']:d[c]=d[c].round(1)
    return d.rename(columns={c:name(c) for c in d.columns}).rename(columns={'ticker':'Ticker','company_name':'Company','sector':'Sector','long_score':'Long score','quality_score':'Quality score','value_score':'Value score','safety_score':'Safety score','confirmation_score':'Signals score','first_exit':'First exclusion stage','score':'Rank score'})
def download_df(d,label,key):st.download_button(label,d.to_csv(index=False).encode(),f'quantedge_{key}.csv',mime='text/csv',key=key)
def show_stats(w,rf,mar=.05):
    t=en.stats(w,rf,mar)
    if t.empty:return
    pct=['Total return','CAGR','Volatility','Downside deviation','Max drawdown','Best month','Worst month','Profitable months','CAPM alpha']
    v=t.T.copy().astype(object)
    for i in v.index:
        v.loc[i]=[fmt(x,i in pct,0 if i=='Months' else 2) for x in v.loc[i]]
    st.dataframe(v,use_container_width=True)
    st.caption(f'Risk estimates use monthly returns (minimum 12); CAPM uses at least 24 months. Assumed annual risk-free rate {rf:.1%}; Sortino target {mar:.1%}. Alpha is annualized arithmetic regression intercept, not proof of skill. Drawdown uses the daily wealth path.')
def wealth_plot(w,amount,key):
    f=go.Figure()
    for i,c in enumerate(w):f.add_scatter(x=w.index,y=w[c]*amount,name=c,mode='lines',line=dict(color=PALETTE[i%len(PALETTE)],width=2.5),hovertemplate='%{x|%b %d, %Y}<br>$%{y:,.0f}<extra>%{fullData.name}</extra>')
    f.update_yaxes(tickprefix='$',title='Value of investment (USD)');f.update_xaxes(rangeslider_visible=True)
    plot(f,key,420)
def drawdown_plot(w,key):
    dd=w/w.cummax()-1;f=go.Figure()
    for i,c in enumerate(dd):f.add_scatter(x=dd.index,y=dd[c],name=c,mode='lines',line=dict(color=PALETTE[i%len(PALETTE)],width=1.8))
    f.update_yaxes(tickformat='.0%',title='Loss from previous peak');plot(f,key,300)
def heatmap(mat,key,lo=-1,hi=1,scale='RdBu_r',fmtstr='.2f'):
    txt=np.array([[format(v,fmtstr) if np.isfinite(v) else '—' for v in row] for row in mat.to_numpy()]);f=go.Figure(go.Heatmap(z=mat.to_numpy(),x=[str(c) for c in mat.columns],y=[str(i) for i in mat.index],zmin=lo,zmax=hi,colorscale=scale,text=txt,texttemplate='%{text}',hovertemplate='%{y} / %{x}: %{z:.2f}<extra></extra>'))
    f.update_yaxes(autorange='reversed');plot(f,key,340)

def app():
    raw,annual,cov=load_current(); sectorlist=sorted(raw.sector.dropna().unique());
    st.sidebar.markdown('## QuantEdge\n**Long Investment Lab**')
    st.sidebar.caption('ACCT 3343 • Financial Accounting Analysis')
    page=st.sidebar.radio('Navigate',['Market Overview','Screening Journey','Strategy Builder','Company Explorer','Portfolio Lab','Backtest Lab','Research & Methodology'],label_visibility='collapsed')
    simple=st.sidebar.toggle('Simple mode',value=True,help='Plain-language labels and explanations alongside financial measures.')
    st.sidebar.divider();st.sidebar.markdown('**Screening controls**')
    preset=st.sidebar.selectbox('Strategy preset',['Quantitative Value','Deep Value','Quality at a Fair Price','Cash Flow Focus','Custom'])
    presets={'Quantitative Value':(en.DEFAULT_WEIGHTS,(60,30,10),25,6),'Deep Value':(dict(zip(en.VALUE,[65,15,10,0,10,0])),(25,70,5),20,4),'Quality at a Fair Price':(dict(zip(en.VALUE,[40,20,20,0,10,10])),(75,20,5),50,7),'Cash Flow Focus':(dict(zip(en.VALUE,[25,60,5,0,10,0])),(45,45,10),30,5),'Custom':(en.DEFAULT_WEIGHTS,(60,30,10),25,6)}
    vw,fw,vkeep,fmin=presets[preset]
    sectors=st.sidebar.multiselect('Sectors (empty = all)',sectorlist,default=[])
    cap=st.sidebar.select_slider('Minimum market cap (USD)',options=[.3,.5,1.,2.,5.,10.,25.,50.],value=.3,format_func=lambda x:f'${x:g}B')
    with st.sidebar.expander('Advanced screening settings',expanded=page=='Strategy Builder'):
        maxage=st.slider('Maximum statement age (days)',365,730,550,5)
        safety=st.slider('Remove weakest accrual scores (percentile)',0,40,10,5)
        valuekeep=st.slider('Keep cheapest %',5,100,vkeep,5,key=f'keep_{preset}')
        f_min=st.slider('Minimum F-score',0,9,fmin,key=f'fmin_{preset}')
        top=st.slider('Number of final long candidates',5,50,20,5)
        minconf=st.slider('Minimum market confirmation score',0,80,0,5)
        sectorrelative=st.toggle('Rank relative to sector',False)
        franchise=st.toggle('Require 3-year franchise measures',False)
        positive=st.toggle('Require positive EBIT',True)
        no_proxy=st.toggle('Exclude operating-revenue proxies',False)
    with st.sidebar.expander('Valuation weights',expanded=page=='Strategy Builder'):
        weights={c:st.slider(label,0,100,int(vw[c]),5,key=f'weight_{preset}_{c}') for c,label in en.VALUE.items()}
        st.caption('Weights normalize automatically. A zero weight removes that ratio from the eligibility requirement.')
    with st.sidebar.expander('Final ranking weights',expanded=False):
        fw2=tuple(st.slider(n,0,100,int(v),5,key=f'final_{preset}_{i}') for i,(n,v) in enumerate(zip(['Quality','Value','Market signals'],fw)))
    if not sum(weights.values()):st.sidebar.warning('Set at least one valuation weight above zero.')
    if not sum(fw2):st.sidebar.warning('All final weights zero: using 60/30/10 fallback.')
    s=en.Settings(sectors=tuple(sectors),cap_min=cap*1e9,max_age=maxage,safety_remove=safety,value_keep=valuekeep,f_min=f_min,top_n=top,min_confirmation=minconf,include_franchise=franchise,weights=weights,final_weights=fw2,sector_relative=sectorrelative,require_positive_ebit=positive,exclude_proxies=no_proxy)
    scored,ranked,picks,stage=calc_screen(raw,s)
    st.sidebar.caption('Snapshot: 9 Dec 2026 • USD • educational research, not personalized investment advice.')
    # Shared labels and helpers
    pickcols=['ticker','company_name','sector','market_cap','long_score','GPA','F_SCORE','enterprise_yield','fcf_yield','BM','STA']
    def shortlist():
        if picks.empty:st.warning('No company survives these rules. Loosen the value cutoff, F-score, or sector filter.');return
        st.dataframe(readable(picks,pickcols),hide_index=True,use_container_width=True)
        download_df(picks,'Download selected candidates','current_picks')
    def funnel(key):
        labels=['Universe','Eligible','Safety','Value','Quality','Confirmation','Selected'];friendly=['All companies','Size & data checks','Cleaner accounts','Good price','Strong business','Market signals','Final picks']
        count=[len(stage[k]) for k in labels]
        f=go.Figure(go.Funnel(y=friendly if simple else labels,x=count,textinfo='value+percent initial',marker=dict(color=['#334E67','#477184','#4A8C89','#388D79','#23876D','#19775C','#11634C']),hovertemplate='%{y}<br>%{x} companies<br>%{percentInitial:.1%} of universe<extra></extra>'))
        plot(f,key,400)
    def risk_text(r):
        risks=[]
        if pd.isna(r.Altman_Z_original):risks.append('Altman Z unavailable')
        elif r.Altman_Z_original<1.81:risks.append('low manufacturing-model Altman Z; check applicability')
        if r.short_interest_pct>.10:risks.append('elevated short interest')
        if r.share_count_change>.05:risks.append('share dilution')
        if r.fcf_yield<0:risks.append('negative free cash flow yield')
        if r.statement_age_days>365:risks.append('annual statement more than one year old')
        if r.STA>0:risks.append('positive accruals')
        if not risks:risks.append('quantitative screens omit business-specific, macro and governance risks')
        return '; '.join(risks)
    if page=='Market Overview':
        hero('01 / DISCOVER','Find quality. Pay less. Test the strategy.','Explore 1,000 listed companies through a transparent, long-only quantitative investment process.')
        c=st.columns(4);c[0].metric('Companies in snapshot',f'{len(raw):,}');c[1].metric('Qualified before final cutoff',len(ranked));c[2].metric('Final long candidates',len(picks));c[3].metric('Median enterprise yield',fmt(picks.enterprise_yield.median(),True,1) if not picks.empty else '—')
        a,b=st.columns([1.05,1]);
        with a:
            st.subheader('The screening journey');funnel('overview_funnel')
        with b:
            st.subheader('Where are the opportunities?')
            if not picks.empty:
                ct=picks.sector.value_counts().rename_axis('Sector').reset_index(name='Count');f=px.bar(ct.sort_values('Count'),x='Count',y='Sector',orientation='h',color_discrete_sequence=[GREEN]);plot(f,'overview_sectors',400)
            else:st.info('No picks under current settings.')
        st.subheader('Top long research candidates');shortlist()
        if not picks.empty:
            st.subheader('Why these companies?')
            for i,r in picks.head(3).iterrows():
                with st.container(border=True):
                    x,y=st.columns([3,1]);x.markdown(f'**#{i+1} · {r.ticker} — {r.company_name}**');x.write(f'Gross profit / assets: {fmt(r.GPA,True,1)}; F-score: {fmt(r.F_SCORE,False,0)}/9; enterprise yield: {fmt(r.enterprise_yield,True,1)}. It survived the selected safety, value and quality screens.');x.caption('Risk: '+risk_text(r)+'.');y.metric('Long score',fmt(r.long_score,False,1))
        st.caption('Scores are relative rankings, not price targets or expected returns. A pass is not a guarantee of safety.')
    elif page=='Screening Journey':
        hero('02 / FILTER','Watch the universe narrow','Each step has a specific financial purpose. Inspect who was removed and why.')
        a,b=st.columns([1.2,1]);
        with a:funnel('journey')
        with b:
            st.markdown('### What each step checks')
            for text in ['Eligible — market cap, sector, and statement freshness.','Safety — remove incomplete accrual data and low composite STA/SNOA percentiles.','Value — positive EBIT if enabled; all weighted valuation inputs must exist; keep the cheapest tranche.','Quality — GPA, full F-score, and optional multi-year franchise indicators (margin, stability, ROA).','Confirmation — optional threshold and completeness if weighted.','Selected — final weighted rank and requested portfolio size.']:st.write(text)
        st.subheader('Inspect the filter decisions');opt=st.selectbox('Select stage',list(stage)[1:]);prev=list(stage)[list(stage).index(opt)-1];gone=set(stage[prev])-set(stage[opt]);show=st.radio('Display',['Removed here','Survived this stage'],horizontal=True);ids=gone if show=='Removed here' else set(stage[opt]);d=scored[scored.ticker.isin(ids)]
        st.metric('Companies in this view',len(d));st.dataframe(readable(d,pickcols+['safety_score','value_score','quality_score','confirmation_score','first_exit','exit_reason']),hide_index=True,use_container_width=True);download_df(d,'Download stage details','stage_details')
        st.subheader('Quality versus value')
        d=scored.dropna(subset=['value_score','quality_score']).copy();d['Selection']=np.where(d.ticker.isin(picks.ticker),'Selected','Not selected');d['Market cap ($B)']=d.market_cap/1e9
        if len(d):
            f=px.scatter(d,x='value_score',y='quality_score',size='Market cap ($B)',color='Selection',color_discrete_map={'Selected':GREEN,'Not selected':'#92A7B4'},hover_name='ticker',hover_data=['company_name','sector'],size_max=35,labels={'value_score':'Value percentile composite','quality_score':'Quality percentile composite'});plot(f,'quality_value',400)
        else:st.info('Not enough eligible companies for this plot.')
        st.caption('Quality scores are computed only for companies surviving the value and F-score screens; bubble size = market cap.')
    elif page=='Strategy Builder':
        hero('03 / EXPERIMENT','Build your investment rules','Adjust the left sidebar. The rankings, funnel and sensitivity map respond to your choices.')
        a,b=st.columns(2)
        with a:
            st.subheader('What drives your valuation model?')
            ww=pd.DataFrame({'Metric':[en.VALUE[k] for k in weights],'Weight':list(weights.values())});ww=ww[ww.Weight>0]
            if len(ww):plot(px.pie(ww,values='Weight',names='Metric',hole=.55,color_discrete_sequence=PALETTE),'weight_pie',340)
            else:st.warning('No active valuation metric.')
        with b:
            st.subheader('How do rules affect the number of picks?');funnel('builder_funnel')
        st.subheader('Robustness of today’s shortlist');st.caption('Change the value cutoff and minimum F-score around your current settings. Each cell shows Jaccard overlap (intersection / union) with today’s baseline picks. Higher = less sensitive to a small rule change. This is not historical performance.')
        sens=calc_sensitivity(raw,s,picks);m=sens.pivot(index='Minimum F-score',columns='Value cutoff (%)',values='Overlap (%)');heatmap(m,'sensitivity',0,100,'Tealgrn','.0f');st.dataframe(sens,hide_index=True,use_container_width=True)
        st.subheader('Live ranking');shortlist()
    elif page=='Company Explorer':
        hero('04 / EXPLAIN','Understand any company','Inspect the numbers, compare peers, and see why a firm was or was not selected.')
        tickers=raw.ticker.tolist();company_names=raw.set_index("ticker").company_name.to_dict();default=0
        if not picks.empty:default=tickers.index(picks.ticker.iloc[0])
        t=st.selectbox('Choose a ticker',tickers,index=default,format_func=lambda t:f'{t} · {company_names[t]}')
        r=scored.set_index('ticker').loc[t];st.subheader(f'{t} — {r.company_name}');st.caption(f'{r.sector} · {r.industry} · market cap {money(r.market_cap)} · annual statement {r.fiscal_period_end}')
        c=st.columns(4);c[0].metric('Long score',fmt(r.long_score,False,1));c[1].metric('Gross profitability' if simple else 'GPA',fmt(r.GPA,True,1));c[2].metric('Financial strength' if simple else 'F-score',f'{fmt(r.F_SCORE,False,0)}/9');c[3].metric('Enterprise yield',fmt(r.enterprise_yield,True,1))
        if r.first_exit=='Selected':st.success('Selected under the current investment rules.')
        else:st.info('First exclusion stage: '+r.first_exit+'. '+str(r.exit_reason)+'. A missing value is not a failing financial result.')
        a,b=st.columns(2)
        with a:
            st.subheader('Screening report')
            for k in list(stage)[1:]:
                if t in stage[k]:st.write(f'✅ {k} — passed')
                elif t in stage[list(stage)[list(stage).index(k)-1]]:st.write(f'❌ {k} — first exclusion')
                else:st.write(f'— {k} — not reached')
            st.markdown('**Risk considerations:** '+risk_text(r)+'.')
        with b:
            st.subheader('Scores at a glance');sc=pd.Series({'Safety':r.safety_score,'Value':r.value_score,'Quality':r.quality_score,'Market signals':r.confirmation_score}).dropna();
            if len(sc):plot(px.bar(x=sc.values,y=sc.index,orientation='h',color_discrete_sequence=[GREEN],labels={'x':'Score / 100','y':''}).update_xaxes(range=[0,100]),'company_scores',320)
            else:st.info('Scores unavailable before eligibility checks.')
        st.caption(f'Franchise indicators: three-year average margin {fmt(r.margin_mean,True,1)}, margin volatility {fmt(r.margin_std,True,1)}, average ROA {fmt(r.ROA_mean,True,1)}. These are proxies, not a complete moat score.')
        st.subheader('Nine financial health checks')
        fs=pd.DataFrame({'Signal':list(en.F_SIGNALS.values()),'Result':['Unavailable' if pd.isna(r[c]) else ('Pass' if r[c]==1 else 'Fail') for c in en.F_SIGNALS]});st.dataframe(fs,hide_index=True,use_container_width=True)
        st.caption(f'Complete F-score requires all nine checks. Available: {int(r.Available_Signals) if pd.notna(r.Available_Signals) else 0}/9. Equity signal source: {r.Equity_Source}.')
        st.subheader('Financial statement history');a=annual[annual.ticker.eq(t)].sort_values('fiscal_period_end');m=st.selectbox('Historical measure',['GPA','Gross_Margin','ROA','STA','F_SCORE','total_revenue','gross_profit','FCF']);
        if a[m].notna().any():
            f=px.bar(a,x='fiscal_period_end',y=m,color_discrete_sequence=[GREEN]);f.update_yaxes(tickformat='.1%' if m in ['GPA','Gross_Margin','ROA','STA'] else None);plot(f,'company_history',300)
        else:st.info('This measure is unavailable for the selected company.')
        st.subheader('Compare with another company');t2=st.selectbox('Comparison ticker',tickers,index=min(1,len(tickers)-1),key='compare_ticker',format_func=lambda x:x);d=en.cleaned_current(raw);cm=['GPA','F_SCORE','enterprise_yield','fcf_yield','BM','STA','SNOA_proxy','share_count_change','short_interest_pct'];records=[]
        for cc in cm:
            scores=en.pct_rank(d[cc],cc not in ['STA','SNOA_proxy','share_count_change','short_interest_pct']);
            for tk in [t,t2]:
                idx=d.index[d.ticker.eq(tk)][0];records.append({'Metric':name(cc),'Ticker':tk,'Percentile':scores.loc[idx]})
        f=px.bar(pd.DataFrame(records),x='Percentile',y='Metric',color='Ticker',barmode='group',orientation='h',color_discrete_sequence=[GREEN,BLUE]);f.update_xaxes(range=[0,100]);plot(f,'peer_comparison',450);st.caption('All-universe percentiles, higher is more favorable. Missing data produces no bar. Scores here differ from sequential screen scores.')
        st.dataframe(readable(scored[scored.ticker.isin([t,t2])],pickcols+['SNOA_proxy','short_interest_pct','share_count_change','Altman_Z_original']),hide_index=True,use_container_width=True)
    elif page=='Portfolio Lab':
        hero('05 / CONSTRUCT','Build a long-only portfolio','Choose holdings, set allocations and compare their retrospective performance with equal weighting.')
        st.warning('This page examines today’s chosen holdings using past prices. It is not a point-in-time stock-selection backtest.')
        tickers=raw.ticker.tolist();default=picks.ticker.head(5).tolist() or tickers[:5];hold=st.multiselect('Holdings (up to 10)',tickers,default=default,max_selections=10)
        if not hold:st.info('Choose at least one holding.');return
        a,b=st.columns([1,1]);
        with a:
            st.subheader('Allocation weights');ws=[]
            for t in hold:ws.append(st.slider(t,0,100,20,5,key='portfolio_'+t))
        if sum(ws)==0:st.warning('Set at least one weight above zero.');return
        w=np.asarray(ws)/sum(ws);active=[i for i,v in enumerate(w) if v>0];hold=[hold[i] for i in active];w=w[active];w=w/w.sum()
        with b:
            st.subheader('Where the capital goes');plot(px.pie(names=hold,values=w,hole=.5,color_discrete_sequence=PALETTE),'portfolio_donut',330)
        p,bench=load_prices();start_default=pd.Timestamp('2021-01-04').date();maxdate=bench.index[-1].date();dates=st.date_input('Requested historical dates (common market sessions used)',value=(start_default,maxdate),min_value=bench.index[0].date(),max_value=maxdate)
        amount=st.number_input('Starting investment (USD)',1000,1000000,10000,1000);rf=st.slider('Assumed annual risk-free rate (%)',0.,10.,3.,.25)/100
        if len(dates)!=2:st.info('Choose both dates.');return
        common=bench.loc[str(dates[0]):str(dates[1])].index.intersection(p[hold].dropna().index)
        if len(common)<2:st.error('No adequate common price history. Choose another range or holdings.');return
        try:
            wp,rel=en.buyhold_path(p,bench,hold,w,common[0],common[-1]);eq=rel.mean(axis=1);wp.insert(1,'Equal weight',eq)
        except ValueError as err:st.error(str(err));return
        st.caption(f'Actual matched interval: {common[0].date()} to {common[-1].date()}. Buy and hold; no rebalancing, fees or taxes.');
        jumps=rel.pct_change().abs().max();flag=jumps[jumps>.50]
        if len(flag):st.warning('Large daily price moves require review: '+', '.join(flag.index)+'. Results are provisional.')
        c=st.columns(3)
        for i,col in enumerate(wp.columns):c[i].metric(col,f'${wp[col].iloc[-1]*amount:,.0f}')
        wealth_plot(wp,amount,'portfolio_wealth');st.subheader('Performance and risk');show_stats(wp,rf);drawdown_plot(wp,'portfolio_dd')
        a,b=st.columns(2)
        with a:
            st.subheader('How much do holdings move together?');corr=rel.resample('ME').last().pct_change().dropna().corr();heatmap(corr,'portfolio_corr')
        with b:
            st.subheader('Sector concentration');alloc=pd.DataFrame({'ticker':hold,'Weight':w}).merge(raw[['ticker','sector']],on='ticker');ct=alloc.groupby('sector').Weight.sum().reset_index();f=px.bar(ct,x='Weight',y='sector',orientation='h',color_discrete_sequence=[GREEN]);f.update_xaxes(tickformat='.0%');plot(f,'portfolio_sectors',340);st.caption(f'Largest sector: {ct.loc[ct.Weight.idxmax(),"sector"]} ({ct.Weight.max():.1%}).')
        download_df(pd.DataFrame({'Ticker':hold,'Weight':w}),'Download allocation','allocation')
    elif page=='Backtest Lab':
        backtest_page(simple)
    else:
        methodology(raw,cov)

def backtest_page(simple):
    hero('06 / TEST','Put investment rules to the test','Select stocks using only pre-formation financial data, then compare their subsequent performance with the S&P 500 total-return index.')
    st.info('Historical strategies are separate, reduced models. The complete current QuantEdge screen is not backtested because historical enterprise value, full F-score and market signals are incomplete. Current survivor universe and estimated market caps may bias results.')
    h,hcov=load_history();a,b,c=st.columns([2,1,1]);strategy=a.selectbox('Historical strategy',list(en.HIST_STRATEGIES),index=6);yrs=b.slider('Formation years',2018,2025,(2018,2025));n=c.select_slider('Holdings per year',options=[5,10,15,20,25,30,40,50],value=20)
    a,b,c,d=st.columns(4);cap=a.selectbox('Historical size filter',['$300M estimated cap','No size filter'],help='Size filter uses pre-formation market-cap estimates; missing estimates are excluded.');fee=b.slider('Annual trading cost (bps)',0,200,25,5);rf=c.slider('Assumed risk-free rate (%)',0.,10.,3.,.25,key='hist_rf')/100;amount=d.number_input('Starting investment (USD)',1000,1000000,10000,1000,key='hist_amt');capf=300e6 if cap.startswith('$') else 0.
    years=tuple(range(yrs[0],yrs[1]+1));w,logs,sel=calc_backtest(strategy,years,n,capf,fee)
    flags=sel[sel.price_anomaly_review];bad=logs[logs.status!='OK'];
    if len(flags):st.warning(f'{len(flags)} selected holding-year records have unresolved price-anomaly flags. Results are provisional; flagged stocks are retained to avoid outcome-based selection. See the Time Machine and annual diagnostics before interpreting returns.')
    if len(bad):st.warning('At least one requested year has insufficient sample size or invalid/missing selected prices. Full-period compounded performance is withheld rather than dropping the year or replacing stocks. Inspect coverage below.')
    mode=st.radio('Backtest workspace',['Performance','Time Machine','Robustness & stress','Valuation Horse Race'],horizontal=True)
    if mode=='Performance':
        if not w.empty:
            stats=en.stats(w,rf);c=st.columns(4);c[0].metric('Strategy ending value',f'${w.Strategy.iloc[-1]*amount:,.0f}');c[1].metric('S&P 500 ending value',f'${w.Benchmark.iloc[-1]*amount:,.0f}');c[2].metric('Strategy CAGR',fmt(stats.at['Strategy','CAGR'],True,2));c[3].metric('Worst drawdown',fmt(stats.at['Strategy','Max drawdown'],True,1))
            st.subheader('How would your investment have grown?');wealth_plot(w,amount,'historical_wealth');st.subheader('Loss from a previous peak');drawdown_plot(w,'historical_drawdown');st.subheader('Risk and return');show_stats(w,rf)
        st.subheader('Annual holding-period results and coverage')
        d=logs.melt(id_vars='year',value_vars=['return','benchmark'],var_name='Series',value_name='Return');d['Series']=d.Series.map({'return':'Strategy (after cost)','benchmark':'S&P 500'});f=px.bar(d,x='year',y='Return',color='Series',barmode='group',color_discrete_sequence=[GREEN,BLUE]);f.update_yaxes(tickformat='.0%');plot(f,'annual_returns',350)
        display=logs.copy();display['return']=display['return'].map(lambda x:fmt(x,True,2));display['benchmark']=display['benchmark'].map(lambda x:fmt(x,True,2));st.dataframe(display,hide_index=True,use_container_width=True);download_df(logs,'Download annual results','annual_returns_csv')
        st.caption('At least 30 eligible pre-formation observations and the full requested number of holdings are required each year. Trading cost is an annual charge on full invested capital, not turnover. Both series omit the last-June-close to first-July-close gap; no interest is credited during it.')
        if len(flags):
            st.subheader('Price anomaly impact — diagnostic only')
            f=flags[['formation_year','ticker','stock_return','largest_daily_gain','largest_daily_loss']].copy();f['Gross contribution (equal weight)']=f.stock_return/n;st.dataframe(readable(f,list(f.columns)),hide_index=True,use_container_width=True)
            diag=[]
            for y,g in sel.groupby('formation_year'):
                if len(g)!=n or g.stock_return.isna().any() or logs.loc[logs.year.eq(y),'status'].iloc[0]!='OK':continue
                raw=g.stock_return.mean();counter=g.stock_return.where(~g.price_anomaly_review,0).mean();diag.append({'Formation year':y,'Raw gross return':raw,'If flagged returns set to zero':counter,'Flagged contribution':raw-counter})
            if diag:
                d=pd.DataFrame(diag);f=px.bar(d.melt(id_vars='Formation year',value_vars=['Raw gross return','If flagged returns set to zero'],var_name='Diagnostic',value_name='Return'),x='Formation year',y='Return',color='Diagnostic',barmode='group',color_discrete_sequence=[GREEN,ORANGE]);f.update_yaxes(tickformat='.0%');plot(f,'anomaly_diag',330)
                st.caption('Counterfactual diagnostic only: flagged holdings contribute zero return instead of their recorded returns, with no redistribution. This uses future information and is NOT a valid investable alternative or corrected result.')
    elif mode=='Time Machine':
        st.subheader('Open the black box');yr=st.selectbox('Choose historical July formation',list(years),index=len(years)-1);g=sel[sel.formation_year.eq(yr)].copy();lg=logs[logs.year.eq(yr)].iloc[0];a,b,c=st.columns(3);a.metric('Eligible at formation',int(lg.eligible));b.metric('Selected',len(g));c.metric('Recorded strategy return',fmt(lg['return'],True,2))
        st.caption('Selection scores are computed before checking returns. Formation data are SEC annual facts available before July 1, with a conservative six-month lag; market-cap estimates use pre-formation shares and the formation close.')
        if g.empty:st.info('No eligible holdings for this year.');return
        st.write('**Selection evidence (known at formation)**')
        g['Gross contribution']=g.stock_return/len(g);cols=['ticker','sector','score','fiscal_period_end','filed_date','available_date','market_cap']+list(en.HIST_STRATEGIES[strategy]);st.dataframe(readable(g,cols),hide_index=True,use_container_width=True)
        st.write('**Outcome (known only afterward)**')
        result=g[['ticker','stock_return','Gross contribution','price_anomaly_review','return_status']].copy();f=px.bar(result.sort_values('Gross contribution'),x='Gross contribution',y='ticker',orientation='h',color='price_anomaly_review',color_discrete_map={True:ORANGE,False:GREEN});f.update_xaxes(tickformat='.1%');plot(f,'time_machine_contribution',max(340,18*len(g)+70));st.dataframe(readable(result,list(result.columns)),hide_index=True,use_container_width=True);download_df(g,'Download historical holdings and filing evidence','time_machine')
        if lg.status!='OK':st.warning(f'Portfolio not validated: {lg.status}. Selection evidence shown, but no aggregate result.')
    elif mode=='Robustness & stress':
        if w.empty:st.info('Choose a strategy and period with complete annual results to see robustness metrics.');st.dataframe(logs,hide_index=True);return
        st.subheader('Consistency across different starting dates');window=st.selectbox('Rolling return window',[1,3,5,10],format_func=lambda y:f'{y}-year',index=2);r=en.rolling(w,window*12)
        if r.empty:st.info('Insufficient history for that rolling window. Choose a shorter window.')
        else:
            win=(r.Strategy>r.Benchmark);a,b,c=st.columns(3);a.metric('Benchmark win rate',fmt(win.mean(),True,1));b.metric('Rolling windows',len(r));c.metric('Median relative CAGR',fmt((r.Strategy-r.Benchmark).median(),True,2));d=(r.Strategy-r.Benchmark).rename('Relative CAGR').reset_index();d.columns=['Date','Relative CAGR'];d['Outperformed']=d['Relative CAGR']>0;f=px.bar(d,x='Date',y='Relative CAGR',color='Outperformed',color_discrete_map={True:GREEN,False:RED});f.update_yaxes(tickformat='.0%');plot(f,'rolling_wins',370);st.caption('Overlapping monthly windows are not independent observations. Five-year windows are limited; ten-year results are unavailable in this sample.')
        st.subheader('Market stress tests');stress=[]
        for label,start,end in [('COVID-19 selloff','2020-02-19','2020-03-23'),('2022 calendar year','2022-01-01','2022-12-31')]:
            if w.index[0]>pd.Timestamp(start) or w.index[-1]<pd.Timestamp(end)-pd.Timedelta(days=3):continue
            # Include last available trading session on/before start and last <= end.
            a=w.loc[:start].iloc[-1];b=w.loc[:end].iloc[-1]
            for col in w:stress.append({'Period':label,'Series':col,'Return':b[col]/a[col]-1})
        if stress:
            f=px.bar(pd.DataFrame(stress),x='Period',y='Return',color='Series',barmode='group',color_discrete_sequence=[GREEN,BLUE]);f.update_yaxes(tickformat='.0%');plot(f,'stress_returns',340)
        else:st.info('Selected dates do not cover the complete stress-test periods.')
        st.subheader('Month-by-month return map');m=en.monthly_returns(w).Strategy.rename('return').reset_index();m.columns=['date','return'];m['Year']=m.date.dt.year;m['Month']=m.date.dt.month;mat=m.pivot(index='Year',columns='Month',values='return').reindex(columns=range(1,13));heatmap(mat*100,'month_map',-15,15,'RdYlGn','.1f');st.caption('Cells show monthly return in percent; color saturates at ±15%. Missing months are blank.')
    else:
        st.subheader('Valuation Horse Race & risk–reward map')
        core=list(en.HIST_STRATEGIES)[:7];chosen=st.multiselect('Compare strategies (up to 6)',list(en.HIST_STRATEGIES),default=[core[0],core[2],core[3],core[5],core[6]],max_selections=6,key='race_strategies');matched=st.toggle('Use a common eligible sample for all compared factors',True,help='Require all chosen factor inputs before ranking each year. This isolates factor comparison but can sharply reduce sample sizes.')
        if not chosen:st.info('Choose one or more strategies.');return
        common=tuple(sorted(set(c for k in chosen for c in en.HIST_STRATEGIES[k]))) if matched else ()
        comp=[];wealths={};details=[];benchmark_done=False
        for k in chosen:
            ww,ll,ss=calc_backtest(k,years,n,capf,fee,common);details.append({'Strategy':k,'Minimum eligible':int(ll.eligible.min()),'Years completed':int(ll.status.eq('OK').sum()),'Flagged holding-years':int(ll.flagged.sum())})
            if ww.empty:continue
            t=en.stats(ww,rf);row=t.loc['Strategy'].to_dict();row.update({'Strategy':k,'Flagged':int(ll.flagged.sum())});comp.append(row);wealths[k]=ww.Strategy
            if not benchmark_done:
                row=t.loc['Benchmark'].to_dict();row.update({'Strategy':'S&P 500','Flagged':0});comp.append(row);wealths['S&P 500']=ww.Benchmark;benchmark_done=True
        st.dataframe(pd.DataFrame(details),hide_index=True,use_container_width=True)
        if not comp:st.warning('No strategy has a complete return path under these settings. Try fewer factors, a shorter period, or disable common-sample matching.');return
        table=pd.DataFrame(comp);st.caption('Only full-period paths are plotted. All strategies with unresolved flags are provisional. Common-sample matching uses pre-formation financial data only.')
        fig=px.scatter(table,x='Volatility',y='CAGR',color='Strategy',hover_data=['Max drawdown','Sharpe','Flagged'],color_discrete_sequence=PALETTE);fig.update_traces(marker=dict(size=15));fig.update_xaxes(tickformat='.0%',title='Risk — annualized volatility');fig.update_yaxes(tickformat='.0%',title='Reward — annualized return');plot(fig,'horse_risk',400)
        st.caption('Generally, higher return and lower volatility are desirable. Neither guarantees future performance.')
        fig=px.bar(table.sort_values('CAGR'),x='CAGR',y='Strategy',orientation='h',color='Strategy',color_discrete_sequence=PALETTE);fig.update_xaxes(tickformat='.0%');fig.update_layout(showlegend=False);plot(fig,'horse_cagr',360)
        st.subheader('Growth comparison');wealth_plot(pd.DataFrame(wealths),amount,'horse_wealth');st.dataframe(table.assign(**{c:table[c].map(lambda x:fmt(x,True,2)) for c in ['CAGR','Volatility','Max drawdown']} )[['Strategy','CAGR','Volatility','Sharpe','Max drawdown','Flagged']],hide_index=True,use_container_width=True)
        download_df(table,'Download strategy comparison','horse_race')


def methodology(raw,cov):
    hero('07 / AUDIT','Research, formulas and limitations','Every score should be understandable and reproducible. No missing values are silently replaced with zero.')
    st.subheader('Investment framework')
    st.markdown('''QuantEdge implements an **adaptation**, not a replication, of Gray & Carlisle's *Quantitative Value* checklist: clean the universe, rank attractive valuations, identify strong companies and examine corroborative signals. It uses the professor's later lecture concepts of normalized/composite yields, precommitted backtesting, portfolio construction and robustness. Default weights are design assumptions, not optimized or textbook-prescribed.''')
    st.subheader('Formula dictionary');definitions=[('GPA','Gross profit / ending assets','Higher','Ch. 2, 7'),('STA','(Net income − operating cash flow) / ending assets','Lower','Ch. 3'),('SNOA proxy','(Debt and capital leases + stockholders’ equity − cash) / ending assets','Lower; proxy only','Ch. 3'),('Altman Z','Original public-manufacturing model: 1.2 WC/A + 1.4 RE/A + 3.3 EBIT/A + 0.6 market equity/liabilities + sales/A','Diagnostic only; not used as cross-industry hard filter','Ch. 4'),('Franchise proxies','Three-year mean gross margin and mean ROA; margin standard deviation as stability measure','Higher level; stability descriptive','Ch. 5'),('F-score','Sum of nine binary signals, all nine required','Higher','Ch. 6'),('TEV','Market cap + debt and capital/finance leases − cash','Positive required for enterprise yields','Ch. 7'),('Enterprise yield','EBIT / TEV (operating income proxy in SEC history)','Higher','Ch. 7'),('FCF yield','(Operating cash flow − positive capital expenditures) / TEV','Higher','Ch. 7'),('Earnings yield','Net income / market cap','Higher','Ch. 7'),('Gross profit yield','Gross profit / TEV','Higher','Ch. 7'),('Book-to-market','Stockholders’ equity / market cap','Positive equity only; higher','Ch. 2'),('Normalized enterprise yield','Mean of three annual EBIT observations / current TEV','Higher; complete observations required by collector','Ch. 8'),('Share change','Current / prior annual shares outstanding − 1','Lower; proxy for net share actions, not verified buybacks','Ch. 9'),('Short interest','Shares short / shares outstanding, from Yahoo quote data','Lower as confirmation; not days to cover','Ch. 9')];st.dataframe(pd.DataFrame(definitions,columns=['Metric','Definition','Interpretation','Course chapter']),hide_index=True,use_container_width=True)
    st.markdown('''**Ranking:** Percentile = average rank / eligible nonmissing count × 100 (reverse rank for lower-is-better inputs). Safety averages lower STA and SNOA percentiles; value averages active yield percentiles using normalized user weights. Retain the selected cheapest fraction. Quality combines GPA and complete F-score (optional three-year margin, margin stability and ROA proxies). Market confirmation averages low share-count change and low short-interest percentiles. Final score combines quality, value and confirmation using normalized weights; missing active measures exclude, not penalize as zero. Sector-relative ranks fall back to whole-stage ranks in sectors with fewer than five valid observations. The safety threshold is a percentile-score cutoff, not a promise to remove exactly that percentage. Altman Z is shown as a manufacturing-model diagnostic only. No forecast or target price is implied.''')
    st.subheader('Snapshot data coverage');d=cov.rename(columns={cov.columns[0]:'Metric'});f=px.bar(d.sort_values('coverage_pct'),x='coverage_pct',y='Metric',orientation='h',color='coverage_pct',color_continuous_scale=['#C49A61','#087F68']);f.update_xaxes(range=[0,100],title='% of universe with metric');f.update_layout(coloraxis_showscale=False);plot(f,'coverage',420);st.dataframe(d,hide_index=True,use_container_width=True)
    h,hcov=load_history();st.subheader('Historical coverage');st.dataframe(hcov,hide_index=True,use_container_width=True);st.caption('The historical SEC panel contains '+f'{len(h):,}'+' company-year observations, not 1,000 complete histories. Data availability changes by factor and year.')
    st.subheader('Historical testing protocol')
    st.markdown('''- Annual July-to-June selections; original SEC 10-K facts must be filed and available strictly before formation, with six-month lag. Latest selected statement must be no older than 550 days. No future returns used in rank or eligibility.
- Historical market cap estimated using SEC cover-page shares and split-only formation close; multiple classes may be incompletely detected. Formation close used for both valuation and execution is a classroom approximation, not an implementable intraday trading assumption.
- Equal weights at formation, buy and hold through the final June close. Adjusted price changes proxy total returns. No replacement if any selected endpoint missing; at most three interior trading sessions are forward-filled. Full compounded performance withheld when a requested period fails.
- Benchmark: S&P 500 Total Return Index (^SP500TR), same USD dates. Annual rebalance gap omitted for both. Transaction costs modeled as fixed basis points on full strategy allocation each year; excludes taxes, slippage and cash yield.
- CAGR from compounded wealth and elapsed time. Monthly returns determine annualized volatility, downside deviation relative to a 5% annual target, Sharpe, Sortino and CAPM regression. Max drawdown uses daily wealth. Risk-free rate is a constant user assumption; not historical Treasury data. Overlapping rolling windows are not independent.
- Current portfolio analysis is retrospective, not historical stock-selection evidence. Current screening ranks do not claim to be the historical model.''')
    st.subheader('Known limitations');st.warning('Survivorship and selection bias: both historical and current research start from the present-day collected universe; delisted firms are missing. Some price histories contain unresolved corporate-action anomalies. No claims of verified alpha or market-beating ability should be made from this dataset.')
    st.write('Additional constraints: SEC only covers original USD US-GAAP 10-K facts in this collector; historical enterprise value and F-score have low coverage. Revenue and SNOA may use documented proxies. Annual statements may be stale even when price data are recent. Insider transactions and activism were not collected; short interest is current only. Multi-year franchise measures are proxies, not the textbook’s complete franchise score or FS_SCORE. No historical full current-model backtest or ten-year robustness claim.')
    st.subheader('Sources & reproducibility');st.markdown('''**Data:** Yahoo Finance via yfinance (snapshot 9 Dec 2026); [SEC EDGAR company facts](https://www.sec.gov/edgar/sec-api-documentation); S&P 500 Total Return Index via Yahoo. Static dataset packaged with the app; no live prices or API calls.

**Course:** ACCT 3343 Chapter 6 Piotroski notebook; Chapter 7 Valuation Yields notebook; Chapter 10 Backtesting instructor notebook; Chapters 7–11 lectures; Gray & Carlisle (2012/2013), *Quantitative Value*, Chapters 1–12 and analysis legend. [Public course repository](https://github.com/x2003xuy/acct3343-public) (methodological reference only; its 50-company classroom dataset is not the investment universe).''')
    with st.expander('Collector manifests and price flags'):
        for f in ['manifest.json','historical_manifest.json']:st.json(json.loads((ROOT/f).read_text()))
        d=pd.read_csv(ROOT/'historical_return_review.csv');st.dataframe(d[['ticker','formation_year','stock_return','return_status','price_anomaly_review']],hide_index=True,use_container_width=True);download_df(d,'Download full historical price review','price_review')

if __name__=='__main__':app()
