"""Exact RxNorm identity check in the frozen sample, cached per name/concept."""
import collections, concurrent.futures, hashlib, json, urllib.parse
from structured_resolution_pilot import P,D,S,BASE,fetch,readlines,dump

def main():
    sample=json.loads((D/'fixed_sample.json').read_text())['records']
    products={p['vendor_product_id']:p for p in readlines(BASE/'product_identity_crosswalk.jsonl.gz')}
    queries={};names={}
    for x in sample:
        pid=x['record']['vendor_product_id'];p=products[pid]
        # No removal of salts, construct qualifiers or formulation words.
        ns=list(dict.fromkeys(p['names'][:1]+p['generic_names'][:1]))
        names[pid]=ns
        for n in ns:queries[n.casefold()]=n
    def one(kv):
        key,name=kv;path=S/'rxnorm/names'/(hashlib.sha256(key.encode()).hexdigest()[:20]+'.json.gz')
        js=fetch('https://rxnav.nlm.nih.gov/REST/rxcui.json?'+urllib.parse.urlencode({'name':name,'search':0}),path)
        return key,{'query':name,'rxcuis':js.get('idGroup',{}).get('rxnormId',[]),'source_file':str(path.relative_to(P))}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=dict(pool.map(one,queries.items()))
    ids=sorted({cid for r in results.values() for cid in r['rxcuis']})
    assert len(ids)<350
    def concept(cid):
        path=S/'rxnorm/concepts'/(cid+'.json.gz');js=fetch('https://rxnav.nlm.nih.gov/REST/rxcui/'+cid+'/properties.json',path)
        return cid,{'properties':js.get('properties'),'source_file':str(path.relative_to(P))}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:concepts=dict(pool.map(concept,ids))
    rows=[]
    for x in sample:
        pid=x['record']['vendor_product_id'];rr=[results[n.casefold()] for n in names[pid]];cs=sorted({cid for r in rr for cid in r['rxcuis']})
        rows.append({'candidate_pair_id':x['record']['candidate_pair_id'],'vendor_product_id':pid,'split':x['split'],'vendor_status_stratum':x['stratum'][0],
            'name_results':rr,'concepts':{cid:concepts[cid] for cid in cs},'canonical_programme_identity_accepted':False,
            'limitation':'Exact source-name matches; active RxNorm concepts only. Ingredient/brand types are retained; absence is unknown, and an ingredient match is not a formulation match.'})
    dump(D/'rxnorm_sample.json',rows)
    dump(D/'rxnorm_summary.json',{'sample_records':len(rows),'distinct_name_queries':len(queries),'concept_requests':len(ids),'records_with_any_exact_concept':sum(bool(r['concepts']) for r in rows),
        'by_vendor_status_stratum':{st:{'n':sum(r['vendor_status_stratum']==st for r in rows),'matched':sum(r['vendor_status_stratum']==st and bool(r['concepts']) for r in rows)} for st in sorted({r['vendor_status_stratum'] for r in rows})},
        'normalization':'Exact case-insensitive only (search=0). RxNav normalized search also strips salt forms, so it is deliberately not used for automatic matching.',
        'programme_outcomes_added':0})
    print(json.dumps(json.loads((D/'rxnorm_summary.json').read_text()),indent=2))

if __name__=='__main__':main()
