"""Reproduce AIIS's dated industry dashboard from immutable normalized source files.
No victim-level data. Counts are filing entries, not deduplicated events or people.
"""
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median
import csv, json, hashlib, datetime

BASE=Path(__file__).resolve().parent.parent
PUB=BASE/'public'/'observatory'
DATE='2026-12-19'
WA=PUB/f'wa-history-{DATE}.csv'
MA=PUB/'states'/DATE/f'ma-records-{DATE}.csv'
OUT=PUB/'industry'/DATE
OUT.mkdir(parents=True,exist_ok=True)
GROUPS=['Healthcare','Financial services','Education','Nonprofit','Government','Other / general business']
WA_MAP={'Health':'Healthcare','Finance':'Financial services','Education':'Education','Non-Profit/Charity':'Nonprofit','Government':'Government','Business':'Other / general business'}
MA_MAP={'Health Care':'Healthcare','Medical':'Healthcare','Financial Services Company':'Financial services','Banks & Credit Unions':'Financial services','B a n k s & C r e d i t U n i o n s':'Financial services','Insurance Company':'Financial services','Educational':'Education','Not-for-profit':'Nonprofit','Not-For-Profit':'Nonprofit','State Government':'Government','Local Government':'Government','Federal Government':'Government','Governent':'Government'}
def amount(v):
    if v=='':return None
    assert v.isdigit(), repr(v)
    return int(v)
def rows(path, state):
    result=[]
    with path.open(encoding='utf-8-sig',newline='') as f:
        for x in csv.DictReader(f):
            date=x['submittedDate'] if state=='wa' else x['reported_date']
            try: year=datetime.date.fromisoformat(date).year
            except (ValueError,TypeError):continue
            if not (2020<=year<=2025 if state=='wa' else 2024<=year<=2025):continue
            raw=x['industry'] if state=='wa' else x['organization_type']
            if state=='wa':
                assert raw in WA_MAP
                sector=WA_MAP[raw]
                labels=x['sourceInformationTypes'].split(' | ')
                eligible=x['identityAttributesStatus']=='source categories recorded'
                ssn=('Social Security Number' in labels) if eligible else None
                static=(('Social Security Number' in labels) or ('Full Date of Birth' in labels)) if eligible else None
                affected=amount(x['washingtoniansAffected'])
                ref=x['waNoticeId']
            else:
                sector=MA_MAP.get(raw,'Other / general business')
                ssn={'yes':True,'no':False}.get(x['ssn'])
                static=None # DOB was not reported as a separate field; no inference.
                affected=amount(x['affected_residents'])
                ref=x['id']
            result.append({'year':year,'raw':raw or 'Unclassified','sector':sector,'affected':affected,'ssn':ssn,'ssnOrDob':static,'ref':ref})
    assert len({x['ref'] for x in result})==len(result)
    return result
def metrics(rr):
    affected=[r['affected'] for r in rr if r['affected'] is not None]
    ssn=[r['ssn'] for r in rr if r['ssn'] is not None]
    static=[r['ssnOrDob'] for r in rr if r['ssnOrDob'] is not None]
    return {'filings':len(rr),'affectedKnown':len(affected),'reportedExposures':sum(affected),'averageMagnitude':round(sum(affected)/len(affected),6) if affected else None,'medianMagnitude':median(affected) if affected else None,'above10000':sum(n>10000 for n in affected),'ssnEligible':len(ssn),'ssnPositive':sum(ssn),'staticEligible':len(static),'staticPositive':sum(static)}
def roll(rr, key, ordered=None):
    g=defaultdict(list)
    for r in rr:g[r[key]].append(r)
    return [{'name':k,**metrics(g[k])} for k in (ordered or sorted(g,key=lambda x:(-len(g[x]),x)))]
def sensitivity(rr):
    known=sorted([r for r in rr if r['affected'] is not None],key=lambda r:(-r['affected'],r['ref']))
    ans=[]
    for n in (0,1,5):
        z=known[n:]
        ans.append({'excludeLargest':n,'allExposures':sum(r['affected'] for r in z),'healthExposures':sum(r['affected'] for r in z if r['sector']=='Healthcare')})
    return ans
def source(state, rr):
    recent=[r for r in rr if r['year'] in (2024,2025)]
    annual={str(y):roll([r for r in rr if r['year']==y],'sector',GROUPS) for y in sorted({r['year'] for r in rr})}
    return {'name':'Washington' if state=='wa' else 'Massachusetts','totals':metrics(recent),'sectors':roll(recent,'sector',GROUPS),'categoryDetail':roll(recent,'raw'),'annual':annual,'healthSensitivity':sensitivity(recent),'sourceUrl':'https://data.wa.gov/Consumer-Protection/Data-Breach-Notifications-Affecting-Washington-Res/sb4j-ca4h' if state=='wa' else 'https://www.mass.gov/lists/data-breach-notification-reports','sourceFile':'/observatory/'+(f'wa-history-{DATE}.csv' if state=='wa' else f'states/{DATE}/ma-records-{DATE}.csv'),'notes':'Official notifying-entity industry labels; WA Business shown as General business. Calendar submission dates, not the state fiscal reporting year.' if state=='wa' else 'Official reporting organization types grouped as described in methodology. Other / unknown includes unmatched labels, commercial categories, two blank labels and one withdrawn entry; all published source rows retained. DOB is not separately measured.'}
wa,ma=rows(WA,'wa'),rows(MA,'ma')
assert len(wa)==1250 and len(ma)==4484
summary={'release':DATE,'period':'2024–2025 (completed calendar years, reported dates)','unit':'reported filing entries; resident exposures are reported counts, potentially repeated','threshold':'strictly greater than 10,000 reported residents per filing, among filings with a known affected count','sourceHashes':{str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [WA,MA]},'mapping':{'wa':WA_MAP,'ma':MA_MAP,'maFallback':'Other / general business (displayed as Other / unknown)'},'sources':{'wa':source('wa',wa),'ma':source('ma',ma)}}
for s in summary['sources'].values():
    for k,v in s['totals'].items():
        if k in ('averageMagnitude','medianMagnitude'):continue
        assert sum(x[k] for x in s['sectors'])==v,(s['name'],k)
        assert sum(x[k] for x in s['categoryDetail'])==v,(s['name'],k)
    assert sum(x['filings'] for y in ('2024','2025') for x in s['annual'][y])==s['totals']['filings']
assert summary['sources']['wa']['totals']['filings']==437
assert summary['sources']['ma']['totals']['filings']==4484
assert summary['sources']['wa']['totals']['reportedExposures']==13325227
assert summary['sources']['ma']['totals']['reportedExposures']==7682250
for path in (BASE/'lib'/'observatory-industry.json',OUT/'summary.json'):
    path.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
with (OUT/'sector-metrics.csv').open('w',newline='') as f:
    fields=['jurisdiction','period','categoryLevel','name',*metrics([]).keys()]
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
    for key,s in summary['sources'].items():
        for level in ('sectors','categoryDetail'):
            for r in s[level]:w.writerow({'jurisdiction':key,'period':'2024–2025','categoryLevel':level,**r})
        for y,arr in s['annual'].items():
            for r in arr:w.writerow({'jurisdiction':key,'period':y,'categoryLevel':'sectors',**r})
for key,s in summary['sources'].items():
    print(key,s['totals'])
    for r in s['sectors']:print(r)
