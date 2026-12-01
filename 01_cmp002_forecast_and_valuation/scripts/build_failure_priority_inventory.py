"""Link the priority registry extract to the entire catalogue without inferring outcomes.

Inputs are immutable. Role/alias/sponsor signals create review edges, not molecule merges.
The status-enriched source is never used alone to estimate a success probability.
"""
import collections,gzip,hashlib,json,re
from pathlib import Path
from reconstruct_public_history_pilot import P,BASE,aliases,norm,readlines,writelines,dump,date_bounds
OLD=P/'data/public_history_reconstruction_2026-12-01'
O=P/'data/failed_unresolved_expansion_2026-12-01'
S=P/'sources/failed_unresolved_expansion_2026-12-01/registry_priority'
CUTOFF='2026-11-16'
GENERIC_CLASSES={'genetherapy','celltherapy','stemcells','stemcelltherapy','monoclonalantibody',
 'smallmolecule','chemotherapy','immunotherapy','antibody','allergyvaccine','vaccine','placebo',
 'biologic','biological','protein','peptide','interferon','insulin','corticosteroids','antibiotics'}
SUFFIX=re.compile(r'\s+(?:intratumoral injection|intravenous infusion|solution for injection|solution for inhalation|injection|capsules?|tablets?|oral solution|infusion)$',re.I)
CODE=re.compile(r'\b[A-Z]{1,8}[- ]?\d{2,8}(?:-\d+[A-Z]*)?\b')
STOP=re.compile(r'(program(?:me)?|development).{0,130}(discontinu|terminat|halt|stop|ceas)|(discontinu|terminat|halt|stop|ceas).{0,130}(program(?:me)?|development)',re.I)

def match_interventions(p,index):
    am=p.get('armsInterventionsModule',{});roles={a.get('label'):a.get('type','UNKNOWN') for a in am.get('armGroups',[])}
    hits=collections.defaultdict(list)
    for i,intr in enumerate(am.get('interventions',[])):
        raw=[intr.get('name','')]+intr.get('otherNames',[])
        terms={}
        for name in raw:
            k=norm(name)
            if k in index:terms[(k,name)]='exact_intervention_alias'
            short=SUFFIX.sub('',name)
            if short!=name and norm(short) in index:terms[(norm(short),name)]='formulation_suffix_removed_candidate'
        for code in CODE.findall(intr.get('description','')):
            if norm(code) in index and not any(norm(code)==k for k,_ in terms):terms[(norm(code),code)]='description_code_candidate'
        for (key,term),kind in sorted(terms.items()):
            for pid in index[key]:
                hits[pid].append({'intervention_index':i,'intervention_name':intr.get('name'),
                    'intervention_type':intr.get('type'),'matched_text':term,'alias_key':key,'match_type':kind,
                    'arm_types':sorted({roles.get(a,'UNKNOWN') for a in intr.get('armGroupLabels',[])}),
                    'other_vendor_products_sharing_key':len(index[key])-1})
    return [{'vendor_product_id':pid,'evidence':ev,'accepted_programme_link':False} for pid,ev in sorted(hits.items(),key=lambda x:int(x[0]))]

