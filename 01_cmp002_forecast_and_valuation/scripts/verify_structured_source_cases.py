"""Bounded primary source captures for discovered identity errors and trial scope."""
import concurrent.futures, datetime, gzip, hashlib, json, urllib.request
from structured_resolution_pilot import P,D,S,dump,fetch

HTML={
 'kpg121_nci':'https://www.cancer.gov/publications/dictionaries/cancer-drug/def/lenalidomide-analog-kpg-121',
 'kpg121_company':'https://www.kangpugroup.com/research_development/pipeline.html',
 'alt801_nci':'https://www.cancer.gov/publications/dictionaries/cancer-drug/def/il-2-recombinant-fusion-protein-alt-801',
 'alt801_paper':'https://pubmed.ncbi.nlm.nih.gov/21994418/',
 'yh12852_company':'https://www.processapharmaceuticals.com/investors/sec-filings/all-sec-filings/content/0001493152-21-006807/form10-k.htm',
}

def main():
    out=[]
    for key,url in HTML.items():
        path=S/'identity_checks'/(key+'.html.gz');path.parent.mkdir(parents=True,exist_ok=True)
        try:
            if path.exists():raw=gzip.decompress(path.read_bytes())
            else:
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as r:raw=r.read()
                path.write_bytes(gzip.compress(raw,mtime=0))
            out.append({'source_id':key,'url':url,'file':str(path.relative_to(P)),'retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256_decoded':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'status':'captured'})
        except Exception as e:out.append({'source_id':key,'url':url,'status':'capture_failed','error':str(e),'fallback':'Web-reader excerpt and URL in identity correction ledger; no raw-file capture claimed'})
    ids=['NCT01670994','NCT02826603','NCT04728360','NCT02175121','NCT05023551','NCT03615040','NCT00758953','NCT00185341','NCT00421109','NCT03709316','NCT00132873','NCT01626872']
    def trial(n):
        path=S/'targeted_trials'/(n+'.json.gz')
        js=fetch('https://clinicaltrials.gov/api/v2/studies/'+n,path)
        return {'nct_id':n,'source_file':str(path.relative_to(P)),'source_update':js['protocolSection']['statusModule'].get('lastUpdatePostDateStruct'),'eligibility_healthy_volunteers':js['protocolSection'].get('eligibilityModule',{}).get('healthyVolunteers')}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:trials=list(pool.map(trial,ids))
    dump(D/'targeted_source_manifest.json',{'html':out,'trial_enrichment':trials,'scope':'Twelve targeted metadata lookups; no full registry redownload. Duplicate registry evidence is not independent validation.'})
    print(json.dumps({'html':[(r['source_id'],r['status']) for r in out],'trials':len(trials)},indent=2))

if __name__=='__main__':main()
