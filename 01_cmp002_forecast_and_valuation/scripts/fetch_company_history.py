"""Bounded, cached public disclosure retrieval. No OCR, paid API or block evasion.

Input: JSON list of {id,url,kind,...provenance}. SEC hosts additionally require
SEC_RESEARCH_CONTACT containing a user-authorized email, never persisted here.
One request at a time; 1.1s spacing; stop a blocked host family on 403/429.
"""
import argparse,gzip,hashlib,json,os,re,time,urllib.request,urllib.error
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__();self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','ix:hidden'):self.hidden+=1
        if tag in ('p','div','br','tr','li','h1','h2','h3'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style','ix:hidden') and self.hidden:self.hidden-=1
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)
    def text(self):
        return '\n'.join(re.sub(r'\s+',' ',s).strip() for s in ''.join(self.parts).splitlines() if s.strip())

def host_family(url):
    host=urlparse(url).hostname or ''
    return 'sec.gov' if host=='sec.gov' or host.endswith('.sec.gov') else host

def recent_filings(payload,cik,cutoff):
    """Metadata discovery only: dated filings, not narrative programme events."""
    recent=payload.get('filings',{}).get('recent',payload)
    rows=[]
    for i,accession in enumerate(recent.get('accessionNumber',[])):
        def field(key):
            a=recent.get(key,[]);return a[i] if i<len(a) else None
        date=field('filingDate');form=field('form');doc=field('primaryDocument')
        if not date or date>cutoff or form not in {'10-K','10-K/A','10-Q','10-Q/A','8-K','20-F','20-F/A','6-K','S-1','F-1'}:continue
        rows.append({'cik':str(cik),'accession':accession,'filing_date':date,'form':form,
          'primary_document':doc,'url':f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-","")}/{doc}' if doc else None,
          'programme_event_inferred':False})
    return {'filing_candidates':rows,'older_submission_files':payload.get('filings',{}).get('files',[]),
            'limitation':'Metadata only; preserve older files and exhibits. Primary documents alone do not exhaust disclosures.'}

def run(plan_path,out):
    plan=json.loads(plan_path.read_text());assert len(plan)<=30
    out.mkdir(parents=True,exist_ok=True);blocked=set();results=[];total=0
    contact=os.getenv('SEC_RESEARCH_CONTACT','')
    for item in plan:
        name=item['id'];assert re.fullmatch(r'[a-zA-Z0-9_-]+',name)
        url=item['url'];family=host_family(url);meta=out/(name+'.meta.json');raw=out/(name+'.body.gz')
        if meta.exists():
            r=json.loads(meta.read_text());assert r['url']==url
            if raw.exists():assert hashlib.sha256(gzip.decompress(raw.read_bytes())).hexdigest()==r['sha256']
            if r.get('http_status') in [403,429]:blocked.add(family)
            results.append(r);continue
        row={**item,'retrieved_at':datetime.now(timezone.utc).isoformat(),'host_family':family,
             'request_identity':'CAMP4Research/1.0; authorized contact present' if family=='sec.gov' else 'CAMP4Research/1.0; public project URL',
             'contact_email_persisted':False}
        if total>=100000000:row['status']='skipped_batch_byte_limit'
        elif family in blocked:row['status']='skipped_blocked_host'
        elif family=='sec.gov' and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',contact):row['status']='pending_authorized_sec_contact'
        else:
            ua=f'CAMP4Research/1.0 research contact {contact}' if family=='sec.gov' else 'CAMP4Research/1.0 (https://github.com/potpotman123/CAMP4)'
            try:
                try:r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':ua,'Accept':'application/json,text/html,application/pdf;q=0.9,*/*;q=0.5'}),timeout=45)
                except urllib.error.HTTPError as e:r=e
                with r:
                    limit=min(20000000,100000000-total)
                    body=r.read(limit+1);total+=len(body)
                    assert len(body)<=limit,'Response exceeds document/batch byte bound'
                    row.update(http_status=r.status,content_type=r.headers.get('Content-Type'),final_url=r.url,
                               sha256=hashlib.sha256(body).hexdigest(),bytes=len(body))
                raw.write_bytes(gzip.compress(body,mtime=0));row['raw_file']=raw.name
                row['status']='retrieved' if row['http_status']==200 else 'http_error'
                if row['http_status'] in (403,429):blocked.add(family)
                if row['http_status']==200 and 'html' in (row['content_type'] or ''):
                    parser=TextExtractor();parser.feed(body.decode('utf-8',errors='replace'));text=parser.text()
                    (out/(name+'.txt')).write_text(text+'\n');row['text_file']=name+'.txt'
                elif row['http_status']==200 and 'json' in (row['content_type'] or ''):json.loads(body)
            except Exception as e:row.update(status='retrieval_error',error=type(e).__name__+': '+str(e))
            time.sleep(1.1)
        # Do not cache a missing-identity skip: an authorized retry must remain possible.
        if row['status'] not in ('pending_authorized_sec_contact','skipped_blocked_host','skipped_batch_byte_limit'):meta.write_text(json.dumps(row,indent=2)+'\n')
        results.append(row);print(json.dumps({k:row[k] for k in ('id','status','http_status','bytes') if k in row}),flush=True)
    (out/'manifest.json').write_text(json.dumps(results,indent=2)+'\n')
    return results

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args();run(a.plan,a.out)
