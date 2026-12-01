"""Bounded registry acquisition and conservative full-inventory linkage; no PoS fitting.

Commands: prepare, fetch, index. Existing releases and source files are immutable.
No candidate link or current trial phase is automatically accepted as a programme event.
"""
import argparse, calendar, collections, gzip, hashlib, json, re, time, unicodedata
import urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

P = Path(__file__).resolve().parents[1]
BASE = P / 'data/evaluate_cleaning_2026-12-01'
OUT = P / 'data/public_history_reconstruction_2026-12-01'
SRC = P / 'sources/public_history_reconstruction_2026-12-01'
CUTOFF = '2026-11-16'
UA = 'CAMP4Research/1.0 (https://github.com/potpotman123/CAMP4)'
# Modules deliberately exclude investigator/contact/location data and results payloads.
FIELDS = ','.join(['IdentificationModule', 'StatusModule', 'SponsorCollaboratorsModule',
    'DesignModule', 'ArmsInterventionsModule', 'ConditionsModule', 'DescriptionModule',
    'EligibilityModule', 'OversightModule'])
SKIP_GENERIC = {'allergy vaccine', 'typhoid vaccine', 'insulin (human)', 'herbal extract',
    'diphtheria, pertussis & tetanus vaccine'}

def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')

def readlines(path):
    with gzip.open(path, 'rt') as f:
        for line in f:
            yield json.loads(line)

def writelines(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Deterministic compressed output, including gzip header.
    with path.open('wb') as raw:
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as f:
            for row in data:
                f.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n').encode())

def norm(s):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).lower())

def date_bounds(value):
    if not value: return None, None
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',value): return value,value
    if re.fullmatch(r'\d{4}-\d{2}',value):
        y,m=map(int,value.split('-'));return value+'-01',value+f'-{calendar.monthrange(y,m)[1]:02d}'
    if re.fullmatch(r'\d{4}',value):return value+'-01-01',value+'-12-31'
    return None,None

def aliases(product):
    result = collections.defaultdict(set)
    for field in ['names', 'generic_names', 'research_codes']:
        for value in product.get(field, []):
            values = value.split(';') if field == 'research_codes' else [value]
            for v in values:
                v = v.strip()
                # Do not turn combinations into their constituent medicines.
                if not v or ';' in v or v.lower() in SKIP_GENERIC:
                    continue
                if re.search(r'\b(program|project|extract|vaccine)\b', v, re.I):
                    continue
                if len(norm(v)) < 4:
                    continue
                result[v].add(field)
    return [{'alias': a, 'fields': sorted(fs), 'key': norm(a)} for a, fs in sorted(result.items())]

def prepare():
    sample = json.loads((BASE/'validation_sample_40.json').read_text())
    products = {r['vendor_product_id']: r for r in readlines(BASE/'vendor_products.jsonl.gz')}
    targets = {r['candidate_pair_id'].split('-')[1]: {'sample': r} for r in sample}
    for pid in ['1407','40839','62681','62148','202218','1418','1219','223107','11113']:
        targets.setdefault(pid, {})['targeted_vendor_pilot'] = True
    # Resolve the two additional closest peers by explicit vendor aliases, preserving ambiguity.
    extra_keys = {norm(x) for x in ['RO7248824', 'rugonersen', 'ION582', 'obudanersen']}
    for pid, r in products.items():
        if any(a['key'] in extra_keys for a in aliases(r)):
            targets.setdefault(pid, {})['closest_peer_alias_candidate'] = True
    manifest = []
    for pid, meta in sorted(targets.items(), key=lambda x:int(x[0])):
        r = products[pid]
        aa = aliases(r)
        # These aliases are demonstrably not product-unique in the source catalogue.
        if pid == '223107':
            aa = [a for a in aa if a['key'] != norm('pembrolizumab')]
        if pid == '48531':
            aa = [a for a in aa if a['key'] != norm('aprepitant')]
        if pid == '50020':
            aa = [a for a in aa if a['key'] != norm('insulin (human)')]
        # Retrieval can use all source aliases; local matches still require identity review.
        terms = sorted({a['alias'] for a in aa})
        manifest.append(dict(vendor_product_id=pid, names=r['names'], companies=r['companies'],
            aliases=aa, query=' OR '.join('"'+a.replace('"','')+'"' for a in terms),
            query_status='ready' if terms else 'no_identity_specific_query',
            max_pages=2, page_size=100, **meta))
    dump(OUT/'pilot_manifest.json', {'cutoff':CUTOFF,'retrieval_budget_requests':100,
        'prepared_before_retrieval':True,'sample_count':len(sample),'products':manifest,
        'rules':'Two pages maximum per product; capped results are incomplete. No-hit is not failure. '
        'Generic/formulation and cross-ID aliases remain unverified. No condition restriction at retrieval.'})
    print(json.dumps({'pilot_products':len(manifest),'fixed_sample_pairs':len(sample),
        'query_ready':sum(bool(x['query']) for x in manifest)}))

