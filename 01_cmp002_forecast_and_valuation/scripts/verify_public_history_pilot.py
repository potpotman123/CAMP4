"""Conservation, provenance and adversarial checks for the public-history release."""
import collections, hashlib, json
from reconstruct_public_history_pilot import P, OUT, BASE, CUTOFF, readlines, dump, date_bounds

checks=[]
dump(OUT/'verification.json',{'passed':None,'status':'running'})
def check(name, condition, detail=None):
    checks.append({'check':name,'passed':bool(condition),'detail':detail})
    if not condition:
        dump(OUT/'verification.json',{'passed':False,'status':'failed','failed_check':name,'detail':detail})
        raise AssertionError(name+': '+str(detail))

old=list(readlines(BASE/'candidate_programmes.jsonl.gz'))
new=list(readlines(OUT/'full_inventory_linkage_screen.jsonl.gz'))
o={r['candidate_pair_id']:r for r in old};n={r['candidate_pair_id']:r for r in new}
check('all 199342 candidates preserved exactly once',len(n)==len(new)==len(o)==199342 and set(o)==set(n))
check('source-row provenance unchanged for every candidate',all(o[k]['source_rows']==n[k]['source_rows'] for k in o))
row_ids=[i for r in new for i in r['source_rows']]
check('all 350769 original source rows preserved once',len(row_ids)==len(set(row_ids))==350769)
check('absence of an exact cache hit does not become failure',all(r['history_outcome']=='not_inferred' for r in new))
check('candidate links cannot enter PoS denominator',all(not r['phase_view_ready'] and not r['entry_view_ready'] for r in new))

retrieval=json.loads((OUT/'retrieval_results.json').read_text())
for r in retrieval:
    check('pagination/zero semantics '+r['vendor_product_id'],
        (r['retrieval_status'] not in ['complete_hits','complete_zero_hits'] or len(r['nct_ids'])==r['total_count']))
    for p in r['pages']:
        check('API response hash '+p['file'],hashlib.sha256((P/p['file']).read_bytes()).hexdigest()==p['sha256'])
check('pilot bounded to 48 products and 100 pages',len(retrieval)==48 and sum(len(r['pages']) for r in retrieval)<=100)
check('three capped searches remain labelled incomplete',sum(r['retrieval_status']=='page_cap_incomplete' for r in retrieval)==3)

selected={r['nct_id']:r for r in readlines(OUT/'registry_selected.jsonl.gz')}
for r in selected.values():
    if r['selection']=='latest_cached_update_by_cutoff':
        check('cutoff '+r['nct_id'],bool(r['last_update']) and r['last_update']<=CUTOFF)
variants={(r['nct_id'],r['record_hash']) for r in readlines(OUT/'registry_versions.jsonl.gz')}
check('every selected record references preserved variant',all((r['nct_id'],r['record_hash']) in variants for r in selected.values()))
source_manifest=json.loads((OUT/'registry_source_manifest.json').read_text())
check('all reused source-file hashes validate',all(hashlib.sha256((P/r['file']).read_bytes()).hexdigest()==r['sha256'] for r in source_manifest))

