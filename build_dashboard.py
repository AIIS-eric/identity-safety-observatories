"""Conservative source crosswalk and reproducible dashboard extracts. Never pool sources."""
import csv, json, zipfile, re, glob, subprocess
from pathlib import Path
import pandas as pd
B=Path(__file__).resolve().parent.parent; D=B/'derived'
def read(name):return pd.read_csv(D/(name+'.csv'),keep_default_na=False)
def save(name,rows):
 pd.DataFrame(rows).to_csv(D/(name+'.csv'),index=False)
def norm(s):return re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()
rows=[]
def add(source,group,label,scope,family,reason):
 rows.append(dict(source=source,source_group=group,source_label=label,scope=scope,canonical_family=family,reason=reason))
# Explicit source labels, conservative classifications. Source definitions remain controlling.
groups={
'Impersonation':['government impersonation','government agency imposter','retail business imposter','family friend emergency','government grant','tax collection','tech support','bec','bec eac','utility'],
'Investment':['investment','investment cryptocurrency','foreign money exchange'],
'Relationship / romance':['confidence fraud romance','confidence romance','romance','romance friendship'],
'Employment / business opportunity':['employment','re shipping'],
'Purchase / non-delivery':['auction','non payment non delivery','online purchase','counterfeit product'],
'Advance fee / prizes':['advanced fee','lottery sweepstakes','lottery sweepstakes inheritance','sweepstakes lottery prizes'],
'Fake check / overpayment':['419 overpayment','overpayment','fake check money order'],
'Property / services':['real estate rental','real estate','rental','home improvement','moving','travel vacation timeshare','yellow pages directories'],
'Credit / debt':['advance fee loan','credit repair debt relief','debt collection'],
'Charity':['charity'],
'Phishing / social engineering':['phishing vishing smishing pharming','phishing','phishing spoofing','phishing social engineering','spoofing'],
'Identity misuse':['identity theft','credit card fraud','credit card check fraud','credit card','sim swap'],
'Data breach':['data breach','personal data breach','corporate data breach'],
'Cyber extortion / threats':['extortion','ransomware','harassment threats of violence','harassment stalking','threats of violence','terrorism','terrorism threats of violence'],
'Other cyber / non-scam':['malware scareware','malware scareware virus','malware','virus','ip r copyright and counterfeit','ipr copyright and counterfeit','denial of service','denial of service tdos','computer intrusion','botnet','criminal forums','hacktivist','crimes against children'],
}
lookup={n:f for f,ns in groups.items() for n in ns}
def icbbb(source,group,label):
 k=norm(label); f=lookup.get(k,'Unmapped / mixed')
 if group=='descriptor': return 'nonexclusive_descriptor', {'cryptocurrency':'Cryptocurrency involvement','virtual currency':'Cryptocurrency involvement','cryptocurrency wallet':'Cryptocurrency wallet','ai related':'AI involvement','social media':'Social media','crimes against children':'Crimes against children'}.get(k,'Other descriptor'),'May overlap any underlying crime type; never add to counts.'
 if f=='Identity misuse':return 'identity_misuse_or_payment_fraud',f,'Source allegation; does not establish deception versus unauthorized use.'
 if f in ['Data breach','Cyber extortion / threats','Other cyber / non-scam']:return 'cybercrime_or_identity_exposure',f,'Cybercrime or exposure is not necessarily a scam.'
 if k=='cryptocurrency':return 'reported_scam_unspecified','Cryptocurrency involvement','BBB historic scam type, not directly interchangeable with IC3 descriptor.'
 if f=='Unmapped / mixed':return 'ambiguous_or_other',f,'No reliable one-to-one scam classification.'
 if f=='Phishing / social engineering':return 'reported_tactic_or_scam',f,'Tactic may be an attempt, not a completed scam or loss.'
 return 'reported_scam_family',f,'Comparable family only; definitions and reporting populations may differ.'
