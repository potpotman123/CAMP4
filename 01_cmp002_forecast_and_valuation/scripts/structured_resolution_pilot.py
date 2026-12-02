"""Frozen sample and bounded structured-source acquisition. No outcome imputation."""
import argparse, collections, concurrent.futures, datetime, gzip, hashlib, json, re, time
import urllib.parse, urllib.request
from pathlib import Path
from reconstruct_public_history_pilot import P, readlines, writelines, dump, norm

BASE=P/'data/full_inventory_2026-12-01'
D=P/'data/structured_resolution_pilot'
S=P/'sources/structured_resolution_pilot'

def claim(r):
    ss=set(r['raw_ww_statuses'])
    live=ss & {'Phase I','Phase II','Phase III','Filed'}
    market=ss & {'Marketed','Approved'}
    stopped={s for s in ss if s.startswith(('Abandoned - Phase','Suspended - Phase','Abandoned - Filed'))}
    if (market and stopped) or (live and stopped): return 'mixed_or_unknown'
    if market: return 'marketed_claim'
    if stopped: return 'clinical_stop_claim'
    if live: return 'active_clinical_claim'
    return 'mixed_or_unknown'

def coverage(r):
    if r['registry_strict_phase_anchor_count']:return 'strict_anchor'
    if r['registry_indication_link_count']:return 'disease_link'
    if r['registry_product_trial_count']:return 'product_only'
    return 'no_link'

def freeze_sample():
    D.mkdir(parents=True,exist_ok=True);S.mkdir(parents=True,exist_ok=True)
    fn=D/'fixed_sample.json'
    if fn.exists():return
    rows=list(readlines(BASE/'full_inventory_history_master.jsonl.gz'))
    byid={r['candidate_pair_id']:r for r in rows}
    buckets=collections.defaultdict(list)
    for r in rows:buckets[(claim(r),coverage(r))].append(r)
    chosen=[];pids=set()
    for key,rs in sorted(buckets.items()):
        ranked=sorted(rs,key=lambda r:hashlib.sha256(('structured-pilot-v1|'+r['candidate_pair_id']).encode()).hexdigest())
        eligible=[]
        for r in ranked:
            if r['vendor_product_id'] in pids:continue
            eligible.append(r);pids.add(r['vendor_product_id'])
            if len(eligible)==8:break
        for i,r in enumerate(eligible):chosen.append(dict(record=r,sampling='stratified_hash',stratum=list(key),split='development' if i<4 else 'holdout'))
    # Previously reviewed errors are deliberately separate from the random sample.
    controls=json.loads((BASE/'manual_linkage_quality_review.json').read_text())['reviewed']
    ids=[x['candidate_pair_id'] for x in controls]
    pilot=json.loads((P/'data/evaluate_history_claims_2026-12-01/pilot_prior_candidates.json').read_text())
    for pid in sorted({r['vendor_product_id'] for r in pilot}):
        rr=[byid[r['candidate_pair_id']] for r in pilot if r['vendor_product_id']==pid]
        rr.sort(key=lambda r:(not r['cns'],r['broad_indication'],r['candidate_pair_id']))
        ids.append(rr[0]['candidate_pair_id'])
    extra=sorted([r for r in rows if r['gene_rna'] and r['cns']],key=lambda r:hashlib.sha256(('controls|'+r['candidate_pair_id']).encode()).hexdigest())
    ids.extend(r['candidate_pair_id'] for r in extra)
    used={x['record']['candidate_pair_id'] for x in chosen};control_n=0
    for cid in ids:
        if cid in used:continue
        r=byid[cid];chosen.append(dict(record=r,sampling='purposive_control',stratum=[claim(r),coverage(r)],split='control'))
        used.add(cid);control_n+=1
        if control_n==32:break
    assert len(chosen)==160 and len(used)==160
    dump(fn,{'design':'128 hash-selected, eight per four vendor-status-claim x four linkage strata; 64 development /64 held-out. 32 separate purposive controls. Not prevalence weighted or an outcome validation gold standard. Frozen before enrichment.',
             'records':chosen,'outcome_cutoff':'2026-11-16','no_hit_is_failure':False,
             'stratum_populations':{'|'.join(k):len(v) for k,v in sorted(buckets.items())},
             'sample_sizes':{'total':len(chosen),'distinct_products':len({x['record']['vendor_product_id'] for x in chosen}),'gene_rna':sum(bool(x['record']['gene_rna']) for x in chosen),'observed_entry_windows':dict(collections.Counter(x['record']['observed_entry_window'] for x in chosen))}})
    print('Frozen',len(chosen),'records',flush=True)

def fetch(url,path):
    if path.exists():return json.loads(gzip.decompress(path.read_bytes()))
    path.parent.mkdir(parents=True,exist_ok=True)
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'CAMP-PoS-Research/1.0','Accept':'application/json'})
            with urllib.request.urlopen(req,timeout=50) as response:raw=response.read()
            js=json.loads(raw)
            path.write_bytes(gzip.compress(raw,mtime=0))
            dump(path.with_suffix('.meta.json'),{'url':url,'retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256_decoded':hashlib.sha256(raw).hexdigest(),'decoded_bytes':len(raw),'http_status':200})
            return js
        except Exception:
            if attempt==2:raise
            time.sleep(2*(attempt+1))

def fetch_chembl():
    status=fetch('https://www.ebi.ac.uk/chembl/api/data/status.json',S/'chembl/status.json.gz')
    specs=[('molecule','molecules',{'max_phase__gte':'0.5','only':'molecule_chembl_id,pref_name,molecule_synonyms,molecule_type,molecule_hierarchy,max_phase,first_approval,withdrawn_flag'}),('drug_indication','drug_indications',{})]
    summaries=[]
    for endpoint,key,params in specs:
        params=dict(params,limit=1000)
        base='https://www.ebi.ac.uk/chembl/api/data/'+endpoint+'.json?'
        first=fetch(base+urllib.parse.urlencode(params),S/('chembl/'+endpoint+'/page_0000.json.gz'))
        total=first['page_meta']['total_count'];assert total<100000
        limit=first['page_meta']['limit'];assert limit==1000
        jobs=[(offset,base+urllib.parse.urlencode(dict(params,offset=offset))) for offset in range(limit,total,limit)]
        def one(item):
            offset,url=item;js=fetch(url,S/('chembl/'+endpoint+'/page_%04d.json.gz'%(offset//limit)))
            assert js['page_meta']['offset']==offset and js['page_meta']['total_count']==total
            return len(js[key])
        done=len(first[key])
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for n in pool.map(one,jobs):
                done+=n
                if done%10000==0 or done==total:print(endpoint,done,'/',total,flush=True)
        assert done==total
        summaries.append({'endpoint':endpoint,'total':total,'pages':1+len(jobs),'filter':params})
    dump(D/'chembl_acquisition.json',{'tables':summaries,'status':status,'limits':'Two concurrent requests; at most three attempts; clinical molecules and drug-indications only, no activity/assay/structures. No clinical outcome inferred.'})

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('task',choices=['sample','fetch']);args=ap.parse_args()
    freeze_sample()
    if args.task=='fetch':fetch_chembl()
