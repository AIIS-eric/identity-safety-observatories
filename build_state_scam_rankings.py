"""AIIS state reporting rankings, matched Census July 1 denominators. No cross-source pooling."""
import json,re,subprocess,hashlib
from pathlib import Path
import pandas as pd
B=Path(__file__).resolve().parent.parent; D=B/'derived'; R=B/'raw/census'
CENSUS='https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/asrh/sc-est2025-alldata6.csv'
CENSUS_X='https://www2.census.gov/programs-surveys/popest/tables/2020-2025/state/detail/SCPRC-EST2025-18%2BPOP.xlsx'
FTC='https://www.ftc.gov/system/files/ftc_gov/pdf/csn-annual-data-book-2024.pdf#page=91'
FBI='https://www.ic3.gov/AnnualReport/Reports/2025_IC3Report.pdf'
p=pd.read_csv(R/'sc-est2025-alldata6.csv')
p=p[(p.SUMLEV==40)&(p.SEX==0)&(p.ORIGIN==0)].copy()
assert p.NAME.nunique()==51 and p.groupby('NAME').size().eq(516).all()
assert p.groupby(['NAME','AGE']).RACE.nunique().eq(6).all()
pop=[]
for year in range(2020,2026):
 col=f'POPESTIMATE{year}'
 for name,g in p.groupby('NAME'):
  pop.append(dict(year=year,state=name,total_population=int(g[col].sum()),adult_population=int(g[g.AGE>=18][col].sum()),age_20_plus_population=int(g[g.AGE>=20][col].sum()),age_60_plus_population=int(g[g.AGE>=60][col].sum()),under_18_population=int(g[g.AGE<18][col].sum()),source_vintage=2025,source_url=CENSUS))
pop=pd.DataFrame(pop)
check=pd.read_excel(R/'SCPRC-EST2025-18+POP.xlsx',header=None)
check=check[check[0].astype(str).str.startswith('.')].copy()
check['state']=check[0].str.lstrip('.').str.strip()
check=check.merge(pop[pop.year==2025],on='state')
assert len(check)==51 and (check[2].astype(int)==check.adult_population).all() and (check[1].astype(int)==check.total_population).all()
pop.to_csv(D/'state-population-single-age-denominators-vintage-2025.csv',index=False)
names=set(pop.state)
ftc=pd.read_csv(D/'ftc-sentinel-state-fraud-by-edition.csv')
ftc=ftc.rename(columns={'edition':'year'}).merge(pop,on=['year','state'])
ftc=ftc[ftc.year.isin([2020,2021,2022,2023,2024])].copy()
ftc['fraud_reports_per_100k_adults']=ftc.fraud_reports/ftc.adult_population*100000
ftc['loss_reports_est']=ftc.fraud_reports*ftc.percent_reporting_loss/100
ftc['loss_reports_est_per_100k_adults']=ftc.loss_reports_est/ftc.adult_population*100000
ftc['loss_reports_low_per_100k_adults']=ftc.fraud_reports*(ftc.percent_reporting_loss-.5)/100/ftc.adult_population*100000
ftc['loss_reports_high_per_100k_adults']=ftc.fraud_reports*(ftc.percent_reporting_loss+.5)/100/ftc.adult_population*100000
ftc['loss_per_adult_usd']=ftc.total_loss_usd/ftc.adult_population
ftc['fraud_report_pct_adult_population']=100*ftc.fraud_reports/ftc.adult_population
ftc.to_csv(D/'ftc-state-fraud-normalized-2020-2024.csv',index=False)
# Parse source state overall counts/loss (official PDF pages 28-29), not sums of overlapping categories.
pdf=next((B/'raw/ic3-national').glob('2025*annual*pdf'))
counts={};loss={}
for page,target in [(28,counts),(29,loss)]:
 txt=subprocess.check_output(['pdftotext','-layout','-f',str(page),'-l',str(page),str(pdf),'-'],text=True)
 for line in txt.splitlines():
  for name in sorted(names,key=len,reverse=True):
   m=re.search(r'(?<![\w])'+re.escape(name)+r'\s+\$?([0-9,]+)(?=\s|$)',line)
   if m:target[name]=int(m.group(1).replace(',',''))
 assert set(target)==names,(page,names-set(target))