def fetch():
    manifest = json.loads((OUT/'pilot_manifest.json').read_text())
    requests = 0
    results = []
    for target in manifest['products']:
        pid = target['vendor_product_id']
        base = SRC/'registry'/pid
        base.mkdir(parents=True, exist_ok=True)
        query = target['query']
        result = {'vendor_product_id':pid,'names':target['names'],'query':query,'pages':[],
            'retrieval_status':'not_queried','total_count':None,'nct_ids':[]}
        if not query:
            result['retrieval_status']='no_identity_specific_query'
            results.append(result)
            continue
        token = None
        for page in range(1,target['max_pages']+1):
            params = {'query.intr':query, 'pageSize':target['page_size'],
                'countTotal':'true','format':'json','fields':FIELDS}
            if token: params['pageToken']=token
            url = 'https://clinicaltrials.gov/api/v2/studies?'+urllib.parse.urlencode(params)
            path = base/f'page_{page}.json'
            meta_path = base/f'page_{page}.meta.json'
            try:
                if not path.exists():
                    if requests >= manifest['retrieval_budget_requests']:
                        result['retrieval_status']='request_budget_cap'; break
                    requests += 1
                    start = time.monotonic()
                    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':UA}),timeout=35) as response:
                        body = response.read()
                    data = json.loads(body)
                    path.write_bytes(body)
                    dump(meta_path, {'url':url,'retrieved_at':datetime.now(timezone.utc).isoformat(),
                        'sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body),
                        'seconds':round(time.monotonic()-start,3)})
                    time.sleep(0.25)
                else:
                    data=json.loads(path.read_text())
                meta=json.loads(meta_path.read_text())
                result['pages'].append({'file':str(path.relative_to(P)),**meta})
                if 'totalCount' in data: result['total_count']=data['totalCount']
                result['nct_ids'] += [s['protocolSection']['identificationModule']['nctId'] for s in data.get('studies',[])]
                token=data.get('nextPageToken')
                result['retrieval_status']='page_cap_incomplete' if token else ('complete_hits' if result['nct_ids'] else 'complete_zero_hits')
                if not token: break
            except Exception as e:
                result.update(retrieval_status='retrieval_error',error=f'{type(e).__name__}: {e}')
                dump(base/f'page_{page}.error.json',{'url':url,'error':str(e)})
                break
        result['nct_ids']=sorted(set(result['nct_ids']))
        results.append(result)
        dump(OUT/'retrieval_results.json',results)
        print(json.dumps({'product':pid,'status':result['retrieval_status'],'total':result['total_count'],
            'captured':len(result['nct_ids'])}),flush=True)
    dump(OUT/'retrieval_results.json',results)
    dump(OUT/'retrieval_metrics.json',{'new_requests_this_run':requests,'products':len(results),
        'status_counts':dict(collections.Counter(r['retrieval_status'] for r in results)),
        'response_bytes':sum(x['bytes'] for r in results for x in r['pages']),
        'pages':sum(len(r['pages']) for r in results),
        'unique_nct_ids':len({n for r in results for n in r['nct_ids']})})

def walk_studies(d, pointer=''):
    if isinstance(d,dict):
        if isinstance(d.get('protocolSection'),dict):
            p=d['protocolSection']
            if p.get('identificationModule',{}).get('nctId'):
                yield p,pointer+'/protocolSection'
            return
        for k in ['data','studies','records','results']:
            if k in d: yield from walk_studies(d[k],pointer+'/'+k)
    elif isinstance(d,list):
        for i,x in enumerate(d): yield from walk_studies(x,pointer+'/'+str(i))

