"""Bounded diagnostic of public endpoints; no header impersonation or block evasion."""
import hashlib,json,time,urllib.request,urllib.error
from datetime import datetime,timezone
from pathlib import Path
P=Path(__file__).resolve().parents[1]
S=P/'sources/failed_unresolved_expansion_2026-12-01/access'
S.mkdir(parents=True,exist_ok=True)
UA='CAMP4Research/1.0 (research project; contact: https://github.com/potpotman123/CAMP4)'
targets=[
 ('sec_submissions','https://data.sec.gov/submissions/CIK0000875045.json'),
 ('sec_documentation','https://www.sec.gov/search-filings/edgar-application-programming-interfaces'),
 ('sec_archive_index','https://www.sec.gov/Archives/edgar/full-index/2023/QTR1/index.json'),
 ('ctg_control','https://clinicaltrials.gov/api/v2/version'),
 ('ctg_failure_count','https://clinicaltrials.gov/api/v2/studies?filter.overallStatus=TERMINATED,WITHDRAWN,SUSPENDED,UNKNOWN&pageSize=1&countTotal=true&format=json&fields=NCTId,BriefTitle,OverallStatus')]
out=[]
for name,url in targets:
    path=S/(name+'.body');meta=S/(name+'.json')
    if meta.exists():
        row=json.loads(meta.read_text());out.append(row);print(json.dumps(row),flush=True);continue
    start=time.monotonic()
    try:
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'application/json,text/html;q=0.9,*/*;q=0.5'}),timeout=30)
        except urllib.error.HTTPError as e:r=e
        with r:
            body=r.read(1500000)
            row={'name':name,'url':url,'status':r.status,'headers':{k:r.headers.get(k) for k in ['Content-Type','Server','Retry-After','Content-Length']},
                 'retrieved_at':datetime.now(timezone.utc).isoformat(),'seconds':round(time.monotonic()-start,3),
                 'sha256':hashlib.sha256(body).hexdigest(),'bytes_saved':len(body),
                 'request_user_agent':UA,'body_preview':body[:650].decode(errors='replace')}
        path.write_bytes(body)
    except Exception as e:row={'name':name,'url':url,'error':str(e)}
    meta.write_text(json.dumps(row,indent=2)+'\n');out.append(row)
    print(json.dumps(row),flush=True);time.sleep(1)
(S/'diagnosis.json').write_text(json.dumps(out,indent=2)+'\n')