ic=read('ic3-state-crime-type-metrics')
for kind,label in ic[['category_kind','source_category']].drop_duplicates().itertuples(index=False,name=None):add('FBI IC3',kind,label,*icbbb('IC3',kind,label))
bbb=read('bbb-scam-type-metrics-2020-2025')
for label in sorted(bbb.source_scam_type.unique()):add('BBB Scam Tracker','scam type',label,*icbbb('BBB','scam type',label))
ftc=read('ftc-sentinel-subcategory-by-edition')
for group,label in ftc[['category','subcategory']].drop_duplicates().itertuples(index=False,name=None):
 g=norm(group); k=norm(label); scope='ambiguous_or_other'; family='Unmapped / mixed'; reason='FTC detailed reporting category may include non-fraud consumer complaints; no inferred scam count.'
 if g=='identity theft':scope,family,reason='identity_misuse_or_payment_fraud','Identity misuse','FTC identity theft type kept separate from fraud.'
 elif g=='imposter scams':
  scope='reported_scam_family'; family='Relationship / romance' if 'romance' in k else 'Impersonation'; reason='Explicit imposter/romance source category.'
 elif 'fake check' in k or 'counterfeit check' in k:scope,family,reason='reported_scam_family','Fake check / overpayment','Explicit source scam label.'
 elif 'foreign money' in k and 'scam' in k:scope,family,reason='reported_scam_family','Advance fee / prizes','Explicit source scam label.'
 elif 'job scams' in k:scope,family,reason='reported_scam_family','Employment / business opportunity','Mixed job scam/employment agency source label; no finer split.'
 elif g=='prizes sweepstakes and lotteries':scope,family,reason='reported_scam_family','Advance fee / prizes','Source category; not necessarily financial loss.'
 elif 'credit bureaus' in g or 'credit information furnishers' in k or 'protection' in k:scope,family,reason='prevention_or_restoration_or_other','Protection / credit reporting','Not counted as scams without a fraud type.'
 elif g=='unspecified reports' and any(x in k for x in ('unsolicited','unwanted')):scope,family,reason='delivery_signal','Unwanted contact','Unwanted contacts can be legitimate or fraudulent.'
 elif 'investment' in g:family='Investment'
 elif 'business and job' in g:family='Employment / business opportunity'
 elif 'online shopping' in g or 'catalog sales' in g or 'internet auction' in g:family='Purchase / non-delivery'
 elif 'privacy data security' in g:family='Data breach'
 add('FTC Sentinel',group,label,scope,family,reason)
cf=read('cfpb-candidate-label-classification')
for product,issue,sub,cl in cf[['product','issue','sub_issue','preliminary_class']].itertuples(index=False,name=None):
 scope,family={'explicit fraud or scam label':('reported_fraud_or_scam_unspecified','Unspecified fraud or scam'),'identity theft label':('identity_misuse_or_payment_fraud','Identity misuse'),'possible unauthorized or mismatched account':('ambiguous_account_misuse','Possible account misuse'),'prevention or protection service':('prevention_or_restoration','Protection / credit reporting')}.get(cl,('ambiguous_or_other','Unmapped / mixed'))
 add('CFPB',product,issue+' | '+sub,scope,family,'Consumer issue/sub-issue label; neither verified fraud nor victim count.')
dnc=read('dnc-recent-daily-aggregates')
for label in sorted(dnc.subject.unique()):
 add('FTC Do Not Call','call topic',label,'delivery_signal','Impersonation signal' if 'pretending' in label.lower() else 'Unwanted contact','Complaint about unwanted contact; not confirmed scam, unique victim or loss.')
assert len(rows)==len(set((r['source'],r['source_group'],r['source_label']) for r in rows))
save('scam-taxonomy-crosswalk-v1',rows)
# Historic editions: fixed latest vintage for FTC, latest available edition by FY for DNC.
national=read('ftc-sentinel-national-by-edition')
n=national[national.edition==2024].sort_values('calendar_year')
assert len(n)==24 and not n.calendar_year.duplicated().any()
dnc_hist=read('ftc-dnc-national-by-edition'); dnc_hist=dnc_hist[dnc_hist.call_type=='Total'].sort_values('edition').drop_duplicates('fiscal_year',keep='last').sort_values('fiscal_year')
# Historic source-specific annual losses and top fraud categories.
loss=[]; categories=[]
def number(s):return int(re.sub(r'[^0-9]','',s))
for p in sorted((B/'raw/ftc-sentinel-data').glob('*.zip')):
 y=int(p.name[:4]); z=zipfile.ZipFile(p)
 for member in z.namelist():
  if member.endswith('Fraud_Reports_by_Amount_Lost.csv'):
   rr=list(csv.reader(z.read(member).decode('utf-8-sig',errors='replace').splitlines()))
   vals={r[0].strip():r[1].strip() for r in rr if len(r)>1}
   keys=['Number of Fraud Reports','Reports with $ Loss','Total $ Loss','Median $ Loss']
   if all(k in vals and re.search(r'\d',vals[k]) for k in keys):
    loss.append(dict(year=y,reports=number(vals[keys[0]]),loss_reports=number(vals[keys[1]]),total_loss_usd=number(vals[keys[2]]),median_loss_usd=number(vals[keys[3]]),source_table=member))
  if member.endswith('Report_Type.csv'):
   rr=list(csv.reader(z.read(member).decode('utf-8-sig',errors='replace').splitlines()))
   active=False
   for r in rr:
    if r and r[0].strip()=='Top 10 Categories':active=True;continue
    if active and r and r[0].strip().isdigit() and len(r)>=6:
     if not all(re.search(r'\d',v) for v in r[2:6]):continue
     if 'M' not in r[4]:continue
     categories.append(dict(year=y,rank=int(r[0]),category=r[1],reports=number(r[2]),pct_reporting_loss=float(r[3].strip().strip('%')),reported_loss_usd=number(r[4])*1000000,median_loss_usd=number(r[5]),source_table=member))
     if r[0].strip()=='10':break
