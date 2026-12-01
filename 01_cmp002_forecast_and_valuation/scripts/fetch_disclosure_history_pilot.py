"""Small SEC metadata/HTML pilot; no paid services, OCR, or unbounded search."""
import hashlib, json, re, time, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

P=Path(__file__).resolve().parents[1]
S=P/'sources/public_history_reconstruction_2026-12-01/disclosures'
O=P/'data/public_history_reconstruction_2026-12-01'
S.mkdir(parents=True,exist_ok=True)
UA='CAMP4Research/1.0 (https://github.com/potpotman123/CAMP4)'
log=[]

def get(url,name):
    f=S/name; m=S/(name+'.meta.json')
    try:
        if not f.exists():
            start=time.monotonic()
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=30) as r:
                b=r.read(); content_type=r.headers.get('Content-Type')
            f.write_bytes(b)
            m.write_text(json.dumps({'url':url,'retrieved_at':datetime.now(timezone.utc).isoformat(),
                'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'content_type':content_type,
                'seconds':round(time.monotonic()-start,3)},indent=2)+'\n')
            time.sleep(0.6)
        log.append({'status':'captured','file':str(f.relative_to(P)),**json.loads(m.read_text())})
        return f
    except Exception as e:
        log.append({'status':'access_error','url':url,'error':f'{type(e).__name__}: {e}'})
        return None

class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ['script','style','ix:header']: self.hidden+=1
        if tag in ['p','div','tr','li','h1','h2','h3','br'] and not self.hidden:self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ['script','style','ix:header']:self.hidden=max(0,self.hidden-1)
        if tag in ['p','div','tr','li'] and not self.hidden:self.parts.append('\n')
    def handle_data(self,d):
        if not self.hidden:self.parts.append(d)
    def text(self):return '\n'.join(re.sub(r'\s+',' ',s).strip() for s in ''.join(self.parts).splitlines() if s.strip())

def rows(d):
    return [dict(zip(d.keys(),v)) for v in zip(*d.values())] if d else []

filings=[]
for cik,company in [('0000875045','Biogen'),('0001623526','Stoke')]:
    f=get('https://data.sec.gov/submissions/CIK'+cik+'.json',company+'_submissions.json')
    if not f:continue
    d=json.loads(f.read_text()); rr=rows(d['filings']['recent'])
    # One older historical chunk, only if needed for the Biogen 2022/2023 discontinuation test.
    if company=='Biogen' and not any(r['form']=='10-K' and r['filingDate'].startswith('2023') for r in rr):
        candidates=[x for x in d['filings'].get('files',[]) if x['filingFrom']<='2023-03-01' and x['filingTo']>='2023-01-01']
        for x in candidates[:1]:
            h=get('https://data.sec.gov/submissions/'+x['name'],company+'_historical_submissions.json')
            if h:rr+=rows(json.loads(h.read_text()))
    if company=='Biogen':
        chosen=[r for r in rr if r['form']=='10-K' and r['filingDate'].startswith('2023')][:1]
    else:
        chosen=sorted([r for r in rr if r['form']=='10-Q' and r['filingDate']<='2026-11-16'],key=lambda x:x['filingDate'],reverse=True)[:1]
    for r in chosen:
        url='https://www.sec.gov/Archives/edgar/data/'+str(int(cik))+'/'+r['accessionNumber'].replace('-','')+'/'+r['primaryDocument']
        file=get(url,company+'_'+r['filingDate']+'_'+r['form']+'.html')
        record={'company':company,'cik':cik,'accession':r['accessionNumber'],'form':r['form'],
            'filing_date':r['filingDate'],'report_date':r.get('reportDate'),'url':url,'retrieval_success':bool(file)}
        if file:
            parser=Text();parser.feed(file.read_text(errors='replace')); text=parser.text()
            txt=file.with_suffix('.txt');txt.write_text(text)
            record.update(file=str(file.relative_to(P)),text_file=str(txt.relative_to(P)))
        filings.append(record)

# Accessible company HTML and official API documentation: fixed URLs, not a crawler.
for url,name in [
 ('https://investors.biogen.com/node/25326','biogen_biib078_2022-03-28.html'),
 ('https://www.nlm.nih.gov/pubs/techbull/ma24/ma24_clinicaltrials_api.html','nlm_api_documentation.html'),
 ('https://clinicaltrials.gov/api/v2/version','ctg_api_version.json')]:
    f=get(url,name)
    if f and name.endswith('.html'):
        parser=Text();parser.feed(f.read_text(errors='replace'));f.with_suffix('.txt').write_text(parser.text())

excerpts=[]
pattern=re.compile(r'BIIB0?78|BIIB100|BIIB104|BIIB118|vixotrigine|zorevunersen|STK.?001|EMPEROR',re.I)
for f in sorted(S.glob('*.txt')):
    lines=f.read_text().splitlines()
    for i,line in enumerate(lines):
        if pattern.search(line):
            excerpts.append({'file':str(f.relative_to(P)),'line':i+1,'text':'\n'.join(lines[max(0,i-1):min(len(lines),i+3)]),
                'event_acceptance':'candidate_passage_only; date, indication, actor and observed/planned status require review'})
(O/'disclosure_access_log.json').write_text(json.dumps(log,indent=2)+'\n')
(O/'disclosure_filings.json').write_text(json.dumps(filings,indent=2)+'\n')
(O/'disclosure_candidate_passages.json').write_text(json.dumps(excerpts,indent=2)+'\n')
print(json.dumps({'requests_or_cache_reads':len(log),'captured':sum(x['status']=='captured' for x in log),
    'access_errors':[x for x in log if x['status']!='captured'],'filings':filings,'candidate_passages':len(excerpts)},indent=2))