def index():
    versions={}; source_manifest=[]; errors=[]
    for f in sorted((P/'sources').rglob('*.json')):
        if f.name.endswith(('.meta.json','.error.json')): continue
        try:
            body=f.read_bytes(); d=json.loads(body); file_hash=hashlib.sha256(body).hexdigest()
            seen=0
            for p,pointer in walk_studies(d):
                # Project only relevant modules before hashing; do not propagate contacts.
                keep={k:v for k,v in p.items() if k in ['identificationModule','statusModule',
                    'sponsorCollaboratorsModule','designModule','armsInterventionsModule',
                    'conditionsModule','descriptionModule','eligibilityModule','oversightModule']}
                h=hashlib.sha256(json.dumps(keep,sort_keys=True).encode()).hexdigest()
                nct=p['identificationModule']['nctId']; key=(nct,h)
                versions.setdefault(key,{'nct_id':nct,'record_hash':h,'protocol':keep,'sources':[]})
                versions[key]['sources'].append({'file':str(f.relative_to(P)),'pointer':pointer,
                    'file_sha256':file_hash})
                seen+=1
            if seen: source_manifest.append({'file':str(f.relative_to(P)),
                'sha256':file_hash,'study_occurrences':seen,'bytes':len(body)})
        except (ValueError,UnicodeError) as e:
            errors.append({'file':str(f.relative_to(P)),'error':str(e)})
    by_nct=collections.defaultdict(list)
    for v in versions.values(): by_nct[v['nct_id']].append(v)
    selected=[]
    for nct,vv in sorted(by_nct.items()):
        def update(v): return v['protocol'].get('statusModule',{}).get('lastUpdatePostDateStruct',{}).get('date','')
        eligible=[v for v in vv if update(v) and update(v)<=CUTOFF]
        chosen=max(eligible or vv,key=lambda v:(update(v),v['record_hash']))
        chosen=dict(chosen,selection='latest_cached_update_by_cutoff' if eligible else 'no_cached_version_at_cutoff',
            cached_variants=len(vv),last_update=update(chosen))
        selected.append(chosen)
    # Originals remain at source pointers; avoid duplicating every full cached version.
    writelines(OUT/'registry_versions.jsonl.gz',[{
        'nct_id':r['nct_id'],'record_hash':r['record_hash'],'sources':r['sources'],
        'last_update':r['protocol'].get('statusModule',{}).get('lastUpdatePostDateStruct',{}).get('date')}
        for r in sorted(versions.values(),key=lambda r:(r['nct_id'],r['record_hash']))])
    writelines(OUT/'registry_selected.jsonl.gz',selected)
    dump(OUT/'registry_source_manifest.json',source_manifest)
    observations=[]
    for r in selected:
        p=r['protocol'];st=p.get('statusModule',{});de=p.get('designModule',{})
        start=st.get('startDateStruct',{});lo,hi=date_bounds(start.get('date'))
        en=de.get('enrollmentInfo',{}); flags=[]
        if start.get('type')!='ACTUAL':flags.append('start_not_explicitly_actual')
        if not hi:flags.append('start_date_unusable')
        elif hi>CUTOFF:flags.append('start_after_or_overlapping_cutoff')
        if r['selection']=='no_cached_version_at_cutoff':flags.append('no_pre_cutoff_cached_record')
        if en.get('type')=='ACTUAL' and en.get('count')==0:flags.append('actual_enrollment_zero')
        if re.search(r'no (subjects|patients|participants) (have been |were )?dosed',st.get('whyStopped',''),re.I):
            flags.append('explicit_no_dosing_despite_possible_enrollment')
        if de.get('studyType')!='INTERVENTIONAL':flags.append('not_interventional')
        if len(de.get('phases',[]))>1:flags.append('combined_phase_no_internal_transition_date')
        if 'PHASE4' in de.get('phases',[]):flags.append('postmarketing_phase_not_preapproval_transition')
        if st.get('overallStatus') in ['TERMINATED','WITHDRAWN','SUSPENDED']:flags.append('trial_stop_not_automatically_programme_failure')
        observations.append({'nct_id':r['nct_id'],'registry_record_hash':r['record_hash'],
            'source_files':sorted({x['file'] for x in r['sources']}),'current_phase_labels':de.get('phases',[]),
            'study_type':de.get('studyType'),'trial_status':st.get('overallStatus'),'why_stopped':st.get('whyStopped'),
            'start_date':start.get('date'),'start_date_type':start.get('type'),
            'start_date_lower':lo,'start_date_upper':hi,'start_meaning':'study enrollment start, not necessarily first dose',
            'enrollment':en,'conditions':p.get('conditionsModule',{}).get('conditions',[]),
            'last_update_posted':r['last_update'],'quality_flags':flags,
            'phase_history_verified':False,'programme_failure_inferred':False,
            'interpretation':'Trial observations only. Combined phases, amendments, cohort timing and programme scope require adjudication.'})
    writelines(OUT/'trial_observations.jsonl.gz',observations)
    products={r['vendor_product_id']:r for r in readlines(BASE/'vendor_products.jsonl.gz')}
    alias_index=collections.defaultdict(set); aliases_by_product={}
    for pid,p in products.items():
        aa=aliases(p); aliases_by_product[pid]=aa
        for a in aa: alias_index[a['key']].add(pid)
    links=collections.defaultdict(list)
    for r in selected:
        p=r['protocol']; arms=p.get('armsInterventionsModule',{})
        arm_types={a.get('label'):a.get('type') for a in arms.get('armGroups',[])}
        for i,intr in enumerate(arms.get('interventions',[])):
            terms=[intr.get('name','')]+intr.get('otherNames',[])
            hits=collections.defaultdict(list)
            for term in terms:
                for pid in alias_index.get(norm(term),[]): hits[pid].append(term)
            for pid,matched in hits.items():
                shared=sorted({q for m in matched for q in alias_index[norm(m)] if q!=pid})
                roles=sorted({arm_types.get(a,'UNKNOWN') for a in intr.get('armGroupLabels',[])})
                links[pid].append({'nct_id':r['nct_id'],'intervention_index':i,'intervention':intr.get('name'),
                    'intervention_type':intr.get('type'),'matched_terms':sorted(set(matched)),
                    'arm_types':roles,'shared_alias_other_product_count':len(shared),
                    'identity_status':'ambiguous_shared_alias' if shared else 'exact_alias_candidate',
                    'requires_review':['molecule_formulation_identity','indication_population','experimental_role','historical_phase'],
                    'registry_record_hash':r['record_hash'],'registry_selection':r['selection'],
                    'accepted_programme_link':False})
    writelines(OUT/'product_trial_link_candidates.jsonl.gz',[
        {'vendor_product_id':pid,'names':products[pid]['names'],'links':ll}
        for pid,ll in sorted(links.items(),key=lambda x:int(x[0]))])
    def candidates():
        for r in readlines(BASE/'candidate_programmes.jsonl.gz'):
            ll=links.get(r['vendor_product_id'],[])
            yield {'candidate_pair_id':r['candidate_pair_id'],'vendor_product_id':r['vendor_product_id'],
                'vendor_indication':r['vendor_indication'],'source_rows':r['source_rows'],
                'product_trial_candidate_count':len({x['nct_id'] for x in ll}),
                'experimental_arm_candidate_count':len({x['nct_id'] for x in ll if 'EXPERIMENTAL' in x['arm_types']}),
                'comparator_only_edge_count':sum(bool(x['arm_types']) and all(z in ['ACTIVE_COMPARATOR','PLACEBO_COMPARATOR','SHAM_COMPARATOR','NO_INTERVENTION'] for z in x['arm_types']) for x in ll),
                'shared_alias_edge_count':sum(x['shared_alias_other_product_count']>0 for x in ll),
                'programme_trial_link_status':'requires_indication_identity_role_review' if ll else 'no_exact_hit_in_partial_cache',
                'history_outcome':'not_inferred','phase_view_ready':False,'entry_view_ready':False}
    rows=list(candidates()); writelines(OUT/'full_inventory_linkage_screen.jsonl.gz',rows)
    product_pairs=collections.defaultdict(list)
    clinical_products=set()
    for r in readlines(BASE/'candidate_programmes.jsonl.gz'):
        product_pairs[r['vendor_product_id']].append(r['candidate_pair_id'])
        if 'clinical_or_market_status_signal' in r['flags']:clinical_products.add(r['vendor_product_id'])
    acquisition=[]
    for pid,p in products.items():
        aa=aliases_by_product[pid]
        unique=[a for a in aa if len(alias_index[a['key']])==1]
        codes=[a for a in unique if 'research_codes' in a['fields'] and re.search(r'[a-z]',a['key']) and re.search(r'\d',a['key'])]
        if not aa: lane='resolve_unspecified_or_class_identity'
        elif not unique:lane='resolve_shared_ingredient_or_formulation'
        elif codes:lane='specific_code_available'
        else:lane='name_query_requires_identity_review'
        acquisition.append({'vendor_product_id':pid,'names':p['names'],'candidate_pair_ids':product_pairs[pid],
            'has_vendor_clinical_signal':pid in clinical_products,'identity_lane':lane,
            'preferred_discovery_aliases':[a['alias'] for a in (codes or unique)][:8],
            'prior_cache_trial_candidates':len({x['nct_id'] for x in links.get(pid,[])}),
            'companies':p['companies'],'new_collection_executed':False,
            'note':'Planning queue only; vendor ID is not verified molecule identity. Nonclinical signal and no alias do not exclude an actual programme.'})
    writelines(OUT/'full_product_acquisition_queue.jsonl.gz',acquisition)
    inverse_links=collections.defaultdict(set)
    for pid,ll in links.items():
        for edge in ll:inverse_links[edge['nct_id']].add(pid)
    stop_queue=[]
    stop_pattern=re.compile(r'(program|development).{0,100}(discontinu|terminat|halt|stop)|(discontinu|terminat|halt|stop).{0,100}(program|development)',re.I)
    for obs in observations:
        reason=obs.get('why_stopped') or ''
        if stop_pattern.search(reason):
            stop_queue.append({'nct_id':obs['nct_id'],'why_stopped':reason,'source_files':obs['source_files'],
                'registry_record_hash':obs['registry_record_hash'],'candidate_vendor_product_ids':sorted(inverse_links[obs['nct_id']]),
                'last_update_posted':obs['last_update_posted'],'decision':'passage_candidate_not_adjudicated',
                'note':'Review actor, scope, negation, restart and date. Record update is not termination date.'})
    dump(OUT/'programme_stop_passage_queue.json',stop_queue)
    summary={'source_files_with_registry_records':len(source_manifest),'source_study_occurrences':sum(r['study_occurrences'] for r in source_manifest),
        'unique_nct_ids':len(selected),'distinct_projected_record_versions':len(versions),
        'nct_with_multiple_cached_variants':sum(r['cached_variants']>1 for r in selected),
        'nct_without_cached_version_at_cutoff':sum(r['selection']=='no_cached_version_at_cutoff' for r in selected),
        'vendor_products_screened':len(products),'candidate_pairs_preserved':len(rows),
        'source_rows_preserved':sum(len(r['source_rows']) for r in rows),
        'products_with_exact_alias_trial_candidates':len(links),
        'pairs_with_product_level_trial_candidates':sum(r['product_trial_candidate_count']>0 for r in rows),
        'unique_product_trial_edges':sum(len({x['nct_id'] for x in ll}) for ll in links.values()),
        'alias_keys_shared_across_products':sum(len(v)>1 for v in alias_index.values()),
        'product_acquisition_lanes':dict(collections.Counter(r['identity_lane'] for r in acquisition)),
        'products_with_vendor_clinical_signal':len(clinical_products),
        'clinical_signal_product_acquisition_lanes':dict(collections.Counter(r['identity_lane'] for r in acquisition if r['has_vendor_clinical_signal'])),
        'registry_programme_stop_passages_for_review':len(stop_queue),
        'automatically_accepted_programme_links':0,'automatically_inferred_failures':0,'new_pos_estimates':0,
        'parse_errors':errors,'limitation':'Registry cache is selected/partial, not an all-trials census. '
        'Exact intervention aliases identify candidates only; no product-by-condition Cartesian expansion. '
        'Current/cached phases require amendment-history checks. Latest pre-cutoff posting is not complete historical-version retrieval.'}
    dump(OUT/'linkage_summary.json',summary)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['prepare','fetch','index']);args=a.parse_args()
    globals()[args.action]()