reviews=json.loads((OUT/'fixed_sample_40_linkage_review.json').read_text())
original_sample=json.loads((BASE/'validation_sample_40.json').read_text())
check('fixed sample unchanged, including no-hit cases',len(reviews)==40 and {r['candidate_pair_id'] for r in reviews}=={r['candidate_pair_id'] for r in original_sample})
check('all fixed sample cases have individual rationale',all(r['reason'] for r in reviews))
links=json.loads((OUT/'adjudicated_trial_links.json').read_text())
events=list(readlines(OUT/'accepted_trial_entry_events.jsonl.gz'))
link_ids={r['link_id'] for r in links}
check('every accepted observation has reviewed source link',all(e['link_id'] in link_ids and e['nct_id'] in selected for e in events))
check('entry events are explicitly actual and before cutoff',all(selected[e['nct_id']]['protocol']['statusModule']['startDateStruct'].get('type')=='ACTUAL' and e['date_upper']<=CUTOFF for e in events))
check('no first-dose or complete phase-history inference',all(not e['first_dose_verified'] and not e['historical_phase_at_start_verified'] and not e['phase_transition_ready'] for e in events))
check('basket start never becomes indication cohort start',all(not e['disease_cohort_entry_on_this_date_verified'] for e in events if e['event_scope']=='basket'))
check('extension not counted as independent advancement',all(not e['phase_transition_ready'] for e in events if e['event_scope']=='extension'))
check('wrong GTX-102 absent from accepted ASO links',not any(r['vendor_product_id']=='62681' and r['nct_id']=='NCT05531890' for r in links))
check('planned BT02 lung trial not actual entry',not any(e['nct_id']=='NCT07110363' for e in events))
check('post-cutoff myeloma trial not assigned to NHL',not any(e['nct_id']=='NCT07772024' for e in events))
check('AD816 description-only identity recovered',any(r['vendor_product_id']=='229138' and r['nct_id']=='NCT05793684' for r in links))
check('rugonersen renamed-alias trial recovered from cache',any(r['vendor_product_id']=='200340' and r['nct_id']=='NCT07605429' for r in links))
obs={r['nct_id']:r for r in readlines(OUT/'trial_observations.jsonl.gz')}
check('Gamifant after-cutoff record remains flagged','no_pre_cutoff_cached_record' in obs['NCT06694701']['quality_flags'])
check('FYB206 trial stop not auto-converted to failure',not obs['NCT06643117']['programme_failure_inferred'])
check('month date retains entire month',date_bounds('2020-02')==('2020-02-01','2020-02-29'))
check('year date retains entire year',date_bounds('2020')==('2020-01-01','2020-12-31'))
check('unknown date not invented',date_bounds(None)==(None,None))
programmes=list(readlines(OUT/'adjudicated_programme_events.jsonl.gz'))
check('programme stop supported by explicit sponsor decision',len(programmes)==1 and programmes[0]['vendor_product_id']=='40839' and programmes[0]['phase_at_decision']=='PHASE1')
stop_reviews=json.loads((OUT/'registry_stop_passage_adjudications.json').read_text())
stop_groups=json.loads((OUT/'historical_stop_evidence_groups.json').read_text())
stop_by_nct={r['nct_id']:r for r in stop_reviews}
check('all 39 stop passages reviewed once',len(stop_reviews)==len(stop_by_nct)==39)
check('32 explicit stop passages grouped without repeated trial outcomes',sum(r['review_decision']=='documented_programme_stop' for r in stop_reviews)==32 and len(stop_groups)==28)
check('multiple imatinib PAH trials grouped once',len([r for r in stop_groups if r['programme_event_group']=='imatinib|PAH'])==1)
check('clinical hold not called permanent programme failure',stop_by_nct['NCT01668654']['review_decision']=='clinical_hold_not_permanent_stop')
check('commercial access and postmarketing trial exits not failures',stop_by_nct['NCT03532542']['review_decision']=='commercial_access_transition' and stop_by_nct['NCT05856266']['review_decision']=='postmarketing_trial_only')
check('SHP648 two enrollments do not establish any dosing',stop_by_nct['NCT04394286']['explicit_no_dosing_statement'] and stop_by_nct['NCT04394286']['enrollment']['count']==2 and not stop_by_nct['NCT04394286']['zero_enrollment_or_withdrawn_flag'] and not stop_by_nct['NCT04394286']['phase_transition_ready'])
check('global trial screen flags explicit no-dosing statement','explicit_no_dosing_despite_possible_enrollment' in obs['NCT04394286']['quality_flags'])
check('no registry-update date substituted for exact termination date',all(r['exact_termination_date'] is None for r in stop_reviews))
check('historical sponsor exit not automatically permanent current failure',all(r['current_status']=='not_adjudicated' and r['distinct_programme_count_for_pos'] is None for r in stop_groups))
acq=list(readlines(OUT/'full_product_acquisition_queue.jsonl.gz'))
check('planning queue preserves every product and launches no bulk requests',len(acq)==116650 and len({r['vendor_product_id'] for r in acq})==116650 and all(not r['new_collection_executed'] for r in acq))
result={'passed':True,'checks':len(checks),'all_candidate_pairs_preserved':len(n),
    'all_source_rows_preserved':len(row_ids),'source_files_verified':len(source_manifest),
    'manual_trial_links':len(links),'accepted_trial_entry_observations':len(events),
    'limitations':'Internal checks validate conservation, provenance and safeguards; they do not independently validate completeness or population representativeness.',
    'non_repetitive_checks':[r for r in checks if not r['check'].startswith(('cutoff ','API response hash ','pagination/zero semantics '))]}
dump(OUT/'verification.json',result)
print(json.dumps({k:v for k,v in result.items() if k!='non_repetitive_checks'},indent=2))
