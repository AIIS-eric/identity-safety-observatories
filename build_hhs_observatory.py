"""Normalize official OCR HIPAA table exports (active and archive). Usage:
python build_hhs_observatory.py active.csv archive.csv YYYY-MM-DD OUTPUT_DIR
Retain original source counts and hash; structured release excludes free-text descriptions.
"""
import csv, hashlib, json, sys, datetime, pathlib, statistics, collections, io
import argparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('active', type=pathlib.Path)
parser.add_argument('archive', type=pathlib.Path)
parser.add_argument('release', type=datetime.date.fromisoformat)
parser.add_argument('output', type=pathlib.Path)
args = parser.parse_args()
active, archive, release, out = args.active, args.archive, args.release.isoformat(), args.output
out.mkdir(parents=True,exist_ok=True)
source='https://ocrportal.hhs.gov/ocr/breach/breach_report_hip.jsf'
rows=[];inputs={}
for status,filename in [('under_investigation',active),('archive',archive)]:
 raw=pathlib.Path(filename).read_bytes()
 table=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))));headers=table.pop(0)
 assert len(headers)==9 and headers[1:7]==['State','Covered Entity Type','Individuals Affected','Breach Submission Date','Type of Breach','Location of Breached Information'] and headers[8]=='Web Description',headers
 assert all(len(r)==9 for r in table)
 inputs[status]={'rows':len(table),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'source':source}
 for i,r in enumerate(table,1):
  name,state,entity,count,date,kind,loc,ba,desc=r
  date=datetime.datetime.strptime(date,'%m/%d/%Y').date().isoformat()
  n=int(count.replace(',','')) if count.strip() else None
  assert n is None or n>=500
  rows.append({'source_row_id':f'{status}:{i}','status':status,'reporting_entity':name.strip(),'reporting_state':state.strip(),'entity_type':entity.strip(),'individuals_affected_reported':n,'submission_date':date,'breach_type':kind.strip(),'information_location':loc.strip(),'business_associate_present':ba.strip(),'description_available':bool(desc.strip()),'source_url':source})
assert len(rows)==sum(x['rows'] for x in inputs.values())
assert all(r['reporting_entity'] for r in rows)
def metrics(rs):
 ns=[r['individuals_affected_reported'] for r in rs if r['individuals_affected_reported'] is not None]
 return dict(filings=len(rs),known=len(ns),exposures=sum(ns),median=statistics.median(ns) if ns else None,mean=round(statistics.mean(ns),1) if ns else None)
def group(fn):
 groups=collections.defaultdict(list)
 for r in rows:groups[fn(r)].append(r)
 return [{'name':k or 'Not specified',**metrics(v)} for k,v in sorted(groups.items())]
def multigroup(fn):
 groups=collections.defaultdict(list)
 for r in rows:
  keys={s.strip() for s in fn(r).split(',') if s.strip()} or {'Not specified'}
  for k in keys:groups[k].append(r)
 return [{'name':k,**metrics(v)} for k,v in sorted(groups.items())]
structured_fields=['reporting_entity','reporting_state','entity_type','individuals_affected_reported','submission_date','breach_type','information_location','business_associate_present']
dups=collections.Counter(tuple(r[k] for k in structured_fields) for r in rows)
summary={'release':release,'source':source,'from':min(r['submission_date'] for r in rows),'through':max(r['submission_date'] for r in rows),'inputs':inputs,'totals':metrics(rows),'years':group(lambda r:r['submission_date'][:4]),'entityTypes':group(lambda r:r['entity_type']),'breachTypes':multigroup(lambda r:r['breach_type']),'locations':multigroup(lambda r:r['information_location']),'states':group(lambda r:r['reporting_state']),'status':group(lambda r:r['status']),'duplicateStructuredRows':sum(n-1 for n in dups.values() if n>1),'descriptionsAvailable':sum(r['description_available'] for r in rows),'businessAssociate':group(lambda r:r['business_associate_present']),'largest':[dict(r) for r in sorted(rows,key=lambda r:r['individuals_affected_reported'] or 0,reverse=True)[:10]],'limitations':['Public HIPAA reports of breaches involving unsecured protected health information affecting 500 or more individuals; smaller breaches are not comprehensively represented.','Reporting-entity state is not residence of affected people. Report submission date is not breach occurrence date.','Counts are summed reported exposures, not distinct people; repeat notifications and entities affected by a shared service provider can overlap.','The active and archive table populations are combined as source records; identical structured rows are retained and flagged as possible duplicates, not assumed to be the same incident.','Breach-type and information-location fields can contain multiple categories. Category counts overlap and must not be summed.','One missing affected count is retained as null and excluded from magnitude calculations. The free-text narrative is not republished in this normalized download; its presence is flagged and the original can be consulted at HHS.','SSN, date of birth and dynamic-authentication attributes are not systematically identified in these tables. PHI exposure does not establish any particular identity attribute or actual fraud.','HHS also publishes separate 42 CFR Part 2 reports; those are not part of this HIPAA snapshot and may overlap.']}
def write_json(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
with (out/'records.csv').open('w',newline='',encoding='utf-8') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
write_json(out/'records.json',rows);write_json(out/'summary.json',summary)
print(json.dumps({k:summary[k] for k in ['from','through','totals','years','duplicateStructuredRows','inputs']},indent=2))
