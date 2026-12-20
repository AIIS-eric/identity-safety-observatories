"""Build dated, reproducible national analytical release; no individual-level PII.
Input: official Census SCPRC-EST2026-18+POP workbook, fixed validated Observatory
public JSON datasets. Output: compact national summary and multi-state candidate CSV."""
import csv,datetime as dt,hashlib,json,pathlib,re,sys,unicodedata
from collections import Counter,defaultdict
import openpyxl
BASE=pathlib.Path(__file__).resolve().parent.parent
PUB=BASE/'public'/'observatory'
LIB=BASE/'lib'
DATE='2026-12-19'
FILE=pathlib.Path(sys.argv[1])
SOURCE='https://www2.census.gov/programs-surveys/popest/tables/2020-2026/state/detail/SCPRC-EST2026-18%2BPOP.xlsx'
names={'ca':'California','de':'Delaware','hi':'Hawaii','ia':'Iowa','id':'Idaho','ma':'Massachusetts','me':'Maine','or':'Oregon','sc':'South Carolina','tx':'Texas','wa':'Washington','wi':'Wisconsin'}
sheet=openpyxl.load_workbook(FILE,read_only=True,data_only=True).active
pop={}
for name,total,adults,*_ in sheet.values:
 if not isinstance(name,str) or not isinstance(total,int) or not isinstance(adults,int):continue
 name=name.lstrip('.')
 if name=='United States':us={'residents':total,'adults':adults}
 elif name in names.values():pop[next(k for k,v in names.items() if v==name)]={'residents':total,'adults':adults}
assert set(pop)==set(names) and us['adults']<us['residents']
coverage={'source':SOURCE,'sourcePage':'https://www.census.gov/data/tables/time-series/demo/popest/2020s-state-detail.html','table':'SCPRC-EST2026-18+POP','date':'2026-07-01','sha256':hashlib.sha256(FILE.read_bytes()).hexdigest(),'us':us,'states':pop,'covered':{k:sum(r[k] for r in pop.values()) for k in us}}
def read(p):return json.loads(p.read_text())
allrows=[];source_hashes={}
def digest(p):source_hashes[str(p.relative_to(BASE))]=hashlib.sha256(p.read_bytes()).hexdigest()
def append(s,org,date,ref,source):
 allrows.append({'state':s,'organization':org,'date':date or '', 'ref':str(ref),'source':source or ''})
p=PUB/f'history-records-{DATE}.json';digest(p);a=read(p)
for r in a['ca']:append('ca',r['organization'],r['reportedDate'],r['snapshotRowId'],r['sourceUrl'])
for r in a['wa']:append('wa',r['organization'],r['submittedDate'],r['waNoticeId'],r['sourceUrl'])
p=PUB/f'de-history-{DATE}.json';digest(p)
for i,r in enumerate(read(p)['records']):append('de',r['organization'],r['noticeDate'],i+1,r['sourceUrl'])
for s in names:
 if s in ('ca','wa','de'):continue
 p=PUB/'states'/DATE/f'{s}-records-{DATE}.json';digest(p)
 for r in read(p)['records']:append(s,r['organization'],r['reported_date'],r['id'],r.get('notice_url') or r.get('source_url'))
assert len(allrows)==34118
def norm(s):
 # Strict name match; case, Unicode marks, punctuation/spacing normalized,
 # but no suffix removal, alias, fuzzy matching, or corporate-family assumptions.
 s=unicodedata.normalize('NFKD',s.casefold()).replace('&',' and ')
 s=''.join(c for c in s if not unicodedata.combining(c))
 return ' '.join(re.findall(r'[a-z0-9]+',s))
def dtval(s):
 try:
  d=dt.date.fromisoformat(s)
  if d<dt.date(2010,1,1) or d>dt.date.fromisoformat(DATE):return None
  return d
 except (ValueError,TypeError):return None
buckets=defaultdict(list);unmatched=Counter()
for r in allrows:
 if not dtval(r['date']):unmatched['missingOrInvalidDate']+=1;continue
 key=norm(r['organization'] or '')
 if not key or key in {'unknown','not available','organization not listed','not disclosed','n a','none','undisclosed'}:unmatched['missingOrGenericName']+=1;continue
 buckets[key].append(r)
