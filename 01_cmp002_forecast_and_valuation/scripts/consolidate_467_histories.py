"""Human-scoped stop records -> programme histories; all-status registry retrieval.

No stop-selected approval probability is estimated. All dates retain their meaning.
"""
import argparse, collections, gzip, hashlib, json, re, time
import urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone
from pathlib import Path
from reconstruct_public_history_pilot import P, dump, readlines, writelines, norm, date_bounds, UA, FIELDS

D=P/'data/programme_histories_467_2026-12-01'
S=P/'sources/programme_histories_467_2026-12-01'
PREV=P/'data/stop_queue_review_2026-12-01'
CUTOFF='2026-11-16'

def inputs():
    order=json.loads((D/'ordered_records.json').read_text())
    old={r['nct_id']:r for r in json.loads((PREV/'reviewed_trial_passages.json').read_text())}
    mapping={}
    for f in sorted(D.glob('manual_identity_scope_*.txt')):
        for line_no,line in enumerate(f.read_text().splitlines(),1):
            if not line.strip() or line.startswith('#'):continue
            nums,drugs,ind,flags=[s.strip() for s in line.split('|')]
            names=[s.strip() for s in drugs.split(';')]
            for part in nums.split(','):
                rng=list(map(int,part.split('-')))
                for i in range(rng[0],rng[-1]+1):
                    assert i not in mapping,(f,i)
                    row=dict(old[order[i-1]['nct_id']])
                    row.update(review_row=i,focal_name=names[0],retrieval_aliases=names,
                        therapeutic_scope=ind,scope_qualifiers=[s for s in flags.split(';') if s],
                        manual_source=str(f.relative_to(P)),manual_source_line=line_no)
                    mapping[i]=row
    assert set(mapping)==set(range(1,468)), sorted(set(range(1,468))-set(mapping))
    return [mapping[i] for i in sorted(mapping)]

def prepare():
    S.mkdir(exist_ok=True,parents=True)
    rows=inputs();groups=collections.defaultdict(list)
    for r in rows:
        key=(norm(r['focal_name']),r['therapeutic_scope'])
        if 'UNRESOLVED' in r['focal_name']:key+=(r['nct_id'],)
        groups[key].append(r)
    histories=[]
    for key,rs in sorted(groups.items()):
        hid='H467-'+hashlib.sha256('|'.join(key).encode()).hexdigest()[:12]
        histories.append({'history_id':hid,'focal_name':rs[0]['focal_name'],
            'retrieval_aliases':sorted({a for r in rs for a in r['retrieval_aliases']}),
            'therapeutic_scope':rs[0]['therapeutic_scope'],
            'scope_qualifiers':sorted({a for r in rs for a in r['scope_qualifiers']}),
            'stop_nct_ids':[r['nct_id'] for r in rs],
            'stop_record_count':len(rs),
            'human_mapping_provenance':[{'nct_id':r['nct_id'],'file':r['manual_source'],'line':r['manual_source_line']} for r in rs],
            'source_stop_evidence':[{'nct_id':r['nct_id'],'why_stopped':r['why_stopped'],
                'known_by':r['last_update_posted'],'source':r['source']} for r in rs],
            'current_status':'unresolved_after_historical_stop',
            'first_entry_date':None,'phase_transition_ready':False,'pos_denominator_ready':False})
    dump(D/'manual_scoped_records.json',rows)
    dump(D/'consolidated_histories.json',histories)
    bymol=collections.defaultdict(list)
    for h in histories:bymol[h['focal_name']].append(h)
    # Do not sweep every trial of ubiquitous drugs where the relevant intervention
    # is a formulation/combination. Keep the scope of retrieval explicit.
    limited={
        'octreotide':'"octreotide" AND ("implant" OR "VP-003")',
        'calcitriol':'"calcitriol" AND ("adenoma" OR "polyp")',
        'bleomycin':'"bleomycin" AND "electroporation"',
        'dexamethasone sodium phosphate':'"EryDex" OR "eDSP" OR ("dexamethasone" AND "ataxia")',
        'cannabidiol':'"RAD011" OR ("cannabidiol" AND "Prader-Willi")',
        'gonadorelin':'"Lutrepulse" OR ("gonadorelin" AND "amenorrhea")',
        'onabotulinumtoxinA':'"onabotulinumtoxinA" AND "ejaculation"',
    }
    skip_terms=['generic_bioequivalence','generic_equivalence','device_not_therapeutic','product_variant_not_originator','diagnostic_not_therapeutic','molecular_identity_unresolved','biosimilar_not_originator','China_biosimilar_exit','combination_identity_and_intent_unresolved']
    targets=[]
    for mol,hs in sorted(bymol.items()):
        flags={f for h in hs for f in h['scope_qualifiers']}
        aliases=sorted({a for h in hs for a in h['retrieval_aliases']})
        skip='UNRESOLVED' in mol or any(any(t in f for t in skip_terms) for f in flags)
        if mol in limited:q=limited[mol]
        else:
            terms=[]
            for a in aliases:
                if ' + ' in a:terms.append('('+' AND '.join('"'+x.strip()+'"' for x in a.split(' + '))+')')
                else:terms.append('"'+a.replace('"','')+'"')
            q=' OR '.join(terms)
        targets.append({'molecule':mol,'aliases':aliases,'history_ids':[h['history_id'] for h in hs],
            'query':q,'query_scope':'all fields' if mol in limited else 'intervention',
            'status':'not_requested_identity_or_scope_exclusion' if skip else 'ready',
            'scope_limit':mol in limited})
    # All-field query permits formulation constraints. Each intervention query is
    # explicitly AREA restricted before combining, preserving per-target meaning.
    ready=[t for t in targets if t['status']=='ready'];batches=[]
    for i in range(0,len(ready),12):
        ts=ready[i:i+12]
        terms=[('('+t['query']+')') if t['query_scope']=='all fields' else 'AREA[InterventionName]('+t['query']+')' for t in ts]
        batches.append({'batch':len(batches)+1,'molecules':[t['molecule'] for t in ts],'query':' OR '.join('('+q+')' for q in terms)})
    supplemental=D/'supplemental_aliases.json'
    if supplemental.exists():
        extra=json.loads(supplemental.read_text())['aliases']
        batches.append({'batch':len(batches)+1,'molecules':list(extra),
            'query':' OR '.join('AREA[InterventionName]('+ ' OR '.join('"'+v+'"' for v in vs)+')' for vs in extra.values()),
            'reason':'Concrete historical-name leads; retrieval does not accept aliases automatically.'})
    dump(D/'registry_plan.json',{'cutoff':CUTOFF,'targets':targets,'batches':batches,
        'max_pages_per_batch':20,'page_size':1000,'max_total_requests':120,'max_total_decoded_bytes':400000000,
        'status_restriction':None,'rules':'All statuses; query hits are not accepted clinical or indication links. Source versions after cutoff require earlier evidence. Batch OR retrieval does not create Cartesian drug-indication pairs.'})
    print(json.dumps({'trial_records':len(rows),'history_groups':len(histories),'focal_names':len(bymol),'retrieval_targets':len(ready),'batches':len(batches),'excluded_targets':len(targets)-len(ready)}))