assert counts['California']==116414 and loss['California']==3674716305
age=pd.read_csv(D/'ic3-state-victim-age-metrics.csv')
elder=age[(age.year==2025)&(age.panel=='2025 Elder Fraud State Reports')&(age.age_range=='Over 60')&age.state.isin(names)].set_index('state')
assert len(elder)==51 and elder.loc['California','victims']==22157
ic=pd.read_csv(D/'ic3-state-crime-type-metrics.csv')
pan=ic[(ic.year==2025)&ic.state.isin(names)&ic.metric.isin(['victim_count','victim_loss_usd'])]
types={'romance':'Confidence/Romance','investment':'Investment','tech_support':'Tech Support','government_impersonation':'Government Impersonation','employment':'Employment','crypto_involvement':'Cryptocurrency'}
rows=[]
for name in sorted(names):
 pp=pop[(pop.year==2025)&(pop.state==name)].iloc[0]
 ff=ftc[(ftc.year==2024)&(ftc.state==name)].iloc[0]
 prior=ftc[(ftc.year==2023)&(ftc.state==name)].iloc[0]
 r=dict(state=name,district=(name=='District of Columbia'),pop_2024=int(ff.adult_population),pop_2025=int(pp.adult_population),pop_60_2025=int(pp.age_60_plus_population),pop_total_2024=int(ff.total_population),pop_total_2025=int(pp.total_population),ftc_reports=int(ff.fraud_reports),ftc_report_rate=ff.fraud_reports_per_100k_adults,ftc_reports_pct=ff.fraud_report_pct_adult_population,ftc_loss_reports_est=round(ff.loss_reports_est),ftc_loss_report_rate=ff.loss_reports_est_per_100k_adults,ftc_loss_report_rate_low=ff.loss_reports_low_per_100k_adults,ftc_loss_report_rate_high=ff.loss_reports_high_per_100k_adults,ftc_loss=int(ff.total_loss_usd),ftc_loss_per_adult=ff.loss_per_adult_usd,ftc_percent_loss=ff.percent_reporting_loss,ftc_median_loss=int(ff.median_loss_usd),ftc_rate_yoy_pct=(ff.fraud_reports_per_100k_adults/prior.fraud_reports_per_100k_adults-1)*100,ic3_complaints=counts[name],ic3_complaint_rate=counts[name]/pp.adult_population*100000,ic3_loss=loss[name],ic3_loss_per_adult=loss[name]/pp.adult_population,elder_count=int(elder.loc[name,'victims']),elder_loss=int(elder.loc[name,'reported_loss_usd']))
 r.update(elder_rate=r['elder_count']/r['pop_60_2025']*100000,elder_loss_per_60=r['elder_loss']/r['pop_60_2025'])
 for key,label in types.items():
  q=pan[(pan.state==name)&(pan.panel=='2025 State Reports')&(pan.source_category==label)]
  n=int(q[q.metric=='victim_count'].value.item());v=int(q[q.metric=='victim_loss_usd'].value.item())
  r.update({key+'_count':n,key+'_rate':n/r['pop_2025']*100000,key+'_loss':v,key+'_loss_per_adult':v/r['pop_2025']})
 # Elder-specific romance count and loss.
 q=pan[(pan.state==name)&(pan.panel=='2025 Elder Fraud State Reports')&(pan.source_category=='Confidence/Romance')]
 n=int(q[q.metric=='victim_count'].value.item());v=int(q[q.metric=='victim_loss_usd'].value.item())
 r.update(elder_romance_count=n,elder_romance_rate=n/r['pop_60_2025']*100000,elder_romance_loss=v,elder_romance_loss_per_60=v/r['pop_60_2025'])
 rows.append(r)
df=pd.DataFrame(rows)
# Financial-loss share is rounded, so the FTC claim denominator and mean are estimates.
df['ftc_avg_loss_claim']=df.ftc_loss/df.ftc_loss_reports_est
df['ftc_avg_loss_claim_low']=df.ftc_loss/(df.ftc_reports*(df.ftc_percent_loss+.5)/100)
df['ftc_avg_loss_claim_high']=df.ftc_loss/(df.ftc_reports*(df.ftc_percent_loss-.5)/100)
# IC3 does not publish loss-positive counts for these state-level categories; its
# averages below divide by all matching complaints / victim reports, not just loss claims.
for key,numerator,denominator in [
 ('ic3_avg_loss_report','ic3_loss','ic3_complaints'),
 ('elder_avg_loss_report','elder_loss','elder_count'),
 ('romance_avg_loss_report','romance_loss','romance_count'),
 ('investment_avg_loss_report','investment_loss','investment_count')]:
 df[key]=df[numerator]/df[denominator]