def clusters(window):
 out=[]
 for key,items in buckets.items():
  items.sort(key=lambda r:(r['date'],r['state'],r['ref']))
  # Every cluster must be within the fixed window of its earliest report;
  # prevents chain-linking separate reports indefinitely.
  chunk=[];anchor=None
  for r in items:
   d=dtval(r['date'])
   if anchor is None or (d-anchor).days>window:
    if chunk:out.append(chunk)
    chunk=[];anchor=d
   chunk.append(r)
  if chunk:out.append(chunk)
 return out
def group_summary(chunk):
 return {'organization':chunk[0]['organization'].strip(),'first':chunk[0]['date'],'last':chunk[-1]['date'],'states':sorted(set(r['state'] for r in chunk)),'rows':len(chunk),'sourceRefs':[{'state':r['state'],'ref':r['ref'],'date':r['date'],'source':r['source']} for r in chunk]}
def profile(groups):
 breadth=Counter(len(set(r['state'] for r in g)) for g in groups)
 return {'groups':len(groups),'oneState':breadth[1],'twoPlus':sum(v for k,v in breadth.items() if k>=2),'fivePlus':sum(v for k,v in breadth.items() if k>=5),'all12':breadth[12],'breadth':dict(sorted(breadth.items())),'eligibleRows':sum(map(len,groups))}
g=clusters(45);ms=[group_summary(c) for c in g if len(set(r['state'] for r in c))>=2]
ms.sort(key=lambda x:(-len(x['states']),-x['rows'],x['first'],x['organization']))
# Export candidate groups with source-linked audit trail (JSON). No claim of incident identity.
dest=PUB/'national'/DATE;dest.mkdir(parents=True,exist_ok=True)
(dest/'multistate-candidates.json').write_text(json.dumps({'capture':DATE,'windowDays':45,'unit':'exact normalized organization + bounded report-date candidate cluster','groups':ms},ensure_ascii=False,separators=(',',':')))
with (dest/'multistate-candidates.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['organization','first_report_date','last_report_date','observed_states','state_count','source_rows'])
 for m in ms:
  name=m['organization'];w.writerow([("'"+name if name.startswith(('=','+','-','@','\r','\t')) else name),m['first'],m['last'],';'.join(m['states']),len(m['states']),m['rows']])
# Full-year fixed panel with stable available history for 2020–2025.
# Excludes provisional MA 2019–2022, partial TX/ME/HI, Idaho starts 2021,
# and selective WI reporting. No source coverage or threshold equivalence asserted.
panel=['ca','de','ia','or','sc','wa'];trend={str(y):{s:0 for s in panel} for y in range(2020,2026)}
ytd={str(y):{s:0 for s in panel} for y in [2025,2026]}
for r in allrows:
 d=dtval(r['date']);s=r['state']
 if d and s in panel:
  y=str(d.year)
  if y in trend:trend[y][s]+=1
  if y in ytd and (d.month,d.day)<=(11,30):ytd[y][s]+=1
# Expose coverage of source data and source-specific measurements without pooling.
summary={'release':DATE,'sourceRowCount':len(allrows),'sourceHashes':source_hashes,'population':coverage,'trend':{'panel':panel,'years':trend,'ytd':ytd,'cutoff':'November 30','notes':'Same six sources, valid reported dates; differing reporting rules and source changes limit comparability. 2026 incomplete; compare equal cutoff.'},'overlap':{'windowDays':45,'counts':profile(g),'excluded':dict(unmatched),'sensitivity':{str(n):profile(clusters(n)) for n in [30,60]},'examples':[dict(m,sourceRefs=m['sourceRefs'][:1]) for m in ms[:8]],'csv':'/observatory/national/'+DATE+'/multistate-candidates.csv','json':'/observatory/national/'+DATE+'/multistate-candidates.json'},'externalBenchmark':{'name':'Equifax (2017)','reportedSSNs':145500000,'peopleAffected':147000000,'source':'https://www.ftc.gov/news-events/news/press-releases/2019/07/equifax-pay-575-million-part-settlement-ftc-cfpb-states-related-2017-data-breach'}}
assert summary['overlap']['counts']['eligibleRows']+sum(unmatched.values())==len(allrows)
(LIB/'observatory-national.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
(dest/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
print('population',coverage['covered'],us,coverage['covered']['residents']/us['residents'],coverage['covered']['adults']/us['adults'])
print('overlap',summary['overlap']['counts'],unmatched)
print('panel',[(y,sum(c.values())) for y,c in trend.items()],'YTD',[(y,sum(c.values())) for y,c in ytd.items()])
print('examples',[(m['organization'],m['first'],m['states'],m['rows']) for m in ms[:8]])