def run():
    acquisition=json.loads((O/'registry_priority_acquisition_summary.json').read_text())
    assert acquisition['status']=='complete','Do not silently treat an incomplete acquisition as complete.'
    products={r['vendor_product_id']:r for r in readlines(BASE/'vendor_products.jsonl.gz')}
    alias_index=collections.defaultdict(set);excluded_keys=set()
    for pid,p in products.items():
        for a in aliases(p):
            if a['key'] in GENERIC_CLASSES:excluded_keys.add(a['key']);continue
            alias_index[a['key']].add(pid)
    prior={r['nct_id']:r for r in readlines(OLD/'registry_selected.jsonl.gz')}
    prior_product_hits={r['vendor_product_id']:{e['nct_id'] for e in r['links']} for r in readlines(OLD/'product_trial_link_candidates.jsonl.gz')}
    products_hits=collections.defaultdict(set);stop_hits=collections.defaultdict(set)
    suffix_or_description=collections.defaultdict(set);status_counts=collections.Counter();flags=collections.Counter()
    pages=json.loads((S/'page_manifest.json').read_text());seen=set();stop_queue=[];sample_rows=[]
    screen_path=O/'priority_trial_screen.jsonl.gz';edge_path=O/'priority_trial_product_candidates.jsonl.gz'
    # Streaming files avoid loading the 350 MB registry corpus or millions of edges into memory.
    with screen_path.open('wb') as sr,edge_path.open('wb') as er:
      with gzip.GzipFile(filename='',fileobj=sr,mode='wb',mtime=0) as sf,gzip.GzipFile(filename='',fileobj=er,mode='wb',mtime=0) as ef:
        for page in pages:
            path=P/page['file'];b=gzip.decompress(path.read_bytes());assert hashlib.sha256(b).hexdigest()==page['decoded_sha256']
            d=json.loads(b)
            for ordinal,s in enumerate(d['studies']):
                p=s['protocolSection'];nct=p['identificationModule']['nctId'];assert nct not in seen;seen.add(nct)
                st=p.get('statusModule',{});de=p.get('designModule',{});date=st.get('lastUpdatePostDateStruct',{}).get('date')
                status=st.get('overallStatus');status_counts[status]+=1
                edges=match_interventions(p,alias_index)
                source={'file':page['file'],'pointer':f'/studies/{ordinal}/protocolSection','decoded_sha256':page['decoded_sha256']}
                reason=st.get('whyStopped') or '';programme_signal=bool(STOP.search(reason.replace('\n',' ')))
                en=de.get('enrollmentInfo',{});start=st.get('startDateStruct',{});lo,hi=date_bounds(start.get('date'))
                qflags=[]
                if not date or date>CUTOFF:qflags.append('current_record_posted_after_cutoff_or_undated')
                if en.get('type')=='ACTUAL' and en.get('count')==0:qflags.append('actual_zero_enrollment')
                if status=='WITHDRAWN':qflags.append('withdrawn_before_enrollment')
                if start.get('type')!='ACTUAL':qflags.append('study_start_not_explicitly_actual')
                if not hi:qflags.append('unusable_start_date')
                elif hi>CUTOFF:qflags.append('start_after_or_overlapping_cutoff')
                if re.search(r'no (subjects|patients|participants) (have been |were )?dosed',reason,re.I):qflags.append('explicit_no_dosing')
                if len(de.get('phases',[]))>1:qflags.append('combined_phase_no_internal_transition_date')
                if 'PHASE4' in de.get('phases',[]):qflags.append('postmarketing_study')
                if not any(i.get('type') in ['DRUG','BIOLOGICAL','GENETIC'] for i in p.get('armsInterventionsModule',{}).get('interventions',[])):qflags.append('no_drug_biologic_genetic_type_label')
                flags.update(qflags)
                row={'nct_id':nct,'title':p['identificationModule'].get('briefTitle'),'trial_status':status,
                     'current_phase_labels':de.get('phases',[]),'study_start':start,'start_bounds':[lo,hi],
                     'enrollment':en,'conditions':p.get('conditionsModule',{}).get('conditions',[]),
                     'lead_sponsor':p.get('sponsorCollaboratorsModule',{}).get('leadSponsor'),
                     'last_update_posted':date,'why_stopped':reason or None,'source':source,
                     'quality_flags':qflags,'vendor_product_candidate_count':len(edges),
                     'programme_stop_language_candidate':programme_signal,
                     'previously_cached':nct in prior,'previous_cached_posting':prior.get(nct,{}).get('last_update'),
                     'programme_failure_inferred':False,'analysis_ready':False}
                sf.write((json.dumps(row,sort_keys=True)+'\n').encode())
                if edges:
                    ef.write((json.dumps({'nct_id':nct,'source':source,'product_candidates':edges},sort_keys=True)+'\n').encode())
                for e in edges:
                    pid=e['vendor_product_id'];products_hits[pid].add(nct)
                    if programme_signal:stop_hits[pid].add(nct)
                    if any(x['match_type']!='exact_intervention_alias' for x in e['evidence']):suffix_or_description[pid].add(nct)
                if programme_signal:
                    stop_queue.append({**row,'candidate_products':[{'vendor_product_id':e['vendor_product_id'],
                        'names':products[e['vendor_product_id']]['names'],'companies':products[e['vendor_product_id']]['companies'],
                        'match_evidence':e['evidence']} for e in edges],
                        'disposition':'text_signal_requires_individual_review'})
    dump(O/'programme_stop_review_queue.json',stop_queue)
    pairs=[];lanes=collections.Counter();clinical_failed_products=set();unresolved_products=set()
    for r in readlines(BASE/'candidate_programmes.jsonl.gz'):
        pid=r['vendor_product_id'];ss=r['raw_ww_statuses'];clinical='clinical_or_market_status_signal' in r['flags']
        abandoned=any('Abandoned' in s for s in ss);active=any(s.startswith('Phase ') for s in ss)
        if abandoned and active:lane='status_disagreement'
        elif abandoned and clinical:lane='abandoned_clinical_claim'
        elif abandoned:lane='abandoned_nonclinical_or_unverified_claim'
        elif not ss or r['commercial_development_status']=='not_adjudicated':lane='unresolved_programme_history'
        else:lane='other_review'
        if lane in ['status_disagreement','abandoned_clinical_claim']:clinical_failed_products.add(pid)
        if lane=='unresolved_programme_history':unresolved_products.add(pid)
        new=products_hits.get(pid,set());old=prior_product_hits.get(pid,set());lanes[lane]+=1
        pairs.append({'candidate_pair_id':r['candidate_pair_id'],'vendor_product_id':pid,'vendor_indication':r['vendor_indication'],
          'source_rows':r['source_rows'],'priority_lane':lane,'vendor_clinical_signal':clinical,
          'priority_registry_trial_candidates':len(new),'new_trial_candidates_not_in_prior_product_links':len(new-old),
          'prior_cache_trial_candidates':len(old),'programme_stop_passage_candidates':len(stop_hits.get(pid,set())),
          'suffix_or_description_candidate_trials':len(suffix_or_description.get(pid,set())),
          'molecule_identity':'unresolved_unless_separately_adjudicated','programme_history':'not_inferred_from_trial_status',
          'phase_view_ready':False,'entry_view_ready':False})
    writelines(O/'full_candidate_review_queue.jsonl.gz',pairs)
    priority_products=clinical_failed_products|unresolved_products
    relevant_stop_rows=[r for r in stop_queue if any(x['vendor_product_id'] in priority_products for x in r['candidate_products'])]
    # Reproducible review sample of new records, selected before reading individual stop decisions.
    selected=sorted([r for r in relevant_stop_rows if not r['previously_cached'] and r['last_update_posted'] and r['last_update_posted']<=CUTOFF],
                    key=lambda r:hashlib.sha256(('failure-priority-audit-v1|'+r['nct_id']).encode()).hexdigest())[:32]
    dump(O/'new_stop_passage_sample_32.json',selected)
    summary={'priority_registry_trials':len(seen),'api_reported_total':acquisition['reported_total'],
      'trial_status_counts':dict(status_counts),'quality_flag_counts':dict(flags),
      'previously_uncached_trials':len(seen-set(prior)),'vendor_products_preserved':len(products),
      'candidate_pairs_preserved':len(pairs),'original_source_rows_preserved':sum(len(r['source_rows']) for r in pairs),
      'priority_lane_counts':dict(lanes),'products_with_priority_trial_candidates':len(products_hits),
      'products_with_candidates_and_no_prior_product_link':len(set(products_hits)-set(prior_product_hits)),
      'candidate_pairs_with_priority_trial_candidates':sum(r['priority_registry_trial_candidates']>0 for r in pairs),
      'clinical_abandoned_or_conflicted_pairs_with_priority_trial_candidates':sum(r['priority_registry_trial_candidates']>0 and r['priority_lane'] in ['abandoned_clinical_claim','status_disagreement'] for r in pairs),
      'programme_stop_text_candidates':len(stop_queue),'stop_text_candidates_previously_uncached':sum(not r['previously_cached'] for r in stop_queue),
      'new_stop_sample_size':len(selected),'class_alias_keys_suppressed':sorted(excluded_keys),
      'new_pos_estimates':0,'automatically_inferred_programme_failures':0,
      'limitation':'Priority-status extract is outcome-enriched, not a PoS denominator. Trial candidates do not establish indication enrollment, drug identity, current failure or exact phase-transition dates.'}
    dump(O/'full_inventory_expansion_summary.json',summary);print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':run()