metrics=[
 ('ftc_report_rate','Fraud reports per 100,000 adults','FTC Sentinel','2024','rate','ftc_reports','pop_2024','All FTC fraud reports relative to adults. Numerator can include non-adults and repeat reports; not unique adult victims.'),
 ('ftc_loss_report_rate','Estimated fraud reports with financial loss per 100,000 adults','FTC Sentinel','2024','rate','ftc_loss_reports_est','pop_2024','Estimated from reports × published rounded loss share; rankings near each other may change due to rounding.'),
 ('ftc_avg_loss_claim','Estimated average fraud loss per financial-loss report','FTC Sentinel','2024','usd','ftc_loss','ftc_loss_reports_est','Total reported loss divided by estimated number of reports involving financial loss (reports × rounded percentage reporting loss). Approximate average, not a reimbursement claim or distinct victim. Close ranks can change due to rounding.'),
 ('ftc_percent_loss','Share of fraud reports with financial loss','FTC Sentinel','2024','percent',None,None,'Percentage of fraud reports involving a reported loss, not percentage of people contacted who were scammed.'),
 ('ftc_median_loss','Median reported fraud loss','FTC Sentinel','2024','usd',None,None,'Median financial loss as published.'),
 ('ftc_rate_yoy_pct','Year-over-year change in fraud report rate','FTC Sentinel','2023–24','change',None,None,'Change in rate per 100,000 adults; each year as published, same Census vintage.'),
 ('ic3_complaint_rate','Internet crime complaints per 100,000 adults','FBI IC3','2025','rate','ic3_complaints','pop_2025','All reported internet crimes, including non-scam cybercrime; not unique adult victims.'),
 ('ic3_avg_loss_report','Average reported internet crime loss per complaint','FBI IC3','2025','usd','ic3_loss','ic3_complaints','Total reported loss divided by all complaints, including complaints with no reported loss and cybercrimes other than scams. Not average positive-loss claim.'),
 ('elder_rate','Age 60+ internet crime complaints per 100,000 residents age 60+','FBI IC3','2025','rate','elder_count','pop_60_2025','Age-matched count from elder panel; all internet crime, not just scams. Reports may repeat.'),
 ('elder_avg_loss_report','Average reported loss per age 60+ complaint','FBI IC3','2025','usd','elder_loss','elder_count','Age-matched elder total losses divided by all age 60+ complaints, including no-loss complaints and non-scam cybercrime.'),
 ('romance_rate','Confidence/romance victim reports per 100,000 adults','FBI IC3','2025','rate','romance_count','pop_2025','IC3 victim report category, includes all recorded ages; adult population is a normalization base, not unique adults.'),
 ('romance_avg_loss_report','Average reported loss per confidence/romance victim report','FBI IC3','2025','usd','romance_loss','romance_count','Category losses divided by all category victim reports, including reports with no loss. Affected by large individual losses and small counts.'),
 ('elder_romance_rate','Age 60+ confidence/romance victim reports per 100,000 residents age 60+','FBI IC3','2025','rate','elder_romance_count','pop_60_2025','Age-matched victim count from elder panel.'),
 ('investment_rate','Investment victim reports per 100,000 adults','FBI IC3','2025','rate','investment_count','pop_2025','Reported victim category, all ages normalized by adult population.'),
 ('investment_avg_loss_report','Average reported loss per investment victim report','FBI IC3','2025','usd','investment_loss','investment_count','Category losses divided by all category victim reports, including reports with no loss. Not average among only loss-positive reports.'),
 ('tech_support_rate','Tech support victim reports per 100,000 adults','FBI IC3','2025','rate','tech_support_count','pop_2025','Reported victim category, all ages normalized by adult population.'),
 ('government_impersonation_rate','Government impersonation victim reports per 100,000 adults','FBI IC3','2025','rate','government_impersonation_count','pop_2025','Reported victim category, all ages normalized by adult population.'),
 ('employment_rate','Employment victim reports per 100,000 adults','FBI IC3','2025','rate','employment_count','pop_2025','Reported victim category, all ages normalized by adult population.'),
 ('crypto_involvement_rate','Crypto-involved victim reports per 100,000 adults','FBI IC3','2025','rate','crypto_involvement_count','pop_2025','Nonexclusive descriptor; not all are crypto investment scams.'),
]
defs=[dict(zip(['key','label','source','period','unit','numerator','denominator','note'],v)) for v in metrics]
assert len(df)==51 and len(df[~df.district])==50 and df.notna().all().all()
for m in defs:
 assert df[m['key']].notna().all()
 # Exact-value rank (rounded input for loss-report estimates). Ties share rank.
 df[m['key']+'_rank']=df.loc[~df.district,m['key']].rank(method='min',ascending=False)
df.to_csv(D/'aiis-state-scam-rankings-2024-2025.csv',index=False)
national={}
for m in defs:
 k=m['key']
 if m['numerator']:
  s=df[~df.district];national[k]=float(s[m['numerator']].sum()/s[m['denominator']].sum()*(100000 if m['unit']=='rate' else 1))
d=dict(as_of='2026-12-19',ranked_states=50,dc='District of Columbia available as unranked comparator',census_vintage=2025,metrics=defs,national_50_state_benchmarks=national,rows=json.loads(df.to_json(orient='records')),sources={'population':CENSUS,'population_crosscheck':CENSUS_X,'ftc':FTC,'fbi':FBI,'fbi_state':'https://www.ic3.gov/AnnualReport/Reports'})
(D/'aiis-state-scam-rankings-2024-2025.json').write_text(json.dumps(d,separators=(',',':')))
for m in defs:
 print(m['key'],' | '.join(f"{r.state}: {r[m['key']]:.2f}" for _,r in df[~df.district].nlargest(5,m['key']).iterrows()))
print('Census denominator validated against published adult table for all 51 jurisdictions. State rankings = 50.')