def fetch():
    plan=json.loads((D/'registry_plan.json').read_text());metrics=[];requests=0;total_bytes=0
    for b in plan['batches']:
        base=S/'registry'/f'batch_{b["batch"]:03}';base.mkdir(parents=True,exist_ok=True)
        result=dict(b,pages=[],nct_ids=[],status='not_fetched');token=None
        for page in range(1,plan['max_pages_per_batch']+1):
            path=base/f'page_{page:03}.json.gz';mp=base/f'page_{page:03}.meta.json'
            params={'query.term':b['query'],'filter.advanced':'AREA[StudyType]INTERVENTIONAL','pageSize':plan['page_size'],'countTotal':'true','format':'json','fields':FIELDS}
            if token:params['pageToken']=token
            url='https://clinicaltrials.gov/api/v2/studies?'+urllib.parse.urlencode(params)
            if path.exists():raw=gzip.decompress(path.read_bytes());meta=json.loads(mp.read_text())
            else:
                if requests>=plan['max_total_requests'] or total_bytes>=plan['max_total_decoded_bytes']:
                    result['status']='budget_incomplete';break
                try:
                    req=urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'application/json'})
                    with urllib.request.urlopen(req,timeout=60) as resp:raw=resp.read()
                    requests+=1;total_bytes+=len(raw)
                    meta={'url':url,'retrieved_at':datetime.now(timezone.utc).isoformat(),'decoded_sha256':hashlib.sha256(raw).hexdigest(),'decoded_bytes':len(raw)}
                    with path.open('wb') as rawfile:
                        with gzip.GzipFile(filename='',fileobj=rawfile,mode='wb',mtime=0) as out:out.write(raw)
                    dump(mp,meta);time.sleep(.6)
                except Exception as e:
                    dump(base/f'page_{page:03}.error.json',{'url':url,'error':str(e)})
                    result['status']='access_error';result['error']=str(e);break
            data=json.loads(raw);assert hashlib.sha256(raw).hexdigest()==meta['decoded_sha256']
            result['pages'].append({'file':str(path.relative_to(P)),**meta})
            result['total_count']=data.get('totalCount',result.get('total_count'))
            result['nct_ids'].extend(s['protocolSection']['identificationModule']['nctId'] for s in data.get('studies',[]))
            token=data.get('nextPageToken');result['status']='page_cap_incomplete' if token else 'complete'
            if not token:break
        result['nct_ids']=sorted(set(result['nct_ids']));metrics.append(result)
        dump(D/'registry_acquisition.json',metrics)
        print(json.dumps({'batch':b['batch'],'status':result['status'],'captured':len(result['nct_ids']),'total':result.get('total_count')}),flush=True)
        if result['status']=='access_error' and any(x in result.get('error','') for x in ['403','429']):break
    dump(D/'registry_acquisition_summary.json',{'batches':len(metrics),'complete_batches':sum(r['status']=='complete' for r in metrics),'new_requests':requests,'new_decoded_bytes':total_bytes,
        'archived_pages':sum(len(b['pages']) for b in metrics),'archived_decoded_bytes':sum(s['decoded_bytes'] for b in metrics for s in b['pages']),
        'unique_trials':len({n for r in metrics for n in r['nct_ids']}),'all_batches_complete':len(metrics)==len(plan['batches']) and all(r['status']=='complete' for r in metrics)})

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('command',choices=['prepare','fetch']);args=a.parse_args();globals()[args.command]()