save('ftc-fraud-annual-loss-as-published',loss); save('ftc-top-fraud-categories-as-published',categories)
assert len([x for x in categories if x['year']==2024])==10
assert next(x for x in loss if x['year']==2024)['total_loss_usd']==12537194708
states=read('ftc-sentinel-state-fraud-by-edition'); states=states[states.edition==2024].sort_values('state')
age=read('ftc-sentinel-age-by-edition'); age=age[age.edition==2024]
cfy=read('cfpb-candidate-class-state-year'); cfy=cfy.groupby(['year','preliminary_class'],as_index=False).complaints.sum()
bs=bbb[bbb.report_year==2025]; bt=read('bbb-risk-trend-2020-2025')
state_ic=ic[(ic.year==2025)&(ic.panel=='2025 State Reports')&(ic.category_kind=='crime_type')&(ic.metric.isin(['victim_count','victim_loss_usd']))]
st_ic=state_ic.pivot(index=['state','source_category'],columns='metric',values='value').reset_index().fillna(0)
# Specialty figures are from distinct named national PDF sections, not summed state rows.
special=[
 dict(label='Adults age 60+',complaints=201266,loss_usd=7748911371,year=2025,source_page=6,note='Age-known subset of IC3 reports; not all are scams.'),
 dict(label='Complainants age 17 or younger',complaints=13168,loss_usd=12988892,year=2025,source_page=34,note='Reported cybercrime against minors; not equivalent to FTC under-20 band.'),
 dict(label='Cryptocurrency involvement',complaints=181565,loss_usd=11366000000,year=2025,source_page=52,note='Overlapping descriptor, not a distinct additive scam category. Rounded losses.'),
 dict(label='Crypto investment fraud',complaints=61559,loss_usd=7228000000,year=2025,source_page=53,note='Subset; rounded losses.'),
 dict(label='Cryptocurrency ATM/kiosk use',complaints=13460,loss_usd=389000000,year=2025,source_page=53,note='Payment channel subset; rounded losses.'),
]
save('ic3-2025-specialty-national-highlights',special)
def records(df):return json.loads(df.to_json(orient='records'))
out=dict(as_of='2026-12-19',ftc_national=records(n),ftc_loss=loss,ftc_categories=categories,ftc_states=records(states),ftc_age=records(age),bbb_types=records(bs),bbb_history=records(bt),dnc_history=records(dnc_hist),cfpb_history=records(cfy),ic3_state=records(st_ic),ic3_total=dict(year=2025,complaints=1008597,loss_usd=20877000000,scope='Worldwide IC3 intake, rounded losses'),ic3_special=special,source_links={'FTC Sentinel':'https://www.ftc.gov/policy-notices/open-government/data-sets','FBI IC3':'https://www.ic3.gov/AnnualReport/Reports','BBB Scam Tracker':'https://bbbmarketplacetrust.org/riskreport/','CFPB':'https://www.consumerfinance.gov/data-research/consumer-complaints/','FTC Do Not Call':'https://www.ftc.gov/policy-notices/open-government/data-sets/do-not-call-data'},taxonomy_summary=records(pd.DataFrame(rows).groupby(['source','scope']).size().reset_index(name='source_labels')))
(D/'scam-dashboard-v1.json').write_text(json.dumps(out,separators=(',',':')))
print('taxonomy',len(rows),'annual losses',len(loss),'top fraud categories',len(categories),'FTC state jurisdictions',len(states),'IC3 categories',len(st_ic),'dashboard KB',(D/'scam-dashboard-v1.json').stat().st_size//1024)
